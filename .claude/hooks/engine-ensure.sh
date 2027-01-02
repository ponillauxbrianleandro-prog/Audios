#!/bin/bash
# SessionStart (solo en sesiones en la nube): deja el motor (engine/) listo sin bloquear el inicio. Convive con session-start.sh (Qwen3-TTS y video toolkit),
# que es de otro trabajo del repo y no se toca: settings.json registra los dos y corren en paralelo.
# - Si ya está al día, `engine ensure` termina en ~0,1 s y no imprime nada.
# - Si falta algo (contenedor nuevo, o el núcleo viene del caché del entorno pero falta lo diferido: el modelo de voz y, solo si los binarios de Roblox de la
#   rama (engine/vendor/roblox-tools) no se pueden usar en esta máquina, compilar rojo/lune/stylua/selene), lanza
#   `bootstrap.sh --all` en segundo plano (engine ensure) y avisa en UNA línea.
set -uo pipefail
[ "${CLAUDE_CODE_REMOTE:-}" = "true" ] || exit 0
cd "${CLAUDE_PROJECT_DIR:-.}" || exit 0
[ -x engine/bin/engine ] || exit 0
engine/bin/engine ensure --background 2>&1 | tail -n 1
# Las dos redes de visión de Kernel viven dentro del repo pero fuera de git: un contenedor nuevo no las trae y sin ellas fallan ~50 pruebas. Se bajan en
# segundo plano (huella fija en kernel/tools/fetch_models.py).
if [ -f kernel/packaging/fetch_models.sh ] && { [ ! -f kernel/kernel_ai/models/u2netp.npz ] || [ ! -f kernel/kernel_ai/models/movenet_lightning.npz ] || [ ! -f kernel/kernel_ai/models/cara_478.npz ]; }; then
  nohup bash kernel/packaging/fetch_models.sh python3 >"${TMPDIR:-/tmp}/kernel-redes.log" 2>&1 &
  echo "kernel: bajando las redes de visión en segundo plano (registro en ${TMPDIR:-/tmp}/kernel-redes.log)"
fi
# Los modelos de visión de la Academia (~1,7 GB en total, huella fija), en la carpeta del motor: las pruebas usan un KERNEL_HOME temporal y en otro lado no los ven.
if [ -x /opt/kernel-engine/venv/bin/python ] && [ ! -d /opt/kernel-engine/models/ojos ]; then
  mkdir -p /opt/kernel-engine/models/ojos
  (cd kernel && nohup /opt/kernel-engine/venv/bin/python -m kernel_ai.cli ojos descargar >"${TMPDIR:-/tmp}/kernel-ojos.log" 2>&1 &)
  echo "kernel: bajando los modelos de visión en segundo plano (registro en ${TMPDIR:-/tmp}/kernel-ojos.log)"
fi
# El diccionario de fábrica de Kernel (más de 100 MB, fuera de git): se arma en segundo plano desde fuentes abiertas.
if [ -f kernel/tools/fetch_dict.py ] && [ ! -f kernel/kernel_ai/data/lengua.sqlite ]; then
  # WordNet: el sitio oficial no está en la lista de red del entorno; Debian distribuye el mismo archivo (fetch_dict usa /usr/share/wordnet si está)
  nohup sh -c '[ -f /usr/share/wordnet/data.noun ] || apt-get install -y -qq wordnet-base; nice -n 10 python3 kernel/tools/fetch_dict.py' >"${TMPDIR:-/tmp}/kernel-diccionario.log" 2>&1 &
  echo "kernel: armando el diccionario en segundo plano (registro en ${TMPDIR:-/tmp}/kernel-diccionario.log)"
fi
exit 0
