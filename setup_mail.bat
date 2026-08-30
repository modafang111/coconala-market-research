@echo off
echo setup_mail.bat started
set "PS1=%~dp0scripts\setup_mail.ps1"
if not exist "%PS1%" (
  echo ERROR: scripts\setup_mail.ps1 not found
  pause
  exit /b 1
)
powershell -NoProfile -ExecutionPolicy Bypass -File "%PS1%"
set "ERR=%ERRORLEVEL%"
exit /b %ERR%
