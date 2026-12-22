param(
    [int]$Seed = 20261221,
    [string]$Period = "2026-12-01",
    [string]$RunId,
    [string]$DataDir,
    [string]$OutFile
)

$ErrorActionPreference = "Stop"

$root = (Resolve-Path (Join-Path $PSScriptRoot "..\..\..\..")).Path
$artifactsDir = Join-Path $root "artifacts\verify-eastfin"
$python = (Get-Command python -ErrorAction Stop).Source

if (-not $RunId) {
    $RunId = "verify-" + (Get-Date -Format "yyyyMMdd-HHmmss")
}
if (-not $DataDir) {
    $DataDir = Join-Path $root ".verification-data\$RunId"
}
if (-not $OutFile) {
    $OutFile = Join-Path $artifactsDir "$RunId.txt"
}

$resultSource = Join-Path $artifactsDir "$RunId-result.json"
$replaySource = Join-Path $artifactsDir "$RunId-replay.json"
$auditOut = Join-Path $artifactsDir "$RunId-audit.json"
$rawDir = Join-Path $artifactsDir "$RunId-raw"
$evidenceOut = Join-Path $artifactsDir "$RunId-evidence.json"

New-Item -ItemType Directory -Force -Path $artifactsDir | Out-Null
Set-Content -LiteralPath $OutFile -Value "" -Encoding utf8

if (Test-Path -LiteralPath $DataDir) {
    Remove-Item -LiteralPath (Resolve-Path $DataDir) -Recurse -Force
}

$env:PYTHONPATH = Join-Path $root "src"

$doctorRaw = & $python -m eastfin.cli doctor 2>&1 | Tee-Object -FilePath $OutFile -Append
$doctorExit = $LASTEXITCODE
$doctorReady = $false
$doctorText = if ($doctorRaw) { ($doctorRaw -join "`n") } else { "" }
if ($doctorExit -eq 0) {
    try {
        $doctorJson = $doctorText | ConvertFrom-Json
        $doctorReady = $doctorJson.status -eq "ready"
    } catch {
        $doctorReady = $false
    }
}

if (-not $doctorReady) {
    $evidence = [pscustomobject]@{
        run_id = $RunId
        seed = $Seed
        period = $Period
        python = $python
        doctor_exit = $doctorExit
        doctor_ready = $doctorReady
        overall = 0
        transcript = $OutFile
    }
    $evidence | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $evidenceOut -Encoding utf8
    Write-Host "Doctor failed; evidence: $evidenceOut"
    exit 1
}

$demoRaw = & $python -m eastfin.cli run-demo `
    --seed $Seed `
    --data-dir $DataDir `
    --keep-data `
    --out $resultSource 2>&1 | Tee-Object -FilePath $OutFile -Append
$demoExit = $LASTEXITCODE

$resultPayload = $null
$resultIntegrity = $false
if (Test-Path -LiteralPath $resultSource) {
    try {
        $resultPayload = Get-Content -LiteralPath $resultSource -Raw | ConvertFrom-Json
        $resultIntegrity = [bool]$resultPayload.run.audit_integrity
    } catch {
        $resultPayload = $null
    }
}

$auditCopied = $false
if ($resultPayload) {
    $auditPayload = [pscustomobject]@{
        run_id = $resultPayload.run.run_id
        seed = $Seed
        period = $Period
        integrity = $resultIntegrity
        entries = $resultPayload.audit_entries
    }
    $auditPayload | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $auditOut -Encoding utf8
    $auditCopied = $true
}

$csvNames = @(
    "erp_general_ledger.csv",
    "invoicing.csv",
    "contracts.csv",
    "bank_statements.csv",
    "management_report.csv"
)
$csvs = @()
New-Item -ItemType Directory -Force -Path $rawDir | Out-Null
foreach ($name in $csvNames) {
    $path = Join-Path $DataDir $name
    $size = 0
    $hash = ""
    $exists = Test-Path -LiteralPath $path
    if ($exists) {
        $size = (Get-Item -LiteralPath $path).Length
        $hash = (Get-FileHash -Algorithm SHA256 -LiteralPath $path).Hash
        Copy-Item -LiteralPath $path -Destination (Join-Path $rawDir $name) -Force
    }
    $csvs += [pscustomobject]@{
        name = $name
        exists = $exists
        size = $size
        sha256 = $hash
    }
}

$replayRaw = & $python -m eastfin.cli replay `
    --seed $Seed `
    --data-dir $DataDir `
    --expect $resultSource `
    --out $replaySource 2>&1 | Tee-Object -FilePath $OutFile -Append
$replayExit = $LASTEXITCODE

$replayDeterministic = $false
if (Test-Path -LiteralPath $replaySource) {
    try {
        $replayPayload = Get-Content -LiteralPath $replaySource -Raw | ConvertFrom-Json
        $replayDeterministic = [bool]$replayPayload.run.deterministic_replay
    } catch {
        $replayDeterministic = $false
    }
}

$expectedClasses = @()
$detectedClasses = @()
if ($resultPayload -and $resultPayload.anomalies) {
    $expectedClasses = @($resultPayload.anomalies | ForEach-Object { $_.expected_root_cause } | Sort-Object -Unique)
    $detected = @{}
    foreach ($case in $resultPayload.cases) {
        if ($case.primary_root_cause) { $detected[$case.primary_root_cause] = $true }
        foreach ($cause in $case.contributing_causes) { $detected[$cause] = $true }
    }
    $detectedClasses = @($detected.Keys | Sort-Object)
}
$classMatch = @($expectedClasses | Where-Object { $_ -in $detectedClasses }).Count

$overall = (($doctorExit -eq 0) -and ($demoExit -eq 0) -and ($replayExit -eq 0) -and $resultIntegrity -and $replayDeterministic -and ($classMatch -eq 6))
if ($overall) {
    $finalExit = 0
} else {
    $finalExit = 1
}

$evidence = [pscustomobject]@{
    run_id = $RunId
    seed = $Seed
    period = $Period
    python = $python
    data_dir = $DataDir
    doctor_exit = $doctorExit
    doctor_ready = $doctorReady
    run_demo_exit = $demoExit
    replay_exit = $replayExit
    audit_integrity = $resultIntegrity
    audit_copied = $auditCopied
    replay_deterministic = $replayDeterministic
    class_match = $classMatch
    expected_class_total = 6
    expected_classes = $expectedClasses
    detected_classes = $detectedClasses
    overall = [bool]$overall
    transcript = $OutFile
    result = $resultSource
    replay_result = $replaySource
    audit = $auditOut
    raw_artifacts = $rawDir
    csv_total = $csvs.Count
    csvs = $csvs
}
$evidence | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $evidenceOut -Encoding utf8

Write-Host "Transcript: $OutFile"
Write-Host "Evidence: $evidenceOut"
Write-Host "Exit code: $finalExit"
exit $finalExit
