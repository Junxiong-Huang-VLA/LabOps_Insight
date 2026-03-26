"""
整合PDF报告生成器
结合手部识别统计 + AI关键帧分析
"""
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image, Table, TableStyle, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from pathlib import Path
from datetime import datetime
import json
import re
import html as html_lib

# 注册中文字体
try:
    pdfmetrics.registerFont(TTFont('SimHei', 'C:/Windows/Fonts/simhei.ttf'))
    FONT_NAME = 'SimHei'
except:
    try:
        pdfmetrics.registerFont(TTFont('SimSun', 'C:/Windows/Fonts/simsun.ttc'))
        FONT_NAME = 'SimSun'
    except:
        FONT_NAME = 'Helvetica'


def safe_paragraph_text(text):
    """
    安全清理文本，确保HTML标签配对
    
    参数:
        text: 原始文本
    
    返回:
        清理后的安全文本
    """
    if not text:
        return text
    
    # 先转义所有HTML特殊字符
    text = html_lib.escape(text)
    
    # 恢复我们需要的标签
    text = text.replace('&lt;br/&gt;', '<br/>')
    text = text.replace('&lt;br&gt;', '<br/>')
    text = text.replace('&lt;b&gt;', '<b>')
    text = text.replace('&lt;/b&gt;', '</b>')
    text = text.replace('&lt;i&gt;', '<i>')
    text = text.replace('&lt;/i&gt;', '</i>')
    
    # 检查标签配对
    open_b = text.count('<b>')
    close_b = text.count('</b>')
    open_i = text.count('<i>')
    close_i = text.count('</i>')
    
    # 如果标签不配对，移除所有格式标签
    if open_b != close_b or open_i != close_i:
        text = re.sub(r'</?[bi]>', '', text)
    
    # 清理连续的<br/>
    text = re.sub(r'(<br/>){3,}', '<br/><br/>', text)
    
    return text.strip()


def split_text_safely(text, max_length=200, delimiter='。'):
    """
    安全地分割文本，确保每个片段的HTML标签配对
    
    参数:
        text: 要分割的文本
        max_length: 最大长度
        delimiter: 分隔符
    
    返回:
        分割后的文本列表
    """
    if len(text) <= max_length or delimiter not in text:
        return [safe_paragraph_text(text)]
    
    sentences = text.split(delimiter)
    result = []
    
    for i, sent in enumerate(sentences):
        sent = sent.strip()
        if not sent:
            continue
        
        # 添加分隔符（除了最后一个）
        if i < len(sentences) - 1:
            sent += delimiter
        
        # 清理每个句子的标签
        sent = safe_paragraph_text(sent)
        
        # 如果单个句子还包含不配对的标签，移除所有格式标签
        if sent.count('<b>') != sent.count('</b>'):
            sent = re.sub(r'</?b>', '', sent)
        if sent.count('<i>') != sent.count('</i>'):
            sent = re.sub(r'</?i>', '', sent)
        
        if sent:
            result.append(sent)
    
    return result

# 颜色方案（统一为黑色）
PRIMARY_COLOR = colors.black
SECONDARY_COLOR = colors.black
ACCENT_COLOR = colors.black


