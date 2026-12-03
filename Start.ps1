$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$log = Join-Path $PSScriptRoot 'startup.log'
function Say($message) { Write-Host $message; Add-Content -LiteralPath $log -Value "$(Get-Date -Format s) $message" }
function Invoke-Native($exe, [string[]]$arguments) {
    $old = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try { & $exe @arguments 2>&1 | ForEach-Object { $line = $_.ToString(); Write-Host $line; Add-Content -LiteralPath $log -Value $line }; return [int]$LASTEXITCODE }
    finally { $ErrorActionPreference = $old }
}
function Probe($exe, [string[]]$arguments) {
    $old = $ErrorActionPreference; $ErrorActionPreference = 'SilentlyContinue'
    try { & $exe @arguments 2>$null | Out-Null; return ($LASTEXITCODE -eq 0) } catch { return $false } finally { $ErrorActionPreference = $old }
}
function Existing-LongShot {
    try { $r = Invoke-RestMethod -Uri 'http://127.0.0.1:2121/health' -TimeoutSec 2; return ($r.app -eq 'LongShot' -and $r.version -eq '1.1.0') } catch { return $false }
}
try {
    Set-Content -LiteralPath $log -Value 'LongShot startup'
    if (Existing-LongShot) { Say 'LongShot is already running.'; Start-Process 'http://127.0.0.1:2121'; exit 0 }
    $listener = Get-NetTCPConnection -LocalPort 2121 -State Listen -ErrorAction SilentlyContinue
    if ($listener) { throw 'Port 2121 is occupied. Close the old LongShot console or other service first, then restart.' }
    Say 'Checking existing Python installations...'
    $shared = Join-Path $env:LOCALAPPDATA 'Eagle Tools\LongShotRuntime'
    $venv = Join-Path $shared 'Scripts\python.exe'
    $candidates = @($venv)
    foreach ($name in @('python.exe','python3.exe','py.exe')) {
        $cmd = Get-Command $name -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($cmd) {
            if ($name -eq 'py.exe') {
                $old = $ErrorActionPreference; $ErrorActionPreference = 'SilentlyContinue'
                try { $resolved = & $cmd.Source -3 -c 'import sys; print(sys.executable)' 2>$null; if ($LASTEXITCODE -eq 0) { $candidates += @($resolved) } } finally { $ErrorActionPreference = $old }
            } elseif ($cmd.Source -notlike '*\WindowsApps\*') { $candidates += $cmd.Source }
        }
    }
    $roots = @((Join-Path $env:LOCALAPPDATA 'Programs\Python'), (Join-Path $env:LOCALAPPDATA 'Eagle Tools'), "$env:ProgramFiles\Python", 'C:\Python')
    foreach ($root in $roots) { if (Test-Path -LiteralPath $root) { $candidates += @(Get-ChildItem -LiteralPath $root -Filter python.exe -Recurse -File -ErrorAction SilentlyContinue | Select-Object -ExpandProperty FullName) } }
    $valid = @($candidates | Select-Object -Unique | Where-Object { $_ -and (Test-Path -LiteralPath $_ -PathType Leaf) -and (Probe $_ @('-c','import sys; assert sys.version_info >= (3,10)')) })
    if (-not $valid) { throw 'Python 3.10 or newer was not found. Install Python, then run Start.bat again. https://www.python.org/downloads/windows/' }
    $exe = $null
    foreach ($candidate in $valid) { if (Probe $candidate @('-c','import PIL,numpy,playwright,pyautogui,pystray,tkinter')) { $exe = $candidate; break } }
    if (-not $exe) {
        Say 'Installing missing dependencies into the shared Eagle Tools runtime...'
        if (-not (Probe $venv @('-c','import sys; assert sys.version_info >= (3,10)'))) {
            if ((Invoke-Native $valid[0] @('-m','venv',$shared)) -ne 0) { throw 'Python environment creation failed. See startup.log.' }
        }
        $exe = $venv
        if ((Invoke-Native $exe @('-m','pip','install','--disable-pip-version-check','-r',(Join-Path $PSScriptRoot 'requirements.txt'))) -ne 0) { throw 'Dependency installation failed. See startup.log.' }
    }
    Say "Using Python: $exe"
    Say 'Checking browser capture engine...'
    if (-not (Probe $exe @('-c','from capture import check_browser; check_browser()'))) {
        Say 'No working compatible browser found. Installing shared Playwright Chromium...'
        if ((Invoke-Native $exe @('-m','playwright','install','chromium')) -ne 0) { throw 'Browser setup failed. See startup.log.' }
        if (-not (Probe $exe @('-c','from capture import check_browser; check_browser()'))) { throw 'Browser engine could not start. See startup.log.' }
    }
    Say 'Starting LongShot on port 2121. Keep this window open.'
    $exitCode = Invoke-Native $exe @('-u',(Join-Path $PSScriptRoot 'app.py'))
    if ($exitCode -ne 0) { throw "Server exited with code $exitCode. See startup.log." }
    exit 0
} catch {
    $message = $_.Exception.Message
    Write-Host "Startup failed: $message" -ForegroundColor Yellow
    Add-Content -LiteralPath $log -Value "ERROR: $message" -ErrorAction SilentlyContinue
    Write-Host "Diagnostic log: $log"
    exit 1
}
