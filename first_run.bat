@echo off
echo first_run.bat started
echo.
setlocal EnableExtensions EnableDelayedExpansion
REM ============================================================
REM 初回実行（フォルダがなくても使える）
REM
REM 使い方:
REM   1. この first_run.bat をデスクトップなど任意の場所に保存する
REM   2. ダブルクリックする
REM
REM この bat がやること:
REM   - C:\M\Dev を作る
REM   - GitHub から coconala-market-research を取得する
REM   - 仮想環境 .venv を作る
REM   - 依存パッケージを入れる
REM   - .env が無ければ作る
REM   - python main.py --mode once を 1 回実行する
REM   - 毎日7時のタスクを登録する
REM   - デスクトップに実行・レポート・設定用のファイルを作る
REM
REM 必要ソフト:
REM   - Python 3.11 以上
REM   - Git（無い場合は ZIP ダウンロードに切り替え）
REM ============================================================

set "TARGET_DIR=C:\M\Dev\coconala-market-research"
set "REPO_URL=https://github.com/modafang111/coconala-market-research.git"
set "BRANCH_MAIN=main"
set "BRANCH_FALLBACK=cursor/coconala-market-research-mvp-8bd2"
set "PY="

echo.
echo ============================================
echo  ココナラ市場調査ツール  初回実行
echo  配置先: %TARGET_DIR%
echo ============================================
echo.

call :FIND_PYTHON
if not defined PY (
  echo [ERROR] Python 3.11 以上が見つかりません。
  echo https://www.python.org/downloads/ からインストールし、
  echo 「Add python.exe to PATH」にチェックを入れてください。
  echo.
  pause
  exit /b 1
)
echo [INFO] Python: %PY%
%PY% -c "import sys; print(sys.version)"

echo.
echo [INFO] プログラム一式を取得します...
call :ENSURE_SOURCE
if errorlevel 1 (
  echo [ERROR] プログラムの取得に失敗しました。
  echo ネット接続と GitHub へのアクセスを確認してください。
  echo.
  pause
  exit /b 1
)

if not exist "%TARGET_DIR%\main.py" (
  echo [ERROR] %TARGET_DIR%\main.py が見つかりません。
  echo.
  pause
  exit /b 1
)

echo.
echo [INFO] 仮想環境と依存パッケージを準備します...
cd /d "%TARGET_DIR%" || (
  echo [ERROR] フォルダに移動できません: %TARGET_DIR%
  pause
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  %PY% -m venv .venv
  if errorlevel 1 (
    echo [ERROR] 仮想環境の作成に失敗しました。
    pause
    exit /b 1
  )
)

call ".venv\Scripts\activate.bat"
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if errorlevel 1 (
  echo [ERROR] パッケージのインストールに失敗しました。
  pause
  exit /b 1
)

if not exist ".env" (
  copy ".env.example" ".env" >nul
  echo [INFO] .env を作成しました。メール送信する場合は後で SMTP を書いてください。
)

if not exist "logs" mkdir "logs"
if not exist "data\processed" mkdir "data\processed"
if not exist "reports" mkdir "reports"

echo.
echo [INFO] 毎日7時のタスクを登録します...
call "%TARGET_DIR%\scheduler_register.bat"
if errorlevel 1 (
  echo [WARN] タスク登録に失敗しました。後で scheduler_register.bat を実行できます。
)

echo.
echo [INFO] デスクトップに実行用ファイルを作ります...
call :CREATE_DESKTOP_HELPERS
if errorlevel 1 (
  echo [WARN] デスクトップへのファイル作成に失敗しました。プログラム本体は %TARGET_DIR% にあります。
)

echo.
echo [INFO] 初回実行: python main.py --mode once
echo.
python main.py --mode once
set "EXITCODE=%ERRORLEVEL%"

echo.
echo ============================================
if "%EXITCODE%"=="0" (
  echo  初回実行が完了しました。
) else (
  echo  初回実行は終了コード %EXITCODE% でした。logs を確認してください。
)
echo  プログラムフォルダ: %TARGET_DIR%
echo  CSV:     %TARGET_DIR%\data\processed
echo  SQLite:  %TARGET_DIR%\data\processed\coconala.sqlite3
echo  HTML:    %TARGET_DIR%\reports
echo  ログ:    %TARGET_DIR%\logs
echo.
echo  デスクトップに次のファイルも作りました。次回はそちらをダブルクリックしてください。
echo    ココナラ市場調査_今すぐ実行.bat
echo    ココナラ市場調査_レポート.bat
echo    ココナラ市場調査_CSV.bat
echo    ココナラ市場調査_設定.bat
echo    ココナラ市場調査_フォルダ.bat
echo  毎日7時の定期実行タスク名: CoconalaMarketResearch
echo ============================================
echo.
pause
exit /b %EXITCODE%


