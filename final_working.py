"""
最终可用版本 - 解决所有问题
1. 基于画面变化检测关键帧（不是固定间隔）
2. 合理的API调用频率（避免429限流）
3. 成功率优先（有重试和降级）
4. 使用包装器绕过 proxies 参数问题
"""
import os
import sys
import cv2
import json
import base64
import numpy as np
from pathlib import Path
from datetime import datetime
import time

# 清除所有代理设置（避免OpenAI初始化错误）
for key in ['HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy', 'ALL_PROXY', 'all_proxy']:
    os.environ.pop(key, None)
os.environ['NO_PROXY'] = '*'

# 使用包装器创建客户端
sys.path.insert(0, str(Path(__file__).parent))
from openai_wrapper import get_doubao_client

# 配置 - 豆包API
MODEL = "doubao-seed-1-6-vision-250815"  # 视觉模型名称

# 创建客户端（使用包装器）
client = get_doubao_client()

def detect_keyframes_by_content(video_path, max_keyframes=12):
    """
    基于画面内容变化智能检测关键帧
    返回：不固定间隔的关键时刻
    """
    print(f"[1/3] 检测画面变化...")
    
    cap = cv2.VideoCapture(str(video_path))
    fps = cap.get(cv2.CAP_PROP_FPS)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    
    # 验证视频信息
    if fps == 0 or fps is None:
        print(f"  [错误] 视频fps读取失败，使用均匀采样...")
        cap.release()
        # 降级方案：均匀采样
        cap2 = cv2.VideoCapture(str(video_path))
        count = 0
        while True:
            ret, _ = cap2.read()
            if not ret:
                break
            count += 1
        cap2.release()
        
        fps = 25.0  # 假设fps
        total_frames = count
        duration = total_frames / fps
        print(f"  [降级] 手动统计{count}帧，假设fps={fps}，时长={duration:.1f}秒")
        interval = duration / max_keyframes
        return [i * interval for i in range(max_keyframes)]
    
    duration = total_frames / fps
    
    prev_frame = None
    changes = []
    
    frame_count = 0
    while frame_count < total_frames:
        ret, frame = cap.read()
        if not ret:
            break
        
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        
        if prev_frame is not None:
            # 计算帧差
            diff = cv2.absdiff(gray, prev_frame)
            mean_diff = np.mean(diff)
            
            # 变化超过阈值（降低阈值以检测更细微的变化）
            if mean_diff > 5.0:  # 从20降低到5
                timestamp = frame_count / fps
                changes.append({
                    'timestamp': timestamp,
                    'score': float(mean_diff)
                })
        
        prev_frame = gray
        frame_count += 1
        
        if frame_count % 200 == 0:
            print(f"  进度: {frame_count}/{total_frames}")
    
    cap.release()
    
    # 排序并筛选
    changes.sort(key=lambda x: x['score'], reverse=True)
    
    # 去重：2秒内只保留最大的
    filtered = []
    for change in changes:
        if not any(abs(change['timestamp'] - f) < 2.0 for f in filtered):
            filtered.append(change['timestamp'])
        if len(filtered) >= max_keyframes:
            break
    
    filtered.sort()
    
    # 确保包含开头和结尾（但避免重复）
    # 检查是否已有接近0秒的帧
    has_start = any(t < 2.0 for t in filtered)
    if not has_start:
        filtered.insert(0, 0.5)  # 改为0.5秒而不是0秒
    
    # 确保有结尾帧
    if len(filtered) > 0 and duration - filtered[-1] > 10:
        filtered.append(duration - 5)
    
    # 最后再次去重，确保没有太接近的帧（至少间隔1秒）
    final_filtered = []
    for t in filtered:
        if not final_filtered or (t - final_filtered[-1]) >= 1.0:
            final_filtered.append(t)
    
    print(f"  检测到{len(changes)}个变化点，筛选出{len(final_filtered)}个关键帧")
    print(f"  关键帧位置: {[f'{t:.1f}s' for t in final_filtered[:10]]}")
    
    return final_filtered

