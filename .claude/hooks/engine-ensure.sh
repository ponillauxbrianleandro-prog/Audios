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
exit 0
