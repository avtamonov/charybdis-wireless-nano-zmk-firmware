$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot
$pythonPath = Join-Path $repoRoot '.venv-overlay/Scripts/python.exe'
& $pythonPath -X utf8 (Join-Path $PSScriptRoot 'generate.py')
if ($LASTEXITCODE -ne 0) { throw 'Layout generation failed.' }
& $pythonPath -X utf8 -m PyInstaller --noconfirm --clean --windowed --onedir `
    --name LayoutHelp --distpath (Join-Path $repoRoot 'dist') `
    --workpath (Join-Path $repoRoot 'tmp/overlay-build') `
    --specpath (Join-Path $repoRoot 'tmp') `
    --add-data "$(Join-Path $PSScriptRoot 'assets/layout.json');assets" `
    (Join-Path $PSScriptRoot 'app.py')
if ($LASTEXITCODE -ne 0) { throw 'Packaging failed.' }
Write-Host "Built: $(Join-Path $repoRoot 'dist/LayoutHelp/LayoutHelp.exe')"