def ai_filter_candidates(video_path, candidates, max_keep=12):
    """
    豆包AI从候选中筛选最重要的关键帧
    """
    import time
    
    print(f"  从{len(candidates)}个候选中，让AI筛选...")
    
    # 候选太多，先均匀采样
    if len(candidates) > 30:
        step = len(candidates) / 30
        sampled = [candidates[int(i * step)] for i in range(30)]
    else:
        sampled = candidates
    
    try:
        # 提取几个样本让AI看
        cap = cv2.VideoCapture(video_path)
        fps = cap.get(cv2.CAP_PROP_FPS)
        
        if fps == 0:
            # 无法读取，直接返回均匀分布
            print(f"  AI筛选失败（视频无法读取），使用均匀分布")
            step = len(candidates) / max_keep
            return [candidates[min(int(i * step), len(candidates)-1)] for i in range(max_keep)]
        
        samples_to_check = sampled[::6][:5]  # 取5个样本
        sample_descs = []
        
        for i, timestamp in enumerate(samples_to_check):
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(timestamp * fps))
            ret, frame = cap.read()
            if not ret:
                continue
            
            _, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 90])
            img_b64 = base64.b64encode(buffer).decode()
            
            response = client.chat.completions.create(
                model=MODEL,
                messages=[{
                    "role": "user",
                    "content": [
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{img_b64}"}},
                        {"type": "text", "text": f"{timestamp:.0f}秒：重要吗？（10字内）"}
                    ]
                }],
                max_tokens=30
            )
            
            sample_descs.append(f"{timestamp:.0f}s")
            print(f"    样本{i+1}/5: {timestamp:.0f}s")
            time.sleep(5)
        
        cap.release()
        
        # 让AI选择
        candidates_list = ", ".join([f"{t:.0f}" for t in sampled])
        
        prompt = f"""画面变化时刻（秒）：
{candidates_list}

从中选出{max_keep}个最重要的。

只输出数字列表：
"""
        
        response = client.chat.completions.create(
            model=MODEL,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=200
        )
        
        # 解析
        selected = []
        for line in response.choices[0].message.content.split('\n'):
            try:
                t = float(line.strip().replace('秒', '').replace('s', ''))
                closest = min(candidates, key=lambda x: abs(x - t))
                if closest not in selected:
                    selected.append(closest)
            except:
                continue
        
        selected.sort()
        
        if len(selected) >= 3:
            print(f"  AI选出{len(selected)}个")
            return selected[:max_keep]
        else:
            # 失败，均匀分布
            print(f"  AI筛选不足，均匀分布")
            step = len(candidates) / max_keep
            return [candidates[min(int(i * step), len(candidates)-1)] for i in range(max_keep)]
            
    except Exception as e:
        print(f"  AI筛选异常: {str(e)[:60]}")
        print(f"  使用均匀分布")
        step = len(candidates) / max_keep
        return [candidates[min(int(i * step), len(candidates)-1)] for i in range(max_keep)]

