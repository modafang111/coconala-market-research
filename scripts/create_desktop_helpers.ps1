# Creates desktop helper files after first_run.bat installs the program.
# Encoding: UTF-8

$ErrorActionPreference = "Stop"
$target = "D:\Dev\coconala-market-research"
$desktops = New-Object System.Collections.Generic.List[string]
$known = [Environment]::GetFolderPath("Desktop")
if ($known) { [void]$desktops.Add($known) }
foreach ($candidate in @(
        (Join-Path $env:USERPROFILE "Desktop"),
        (Join-Path $env:USERPROFILE "OneDrive\Desktop")
    )) {
    if ((Test-Path $candidate) -and -not $desktops.Contains($candidate)) {
        [void]$desktops.Add($candidate)
    }
}
if ($desktops.Count -eq 0) {
    throw "デスクトップフォルダが見つかりません。"
}

$files = @{
    "Coconala_Live.bat" = @"
@echo off
cd /d "$target"
call "$target\live_run.bat"
"@
    "Coconala_TestMail.bat" = @"
@echo off
cd /d "$target"
call "$target\send_test_mail.bat"
"@
    "Coconala_SetupMail.bat" = @"
@echo off
cd /d "$target"
call "$target\setup_mail.bat"
"@
    "Coconala_Run.bat" = @"
@echo off
cd /d "$target"
call "$target\run.bat"
"@
    "Coconala_Reports.bat" = @"
@echo off
explorer "$target\reports"
"@
    "Coconala_CSV.bat" = @"
@echo off
explorer "$target\data\processed"
"@
    "Coconala_Settings.bat" = @"
@echo off
if exist "$target\.env" (
  notepad "$target\.env"
) else (
  notepad "$target\.env.example"
)
"@
    "Coconala_Folder.bat" = @"
@echo off
explorer "$target"
"@
}

foreach ($desktop in $desktops) {
    foreach ($name in $files.Keys) {
        $path = Join-Path $desktop $name
        Set-Content -Path $path -Value $files[$name] -Encoding Default
        Write-Host "[INFO] created $path"
    }
}

Write-Host "[INFO] desktop helpers ready"
