param([Parameter(Mandatory=$true)][ValidateRange(1,3650)][int]$RetentionDays)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $root
$env:TEMP = Join-Path $root 'workspace\temporary'
$env:TMP = $env:TEMP
$env:PYTHONPYCACHEPREFIX = Join-Path $root 'workspace\cache\python'
$env:MPLCONFIGDIR = Join-Path $root 'workspace\cache\matplotlib'
$env:PIP_CACHE_DIR = Join-Path $root 'workspace\cache\pip'
foreach ($directory in @($env:TEMP, $env:PYTHONPYCACHEPREFIX, $env:MPLCONFIGDIR, $env:PIP_CACHE_DIR, (Join-Path $root 'results\logs'))) { New-Item -ItemType Directory -Path $directory -Force | Out-Null }
if (-not $env:DT127_OFFICIAL_RESTIC_PASSWORD) {
    $lines = @(Get-Content -LiteralPath (Join-Path $root '.env') | Where-Object { $_ -match '^DT127_OFFICIAL_RESTIC_PASSWORD=' })
    if ($lines.Count -ne 1) { throw 'A single DT127_OFFICIAL_RESTIC_PASSWORD entry is required in the project .env.' }
    $env:DT127_OFFICIAL_RESTIC_PASSWORD = $lines[0].Substring('DT127_OFFICIAL_RESTIC_PASSWORD='.Length)
    if (-not $env:DT127_OFFICIAL_RESTIC_PASSWORD) { throw 'Official Restic password is empty.' }
}
$python = Join-Path $root '.venv\Scripts\python.exe'
$log = Join-Path $root ('results\logs\official_run_' + (Get-Date -Format 'yyyyMMdd_HHmmss') + '.log')
Start-Transcript -Path $log | Out-Null
try {
    & $python -c "import sys;sys.path.insert(0,'experiments');from official_preflight import basic_checks;c,p,f,m=basic_checks();print('Free bytes:',f,'minimum:',m);[print('BLOCKED:',x) for x in p];sys.exit(bool(p))"
    if ($LASTEXITCODE -ne 0) { throw 'Giai doan 1 or disk readiness failed; no backup started.' }
    & $python 'experiments\official_backup.py' '--retention-days' $RetentionDays
    if ($LASTEXITCODE -ne 0) { throw 'Backup preparation failed; inspect the log and rerun to resume.' }
    & $python 'experiments\official_preflight.py' '--retention-days' $RetentionDays
    if ($LASTEXITCODE -ne 0) { throw 'Official preflight failed; no trials started.' }
    & $python 'experiments\official_experiment.py' '--retention-days' $RetentionDays
    if ($LASTEXITCODE -ne 0) { throw 'Experiment interrupted or failed; inspect the log and rerun to resume.' }
} finally { Stop-Transcript | Out-Null }
