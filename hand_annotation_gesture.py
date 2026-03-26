"""
手部骨架标注工具 - 增强版
包含手部骨架、边界框和手势识别
"""

import cv2
import numpy as np
from pathlib import Path
import math
from PIL import Image, ImageDraw, ImageFont

# 导入 MediaPipe
try:
    import mediapipe as mp
    print(f"MediaPipe 版本: {mp.__version__}")
    
    if hasattr(mp, 'solutions'):
        print("[OK] 找到 mp.solutions")
        mp_hands = mp.solutions.hands
        mp_drawing = mp.solutions.drawing_utils
        mp_drawing_styles = mp.solutions.drawing_styles
        USE_LEGACY_API = True
    else:
        print("[ERROR] 未找到 mp.solutions")
        USE_LEGACY_API = False
except Exception as e:
    print(f"导入错误: {e}")
    import sys
    sys.exit(1)


class GestureRecognizer:
    """手势识别器"""
    
    @staticmethod
    def calculate_angle(a, b, c):
        """计算三点之间的角度"""
        radians = math.atan2(c[1] - b[1], c[0] - b[0]) - \
                  math.atan2(a[1] - b[1], a[0] - b[0])
        angle = abs(radians * 180.0 / math.pi)
        if angle > 180.0:
            angle = 360 - angle
        return angle
    
    @staticmethod
    def is_finger_extended(landmarks, finger_tips, finger_pips, finger_mcps, wrist):
        """判断手指是否伸展"""
        tip = landmarks[finger_tips]
        pip = landmarks[finger_pips]
        mcp = landmarks[finger_mcps]
        
        # 判断指尖是否在掌指关节上方
        return tip[1] < pip[1] and pip[1] < mcp[1]
    
    @staticmethod
    def recognize_gesture(hand_landmarks):
        """
        识别手势
        返回手势名称
        """
        # 提取关键点坐标
        landmarks = []
        for landmark in hand_landmarks.landmark:
            landmarks.append((landmark.x, landmark.y, landmark.z))
        
        # 手指关键点索引
        # 拇指: 4(tip), 3(ip), 2(mcp)
        # 食指: 8(tip), 6(pip), 5(mcp)
        # 中指: 12(tip), 10(pip), 9(mcp)
        # 无名指: 16(tip), 14(pip), 13(mcp)
        # 小指: 20(tip), 18(pip), 17(mcp)
        # 手腕: 0
        
        wrist = landmarks[0]
        
        # 判断每根手指是否伸展
        thumb_extended = landmarks[4][0] < landmarks[3][0] if landmarks[4][0] < 0.5 else landmarks[4][0] > landmarks[3][0]
        index_extended = landmarks[8][1] < landmarks[6][1]
        middle_extended = landmarks[12][1] < landmarks[10][1]
        ring_extended = landmarks[16][1] < landmarks[14][1]
        pinky_extended = landmarks[20][1] < landmarks[18][1]
        
        extended_fingers = sum([thumb_extended, index_extended, middle_extended, ring_extended, pinky_extended])
        
        # 识别手势
        if extended_fingers == 5:
            return "张开手掌"
        elif extended_fingers == 0:
            return "握拳"
        elif index_extended and middle_extended and not ring_extended and not pinky_extended:
            return "剪刀手/V字"
        elif index_extended and not middle_extended and not ring_extended and not pinky_extended:
            return "指向/点击"
        elif thumb_extended and index_extended and not middle_extended and not ring_extended and not pinky_extended:
            return "L形手势"
        elif thumb_extended and pinky_extended and not index_extended and not middle_extended and not ring_extended:
            return "打电话手势"
        elif thumb_extended and index_extended and middle_extended and not ring_extended and not pinky_extended:
            # 检查是否为OK手势（拇指和食指接触）
            thumb_tip = landmarks[4]
            index_tip = landmarks[8]
            distance = math.sqrt((thumb_tip[0] - index_tip[0])**2 + (thumb_tip[1] - index_tip[1])**2)
            if distance < 0.05:
                return "OK手势"
            else:
                return "三根手指"
        elif extended_fingers == 4 and not thumb_extended:
            return "四根手指"
        elif extended_fingers == 1:
            if thumb_extended:
                return "点赞"
            else:
                return "一根手指"
        elif extended_fingers == 2:
            return "两根手指"
        elif extended_fingers == 3:
            return "三根手指"
        elif extended_fingers == 4:
            return "四根手指"
        else:
            return "未知手势"


