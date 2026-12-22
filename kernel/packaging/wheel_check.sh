#!/usr/bin/env bash
# Arma la rueda (wheel) de Kernel, la instala en un entorno NUEVO (no el código fuente) y corre packaging/smoke.py contra el `kernel` instalado.
#   packaging/wheel_check.sh [PYTHON] [opciones de smoke.py, p. ej. --compare-source PYTHON_CON_KERNEL]
# Prueba lo que se publicaría: si a la rueda le falta una plantilla de Godot, un archivo de la interfaz o una dependencia, acá se ve (en el código fuente no).
# Salida: kernel/build/wheel/*.whl  (build/ no entra en git).
set -euo pipefail
cd "$(dirname "$0")/.."
PY="${1:-python3}"
shift || true
BUILD=build/venv-wheel-build
CLEAN=build/venv-wheel-clean
rm -rf "$BUILD" "$CLEAN" build/wheel build/lib build/bdist.* kernel_ai.egg-info
"$PY" -m venv "$BUILD"
"$BUILD/bin/python" -m pip install --quiet --upgrade pip build
"$BUILD/bin/python" -m build --wheel --outdir build/wheel
"$PY" -m venv "$CLEAN"
"$CLEAN/bin/python" -m pip install --quiet --upgrade pip
"$CLEAN/bin/python" -m pip install --quiet "$(ls build/wheel/*.whl)[server]"
"$CLEAN/bin/python" packaging/smoke.py "$CLEAN/bin/kernel" "$@"
