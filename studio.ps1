# Windows PowerShell 5.1. Keep the source ASCII for legacy Windows locales.
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
$env:PYTHONUTF8 = '1'
Set-Location -LiteralPath $PSScriptRoot
$bin = Join-Path $PSScriptRoot 'bin'
$state = Join-Path $bin 'studio.json'
$engine = Join-Path $bin 'acemusic.exe'
$version = 'v0.2.1'
$archiveHash = 'e5ea68be30079d68787c393924e228745a86ddea87330e4ae61136667caefef9'
$exeHash = '1783c193fc0b232c2008fb03ac4d0f3fe95d3bc218b1707fb5b2b92388ff2405'

function Get-StudioHash($path) {
    $stream = [IO.File]::OpenRead($path)
    $sha = [Security.Cryptography.SHA256]::Create()
    try { return [BitConverter]::ToString($sha.ComputeHash($stream)).Replace('-', '') }
    finally { $sha.Dispose(); $stream.Dispose() }
}

function Install-StudioEngine {
    if (Test-Path -LiteralPath $engine) {
        if ((Get-StudioHash $engine) -ne $exeHash) {
            throw 'bin/acemusic.exe differs from the pinned release. Move it aside or use launch_studio.bat for a manual installation.'
        }
        return
    }
    [void][IO.Directory]::CreateDirectory($bin)
    $tmp = Join-Path $bin ([Guid]::NewGuid().ToString('N'))
    [void][IO.Directory]::CreateDirectory($tmp)
    try {
        $zip = Join-Path $tmp 'engine.zip'
        $url = "https://github.com/ACE-Music/ACE-Music-V1-Flash/releases/download/$version/acemusic-windows-amd64.zip"
        $ProgressPreference = 'SilentlyContinue'
        [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
        Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile $zip -TimeoutSec 180
        if ((Get-StudioHash $zip) -ne $archiveHash) { throw 'Archive SHA-256 mismatch.' }
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        [IO.Compression.ZipFile]::ExtractToDirectory($zip, $tmp)
        $file = Get-ChildItem -LiteralPath $tmp -Recurse -Filter acemusic.exe -File | Select-Object -First 1
        if (!$file -or (Get-StudioHash $file.FullName) -ne $exeHash) { throw 'Engine SHA-256 mismatch.' }
        [IO.File]::Move($file.FullName, $engine)
    } finally {
        if ((Split-Path -Parent $tmp) -eq $bin -and (Split-Path -Leaf $tmp) -match '^[0-9a-f]{32}$') {
            Remove-Item -LiteralPath $tmp -Recurse -Force
        }
    }
}

function Invoke-StudioCli {
    $result = & $engine @args --json
    if ($LASTEXITCODE -ne 0 -or !$result) { throw "acemusic $($args[0]) failed. See the message above." }
    return ($result | ConvertFrom-Json)
}

function Install-Studio {
    if ($env:PROCESSOR_ARCHITECTURE -ne 'AMD64') { throw 'Use Windows x64 PowerShell.' }
    Write-Host "[1/4] Checking official ACE Music $version ..."
    Install-StudioEngine
    Write-Host '[2/4] Checking GPU and model storage ...'
    $info = Invoke-StudioCli hardware
    $gpu = $info.hardware.gpus | Where-Object vendor -eq 'nvidia' | Select-Object -First 1
    if (!$gpu -or !$info.recommended.supported) {
        throw 'Automatic Windows setup requires a supported NVIDIA GPU and driver. See README for manual setup.'
    }
    Write-Host "$($gpu.name) / $($info.recommended.precision)"
    $modelArgs = @()
    if ($env:ACEMUSIC_MODELS) { $modelArgs = @('--models', $env:ACEMUSIC_MODELS) }
    elseif (Test-Path -LiteralPath '.\models' -PathType Container) { $modelArgs = @('--models', (Join-Path $PSScriptRoot 'models')) }
    elseif (Test-Path -LiteralPath $state) { $modelArgs = @('--models', (Get-Content -LiteralPath $state -Raw -Encoding UTF8 | ConvertFrom-Json).models) }
    $plan = Invoke-StudioCli download --dry-run @modelArgs
    if (!$plan.models -or !$plan.bytes -or $null -eq $plan.remaining_bytes) { throw 'Missing model download plan.' }
    $folder = [IO.Path]::GetFullPath($plan.models)
    Write-Host ("{0:N2} GiB to download for models in {1}" -f ($plan.remaining_bytes / 1GB),$folder)
    $root = [IO.Path]::GetPathRoot($folder)
    if ($root -match '^[A-Za-z]:') {
        $drive = [IO.DriveInfo]::new($root)
        if ($drive.AvailableFreeSpace -lt $plan.remaining_bytes) { throw "Not enough space for models on $root" }
    }
    if ($checkOnly) { return }
    Write-Host '[3/4] Preparing Python and GPU dependencies. First run may take several minutes ...'
    $python = $env:ACEMUSIC_PYTHON
    if (!$python) { $python = (Invoke-StudioCli setup).python }
    if (!$python -or !(Test-Path -LiteralPath $python -PathType Leaf)) { throw 'No Python runtime found. Check ACEMUSIC_PYTHON.' }
    $python = (Get-Item -LiteralPath $python).FullName
    & $python -I -c "import sys, acemusic, torch; sys.exit(0 if sys.version_info >= (3,10) else 1)"
    if ($LASTEXITCODE) { throw 'Python runtime check failed. Check the installation and ACEMUSIC_PYTHON.' }
    Write-Host '[4/4] Checking model files ...'
    if ($plan.remaining_bytes -gt 0) {
        & $engine download --models $folder
        if ($LASTEXITCODE) { throw 'Model download failed. Check disk space and connection, then run install.bat again.' }
    } else { Write-Host 'Reusing existing model files.' }
    $settings = @{python=$python; models=$folder} | ConvertTo-Json
    [IO.File]::WriteAllText("$state.tmp", $settings, [Text.UTF8Encoding]::new($false))
    Move-Item -LiteralPath "$state.tmp" -Destination $state -Force
    Write-Host 'Ready. Next time use launch_studio.bat.'
}

try {
    $mode = $args[0]
    $options = @($args | Select-Object -Skip 1)
    $checkOnly = $options -contains '--check'
    if ($mode -eq 'install') {
        Install-Studio
        if ($checkOnly -or $options -contains '--no-launch') { exit 0 }
    }
    $python = 'python'
    if (Test-Path -LiteralPath $state) {
        $saved = Get-Content -LiteralPath $state -Raw -Encoding UTF8 | ConvertFrom-Json
        $python = $saved.python
        if (!$env:ACEMUSIC_MODELS) { $env:ACEMUSIC_MODELS = $saved.models }
        if (!$env:ACEMUSIC_BIN) { $env:ACEMUSIC_BIN = $engine }
        if (!$env:ACEMUSIC_PYTHON) { $env:ACEMUSIC_PYTHON = $python }
        if (!(Test-Path -LiteralPath $python)) { throw 'Runtime missing. Run install.bat again.' }
    } elseif (Test-Path -LiteralPath '.\.venv\Scripts\python.exe') {
        $python = '.\.venv\Scripts\python.exe'
    } elseif ($env:ACEMUSIC_PYTHON) { $python = $env:ACEMUSIC_PYTHON }
    & $python (Join-Path $PSScriptRoot 'ace_studio_ui.py') @options
    exit $LASTEXITCODE
} catch {
    Write-Host "[ERROR] $($_.Exception.Message)" -ForegroundColor Red
    Write-Host 'See README.md for troubleshooting. Run install.bat to retry.'
    exit 1
}
