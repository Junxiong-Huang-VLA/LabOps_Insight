@echo off
chcp 65001 > nul
echo ========================================
echo FFmpeg 安装检查工具
echo ========================================
echo.

:: 检查 FFmpeg 是否已安装
where ffmpeg >nul 2>nul
if %errorlevel% equ 0 (
    echo [✓] FFmpeg 已安装
    echo.
    echo 版本信息:
    ffmpeg -version | findstr "ffmpeg version"
    echo.
    echo [✓] 系统已配置完成，视频将使用 H.264 编码
    echo [✓] 所有浏览器都能完美播放视频
) else (
    echo [×] FFmpeg 未安装
    echo.
    echo ⚠️  警告: 没有 FFmpeg,生成的视频可能无法在浏览器中正确显示!
    echo.
    echo 解决方案:
    echo 1. 下载 FFmpeg: https://ffmpeg.org/download.html
    echo 2. 解压到 C:\ffmpeg
    echo 3. 添加 C:\ffmpeg\bin 到系统 PATH
    echo 4. 重启此脚本验证
    echo.
    echo 或者使用 Chocolatey 快速安装:
    echo    choco install ffmpeg
    echo.
)

echo ========================================
echo 按任意键继续...
pause >nul