:FIND_PYTHON
where py >nul 2>&1
if not errorlevel 1 (
  py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)" >nul 2>&1
  if not errorlevel 1 (
    set "PY=py -3"
    exit /b 0
  )
)
where python >nul 2>&1
if not errorlevel 1 (
  python -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)" >nul 2>&1
  if not errorlevel 1 (
    set "PY=python"
    exit /b 0
  )
)
where python3 >nul 2>&1
if not errorlevel 1 (
  python3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)" >nul 2>&1
  if not errorlevel 1 (
    set "PY=python3"
    exit /b 0
  )
)
exit /b 1


:ENSURE_SOURCE
if exist "%TARGET_DIR%\main.py" (
  echo [INFO] 既存のプログラムを使います: %TARGET_DIR%
  exit /b 0
)

if not exist "C:\M\Dev" (
  mkdir "C:\M\Dev"
  if errorlevel 1 (
    echo [ERROR] C:\M\Dev を作成できませんでした。
    exit /b 1
  )
)

where git >nul 2>&1
if not errorlevel 1 (
  call :GIT_GET
  if exist "%TARGET_DIR%\main.py" exit /b 0
  echo [WARN] Git での取得に失敗したため、ZIP に切り替えます。
)

call :ZIP_GET
if exist "%TARGET_DIR%\main.py" exit /b 0
exit /b 1


:GIT_GET
if exist "%TARGET_DIR%\.git" (
  echo [INFO] git fetch / checkout
  pushd "%TARGET_DIR%"
  git fetch origin
  if exist "main.py" (
    popd
    exit /b 0
  )
  git fetch origin "%BRANCH_FALLBACK%":"%BRANCH_FALLBACK%"
  git checkout "%BRANCH_FALLBACK%"
  popd
  exit /b 0
)

if exist "%TARGET_DIR%" (
  echo [WARN] %TARGET_DIR% はありますが Git リポジトリではないため ZIP を使います。
  exit /b 1
)

echo [INFO] git clone %REPO_URL%
git clone "%REPO_URL%" "%TARGET_DIR%"
if errorlevel 1 exit /b 1
if exist "%TARGET_DIR%\main.py" exit /b 0

echo [INFO] main にプログラムが無いためブランチ %BRANCH_FALLBACK% を取得します
pushd "%TARGET_DIR%"
git fetch origin "%BRANCH_FALLBACK%":"%BRANCH_FALLBACK%"
git checkout "%BRANCH_FALLBACK%"
popd
exit /b 0


:ZIP_GET
echo [INFO] GitHub ZIP をダウンロードします
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$ErrorActionPreference='Stop';" ^
  "$target='C:\M\Dev\coconala-market-research';" ^
  "$urls=@(" ^
  "'https://github.com/modafang111/coconala-market-research/archive/refs/heads/main.zip'," ^
  "'https://github.com/modafang111/coconala-market-research/archive/refs/heads/cursor/coconala-market-research-mvp-8bd2.zip'" ^
  ");" ^
  "New-Item -ItemType Directory -Force -Path 'C:\M\Dev' | Out-Null;" ^
  "$zip=Join-Path $env:TEMP 'coconala-market-research.zip';" ^
  "$extract=Join-Path $env:TEMP 'coconala-market-research-extract';" ^
  "$ok=$false;" ^
  "foreach($url in $urls){" ^
  "  try {" ^
  "    Write-Host ('[INFO] download ' + $url);" ^
  "    Invoke-WebRequest -Uri $url -OutFile $zip -UseBasicParsing;" ^
  "    if(Test-Path $extract){ Remove-Item -Recurse -Force $extract }" ^
  "    New-Item -ItemType Directory -Force -Path $extract | Out-Null;" ^
  "    Expand-Archive -Path $zip -DestinationPath $extract -Force;" ^
  "    $inner=Get-ChildItem $extract -Directory | Select-Object -First 1;" ^
  "    if($inner -and (Test-Path (Join-Path $inner.FullName 'main.py'))){" ^
  "      New-Item -ItemType Directory -Force -Path $target | Out-Null;" ^
  "      Copy-Item -Path (Join-Path $inner.FullName '*') -Destination $target -Recurse -Force;" ^
  "      $ok=$true; break" ^
  "    }" ^
  "  } catch { Write-Host ('[WARN] ' + $_.Exception.Message) }" ^
  "}" ^
  "if(-not $ok){ throw 'ZIP からの取得に失敗しました' }"
exit /b %ERRORLEVEL%


:CREATE_DESKTOP_HELPERS
set "HELPER_PS1=%TARGET_DIR%\scripts\create_desktop_helpers.ps1"
if not exist "%HELPER_PS1%" (
  echo [WARN] %HELPER_PS1% がありません。
  exit /b 1
)
powershell -NoProfile -ExecutionPolicy Bypass -File "%HELPER_PS1%"
exit /b %ERRORLEVEL%
