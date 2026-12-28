# Install Slipring on Windows 11. Safe to run more than once.
#   powershell -ExecutionPolicy Bypass -File .\scripts\install-windows.ps1

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$CableFresh = $false

function Write-Log([string]$Message) { Write-Host $Message }
function Die([string]$Message) { Write-Error $Message; exit 1 }

function Test-Windows11 {
    $build = [Environment]::OSVersion.Version.Build
    if ($build -lt 22000) {
        Die "This installer is for Windows 11. This PC reports build $build."
    }
    $arch = $env:PROCESSOR_ARCHITECTURE
    Write-Log "Windows 11 ($arch), build $build."
}

function Test-Winget {
    return [bool](Get-Command winget -ErrorAction SilentlyContinue)
}

function Test-WingetPackage([string]$Id) {
    if (-not (Test-Winget)) { return $false }
    $listed = winget list --id $Id --exact --accept-source-agreements 2>$null | Out-String
    return $listed -match [regex]::Escape($Id)
}

function Install-WingetPackage([string]$Id, [string]$Label) {
    if (Test-WingetPackage $Id) {
        Write-Log "Already installed: $Label"
        return $true
    }
    if (-not (Test-Winget)) {
        Write-Log "winget is missing, so $Label cannot be installed automatically."
        return $false
    }
    Write-Log "Installing $Label ($Id) ..."
    winget install --id $Id --exact --accept-package-agreements --accept-source-agreements
    if ($LASTEXITCODE -ne 0 -and $LASTEXITCODE -ne -1978335189) {
        # -1978335189 is already installed
        Write-Log "winget could not install $Label (exit $LASTEXITCODE)."
        return $false
    }
    return $true
}

function Refresh-Path {
    $machine = [Environment]::GetEnvironmentVariable("Path", "Machine")
    $user = [Environment]::GetEnvironmentVariable("Path", "User")
    $env:Path = "$machine;$user;$env:USERPROFILE\.local\bin;$env:USERPROFILE\.cargo\bin"
}

function Ensure-Uv {
    Refresh-Path
    if (Get-Command uv -ErrorAction SilentlyContinue) {
        Write-Log "Already installed: uv"
        return
    }
    if (Install-WingetPackage "astral-sh.uv" "uv") {
        Refresh-Path
    }
    if (Get-Command uv -ErrorAction SilentlyContinue) { return }
    Write-Log "Installing uv from https://astral.sh/uv ..."
    powershell -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex"
    Refresh-Path
    if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
        Die "uv is not on PATH after install. Open a new PowerShell window and run this script again."
    }
}

function Ensure-Git {
    if (Get-Command git -ErrorAction SilentlyContinue) {
        Write-Log "Already installed: git"
        return
    }
    if (-not (Install-WingetPackage "Git.Git" "Git")) {
        Die "Git is missing. Install it from https://git-scm.com/download/win then run this script again."
    }
    Refresh-Path
}

function Ensure-Ffmpeg {
    if (Get-Command ffmpeg -ErrorAction SilentlyContinue) {
        Write-Log "Already installed: ffmpeg"
        return
    }
    if (-not (Install-WingetPackage "Gyan.FFmpeg" "FFmpeg")) {
        Die "FFmpeg is missing. Install it with: winget install --id Gyan.FFmpeg --exact"
    }
    Refresh-Path
}

function Find-Obs {
    $roots = @(${env:ProgramFiles}, ${env:ProgramFiles(x86)}, ${env:ProgramW6432}) | Where-Object { $_ }
    foreach ($root in $roots) {
        foreach ($rel in @("obs-studio\bin\64bit\obs64.exe", "obs-studio\bin\arm64\obs64.exe", "obs-studio\bin\32bit\obs32.exe")) {
            $path = Join-Path $root $rel
            if (Test-Path $path) { return $path }
        }
    }
    return $null
}

function Ensure-Obs {
    if (Find-Obs) {
        Write-Log "Already installed: OBS Studio"
        return
    }
    if (-not (Install-WingetPackage "OBSProject.OBSStudio" "OBS Studio")) {
        Die "OBS Studio is missing. Install it from https://obsproject.com then run this script again."
    }
}

function Test-Cable {
    try {
        $devices = Get-PnpDevice -ErrorAction SilentlyContinue | Where-Object { $_.FriendlyName -match "CABLE|VB-Audio" }
        if ($devices) { return $true }
    } catch { }
    try {
        $audio = Get-CimInstance Win32_SoundDevice -ErrorAction SilentlyContinue | Where-Object { $_.Name -match "CABLE|VB-Audio" }
        if ($audio) { return $true }
    } catch { }
    return $false
}

