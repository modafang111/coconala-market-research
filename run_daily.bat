@echo off
setlocal EnableExtensions
REM ============================================================
REM 日次実行ラッパー
REM 配置場所の初期値は C:\M\Dev\coconala-market-research です。
REM 別フォルダに置いた場合は PROJECT_DIR を書き換えてください。
REM ============================================================

set "PROJECT_DIR=C:\M\Dev\coconala-market-research"
cd /d "%PROJECT_DIR%" || (
  echo [ERROR] Project directory not found: %PROJECT_DIR%
  exit /b 1
)

if not exist "logs" mkdir "logs"

if exist ".venv\Scripts\activate.bat" (
  call ".venv\Scripts\activate.bat"
) else if exist "venv\Scripts\activate.bat" (
  call "venv\Scripts\activate.bat"
)

for /f %%i in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMdd_HHmmss"') do set "TS=%%i"
set "LOG_FILE=logs\run_daily_%TS%.log"

echo [%DATE% %TIME%] start >> "%LOG_FILE%"
python main.py --mode once >> "%LOG_FILE%" 2>&1
set "EXITCODE=%ERRORLEVEL%"
echo [%DATE% %TIME%] exit %EXITCODE% >> "%LOG_FILE%"
exit /b %EXITCODE%
