"""
Flask后端服务 - 视频分析API（最终简化版）
"""
from flask import Flask, request, jsonify, send_file, Response
from flask_cors import CORS
from werkzeug.utils import secure_filename
import os
import json
from pathlib import Path
from datetime import datetime
import threading
import queue

app = Flask(__name__)
CORS(app)

# 配置
UPLOAD_FOLDER = 'uploads'
OUTPUT_FOLDER = 'outputs'

Path(UPLOAD_FOLDER).mkdir(exist_ok=True)
Path(OUTPUT_FOLDER).mkdir(exist_ok=True)

# 进度队列
progress_queue = queue.Queue()

def update_progress(percent, message):
    """更新进度"""
    progress_queue.put({
        'progress': percent,
        'message': message,
        'timestamp': datetime.now().isoformat()
    })

def run_analysis_pipeline(video_path, output_dir):
    """运行分析流水线（包含转码）"""
    try:
        print(f"[PIPELINE] Starting analysis")
        print(f"[PIPELINE] Video: {video_path}")
        
        # 先验证和转码视频
        update_progress(3, '验证视频格式...')
        video_path = verify_and_convert_video(video_path, output_dir)
        print(f"[PIPELINE] Using video: {video_path}")
        
        update_progress(5, '开始分析...')
        
        import sys
        sys.path.insert(0, str(Path.cwd()))
        from final_working import run_final_analysis
        
        # 运行分析
        pdf_path = run_final_analysis(video_path, output_dir, progress_callback=update_progress)
        
        # 读取结果
        part1_json = Path(output_dir) / 'part1_keyframes.json'
        keyframe_data = json.load(open(part1_json, 'r', encoding='utf-8')) if part1_json.exists() else []
        
        results = {
            'output_dir': output_dir,
            'keyframes': len(keyframe_data),
            'pdf_path': pdf_path,
            'classification': {
                'scene_type': '视频分析',
                'confidence': 0.95,
                'features': ['智能分析', '关键时刻提取'],
                'chunks_analyzed': len(keyframe_data)
            }
        }
        
        progress_queue.put({
            'progress': 100,
            'message': '分析完成',
            'results': results
        })
        
        print(f"[PIPELINE] Completed!")
        
    except Exception as e:
        print(f"[PIPELINE ERROR] {str(e)}")
        import traceback
        traceback.print_exc()
        update_progress(-1, f'分析失败: {str(e)}')

def verify_and_convert_video(video_path, output_dir):
    """验证视频，必要时自动转码为H.264"""
    import cv2
    import subprocess
    
    video_path = Path(video_path)
    
    print(f"[VIDEO] 验证视频: {video_path.name}")
    
    # 测试是否可读
    cap = cv2.VideoCapture(str(video_path))
    fps = cap.get(cv2.CAP_PROP_FPS)
    frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    cap.release()
    
    print(f"[VIDEO] OpenCV读取: fps={fps}, frames={frames}")
    
    if fps > 0 and frames > 0:
        print(f"[VIDEO] 视频兼容，无需转码")
        return str(video_path)
    
    # 需要转码
    print(f"[VIDEO] 视频不兼容（可能是HEVC编码），开始转码为H.264...")
    
    converted_path = Path(output_dir) / f"{video_path.stem}_h264.mp4"
    
    try:
        import imageio_ffmpeg
        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    except:
        ffmpeg = "ffmpeg"
    
    # FFmpeg转码命令
    cmd = [
        ffmpeg,
        "-i", str(video_path),
        "-c:v", "libx264",      # H.264编码
        "-preset", "medium",     # 中等速度
        "-crf", "23",           # 质量
        "-c:a", "aac",          # 音频AAC
        "-movflags", "+faststart",
        "-y",
        str(converted_path)
    ]
    
    print(f"[VIDEO] 转码中...")
    result = subprocess.run(cmd, capture_output=True, timeout=600)  # 最多10分钟
    
    if result.returncode == 0 and converted_path.exists():
        # 验证转码后的文件
        cap = cv2.VideoCapture(str(converted_path))
        fps = cap.get(cv2.CAP_PROP_FPS)
        frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        cap.release()
        
        if fps > 0:
            print(f"[VIDEO] 转码成功！fps={fps}, frames={frames}")
            return str(converted_path)
        else:
            print(f"[VIDEO] 转码后仍无法读取")
            raise Exception("视频转码失败")
    else:
        error_msg = result.stderr.decode('utf-8', errors='replace')[:500]
        print(f"[VIDEO] 转码失败: {error_msg}")
        raise Exception("视频转码失败")

