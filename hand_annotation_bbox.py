"""
手部边界框标注工具 - 画框标注版本
功能：检测手部 -> 画边界框 -> 显示操作标签
"""

import cv2
import numpy as np
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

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


class HandBBoxAnnotator:
    def __init__(self, enable_ai=False):
        """初始化手部检测器"""
        self.mp_hands = mp.solutions.hands
        self.mp_drawing = mp.solutions.drawing_utils
        self.mp_drawing_styles = mp.solutions.drawing_styles
        
        self.hands = self.mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=2,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5
        )
        
        # AI识别功能（可选）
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
    
    def get_hand_bbox(self, hand_landmarks, image_shape):
        """获取手部边界框"""
        h, w, _ = image_shape
        
        x_coords = []
        y_coords = []
        
        for landmark in hand_landmarks.landmark:
            x_coords.append(landmark.x * w)
            y_coords.append(landmark.y * h)
        
        x_min = int(min(x_coords))
        y_min = int(min(y_coords))
        x_max = int(max(x_coords))
        y_max = int(max(y_coords))
        
        # 添加边距
        margin = 20
        x_min = max(0, x_min - margin)
        y_min = max(0, y_min - margin)
        x_max = min(w, x_max + margin)
        y_max = min(h, y_max + margin)
        
        return (x_min, y_min, x_max, y_max)
    
    def recognize_simple_gesture(self, hand_landmarks):
        """简单手势识别（不需要AI）"""
        landmarks = []
        for landmark in hand_landmarks.landmark:
            landmarks.append((landmark.x, landmark.y, landmark.z))
        
        # 判断手指伸展状态
        index_extended = landmarks[8][1] < landmarks[6][1]
        middle_extended = landmarks[12][1] < landmarks[10][1]
        ring_extended = landmarks[16][1] < landmarks[14][1]
        pinky_extended = landmarks[20][1] < landmarks[18][1]
        
        extended_count = sum([index_extended, middle_extended, ring_extended, pinky_extended])
        
        if extended_count == 4:
            return "张开手掌"
        elif extended_count == 0:
            return "握拳动作"
        elif index_extended and middle_extended and not ring_extended:
            return "双指操作"
        elif index_extended and not middle_extended:
            return "单指点击"
        else:
            return "手部操作"
    
    def recognize_operation_with_ai(self, frame):
        """使用AI识别具体操作"""
        if not self.enable_ai or not self.ai_client:
            return None
        
        try:
            import base64
            
            # 编码图片（降低质量以提高速度）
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

要求：
1. 用3-6个字简洁描述（如：拿起物体、按下按钮、旋转旋钮、移动部件等）
2. 只说操作，不要说"手部在..."
3. 看不清就说"操作物体"

