# Set up (first time only) and run one xlbench command, for example:
#   .\run.ps1 run --filters protectai-v2 --languages en
#   .\run.ps1 report
#   .\run.ps1 test
$ErrorActionPreference = "Stop"

# The environment and model weights live outside the project (and outside OneDrive).
$Home_ = Join-Path $env:USERPROFILE ".cache\xlingual-bench"
$Python = Join-Path $Home_ "venv\Scripts\python.exe"
$env:HF_HOME = Join-Path $Home_ "hf"
$env:HF_HUB_DISABLE_TELEMETRY = "1"
$env:PYTHONPATH = Join-Path $PSScriptRoot "src"

if (-not (Test-Path $Python)) {
    py -3.13 -m venv (Join-Path $Home_ "venv")
    & $Python -m pip install --upgrade pip
    & $Python -m pip install -r (Join-Path $PSScriptRoot "requirements.txt")
    if ($LASTEXITCODE -ne 0) { throw "package installation failed" }
}

Push-Location $PSScriptRoot
try {
    if ($args.Count -gt 0 -and $args[0] -eq "test") {
        & $Python -m pytest -q
    } else {
        & $Python -m xlbench @args
    }
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
