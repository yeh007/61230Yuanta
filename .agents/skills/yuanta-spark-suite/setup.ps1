#Requires -Version 5.1
Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$SkillDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$VenvDir = Join-Path $SkillDir ".venv"
$VenvPython = Join-Path $VenvDir "Scripts\python.exe"
$ReqFile = Join-Path $SkillDir "requirements.txt"
$EnvExample = Join-Path $SkillDir ".env.example"
$EnvFile = Join-Path $SkillDir ".env"

Write-Host "[1/5] Checking Python..."
python --version
if ($LASTEXITCODE -ne 0) { throw "Python check failed (exit code $LASTEXITCODE)." }

Write-Host "[2/5] Checking .NET 8 runtime..."
$dotnetCmd = Get-Command dotnet -ErrorAction SilentlyContinue
if ($null -ne $dotnetCmd) {
    dotnet --list-runtimes
} else {
    Write-Warning ".NET CLI ('dotnet') not found in PATH. YuantaSparkAPI.dll targets .NET 8.0; install .NET 8 SDK/Runtime if bundled coreclr loading fails."
}

if (-not (Test-Path $VenvPython)) {
    Write-Host "[3/5] Creating virtual environment at $VenvDir ..."
    python -m venv $VenvDir
    if ($LASTEXITCODE -ne 0) { throw "Failed to create virtual environment (exit code $LASTEXITCODE)." }
} else {
    Write-Host "[3/5] Virtual environment already exists at $VenvDir"
}

Write-Host "[4/5] Installing pythonnet and dependencies..."
& $VenvPython -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw "Failed to upgrade pip (exit code $LASTEXITCODE)." }
& $VenvPython -m pip install -r $ReqFile
if ($LASTEXITCODE -ne 0) { throw "Failed to install requirements (exit code $LASTEXITCODE)." }

if (-not (Test-Path $EnvFile)) {
    Copy-Item $EnvExample $EnvFile
    Write-Host "[5/5] Created .env from .env.example at $EnvFile"
} else {
    Write-Host "[5/5] .env already exists at $EnvFile (left untouched)"
}

Write-Host ""
Write-Host "Setup complete! Next steps:"
Write-Host "  1. Edit $EnvFile and fill in YUANTA_ACCOUNT, YUANTA_PASSWORD, YUANTA_SDK_DIR (and YUANTA_CERT_PATH/YUANTA_CERT_PASSWORD if using PFX mode)."
Write-Host "  2. Verify installation:"
Write-Host "     & `"$VenvPython`" `"$(Join-Path $SkillDir 'scripts\query_quote.py')`" --help"