function Ensure-Cable {
    if (Test-Cable) {
        Write-Log "Already installed: VB-Audio Virtual Cable"
        return
    }
    $ids = @("VB-Audio.Cable", "VB-Audio.VB-CABLE", "VBurel.VB-CABLE")
    foreach ($id in $ids) {
        if (Install-WingetPackage $id "VB-Audio Virtual Cable") {
            $script:CableFresh = $true
            return
        }
    }
    Write-Log ""
    Write-Log "VB-Audio Virtual Cable could not be installed with winget."
    Write-Log "Download it from https://vb-audio.com/Cable/ , extract the zip, run VBCABLE_Setup_x64.exe as Administrator, then restart Windows."
    Write-Log "Slipring's Python packages will still be installed. The virtual microphone needs the cable and a restart."
    $script:CableFresh = $true
}

function Sync-Python {
    Refresh-Path
    if (-not (Get-Command uv -ErrorAction SilentlyContinue)) { Die "uv is not on PATH after install." }
    Write-Log "Installing Python 3.12 with uv ..."
    uv python install 3.12
    Write-Log "Installing Slipring's Python packages ..."
    uv sync
    Write-Log "Downloading tracking models ..."
    uv run python tools/fetch_models.py
    Write-Log "Writing default settings ..."
    uv run python -m slipring.config
    $bin = Join-Path $env:USERPROFILE ".local\bin"
    New-Item -ItemType Directory -Force -Path $bin | Out-Null
    $shim = Join-Path $bin "slipring.cmd"
    $target = Join-Path $Root ".venv\Scripts\slipring.exe"
    @"
@echo off
"$target" %*
"@ | Set-Content -Encoding ASCII $shim
}

function Invoke-Doctor {
    Write-Log "Checking the install ..."
    uv run python -c @"
import importlib.util
import tkinter  # noqa: F401  the on-screen label needs Tk
needed = ('cv2', 'mediapipe', 'numpy', 'onnxruntime', 'moderngl', 'pyvirtualcam', 'sounddevice', 'slipring')
missing = [name for name in needed if importlib.util.find_spec(name) is None]
if missing:
    raise SystemExit('Missing Python packages: ' + ', '.join(missing))
print('Python imports: ok')
"@
    uv run python -c "import tkinter" | Out-Null
    if ($LASTEXITCODE -ne 0) {
        Die "This Python has no Tk, so the on-screen label cannot run. Reinstall Python with: uv python install 3.12 --reinstall"
    }
    $help = uv run slipring --help | Out-String
    if ($help -notmatch "slipring") { Die "The slipring command did not print its help text." }
    Write-Log "CLI: ok"
}

function Write-Next {
    Write-Log ""
    Write-Log "Slipring is installed."
    Write-Log ""
    Write-Log "Do these once:"
    Write-Log "  1. Open Settings → Privacy & security → Camera and allow desktop apps to use the camera."
    Write-Log "     Do the same under Microphone."
    Write-Log "  2. Open OBS. Click Start Virtual Camera, then Stop Virtual Camera, then quit OBS."
    Write-Log "  3. Test the virtual camera:"
    Write-Log "       uv run python tools/test_card.py 20"
    Write-Log "     Then start Slipring:"
    Write-Log "       uv run slipring run"
    Write-Log "     In Google Meet, Zoom or Teams choose camera OBS Virtual Camera, mic CABLE Output,"
    Write-Log "     and your headphones as speaker. Never pick CABLE Input as the speaker."
    Write-Log ""
    if ($CableFresh) {
        Write-Log "Restart Windows if VB-Cable was just installed, so CABLE Output appears as a microphone."
    }
    $userPath = [Environment]::GetEnvironmentVariable("Path", "User")
    if (-not $userPath -or $userPath -notlike "*$env:USERPROFILE\.local\bin*") {
        Write-Log "Add $env:USERPROFILE\.local\bin to PATH if you want to run slipring from any folder."
    }
    Write-Log "Full Windows 11 notes: docs/setup-windows.md"
}

Set-Location $Root
if (-not (Test-Path (Join-Path $Root "pyproject.toml")) -or -not (Test-Path (Join-Path $Root "slipring"))) {
    Die "Run this script from a Slipring checkout."
}
Test-Windows11
Ensure-Uv
Ensure-Git
Ensure-Ffmpeg
Ensure-Obs
Ensure-Cable
Sync-Python
Invoke-Doctor
Write-Next
