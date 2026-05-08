@echo off
chcp 65001 >nul
setlocal EnableDelayedExpansion
cd /d "%~dp0"

set LOG=%~dp0setup.log
echo ========================================== > "%LOG%"
echo ESP32 AIOT Tutor - Setup Log >> "%LOG%"
echo Started: %date% %time% >> "%LOG%"
echo ========================================== >> "%LOG%"

cls
echo.
echo  =====================================================
echo   ESP32 AIOT Tutor - 自動安裝精靈
echo   ESP32 AIOT Tutor - Auto Setup Wizard
echo  =====================================================
echo.

REM ============================================================
REM [1/7] 檢查 Windows 版本
REM ============================================================
echo  [1/7] 檢查 Windows 版本 / Checking Windows version ...
ver | findstr /i "10\.0\." >nul
if errorlevel 1 (
    echo        [WARN] Not Windows 10 / 11. Continue at your own risk.
) else (
    echo        [OK] Windows 10 / 11 detected.
)
echo.

REM ============================================================
REM [2/7] 檢查 Python 3.11+
REM ============================================================
echo  [2/7] 檢查 Python 3.11+ / Checking Python ...
where python >nul 2>&1
if errorlevel 1 goto :install_python

for /f "tokens=2" %%i in ('python --version 2^>^&1') do set PYVER=%%i
echo        Found Python !PYVER!
python -c "import sys; sys.exit(0 if sys.version_info >= (3,11) else 1)" >nul 2>&1
if errorlevel 1 goto :install_python
echo        [OK] Python !PYVER! ^>= 3.11
goto :step3

:install_python
echo        Python 3.11+ not found. Installing via winget ...
where winget >nul 2>&1
if errorlevel 1 (
    echo        [ERROR] winget not available. Please install Python 3.11+ manually:
    echo                https://www.python.org/downloads/
    pause
    exit /b 1
)
winget install -e --id Python.Python.3.12 --accept-source-agreements --accept-package-agreements >> "%LOG%" 2>&1
if errorlevel 1 (
    echo        [ERROR] Python install failed. See setup.log
    pause
    exit /b 1
)
echo        [OK] Python installed. You may need to reopen this window.
echo.

:step3
REM ============================================================
REM [3/7] 檢查 / 安裝 uv
REM ============================================================
echo  [3/7] 檢查 / 安裝 uv / Checking uv ...
where uv >nul 2>&1
if errorlevel 1 (
    echo        Installing uv ...
    powershell -ExecutionPolicy Bypass -c "irm https://astral.sh/uv/install.ps1 | iex" >> "%LOG%" 2>&1
    if errorlevel 1 (
        echo        [ERROR] uv install failed. See setup.log
        pause
        exit /b 1
    )
    REM Refresh PATH
    set "PATH=%USERPROFILE%\.local\bin;%PATH%"
)
echo        [OK] uv ready.
echo.

REM ============================================================
REM [4/7] uv sync 安裝所有套件
REM ============================================================
echo  [4/7] 安裝 Python 套件 / Installing Python packages ...
echo        ^(this may take 1-2 minutes^)
uv sync >> "%LOG%" 2>&1
if errorlevel 1 (
    echo        [ERROR] uv sync failed. See setup.log
    pause
    exit /b 1
)
echo        [OK] All packages installed.
echo.

REM ============================================================
REM [5/7] ESP32 驅動 + 韌體（呼叫姊妹 repo 的 check_env.ps1）
REM ============================================================
echo  [5/7] ESP32 驅動 + 韌體 / ESP32 driver + firmware ...
set CHECK_ENV=%~dp0..\esp32_11402AIOT\tools\check_env.ps1
if exist "%CHECK_ENV%" (
    powershell -ExecutionPolicy Bypass -File "%CHECK_ENV%" -Fix
    if errorlevel 1 (
        echo        [WARN] check_env.ps1 reported issues. See its output above.
        echo               You can re-run this step later.
    ) else (
        echo        [OK] ESP32 ready.
    )
) else (
    echo        [WARN] check_env.ps1 not found at %CHECK_ENV%
    echo               Skip - you can flash firmware manually later.
)
echo.

REM ============================================================
REM [6/7] AI 金鑰設定
REM ============================================================
echo  [6/7] AI 金鑰設定 / AI key setup ...
if not exist "%~dp0.env" (
    copy "%~dp0.env.example" "%~dp0.env" >nul
)
echo        .env 檔案已建立。請開啟 .env 填入您的 API Key：
echo        Created .env file. Please open it and fill in your API key:
echo.
echo        Anthropic: https://console.anthropic.com/
echo        OpenAI:    https://platform.openai.com/api-keys
echo        Gemini:    https://aistudio.google.com/apikey
echo.
echo        ^(Press any key to open .env in Notepad ^)
pause >nul
notepad "%~dp0.env"
echo.

REM ============================================================
REM [7/7] 煙霧測試
REM ============================================================
echo  [7/7] 煙霧測試 / Smoke test ...
uv run pytest tests/test_workflow.py -q >> "%LOG%" 2>&1
if errorlevel 1 (
    echo        [WARN] Some tests failed. See setup.log.
    echo               App may still work - try start.bat.
) else (
    echo        [OK] All tests passed.
)
echo.

echo  =====================================================
echo   ✅ 全部完成 / Setup complete!
echo   按任意鍵啟動 App / Press any key to launch the app.
echo  =====================================================
pause >nul
call "%~dp0start.bat"
