# Creates desktop helper files after first_run.bat installs the program.
# Encoding: UTF-8

$ErrorActionPreference = "Stop"
$target = "C:\M\Dev\coconala-market-research"
$desktop = [Environment]::GetFolderPath("Desktop")
if ([string]::IsNullOrWhiteSpace($desktop) -or -not (Test-Path $desktop)) {
    throw "デスクトップフォルダが見つかりません。"
}

$files = @{
    "ココナラ市場調査_今すぐ実行.bat" = @"
@echo off
cd /d "$target"
call "$target\run.bat"
"@
    "ココナラ市場調査_レポート.bat" = @"
@echo off
explorer "$target\reports"
"@
    "ココナラ市場調査_CSV.bat" = @"
@echo off
explorer "$target\data\processed"
"@
    "ココナラ市場調査_設定.bat" = @"
@echo off
if exist "$target\.env" (
  notepad "$target\.env"
) else (
  notepad "$target\.env.example"
)
"@
    "ココナラ市場調査_フォルダ.bat" = @"
@echo off
explorer "$target"
"@
}

foreach ($name in $files.Keys) {
    $path = Join-Path $desktop $name
    Set-Content -Path $path -Value $files[$name] -Encoding Default
    Write-Host "[INFO] created $path"
}

Write-Host "[INFO] desktop helpers ready: $desktop"
