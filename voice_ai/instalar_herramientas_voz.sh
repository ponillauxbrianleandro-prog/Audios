#!/bin/bash
# Herramientas de voz del plan v2 (cada grupo en su propio entorno para que no se pisen las versiones de torch):
#   .venv_eval  → medir/«escuchar»: speechbrain (ECAPA), opensmile, Audiobox Aesthetics, UTMOSv2, DNSMOS, SQUIM, Parselmouth, WORLD, Whisper, jiwer
#   .venv_enh   → limpieza de voz: resemble-enhance;  .venv_enh2 → clearvoice (MossFormer2 48 kHz)
#   .venv_tts   → fuente expresiva: chatterbox-tts
# Uso:  ./instalar_herramientas_voz.sh [eval|enh|tts]   (sin argumento: los tres, uno tras otro)
set -u
cd "$(dirname "$0")"
CPU=https://download.pytorch.org/whl/cpu
inst() {  # inst <venv> <paquetes...>
  local v=$1; shift
  [ -d "$v" ] || uv venv --python 3.11 "$v"
  uv pip install --python "$v/bin/python" "$@"
}
grupo_eval() {
  inst .venv_eval torch torchaudio --index-url $CPU
  inst .venv_eval numpy scipy librosa soundfile pyloudnorm praat-parselmouth pyworld speechbrain opensmile speechmos faster-whisper jiwer audiobox_aesthetics \
       "git+https://github.com/sarulab-speech/UTMOSv2.git"
}
grupo_enh() {   # librosa==0.10.1 de resemble-enhance choca con clearvoice → cada uno en su entorno
  inst .venv_enh torch torchaudio --index-url $CPU
  inst .venv_enh resemble-enhance
}
grupo_enh2() {
  inst .venv_enh2 torch torchaudio --index-url $CPU
  inst .venv_enh2 clearvoice
}
grupo_tts() {
  inst .venv_tts chatterbox-tts
}
case "${1:-todo}" in
  eval) grupo_eval ;;
  enh) grupo_enh ;;
  enh2) grupo_enh2 ;;
  tts) grupo_tts ;;
  *) grupo_eval; grupo_enh; grupo_enh2; grupo_tts ;;
esac
echo "== LISTO =="
