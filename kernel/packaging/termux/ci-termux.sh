#!/data/data/com.termux/files/usr/bin/bash
# Corre DENTRO del contenedor de Termux (termux/termux-docker, x86_64) que levanta el flujo de GitHub Actions: instala Kernel con el MISMO install-termux.sh que se publica,
# sin clonar el proyecto, y corre packaging/smoke.py contra el `kernel` instalado. Deja en /mnt/out el resultado (estado-termux.json, install.log, smoke.log, smoke.json).
#   /mnt/rueda/*.whl           la rueda que armó el flujo (solo lectura)
#   /mnt/kernel/               el árbol kernel/ del repositorio (solo lectura; se usa packaging/smoke.py, tests/fixtures y el instalador)
#   /mnt/out/                  salida (escribible)
# Lo que esto prueba y lo que no: un Termux x86_64 sobre un núcleo de Linux de escritorio (con la libc de Android, bionic, y los paquetes de Termux); NO es un teléfono (otro procesador,
# otro núcleo, otra memoria, sin pantalla ni navegador). Un resultado verde acá no equivale a «anda en el teléfono».
set -uo pipefail

RUEDA=/mnt/rueda
REPO=/mnt/kernel
OUT=/mnt/out
mkdir -p "$OUT"
estado() { printf '{"installed": %s, "smoke": %s}\n' "$1" "$2" > "$OUT/estado-termux.json"; }
estado false null

WHEEL="$(ls "$RUEDA"/*.whl 2>/dev/null | head -n1)"
[ -n "$WHEEL" ] || { echo "No hay rueda en $RUEDA" >&2; exit 2; }

echo "=== instalar con install-termux.sh (rueda: $(basename "$WHEEL")) ==="
KERNEL_WHEEL="$WHEEL" bash "$REPO/packaging/termux/install-termux.sh" 2>&1 | tee "$OUT/install.log"
if [ "${PIPESTATUS[0]}" -ne 0 ]; then
  echo "MAL: la instalación falló" >&2
  exit 1
fi
estado true null

echo "=== python y bibliotecas nativas ==="
python - <<'PY' 2>&1 | tee "$OUT/versions.log"
import platform, sys
import numpy, scipy, PIL
print("python", sys.version.split()[0], platform.machine(), platform.system())
print("numpy", numpy.__version__, "· scipy", scipy.__version__, "· pillow", PIL.__version__)
PY

echo "=== prueba de humo del programa instalado ==="
python "$REPO/packaging/smoke.py" "$(command -v kernel)" --json-out "$OUT/smoke.json" 2>&1 | tee "$OUT/smoke.log"
code="${PIPESTATUS[0]}"
if [ -f "$OUT/smoke.json" ]; then
  estado true "$(cat "$OUT/smoke.json")"
fi
echo "smoke.py terminó con código $code"
exit "$code"
