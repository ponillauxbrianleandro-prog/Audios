# Arma el ejecutable de Kernel con PyInstaller en Windows y lo prueba con packaging\smoke.py.
#   powershell -ExecutionPolicy Bypass -File packaging\build.ps1   ->   kernel\dist\kernel\kernel.exe
# Lo corre el flujo de GitHub Actions (.github/workflows/kernel.yml) en windows-2022; mira su resultado antes de publicar.
#
# IMPORTANTE: este archivo tiene que ser ASCII puro (sin acentos ni comillas tipograficas). Windows PowerShell 5.1 lee un .ps1 sin BOM con la pagina de codigos ANSI (cp1252),
# y un caracter como la O con tilde, en UTF-8, termina en una comilla tipografica que PowerShell toma como cierre de cadena: "The string is missing the terminator".
# (tests/test_packaging_tools.py lo comprueba.)
#
# Ojo con PowerShell: $ErrorActionPreference NO corta cuando un programa externo devuelve error, y `-File` termina con codigo 0 si el script no hace `exit`.
# Por eso cada comando externo pasa por Invoke-Checked, que sale con el codigo del programa que fallo (si no, un smoke.py en rojo dejaria el flujo en verde).
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")

function Invoke-Checked {
    param([string]$Exe, [string[]]$Arguments)
    & $Exe @Arguments
    if ($LASTEXITCODE -ne 0) {
        Write-Host "FALLO (codigo $LASTEXITCODE): $Exe $($Arguments -join ' ')"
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
# KERNEL_BUILD_ONLY=1: solo armar (el flujo de GitHub Actions corre la prueba de humo como un paso aparte, para que un fallo no tape lo demas)
if ($env:KERNEL_BUILD_ONLY -eq "1") { exit 0 }
# --compare-source: el mismo trabajo con el codigo fuente (el Python de este entorno) tiene que dar lo mismo que el paquete
Invoke-Checked $py @("packaging\smoke.py", "dist\kernel\kernel.exe", "--compare-source", $py, "--json-out", "build\smoke.json")
