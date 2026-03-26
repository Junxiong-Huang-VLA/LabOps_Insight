"""
手部动作标注 Web 服务 - 后端 API
Flask + MediaPipe 实现视频上传和处理
"""

from flask import Flask, request, jsonify, send_file, render_template
from flask_cors import CORS
from werkzeug.utils import secure_filename
import os
import uuid
import cv2
import numpy as np
from pathlib import Path
import math
from PIL import Image, ImageDraw, ImageFont
import mediapipe as mp
import threading
import time
import subprocess
import shutil

app = Flask(__name__)
CORS(app)

# 配置
UPLOAD_FOLDER = 'uploads'
OUTPUT_FOLDER = 'outputs'
ALLOWED_EXTENSIONS = {'mp4', 'avi', 'mov', 'mkv'}
MAX_FILE_SIZE = 500 * 1024 * 1024  # 500MB

# 创建必要的文件夹
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

# 任务状态存储
processing_tasks = {}


class VideoProcessor:
    """视频处理器"""
    
    def __init__(self):
        """初始化 MediaPipe"""
        self.mp_hands = mp.solutions.hands
        self.mp_drawing = mp.solutions.drawing_utils
        self.mp_drawing_styles = mp.solutions.drawing_styles
        
        self.hands = self.mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=2,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5
        )
        
        # 加载中文字体
        try:
            self.font = ImageFont.truetype("msyh.ttc", 24)
        except:
            try:
                self.font = ImageFont.truetype("simsun.ttc", 24)
            except:
                try:
                    self.font = ImageFont.truetype("C:/Windows/Fonts/simhei.ttf", 24)
                except:
                    self.font = ImageFont.load_default()
    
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
        
        margin = 20
        x_min = max(0, x_min - margin)
        y_min = max(0, y_min - margin)
        x_max = min(w, x_max + margin)
        y_max = min(h, y_max + margin)
        
        return (x_min, y_min, x_max - x_min, y_max - y_min)
    
    def draw_chinese_text(self, image, text, position, font, color=(0, 0, 0), bg_color=(0, 255, 0)):
        """在图像上绘制中文文本"""
        img_pil = Image.fromarray(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))
        draw = ImageDraw.Draw(img_pil)
        
        bbox = draw.textbbox((0, 0), text, font=font)
        text_width = bbox[2] - bbox[0]
        text_height = bbox[3] - bbox[1]
        
        x, y = position
        bg_rect = [(x - 5, y - text_height - 5), (x + text_width + 5, y + 5)]
        
        overlay = img_pil.copy()
        overlay_draw = ImageDraw.Draw(overlay)
        overlay_draw.rectangle(bg_rect, fill=bg_color)
        
        img_pil = Image.blend(img_pil, overlay, alpha=0.6)
        draw = ImageDraw.Draw(img_pil)
        draw.text((x, y - text_height), text, font=font, fill=color)
        
        result = cv2.cvtColor(np.array(img_pil), cv2.COLOR_RGB2BGR)
        image[:] = result
    
    def get_hand_position_action(self, hand_landmarks, image_shape):
        """根据位置判断动作"""
        h, w, _ = image_shape
        wrist = hand_landmarks.landmark[0]
        hand_center_x = wrist.x * w
        image_center = w / 2
        
        if hand_center_x > image_center:
            return "拿起器件放入"
        else:
            return "取走器件放下"
    
    def process_video(self, input_path, output_path, task_id):
        """处理视频"""
        try:
            processing_tasks[task_id]['status'] = 'processing'
            processing_tasks[task_id]['progress'] = 0
            
            cap = cv2.VideoCapture(input_path)
            
            if not cap.isOpened():
                processing_tasks[task_id]['status'] = 'error'
                processing_tasks[task_id]['message'] = '无法打开视频文件'
                return
            
            width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            fps = int(cap.get(cv2.CAP_PROP_FPS))
            total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            
            processing_tasks[task_id]['total_frames'] = total_frames
            
            # 使用 H.264 编码器（浏览器兼容性更好）
            # 尝试多种编码器,确保兼容性
            codecs = [
                ('avc1', 'H.264 (avc1)'),
                ('H264', 'H.264 (H264)'),
                ('X264', 'H.264 (X264)'),
                ('mp4v', 'MPEG-4')
            ]
            
            out = None
            for codec, name in codecs:
                try:
                    fourcc = cv2.VideoWriter_fourcc(*codec)
                    out = cv2.VideoWriter(output_path, fourcc, fps, (width, height))
                    if out.isOpened():
                        print(f"[OK] 使用编码器: {name}")
                        break
                    out.release()
                except:
                    continue
            
            if out is None or not out.isOpened():
                # 最后尝试使用默认编码器
                fourcc = cv2.VideoWriter_fourcc(*'mp4v')
                out = cv2.VideoWriter(output_path, fourcc, fps, (width, height))
            
            if not out.isOpened():
                processing_tasks[task_id]['status'] = 'error'
                processing_tasks[task_id]['message'] = '无法创建输出视频'
                cap.release()
                return
            
            frame_count = 0
            action_stats = {}
            
            while cap.isOpened():
                success, frame = cap.read()
                
                if not success:
                    break
                
                image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                image.flags.writeable = False
                results = self.hands.process(image)
                
                image.flags.writeable = True
                image = cv2.cvtColor(image, cv2.COLOR_RGB2BGR)
                
                if results.multi_hand_landmarks:
                    for idx, hand_landmarks in enumerate(results.multi_hand_landmarks):
                        # 绘制骨架
                        self.mp_drawing.draw_landmarks(
                            image,
                            hand_landmarks,
                            self.mp_hands.HAND_CONNECTIONS,
                            self.mp_drawing_styles.get_default_hand_landmarks_style(),
                            self.mp_drawing_styles.get_default_hand_connections_style()
                        )
                        
                        # 获取边界框
                        x, y, w, h = self.get_hand_bbox(hand_landmarks, image.shape)
                        
                        # 判断动作
                        action = self.get_hand_position_action(hand_landmarks, image.shape)
                        
                        # 绘制边界框
                        cv2.rectangle(image, (x, y), (x + w, y + h), (0, 255, 0), 2)
                        
                        # 绘制标签
                        handedness = results.multi_handedness[idx] if results.multi_handedness else None
                        if handedness:
                            hand_type = "左手" if handedness.classification[0].label == "Left" else "右手"
                            label = f"{hand_type}: {action}"
                        else:
                            label = action
                        
                        self.draw_chinese_text(image, label, (x, y), self.font)
                        
                        action_stats[action] = action_stats.get(action, 0) + 1
                
                out.write(image)
                
                frame_count += 1
                progress = int((frame_count / total_frames) * 100)
                processing_tasks[task_id]['progress'] = progress
                processing_tasks[task_id]['current_frame'] = frame_count
            
            cap.release()
            out.release()
            
            # 如果使用的是 mp4v 编码，尝试用 FFmpeg 重新编码为 H.264
            try:
                if shutil.which('ffmpeg'):
                    temp_output = output_path + '.temp.mp4'
                    os.rename(output_path, temp_output)
                    
                    # 使用 FFmpeg 转换为 H.264
                    cmd = [
                        'ffmpeg', '-i', temp_output,
                        '-c:v', 'libx264',
                        '-preset', 'fast',
                        '-crf', '23',
                        '-c:a', 'copy',
                        '-y',
                        output_path
                    ]
                    
                    result = subprocess.run(cmd, capture_output=True, text=True)
                    
                    if result.returncode == 0:
                        os.remove(temp_output)
                        print("[OK] FFmpeg 重新编码成功")
                    else:
                        # 如果转换失败，恢复原文件
                        os.rename(temp_output, output_path)
                        print("[ERROR] FFmpeg 转换失败，使用原始编码")
            except Exception as e:
                print(f"[WARNING] FFmpeg 转换失败: {e}")
            
            processing_tasks[task_id]['status'] = 'completed'
            processing_tasks[task_id]['progress'] = 100
            processing_tasks[task_id]['action_stats'] = action_stats
            processing_tasks[task_id]['output_file'] = output_path
            
        except Exception as e:
            processing_tasks[task_id]['status'] = 'error'
            processing_tasks[task_id]['message'] = str(e)


