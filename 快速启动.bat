@echo off
title Quick Start - Integrated System

echo ========================================
echo   Integrated Video Analysis System
echo   Quick Start
echo ========================================
echo.

python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python not found
    pause
    exit /b 1
)

echo Starting integrated system...
cd integrated_system
start "Integrated System Server" python app_integrated.py

timeout /t 3 >nul

echo Opening web interface...
start "" "http://localhost:5001/"

echo.
echo ========================================
echo   System Started!
echo   Web Interface: http://localhost:5001
echo ========================================
echo.
echo Features:
echo   - Hand Detection (MediaPipe)
echo   - AI Analysis (Doubao AI)
echo   - PDF Report Generation
echo   - Step Sequence Check
echo.
echo TIP: Close 'Integrated System Server' window to stop
echo.

pause
