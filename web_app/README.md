# 手部动作标注 Web 应用

## 🚀 快速启动

### 1. 安装依赖
```bash
cd web_app
pip install -r requirements.txt
```

### 2. 启动服务
```bash
python app.py
```

### 3. 打开浏览器
访问：http://localhost:5000

## 📖 使用说明

1. **上传视频**
   - 点击上传区域或拖拽视频文件
   - 支持格式：MP4, AVI, MOV, MKV
   - 最大文件：500MB

2. **自动处理**
   - 实时显示处理进度
   - 显示当前帧数/总帧数

3. **下载结果**
   - 查看动作统计
   - 下载标注后的视频

## 🎯 功能特性

- ✅ 拖拽上传视频
- ✅ 实时进度显示
- ✅ 手部骨架标注
- ✅ 边界框绘制
- ✅ 动作识别（左右位置判断）
- ✅ 动作统计报告
- ✅ 一键下载结果

## 📁 项目结构

```
web_app/
├── app.py              # Flask 后端服务
├── requirements.txt    # Python 依赖
├── templates/
│   └── index.html      # 前端页面
├── uploads/           # 上传文件临时目录
└── outputs/           # 处理结果输出目录
```

## 🔧 API 接口

### 上传视频
```
POST /api/upload
Content-Type: multipart/form-data
Body: video file
```

### 查询状态
```
GET /api/status/{task_id}
```

### 下载结果
```
GET /api/download/{task_id}
```

## ⚙️ 配置说明

在 `app.py` 中可以修改：

```python
MAX_FILE_SIZE = 500 * 1024 * 1024  # 最大文件大小
ALLOWED_EXTENSIONS = {'mp4', 'avi', 'mov', 'mkv'}  # 支持格式
```

## 🌐 部署说明

### 开发环境
```bash
python app.py
```

### 生产环境（使用 Gunicorn）
```bash
pip install gunicorn
gunicorn -w 4 -b 0.0.0.0:5000 app:app
```

## 📝 注意事项

1. 首次运行会自动下载 MediaPipe 模型(约50MB)
2. 处理大视频可能需要较长时间
3. 建议在服务器环境下部署以获得更好性能
4. 生产环境建议使用 Nginx 反向代理
5. **推荐安装 FFmpeg** 以获得更好的视频编码兼容性

## 🎬 视频编码优化 (重要!)

### 为什么需要 FFmpeg?

生成的视频需要 H.264 编码才能在浏览器中完美播放。如果没有 FFmpeg,系统会使用 OpenCV 的默认编码器,可能导致视频无法在浏览器中正确显示。

### 安装 FFmpeg (强烈推荐)

#### Windows:
1. 下载: https://ffmpeg.org/download.html
2. 解压到 `C:\ffmpeg`
3. 添加 `C:\ffmpeg\bin` 到系统 PATH
4. 重启服务

#### Linux:
```bash
sudo apt install ffmpeg  # Ubuntu/Debian
sudo yum install ffmpeg  # CentOS/RHEL
```

#### Mac:
```bash
brew install ffmpeg
```

### 验证安装:
```bash
ffmpeg -version
```

### 工作原理:

1. **有 FFmpeg**: 自动使用 H.264 编码,所有浏览器完美兼容 ✅
2. **无 FFmpeg**: 尝试使用 OpenCV H.264 编码器,可能不可用 ⚠️
3. **兜底方案**: 使用 mp4v 编码,部分浏览器不支持 ❌

详细说明请查看: `视频编码问题说明.md`

## 🐛 常见问题

**Q: 上传失败?**
A: 检查文件大小是否超过限制,格式是否支持

**Q: 处理很慢?**
A: 处理速度取决于视频分辨率和长度,1080p视频约0.5倍速

**Q: 中文显示乱码?**
A: 确保系统已安装中文字体(微软雅黑/宋体/黑体)

**Q: 生成的视频无法在浏览器中播放? (新增)**
A: 请安装 FFmpeg! 这是最常见的问题。安装后重启服务即可解决。

**Q: 视频可以下载但无法在线预览?**
A: 同样需要 FFmpeg。或者下载后用本地播放器(如VLC)观看。
