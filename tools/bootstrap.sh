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

# Motor de voz en venv propio (Python 3.11, torch 2.6 CPU): Chatterbox multilingüe (licencia MIT). XTTS-v2 se descartó (no comercial).
if [ ! -d .venv-chatterbox ]; then
  PY311="$(command -v python3.11 || true)"
  if [ -n "$PY311" ]; then "$PY311" -m venv .venv-chatterbox; else uv venv --python 3.11 .venv-chatterbox; fi
fi
.venv-chatterbox/bin/python -m pip install -q --upgrade pip wheel "setuptools<81" 2>/dev/null || uv pip install -q --python .venv-chatterbox/bin/python wheel "setuptools<81"
.venv-chatterbox/bin/python -m pip install -q chatterbox-tts==0.1.7 torch==2.6.0 torchaudio==2.6.0 --extra-index-url https://download.pytorch.org/whl/cpu \
  || uv pip install -q --python .venv-chatterbox/bin/python chatterbox-tts==0.1.7 torch==2.6.0 torchaudio==2.6.0 --extra-index-url https://download.pytorch.org/whl/cpu

# skia-python enlaza libEGL.so.1 (ausente aquí): stub mínimo; el render por CPU no la usa
mkdir -p .venv/libshim
gcc -shared -fPIC -o .venv/libshim/libEGL.so.1 tools/shim/egl_stub.c

# fuentes libres (OFL) desde npm para rótulos y carteles
if command -v npm >/dev/null && [ -f tools/fonts/package.json ]; then (cd tools/fonts && npm install --silent) || true; fi

if [ "${1:-}" != "--sin-modelos" ]; then python tools/fetch_models.py; fi
. tools/env.sh
python tools/smoke_test.py
