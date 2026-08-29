@echo off
setlocal EnableExtensions
REM ============================================================
REM Windows タスク スケジューラ登録
REM
REM タスク名: CoconalaMarketResearch
REM 初期実行時刻: 02:00 （業務時間外の深夜）
REM
REM 時刻を変える場合:
REM   下の START_TIME を 24時間表記で書き換えて、この bat を再実行してください。
REM   例) set "START_TIME=23:30"
REM
REM 登録済みタスクの確認:
REM   schtasks /query /tn "CoconalaMarketResearch" /fo LIST /v
REM
REM 削除:
REM   schtasks /delete /tn "CoconalaMarketResearch" /f
REM ============================================================

set "TASK_NAME=CoconalaMarketResearch"
set "START_TIME=02:00"
set "RUNNER=%~dp0run_daily.bat"

if not exist "%RUNNER%" (
  echo [ERROR] run_daily.bat が見つかりません: %RUNNER%
  echo scheduler_register.bat と同じフォルダに run_daily.bat があるか確認してください。
  exit /b 1
)

schtasks /create ^
  /tn "%TASK_NAME%" ^
  /tr "\"%RUNNER%\"" ^
  /sc daily ^
  /st %START_TIME% ^
  /rl LIMITED ^
  /f

if errorlevel 1 (
  echo [ERROR] タスク登録に失敗しました。
  exit /b 1
)

echo タスク "%TASK_NAME%" を毎日 %START_TIME% に登録しました。
echo 実行ファイル: %RUNNER%
exit /b 0
