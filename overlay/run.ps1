param([switch]$Show)
$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot
$pythonPath = Join-Path $repoRoot '.venv-overlay/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $pythonPath)) {
    throw 'Create .venv-overlay and install overlay/requirements.txt first; see overlay/README.md.'
}
& $pythonPath -X utf8 (Join-Path $PSScriptRoot 'generate.py')
if ($LASTEXITCODE -ne 0) { throw 'Layout generation failed.' }
$appArgs = @((Join-Path $PSScriptRoot 'app.py'))
if ($Show) { $appArgs += '--show' }
& $pythonPath -X utf8 @appArgs
if ($LASTEXITCODE -ne 0) { throw 'Layout Help failed.' }
