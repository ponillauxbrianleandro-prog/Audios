#!/bin/bash
# Herramientas de la v4 (mascota Blender, cadena de voz, tango con muestras reales).
# Todo se baja de PyPI / GitHub por `git clone` (la API y los zips de GitHub de terceros están bloqueados en la nube) / servidores públicos.
# Cada grupo es independiente y reanudable:   ./instalar_herramientas_v4.sh [apt|venvs|ears|muestras|soundfonts|sfizz|todo]
# Nada de esto se versiona: ext/, .venv_*, musica/sf2/ están en .gitignore.
set -u
RAIZ="$(cd "$(dirname "$0")/.." && pwd)"
EXT="$RAIZ/ext"
SF2="$RAIZ/episodio-005-vetusodon/musica/sf2"
mkdir -p "$EXT" "$SF2"

grupo_apt() {
  apt-get update -qq
  DEBIAN_FRONTEND=noninteractive apt-get install -y -qq libegl1 libgl1 libfontconfig1 libsndfile1 libsndfile1-dev fluidsynth fluid-soundfont-gm
}

grupo_venvs() {  # Blender (bpy 5.3 exige Python 3.13) y el entorno de render/audio
  cd "$RAIZ"
  [ -d .venv_bpy ] || uv venv --python 3.13 .venv_bpy
  uv pip install --python .venv_bpy/bin/python bpy numpy opencv-python-headless scipy pillow
  [ -d .venv_render ] || uv venv --python 3.13 .venv_render
  uv pip install --python .venv_render/bin/python numpy scipy opencv-python-headless scikit-image pedalboard pretty_midi mido music21 pyloudnorm soundfile skia-python numba colour-science
}

grupo_ears() {  # «oídos»: Python 3.11 porque madmom necesita numpy<2 y cython
  cd "$RAIZ/voice_ai"
  [ -d .venv_ears ] || uv venv --python 3.11 .venv_ears
  CPU=https://download.pytorch.org/whl/cpu
  uv pip install --python .venv_ears/bin/python torch torchaudio --index-url $CPU
  uv pip install --python .venv_ears/bin/python "numpy<2" scipy soundfile librosa pyloudnorm praat-parselmouth jiwer faster-whisper transformers
  uv pip install --python .venv_ears/bin/python panns-inference mosqito audiobox_aesthetics pedalboard
  uv pip install --python .venv_ears/bin/python cython setuptools wheel
  uv pip install --python .venv_ears/bin/python --no-build-isolation madmom \
    || uv pip install --python .venv_ears/bin/python --no-build-isolation "git+https://github.com/CPJKU/madmom.git"
  [ -d "$EXT/SpeechMOS" ] || git clone --depth 1 https://github.com/tarepan/SpeechMOS.git "$EXT/SpeechMOS"
}

clonar_parcial() {  # clonar_parcial <url> <carpeta> <patrón de sparse>...
  local url=$1 dir=$2; shift 2
  [ -d "$EXT/$dir/.git" ] && return 0
  git clone -q --depth 1 --filter=blob:none --no-checkout "$url" "$EXT/$dir"
  ( cd "$EXT/$dir" && printf '%s\n' "$@" | git sparse-checkout set --no-cone --stdin && git checkout -q )
}

grupo_muestras() {  # instrumentos reales: SFZ/WAV con licencia libre (ver creditos.md)
  # VSCO-2-CE (CC0): violín solista y de sección, cello, contrabajo solista, piano vertical, percusión latina, maderas
  clonar_parcial https://github.com/sgossner/VSCO-2-CE.git VSCO-2-CE \
    '/LICENSE' '/README.md' '/Strings/Solo Violin/' '/Strings/Violin Section/' '/Strings/Cello Section/' '/Strings/Solo Contrabass/' \
    '/Keys/Upright Piano/' '/Percussion/Guiro*' '/Percussion/Claves*' '/Percussion/BDrum*' '/Percussion/Cowbell*' '/Percussion/Conga*' '/Percussion/Quinto*' \
    '/Woodwinds/Clarinet/' '/Woodwinds/Flute/'
  # Splendid Grand Piano (SFZ completo) y Meatbass (contrabajo CC0, pizz + arco)
  clonar_parcial https://github.com/sfzinstruments/SplendidGrandPiano.git SplendidGrandPiano '/*'
  clonar_parcial https://github.com/sfzinstruments/karoryfer.meatbass.git karoryfer.meatbass '/*'
}

grupo_soundfonts() {  # bancos GM para el fuelle y respaldo (el acordeón de tango no existe como muestra libre)
  [ -f "$SF2/MuseScore_General.sf3" ] || curl -sS -L -o "$SF2/MuseScore_General.sf3" \
    https://ftp.osuosl.org/pub/musescore/soundfont/MuseScore_General/MuseScore_General.sf3
  [ -f "$SF2/FluidR3_GM.sf2" ] || cp /usr/share/sounds/sf2/FluidR3_GM.sf2 "$SF2/FluidR3_GM.sf2"
  if [ ! -f "$SF2/GeneralUser-GS.sf2" ]; then
    clonar_parcial https://github.com/mrbumpy409/GeneralUser-GS.git GeneralUser-GS '/*.sf2' '/LICENSE.txt'
    cp "$EXT"/GeneralUser-GS/*.sf2 "$SF2/GeneralUser-GS.sf2"
  fi
}

grupo_sfizz() {  # reproductor SFZ profesional (CLI sfizz_render: SFZ + MIDI → WAV)
  [ -x "$EXT/sfizz/build/library/bin/sfizz_render" ] && return 0
  [ -d "$EXT/sfizz/.git" ] || git clone --depth 1 --recurse-submodules --shallow-submodules https://github.com/sfztools/sfizz.git "$EXT/sfizz"
  cd "$EXT/sfizz"
  cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DSFIZZ_JACK=OFF -DSFIZZ_VST=OFF -DSFIZZ_LV2=OFF -DSFIZZ_PD=OFF -DSFIZZ_AU=OFF \
    -DSFIZZ_RENDER=ON -DSFIZZ_TESTS=OFF -DSFIZZ_BENCHMARKS=OFF -DSFIZZ_DEMOS=OFF -DSFIZZ_SHARED=OFF
  cmake --build build -j3
}

case "${1:-todo}" in
  apt) grupo_apt ;;  venvs) grupo_venvs ;;  ears) grupo_ears ;;  muestras) grupo_muestras ;;  soundfonts) grupo_soundfonts ;;  sfizz) grupo_sfizz ;;
  *) grupo_apt; grupo_venvs; grupo_ears; grupo_muestras; grupo_soundfonts; grupo_sfizz ;;
esac
echo "== LISTO =="
