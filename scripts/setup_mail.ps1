# Checks the shared notify used by line-stamp-auto. Does not store a password here.
# ASCII-only for Windows PowerShell 5.1
$ErrorActionPreference = "Stop"
$Root = Split-Path $PSScriptRoot -Parent
if (-not (Test-Path (Join-Path $Root "main.py"))) {
    $Root = "D:\dev\coconala-market-research"
}
$envFile = Join-Path $Root ".env"
$example = Join-Path $Root ".env.example"
$sharedDir = "D:\dev\cloud-agent-sync"
$sharedNotify = Join-Path $sharedDir "notify.py"
$sharedLocal = Join-Path $sharedDir "notify.local.json"
$sharedExample = Join-Path $sharedDir "notify.local.example.json"

Write-Host ""
Write-Host "============================================"
Write-Host " Coconala market research - mail setup"
Write-Host "============================================"
Write-Host "Uses the same notify helper as line-stamp-auto."
Write-Host "  $sharedNotify"
Write-Host "Password stays in notify.local.json only."
Write-Host ""

if (-not (Test-Path $envFile)) {
    if (-not (Test-Path $example)) {
        throw ".env.example was not found in $Root"
    }
    Copy-Item $example $envFile
    Write-Host "[INFO] created $envFile"
}

if (-not (Test-Path $sharedNotify)) {
    throw "Shared notify.py was not found: $sharedNotify"
}
Write-Host "[OK] found $sharedNotify"

if (-not (Test-Path $sharedLocal)) {
    Write-Host "[WARN] $sharedLocal is missing."
    if (Test-Path $sharedExample) {
        Write-Host "Copy $sharedExample to notify.local.json and fill smtp_password."
    }
    throw "Shared notify.local.json is not configured."
}
Write-Host "[OK] found $sharedLocal"

Write-Host ""
Write-Host "This project does not store SMTP settings in .env."
Write-Host "Next: run send_test_mail.bat"
Write-Host ""
Read-Host "Press Enter to close"
