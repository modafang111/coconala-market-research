# Coconala market research first-run installer (ASCII-only file for Windows PowerShell 5.1)
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

$TargetDir = "D:\Dev\coconala-market-research"
$PreviousDir = "C:\Dev\coconala-market-research"
$RepoUrl = "https://github.com/modafang111/coconala-market-research.git"
$BranchFallback = "cursor/notification-mail-775c"
$ZipUrls = @(
    "https://github.com/modafang111/coconala-market-research/archive/refs/heads/cursor/notification-mail-775c.zip",
    "https://github.com/modafang111/coconala-market-research/archive/refs/heads/cursor/install-path-d-drive-775c.zip",
    "https://github.com/modafang111/coconala-market-research/archive/refs/heads/cursor/coconala-market-research-mvp-8bd2.zip",
    "https://github.com/modafang111/coconala-market-research/archive/refs/heads/main.zip"
)

function Write-Info([string]$Message) {
    Write-Host "[INFO] $Message"
}
function Write-Warn([string]$Message) {
    Write-Host "[WARN] $Message"
}

Write-Host ""
Write-Host "============================================"
Write-Host " Coconala market research - first run"
Write-Host " Install folder: $TargetDir"
Write-Host "============================================"
Write-Host ""

function Get-PythonCommand {
    if (Get-Command py -ErrorAction SilentlyContinue) {
        & py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)" 2>$null
        if ($LASTEXITCODE -eq 0) {
            return @{ Exe = "py"; Args = @("-3") }
        }
    }
    foreach ($name in @("python", "python3")) {
        if (Get-Command $name -ErrorAction SilentlyContinue) {
            & $name -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)" 2>$null
            if ($LASTEXITCODE -eq 0) {
                return @{ Exe = $name; Args = @() }
            }
        }
    }
    return $null
}

function Invoke-Python($Py, [string[]]$PyArgs) {
    & $Py.Exe @($Py.Args + $PyArgs)
    if ($LASTEXITCODE -ne 0) {
        throw "Python command failed: $($PyArgs -join ' ')"
    }
}

