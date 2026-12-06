#!/bin/bash
# Herramientas del plan v3 (cada grupo en su entorno para que no se pisen versiones):
#   .venv_ears → «oídos» del audio: PANNs (etiquetas AudioSet), AST (etiquetas AudioSet, 2.º tagger), madmom (tempo/pulso), basic-pitch (audio→MIDI),
#                torchcrepe (tono), librosa, parselmouth (HNR/jitter/formantes), pyloudnorm, DeepFilterNet (restauración)
#   .venv_tts2 → fuente de voz: chatterbox-tts (multilingüe, MIT) y piper-tts (es_AR)
# Uso:  ./instalar_herramientas_v3.sh [ears|tts2]    (sin argumento: ambos)
set -u
cd "$(dirname "$0")"
CPU=https://download.pytorch.org/whl/cpu
inst() {  # inst <venv> <paquetes...>
  local v=$1; shift
  [ -d "$v" ] || uv venv --python 3.11 "$v"
  uv pip install --python "$v/bin/python" "$@"
}
grupo_ears() {
  inst .venv_ears torch torchaudio --index-url $CPU
  inst .venv_ears "numpy<2" scipy soundfile librosa pyloudnorm praat-parselmouth torchcrepe transformers jiwer
  inst .venv_ears panns-inference
  inst .venv_ears cython setuptools wheel
  inst .venv_ears --no-build-isolation madmom || inst .venv_ears --no-build-isolation "git+https://github.com/CPJKU/madmom.git"
  inst .venv_ears "basic-pitch[onnx]" || inst .venv_ears basic-pitch onnxruntime
  inst .venv_ears deepfilternet
}
grupo_tts2() {
  inst .venv_tts2 chatterbox-tts piper-tts
}
case "${1:-todo}" in
  ears) grupo_ears ;;
  tts2) grupo_tts2 ;;
  *) grupo_ears; grupo_tts2 ;;
esac
echo "== LISTO =="
