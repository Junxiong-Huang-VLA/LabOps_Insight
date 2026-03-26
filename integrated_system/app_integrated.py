"""
整合视频分析系统 - 统一后端
结合手部识别 + AI分析 + PDF报告生成
"""
from flask import Flask, request, jsonify, send_file, render_template, Response
from flask_cors import CORS
from werkzeug.utils import secure_filename
import os
import json
import uuid
import cv2
import numpy as np
from pathlib import Path
import threading
import queue
import time
from datetime import datetime
import subprocess
import base64

# 清除代理设置（避免OpenAI初始化错误）
for key in ['HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy', 'ALL_PROXY', 'all_proxy']:
    os.environ.pop(key, None)
os.environ['NO_PROXY'] = '*'

# MediaPipe for hand detection
try:
    import mediapipe as mp
    MEDIAPIPE_AVAILABLE = True
except:
    MEDIAPIPE_AVAILABLE = False
    print("[警告] MediaPipe未安装，手部识别功能不可用")

app = Flask(__name__)
CORS(app)

# 配置
UPLOAD_FOLDER = 'uploads'
OUTPUT_FOLDER = 'outputs'
ALLOWED_EXTENSIONS = {'mp4', 'avi', 'mov', 'mkv'}
MAX_FILE_SIZE = 500 * 1024 * 1024  # 500MB

# 创建目录
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

# 任务状态存储
processing_tasks = {}
progress_queue = queue.Queue()


# 定义操作步骤和顺序
OPERATION_STEPS = [
    {"id": 1, "name": "涂抹润滑液", "keywords": ["润滑", "涂抹", "润滑油", "润滑液", "抹油"]},
    {"id": 2, "name": "拿轴承到桌子", "keywords": ["轴承", "拿", "移动", "放置", "桌子"]},
    {"id": 3, "name": "安装支撑柱", "keywords": ["支撑柱", "安装", "固定", "装配"]}
]


