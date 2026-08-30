@echo off
setlocal EnableExtensions
REM Daily runner. Default schedule: 02:00 (outside business hours).
REM Install folder: D:\Dev\coconala-market-research

cd /d "%~dp0" || exit /b 1

if not exist "logs" mkdir "logs"

if exist ".venv\Scripts\activate.bat" (
  call ".venv\Scripts\activate.bat"
) else if exist "venv\Scripts\activate.bat" (
  call "venv\Scripts\activate.bat"
) else (
  echo ERROR: venv not found. Run first_run first. >> "logs\run_daily_missing_venv.log"
  exit /b 1
)

for /f %%i in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMdd_HHmmss"') do set "TS=%%i"
set "LOG_FILE=logs\run_daily_%TS%.log"

echo [%DATE% %TIME%] start >> "%LOG_FILE%"
python main.py --mode once --live --fetch-details --max-pages 1 --max-items 20 >> "%LOG_FILE%" 2>&1
set "EXITCODE=%ERRORLEVEL%"
echo [%DATE% %TIME%] exit %EXITCODE% >> "%LOG_FILE%"
exit /b %EXITCODE%
