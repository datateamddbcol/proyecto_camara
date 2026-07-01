$ErrorActionPreference = "Stop"

$venvPython = ".\.venv312\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    throw throw "No existe .venv312... ./scripts/setup.ps1 primero."
}

& $venvPython -m proyectocam --visual-only