class HandAnnotator:
    def __init__(self):
        """初始化手部检测器"""
        if not USE_LEGACY_API:
            raise NotImplementedError("需要 MediaPipe Solutions API")
        
        # 初始化 MediaPipe
        self.mp_hands = mp.solutions.hands
        self.mp_drawing = mp.solutions.drawing_utils
        self.mp_drawing_styles = mp.solutions.drawing_styles
        
        self.hands = self.mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=2,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5
        )
        
        # 初始化手势识别器
        self.gesture_recognizer = GestureRecognizer()
        
        # 加载中文字体
        try:
            # 尝试加载 Windows 系统字体
            self.font = ImageFont.truetype("msyh.ttc", 24)  # 微软雅黑
        except:
            try:
                self.font = ImageFont.truetype("simsun.ttc", 24)  # 宋体
            except:
                try:
                    self.font = ImageFont.truetype("C:/Windows/Fonts/simhei.ttf", 24)  # 黑体
                except:
                    print("警告：无法加载中文字体，将使用默认字体")
                    self.font = ImageFont.load_default()
        
    def get_hand_bbox(self, hand_landmarks, image_shape):
        """
        获取手部边界框
        返回: (x, y, w, h)
        """
        h, w, _ = image_shape
        
        # 提取所有关键点的坐标
        x_coords = []
        y_coords = []
        
        for landmark in hand_landmarks.landmark:
            x_coords.append(landmark.x * w)
            y_coords.append(landmark.y * h)
        
        # 计算边界框
        x_min = int(min(x_coords))
        y_min = int(min(y_coords))
        x_max = int(max(x_coords))
        y_max = int(max(y_coords))
        
        # 添加一些边距
        margin = 20
        x_min = max(0, x_min - margin)
        y_min = max(0, y_min - margin)
        x_max = min(w, x_max + margin)
        y_max = min(h, y_max + margin)
        
        return (x_min, y_min, x_max - x_min, y_max - y_min)
    
    def draw_chinese_text(self, image, text, position, font, color=(0, 0, 0), bg_color=(0, 255, 0)):
        """
        在图像上绘制中文文本
        """
        # 将 OpenCV 图像转换为 PIL 图像
        img_pil = Image.fromarray(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))
        draw = ImageDraw.Draw(img_pil)
        
        # 获取文本边界框
        bbox = draw.textbbox((0, 0), text, font=font)
        text_width = bbox[2] - bbox[0]
        text_height = bbox[3] - bbox[1]
        
        x, y = position
        
        # 绘制背景矩形（半透明效果）
        bg_rect = [(x - 5, y - text_height - 5), (x + text_width + 5, y + 5)]
        
        # 创建一个临时图像用于半透明背景
        overlay = img_pil.copy()
        overlay_draw = ImageDraw.Draw(overlay)
        overlay_draw.rectangle(bg_rect, fill=bg_color)
        
        # 混合图像实现半透明
        img_pil = Image.blend(img_pil, overlay, alpha=0.6)
        draw = ImageDraw.Draw(img_pil)
        
        # 绘制文本
        draw.text((x, y - text_height), text, font=font, fill=color)
        
        # 转换回 OpenCV 格式
        result = cv2.cvtColor(np.array(img_pil), cv2.COLOR_RGB2BGR)
        image[:] = result
        
    def get_hand_position_action(self, hand_landmarks, image_shape):
        """
        根据手在画面中的位置判断动作
        返回: 动作标签
        """
        h, w, _ = image_shape
        
        # 计算手部中心点（使用手腕坐标）
        wrist = hand_landmarks.landmark[0]
        hand_center_x = wrist.x * w
        
        # 判断手在画面的左侧还是右侧
        image_center = w / 2
        
        if hand_center_x > image_center:
            # 画面右侧
            return "拿起器件放入"
        else:
            # 画面左侧
            return "取走器件放下"
    
    def draw_hand_annotations(self, image, hand_landmarks, handedness=None):
        """
        在图像上绘制手部标注（骨架、边界框、动作标签）
        """
        # 1. 绘制手部骨架
        self.mp_drawing.draw_landmarks(
            image,
            hand_landmarks,
            self.mp_hands.HAND_CONNECTIONS,
            self.mp_drawing_styles.get_default_hand_landmarks_style(),
            self.mp_drawing_styles.get_default_hand_connections_style()
        )
        
        # 2. 获取边界框
        x, y, w, h = self.get_hand_bbox(hand_landmarks, image.shape)
        
        # 3. 根据位置判断动作
        action = self.get_hand_position_action(hand_landmarks, image.shape)
        
        # 4. 识别手势（用于统计）
        gesture = self.gesture_recognizer.recognize_gesture(hand_landmarks)
        
        # 5. 绘制边界框
        cv2.rectangle(image, (x, y), (x + w, y + h), (0, 255, 0), 2)
        
        # 6. 构建标签（显示左右手 + 动作）
        if handedness:
            hand_type = "左手" if handedness.classification[0].label == "Left" else "右手"
            label = f"{hand_type}: {action}"
        else:
            label = action
        
        # 使用 PIL 绘制中文文本
        self.draw_chinese_text(image, label, (x, y), self.font, 
                              color=(0, 0, 0), bg_color=(0, 255, 0))
        
        return action
        
    def process_video(self, input_path, output_path=None):
        """处理视频"""
        cap = cv2.VideoCapture(input_path)
        
        if not cap.isOpened():
            print(f"错误：无法打开视频文件 {input_path}")
            return
        
        # 获取视频属性
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        fps = int(cap.get(cv2.CAP_PROP_FPS))
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        
        print(f"视频信息：{width}x{height}, {fps}fps, 共{total_frames}帧")
        
        # 设置输出路径
        if output_path is None:
            input_path_obj = Path(input_path)
            output_path = str(input_path_obj.parent / f"{input_path_obj.stem}_gesture_annotated{input_path_obj.suffix}")
        
        # 创建视频写入器
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        out = cv2.VideoWriter(output_path, fourcc, fps, (width, height))
        
        if not out.isOpened():
            print(f"错误：无法创建输出视频文件")
            cap.release()
            return
        
        frame_count = 0
        action_stats = {}  # 改为统计动作
        
        print("开始处理视频...")
        print("功能：手部骨架 + 边界框 + 动作识别（基于位置）")
        
        try:
            while cap.isOpened():
                success, frame = cap.read()
                
                if not success:
                    break
                
                # 转换颜色空间
                image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                image.flags.writeable = False
                
                # 检测手部
                results = self.hands.process(image)
                
                # 恢复图像
                image.flags.writeable = True
                image = cv2.cvtColor(image, cv2.COLOR_RGB2BGR)
                
                # 绘制标注
                if results.multi_hand_landmarks:
                    for idx, hand_landmarks in enumerate(results.multi_hand_landmarks):
                        handedness = results.multi_handedness[idx] if results.multi_handedness else None
                        action = self.draw_hand_annotations(image, hand_landmarks, handedness)
                        
                        # 统计动作
                        action_stats[action] = action_stats.get(action, 0) + 1
                
                # 写入帧
                out.write(image)
                
                frame_count += 1
                if frame_count % 30 == 0:
                    progress = (frame_count / total_frames) * 100
                    print(f"处理进度：{frame_count}/{total_frames} ({progress:.1f}%)")
        
        except KeyboardInterrupt:
            print("\n用户中断处理")
        except Exception as e:
            print(f"\n处理出错: {e}")
            import traceback
            traceback.print_exc()
        finally:
            cap.release()
            out.release()
        
        print(f"\n处理完成！")
        print(f"输出文件：{output_path}")
        print(f"共处理 {frame_count} 帧")
        
        # 打印动作统计
        if action_stats:
            print("\n检测到的动作统计：")
            sorted_actions = sorted(action_stats.items(), key=lambda x: x[1], reverse=True)
            for action, count in sorted_actions:
                percentage = (count / frame_count) * 100
                print(f"  {action}: {count} 次 ({percentage:.1f}%)")
    
    def __del__(self):
        """释放资源"""
        if hasattr(self, 'hands'):
            self.hands.close()


def main():
    """主函数"""
    import sys
    
    if len(sys.argv) < 2:
        print("=" * 60)
        print("手部骨架标注工具 - 增强版")
        print("=" * 60)
        print("\n功能：")
        print("  ✓ 手部骨架连接")
        print("  ✓ 手部边界框")
        print("  ✓ 动作识别标签（基于位置）")
        print("    - 画面右侧：拿起器件放入")
        print("    - 画面左侧：取走器件放下")
        print("\n使用方法：")
        print("  python hand_annotation_gesture.py <输入视频> [输出视频]")
        print("\n示例：")
        print("  python hand_annotation_gesture.py input.mp4")
        print("=" * 60)
        return
    
    input_path = sys.argv[1]
    output_path = sys.argv[2] if len(sys.argv) > 2 else None
    
    if not Path(input_path).exists():
        print(f"错误：文件不存在 - {input_path}")
        return
    
    print("初始化手部检测器和手势识别器...")
    annotator = HandAnnotator()
    print("初始化完成！\n")
    
    annotator.process_video(input_path, output_path)


if __name__ == "__main__":
    main()
