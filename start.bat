@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo.
echo  ESP32 AIOT Tutor - Starting...
echo.
uv run python -m tutor %*
if errorlevel 1 (
    echo.
    echo  App exited with error. See message above.
    pause
)
