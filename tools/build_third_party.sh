#!/usr/bin/env bash
# Clones and builds the GitHub tools that have no wheel (all git-ignored under third_party/, commits pinned). Safe to re-run.
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; cd "$ROOT"; mkdir -p third_party third_party/local third_party/bin
clone() { # name url commit
  [ -d "third_party/$1/.git" ] || git clone -q "$2" "third_party/$1" || { echo "!! clone $1 failed"; return 1; }
  (cd "third_party/$1" && git checkout -q "$3" 2>/dev/null || true)
}
if command -v apt-get >/dev/null; then (apt-get update -qq && apt-get install -y -qq libtool intltool libjson-c-dev libglib2.0-dev gettext autoconf automake) >/dev/null 2>&1 || echo "!! apt deps for libmypaint failed"; fi
# --- libmypaint (brush engine) + mypaint-brushes (.myb presets)
if clone libmypaint https://github.com/mypaint/libmypaint.git d5a88fb && [ ! -f third_party/local/lib/libmypaint-2.0.so ]; then
  (cd third_party/libmypaint && ./autogen.sh >/dev/null 2>&1 && ./configure --prefix="$ROOT/third_party/local" --disable-introspection --disable-gegl >/dev/null 2>&1 && make -j4 >/dev/null 2>&1 && make install >/dev/null 2>&1) || echo "!! libmypaint build failed (no brush overpaint then; gmic/xphoto passes still work)"
fi
clone mypaint-brushes https://github.com/mypaint/mypaint-brushes.git 08da4a4 || true
# --- C shim over libmypaint (batch strokes -> RGBA) used by engine/brush.py
[ -f third_party/local/lib/libmypaint-2.0.so ] && make -C tools >/dev/null 2>&1 || echo "!! libmypaint shim not built (engine/brush.py overpaint unavailable)"
# --- fogleman/primitive (Go): block-in masses of a reference (analysis only)
if clone primitive https://github.com/fogleman/primitive.git 0373c21 && [ ! -x third_party/bin/primitive ] && command -v go >/dev/null; then
  (cd third_party/primitive && [ -f go.mod ] || go mod init github.com/fogleman/primitive >/dev/null 2>&1
   cd third_party/primitive && GOTOOLCHAIN=local go get golang.org/x/image@v0.18.0 >/dev/null 2>&1; GOTOOLCHAIN=local go build -o ../bin/primitive . ) || echo "!! primitive build failed"
fi
# --- diffvg (differentiable vector graphics; optional: parametric shape fitting against silhouettes)
# Needs: bundled pybind11 swapped for v2.13.6 (the pinned one breaks on Python 3.13), poetry-free setup.py install.
if clone diffvg https://github.com/BachiLi/diffvg.git 85802a7; then
  (cd third_party/diffvg && git submodule update --init --recursive -q) 2>/dev/null
  if ! python -c "import diffvg" 2>/dev/null; then
    ( . .venv/bin/activate && pip install -q setuptools wheel cmake ninja \
      && cd third_party/diffvg && rm -rf pybind11 && git clone -q --depth 1 --branch v2.13.6 https://github.com/pybind/pybind11.git pybind11 \
      && DIFFVG_CUDA=0 python setup.py install >"${TMPDIR:-/tmp}/diffvg_build.log" 2>&1 ) \
      || echo "!! diffvg build failed (optional; plan B: scipy/numba optimiser in engine/compare.py) - see diffvg_build.log"
  fi
fi
# --- fogleman/sdf (round 4): signed-distance-function modelling -> marching cubes. NOT the PyPI "sdf" package (that is Scientific Data Format): use via sys.path
clone sdf_fogleman https://github.com/fogleman/sdf.git "" || true
echo "third_party done"
