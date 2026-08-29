@echo off
setlocal EnableExtensions
REM 手動実行。先に setup.bat を一度実行してください。
REM 想定配置: C:\M\Dev\coconala-market-research

cd /d "%~dp0" || exit /b 1

if not exist ".venv\Scripts\activate.bat" (
  echo [ERROR] 仮想環境がありません。先に setup.bat を実行してください。
  exit /b 1
)

if not exist "logs" mkdir "logs"
call ".venv\Scripts\activate.bat"

for /f %%i in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMdd_HHmmss"') do set "TS=%%i"
python main.py --mode once %* >> "logs\run_%TS%.log" 2>&1
set "EXITCODE=%ERRORLEVEL%"
type "logs\run_%TS%.log"
exit /b %EXITCODE%
