param([Parameter(ValueFromRemainingArguments=$true)][string[]]$Arguments)
$projectPath = $PSScriptRoot
$env:TEMP = Join-Path $projectPath 'workspace\temporary'
$env:TMP = $env:TEMP
$env:PIP_CACHE_DIR = Join-Path $projectPath 'workspace\cache\pip'
$env:PYTHONPYCACHEPREFIX = Join-Path $projectPath 'workspace\cache\python'
$env:MPLCONFIGDIR = Join-Path $projectPath 'workspace\cache\matplotlib'
$env:PYTEST_ADDOPTS = '-o cache_dir=workspace/cache/pytest'
& (Join-Path $projectPath '.venv\Scripts\python.exe') (Join-Path $projectPath 'main.py') @Arguments
exit $LASTEXITCODE