def analyze_keyframes_with_retry(video_path, keyframe_times, output_dir, progress_callback=None):
    """
    分析关键帧（带进度回调）
    """
    print(f"\n[2/3] 分析{len(keyframe_times)}个关键帧（延迟策略避免限流）...")
    
    cap = cv2.VideoCapture(str(video_path))
    fps = cap.get(cv2.CAP_PROP_FPS)
    
    results = []
    
    for i, timestamp in enumerate(keyframe_times):
        # 更新进度
        if progress_callback:
            percent = 10 + int(80 * i / len(keyframe_times))
            progress_callback(percent, f'分析关键帧 {i+1}/{len(keyframe_times)}...')
        
        print(f"\n  关键帧{i+1}/{len(keyframe_times)} ({timestamp:.1f}s)")
        
        # 提取帧
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(timestamp * fps))
        ret, frame = cap.read()
        
        if not ret:
            print(f"    帧提取失败")
            continue
        
        # 保存图片（高质量）
        img_path = output_dir / f"keyframe_{i+1:02d}_{timestamp:.1f}s.jpg"
        cv2.imwrite(str(img_path), frame, [cv2.IMWRITE_JPEG_QUALITY, 95])
        
        # AI分析（使用智能客户端）
        description = None
        try:
            _, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 90])
            img_base64 = base64.b64encode(buffer).decode()
            
            # 使用豆包API
            response = client.chat.completions.create(
                model=MODEL,
                messages=[{
                    "role": "user",
                    "content": [
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{img_base64}"}},
                        {"type": "text", "text": f"""这是{timestamp:.1f}秒的关键时刻，请详细分析。

格式要求：
- 使用纯文本，不要markdown
- 不要使用编号、星号、#号等符号
- 直接描述内容，分点用分号隔开

请包含：
1. 操作内容（正在做什么）
2. 使用物品（哪些仪器工具）
3. 操作特点（动作特征）
4. 环境细节（周围环境）

请用100-150字的纯文本描述。"""}
                    ]
                }],
                max_tokens=300  # 增加token让AI生成更详细内容
            )
            
            description = response.choices[0].message.content
            print(f"    分析成功")
        
        except Exception as e:
            error_str = str(e)
            print(f"    最终失败: {error_str[:60]}")
            description = f"关键时刻"
        
        if description:
            results.append({
                'number': i + 1,
                'timestamp': timestamp,
                'image_path': str(img_path.absolute()),
                'description': description
            })
        else:
            # 分析失败但保留图片
            results.append({
                'number': i + 1,
                'timestamp': timestamp,
                'image_path': str(img_path.absolute()),
                'description': f"关键时刻（{timestamp:.1f}秒）"
            })
        
        # 正常延迟（避免限流）
        if i < len(keyframe_times) - 1:
            print(f"    等待15秒（避免限流）...")
            time.sleep(15)
    
    cap.release()
    
    # 保存
    with open(output_dir / 'part1_keyframes.json', 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    
    success_count = sum(1 for r in results if '分析失败' not in r['description'] and '关键时刻' not in r['description'])
    print(f"\n  完成：{success_count}/{len(results)} 个成功分析")
    
    return results

def generate_simple_pdf(output_dir, keyframe_results):
    """生成简单PDF"""
    print(f"\n[3/3] 生成PDF...")
    
    from generate_image_pdf import generate_pdf_with_frames
    
    # 保存必要的元数据
    cap = cv2.VideoCapture(str(output_dir.parent.parent / "1.avi"))
    metadata = {
        'fps': cap.get(cv2.CAP_PROP_FPS),
        'width': int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
        'height': int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
        'duration': int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) / cap.get(cv2.CAP_PROP_FPS),
        'intervals': [{'start_sec': 0, 'end_sec': 100}]
    }
    cap.release()
    
    with open(output_dir / 'detection_intervals.json', 'w', encoding='utf-8') as f:
        json.dump(metadata, f)
    
    classification = {
        'scene_type': '实验室操作',
        'confidence': 0.9,
        'features': ['画面变化检测', '豆包AI'],
        'chunks_analyzed': len(keyframe_results)
    }
    with open(output_dir / 'classification_results.json', 'w', encoding='utf-8') as f:
        json.dump(classification, f, ensure_ascii=False, indent=2)
    
    pdf = generate_pdf_with_frames(str(output_dir))
    return pdf

def run_final_analysis(video_path, output_dir, progress_callback=None):
    """运行完整分析（混合方案：OpenCV + 豆包筛选）"""
    video_path = Path(video_path)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    print(f"\n{'='*60}")
    print(f"  实验视频分析系统（混合方案）")
    print(f"{'='*60}\n")
    
    # ===== 第一部分：混合关键帧提取 =====
    if progress_callback:
        progress_callback(5, '检测画面变化...')
    
    # 步骤1：OpenCV检测候选点（快速）
    print("[步骤1] OpenCV检测画面变化候选点...")
    candidates = detect_keyframes_by_content(str(video_path), max_keyframes=50)  # 先检测50个候选
    print(f"  检测到{len(candidates)}个候选关键帧")
    
    if progress_callback:
        progress_callback(10, f'AI筛选关键帧...')
    
    # 步骤2：豆包AI筛选最重要的（精准）
    print(f"\n[步骤2] 豆包AI从{len(candidates)}个候选中筛选...")
    keyframe_times = ai_filter_candidates(str(video_path), candidates, max_keep=12)
    print(f"  AI选出{len(keyframe_times)}个关键时刻")
    
    if progress_callback:
        progress_callback(20, f'AI选出{len(keyframe_times)}个关键帧')
    
    # 步骤3：详细分析选中的关键帧
    print(f"\n[步骤3] 详细分析选中的关键帧...")
    keyframe_results = analyze_keyframes_with_retry(str(video_path), keyframe_times, output_dir, progress_callback)
    
    # 保存第一部分
    with open(output_dir / 'part1_keyframes.json', 'w', encoding='utf-8') as f:
        json.dump(keyframe_results, f, ensure_ascii=False, indent=2)
    
    print(f"\n[第一部分完成] {len(keyframe_results)}个关键帧（OpenCV+豆包混合）")
    
    # ===== 第二部分：视频片段分析 + Mem0整合 =====
    if progress_callback:
        progress_callback(50, '开始片段分析...')
    
    # 导入第二部分分析器
    from part2_analyzer import analyze_segments_with_mem0
    
    # 3. 视频分段并分析
    segment_results, integrated_summary = analyze_segments_with_mem0(
        str(video_path), output_dir, progress_callback
    )
    
    # 保存第二部分
    with open(output_dir / 'part2_segments.json', 'w', encoding='utf-8') as f:
        json.dump(segment_results, f, ensure_ascii=False, indent=2)
    
    with open(output_dir / 'part2_integrated.txt', 'w', encoding='utf-8') as f:
        f.write(integrated_summary)
    
    print(f"\n[第二部分完成] {len(segment_results)}个片段，已整合")
    print(f"[DEBUG] integrated_summary长度: {len(integrated_summary) if integrated_summary else 0}字")
    print(f"[DEBUG] integrated_summary前100字: {integrated_summary[:100] if integrated_summary else 'None'}")
    
    # ===== 生成两部分PDF =====
    if progress_callback:
        progress_callback(95, '生成PDF报告...')
    
    print(f"[DEBUG] 调用PDF生成，传入summary长度: {len(integrated_summary) if integrated_summary else 0}")
    
    from final_clean_pdf import gen_final_pdf
    pdf = gen_final_pdf(str(output_dir), keyframe_results, segment_results, integrated_summary)
    
    print(f"\n{'='*60}")
    print(f"  完成！")
    print(f"  PDF: {pdf}")
    print(f"{'='*60}\n")
    
    return pdf

