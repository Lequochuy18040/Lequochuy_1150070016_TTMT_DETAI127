$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $root
$env:TEMP = Join-Path $root 'workspace\temporary'
$env:TMP = $env:TEMP
$env:PYTHONPYCACHEPREFIX = Join-Path $root 'workspace\cache\python'
$env:MPLCONFIGDIR = Join-Path $root 'workspace\cache\matplotlib'
$env:PIP_CACHE_DIR = Join-Path $root 'workspace\cache\pip'
foreach ($directory in @($env:TEMP,$env:PYTHONPYCACHEPREFIX,$env:MPLCONFIGDIR,$env:PIP_CACHE_DIR)) { New-Item -ItemType Directory -Path $directory -Force | Out-Null }
& (Join-Path $root '.venv\Scripts\python.exe') (Join-Path $root 'main.py') --generate --dataset dataset_03
exit $LASTEXITCODE
