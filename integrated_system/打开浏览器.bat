@echo off
chcp 65001 >nul
echo.
echo ============================================================
echo   整合系统 - 自动打开浏览器
echo ============================================================
echo.

REM 检查后端是否运行
curl -s http://localhost:5000/api/health >nul 2>&1
if errorlevel 1 (
    echo [错误] 后端服务未运行！
    echo.
    echo 请先运行: 启动整合系统.bat
    echo.
    pause
    exit /b 1
)

echo [OK] 后端服务正在运行
echo.
echo [打开] 正在打开浏览器...
echo.
echo 地址: http://localhost:5000
echo.

REM 打开默认浏览器
start http://localhost:5000

echo.
echo ============================================================
echo   浏览器已打开
echo ============================================================
echo.
echo 提示：
echo - 不要直接打开HTML文件
echo - 必须通过 http://localhost:5000 访问
echo - 如果页面无法访问，请检查后端服务
echo.
pause
