# Proyecto Python Base

Estructura inicial lista para comenzar a desarrollar en Python con:

- empaquetado moderno (`pyproject.toml`)
- entorno virtual local (`.venv`)
- pruebas con `pytest`
- lint con `ruff`

## 1) Instalar Python

En este equipo no se detecto `python` ni `py` en PATH. Instala Python 3.11+ y marca la opcion **Add python.exe to PATH**.

Opciones recomendadas:

- Descarga oficial: [python.org](https://www.python.org/downloads/)
- O con winget:

```powershell
winget install -e --id Python.Python.3.12
```

## 2) Configurar el proyecto

Desde la carpeta del proyecto:

```powershell
./scripts/setup.ps1
```

## 3) Ejecutar la app de ejemplo

```powershell
./scripts/run.ps1
```

## 4) Ejecutar pruebas y lint

```powershell
./scripts/test.ps1
./scripts/lint.ps1
```
