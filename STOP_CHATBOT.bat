@echo off
setlocal

echo Stopping GJ Assistant background servers (ports 5500 and 8001)...

for %%P in (5500 8001) do (
    for /f "tokens=5" %%A in ('netstat -ano ^| findstr /R ":%%P .*LISTENING"') do (
        taskkill /F /PID %%A >nul 2>&1
    )
)

echo [OK] Stopped servers on ports 5500 and 8001.
timeout /t 2 /nobreak >nul
