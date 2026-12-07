#!/usr/bin/env bash
# Reinstala TODAS las herramientas del canal en un contenedor nuevo (es efímero).
# Uso: bash tools/bootstrap.sh [--sin-modelos]
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; cd "$ROOT"

[ -d .venv ] || python3 -m venv .venv
. .venv/bin/activate
pip install -q --upgrade pip wheel "setuptools<81"      # pyworld necesita pkg_resources

pip install -r requirements-art.txt
pip install -r requirements-audio.txt                   # (tinysoundfont se instala aparte: arrastra pyaudio)
pip install --no-deps tinysoundfont
# PyTorch solo CPU (el contenedor no tiene GPU); torchvision DEBE venir del mismo índice
pip install torch torchaudio torchvision --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements-ml.txt
pip install --force-reinstall --no-deps torchvision --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements-research.txt
[ -f requirements-tts.txt ] && pip install -r requirements-tts.txt || true

# skia-python enlaza libEGL.so.1 (ausente aquí): stub mínimo; el render por CPU no la usa
mkdir -p .venv/libshim
gcc -shared -fPIC -o .venv/libshim/libEGL.so.1 tools/shim/egl_stub.c

# fuentes libres (OFL) desde npm para rótulos y carteles
if command -v npm >/dev/null && [ -f tools/fonts/package.json ]; then (cd tools/fonts && npm install --silent) || true; fi

if [ "${1:-}" != "--sin-modelos" ]; then python tools/fetch_models.py; fi
. tools/env.sh
python tools/smoke_test.py