class IntegratedVideoProcessor:
    """整合的视频处理器"""
    
    def __init__(self):
        """初始化所有必要的组件"""
        # MediaPipe初始化
        if MEDIAPIPE_AVAILABLE:
            self.mp_hands = mp.solutions.hands
            self.mp_drawing = mp.solutions.drawing_utils
            self.mp_drawing_styles = mp.solutions.drawing_styles
            self.hands = self.mp_hands.Hands(
                static_image_mode=False,
                max_num_hands=2,
                min_detection_confidence=0.5,
                min_tracking_confidence=0.5
            )
            print("[初始化] MediaPipe 手部识别已就绪")
        else:
            print("[初始化] MediaPipe 不可用")
        
        # 豆包AI初始化（使用包装器绕过 proxies 参数问题）
        try:
            import sys
            sys.path.insert(0, str(Path(__file__).parent.parent))
            from openai_wrapper import get_doubao_client
            
            self.ai_client = get_doubao_client()
            self.ai_model = "doubao-seed-1-6-vision-250815"
            self.ai_available = True
            print("[初始化] 豆包AI 已配置（使用包装器）")
        except Exception as e:
            self.ai_available = False
            print(f"[初始化] 豆包AI 不可用: {e}")
            import traceback
            traceback.print_exc()
        
        # 操作步骤定义
        self.expected_steps = [
            "涂抹润滑油",
            "拿轴承到桌子",
            "安装支撑柱"
        ]
        self.current_step_index = 0
        self.step_completed = [False, False, False]
        self.warnings = []  # 报警记录
        
        # 步骤检查状态（每个任务独立）
        self.task_step_states = {}
    
    def process_video_complete(self, video_path, output_dir, options, task_id):
        """
        完整处理视频
        
        options:
        - enable_hand_detection: bool - 是否启用手部识别
        - enable_ai_analysis: bool - 是否启用AI分析
        - enable_pdf_report: bool - 是否生成PDF报告
        - hand_annotation_video: bool - 是否输出手部标注视频
        - keyframe_count: int - 关键帧数量（默认12）
        - bbox_scale: float - 边界框缩放比例（默认1.8）
        - enable_step_check: bool - 是否启用步骤顺序检查（默认True）
        """
        try:
            # 初始化任务状态
            processing_tasks[task_id] = {
                'status': 'processing',
                'progress': 0,
                'message': '开始处理...',
                'results': {}
            }
            
            results = {}
            
            # 初始化该任务的步骤状态
            self.task_step_states[task_id] = {
                'completed_steps': [],
                'current_step': 0,
                'alarm_log': []
            }
            
            # 1. 手部识别（如果启用）
            if options.get('enable_hand_detection', False) and MEDIAPIPE_AVAILABLE:
                self.update_progress(task_id, 10, '正在进行手部识别...')
                bbox_scale = options.get('bbox_scale', 1.8)
                enable_step_check = options.get('enable_step_check', True)
                hand_results = self.detect_hands_with_alarm(
                    video_path, output_dir, task_id,
                    save_video=options.get('hand_annotation_video', True),
                    bbox_scale=bbox_scale,
                    enable_step_check=enable_step_check
                )
                results['hand_detection'] = hand_results
                self.update_progress(task_id, 30, '手部识别完成')
            
            # 2. AI分析（如果启用）
            if options.get('enable_ai_analysis', False) and self.ai_available:
                self.update_progress(task_id, 40, '正在进行AI分析...')
                keyframe_count = options.get('keyframe_count', 12)
                ai_results = self.analyze_with_ai(video_path, output_dir, keyframe_count)
                results['ai_analysis'] = ai_results
                self.update_progress(task_id, 70, 'AI分析完成')
            
            # 3. 生成PDF报告（如果启用）
            if options.get('enable_pdf_report', False):
                self.update_progress(task_id, 80, '正在生成PDF报告...')
                pdf_path = self.generate_pdf_report(output_dir, results)
                results['pdf_path'] = pdf_path
                self.update_progress(task_id, 95, 'PDF报告生成完成')
            
            # 完成
            processing_tasks[task_id]['status'] = 'completed'
            processing_tasks[task_id]['progress'] = 100
            processing_tasks[task_id]['message'] = '处理完成'
            processing_tasks[task_id]['results'] = results
            
            print(f"[完成] Task {task_id} 处理完成")
            
        except Exception as e:
            import traceback
            error_msg = f"{str(e)}\n{traceback.format_exc()}"
            print(f"[错误] Task {task_id} 处理失败: {error_msg}")
            
            processing_tasks[task_id]['status'] = 'error'
            processing_tasks[task_id]['progress'] = -1
            processing_tasks[task_id]['message'] = str(e)
    
    def update_progress(self, task_id, percent, message):
        """更新任务进度"""
        if task_id in processing_tasks:
            processing_tasks[task_id]['progress'] = percent
            processing_tasks[task_id]['message'] = message
        
        # 也放入进度队列用于SSE推送
        progress_queue.put({
            'task_id': task_id,
            'progress': percent,
            'message': message,
            'timestamp': datetime.now().isoformat()
        })
    
    def get_hand_bbox(self, hand_landmarks, image_shape):
        """获取手部边界框（标准大小）"""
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
        
        # 添加边距
        margin = 20
        x_min = max(0, x_min - margin)
        y_min = max(0, y_min - margin)
        x_max = min(w, x_max + margin)
        y_max = min(h, y_max + margin)
        
        return (x_min, y_min, x_max, y_max)
    
    def get_hand_bbox_enlarged(self, hand_landmarks, image_shape, scale=1.8):
        """
        获取扩大的手部边界框（包含手部和周围的操作物体）
        
        参数:
        - scale: 缩放比例，默认1.8倍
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
        
        # 扩大边界框
        new_width = base_width * scale
        new_height = base_height * scale
        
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
    
    def draw_chinese_text_on_frame(self, frame, text, position, font_size=24, 
                                   text_color=(0, 255, 0), bg_color=(0, 0, 0)):
        """在帧上绘制中文文字（带背景）"""
        from PIL import Image, ImageDraw, ImageFont
        
        pil_img = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        draw = ImageDraw.Draw(pil_img)
        
        # 尝试加载中文字体
        try:
            font = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", font_size)
        except:
            try:
                font = ImageFont.truetype("C:/Windows/Fonts/simhei.ttf", font_size)
            except:
                font = ImageFont.load_default()
        
        # 获取文本边界框
        bbox = draw.textbbox((0, 0), text, font=font)
        text_width = bbox[2] - bbox[0]
        text_height = bbox[3] - bbox[1]
        
        x, y = position
        
        # 绘制半透明背景
        overlay = pil_img.copy()
        overlay_draw = ImageDraw.Draw(overlay)
        bg_rect = [(x - 5, y - 5), (x + text_width + 10, y + text_height + 5)]
        overlay_draw.rectangle(bg_rect, fill=bg_color)
        
        # 混合图像实现半透明
        pil_img = Image.blend(pil_img, overlay, alpha=0.6)
        draw = ImageDraw.Draw(pil_img)
        
        # 绘制文字
        draw.text((x, y), text, font=font, fill=text_color)
        
        # 转换回OpenCV格式
        result = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)
        return result
    
    def detect_hands(self, video_path, output_dir, save_video=True):
        """手部识别处理（扩大框+步骤监控+报警版本）"""
        if not MEDIAPIPE_AVAILABLE:
            return {'error': 'MediaPipe不可用'}
        
        cap = cv2.VideoCapture(str(video_path))
        
        # 视频信息
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        fps = int(cap.get(cv2.CAP_PROP_FPS))
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        
        # 重置步骤状态
        self.current_step_index = 0
        self.step_completed = [False, False, False]
        self.warnings = []
        
        # 统计信息
        stats = {
            'total_frames': total_frames,
            'hand_detected_frames': 0,
            'gestures': {},
            'operations': [],
            'warnings': [],  # 报警记录
            'step_sequence': []  # 步骤序列
        }
        
        # 视频写入器
        output_video_path = None
        out = None
        if save_video:
            output_video_path = Path(output_dir) / 'hand_annotated.mp4'
            # 尝试多种编码器
            fourcc_options = [
                ('mp4v', 'MP4V'),  # MPEG-4（兼容性最好）
                ('XVID', 'XVID'),  # Xvid
                ('avc1', 'H.264'), # H.264（需要OpenH264）
            ]
            
            out = None
            for codec, name in fourcc_options:
                try:
                    fourcc = cv2.VideoWriter_fourcc(*codec)
                    test_out = cv2.VideoWriter(str(output_video_path), fourcc, fps, (width, height))
                    if test_out.isOpened():
                        out = test_out
                        print(f"[视频编码] 使用 {name} 编码器")
                        break
                    else:
                        test_out.release()
                except Exception as e:
                    print(f"[视频编码] {name} 不可用: {e}")
                    continue
            
            if out is None:
                print("[警告] 无法初始化视频编码器，将不保存标注视频")
                save_video = False
        
        frame_count = 0
        last_ai_analysis_frame = -1000  # 上次AI分析的帧
        current_operation = "等待检测..."  # 当前操作描述
        current_warning = None  # 当前报警
        ai_analysis_interval = fps * 2  # 每2秒进行一次AI分析
        
        print(f"[手部识别] 开始处理 - 扩大框+步骤监控+报警模式")
        print(f"[步骤监控] 预期步骤: {' -> '.join(self.expected_steps)}")
        
        while cap.isOpened():
            ret, frame = cap.read()
            if not ret:
                break
            
            frame_count += 1
            frame_time = frame_count / fps
            
            # MediaPipe处理
            image_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            results = self.hands.process(image_rgb)
            
            if results.multi_hand_landmarks:
                stats['hand_detected_frames'] += 1
                
                for idx, hand_landmarks in enumerate(results.multi_hand_landmarks):
                    # 绘制骨架
                    if save_video:
                        self.mp_drawing.draw_landmarks(
                            frame,
                            hand_landmarks,
                            self.mp_hands.HAND_CONNECTIONS,
                            self.mp_drawing_styles.get_default_hand_landmarks_style(),
                            self.mp_drawing_styles.get_default_hand_connections_style()
                        )
                    
                    # 识别手势（用于统计）
                    gesture = self.recognize_gesture(hand_landmarks)
                    if gesture:
                        stats['gestures'][gesture] = stats['gestures'].get(gesture, 0) + 1
                    
                    # AI识别具体操作（每隔一段时间）
                    if self.ai_available and (frame_count - last_ai_analysis_frame) >= ai_analysis_interval:
                        operation = self.recognize_operation_with_ai(frame)
                        if operation:
                            current_operation = operation
                            last_ai_analysis_frame = frame_count
                            stats['operations'].append({
                                'frame': frame_count,
                                'time': frame_time,
                                'operation': operation
                            })
                            print(f"  帧{frame_count} ({frame_time:.1f}s): {operation}")
                            
                            # 检查步骤顺序
                            warning = self.check_step_sequence(operation, frame_time)
                            if warning:
                                current_warning = warning
                                stats['warnings'].append(warning)
                    
                    # 获取扩大的边界框（包含器件）
                    if save_video and out and out.isOpened():
                        # 使用扩大的边界框（scale=2.0 可以包含手周围更大范围）
                        x_min, y_min, x_max, y_max = self.get_hand_bbox_enlarged(
                            hand_landmarks, 
                            frame.shape, 
                            scale=2.2  # 扩大2.2倍
                        )
                        
                        # 根据是否有报警选择框的颜色
                        if current_warning and (frame_time - current_warning['time']) < 3:
                            # 报警状态：红色框
                            box_color = (0, 0, 255)
                            text_color = (255, 255, 255)
                            bg_color = (0, 0, 200)
                        else:
                            # 正常状态：绿色框
                            box_color = (0, 255, 0)
                            text_color = (0, 255, 0)
                            bg_color = (0, 0, 0)
                            current_warning = None
                        
                        # 画边界框（更粗）
                        cv2.rectangle(frame, (x_min, y_min), (x_max, y_max), box_color, 4)
                        
                        # 获取左右手信息
                        hand_type = ""
                        if results.multi_handedness and idx < len(results.multi_handedness):
                            handedness = results.multi_handedness[idx]
                            hand_type = "左手: " if handedness.classification[0].label == "Left" else "右手: "
                        
                        # 显示当前操作
                        label_text = f"{hand_type}{current_operation}"
                        
                        # 确保标签在画面内
                        label_y = max(y_min - 10, 30)
                        
                        # 绘制操作标注
                        frame = self.draw_chinese_text_on_frame(
                            frame, 
                            label_text, 
                            (x_min, label_y - 30),
                            font_size=22,
                            text_color=text_color,
                            bg_color=bg_color
                        )
                        
                        # 如果有报警，在画面上方显示
                        if current_warning and (frame_time - current_warning['time']) < 3:
                            warning_text = current_warning['message']
                            frame = self.draw_chinese_text_on_frame(
                                frame,
                                warning_text,
                                (50, 30),
                                font_size=28,
                                text_color=(255, 255, 255),
                                bg_color=(0, 0, 200)
                            )
            
            # 在左下角显示步骤进度
            if save_video and out and out.isOpened():
                progress_text = "步骤: "
                for i, step in enumerate(self.expected_steps):
                    if self.step_completed[i]:
                        progress_text += f"✓{step} "
                    elif i == self.current_step_index:
                        progress_text += f"→{step} "
                    else:
                        progress_text += f"○{step} "
                
                frame = self.draw_chinese_text_on_frame(
                    frame,
                    progress_text,
                    (20, height - 50),
                    font_size=18,
                    text_color=(255, 255, 255),
                    bg_color=(50, 50, 50)
                )
            
            if save_video and out and out.isOpened():
                out.write(frame)
        
        cap.release()
        if out and out.isOpened():
            out.release()
        
        # 计算检测率
        stats['detection_rate'] = (stats['hand_detected_frames'] / total_frames * 100) if total_frames > 0 else 0
        stats['output_video'] = str(output_video_path) if output_video_path else None
        stats['step_completed'] = self.step_completed
        stats['total_warnings'] = len(self.warnings)
        
        print(f"[手部识别] 完成")
        print(f"  - 识别操作: {len(stats['operations'])}个")
        print(f"  - 完成步骤: {sum(self.step_completed)}/3")
        print(f"  - 报警次数: {len(self.warnings)}")
        
        return stats
    
    def detect_hands_with_alarm(self, video_path, output_dir, task_id, 
                                save_video=True, bbox_scale=1.8, enable_step_check=True):
        """手部识别处理（带扩大边界框、步骤检查和报警功能）"""
        if not MEDIAPIPE_AVAILABLE:
            return {'error': 'MediaPipe不可用'}
        
        cap = cv2.VideoCapture(str(video_path))
        
        # 视频信息
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        fps = int(cap.get(cv2.CAP_PROP_FPS))
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        
        print(f"[手部识别] 视频信息: {width}x{height}, {fps}fps")
        print(f"[手部识别] 边界框缩放: {bbox_scale}x")
        print(f"[手部识别] 步骤检查: {'启用' if enable_step_check else '禁用'}")
        
        # 统计信息
        stats = {
            'total_frames': total_frames,
            'hand_detected_frames': 0,
            'gestures': {},
            'operations': [],
            'bbox_scale': bbox_scale,
            'step_check_enabled': enable_step_check
        }
        
        # 视频写入器
        output_video_path = None
        out = None
        if save_video:
            output_video_path = Path(output_dir) / 'hand_annotated_with_alarm.mp4'
            fourcc_options = [
                ('mp4v', 'MP4V'),
                ('XVID', 'XVID'),
                ('avc1', 'H.264'),
            ]
            
            out = None
            for codec, name in fourcc_options:
                try:
                    fourcc = cv2.VideoWriter_fourcc(*codec)
                    test_out = cv2.VideoWriter(str(output_video_path), fourcc, fps, (width, height))
                    if test_out.isOpened():
                        out = test_out
                        print(f"[视频编码] 使用 {name} 编码器")
                        break
                    else:
                        test_out.release()
                except Exception as e:
                    continue
            
            if out is None:
                print("[警告] 无法初始化视频编码器，将不保存标注视频")
                save_video = False
        
        frame_count = 0
        last_ai_frame = -1000
        ai_interval = fps * 3  # 每3秒AI识别一次
        current_operation = "等待检测..."
        current_alarm_type = "none"
        current_alarm_msg = ""
        
        try:
            while cap.isOpened():
                ret, frame = cap.read()
                if not ret:
                    break
                
                frame_count += 1
                timestamp = frame_count / fps
                
                # MediaPipe处理
                image_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                results = self.hands.process(image_rgb)
                
                if results.multi_hand_landmarks:
                    stats['hand_detected_frames'] += 1
                    
                    for idx, hand_landmarks in enumerate(results.multi_hand_landmarks):
                        # 1. 绘制骨架
                        if save_video:
                            self.mp_drawing.draw_landmarks(
                                frame,
                                hand_landmarks,
                                self.mp_hands.HAND_CONNECTIONS,
                                self.mp_drawing_styles.get_default_hand_landmarks_style(),
                                self.mp_drawing_styles.get_default_hand_connections_style()
                            )
                        
                        # 2. AI识别操作（定期）
                        if self.ai_available and (frame_count - last_ai_frame) >= ai_interval:
                            ai_op = self.recognize_operation_with_ai(frame)
                            if ai_op:
                                current_operation = ai_op
                                last_ai_frame = frame_count
                                stats['operations'].append({
                                    'frame': frame_count,
                                    'time': timestamp,
                                    'operation': ai_op
                                })
                                
                                # 步骤顺序检查
                                if enable_step_check:
                                    is_correct, msg, alarm_type = self.check_operation_order(
                                        ai_op, frame_count, timestamp, task_id
                                    )
                                    if not is_correct:
                                        current_alarm_type = alarm_type
                                        current_alarm_msg = msg
                                    elif msg:  # 正确完成步骤的提示
                                        current_alarm_type = "none"
                                        current_alarm_msg = msg
                        
                        # 3. 获取扩大的边界框
                        if save_video and out and out.isOpened():
                            x_min, y_min, x_max, y_max = self.get_hand_bbox_enlarged(
                                hand_landmarks, frame.shape, scale=bbox_scale
                            )
                            
                            # 4. 画边界框（根据报警状态设置颜色）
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
                            
                            label_bg = (0, 120, 0) if current_alarm_type == "none" else (0, 0, 150)
                            frame = self.draw_chinese_text_on_frame(
                                frame,
                                label_text,
                                (x_min, label_y - 35),
                                font_size=20,
                                text_color=(255, 255, 255),
                                bg_color=label_bg
                            )
                
                # 7. 绘制报警面板（如果有报警）
                if save_video and current_alarm_type != "none":
                    frame = self.draw_alarm_panel(frame, current_alarm_type, current_alarm_msg)
                
                # 8. 绘制进度面板
                if save_video and enable_step_check:
                    frame = self.draw_progress_panel(frame, task_id)
                
                # 写入视频
                if save_video and out and out.isOpened():
                    out.write(frame)
                
                # 显示进度
                if frame_count % 60 == 0:
                    progress_pct = (frame_count / total_frames) * 100
                    print(f"   进度: {frame_count}/{total_frames} ({progress_pct:.1f}%)")
        
        except KeyboardInterrupt:
            print("\n⚠️ 用户中断处理")
        except Exception as e:
            print(f"\n❌ 处理出错: {e}")
            import traceback
            traceback.print_exc()
        finally:
            cap.release()
            if out and out.isOpened():
                out.release()
        
        # 计算检测率
        stats['detection_rate'] = (stats['hand_detected_frames'] / total_frames * 100) if total_frames > 0 else 0
        stats['output_video'] = str(output_video_path) if output_video_path else None
        
        # 添加步骤完成状态
        if enable_step_check and task_id in self.task_step_states:
            state = self.task_step_states[task_id]
            stats['completed_steps'] = [s['name'] for s in state['completed_steps']]
            stats['alarm_count'] = len(state['alarm_log'])
            stats['alarms'] = state['alarm_log']
            
            # 保存报警日志
            if state['alarm_log']:
                log_path = Path(output_dir) / 'alarm_log.json'
                import json
                with open(log_path, 'w', encoding='utf-8') as f:
                    json.dump({
                        "video": str(video_path),
                        "completed_steps": stats['completed_steps'],
                        "alarm_count": stats['alarm_count'],
                        "alarms": state['alarm_log']
                    }, f, ensure_ascii=False, indent=2)
                print(f"[报警日志] 保存到: {log_path}")
        
        print(f"[手部识别] 完成，识别了{len(stats['operations'])}个操作")
        if enable_step_check:
            print(f"[步骤检查] 完成步骤: {stats.get('completed_steps', [])}")
            print(f"[步骤检查] 报警次数: {stats.get('alarm_count', 0)}")
        
        return stats
    
    def recognize_gesture(self, hand_landmarks):
        """简单的手势识别（用于统计）"""
        landmarks = []
        for landmark in hand_landmarks.landmark:
            landmarks.append((landmark.x, landmark.y, landmark.z))
        
        # 判断手指伸展
        index_extended = landmarks[8][1] < landmarks[6][1]
        middle_extended = landmarks[12][1] < landmarks[10][1]
        ring_extended = landmarks[16][1] < landmarks[14][1]
        pinky_extended = landmarks[20][1] < landmarks[18][1]
        
        extended_count = sum([index_extended, middle_extended, ring_extended, pinky_extended])
        
        if extended_count == 4:
            return "张开手掌"
        elif extended_count == 0:
            return "握拳"
        elif index_extended and middle_extended and not ring_extended:
            return "剪刀手"
        elif index_extended and not middle_extended:
            return "指向"
        else:
            return "其他手势"
    
    def recognize_operation_with_ai(self, frame):
        """使用AI识别具体操作内容"""
        if not self.ai_available:
            return None
        
        try:
            import base64
            import time
            
            # 编码图片（提高质量）
            _, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
            img_base64 = base64.b64encode(buffer).decode()
            
            # 调用豆包AI - 增强提示词以识别关键操作
            response = self.ai_client.chat.completions.create(
                model=self.ai_model,
                messages=[{
                    "role": "user",
                    "content": [
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{img_base64}"}},
                        {"type": "text", "text": """识别画面中手部的具体操作动作。

