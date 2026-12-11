#!/usr/bin/env bash
# One command to rebuild the whole toolbox in a fresh (ephemeral) container.
#   bash tools/bootstrap.sh            # everything (core + art + video + search + voice + blender)
#   bash tools/bootstrap.sh art video  # only some groups: core | art | video | search | voice | blender | all
# After it: source tools/env.sh && python tools/smoke_test.py
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; cd "$ROOT"
GROUPS_REQ="${*:-all}"
want() { [[ " $GROUPS_REQ " == *" all "* || " $GROUPS_REQ " == *" $1 "* ]]; }
step() { echo; echo "=== $*"; }

# ------------------------------------------------------------------ core (.venv, python 3.13): renderer, audio, ml, research basics
if want core || want art || want video || want search; then
  step core
  [ -d .venv ] || python3 -m venv .venv
  . .venv/bin/activate
  pip install -q --upgrade pip wheel "setuptools<81"
  pip install -q -r requirements-art.txt
  pip install -q -r requirements-audio.txt; pip install -q --no-deps tinysoundfont
  pip install -q torch torchaudio torchvision --index-url https://download.pytorch.org/whl/cpu
  pip install -q -r requirements-ml.txt
  pip install -q --force-reinstall --no-deps torchvision --index-url https://download.pytorch.org/whl/cpu
  pip install -q -r requirements-research.txt
  # skia-python links libEGL.so.1 (absent here): a tiny stub is enough because rendering is CPU only
  mkdir -p .venv/libshim && gcc -shared -fPIC -o .venv/libshim/libEGL.so.1 tools/shim/egl_stub.c
  if command -v npm >/dev/null && [ -f tools/fonts/package.json ]; then (cd tools/fonts && npm install --silent) || true; fi
  [ -f tools/fetch_models.py ] && python tools/fetch_models.py || true
fi
want art    && { step "art tools (pip)";   . .venv/bin/activate; pip install -q -r requirements-art2.txt || echo "!! some art packages failed"; pip install -q -r requirements-art3.txt || echo "!! some round-3 art packages failed"; pip install -q -r requirements-art4.txt || echo "!! some round-4 art packages failed"; pip install -q --no-deps image-similarity-measures phasepack || true; (apt-get install -y -qq libopengl0 libglu1-mesa >/dev/null 2>&1 || echo "!! libopengl0 missing: pymeshlab plugins will not load"); step "art tools (GitHub clones/builds)"; bash tools/build_third_party.sh; }
want video  && { step "video tools";       . .venv/bin/activate; pip install -q -r requirements-video.txt; python -m playwright install chromium >/dev/null 2>&1 || true; }
want search && { step "search tools";      . .venv/bin/activate; pip install -q -r requirements-search.txt; }
want voice  && { step "voice (Chatterbox clone of the owner's recording + eval venvs)"; bash tools/install_voice.sh; }
if want blender; then
  step "blender (bpy 5.3.1; Cycles CPU + Grease Pencil/EEVEE on Mesa software GL)"
  (apt-get install -y -qq libegl1 libegl-mesa0 libgl1-mesa-dri libgbm1 xvfb libxkbcommon0 libxi6 libxxf86vm1 libxfixes3 libsm6 >/dev/null 2>&1 || echo "!! Mesa/xvfb missing: Grease Pencil/EEVEE will not render")
  [ -d .venv_bpy ] || uv venv --python 3.13 .venv_bpy 2>/dev/null || python3.13 -m venv .venv_bpy
  uv pip install -q --python .venv_bpy/bin/python bpy==5.3.1 numpy pillow 2>/dev/null || .venv_bpy/bin/python -m pip install -q bpy==5.3.1 numpy pillow
fi
step "smoke test"
. tools/env.sh && python tools/smoke_test.py || true