def allowed_file(filename):
    """检查文件扩展名"""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


@app.route('/')
def index():
    """主页"""
    return render_template('index.html')


@app.route('/api/system/check', methods=['GET'])
def check_system():
    """检查系统配置"""
    ffmpeg_available = shutil.which('ffmpeg') is not None
    
    return jsonify({
        'ffmpeg_available': ffmpeg_available,
        'message': 'FFmpeg 已安装' if ffmpeg_available else 'FFmpeg 未安装'
    })


@app.route('/api/upload', methods=['POST'])
def upload_video():
    """上传视频接口"""
    if 'video' not in request.files:
        return jsonify({'error': '没有上传文件'}), 400
    
    file = request.files['video']
    
    if file.filename == '':
        return jsonify({'error': '未选择文件'}), 400
    
    if not allowed_file(file.filename):
        return jsonify({'error': '不支持的文件格式'}), 400
    
    # 生成任务ID
    task_id = str(uuid.uuid4())
    
    # 保存上传的文件
    filename = secure_filename(file.filename)
    file_ext = filename.rsplit('.', 1)[1].lower()
    input_path = os.path.join(UPLOAD_FOLDER, f"{task_id}.{file_ext}")
    output_path = os.path.join(OUTPUT_FOLDER, f"{task_id}_annotated.mp4")
    
    file.save(input_path)
    
    # 创建任务
    processing_tasks[task_id] = {
        'status': 'pending',
        'progress': 0,
        'input_file': input_path,
        'output_file': output_path,
        'filename': filename
    }
    
    # 启动处理线程
    processor = VideoProcessor()
    thread = threading.Thread(
        target=processor.process_video,
        args=(input_path, output_path, task_id)
    )
    thread.start()
    
    return jsonify({
        'task_id': task_id,
        'message': '视频上传成功，开始处理'
    })


