$ErrorActionPreference = "Stop"

function Get-PythonCommand {
    if (Get-Command py -ErrorAction SilentlyContinue) {
        return "py -3"
    }
    if (Get-Command python -ErrorAction SilentlyContinue) {
        return "python"
    }
    if (Get-Command python3 -ErrorAction SilentlyContinue) {
        return "python3"
    }
    throw "No se encontro Python en PATH. Instala Python 3.11+ y vuelve a ejecutar este script."
}

$pythonCmd = Get-PythonCommand
Write-Host "Usando comando de Python: $pythonCmd"

if (-not (Test-Path ".venv")) {
    Write-Host "Creando entorno virtual .venv..."
    Invoke-Expression "$pythonCmd -m venv .venv"
}

$venvPython = ".\.venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    throw "No se pudo encontrar $venvPython."
}

Write-Host "Actualizando pip..."
& $venvPython -m pip install --upgrade pip

Write-Host "Instalando dependencias..."
& $venvPython -m pip install -r requirements-dev.txt

Write-Host "Proyecto listo para iniciar."
