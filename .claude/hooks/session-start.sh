#!/bin/bash
# SessionStart (solo en sesiones en la nube): deja el motor listo sin bloquear el inicio.
# - Si ya está al día, `engine ensure` termina en ~0,1 s y no imprime nada.
# - Si falta instalar (contenedor nuevo), lanza bootstrap.sh en segundo plano y avisa en UNA línea.
set -uo pipefail
[ "${CLAUDE_CODE_REMOTE:-}" = "true" ] || exit 0
cd "${CLAUDE_PROJECT_DIR:-.}" || exit 0
[ -x engine/bin/engine ] || exit 0
engine/bin/engine ensure --background 2>&1 | tail -n 1
exit 0
