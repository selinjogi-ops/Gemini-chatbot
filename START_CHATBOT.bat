@echo off
setlocal

REM Change to the project root directory where this script is located
cd /d "%~dp0"

echo ============================================================
echo   GJ Assistant - Silent Background Launcher
echo ============================================================
echo Project Directory: %CD%
echo.

if not exist ".venv\Scripts\pythonw.exe" (
    echo [ERROR] Python virtual environment not found at:
    echo         %CD%\.venv\Scripts\pythonw.exe
    echo.
    echo To set it up, open Command Prompt in this folder and run:
    echo   python -m venv .venv
    echo   .venv\Scripts\pip install -r requirements.txt
    echo.
    pause
    exit /b 1
)
echo [OK] Found virtual environment.

if not exist ".env" (
    echo.
    echo [WARNING] .env file was not found in %CD%.
    echo           Copy .env.example to .env and add GEMINI_API_KEY.
    echo.
) else (
    echo [OK] Found .env configuration file.
)

".venv\Scripts\pythonw.exe" -c "import socket, sys; s = socket.socket(); s.settimeout(1.5); rc = s.connect_ex(('127.0.0.1', 6379)); s.close(); sys.exit(0 if rc == 0 else 1)"
if errorlevel 1 (
    echo [INFO] Redis not detected on 127.0.0.1:6379 - caching disabled.
) else (
    echo [OK] Redis is running on 127.0.0.1:6379.
)

echo.
echo Starting backend and frontend silently in the background...
start "" /D "%CD%" ".venv\Scripts\pythonw.exe" -m uvicorn backend.main:app --host 127.0.0.1 --port 8001
start "" /D "%CD%" ".venv\Scripts\pythonw.exe" -m http.server 5500 --bind 127.0.0.1 --directory frontend

echo.
echo ============================================================
echo   GJ Assistant is running in the background (no windows)!
echo ============================================================
echo   Chatbot UI     : http://127.0.0.1:5500
echo   Backend API    : http://127.0.0.1:8001
echo   Backend Health : http://127.0.0.1:8001/health
echo   Swagger Docs   : http://127.0.0.1:8001/docs
echo.
echo   You can close this window now or run STOP_CHATBOT.bat later.
echo ============================================================
timeout /t 3 /nobreak >nul
