#!/usr/bin/env bash
# Regenerate a few sample lines with the round-4 pipeline and compare with the saved sample (ronda4/muestra_v2_informe.json).
#   bash voice_ai/verify_voice.sh [lines]      default lines: 01_0,04_0,04b_0   (CPU: several minutes; first run downloads the Chatterbox model)
set -euo pipefail
cd "$(dirname "$0")/.."
LINES="${1:-01_0,04_0,04b_0}"
OUT=voice_ai/_verify; mkdir -p $OUT
python3 voice_ai/ronda2/cortar_refs.py
voice_ai/.venv_tts2/bin/python voice_ai/ronda4/gen_cb_v2.py --refs 1 --semillas 7,21 --lineas "$LINES" --salida $OUT/cands
voice_ai/.venv_eval/bin/python voice_ai/ronda4/montar.py --cands $OUT/cands --salida $OUT/mont --lineas "$LINES"
voice_ai/.venv_eval/bin/python voice_ai/ronda4/seleccionar_v2.py --mont $OUT/mont --lineas "$LINES" --salida $OUT/muestra_verif
python3 voice_ai/verify_voice_report.py "$LINES"
