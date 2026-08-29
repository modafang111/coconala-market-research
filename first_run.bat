@echo off
echo first_run.bat started
echo Downloading PowerShell installer...
set "PS1=%TEMP%\coconala_first_run.ps1"
powershell -NoProfile -ExecutionPolicy Bypass -Command "Invoke-WebRequest -UseBasicParsing -Uri 'https://raw.githubusercontent.com/modafang111/coconala-market-research/cursor/coconala-market-research-mvp-8bd2/scripts/first_run.ps1' -OutFile ($env:TEMP + '\coconala_first_run.ps1')"
if not exist "%PS1%" (
  echo ERROR: could not download first_run.ps1
  pause
  exit /b 1
)
echo Running installer. This can take a few minutes.
powershell -NoProfile -ExecutionPolicy Bypass -File "%PS1%"
set "ERR=%ERRORLEVEL%"
echo.
echo Finished with exit code %ERR%
pause
exit /b %ERR%
