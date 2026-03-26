"""
手部操作标注工具 - 增强版（带步骤顺序检查和报警）
功能：
1. 扩大标注框 - 包含手部和操作的器件
2. 步骤顺序检查 - 验证操作顺序是否正确
3. 报警机制 - 操作顺序错误时发出警告
"""

import cv2
import numpy as np
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import base64
from datetime import datetime

# 导入 MediaPipe
try:
    import mediapipe as mp
    print(f"MediaPipe 版本: {mp.__version__}")
    mp_hands = mp.solutions.hands
    mp_drawing = mp.solutions.drawing_utils
    mp_drawing_styles = mp.solutions.drawing_styles
except Exception as e:
    print(f"导入错误: {e}")
    import sys
    sys.exit(1)


# 定义操作步骤和顺序
OPERATION_STEPS = [
    {"id": 1, "name": "涂抹润滑液", "keywords": ["润滑", "涂抹", "润滑油", "润滑液", "抹油"]},
    {"id": 2, "name": "拿轴承到桌子", "keywords": ["轴承", "拿", "移动", "放置", "桌子"]},
    {"id": 3, "name": "安装支撑柱", "keywords": ["支撑柱", "安装", "固定", "装配"]}
]


class HandAnnotatorWithAlarm:
    def __init__(self, enable_ai=True, bbox_scale=1.8):
        """
        初始化手部检测器
        
        参数:
        - enable_ai: 是否启用AI识别
        - bbox_scale: 边界框缩放比例，默认1.8倍（扩大框的大小）
        """
        self.mp_hands = mp.solutions.hands
        self.mp_drawing = mp.solutions.drawing_utils
        self.mp_drawing_styles = mp.solutions.drawing_styles
        
        self.hands = self.mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=2,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5
        )
        
        # 边界框缩放比例
        self.bbox_scale = bbox_scale
        
        # 步骤检查状态
        self.completed_steps = []  # 已完成的步骤
        self.current_step = 0  # 当前应该执行的步骤（0表示第一步）
        self.alarm_log = []  # 报警记录
        
        # AI识别功能
        self.enable_ai = enable_ai
        self.ai_client = None
        if enable_ai:
            try:
                import sys
                sys.path.insert(0, str(Path(__file__).parent))
                from openai_wrapper import get_doubao_client
                self.ai_client = get_doubao_client()
                self.ai_model = "doubao-seed-1-6-vision-250815"
                print("[AI] 豆包AI已启用")
            except Exception as e:
                print(f"[AI] 无法启用AI: {e}")
                self.enable_ai = False
        
        print("✅ 手部检测器初始化完成")
        print(f"   边界框缩放比例: {self.bbox_scale}x")
    
    def get_hand_bbox_enlarged(self, hand_landmarks, image_shape):
        """
        获取扩大的手部边界框（包含手部和周围的操作物体）
        
        返回: (x_min, y_min, x_max, y_max)
        """
        h, w, _ = image_shape
        
        x_coords = []
        y_coords = []
        
        for landmark in hand_landmarks.landmark:
            x_coords.append(landmark.x * w)
            y_coords.append(landmark.y * h)
        
        # 计算基础边界框
        x_min = int(min(x_coords))
        y_min = int(min(y_coords))
        x_max = int(max(x_coords))
        y_max = int(max(y_coords))
        
        # 计算中心点
        center_x = (x_min + x_max) / 2
        center_y = (y_min + y_max) / 2
        
        # 计算基础宽高
        base_width = x_max - x_min
        base_height = y_max - y_min
        
        # 扩大边界框（按照缩放比例）
        new_width = base_width * self.bbox_scale
        new_height = base_height * self.bbox_scale
        
        # 计算新的边界框
        x_min_new = int(center_x - new_width / 2)
        y_min_new = int(center_y - new_height / 2)
        x_max_new = int(center_x + new_width / 2)
        y_max_new = int(center_y + new_height / 2)
        
        # 限制在画面范围内
        x_min_new = max(0, x_min_new)
        y_min_new = max(0, y_min_new)
        x_max_new = min(w, x_max_new)
        y_max_new = min(h, y_max_new)
        
        return (x_min_new, y_min_new, x_max_new, y_max_new)
    
    def recognize_operation_with_ai(self, frame):
        """使用AI识别具体操作"""
        if not self.enable_ai or not self.ai_client:
            return None
        
        try:
            # 编码图片
            _, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
            img_base64 = base64.b64encode(buffer).decode()
            
            # 调用豆包AI
            response = self.ai_client.chat.completions.create(
                model=self.ai_model,
                messages=[{
                    "role": "user",
                    "content": [
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{img_base64}"}},
                        {"type": "text", "text": """识别画面中手部的具体操作动作。

特别关注以下操作：
1. 涂抹润滑液/润滑油
2. 拿起或移动轴承
3. 安装支撑柱

要求：
- 用5-10个字描述操作
- 如果识别到上述关键操作，必须明确说明
- 看不清就说"操作物体"

直接输出："""}
                    ]
                }],
                max_tokens=30,
                temperature=0.2
            )
            
            operation = response.choices[0].message.content.strip()
            operation = operation.replace("手部在", "").replace("正在", "").strip()
            
            return operation if operation else None
            
        except Exception as e:
            print(f"    [AI识别失败]: {str(e)[:50]}")
            return None
    
    def check_operation_order(self, operation_text, frame_number, timestamp):
        """
        检查操作顺序是否正确
        
        返回: (is_correct, message, alarm_type)
        - is_correct: 操作是否正确
        - message: 提示信息
        - alarm_type: 报警类型 ("none", "warning", "error")
        """
        if not operation_text:
            return True, "", "none"
        
        # 识别当前操作属于哪个步骤
        detected_step = None
        for step in OPERATION_STEPS:
            for keyword in step["keywords"]:
                if keyword in operation_text:
                    detected_step = step
                    break
            if detected_step:
                break
        
        if not detected_step:
            return True, "", "none"
        
        # 检查是否按照顺序
        detected_step_id = detected_step["id"]
        expected_step_id = self.current_step + 1
        
        # 如果是正确的下一步
        if detected_step_id == expected_step_id:
            if detected_step_id not in [s["id"] for s in self.completed_steps]:
                self.completed_steps.append(detected_step)
                self.current_step = detected_step_id
                message = f"✅ 步骤{detected_step_id}完成: {detected_step['name']}"
                print(f"  [{timestamp:.1f}s] {message}")
                return True, message, "none"
            else:
                return True, "", "none"
        
        # 如果跳过了步骤
        elif detected_step_id > expected_step_id:
            alarm_msg = f"⚠️ 步骤顺序错误！应先完成步骤{expected_step_id}: {OPERATION_STEPS[expected_step_id-1]['name']}"
            self.alarm_log.append({
                "frame": frame_number,
                "timestamp": timestamp,
                "type": "跳过步骤",
                "expected": OPERATION_STEPS[expected_step_id-1]["name"],
                "detected": detected_step["name"],
                "message": alarm_msg
            })
            print(f"  [{timestamp:.1f}s] {alarm_msg}")
            return False, alarm_msg, "error"
        
        # 如果重复之前的步骤
        elif detected_step_id < expected_step_id:
            if detected_step_id in [s["id"] for s in self.completed_steps]:
                warning_msg = f"⚠️ 重复操作: {detected_step['name']} (已完成)"
                self.alarm_log.append({
                    "frame": frame_number,
                    "timestamp": timestamp,
                    "type": "重复操作",
                    "step": detected_step["name"],
                    "message": warning_msg
                })
                print(f"  [{timestamp:.1f}s] {warning_msg}")
                return False, warning_msg, "warning"
        
        return True, "", "none"
    
    def draw_chinese_text(self, frame, text, position, font_size=24, 
                         text_color=(0, 255, 0), bg_color=(0, 0, 0), bg_alpha=0.7):
        """在帧上绘制中文文字（带半透明背景）"""
        pil_img = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        draw = ImageDraw.Draw(pil_img)
        
        # 加载中文字体
        try:
            font = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", font_size)
        except:
            try:
                font = ImageFont.truetype("C:/Windows/Fonts/simhei.ttf", font_size)
            except:
                font = ImageFont.load_default()
        
        # 获取文本尺寸
        bbox = draw.textbbox((0, 0), text, font=font)
        text_width = bbox[2] - bbox[0]
        text_height = bbox[3] - bbox[1]
        
        x, y = position
        
        # 绘制半透明背景
        overlay = pil_img.copy()
        overlay_draw = ImageDraw.Draw(overlay)
        padding = 8
        bg_rect = [(x - padding, y - padding), 
                   (x + text_width + padding, y + text_height + padding)]
        overlay_draw.rectangle(bg_rect, fill=bg_color)
        
        # 混合图像
        pil_img = Image.blend(pil_img, overlay, alpha=bg_alpha)
        draw = ImageDraw.Draw(pil_img)
        
        # 绘制文字
        draw.text((x, y), text, font=font, fill=text_color)
        
        # 转换回OpenCV格式
        result = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)
        return result
    
    def draw_alarm_panel(self, frame, alarm_type, message):
        """在画面上绘制报警面板"""
        if alarm_type == "none":
            return frame
        
        h, w = frame.shape[:2]
        
        # 设置报警颜色
        if alarm_type == "error":
            color = (0, 0, 255)  # 红色
            bg_color = (0, 0, 150)
            icon = "❌"
        else:  # warning
            color = (0, 165, 255)  # 橙色
            bg_color = (0, 100, 150)
            icon = "⚠️"
        
        # 在顶部绘制报警条
        alarm_text = f"{icon} {message}"
        frame = self.draw_chinese_text(
            frame, 
            alarm_text,
            (20, 20),
            font_size=28,
            text_color=color,
            bg_color=bg_color,
            bg_alpha=0.85
        )
        
        return frame
    
    def draw_progress_panel(self, frame):
        """在画面上绘制进度面板"""
        h, w = frame.shape[:2]
        
        # 构建进度文本
        progress_lines = ["操作步骤进度:"]
        for i, step in enumerate(OPERATION_STEPS):
            step_id = step["id"]
            if step_id in [s["id"] for s in self.completed_steps]:
                status = "✅"
                color_code = "(完成)"
            elif step_id == self.current_step + 1:
                status = "▶️"
                color_code = "(进行中)"
            else:
                status = "⭕"
                color_code = "(待完成)"
            progress_lines.append(f"{status} {step['name']} {color_code}")
        
        # 绘制进度面板
        y_offset = h - 150
        for i, line in enumerate(progress_lines):
            if i == 0:
                # 标题
                frame = self.draw_chinese_text(
                    frame, line, (20, y_offset + i * 35),
                    font_size=20, text_color=(255, 255, 255),
                    bg_color=(50, 50, 50), bg_alpha=0.7
                )
            else:
                # 步骤行
                if "完成" in line:
                    text_color = (0, 255, 0)  # 绿色
                elif "进行中" in line:
                    text_color = (0, 255, 255)  # 黄色
                else:
                    text_color = (180, 180, 180)  # 灰色
                
                frame = self.draw_chinese_text(
                    frame, line, (20, y_offset + i * 35),
                    font_size=18, text_color=text_color,
                    bg_color=(30, 30, 30), bg_alpha=0.6
                )
        
        return frame
    
    def process_video(self, input_path, output_path=None):
        """处理视频并添加标注、步骤检查和报警"""
        cap = cv2.VideoCapture(input_path)
        
        if not cap.isOpened():
            print(f"❌ 无法打开视频文件: {input_path}")
            return
        
        # 获取视频属性
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        fps = int(cap.get(cv2.CAP_PROP_FPS))
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        
        print(f"\n📹 视频信息：{width}x{height}, {fps}fps, 共{total_frames}帧")
        
        # 设置输出路径
        if output_path is None:
            input_path_obj = Path(input_path)
            output_path = str(input_path_obj.parent / f"{input_path_obj.stem}_alarm_annotated{input_path_obj.suffix}")
        
        # 创建视频写入器
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        out = cv2.VideoWriter(output_path, fourcc, fps, (width, height))
        
        if not out.isOpened():
            print(f"❌ 无法创建输出视频文件")
            cap.release()
            return
        
        frame_count = 0
        hand_detected_frames = 0
        last_ai_frame = -1000
        ai_interval = fps * 3  # 每3秒AI识别一次
        current_operation = "等待检测..."
        current_alarm_type = "none"
        current_alarm_msg = ""
        
        print(f"🎬 开始处理...")
        print(f"   边界框缩放: {self.bbox_scale}x")
        print(f"   AI识别: {'启用' if self.enable_ai else '禁用'}")
        print(f"   步骤检查: 启用")
        
        try:
            while cap.isOpened():
                ret, frame = cap.read()
                if not ret:
                    break
                
                frame_count += 1
                timestamp = frame_count / fps
                
                # MediaPipe检测
                image_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                results = self.hands.process(image_rgb)
                
                # 处理检测结果
                if results.multi_hand_landmarks:
                    hand_detected_frames += 1
                    
                    for idx, hand_landmarks in enumerate(results.multi_hand_landmarks):
                        # 1. 绘制手部骨架
                        self.mp_drawing.draw_landmarks(
                            frame,
                            hand_landmarks,
                            self.mp_hands.HAND_CONNECTIONS,
                            self.mp_drawing_styles.get_default_hand_landmarks_style(),
                            self.mp_drawing_styles.get_default_hand_connections_style()
                        )
                        
                        # 2. 获取扩大的边界框
                        x_min, y_min, x_max, y_max = self.get_hand_bbox_enlarged(
                            hand_landmarks, frame.shape
                        )
                        
                        # 3. AI识别操作（定期）
                        if self.enable_ai and (frame_count - last_ai_frame) >= ai_interval:
                            ai_op = self.recognize_operation_with_ai(frame)
                            if ai_op:
                                current_operation = ai_op
                                last_ai_frame = frame_count
                                
                                # 检查操作顺序
                                is_correct, msg, alarm_type = self.check_operation_order(
                                    ai_op, frame_count, timestamp
                                )
                                if not is_correct:
                                    current_alarm_type = alarm_type
                                    current_alarm_msg = msg
                                else:
                                    if msg:  # 有正确完成的提示
                                        current_alarm_type = "none"
                                        current_alarm_msg = msg
                        
                        # 4. 画扩大的边界框
                        box_color = (0, 255, 0) if current_alarm_type == "none" else (0, 0, 255)
                        box_thickness = 3 if current_alarm_type == "none" else 4
                        cv2.rectangle(frame, (x_min, y_min), (x_max, y_max), 
                                    box_color, box_thickness)
                        
                        # 5. 获取左右手信息
                        hand_type = ""
                        if results.multi_handedness and idx < len(results.multi_handedness):
                            handedness = results.multi_handedness[idx]
                            hand_label = handedness.classification[0].label
                            hand_type = "左手: " if hand_label == "Left" else "右手: "
                        
                        # 6. 在边界框上方显示操作标注
                        label_text = f"{hand_type}{current_operation}"
                        label_y = max(y_min - 10, 80)
                        
                        frame = self.draw_chinese_text(
                            frame,
                            label_text,
                            (x_min, label_y - 35),
                            font_size=22,
                            text_color=(255, 255, 255),
                            bg_color=(0, 120, 0) if current_alarm_type == "none" else (0, 0, 150)
                        )
                
                # 7. 绘制报警面板（如果有报警）
                if current_alarm_type != "none":
                    frame = self.draw_alarm_panel(frame, current_alarm_type, current_alarm_msg)
                
                # 8. 绘制进度面板
                frame = self.draw_progress_panel(frame)
                
                # 写入视频
                out.write(frame)
                
                # 显示进度
                if frame_count % 30 == 0:
                    progress = (frame_count / total_frames) * 100
                    print(f"   进度: {frame_count}/{total_frames} ({progress:.1f}%)")
        
        except KeyboardInterrupt:
            print("\n⚠️ 用户中断处理")
        except Exception as e:
            print(f"\n❌ 处理出错: {e}")
            import traceback
            traceback.print_exc()
        finally:
            cap.release()
            out.release()
        
        # 统计信息
        detection_rate = (hand_detected_frames / total_frames * 100) if total_frames > 0 else 0
        
        print(f"\n✅ 处理完成！")
        print(f"   输出文件: {output_path}")
        print(f"   处理帧数: {frame_count}")
        print(f"   检测到手: {hand_detected_frames} 帧 ({detection_rate:.1f}%)")
        print(f"   完成步骤: {len(self.completed_steps)}/{len(OPERATION_STEPS)}")
        print(f"   报警次数: {len(self.alarm_log)}")
        
        # 保存报警日志
        if self.alarm_log:
            log_path = Path(output_path).parent / f"{Path(output_path).stem}_alarm_log.json"
            import json
            with open(log_path, 'w', encoding='utf-8') as f:
                json.dump({
                    "video": input_path,
                    "completed_steps": [s["name"] for s in self.completed_steps],
                    "alarm_count": len(self.alarm_log),
                    "alarms": self.alarm_log
                }, f, ensure_ascii=False, indent=2)
            print(f"   报警日志: {log_path}")
    
    def __del__(self):
        """释放资源"""
        if hasattr(self, 'hands'):
            self.hands.close()