直接输出："""}
                    ]
                }],
                max_tokens=20,
                temperature=0.2
            )
            
            operation = response.choices[0].message.content.strip()
            operation = operation.replace("手部在", "").replace("正在", "").strip()
            
            return operation if operation else None
            
        except Exception as e:
            print(f"    [AI识别失败]: {str(e)[:50]}")
            return None
    
    def draw_chinese_text(self, frame, text, position, font_size=22, 
                         text_color=(0, 255, 0), bg_color=(0, 0, 0)):
        """在帧上绘制中文文字（带背景）"""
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
        bg_rect = [(x - 5, y - 5), (x + text_width + 10, y + text_height + 5)]
        overlay_draw.rectangle(bg_rect, fill=bg_color)
        
        # 混合图像
        pil_img = Image.blend(pil_img, overlay, alpha=0.7)
        draw = ImageDraw.Draw(pil_img)
        
        # 绘制文字
        draw.text((x, y), text, font=font, fill=text_color)
        
        # 转换回OpenCV格式
        result = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)
        return result
    
    def process_video(self, input_path, output_path=None):
        """处理视频并添加边界框标注"""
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
            output_path = str(input_path_obj.parent / f"{input_path_obj.stem}_bbox_annotated{input_path_obj.suffix}")
        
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
        ai_interval = fps * 2  # 每2秒AI识别一次
        current_operation = "等待检测..."
        
        print(f"🎬 开始处理...")
        print(f"   模式: 边界框 + 手部骨架 + {'AI智能识别' if self.enable_ai else '基础手势识别'}")
        
        try:
            while cap.isOpened():
                ret, frame = cap.read()
                if not ret:
                    break
                
                frame_count += 1
                
                # MediaPipe检测
                image_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                results = self.hands.process(image_rgb)
                
                # 处理检测结果
                if results.multi_hand_landmarks:
                    hand_detected_frames += 1
                    
                    for idx, hand_landmarks in enumerate(results.multi_hand_landmarks):
                        # 1. 绘制手部骨架（细线）
                        self.mp_drawing.draw_landmarks(
                            frame,
                            hand_landmarks,
                            self.mp_hands.HAND_CONNECTIONS,
                            self.mp_drawing_styles.get_default_hand_landmarks_style(),
                            self.mp_drawing_styles.get_default_hand_connections_style()
                        )
                        
                        # 2. 获取边界框
                        x_min, y_min, x_max, y_max = self.get_hand_bbox(hand_landmarks, frame.shape)
                        
                        # 3. 识别操作
                        if self.enable_ai and (frame_count - last_ai_frame) >= ai_interval:
                            ai_op = self.recognize_operation_with_ai(frame)
                            if ai_op:
                                current_operation = ai_op
                                last_ai_frame = frame_count
                        else:
                            # 使用简单手势识别
                            simple_gesture = self.recognize_simple_gesture(hand_landmarks)
                            if not self.enable_ai:
                                current_operation = simple_gesture
                        
                        # 4. 画边界框（绿色粗线）
                        cv2.rectangle(frame, (x_min, y_min), (x_max, y_max), (0, 255, 0), 3)
                        
                        # 5. 获取左右手信息
                        hand_type = ""
                        if results.multi_handedness and idx < len(results.multi_handedness):
                            handedness = results.multi_handedness[idx]
                            hand_label = handedness.classification[0].label
                            hand_type = "左手: " if hand_label == "Left" else "右手: "
                        
                        # 6. 在边界框上方显示标注
                        label_text = f"{hand_type}{current_operation}"
                        label_y = max(y_min - 10, 30)
                        
                        frame = self.draw_chinese_text(
                            frame,
                            label_text,
                            (x_min, label_y - 30),
                            font_size=20,
                            text_color=(255, 255, 255),
                            bg_color=(0, 100, 0)
                        )
                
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
    
    def __del__(self):
        """释放资源"""
        if hasattr(self, 'hands'):
            self.hands.close()


def main():
    """主函数"""
    import sys
    import argparse
    
    parser = argparse.ArgumentParser(
        description='手部边界框标注工具 - 画框标注版本',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  基础模式（仅手势识别）:
    python hand_annotation_bbox.py input.mp4
  
  AI智能识别模式:
    python hand_annotation_bbox.py input.mp4 --ai
  
  指定输出路径:
    python hand_annotation_bbox.py input.mp4 output.mp4 --ai
        """
    )
    
    parser.add_argument('input', help='输入视频路径')
    parser.add_argument('output', nargs='?', help='输出视频路径（可选）')
    parser.add_argument('--ai', action='store_true', help='启用AI智能识别（需要豆包API）')
    
    args = parser.parse_args()
    
    # 检查文件
    if not Path(args.input).exists():
        print(f"❌ 文件不存在: {args.input}")
        return
    
    print("="*60)
    print("  手部边界框标注工具")
    print("="*60)
    print("功能:")
    print("  ✓ 手部骨架绘制")
    print("  ✓ 边界框标注")
    print(f"  ✓ {'AI智能操作识别' if args.ai else '基础手势识别'}")
    print("="*60)
    
    # 创建标注器
    annotator = HandBBoxAnnotator(enable_ai=args.ai)
    
    # 处理视频
    annotator.process_video(args.input, args.output)


if __name__ == "__main__":
    main()
