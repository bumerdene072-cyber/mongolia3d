param(
    [string]$Destination = "D:\mongolia-spectral",
    [ValidateRange(1,5)][int]$Workers = 3
)
$ErrorActionPreference = "Stop"
$Repo = Split-Path -Parent $PSScriptRoot
Push-Location $Repo
try {
    python -m pip install -r pipelines/requirements-tiles.txt requests shapely
    if ($LASTEXITCODE -ne 0) { throw "Python dependency installation failed" }
    python scripts/install_full_spectral.py "$Destination" --workers $Workers
    if ($LASTEXITCODE -ne 0) { throw "Download or validation stopped. Run the same command to resume." }
    Write-Host "COMPLETE: $Destination\national-spectral-completion.json"
} finally { Pop-Location }
