@echo off
setlocal
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python not found.
    pause
    exit /b 1
)

echo Starting Hikvision monitor...
echo URL: http://127.0.0.1:8000
echo.
python main.py

