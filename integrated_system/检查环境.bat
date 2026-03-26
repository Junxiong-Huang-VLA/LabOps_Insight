@echo off
chcp 65001 >nul
echo.
echo ╔════════════════════════════════════════════════════════╗
echo ║                                                        ║
echo ║           整合系统 - 环境检查                          ║
echo ║                                                        ║
echo ╚════════════════════════════════════════════════════════╝
echo.

cd /d "%~dp0integrated_system"

echo [检查] 正在检查系统环境...
echo.

REM 检查Python
echo [1/6] 检查 Python...
python --version 2>nul
if errorlevel 1 (
    echo     ❌ Python 未安装或不在 PATH 中
    echo.
    set /a errors+=1
) else (
    echo     ✅ Python 已安装
    echo.
)

REM 检查Flask
echo [2/6] 检查 Flask...
python -c "import flask; print('    ✅ Flask', flask.__version__)" 2>nul
if errorlevel 1 (
    echo     ❌ Flask 未安装
    echo.
    set /a errors+=1
) else (
    echo.
)

REM 检查MediaPipe
echo [3/6] 检查 MediaPipe...
python -c "import mediapipe; print('    ✅ MediaPipe', mediapipe.__version__)" 2>nul
if errorlevel 1 (
    echo     ❌ MediaPipe 未安装 ^(手部识别功能不可用^)
    echo.
    set /a errors+=1
) else (
    echo.
)

REM 检查OpenCV
echo [4/6] 检查 OpenCV...
python -c "import cv2; print('    ✅ OpenCV', cv2.__version__)" 2>nul
if errorlevel 1 (
    echo     ❌ OpenCV 未安装
    echo.
    set /a errors+=1
) else (
    echo.
)

REM 检查ReportLab
echo [5/6] 检查 ReportLab...
python -c "import reportlab; print('    ✅ ReportLab', reportlab.Version)" 2>nul
if errorlevel 1 (
    echo     ❌ ReportLab 未安装 ^(PDF生成功能不可用^)
    echo.
    set /a errors+=1
) else (
    echo.
)

REM 检查OpenAI
echo [6/6] 检查 OpenAI...
python -c "import openai; print('    ✅ OpenAI SDK 已安装')" 2>nul
if errorlevel 1 (
    echo     ❌ OpenAI SDK 未安装 ^(AI分析功能不可用^)
    echo.
    set /a errors+=1
) else (
    echo.
)

echo ════════════════════════════════════════════════════════
echo.

if defined errors (
    echo [结果] ❌ 发现 %errors% 个问题
    echo.
    echo [建议] 请运行以下命令安装缺少的依赖：
    echo.
    echo     pip install -r requirements.txt
    echo.
    echo 或逐个安装：
    echo     pip install flask flask-cors
    echo     pip install opencv-python
    echo     pip install mediapipe
    echo     pip install reportlab
    echo     pip install openai
    echo.
    
    set /p install="是否现在安装所有依赖？[Y/N]: "
    if /i "%install%"=="Y" (
        echo.
        echo [安装] 正在安装依赖...
        echo.
        pip install -r requirements.txt
        if errorlevel 1 (
            echo.
            echo [错误] 安装失败！请检查网络连接或手动安装。
            echo.
        ) else (
            echo.
            echo [成功] 所有依赖已安装！
            echo.
            echo 现在可以运行：启动整合系统.bat
            echo.
        )
    )
) else (
    echo [结果] ✅ 所有依赖都已安装！
    echo.
    echo [提示] 系统已就绪，可以运行：
    echo.
    echo     启动整合系统.bat
    echo.
    echo 或直接运行：
    echo.
    echo     python app_integrated.py
    echo.
)

echo ════════════════════════════════════════════════════════
echo.

REM 检查文件
echo [额外检查] 核心文件...
echo.

if exist "app_integrated.py" (
    echo ✅ app_integrated.py
) else (
    echo ❌ app_integrated.py 缺失！
)

if exist "integrated_pdf_generator.py" (
    echo ✅ integrated_pdf_generator.py
) else (
    echo ❌ integrated_pdf_generator.py 缺失！
)

if exist "templates\integrated_index.html" (
    echo ✅ templates\integrated_index.html
) else (
    echo ❌ templates\integrated_index.html 缺失！
)

if exist "requirements.txt" (
    echo ✅ requirements.txt
) else (
    echo ❌ requirements.txt 缺失！
)

echo.
echo ════════════════════════════════════════════════════════
echo.

REM 端口检查
echo [端口检查] 检查端口 5000 是否被占用...
echo.

netstat -ano | findstr :5000 >nul 2>&1
if errorlevel 1 (
    echo ✅ 端口 5000 可用
) else (
    echo ⚠️  端口 5000 已被占用
    echo.
    echo 如需使用，请：
    echo 1. 关闭占用端口的程序
    echo 2. 或修改 app_integrated.py 中的端口号
    echo.
    netstat -ano | findstr :5000
)

echo.
echo ════════════════════════════════════════════════════════
echo.

REM FFmpeg检查
echo [可选] 检查 FFmpeg ^(用于视频编码优化^)...
echo.

ffmpeg -version >nul 2>&1
if errorlevel 1 (
    echo ⚠️  FFmpeg 未安装
    echo.
    echo FFmpeg不是必需的，但强烈推荐安装以获得最佳视频兼容性。
    echo.
    echo 安装方法：
    echo 1. 下载：https://ffmpeg.org/download.html
    echo 2. 解压到 C:\ffmpeg
    echo 3. 添加 C:\ffmpeg\bin 到系统 PATH
    echo.
) else (
    echo ✅ FFmpeg 已安装
    ffmpeg -version 2>nul | findstr "ffmpeg version"
)

echo.
echo ════════════════════════════════════════════════════════
echo.
echo [总结] 环境检查完成！
echo.

if not defined errors (
    echo 🎉 系统已就绪，可以开始使用！
    echo.
    echo 快速启动：
    echo     1. 运行：启动整合系统.bat
    echo     2. 浏览器访问：http://localhost:5000
    echo     3. 上传视频，选择功能，开始分析！
    echo.
) else (
    echo ⚠️  请先解决上述问题，然后重新运行此脚本。
    echo.
)

pause
