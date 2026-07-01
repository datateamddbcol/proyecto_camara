$ErrorActionPreference = "Stop"

$venvPython = ".\.venv312\Scripts\python.exe"

Write-Host "Python que usará el script:"
& $venvPython -c "import sys; print(sys.executable)"

Write-Host "Versión:"
& $venvPython --version

Write-Host "Pygame:"
& $venvPython -m pip show pygame

& $venvPython -m proyectocam