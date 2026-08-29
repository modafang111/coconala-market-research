# ココナラ市場調査ツール インストーラ
# デスクトップへ first_run.bat を保存し、そのまま起動します。

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

$url = "https://raw.githubusercontent.com/modafang111/coconala-market-research/cursor/coconala-market-research-mvp-8bd2/first_run.bat"
$desktops = New-Object System.Collections.Generic.List[string]
$known = [Environment]::GetFolderPath("Desktop")
if ($known) { [void]$desktops.Add($known) }
foreach ($candidate in @(
        (Join-Path $env:USERPROFILE "Desktop"),
        (Join-Path $env:USERPROFILE "OneDrive\Desktop"),
        (Join-Path $env:USERPROFILE "OneDrive - Personal\Desktop")
    )) {
    if ((Test-Path $candidate) -and -not $desktops.Contains($candidate)) {
        [void]$desktops.Add($candidate)
    }
}

Write-Host ""
Write-Host "============================================"
Write-Host "  coconala market research installer"
Write-Host "============================================"
Write-Host "download url: $url"
Write-Host "desktop candidates:"
$desktops | ForEach-Object { Write-Host "  $_" }

$primary = $desktops[0]
if (-not $primary) {
    throw "Desktop folder was not found."
}

$out = Join-Path $primary "first_run.bat"
Write-Host ""
Write-Host "saving: $out"
Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile $out

foreach ($desktop in $desktops) {
    $copyTo = Join-Path $desktop "first_run.bat"
    if ($copyTo -ne $out) {
        Copy-Item -Force $out $copyTo
        Write-Host "copied: $copyTo"
    }
}

$item = Get-Item -LiteralPath $out
Write-Host ""
Write-Host "saved file:"
Write-Host ("  path: " + $item.FullName)
Write-Host ("  size: " + $item.Length + " bytes")
Write-Host ("  time: " + $item.LastWriteTime)
if ($item.Length -lt 100) {
    throw "Downloaded file is too small. Download may have failed."
}

Write-Host ""
Write-Host "starting first_run.bat ..."
Write-Host "a black command window should open. keep it open until it says pause."
Start-Process -FilePath $out
Write-Host "started."
Write-Host ""
