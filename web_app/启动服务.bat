@echo off
chcp 65001 >nul
echo ========================================
echo 手部动作标注 Web 服务启动器
echo ========================================
echo.

cd /d "%~dp0"

echo [1/4] 检查 FFmpeg 编码器...
where ffmpeg >nul 2>nul
if errorlevel 1 (
    echo [警告] FFmpeg 未安装 - 视频可能无法在浏览器播放
    echo [提示] 运行 "检查FFmpeg.bat" 查看安装说明
) else (
    echo [OK] FFmpeg 已安装 - 视频将使用 H.264 编码
)

echo.
echo [2/4] 检查 Python 依赖...
python -c "import flask" 2>nul
if errorlevel 1 (
    echo 正在安装依赖包...
    pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
)

echo.
echo [3/4] 创建必要文件夹...
if not exist uploads mkdir uploads
if not exist outputs mkdir outputs

echo.
echo [4/4] 启动服务...
echo.
echo ========================================
echo 服务地址: http://localhost:5000
echo 按 Ctrl+C 停止服务
echo ========================================
echo.

python app.py

pause
