"""
PDF生成修复测试脚本
测试safe_paragraph_text和split_text_safely函数
"""
import sys
sys.path.insert(0, 'e:/zuizhongban/integrated_system')

from integrated_pdf_generator import safe_paragraph_text, split_text_safely

def test_safe_paragraph_text():
    """测试安全文本处理函数"""
    print("="*60)
    print("测试 safe_paragraph_text() 函数")
    print("="*60)
    
    # 测试用例1: 正常文本
    text1 = "这是<b>正常</b>的文本"
    result1 = safe_paragraph_text(text1)
    print(f"\n测试1 - 正常文本:")
    print(f"  输入: {text1}")
    print(f"  输出: {result1}")
    print(f"  标签配对: {'OK' if result1.count('<b>') == result1.count('</b>') else 'NG'}")
    
    # 测试用例2: 不配对标签（问题场景）
    text2 = "改进建议：</b> 1. 优化拍摄"
    result2 = safe_paragraph_text(text2)
    print(f"\n测试2 - 不配对标签:")
    print(f"  输入: {text2}")
    print(f"  输出: {result2}")
    print(f"  标签配对: {'✅' if result2.count('<b>') == result2.count('</b>') else '❌'}")
    print(f"  是否移除标签: {'✅' if '</b>' not in result2 else '❌'}")
    
    # 测试用例3: 多个不配对标签
    text3 = "<b>开始文本</b>中间内容<b>未闭合标签"
    result3 = safe_paragraph_text(text3)
    print(f"\n测试3 - 多个不配对标签:")
    print(f"  输入: {text3}")
    print(f"  输出: {result3}")
    print(f"  标签配对: {'✅' if result3.count('<b>') == result3.count('</b>') else '❌'}")
    
    # 测试用例4: HTML特殊字符
    text4 = "公司<>的产品&服务"
    result4 = safe_paragraph_text(text4)
    print(f"\n测试4 - HTML特殊字符:")
    print(f"  输入: {text4}")
    print(f"  输出: {result4}")
    print(f"  特殊字符转义: {'✅' if '&lt;' in result4 or '&gt;' in result4 else '❌'}")
    
    # 测试用例5: 带换行符
    text5 = "第一行<br/>第二行<br/><b>加粗文本</b>"
    result5 = safe_paragraph_text(text5)
    print(f"\n测试5 - 带换行符:")
    print(f"  输入: {text5}")
    print(f"  输出: {result5}")
    print(f"  换行符保留: {'✅' if '<br/>' in result5 else '❌'}")


def test_split_text_safely():
    """测试安全文本分割函数"""
    print("\n\n" + "="*60)
    print("测试 split_text_safely() 函数")
    print("="*60)
    
    # 测试用例1: 正常长文本
    text1 = "第一句话这是正常内容。第二句话包含<b>加粗</b>内容。第三句话也很正常。"
    result1 = split_text_safely(text1, max_length=50, delimiter='。')
    print(f"\n测试1 - 正常长文本分割:")
    print(f"  输入: {text1}")
    print(f"  分割数量: {len(result1)}")
    for i, sent in enumerate(result1):
        tag_ok = sent.count('<b>') == sent.count('</b>')
        print(f"  片段{i+1}: {sent[:50]}... [标签配对: {'✅' if tag_ok else '❌'}]")
    
    # 测试用例2: 包含不配对标签的长文本
    text2 = "改进建议：</b> 1. 优化拍摄设备。2. 提高操作规范。3. 加强安全培训。"
    result2 = split_text_safely(text2, max_length=50, delimiter='。')
    print(f"\n测试2 - 包含不配对标签:")
    print(f"  输入: {text2}")
    print(f"  分割数量: {len(result2)}")
    for i, sent in enumerate(result2):
        has_problem = '</b>' in sent and '<b>' not in sent
        print(f"  片段{i+1}: {sent[:50]}... [问题标签: {'❌ 已修复' if not has_problem else '⚠️ 仍存在'}]")
    
    # 测试用例3: 短文本（不应分割）
    text3 = "这是一个短文本"
    result3 = split_text_safely(text3, max_length=200, delimiter='。')
    print(f"\n测试3 - 短文本（不分割）:")
    print(f"  输入: {text3}")
    print(f"  分割数量: {len(result3)} [期望: 1]")
    print(f"  结果: {'✅ 未分割' if len(result3) == 1 else '❌ 不应分割'}")
    
    # 测试用例4: 复杂场景
    text4 = "<b>背景：</b>实验室操作规范。<b>目的：</b>培训新员工。<b>效果：</b>已达标准。"
    result4 = split_text_safely(text4, max_length=50, delimiter='。')
    print(f"\n测试4 - 复杂场景:")
    print(f"  输入: {text4}")
    print(f"  分割数量: {len(result4)}")
    all_ok = all(s.count('<b>') == s.count('</b>') for s in result4)
    print(f"  所有片段标签配对: {'✅' if all_ok else '❌'}")


def test_real_scenario():
    """测试真实错误场景"""
    print("\n\n" + "="*60)
    print("测试真实错误场景")
    print("="*60)
    
    # 来自错误日志的实际文本
    problem_text = "改进建议：</b> 1. 优化拍摄：采用慢动作或稳定拍摄设备，清晰呈现关键操作细节，便于技术分析与培训借鉴。"
    
    print(f"\n原始问题文本:")
    print(f"  {problem_text}")
    
    # 测试安全处理
    safe_text = safe_paragraph_text(problem_text)
    print(f"\n安全处理后:")
    print(f"  {safe_text}")
    print(f"  标签配对: {'✅' if safe_text.count('<b>') == safe_text.count('</b>') else '❌'}")
    print(f"  问题标签已移除: {'✅' if '</b>' not in safe_text or '<b>' in safe_text else '❌'}")
    
    # 测试分割
    segments = split_text_safely(problem_text, max_length=100, delimiter='。')
    print(f"\n分割处理:")
    print(f"  片段数量: {len(segments)}")
    for i, seg in enumerate(segments):
        print(f"  片段{i+1}: {seg}")
        print(f"    标签配对: {'✅' if seg.count('<b>') == seg.count('</b>') else '❌'}")


def run_all_tests():
    """运行所有测试"""
    print("\n" + "="*60)
    print("PDF生成修复 - 功能测试")
    print("="*60 + "\n")
    
    try:
        test_safe_paragraph_text()
        test_split_text_safely()
        test_real_scenario()
        
        print("\n\n" + "="*60)
        print("所有测试完成！")
        print("="*60)
        print("\n建议:")
        print("1. 检查所有测试是否通过（标签配对）")
        print("2. 如果所有测试通过，可以部署到生产环境")
        print("3. 建议在真实视频上进行完整测试")
        
    except Exception as e:
        print(f"\n\n测试过程中出错: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    run_all_tests()
