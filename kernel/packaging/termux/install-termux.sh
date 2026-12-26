#!/data/data/com.termux/files/usr/bin/bash
# Instala Kernel en Android con Termux (https://termux.dev; mejor la versión de F-Droid) SIN clonar el repositorio: baja la rueda (wheel) publicada y verifica su huella SHA-256.
#
#   pkg install -y curl && curl -fsSL https://github.com/ponillauxbrianleandro-prog/Audios/releases/download/kernel-latest/install-termux.sh | bash
#   bash install-termux.sh [--boot]        # --boot: arranque automático al encender el teléfono (hace falta la app Termux:Boot)
#
# Variables (todas opcionales; sirven para probar sin la publicación):
#   KERNEL_WHEEL=/ruta/kernel_ai-X.Y.Z-py3-none-any.whl   usa esa rueda en vez de bajarla (no se verifica huella: la dio quien corre el script)
#   KERNEL_REPO=usuario/repositorio                        de dónde bajar la publicación (por defecto la de este proyecto)
#   KERNEL_RELEASE_TAG=kernel-latest                       etiqueta de la publicación
#
# Qué instala: Python con NumPy, SciPy y Pillow de los paquetes de Termux (ya compilados para el teléfono: no los compiles con pip), Starlette y Uvicorn (Python puro) y Kernel mismo.
# Qué NO instala: PyTorch (no hay ruedas para Android; solo hace falta para ENTRENAR StyleNet: pintar, aprender estilos con el ajuste clásico, investigar y armar juegos andan sin él).
# Godot no corre acá: en el teléfono Kernel arma y exporta el proyecto de Godot (zip) pero no lo puede verificar con el motor; eso se hace en una PC.
# Estado: se prueba en un contenedor de Termux (x86_64) en el flujo de GitHub Actions; en un teléfono real NO está probado (ver packaging/README.md).
set -euo pipefail

REPO="${KERNEL_REPO:-ponillauxbrianleandro-prog/Audios}"
TAG="${KERNEL_RELEASE_TAG:-kernel-latest}"
BASE="https://github.com/${REPO}/releases/download/${TAG}"

# Termux elige un espejo AL AZAR en cada `pkg` (si no elegiste uno con termux-change-repo) y alguno puede contestar 429/5xx un rato: la prueba del flujo de CI cayó una vez por un
# «429 Too Many Requests» de un espejo. Se reintenta (con espera creciente) y cada intento vuelve a elegir espejo; si los cuatro fallan, se corta con el mismo error de siempre.
reintentar() {
  local n=1
  until "$@"; do
    if [ "$n" -ge 4 ]; then return 1; fi
    echo "Falló «$*» (intento $n de 4; puede ser un espejo de Termux saturado). Espero $((n * 15)) s y reintento." >&2
    sleep $((n * 15))
    n=$((n + 1))
  done
}

reintentar pkg update -y
reintentar pkg install -y python python-numpy python-scipy python-pillow libjpeg-turbo libpng freetype curl

WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

if [ -n "${KERNEL_WHEEL:-}" ]; then
  [ -f "$KERNEL_WHEEL" ] || { echo "No existe KERNEL_WHEEL=$KERNEL_WHEEL" >&2; exit 2; }
  WHEEL="$KERNEL_WHEEL"
else
  # El nombre de la rueda lleva la versión (kernel_ai-X.Y.Z-py3-none-any.whl): se averigua de la publicación en vez de fijarlo acá.
  curl -fsSL "https://api.github.com/repos/${REPO}/releases/tags/${TAG}" -o "$WORK/release.json"
  NAME="$(python - "$WORK/release.json" <<'PY'
import json, sys
names = [a["name"] for a in json.load(open(sys.argv[1], encoding="utf-8")).get("assets", []) if a["name"].endswith(".whl")]
print(names[0] if names else "")
PY
)"
  [ -n "$NAME" ] || { echo "La publicación ${TAG} no tiene una rueda (.whl). ¿Terminó el flujo de GitHub Actions?" >&2; exit 3; }
  curl -fsSL "${BASE}/${NAME}" -o "$WORK/$NAME"
  curl -fsSL "${BASE}/SHA256SUMS.txt" -o "$WORK/SHA256SUMS.txt"
  WANT="$(awk -v n="$NAME" '$2 == n || $2 == "*" n {print $1}' "$WORK/SHA256SUMS.txt" | head -n1)"
  GOT="$(sha256sum "$WORK/$NAME" | awk '{print $1}')"
  if [ -z "$WANT" ] || [ "$WANT" != "$GOT" ]; then
    echo "La huella SHA-256 de $NAME NO coincide con SHA256SUMS.txt (esperada: ${WANT:-ninguna}, calculada: $GOT). No se instala." >&2
    exit 4
  fi
  echo "Huella verificada: $GOT"
  WHEEL="$WORK/$NAME"
fi

# No se actualiza pip: en Termux es un paquete del sistema y `pip install --upgrade pip` se niega («Installing pip is forbidden, this will break the python-pip package»; lo mostró la
# prueba en el contenedor de Termux del flujo de CI).
python -m pip install "starlette>=0.37" "uvicorn>=0.30"
# --no-deps: NumPy, SciPy y Pillow ya están (los de Termux); si pip intentara reinstalarlos los compilaría y tardaría una hora o fallaría.
python -m pip install --no-deps --force-reinstall "$WHEEL"

kernel doctor
echo
echo "Listo. Para abrir Kernel:   kernel serve --open      (si el navegador no se abre solo, abrí http://127.0.0.1:8765 a mano; con «Instalar app» queda como ícono)."
echo "Tus datos quedan en ~/.kernel (actualizar Kernel no los toca). Para actualizar: volvé a correr este instalador."

if [ "${1:-}" = "--boot" ]; then
  # Arranque automático al encender el teléfono: hace falta la app Termux:Boot instalada y abierta una vez.
  kernel service install --target termux
  echo "Arranque automático escrito en ~/.termux/boot/. Abrí Termux:Boot una vez para que Android lo permita."
fi