def generate_integrated_pdf(output_dir, results):
    """
    生成整合PDF报告
    
    Args:
        output_dir: 输出目录
        results: 分析结果字典
            - hand_detection: 手部识别结果
            - ai_analysis: AI分析结果
    """
    output_dir = Path(output_dir)
    pdf_path = output_dir / 'integrated_analysis_report.pdf'
    
    # 创建PDF
    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        rightMargin=2*cm,
        leftMargin=2*cm,
        topMargin=2*cm,
        bottomMargin=2*cm
    )
    
    # 样式
    styles = getSampleStyleSheet()
    
    # 标题样式（统一大小和颜色）
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontName=FONT_NAME,
        fontSize=24,
        textColor=colors.black,
        spaceAfter=30,
        alignment=1  # 居中
    )
    
    # 章节标题（统一大小和颜色）
    section_style = ParagraphStyle(
        'SectionTitle',
        parent=styles['Heading2'],
        fontName=FONT_NAME,
        fontSize=16,
        textColor=colors.black,
        spaceAfter=12,
        spaceBefore=20,
        fontWeight='bold'
    )
    
    # 正文样式（统一黑色）
    body_style = ParagraphStyle(
        'CustomBody',
        parent=styles['Normal'],
        fontName=FONT_NAME,
        fontSize=11,
        textColor=colors.black,
        leading=18,
        spaceAfter=10
    )
    
    # 构建内容
    story = []
    
    # ========== 封面 ==========
    story.append(Spacer(1, 3*cm))
    story.append(Paragraph('视频智能分析报告', title_style))
    story.append(Spacer(1, 1*cm))
    
    # 报告信息表（移除分析模块部分）
    report_info = [
        ['生成时间:', datetime.now().strftime('%Y年%m月%d日 %H:%M:%S')],
        ['分析系统:', '整合视频分析系统 v2.0'],
    ]
    
    info_table = Table(report_info, colWidths=[4*cm, 10*cm])
    info_table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (-1, -1), FONT_NAME),
        ('FONTSIZE', (0, 0), (-1, -1), 11),
        ('TEXTCOLOR', (0, 0), (0, -1), PRIMARY_COLOR),
        ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
    ]))
    
    story.append(info_table)
    story.append(PageBreak())
    
    # ========== 第一部分：手部识别统计 ==========
    if 'hand_detection' in results:
        hand_data = results['hand_detection']
        
        story.append(Paragraph('第一部分：手部动作识别分析', section_style))
        story.append(Spacer(1, 0.5*cm))
        
        # 统计摘要
        story.append(Paragraph('1.1 检测统计', ParagraphStyle(
            'Subsection',
            parent=body_style,
            fontSize=14,
            textColor=colors.black,
            spaceBefore=10,
            fontWeight='bold'
        )))
        
        stats_data = [
            ['指标', '数值'],
            ['总帧数', f"{hand_data.get('total_frames', 0):,}"],
            ['检测到手部的帧数', f"{hand_data.get('hand_detected_frames', 0):,}"],
            ['检测率', f"{hand_data.get('detection_rate', 0):.1f}%"],
        ]
        
        stats_table = Table(stats_data, colWidths=[8*cm, 6*cm])
        stats_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (-1, -1), FONT_NAME),
            ('FONTSIZE', (0, 0), (-1, -1), 11),
            ('BACKGROUND', (0, 0), (-1, 0), SECONDARY_COLOR),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.lightgrey]),
        ]))
        
        story.append(stats_table)
        story.append(Spacer(1, 0.5*cm))
        
        # 手势统计
        gestures = hand_data.get('gestures', {})
        if gestures:
            story.append(Paragraph('1.2 手势识别统计', ParagraphStyle(
                'Subsection',
                parent=body_style,
                fontSize=14,
                textColor=colors.black,
                spaceBefore=10,
                fontWeight='bold'
            )))
            
            gesture_data = [['手势类型', '出现次数']]
            for gesture, count in sorted(gestures.items(), key=lambda x: x[1], reverse=True):
                gesture_data.append([gesture, f"{count:,}"])
            
            gesture_table = Table(gesture_data, colWidths=[8*cm, 6*cm])
            gesture_table.setStyle(TableStyle([
                ('FONTNAME', (0, 0), (-1, -1), FONT_NAME),
                ('FONTSIZE', (0, 0), (-1, -1), 11),
                ('BACKGROUND', (0, 0), (-1, 0), SECONDARY_COLOR),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.lightgrey]),
            ]))
            
            story.append(gesture_table)
            story.append(Spacer(1, 0.5*cm))
        
        story.append(PageBreak())
    
    # ========== 第二部分：AI关键帧分析 ==========
    if 'ai_analysis' in results:
        ai_data = results['ai_analysis']
        keyframes = ai_data.get('keyframes', [])
        overall_summary = ai_data.get('overall_summary')  # 获取整体总结
        
        story.append(Paragraph('第二部分：AI场景理解分析', section_style))
        story.append(Spacer(1, 0.5*cm))
        
        # 2.1 整体视频内容分析（新增！）
        if overall_summary:
            story.append(Paragraph('2.1 整体视频内容分析', ParagraphStyle(
                'Subsection',
                parent=body_style,
                fontSize=14,
                textColor=colors.black,
                spaceBefore=10,
                spaceAfter=10,
                fontWeight='bold'
            )))
            
            # 处理总结文本
            summary_text = str(overall_summary)
            # 清理可能的markdown符号
            summary_text = summary_text.replace('#', '').replace('*', '').replace('```', '')
            # 移除字数统计
            import re
            summary_text = re.sub(r'（.*?字.*?）', '', summary_text)
            
            # 按段落分割并渲染
            for para in summary_text.split('\n\n'):
                para = para.strip()
                if not para:
                    continue
                
                # 章节标题（一、二、三、等）
                if para.startswith(('一、', '二、', '三、', '四、', '五、', '六、')):
                    story.append(Spacer(1, 0.3*cm))
                    story.append(Paragraph(para, ParagraphStyle(
                        'ChapterTitle',
                        parent=body_style,
                        fontSize=12,
                        textColor=colors.black,
                        spaceBefore=10,
                        spaceAfter=5,
                        fontWeight='bold'
                    )))
                else:
                    # 正文段落
                    story.append(Paragraph(para, body_style))
                    story.append(Spacer(1, 0.2*cm))
            
            story.append(Spacer(1, 0.5*cm))
        
        # 2.2 关键时刻详细分析
        if len(keyframes) > 0:
            story.append(Paragraph('2.2 关键时刻详细分析', ParagraphStyle(
                'Subsection',
                parent=body_style,
                fontSize=14,
                textColor=colors.black,
                spaceBefore=10,
                fontWeight='bold'
            )))
            
            story.append(Paragraph(
                f'以下是 {len(keyframes)} 个关键时刻的详细截图和AI分析：',
                body_style
            ))
            story.append(Spacer(1, 0.5*cm))
        
        # 关键帧分析
        for i, keyframe in enumerate(keyframes, 1):
            # 关键帧标题
            timestamp = keyframe.get('timestamp', 0)
            # 确保时间戳格式正确显示，避免0.0秒或重复
            if timestamp is None or timestamp < 0.1:
                # 如果时间戳无效或太接近0，只显示序号
                title_text = f"关键时刻 {i}"
            else:
                # 正常显示时间戳
                title_text = f"关键时刻 {i} (视频 {timestamp:.1f}秒处)"
            
            story.append(Paragraph(title_text, ParagraphStyle(
                'KeyframeTitle',
                parent=body_style,
                fontSize=13,
                textColor=colors.black,
                spaceBefore=15,
                fontWeight='bold'
            )))
            
            # 图片（更大尺寸以保持清晰度）
            image_path = keyframe.get('image_path')
            if image_path and Path(image_path).exists():
                try:
                    img = Image(image_path, width=16*cm, height=16*cm*9/16)
                    story.append(img)
                    story.append(Spacer(1, 0.3*cm))
                except:
                    pass
            
            # 描述
            description = keyframe.get('description', '暂无描述')
            story.append(Paragraph(description, body_style))
            story.append(Spacer(1, 0.5*cm))
            
            # 每3个关键帧换页
            if i % 3 == 0 and i < len(keyframes):
                story.append(PageBreak())
        
        story.append(PageBreak())
    
    # ========== 第三部分：综合实验报告（整体分析）==========
    if 'ai_analysis' in results:
        ai_data = results['ai_analysis']
        overall_summary = ai_data.get('overall_summary')
        
        if overall_summary and len(str(overall_summary).strip()) > 10:
            story.append(Paragraph('第三部分：综合实验报告', section_style))
            story.append(Spacer(1, 0.5*cm))
            
            # 处理综合报告文本
            text = str(overall_summary)
            # 清理markdown标记
            text = text.replace('###', '').replace('##', '').replace('#', '')
            text = text.replace('**', '').replace('*', '').replace('```', '')
            # 删除字数统计
            import re
            text = re.sub(r'（.*?字.*?）', '', text)
            text = re.sub(r'（报告.*?）', '', text)
            
            # 定义章节和正文样式（统一黑色）
            chapter_style = ParagraphStyle(
                'Chapter',
                parent=body_style,
                fontSize=14,
                textColor=colors.black,
                spaceBefore=20,
                spaceAfter=12,
                leftIndent=0,
                fontWeight='bold'
            )
            
            content_style = ParagraphStyle(
                'Content',
                parent=body_style,
                fontSize=10,
                textColor=colors.black,
                leading=20,
                alignment=4,
                spaceAfter=12,
                leftIndent=20,
                firstLineIndent=30
            )
            
            # 按段落处理
            paragraphs = text.split('\n\n')
            
            for para in paragraphs:
                para = para.strip()
                if not para or len(para) < 3:
                    continue
                
                # 跳过标题文字
                if '实验操作综合报告' in para or '视频内容分析报告' in para:
                    continue
                
                # 章节标题（一、二、三、四、五、六）
                # 检查是否以章节标题开头，并且后面有内容
                chapter_match = None
                for prefix in ['一、', '二、', '三、', '四、', '五、', '六、']:
                    if para.startswith(prefix):
                        chapter_match = prefix
                        break
                
                if chapter_match:
                    # 找到章节标题的结束位置（第一个换行或段落结束）
                    lines = para.split('\n', 1)
                    chapter_title = lines[0].strip()
                    
                    # 添加章节标题
                    story.append(Spacer(1, 0.3*cm))
                    story.append(Paragraph(chapter_title, chapter_style))
                    
                    # 如果有后续内容，作为正文处理
                    if len(lines) > 1:
                        para = lines[1].strip()
                    else:
                        # 没有后续内容，继续下一个段落
                        continue
                
                # 正文内容处理
                if para:
                    # 处理关键词后换行（目的：、背景：等）
                    formatted_text = para
                    
                    # 关键词列表
                    keywords = [
                        '目的：', '背景：', '效果评价：', '改进建议：',
                        '规范性：', '安全性：', '专业性：',
                        '0-120s：', '120-300s：', '300-600s：', '600-1111s：'
                    ]
                    
                    for keyword in keywords:
                        if keyword in formatted_text:
                            # 在关键词前添加换行，关键词加粗
                            formatted_text = formatted_text.replace(
                                keyword, 
                                f'<br/><br/><b>{keyword}</b> '
                            )
                    
                    # 处理列表符号
                    formatted_text = formatted_text.replace('- ', '<br/>• ')
                    formatted_text = formatted_text.replace('• ', '<br/>• ')
                    
                    # 清理开头的换行
                    formatted_text = formatted_text.lstrip('<br/>')
                    
                    # 如果段落太长，按句子分段
                    if len(formatted_text) > 200 and '。' in formatted_text:
                        sentences = split_text_safely(formatted_text, max_length=200, delimiter='。')
                        for sent in sentences:
                            try:
                                story.append(Paragraph(sent, content_style))
                            except Exception as e:
                                # 如果还是失败，完全移除HTML标签
                                clean_text = re.sub(r'<[^>]+>', '', sent)
                                story.append(Paragraph(clean_text, content_style))
                    else:
                        # 渲染整段
                        formatted_text = safe_paragraph_text(formatted_text)
                        try:
                            story.append(Paragraph(formatted_text, content_style))
                        except Exception as e:
                            # 如果出错，移除所有HTML标签
                            clean_text = re.sub(r'<[^>]+>', '', formatted_text)
                            story.append(Paragraph(clean_text, content_style))
                    
                    story.append(Spacer(1, 0.2*cm))
            
            story.append(PageBreak())
    
    # 页脚信息
    story.append(Spacer(1, 2*cm))
    story.append(Paragraph(
        f'报告生成时间：{datetime.now().strftime("%Y年%m月%d日 %H:%M:%S")}',
        ParagraphStyle(
            'Footer',
            parent=body_style,
            fontSize=9,
            textColor=colors.grey,
            alignment=1
        )
    ))
    
    # 生成PDF
    doc.build(story)
    
    return str(pdf_path)


if __name__ == '__main__':
    # 测试
    test_results = {
        'hand_detection': {
            'total_frames': 1234,
            'hand_detected_frames': 890,
            'detection_rate': 72.1,
            'gestures': {
                '张开手掌': 123,
                '握拳': 45,
                '指向': 67,
                '剪刀手': 34
            }
        },
        'ai_analysis': {
            'keyframe_count': 3,
            'keyframes': [
                {
                    'number': 1,
                    'timestamp': 0.0,
                    'description': '测试描述1',
                    'image_path': ''
                }
            ]
        }
    }
    
    pdf = generate_integrated_pdf('.', test_results)
    print(f"PDF生成成功: {pdf}")
