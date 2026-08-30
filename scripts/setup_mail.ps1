# Writes Gmail SMTP settings into .env. Does not print or commit the password.
# ASCII-only for Windows PowerShell 5.1
$ErrorActionPreference = "Stop"
$Root = Split-Path $PSScriptRoot -Parent
if (-not (Test-Path (Join-Path $Root "main.py"))) {
    $Root = "D:\Dev\coconala-market-research"
}
$envFile = Join-Path $Root ".env"
$example = Join-Path $Root ".env.example"

Write-Host ""
Write-Host "============================================"
Write-Host " Coconala market research - mail setup"
Write-Host "============================================"
Write-Host "Use a Gmail app password, not the account password."
Write-Host "https://myaccount.google.com/apppasswords"
Write-Host ""

if (-not (Test-Path $envFile)) {
    if (-not (Test-Path $example)) {
        throw ".env.example was not found in $Root"
    }
    Copy-Item $example $envFile
    Write-Host "[INFO] created $envFile"
}

$address = Read-Host "Gmail address [modafang111@gmail.com]"
if (-not $address) { $address = "modafang111@gmail.com" }
$secure = Read-Host "Gmail app password (16 letters)" -AsSecureString
$bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
try {
    $password = [Runtime.InteropServices.Marshal]::PtrToStringAuto($bstr)
}
finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)
}
$password = ($password -replace "\s", "")
if (-not $password) {
    throw "App password was empty."
}

function Set-DotEnvValue([string]$Path, [string]$Key, [string]$Value) {
    $lines = @()
    if (Test-Path $Path) {
        $lines = Get-Content -LiteralPath $Path
    }
    $found = $false
    $out = foreach ($line in $lines) {
        if ($line -match ("^" + [regex]::Escape($Key) + "=")) {
            $found = $true
            "{0}={1}" -f $Key, $Value
        }
        else {
            $line
        }
    }
    if (-not $found) {
        $out = @($out) + ("{0}={1}" -f $Key, $Value)
    }
    Set-Content -LiteralPath $Path -Value $out -Encoding utf8
}

Set-DotEnvValue $envFile "SMTP_HOST" "smtp.gmail.com"
Set-DotEnvValue $envFile "SMTP_PORT" "587"
Set-DotEnvValue $envFile "SMTP_USER" $address
Set-DotEnvValue $envFile "SMTP_PASSWORD" $password
Set-DotEnvValue $envFile "MAIL_FROM" $address
Set-DotEnvValue $envFile "MAIL_TO" $address

Write-Host "[INFO] wrote SMTP settings to $envFile"
Write-Host "[INFO] password is local-only. Do not commit .env"
Write-Host ""
Write-Host "Next: run send_test_mail.bat  (or desktop Coconala_TestMail.bat)"
Write-Host ""
Read-Host "Press Enter to close"
