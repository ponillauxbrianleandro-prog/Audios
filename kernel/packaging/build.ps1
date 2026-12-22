# Arma el ejecutable de Kernel con PyInstaller en Windows y lo prueba con packaging\smoke.py.
#   powershell -ExecutionPolicy Bypass -File packaging\build.ps1   →   kernel\dist\kernel\kernel.exe
# PREPARADO, SIN VERIFICAR: este script no se pudo correr acá (no hay Windows). Lo corre el flujo de GitHub Actions (.github/workflows/kernel.yml); mirá su resultado antes de publicar.
# Ojo con PowerShell: $ErrorActionPreference NO corta cuando un programa externo devuelve error, y `-File` termina con código 0 si el script no hace `exit`.
# Por eso cada comando externo pasa por Invoke-Checked, que sale con el código del programa que falló (si no, un smoke.py en rojo dejaría el flujo en verde).
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")

function Invoke-Checked {
    param([string]$Exe, [string[]]$Arguments)
    & $Exe @Arguments
    if ($LASTEXITCODE -ne 0) {
        Write-Host "FALLÓ (código $LASTEXITCODE): $Exe $($Arguments -join ' ')"
        exit $LASTEXITCODE
    }
}

$venv = "build\venv-package"
$py = "$venv\Scripts\python.exe"
if (Test-Path $venv) { Remove-Item -Recurse -Force $venv }
Invoke-Checked python @("-m", "venv", $venv)
Invoke-Checked $py @("-m", "pip", "install", "--quiet", "--upgrade", "pip")
Invoke-Checked $py @("-m", "pip", "install", "--quiet", ".[server]", "pyinstaller>=6.6")
Invoke-Checked $py @("-m", "PyInstaller", "--noconfirm", "--clean", "--distpath", "dist", "--workpath", "build\pyi", "packaging\kernel.spec")
# --compare-source: el mismo trabajo con el código fuente (el Python de este entorno) tiene que dar lo mismo que el paquete
Invoke-Checked $py @("packaging\smoke.py", "dist\kernel\kernel.exe", "--compare-source", $py)