function Test-IsElevated {
    $id = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = New-Object Security.Principal.WindowsPrincipal($id)
    return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Grant-CurrentUserModify([string]$Path) {
    if (-not (Test-Path $Path)) { return }
    try {
        $user = [Security.Principal.WindowsIdentity]::GetCurrent().Name
        Write-Info "Granting modify permission on $Path"
        & icacls.exe $Path /grant "${user}:(OI)(CI)M" /C /Q | Out-Null
        cmd.exe /c "exit 0"
    }
    catch {
        Write-Warn "Could not adjust folder permissions on $Path"
    }
}

function Copy-InstallTree([string]$From, [string]$To) {
    New-Item -ItemType Directory -Force -Path $To | Out-Null
    Grant-CurrentUserModify (Split-Path $To -Parent)
    Grant-CurrentUserModify $To
    Write-Info "Copying program files (skipping .venv). This should take under a minute."
    & robocopy.exe $From $To /E /COPY:DAT /R:2 /W:1 /NFL /NDL /NJH /NJS /NP /XD .venv __pycache__
    $copyCode = $LASTEXITCODE
    cmd.exe /c "exit 0"
    if ($copyCode -ge 8) {
        throw "Copy from $From to $To failed (robocopy exit $copyCode). Open a normal PowerShell, not Administrator, and retry."
    }
    if (-not (Test-Path (Join-Path $To "main.py"))) {
        throw "Copy finished but main.py is missing in $To"
    }
}

function Remove-OldInstall([string]$From) {
    try {
        cmd.exe /c "rmdir /s /q `"$From`"" | Out-Null
    }
    catch {
    }
    cmd.exe /c "exit 0"
    if (Test-Path $From) {
        Write-Warn "Copied to D:\Dev but could not delete $From"
        Write-Warn "Delete that old folder later in Explorer if you want."
    }
    else {
        Write-Info "Removed old folder $From"
    }
}

function Update-GitCheckout {
    if (-not (Test-Path (Join-Path $TargetDir ".git"))) { return }
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) { return }
    Write-Info "Updating install to $BranchFallback"
    Push-Location $TargetDir
    try {
        git fetch origin
        git checkout $BranchFallback
        git pull origin $BranchFallback
    }
    catch {
        Write-Warn "git update failed: $($_.Exception.Message)"
    }
    finally {
        Pop-Location
    }
}

function Test-ProgramComplete([string]$Dir) {
    foreach ($rel in @(
            "main.py",
            "config.py",
            "src\__init__.py",
            "src\analyzer.py",
            "src\parser.py"
        )) {
        if (-not (Test-Path (Join-Path $Dir $rel))) {
            return $false
        }
    }
    return $true
}

function Get-Source {
    if (Test-ProgramComplete $TargetDir) {
        Write-Info "Using existing program at $TargetDir"
        Update-GitCheckout
        return
    }
    if (Test-Path (Join-Path $TargetDir "main.py")) {
        Write-Warn "Found $TargetDir but src is missing. Repairing the install."
        Write-Info "Will copy source files only. .venv is kept."
    }
    if (-not (Test-Path "D:\")) {
        throw "D: drive was not found. This installer expects D:\Dev\coconala-market-research."
    }
    if (Test-IsElevated) {
        Write-Warn "This window is running as Administrator. A normal PowerShell is enough."
    }
    New-Item -ItemType Directory -Force -Path "D:\Dev" | Out-Null
    Grant-CurrentUserModify "D:\Dev"

    if (Test-ProgramComplete $PreviousDir) {
        Write-Info "Copying program files from $PreviousDir to $TargetDir"
        Copy-InstallTree $PreviousDir $TargetDir
        if (Test-ProgramComplete $TargetDir) {
            Remove-OldInstall $PreviousDir
            Update-GitCheckout
            return
        }
        Write-Warn "Copy from $PreviousDir did not produce a complete install."
    }

    $git = Get-Command git -ErrorAction SilentlyContinue
    if ($git) {
        try {
            if (Test-Path (Join-Path $TargetDir ".git")) {
                Write-Info "git fetch and checkout $BranchFallback"
                Push-Location $TargetDir
                git fetch origin
                git fetch origin "${BranchFallback}:${BranchFallback}"
                git checkout $BranchFallback
                git pull origin $BranchFallback
                Pop-Location
            }
            elseif (-not (Test-Path $TargetDir) -or -not (Test-ProgramComplete $TargetDir)) {
                if (Test-Path $TargetDir) {
                    Write-Info "Incomplete folder at $TargetDir. Downloading a complete copy."
                }
                else {
                    Write-Info "git clone $RepoUrl"
                    git clone $RepoUrl $TargetDir
                }
                if (Test-Path (Join-Path $TargetDir ".git")) {
                    Push-Location $TargetDir
                    git fetch origin "${BranchFallback}:${BranchFallback}"
                    git checkout $BranchFallback
                    Pop-Location
                }
            }
        }
        catch {
            Write-Warn "git failed: $($_.Exception.Message)"
        }
        if (Test-ProgramComplete $TargetDir) {
            return
        }
    }

    Write-Info "Downloading ZIP"
    $zip = Join-Path $env:TEMP "coconala-market-research.zip"
    $extract = Join-Path $env:TEMP "coconala-market-research-extract"
    $ok = $false
    foreach ($url in $ZipUrls) {
        try {
            Write-Info "download $url"
            Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile $zip
            if (Test-Path $extract) {
                Remove-Item -Recurse -Force $extract
            }
            New-Item -ItemType Directory -Force -Path $extract | Out-Null
            Expand-Archive -Path $zip -DestinationPath $extract -Force
            $inner = Get-ChildItem $extract -Directory | Select-Object -First 1
            if ($inner -and (Test-Path (Join-Path $inner.FullName "src\analyzer.py"))) {
                New-Item -ItemType Directory -Force -Path $TargetDir | Out-Null
                Copy-Item -Path (Join-Path $inner.FullName "*") -Destination $TargetDir -Recurse -Force
                if (Test-ProgramComplete $TargetDir) {
                    $ok = $true
                    break
                }
            }
        }
        catch {
            Write-Warn $_.Exception.Message
        }
    }
    if (-not $ok) {
        throw "Could not download the program. Check network access to GitHub."
    }
}

function New-DesktopHelpers {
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
    $files = @{
        "Coconala_Run.bat"      = "@echo off`r`ncd /d `"$TargetDir`"`r`ncall `"$TargetDir\run.bat`"`r`n"
        "Coconala_Live.bat"     = "@echo off`r`ncd /d `"$TargetDir`"`r`ncall `"$TargetDir\live_run.bat`"`r`n"
        "Coconala_TestMail.bat" = "@echo off`r`ncd /d `"$TargetDir`"`r`ncall `"$TargetDir\send_test_mail.bat`"`r`n"
        "Coconala_SetupMail.bat"= "@echo off`r`ncd /d `"$TargetDir`"`r`ncall `"$TargetDir\setup_mail.bat`"`r`n"
        "Coconala_Reports.bat"  = "@echo off`r`nexplorer `"$TargetDir\reports`"`r`n"
        "Coconala_CSV.bat"      = "@echo off`r`nexplorer `"$TargetDir\data\processed`"`r`n"
        "Coconala_Settings.bat" = "@echo off`r`nif exist `"$TargetDir\.env`" notepad `"$TargetDir\.env`" & exit /b 0`r`nnotepad `"$TargetDir\.env.example`"`r`n"
        "Coconala_Folder.bat"   = "@echo off`r`nexplorer `"$TargetDir`"`r`n"
    }
    foreach ($desktop in $desktops) {
        foreach ($name in $files.Keys) {
            $path = Join-Path $desktop $name
            Set-Content -Path $path -Value $files[$name] -Encoding Ascii
            Write-Info "created $path"
        }
    }
}

try {
$py = Get-PythonCommand
if (-not $py) {
    Write-Host "[ERROR] Python 3.11+ was not found."
    Write-Host "Install Python from https://www.python.org/downloads/"
    Write-Host "Check 'Add python.exe to PATH', then close PowerShell and run again."
    throw "Python not found"
}
Write-Info ("Python launcher: " + $py.Exe + " " + ($py.Args -join " "))
Invoke-Python $py @("-c", "import sys; print(sys.version)")

Write-Info "Getting program files..."
Get-Source
if (-not (Test-ProgramComplete $TargetDir)) {
    throw "Program files are incomplete in $TargetDir (src package missing). Re-run this installer."
}

Write-Info "Creating venv and installing packages..."
$venvPython = Join-Path $TargetDir ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    Invoke-Python $py @("-m", "venv", (Join-Path $TargetDir ".venv"))
}
& $venvPython -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw "pip upgrade failed" }
& $venvPython -m pip install -r (Join-Path $TargetDir "requirements.txt")
if ($LASTEXITCODE -ne 0) { throw "pip install failed" }

$envFile = Join-Path $TargetDir ".env"
$envExample = Join-Path $TargetDir ".env.example"
if (-not (Test-Path $envFile)) {
    Copy-Item $envExample $envFile
    Write-Info "created .env"
}

foreach ($rel in @("logs", "data\processed", "data\raw", "reports")) {
    New-Item -ItemType Directory -Force -Path (Join-Path $TargetDir $rel) | Out-Null
}

Write-Info "Registering daily task CoconalaMarketResearch at 02:00"
$runner = Join-Path $TargetDir "run_daily.bat"
& schtasks.exe /create /tn "CoconalaMarketResearch" /tr "`"$runner`"" /sc daily /st 02:00 /rl LIMITED /f
if ($LASTEXITCODE -ne 0) {
    Write-Warn "Task registration failed. You can run scheduler_register.bat later."
}

Write-Info "Creating desktop helper bats..."
New-DesktopHelpers

Write-Info "Running: python main.py --mode once"
Set-Location $TargetDir
$env:PYTHONPATH = $TargetDir
& $venvPython "main.py" "--mode" "once"
$runCode = $LASTEXITCODE

Write-Host ""
Write-Host "============================================"
if ($runCode -eq 0) {
    Write-Host " First run finished."
}
else {
    Write-Host " First run exit code: $runCode"
    Write-Host " See logs in $TargetDir\logs"
}
Write-Host " Program: $TargetDir"
Write-Host " CSV:     $TargetDir\data\processed"
Write-Host " SQLite:  $TargetDir\data\processed\coconala.sqlite3"
Write-Host " HTML:    $TargetDir\reports"
Write-Host " Desktop helpers:"
Write-Host "   Coconala_Run.bat"
Write-Host "   Coconala_Live.bat"
Write-Host "   Coconala_TestMail.bat"
Write-Host "   Coconala_SetupMail.bat"
Write-Host "   Coconala_Reports.bat"
Write-Host "   Coconala_CSV.bat"
Write-Host "   Coconala_Settings.bat"
Write-Host "   Coconala_Folder.bat"
Write-Host " Daily task name: CoconalaMarketResearch"
Write-Host "============================================"
Write-Host ""
Read-Host "Press Enter to close"

if ($runCode -ne 0) {
    exit $runCode
}
}
catch {
    Write-Host ""
    Write-Host "[ERROR] $($_.Exception.Message)"
    Write-Host $_.ScriptStackTrace
    Write-Host ""
    Read-Host "Press Enter to close"
    exit 1
}