@app.route('/api/status/<task_id>', methods=['GET'])
def get_status(task_id):
    """获取任务状态"""
    if task_id not in processing_tasks:
        return jsonify({'error': '任务不存在'}), 404
    
    task = processing_tasks[task_id]
    response = {
        'task_id': task_id,
        'status': task['status'],
        'progress': task.get('progress', 0),
        'current_frame': task.get('current_frame', 0),
        'total_frames': task.get('total_frames', 0),
        'filename': task.get('filename', '')
    }
    
    if task['status'] == 'completed':
        response['action_stats'] = task.get('action_stats', {})
    
    if task['status'] == 'error':
        response['message'] = task.get('message', '处理出错')
    
    return jsonify(response)


@app.route('/api/preview/<task_id>', methods=['GET'])
def preview_video(task_id):
    """预览处理后的视频(在线播放)"""
    if task_id not in processing_tasks:
        return jsonify({'error': '任务不存在'}), 404
    
    task = processing_tasks[task_id]
    
    if task['status'] != 'completed':
        return jsonify({'error': '视频还未处理完成'}), 400
    
    output_file = task['output_file']
    
    if not os.path.exists(output_file):
        return jsonify({'error': '输出文件不存在'}), 404
    
    # 支持范围请求以实现视频搜索功能
    from flask import Response, request as flask_request
    
    def generate():
        with open(output_file, 'rb') as f:
            while True:
                chunk = f.read(1024 * 1024)  # 1MB chunks
                if not chunk:
                    break
                yield chunk
    
    response = Response(generate(), mimetype='video/mp4')
    response.headers['Accept-Ranges'] = 'bytes'
    response.headers['Content-Length'] = os.path.getsize(output_file)
    
    return response


@app.route('/api/download/<task_id>', methods=['GET'])
def download_video(task_id):
    """下载处理后的视频"""
    if task_id not in processing_tasks:
        return jsonify({'error': '任务不存在'}), 404
    
    task = processing_tasks[task_id]
    
    if task['status'] != 'completed':
        return jsonify({'error': '视频还未处理完成'}), 400
    
    output_file = task['output_file']
    
    if not os.path.exists(output_file):
        return jsonify({'error': '输出文件不存在'}), 404
    
    return send_file(
        output_file,
        as_attachment=True,
        download_name=f"{Path(task['filename']).stem}_annotated.mp4",
        mimetype='video/mp4'
    )


@app.route('/api/cleanup/<task_id>', methods=['DELETE'])
def cleanup_task(task_id):
    """清理任务文件"""
    if task_id not in processing_tasks:
        return jsonify({'error': '任务不存在'}), 404
    
    task = processing_tasks[task_id]
    
    # 删除文件
    try:
        if os.path.exists(task['input_file']):
            os.remove(task['input_file'])
        if os.path.exists(task['output_file']):
            os.remove(task['output_file'])
    except Exception as e:
        pass
    
    # 删除任务记录
    del processing_tasks[task_id]
    
    return jsonify({'message': '清理成功'})


if __name__ == '__main__':
    print("=" * 60)
    print("手部动作标注 Web 服务")
    print("=" * 60)
    print("\n服务地址: http://localhost:5000")
    print("支持格式: MP4, AVI, MOV, MKV")
    print("最大文件: 500MB")
    print("\n按 Ctrl+C 停止服务")
    print("=" * 60)
    
    app.run(debug=True, host='0.0.0.0', port=5000, threaded=True)
