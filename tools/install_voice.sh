#!/usr/bin/env bash
# Recreate the voice environments (round-4 cloned narrator voice). Usage: bash tools/install_voice.sh [tts|eval|all]
#   voice_ai/.venv_tts2 : Chatterbox multilingual (MIT) + faster-whisper + parselmouth  (Python 3.11, torch 2.6 CPU)
#   voice_ai/.venv_eval : "ears" = ECAPA speaker sim, DNSMOS, Whisper/WER, Praat/WORLD/pedalboard/torchcrepe  (Python 3.11)
#   voice_ai/.venv_fx   : symlink to .venv_eval (the round-4 docs call it .venv_fx; same packages)
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; cd "$ROOT/voice_ai"
CPU=https://download.pytorch.org/whl/cpu
inst() { local v=$1; shift; [ -d "$v" ] || uv venv --python 3.11 "$v"; uv pip install --python "$v/bin/python" "$@"; }
grupo_tts() {
  inst .venv_tts2 "setuptools<81" wheel
  inst .venv_tts2 chatterbox-tts==0.1.7 torch==2.6.0 torchaudio==2.6.0 --extra-index-url $CPU
  inst .venv_tts2 faster-whisper praat-parselmouth soundfile scipy num2words
}
grupo_eval() {
  inst .venv_eval "setuptools<81" wheel
  inst .venv_eval torch torchaudio --index-url $CPU
  inst .venv_eval numpy scipy librosa soundfile pyloudnorm praat-parselmouth pyworld pedalboard torchcrepe speechbrain opensmile speechmos \
       faster-whisper jiwer num2words transformers
  [ -e .venv_fx ] || ln -s .venv_eval .venv_fx
}
case "${1:-all}" in tts) grupo_tts ;; eval) grupo_eval ;; *) grupo_tts; grupo_eval ;; esac
echo "== VOICE ENVS READY =="