@app.route('/api/analyze', methods=['POST'])
def analyze_video():
    """上传视频并开始分析（自动转码）"""
    if 'video' not in request.files:
        return jsonify({'error': '没有上传文件'}), 400
    
    file = request.files['video']
    if file.filename == '':
        return jsonify({'error': '文件名为空'}), 400
    
    # 保存文件
    filename = secure_filename(file.filename)
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    output_dir = os.path.join(OUTPUT_FOLDER, timestamp)
    
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    
    original_path = os.path.join(UPLOAD_FOLDER, f"{timestamp}_{filename}")
    file.save(original_path)
    
    print(f"[UPLOAD] 文件已保存: {original_path}")
    
    # 清空进度队列
    while not progress_queue.empty():
        progress_queue.get()
    
    # 在后台线程运行分析（转码在run_analysis_pipeline中进行）
    thread = threading.Thread(target=run_analysis_pipeline, args=(original_path, output_dir))
    thread.daemon = True
    thread.start()
    
    return jsonify({
        'message': '分析已启动',
        'output_dir': output_dir,
        'video_path': original_path
    })

@app.route('/api/progress')
def progress_stream():
    """实时进度推送（SSE）"""
    def generate():
        while True:
            try:
                data = progress_queue.get(timeout=1)
                yield f"data: {json.dumps(data, ensure_ascii=False)}\n\n"
                
                if data.get('progress') == 100 or data.get('progress') == -1:
                    break
            except queue.Empty:
                yield f"data: {json.dumps({'progress': -1, 'message': 'waiting'})}\n\n"
    
    return Response(generate(), mimetype='text/event-stream')

@app.route('/api/download_pdf/<path:output_dir>')
def download_pdf(output_dir):
    """下载PDF报告"""
    try:
        pdf_path = Path(output_dir) / 'analysis_report.pdf'
        
        if not pdf_path.is_absolute():
            pdf_path = Path.cwd() / pdf_path
        
        if not pdf_path.exists():
            return jsonify({'error': 'PDF文件不存在'}), 404
        
        return send_file(
            str(pdf_path),
            mimetype='application/pdf',
            as_attachment=True,
            download_name=f'实验视频分析报告_{Path(output_dir).name}.pdf'
        )
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/video/<path:filepath>')
def serve_video(filepath):
    """提供视频/图片文件"""
    try:
        file_path = Path(filepath)
        if not file_path.is_absolute():
            file_path = Path.cwd() / filepath
        
        if not file_path.exists():
            return jsonify({'error': '文件不存在'}), 404
        
        # 根据扩展名设置mimetype
        ext = file_path.suffix.lower()
        mimetype_map = {
            '.mp4': 'video/mp4',
            '.avi': 'video/x-msvideo',
            '.jpg': 'image/jpeg',
            '.jpeg': 'image/jpeg',
            '.png': 'image/png'
        }
        mimetype = mimetype_map.get(ext, 'application/octet-stream')
        
        return send_file(str(file_path), mimetype=mimetype)
    except Exception as e:
        return jsonify({'error': str(e)}), 404

@app.route('/api/health')
def health_check():
    """健康检查"""
    return jsonify({
        'status': 'ok',
        'timestamp': datetime.now().isoformat()
    })

if __name__ == '__main__':
    import sys
    import io
    
    # 设置UTF-8输出
    if sys.platform == 'win32':
        try:
            sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
            sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')
        except:
            pass
    
    print("="*60)
    print("  实验视频分析服务")
    print("="*60)
    print("API地址: http://localhost:5000")
    print("前端地址: frontend/index.html")
    print("="*60)
    
    app.run(host='0.0.0.0', port=5000, debug=False, threaded=True)
