$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    $resources = @()
    foreach ($file in 'report.html','comparison.html','preview.html','mods.html','checkup.html','icon.png','controls.js','en.json') {
        $resources += @('--add-data', "worldinspector/${file}:worldinspector")
    }
    python -m PyInstaller --log-level WARN --clean --onefile --windowed --name WorldInspector --icon worldinspector/icon.ico @resources start.py
    if ($LASTEXITCODE) { throw 'PyInstaller failed' }
} finally {
    Pop-Location
}