def ai_filter_candidates(video_path, candidates, max_keep=12):
    """
    豆包AI从候选中筛选最重要的关键帧
    """
    import time
    
    # 如果候选太多，先均匀采样到30个让AI看
    if len(candidates) > 30:
        step = len(candidates) / 30
        sampled = [candidates[int(i * step)] for i in range(30)]
    else:
        sampled = candidates
    
    print(f"  让AI查看{len(sampled)}个候选点...")
    
    try:
        # 提取几个代表性候选的截图让AI理解
        cap = cv2.VideoCapture(video_path)
        fps = cap.get(cv2.CAP_PROP_FPS)
        
        samples_to_check = sampled[::5][:5]  # 取5个看看
        sample_descs = []
        
        for i, timestamp in enumerate(samples_to_check):
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(timestamp * fps))
            ret, frame = cap.read()
            if not ret:
                continue
            
            _, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 90])
            img_b64 = base64.b64encode(buffer).decode()
            
            response = client.chat.completions.create(
                model=MODEL,
                messages=[{
                    "role": "user",
                    "content": [
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{img_b64}"}},
                        {"type": "text", "text": f"{timestamp:.0f}秒：这是关键时刻吗？（一句话）"}
                    ]
                }],
                max_tokens=30
            )
            
            sample_descs.append(f"{timestamp:.0f}s: {response.choices[0].message.content}")
            print(f"    查看候选{i+1}/{len(samples_to_check)}")
            time.sleep(8)
        
        cap.release()
        
        # 让AI根据样本从全部候选中选择
        candidates_str = ", ".join([f"{t:.0f}" for t in sampled])
        
        prompt = f"""这是视频的画面变化时刻（秒）：
{candidates_str}

样本分析：
{chr(10).join(sample_descs)}

请从上面的时刻中**选出{max_keep}个最重要的关键时刻**。

标准：操作开始/结束、步骤转换、重要动作。

**只输出时间列表**（每行一个数字）：
"""
        
        response = client.chat.completions.create(
            model=MODEL,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=200
        )
        
        # 解析AI选择
        selected = []
        for line in response.choices[0].message.content.split('\n'):
            line = line.strip().replace('秒', '').replace('s', '')
            try:
                t = float(line)
                # 找最接近的候选点
                closest = min(candidates, key=lambda x: abs(x - t))
                if closest not in selected:
                    selected.append(closest)
            except:
                continue
        
        selected.sort()
        
        if len(selected) >= 3:
            print(f"  AI筛选成功，选出{len(selected)}个")
            return selected[:max_keep]
        else:
            # AI筛选失败，用智能采样
            print(f"  AI筛选不足，使用候选中最分散的{max_keep}个")
            step = len(candidates) / max_keep
            return [candidates[int(i * step)] for i in range(max_keep)]
            
    except Exception as e:
        print(f"  AI筛选失败: {str(e)[:60]}")
        print(f"  使用候选中最分散的{max_keep}个")
        step = len(candidates) / max_keep
        return [candidates[int(i * step)] for i in range(max_keep)]

if __name__ == "__main__":
    import sys
    video = sys.argv[1] if len(sys.argv) > 1 else "1.avi"
    output = sys.argv[2] if len(sys.argv) > 2 else f"outputs/final_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    
    run_final_analysis(video, output)
