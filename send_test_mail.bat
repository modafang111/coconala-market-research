@echo off
setlocal EnableExtensions
REM Send one test notification via the shared cloud-agent-sync helper.
cd /d "%~dp0" || exit /b 1
if not exist ".venv\Scripts\python.exe" (
  echo ERROR: venv not found. Run the first-run installer again.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" main.py --send-test-mail
set "ERR=%ERRORLEVEL%"
echo.
echo Finished with exit code %ERR%
pause
exit /b %ERR%
