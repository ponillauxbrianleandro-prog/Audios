# source tools/env.sh  -> variables de entorno del proyecto
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export HF_HOME="$ROOT/models/hf"
export LD_LIBRARY_PATH="$ROOT/.venv/libshim:${LD_LIBRARY_PATH:-}"
export PYTHONPATH="$ROOT:${PYTHONPATH:-}"
export TOKENIZERS_PARALLELISM=false
[ -f "$ROOT/.venv/bin/activate" ] && . "$ROOT/.venv/bin/activate"