特别关注以下关键操作：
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
            # 清理可能的多余文字
            operation = operation.replace("手部在", "").replace("正在", "").replace("操作：", "").strip()
            
            return operation if operation else "手部操作"
            
        except Exception as e:
            print(f"    AI识别操作失败: {str(e)[:50]}")
            return None
    
    def check_step_sequence(self, operation, frame_time):
        """检查操作步骤顺序，返回报警信息"""
        if not operation:
            return None
        
        # 检测当前操作属于哪个步骤
        detected_step = None
        
        if "润滑" in operation or "涂抹" in operation or "润滑油" in operation or "润滑液" in operation:
            detected_step = 0  # 步骤1：涂抹润滑油
        elif "轴承" in operation and ("拿" in operation or "移动" in operation or "放" in operation or "到桌子" in operation):
            detected_step = 1  # 步骤2：拿轴承到桌子
        elif "支撑柱" in operation or ("安装" in operation and "支撑" in operation):
            detected_step = 2  # 步骤3：安装支撑柱
        
        if detected_step is None:
            return None
        
        # 检查步骤顺序
        warning = None
        
        # 如果跳过了前面的步骤，报警
        if detected_step > 0:
            for i in range(detected_step):
                if not self.step_completed[i]:
                    warning = {
                        'time': frame_time,
                        'detected_step': self.expected_steps[detected_step],
                        'missing_step': self.expected_steps[i],
                        'message': f"⚠️ 步骤错误：应先【{self.expected_steps[i]}】"
                    }
                    print(f"  [报警] {warning['message']}")
                    return warning
        
        # 标记步骤完成
        if not self.step_completed[detected_step]:
            self.step_completed[detected_step] = True
            self.current_step_index = detected_step + 1
            print(f"  [步骤✓] 完成：{self.expected_steps[detected_step]}")
        
        return None
    
    def check_operation_order(self, operation_text, frame_number, timestamp, task_id):
        """
        检查操作顺序是否正确
        
        返回: (is_correct, message, alarm_type)
        """
        if not operation_text or task_id not in self.task_step_states:
            return True, "", "none"
        
        state = self.task_step_states[task_id]
        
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
        expected_step_id = state['current_step'] + 1
        
        # 如果是正确的下一步
        if detected_step_id == expected_step_id:
            if detected_step_id not in [s["id"] for s in state['completed_steps']]:
                state['completed_steps'].append(detected_step)
                state['current_step'] = detected_step_id
                message = f"✅ 步骤{detected_step_id}完成: {detected_step['name']}"
                print(f"  [{timestamp:.1f}s] {message}")
                return True, message, "none"
            else:
                return True, "", "none"
        
        # 如果跳过了步骤
        elif detected_step_id > expected_step_id:
            alarm_msg = f"⚠️ 步骤顺序错误！应先完成步骤{expected_step_id}: {OPERATION_STEPS[expected_step_id-1]['name']}"
            state['alarm_log'].append({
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
            if detected_step_id in [s["id"] for s in state['completed_steps']]:
                warning_msg = f"⚠️ 重复操作: {detected_step['name']} (已完成)"
                state['alarm_log'].append({
                    "frame": frame_number,
                    "timestamp": timestamp,
                    "type": "重复操作",
                    "step": detected_step["name"],
                    "message": warning_msg
                })
                print(f"  [{timestamp:.1f}s] {warning_msg}")
                return False, warning_msg, "warning"
        
        return True, "", "none"
    
    def draw_alarm_panel(self, frame, alarm_type, message):
        """在画面上绘制报警面板"""
        if alarm_type == "none":
            return frame
        
        # 设置报警颜色
        if alarm_type == "error":
            color = (255, 255, 255)  # 白色文字
            bg_color = (0, 0, 200)   # 红色背景
            icon = "❌"
        else:  # warning
            color = (255, 255, 255)
            bg_color = (0, 100, 200)  # 橙色背景
            icon = "⚠️"
        
        # 在顶部绘制报警条
        alarm_text = f"{icon} {message}"
        frame = self.draw_chinese_text_on_frame(
            frame, 
            alarm_text,
            (20, 20),
            font_size=26,
            text_color=color,
            bg_color=bg_color
        )
        
        return frame
    
    def draw_progress_panel(self, frame, task_id):
        """在画面上绘制进度面板"""
        if task_id not in self.task_step_states:
            return frame
        
        state = self.task_step_states[task_id]
        h, w = frame.shape[:2]
        
        # 构建进度文本
        progress_lines = ["操作步骤进度:"]
        for i, step in enumerate(OPERATION_STEPS):
            step_id = step["id"]
            if step_id in [s["id"] for s in state['completed_steps']]:
                status = "✅"
                color_code = "(完成)"
                text_color = (0, 255, 0)  # 绿色
            elif step_id == state['current_step'] + 1:
                status = "▶️"
                color_code = "(进行中)"
                text_color = (0, 255, 255)  # 黄色
            else:
                status = "⭕"
                color_code = "(待完成)"
                text_color = (180, 180, 180)  # 灰色
            
            line_text = f"{status} {step['name']} {color_code}"
            
            # 绘制每行
            y_offset = h - 140 + i * 32
            if i == 0:
                # 标题
                frame = self.draw_chinese_text_on_frame(
                    frame, "操作步骤进度:", (20, h - 140),
                    font_size=18, text_color=(255, 255, 255),
                    bg_color=(50, 50, 50)
                )
            else:
                frame = self.draw_chinese_text_on_frame(
                    frame, line_text, (20, y_offset),
                    font_size=16, text_color=text_color,
                    bg_color=(30, 30, 30)
                )
        
        return frame
    
    def analyze_with_ai(self, video_path, output_dir, keyframe_count=12):
        """AI分析视频"""
        if not self.ai_available:
            return {'error': 'AI不可用'}
        
        # 导入分析模块
        import sys
        sys.path.insert(0, str(Path(__file__).parent.parent))
        from final_working import detect_keyframes_by_content, analyze_keyframes_with_retry
        
        # 检测关键帧
        keyframe_times = detect_keyframes_by_content(str(video_path), max_keyframes=keyframe_count)
        
        # AI分析关键帧
        keyframe_results = analyze_keyframes_with_retry(
            str(video_path), 
            keyframe_times, 
            Path(output_dir),
            progress_callback=None
        )
        
        # 生成视频整体分析总结
        overall_summary = self.generate_overall_summary(video_path, keyframe_results, Path(output_dir))
        
        return {
            'keyframes': keyframe_results,
            'keyframe_count': len(keyframe_results),
            'overall_summary': overall_summary  # 新增：整体分析
        }
    
    def generate_overall_summary(self, video_path, keyframe_results, output_dir):
        """生成视频整体分析总结"""
        if not self.ai_available or not keyframe_results:
            return None
        
        try:
            # 整理所有关键帧描述
            all_descriptions = "\n\n".join([
                f"关键时刻{kf['number']} ({kf['timestamp']:.1f}秒): {kf['description']}"
                for kf in keyframe_results
            ])
            
            prompt = f"""以下是视频各个关键时刻的详细分析：

{all_descriptions}

请生成一份完整详尽的视频内容分析报告。

**格式要求（重要）：**
1. 使用纯文本格式，不要使用markdown
2. 不要使用#、*、-等markdown符号
3. 章节用"一、""二、"等中文数字
4. 需要换行的地方用空行分隔
5. 不要在最后添加字数统计
6. 每个章节都要详细展开，内容充实

**内容结构（必须包含全部6个章节）：**

一、视频整体概述

（详细描述视频的主要内容、拍摄场景、操作目的等）


二、完整内容流程

（按时间顺序详细描述各个关键时刻，每个时刻单独一段，包含具体动作、操作细节）


三、关键亮点总结

（总结视频中最重要的关键点，包括技术亮点、操作要点等）


四、技术规范评估

（详细评估操作的技术规范性、专业性、安全性、标准化程度等方面）


五、问题与改进建议

（详细指出存在的问题，提出具体可行的改进建议和优化方案）


六、整体评价与结论

（对视频内容的整体评价、应用价值和总结）

请严格按照上述6个章节的格式输出详细的纯文本报告，每个章节都要充分展开论述。"""
            
            response = self.ai_client.chat.completions.create(
                model=self.ai_model,
                messages=[
                    {"role": "system", "content": "你是专业的视频内容分析专家，擅长撰写清晰准确的分析报告。"},
                    {"role": "user", "content": prompt}
                ],
                max_tokens=3000
            )
            
            summary = response.choices[0].message.content
            print(f"[整体分析] 生成完成，{len(summary)}字")
            
            # 保存到文件
            summary_file = output_dir / 'overall_summary.txt'
            with open(summary_file, 'w', encoding='utf-8') as f:
                f.write(summary)
            
            return summary
            
        except Exception as e:
            print(f"[整体分析] 生成失败: {e}")
            return None
    
    def generate_pdf_report(self, output_dir, results):
        """生成整合PDF报告"""
        import sys
        sys.path.insert(0, str(Path(__file__).parent.parent))
        
        # 使用整合的PDF生成器
        from integrated_pdf_generator import generate_integrated_pdf
        
        pdf_path = generate_integrated_pdf(output_dir, results)
        return pdf_path


# Flask路由
@app.route('/')
def index():
    """主页"""
    return render_template('integrated_index.html')


@app.route('/api/analyze', methods=['POST'])
def analyze_video():
    """分析视频API"""
    try:
        if 'video' not in request.files:
            return jsonify({'error': '没有上传文件'}), 400
        
        file = request.files['video']
        if file.filename == '':
            return jsonify({'error': '文件名为空'}), 400
        
        # 获取分析选项
        options = {
            'enable_hand_detection': request.form.get('enable_hand_detection', 'true').lower() == 'true',
            'enable_ai_analysis': request.form.get('enable_ai_analysis', 'true').lower() == 'true',
            'enable_pdf_report': request.form.get('enable_pdf_report', 'true').lower() == 'true',
            'hand_annotation_video': request.form.get('hand_annotation_video', 'true').lower() == 'true',
            'keyframe_count': int(request.form.get('keyframe_count', 12))
        }
        
        # 生成任务ID
        task_id = str(uuid.uuid4())
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        # 创建输出目录
        output_dir = os.path.join(OUTPUT_FOLDER, f"{timestamp}_{task_id}")
        os.makedirs(output_dir, exist_ok=True)
        
        # 保存文件
        filename = secure_filename(file.filename)
        video_path = os.path.join(output_dir, filename)
        file.save(video_path)
        
        print(f"[上传] Task {task_id}: {filename} ({os.path.getsize(video_path) / 1024 / 1024:.2f} MB)")
        print(f"[选项] {options}")
        
        # 初始化任务状态
        processing_tasks[task_id] = {
            'status': 'starting',
            'progress': 0,
            'message': '正在启动...',
            'results': {}
        }
        
        # 启动后台处理
        processor = IntegratedVideoProcessor()
        thread = threading.Thread(
            target=processor.process_video_complete,
            args=(video_path, output_dir, options, task_id)
        )
        thread.daemon = True
        thread.start()
        
        return jsonify({
            'task_id': task_id,
            'message': '分析已启动',
            'options': options
        })
        
    except Exception as e:
        import traceback
        error_msg = traceback.format_exc()
        print(f"[错误] 上传失败: {error_msg}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/status/<task_id>')
def get_status(task_id):
    """查询任务状态"""
    if task_id not in processing_tasks:
        # 返回默认状态而不是404，避免前端报错
        return jsonify({
            'status': 'not_found',
            'progress': 0,
            'message': '任务不存在或已过期'
        }), 200
    
    return jsonify(processing_tasks[task_id])


@app.route('/api/progress')
def progress_stream():
    """SSE进度推送"""
    def generate():
        while True:
            try:
                data = progress_queue.get(timeout=1)
                yield f"data: {json.dumps(data, ensure_ascii=False)}\n\n"
            except queue.Empty:
                yield f"data: {json.dumps({'progress': -1, 'message': 'waiting'})}\n\n"
    
    return Response(generate(), mimetype='text/event-stream')


@app.route('/api/download/<task_id>/<file_type>')
def download_file(task_id, file_type):
    """下载结果文件"""
    if task_id not in processing_tasks:
        return jsonify({'error': '任务不存在'}), 404
    
    results = processing_tasks[task_id].get('results', {})
    
    if file_type == 'pdf':
        pdf_path = results.get('pdf_path')
        if pdf_path and Path(pdf_path).exists():
            return send_file(pdf_path, as_attachment=True, download_name='integrated_report.pdf')
    
    elif file_type == 'hand_video':
        hand_video = results.get('hand_detection', {}).get('output_video')
        if hand_video and Path(hand_video).exists():
            return send_file(hand_video, as_attachment=True, download_name='hand_annotated.mp4')
    
    elif file_type == 'alarm_log':
        # 查找报警日志文件
        task_output_dir = Path(OUTPUT_FOLDER) / task_id
        alarm_log_path = task_output_dir / 'alarm_log.json'
        if alarm_log_path.exists():
            return send_file(str(alarm_log_path), as_attachment=True, download_name='alarm_log.json')
    
    return jsonify({'error': '文件不存在'}), 404


@app.route('/api/health')
def health():
    """健康检查"""
    return jsonify({
        'status': 'ok',
        'mediapipe_available': MEDIAPIPE_AVAILABLE,
        'timestamp': datetime.now().isoformat()
    })


if __name__ == '__main__':
    # 设置控制台编码为UTF-8以支持中文和emoji
    import sys
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    
    print("="*60)
    print("  整合视频分析系统")
    print("="*60)
    print("功能：")
    print("  [OK] 手部识别（MediaPipe）")
    print("  [OK] AI分析（豆包）")
    print("  [OK] PDF报告生成")
    print("="*60)
    print("API: http://localhost:5001")
    print("="*60)
    
    app.run(host='0.0.0.0', port=5001, debug=False, threaded=True)
