#!/data/data/com.termux/files/usr/bin/bash
# Instala Kernel en Android con Termux (https://termux.dev; mejor la versión de F-Droid).  Uso, desde la carpeta del repositorio:
#     bash kernel/packaging/termux/install.sh [--boot]
# PREPARADO, SIN VERIFICAR: no hay un teléfono en este entorno; se revisó con `bash -n` y shellcheck, no se corrió en Android.
# Qué instala: Python con NumPy, SciPy y Pillow de los paquetes de Termux (ya compilados para el teléfono: no los compiles con pip), Starlette y Uvicorn (Python puro) y Kernel mismo.
# Qué NO instala: PyTorch (no hay ruedas para Android; solo hace falta para ENTRENAR StyleNet: pintar, aprender estilos con el ajuste clásico, investigar y armar juegos andan sin él).
# Godot no corre acá: en el teléfono Kernel arma y exporta el proyecto de Godot (zip) pero no lo puede verificar con el motor; eso se hace en una PC.
set -euo pipefail

REPO="$(cd "$(dirname "$0")/../../.." && pwd)"
if [ ! -f "$REPO/kernel/pyproject.toml" ]; then
  echo "No encuentro kernel/pyproject.toml en $REPO: corré este script desde un clon del repositorio." >&2
  exit 2
fi

pkg update -y
pkg install -y python python-numpy python-scipy python-pillow libjpeg-turbo libpng freetype git

python -m pip install --upgrade pip
python -m pip install "starlette>=0.37" "uvicorn>=0.30"
# --no-deps: NumPy, SciPy y Pillow ya están (los de Termux); si pip intentara reinstalarlos los compilaría y tardaría una hora o fallaría.
python -m pip install --no-deps --no-build-isolation "$REPO/kernel"

kernel doctor
echo
echo "Listo. Para abrir Kernel:   kernel serve   → después abrí http://127.0.0.1:8765 en el navegador del teléfono."
echo "Tus datos quedan en ~/.kernel (actualizar Kernel no los toca)."

if [ "${1:-}" = "--boot" ]; then
  # Arranque automático al encender el teléfono: hace falta la app Termux:Boot instalada y abierta una vez.
  kernel service install --target termux
  echo "Arranque automático escrito en ~/.termux/boot/. Abrí Termux:Boot una vez para que Android lo permita."
fi
