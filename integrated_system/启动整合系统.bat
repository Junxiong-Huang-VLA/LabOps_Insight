@echo off
chcp 65001 >nul
echo.
echo ╔════════════════════════════════════════════════════════╗
echo ║                                                        ║
echo ║           🎬 整合视频分析系统 v2.0                    ║
echo ║                                                        ║
echo ╚════════════════════════════════════════════════════════╝
echo.
echo [启动中] 正在启动整合视频分析服务...
echo.

cd /d "%~dp0"

echo [信息] 工作目录: %cd%
echo [信息] 服务端口: 5000
echo.
echo ----------------------------------------
echo   系统功能
echo ----------------------------------------
echo   ✅ 手部动作识别（MediaPipe）
echo       - 21点骨架可视化
echo       - 10+种手势识别
echo       - 位置判断
echo       - 动作统计
echo.
echo   ✅ AI场景理解（豆包）
echo       - 智能关键帧提取
echo       - 详细场景描述
echo       - 操作步骤分析
echo       - 环境细节识别
echo.
echo   ✅ PDF报告生成
echo       - 专业报告格式
echo       - 手势统计图表
echo       - 关键帧截图
echo       - 整合分析总结
echo.
echo   ✅ 标注视频输出
echo       - 骨架线标注
echo       - 手势文字标签
echo       - 边界框显示
echo.
echo ----------------------------------------
echo   使用步骤
echo ----------------------------------------
echo   1. 等待服务启动完成
echo   2. 浏览器自动打开: http://localhost:5000
echo   3. 上传视频文件
echo   4. 选择需要的分析功能
echo   5. 点击"开始分析"
echo   6. 等待处理完成
echo   7. 下载分析结果
echo.
echo ========================================
echo.

REM 检查依赖
python -c "import flask, mediapipe, cv2, reportlab" 2>nul
if errorlevel 1 (
    echo [警告] 检测到缺少依赖包
    echo.
    echo 正在安装依赖...
    pip install -r requirements.txt
    echo.
    if errorlevel 1 (
        echo [错误] 依赖安装失败！
        echo.
        echo 请手动运行: pip install -r requirements.txt
        echo.
        pause
        exit /b 1
    )
)

REM 启动服务
echo [启动] 正在启动Flask服务...
echo.

python app_integrated.py

if errorlevel 1 (
    echo.
    echo [错误] 启动失败！
    echo.
    echo 可能的原因：
    echo 1. Python 未安装或不在 PATH 中
    echo 2. 缺少依赖包
    echo 3. 端口 5000 被占用
    echo.
    echo 解决方法：
    echo 1. 检查环境: python --version
    echo 2. 安装依赖: pip install -r requirements.txt
    echo 3. 检查端口: netstat -ano ^| findstr :5000
    echo.
    pause
) else (
    echo.
    echo [提示] 服务已停止
    echo.
    pause
)
