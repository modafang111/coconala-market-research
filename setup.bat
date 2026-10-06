@echo off
setlocal EnableExtensions
REM ============================================================
REM 仮想環境セットアップ（プログラムフォルダが既にあるとき）
REM フォルダ自体がまだ無い場合は first_run.bat を使ってください。
REM 想定配置: D:\Dev\coconala-market-research
REM ============================================================

cd /d "%~dp0" || exit /b 1

where python >nul 2>nul
if errorlevel 1 (
  echo [ERROR] python が見つかりません。Python 3.11 以上をインストールしてください。
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo [INFO] 仮想環境 .venv を作成します...
  python -m venv .venv
  if errorlevel 1 (
    echo [ERROR] 仮想環境の作成に失敗しました。
    exit /b 1
  )
)

call ".venv\Scripts\activate.bat"
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if errorlevel 1 (
  echo [ERROR] パッケージのインストールに失敗しました。
  exit /b 1
)

if not exist ".env" (
  copy ".env.example" ".env" >nul
  echo [INFO] .env を作成しました。通知メールは line-stamp-auto と同じ共通通知を使います。
)

echo.
echo セットアップ完了。配置場所: %CD%
echo 次のいずれかで実行できます。
echo   run.bat
echo   python main.py --mode once
echo.
exit /b 0
