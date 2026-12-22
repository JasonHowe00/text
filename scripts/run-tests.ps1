$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$py = Join-Path $root ".tools\python311\python.exe"
if (-not (Test-Path -LiteralPath $py)) {
    Write-Error "Portable Python not found. Run scripts\bootstrap.ps1 first."
    exit 1
}
& $py -m pytest (Join-Path $root "tests") -q
exit $LASTEXITCODE
