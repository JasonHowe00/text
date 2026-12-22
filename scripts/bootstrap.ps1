$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$tools = Join-Path $root ".tools"
$py = Join-Path $tools "python311\python.exe"
$zip = Join-Path $tools "python311.zip"

if (-not (Test-Path -LiteralPath $py)) {
    if (-not (Test-Path -LiteralPath $zip)) {
        Write-Error "Python 3.11 runtime is missing. Place python-3.11.9-embed-amd64.zip under .tools as python311.zip and try again."
        exit 1
    }
    Expand-Archive -LiteralPath $zip -DestinationPath (Join-Path $tools "python311") -Force
}

$pth = Join-Path $tools "python311\python311._pth"
if (Test-Path -LiteralPath $pth) {
    $pthContent = Get-Content -LiteralPath $pth
    if ($pthContent -notcontains "Lib\site-packages") {
        Set-Content -LiteralPath $pth -Value @(
            "python311.zip",
            ".",
            "Lib\site-packages",
            "",
            "# Uncomment to run site.main() automatically",
            "import site"
        )
    }
}

$getPip = Join-Path $tools "get-pip.py"
if (-not (Test-Path -LiteralPath $getPip)) {
    Write-Error "get-pip.py is missing under .tools."
    exit 1
}
& $py $getPip --no-warn-script-location
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$localPackages = @(
    (Join-Path $root "vendor\langgraph-1.3.5\libs\sdk-py"),
    (Join-Path $root "vendor\langgraph-1.3.5\libs\checkpoint"),
    (Join-Path $root "vendor\langgraph-1.3.5\libs\checkpoint-sqlite"),
    (Join-Path $root "vendor\langgraph-1.3.5\libs\prebuilt"),
    (Join-Path $root "vendor\langgraph-1.3.5\libs\langgraph")
)

$pipArgs = @(
    "-m", "pip", "install", "--no-warn-script-location", "--no-build-isolation"
) + $localPackages
& $py @pipArgs
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $py -m pip install --no-warn-script-location pytest
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Write-Host "Bootstrap complete."
