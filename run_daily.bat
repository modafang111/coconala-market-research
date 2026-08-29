@echo off
setlocal EnableExtensions
REM ============================================================
REM 日次実行ラッパー
REM 想定配置: C:\M\Dev\coconala-market-research
REM この bat があるフォルダへ移動して実行します。
REM ============================================================

cd /d "%~dp0" || exit /b 1

if not exist "logs" mkdir "logs"

if exist ".venv\Scripts\activate.bat" (
  call ".venv\Scripts\activate.bat"
) else if exist "venv\Scripts\activate.bat" (
  call "venv\Scripts\activate.bat"
) else (
  echo [ERROR] 仮想環境がありません。先に setup.bat を実行してください. >> "logs\run_daily_missing_venv.log"
  echo [ERROR] 仮想環境がありません。先に setup.bat を実行してください.
  exit /b 1
)

for /f %%i in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMdd_HHmmss"') do set "TS=%%i"
set "LOG_FILE=logs\run_daily_%TS%.log"

echo [%DATE% %TIME%] start >> "%LOG_FILE%"
python main.py --mode once >> "%LOG_FILE%" 2>&1
set "EXITCODE=%ERRORLEVEL%"
echo [%DATE% %TIME%] exit %EXITCODE% >> "%LOG_FILE%"
exit /b %EXITCODE%