def main():
    """主函数"""
    import sys
    import argparse
    
    parser = argparse.ArgumentParser(
        description='手部操作标注工具 - 带步骤检查和报警',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  基础使用:
    python hand_annotation_with_alarm.py input.mp4
  
  自定义边界框大小:
    python hand_annotation_with_alarm.py input.mp4 --bbox-scale 2.0
  
  指定输出路径:
    python hand_annotation_with_alarm.py input.mp4 output.mp4 --bbox-scale 1.8
        """
    )
    
    parser.add_argument('input', help='输入视频路径')
    parser.add_argument('output', nargs='?', help='输出视频路径（可选）')
    parser.add_argument('--bbox-scale', type=float, default=1.8, 
                       help='边界框缩放比例（默认1.8，推荐1.5-2.5）')
    parser.add_argument('--no-ai', action='store_true', 
                       help='禁用AI识别（仅显示手部检测）')
    
    args = parser.parse_args()
    
    # 检查文件
    if not Path(args.input).exists():
        print(f"❌ 文件不存在: {args.input}")
        return
    
    print("="*70)
    print("  手部操作标注工具 - 带步骤检查和报警")
    print("="*70)
    print("功能:")
    print("  ✓ 扩大的边界框（包含手部和器件）")
    print("  ✓ AI智能操作识别")
    print("  ✓ 步骤顺序检查")
    print("  ✓ 实时报警提示")
    print("\n规定操作步骤:")
    for step in OPERATION_STEPS:
        print(f"  {step['id']}. {step['name']}")
    print("="*70)
    
    # 创建标注器
    annotator = HandAnnotatorWithAlarm(
        enable_ai=not args.no_ai,
        bbox_scale=args.bbox_scale
    )
    
    # 处理视频
    annotator.process_video(args.input, args.output)


if __name__ == "__main__":
    main()
