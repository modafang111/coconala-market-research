@echo off
echo Live fetch starting
echo Folder: C:\Dev\coconala-market-research
echo Interval: 5 seconds
echo Max 1 page per keyword, max 20 items
echo This takes several minutes. Leave this window open.
echo.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo ERROR: venv not found. Run the first-run installer again.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" main.py --mode once --live --fetch-details --max-pages 1 --max-items 20 --keywords "WordPress,SEO,ChatGPT,Python,Canva"
set "ERR=%ERRORLEVEL%"
echo.
echo Finished with exit code %ERR%
echo Reports: %CD%\reports
echo CSV:     %CD%\data\processed
pause
exit /b %ERR%
