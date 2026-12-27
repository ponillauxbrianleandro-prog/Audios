#!/usr/bin/env bash
# Arma el ejecutable de Kernel con PyInstaller (Linux y macOS) y lo prueba con packaging/smoke.py.
#   packaging/build.sh [PYTHON]            → kernel/dist/kernel/kernel  (carpeta autosuficiente)
# Usa un entorno virtual limpio en kernel/build/venv-package (solo lo que Kernel necesita + PyInstaller): así lo que se empaqueta es exactamente lo declarado en pyproject.toml.
# Lo arma y lo prueba GitHub Actions en ubuntu-24.04 y macos-15 (Apple Silicon; solo macOS 14 o más nuevo) y esta máquina de desarrollo (Linux x86_64); nada se probó en una Mac de una persona.
# Windows: packaging/build.ps1 (windows-2022 en GitHub Actions). Resultados con números: packaging/README.md.
set -euo pipefail
cd "$(dirname "$0")/.."
PY="${1:-python3}"
VENV=build/venv-package
rm -rf "$VENV" build/pyi dist
"$PY" -m venv "$VENV"
"$VENV/bin/python" -m pip install --quiet --upgrade pip
"$VENV/bin/python" -m pip install --quiet ".[server]" "pyinstaller>=6.6"
"$VENV/bin/python" -m PyInstaller --noconfirm --clean --distpath dist --workpath build/pyi packaging/kernel.spec
# KERNEL_BUILD_ONLY=1: solo armar (el flujo de GitHub Actions corre la prueba de humo como un paso aparte, para que un fallo no tape lo demás)
[ "${KERNEL_BUILD_ONLY:-}" = "1" ] && exit 0
# --compare-source: el mismo trabajo con el código fuente (el Python de este entorno) tiene que dar lo mismo que el paquete
"$VENV/bin/python" packaging/smoke.py dist/kernel/kernel --compare-source "$VENV/bin/python" --json-out build/smoke.json
