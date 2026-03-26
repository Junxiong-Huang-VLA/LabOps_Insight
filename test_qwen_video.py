import os
import dashscope
from dashscope import MultiModalConversation

# 1. 从环境变量获取 API Key（防锅好习惯！）
api_key = os.environ.get("DASHSCOPE_API_KEY")
if not api_key:
    print("错误：未找到 DASHSCOPE_API_KEY 环境变量，请先执行 export 命令！")
    exit()

dashscope.api_key = api_key

def analyze_lab_video():
    # 2. 你的专属视频路径
    video_path = "/home/lassapplepie/lab/collection_scripts/dataset/移液与稀释/光照_normal/操作类型_correct/移液与稀释_normal_correct_001/third_person/rgb/video/third_person_移液与稀释_normal_correct_001_rgb.mp4"
    
    print(f"正在读取视频：{video_path}")
    print("正在上传并调用 Qwen-VL 分析（视频较大时可能需要一两分钟），请稍候...")
    
    # 3. 构造请求：本地文件需要加 file:// 前缀
    messages = [
        {
            "role": "user",
            "content": [
                {"video": f"file://{video_path}"},
                {"text": """分析以下实验室监控画面。当前SOP步骤为“移液与稀释”。
请基于当前视角观察操作人员的动作，并判断：
1. 动作描述：详细描述实验人员当前的操作过程（如移液枪的握持、吸液/打液动作、容器的位置等）。
2. 合规判断：操作人员是否存在SOP违规行为？（重点关注：移液管/移液枪的使用姿势、防污染操作等）。
3. 结论：如有违规，请描述具体违规内容；如完全合规，请说明理由。"""}
            ]
        }
    ]
    
    # 4. 调用阿里云 qwen-vl-max 模型
    response = MultiModalConversation.call(
        model='qwen-vl-max',
        messages=messages
    )
    
    # 5. 打印结果
# 5. 保存结果为文档
    if response.status_code == 200:
        result_text = response.output.choices[0].message.content[0]['text']
        
        # 定义报告文件的名称
        report_filename = "移液与稀释_合规检测报告2.md"
        
        # 将结果写入 Markdown 文件
        with open(report_filename, "w", encoding="utf-8") as f:
            f.write("# 🔬 实验室操作合规智能监控报告\n\n")
            f.write("**检测视频:** `third_person_移液与稀释_normal_correct_001_rgb.mp4`\n\n")
            f.write("---\n\n")
            f.write("## 🤖 AI 动作解析与合规性评估\n\n")
            f.write(result_text)
            f.write("\n\n---\n*本报告由系统自动生成*")
            
        print(f"\n🎉 成功！报告已保存至当前目录下的: {report_filename}")
    else:
        print("\n调用失败！")
        print(f"错误码: {response.code}")
        print(f"错误信息: {response.message}")

if __name__ == '__main__':
    analyze_lab_video()