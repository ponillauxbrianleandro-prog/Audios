#!/usr/bin/env bash
# Compila `llama-server` (llama.cpp, MIT) desde un commit fijo y lo deja en kernel_ai/bin/ para que viaje dentro del programa.
# Sin optimizaciones para la CPU de quien compila (GGML_NATIVE=OFF): tiene que andar en la computadora de cualquiera. El modelo NO va adentro.
set -euo pipefail
cd "$(dirname "$0")/.."
commit="$(python -c 'from kernel_ai.lengua.modelo import MODELO; print(MODELO["motor_commit"])')"
src="${LLAMA_SRC:-build/llama.cpp}"
if [ ! -f "$src/CMakeLists.txt" ]; then
  git init -q "$src"
  git -C "$src" fetch -q --depth 1 https://github.com/ggml-org/llama.cpp "$commit"
  GIT_LFS_SKIP_SMUDGE=1 git -C "$src" checkout -q FETCH_HEAD
fi
cmake -S "$src" -B "$src/build" -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF -DGGML_NATIVE=OFF -DLLAMA_CURL=OFF -DLLAMA_OPENSSL=OFF -DLLAMA_BUILD_UI=OFF
cmake --build "$src/build" --config Release --target llama-server -j 4
out="$(find "$src/build/bin" -name 'llama-server' -o -name 'llama-server.exe' | head -1)"
mkdir -p kernel_ai/bin
cp "$out" kernel_ai/bin/
cp "$src/LICENSE" kernel_ai/bin/LICENSE.llama.cpp
"kernel_ai/bin/$(basename "$out")" --version
