$ErrorActionPreference = "Stop"

$venvPython = ".\.venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    throw "No existe .venv. Ejecuta ./scripts/setup.ps1 primero."
}

& $venvPython -m proyectocam.fase2_deteccion_pies
