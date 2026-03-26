@echo off
chcp 65001 >nul
echo.
echo ============================================================
echo   重启整合系统服务
echo ============================================================
echo.

echo [步骤1] 关闭现有服务...
echo.
echo 请按 Ctrl+C 关闭正在运行的服务窗口
echo 或者直接关闭命令行窗口
echo.
pause

echo.
echo [步骤2] 等待端口释放...
timeout /t 3 >nul

echo.
echo [步骤3] 启动新服务...
echo.

cd /d "%~dp0"
call "启动整合系统.bat"
