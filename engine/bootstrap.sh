#!/usr/bin/env bash
# engine/bootstrap.sh — reconstruye el motor desde cero en $KERNEL_ENGINE_HOME (por defecto /opt/kernel-engine).
# Idempotente: cada paso deja una marca ligada al hash de su sección de versions.lock.json y se omite si ya está hecho.
# Todo lo que se descarga se verifica contra el SHA-256 fijado en versions.lock.json.
#
# Uso:  engine/bootstrap.sh [--all] [--jobs N] [--list] [--only paso[,paso]] [--skip paso[,paso]] [--force]
# Pasos: apt godot templates blender ucupaint venv torch roblox cargo godot-mcp android whisper material-maker finalize
#
# DOS PERFILES (por qué): el script de instalación de un entorno de la nube solo se guarda en caché si termina en unos 5 minutos (docs de Claude Code, «Environment
# caching»); si tarda más, TODOS los chats nuevos lo repiten entero antes de abrirse. Por eso:
#   · sin opciones = NÚCLEO: lo que se instala en paralelo en ≈3 min (apt godot templates blender ucupaint venv torch roblox godot-mcp android material-maker + whisper si la red llega).
#                    `roblox` = Rojo, Lune, StyLua y selene YA COMPILADOS que vienen en la rama (engine/vendor/roblox-tools): se verifica el SHA-256 y se extraen (≈10 s).
#   · --all        = núcleo + DIFERIDOS: cargo (compila rojo/lune/stylua/selene SOLO si `roblox` no pudo dejarlos: otra máquina o glibc vieja; ≈9–17 min) y los pasos «blandos» que el
#                    núcleo dejó pendientes (whisper). Lo hace
#                    `engine ensure` (el hook de inicio lo lanza en segundo plano); `installed.json` anota qué quedó pendiente y `engine status` lo muestra.
# Los pasos independientes corren a la vez (--jobs N, por defecto 4; 1 = en serie); cada uno espera a los que necesita (DEPS).
set -uo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOCK="$REPO/engine/versions.lock.json"
PREFIX="${KERNEL_ENGINE_HOME:-/opt/kernel-engine}"
export KERNEL_ENGINE_HOME="$PREFIX"
STEPS=(apt godot templates blender ucupaint venv torch roblox cargo godot-mcp android whisper material-maker finalize)
OPTIONAL=(material-maker torch roblox)  # si solo fallan estos, el motor se da por instalado (el log dice cuál faltó); si falla `roblox`, queda `cargo` (compilar) como respaldo
DEFERRED=(cargo)                       # fuera del núcleo: compilar rojo+lune+stylua+selene tarda ≈9 min y el script de la nube no entraría en el caché
SOFT=(whisper)                         # en el núcleo, si la red de esa fase no llega al CDN del modelo, queda pendiente en vez de fallar (--all o --only lo vuelven obligatorio)
declare -A DEPS=([godot]="apt" [ucupaint]="apt blender" [torch]="venv" [whisper]="venv" [android]="apt" [material-maker]="apt godot venv")
declare -A AFTER=([cargo]="roblox")      # solo ORDEN, sin dependencia dura: `cargo` (compilar) espera a que `roblox` termine, ande o no, para compilar únicamente lo que falte
declare -A SECTION=([apt]=apt [godot]=godot [templates]=export_templates [blender]=blender [ucupaint]=ucupaint [venv]=python [torch]=python [roblox]=roblox_tools [cargo]=cargo
                    [godot-mcp]=godot_mcp [android]=android [whisper]=whisper [material-maker]=material_maker [finalize]=schema_version)
ONLY="" SKIP="" FORCE=0 ALL=0 JOBS="${KENGINE_JOBS:-4}" MARKER_OF=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --list) printf '%s\n' "${STEPS[@]}"; exit 0 ;;
    --only) ONLY="$2"; shift 2 ;;
    --skip) SKIP="$2"; shift 2 ;;
    --force) FORCE=1; shift ;;
    --all) ALL=1; shift ;;
    --jobs) JOBS="$2"; shift 2 ;;
    --marker) MARKER_OF="$2"; shift 2 ;;   # consulta: imprime la ruta de la marca de ese paso con el hash actual de su sección (engine/core/kengine/install.py la usa)
    *) echo "opción desconocida: $1" >&2; exit 2 ;;
  esac
done
[[ "$JOBS" =~ ^[1-9][0-9]*$ ]] || { echo "--jobs: hace falta un entero ≥ 1 (recibí '$JOBS')" >&2; exit 2; }

# --- lectura del lock (JSON) con el python del sistema
jget() { python3 - "$LOCK" "$1" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
for k in sys.argv[2].split("."):
    d = d[int(k)] if isinstance(d, list) else d[k]
print(d if not isinstance(d, (list, dict)) else json.dumps(d))
PY
}
jlist() { python3 - "$LOCK" "$1" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
for k in sys.argv[2].split("."):
    d = d[k]
print("\n".join(d))
PY
}
section_hash() { python3 - "$LOCK" "$1" <<'PY'
import hashlib, json, sys
d = json.load(open(sys.argv[1]))
print(hashlib.sha256(json.dumps(d.get(sys.argv[2]), sort_keys=True).encode()).hexdigest()[:12])
PY
}

want() {  # ¿hay que ejecutar este paso?
  local s="$1"
  [[ -n "$ONLY" && ",$ONLY," != *",$s,"* ]] && return 1
  [[ ",$SKIP," == *",$s,"* ]] && return 1
  return 0
}
marker() { echo "$PREFIX/installed.d/$1.$(section_hash "$2")"; }
done_already() { [[ $FORCE -eq 0 && -f "$1" ]]; }


# consulta sin efectos (no toma el cerrojo ni crea nada): ruta de la marca de un paso
if [[ -n "$MARKER_OF" ]]; then
  [[ -n "${SECTION[$MARKER_OF]:-}" ]] || { echo "paso desconocido: $MARKER_OF" >&2; exit 2; }
  marker "$MARKER_OF" "${SECTION[$MARKER_OF]}"; exit 0
fi

mkdir -p "$PREFIX"/{cache,logs,bin,installed.d}
LOG="$PREFIX/logs/bootstrap.log"
# Una sola instalación a la vez (el hook de inicio, `engine ensure` y otro chat podrían coincidir).
exec 9>"$PREFIX/bootstrap.lock"
if ! flock -n 9; then echo "bootstrap: ya hay otra instalación en curso en $PREFIX (log: $LOG)" >&2; exit 0; fi
log() { printf '[%s] %s%s\n' "$(date +%H:%M:%S)" "${CUR_STEP:+[$CUR_STEP] }" "$*" | tee -a "$LOG" >&2; }
die() { log "ERROR: $*"; return 1; }

fetch() {  # fetch URL DESTINO SHA256  (reutiliza el archivo si ya coincide; verifica siempre)
  local url="$1" dest="$2" sha="$3"
  if [[ -f "$dest" ]] && echo "$sha  $dest" | sha256sum -c - >/dev/null 2>&1; then return 0; fi
  log "descargando $(basename "$dest")"
  curl -fL --retry 4 --retry-delay 3 --connect-timeout 30 -sS -o "$dest.part" "$url" || { rm -f "$dest.part"; die "descarga fallida: $url"; return 1; }
  if ! echo "$sha  $dest.part" | sha256sum -c - >/dev/null 2>&1; then
    rm -f "$dest.part"; die "SHA-256 no coincide para $url (esperado $sha)"; return 1
  fi
  mv "$dest.part" "$dest"
}


# ----------------------------------------------------------------------------- pasos
step_apt() {
  command -v apt-get >/dev/null || { log "apt-get no disponible: se omite"; return 0; }
  [[ $(id -u) -eq 0 ]] || { log "no soy root: se omite apt (paquetes: $(jlist apt | tr '\n' ' '))"; return 0; }
  local missing=()
  for p in $(jlist apt); do dpkg -s "$p" >/dev/null 2>&1 || missing+=("$p"); done
  [[ ${#missing[@]} -eq 0 ]] && return 0
  log "apt: instalando ${missing[*]}"
  apt-get update -qq >>"$LOG" 2>&1
  DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends "${missing[@]}" >>"$LOG" 2>&1 || die "apt-get falló"
}

step_godot() {
  local dir="$PREFIX/godot/$(jget godot.dir)" bin
  bin="$(jget godot.binary)"
  fetch "$(jget godot.url)" "$PREFIX/cache/$(jget godot.file)" "$(jget godot.sha256)" || return 1
  mkdir -p "$dir" && (cd "$dir" && unzip -oq "$PREFIX/cache/$(jget godot.file)" && chmod +x "$bin" && ln -sf "$bin" godot) || return 1
  ln -sfn "$(jget godot.dir)" "$PREFIX/godot/current"
  "$PREFIX/godot/current/godot" --version 2>&1 | tail -1 | tee -a "$LOG"
}

step_templates() {
  local tpz="$PREFIX/cache/$(jget export_templates.file)" dst="$PREFIX/$(jget export_templates.target_dir)"
  fetch "$(jget export_templates.url)" "$tpz" "$(jget export_templates.sha256)" || return 1
  mkdir -p "$dst"
  python3 - "$LOCK" "$tpz" "$dst" <<'PY' || return 1
import json, shutil, sys, zipfile
lock, tpz, dst = sys.argv[1:4]
want = json.load(open(lock))["export_templates"]["extract"]
with zipfile.ZipFile(tpz) as z:
    for name in want:
        with z.open("templates/" + name) as src, open(f"{dst}/{name}", "wb") as out:
            shutil.copyfileobj(src, out)
import os
for f in os.listdir(dst):
    if f.endswith(".x86_64"):
        os.chmod(f"{dst}/{f}", 0o755)
print("plantillas extraídas:", len(want))
PY
}

step_blender() {
  local dir="$PREFIX/blender/$(jget blender.dir)"
  fetch "$(jget blender.url)" "$PREFIX/cache/$(jget blender.file)" "$(jget blender.sha256)" || return 1
  [[ -x "$dir/blender" ]] || { mkdir -p "$PREFIX/blender" && tar -xf "$PREFIX/cache/$(jget blender.file)" -C "$PREFIX/blender" || return 1; }
  ln -sfn "$(jget blender.dir)" "$PREFIX/blender/current"
}

step_ucupaint() {
  local zip="$PREFIX/cache/$(jget ucupaint.file)"
  fetch "$(jget ucupaint.url)" "$zip" "$(jget ucupaint.sha256)" || return 1
  mkdir -p "$PREFIX/blender-user"
  BLENDER_USER_RESOURCES="$PREFIX/blender-user" timeout 300 "$PREFIX/blender/current/blender" -b --factory-startup \
    --command extension install-file -r user_default --enable "$zip" >>"$LOG" 2>&1
  [[ -d "$PREFIX/blender-user/extensions/user_default/ucupaint" ]] || die "Ucupaint no quedó instalado (¿faltan libegl1/libopengl0?)"
}

check_pin() {  # check_pin ARCHIVO SHA256: la lista de paquetes tiene que ser la que fijó versions.lock.json
  echo "$2  $1" | sha256sum -c - >/dev/null 2>&1 || { die "$(basename "$1") no coincide con la huella de versions.lock.json (¿lo editaste?). Corré engine/bin/pin-requirements y volvé a intentar"; return 1; }
}

step_venv() {
  local py="$(jget python.interpreter)" req="$REPO/$(jget python.requirements)"
  check_pin "$req" "$(jget python.requirements_sha256)" || return 1
  [[ -x "$py" ]] || py="$(command -v python3.13 || command -v python3)"
  if command -v uv >/dev/null; then
    [[ -x "$PREFIX/venv/bin/python" ]] || uv venv "$PREFIX/venv" --python "$py" --seed >>"$LOG" 2>&1 || return 1
    uv pip install -p "$PREFIX/venv/bin/python" -r "$req" >>"$LOG" 2>&1 || die "uv pip install falló (ver $LOG)"
  else
    [[ -x "$PREFIX/venv/bin/python" ]] || "$py" -m venv "$PREFIX/venv" || return 1
    "$PREFIX/venv/bin/pip" install -q -r "$req" >>"$LOG" 2>&1 || die "pip install falló (ver $LOG)"
  fi
}

step_torch() {  # PyTorch (CPU): entrenar la red de estilo de Kernel. Opcional. La rueda +cpu solo está en el índice de PyTorch (en PyPI hay la de CUDA, varios GB).
  [[ -x "$PREFIX/venv/bin/python" ]] || { die "falta el venv (paso venv)"; return 1; }
  local req="$REPO/$(jget python.torch.requirements)" url="$(jget python.torch.wheel_url)" sha="$(jget python.torch.wheel_sha256)"
  check_pin "$req" "$(jget python.torch.requirements_sha256)" || return 1
  # La rueda se baja DIRECTO de download.pytorch.org y se verifica con el SHA-256 fijado. No se resuelve por el índice: el índice entrega las ruedas desde
  # download-r2.pytorch.org y una red restringida (entorno de la nube con lista de hosts) puede no dejar pasar ese segundo host.
  local want name whl
  want="$(sed -n 's/^torch==\(.*\)$/\1/p' "$req")"
  name="$(python3 -c "import sys, urllib.parse as u; print(u.unquote(sys.argv[1].rsplit('/', 1)[1]))" "$url")"
  [[ -n "$want" && "$name" == torch-"$want"-*.whl ]] || { die "la rueda del lock ($name) no es la versión de requirements.torch.txt ($want)"; return 1; }
  mkdir -p "$PREFIX/cache/torch"; whl="$PREFIX/cache/torch/$name"
  fetch "$url" "$whl" "$sha" || return 1
  local rest="$PREFIX/cache/torch/requirements-sin-torch.txt"
  grep -v '^torch==' "$req" > "$rest"
  if command -v uv >/dev/null; then
    uv pip install -p "$PREFIX/venv/bin/python" -r "$rest" "$whl" >>"$LOG" 2>&1 || { die "no se pudo instalar PyTorch (CPU); ver $LOG"; return 1; }
  else
    "$PREFIX/venv/bin/pip" install -q -r "$rest" "$whl" >>"$LOG" 2>&1 || { die "no se pudo instalar PyTorch (CPU); ver $LOG"; return 1; }
  fi
  "$PREFIX/venv/bin/python" -c "import torch; assert torch.__version__ == '$want', torch.__version__; print('torch', torch.__version__)" 2>&1 | tee -a "$LOG" >&2
  [[ ${PIPESTATUS[0]} -eq 0 ]] || { die "torch no quedó en la versión fijada ($want)"; return 1; }
  rm -f "$whl"                         # la rueda pesa ≈ 220 MB y ya está instalada; si hace falta de nuevo, se baja y se verifica otra vez
}

step_roblox() {
  # Rojo, Lune, StyLua y selene vienen COMPILADOS en la rama (engine/vendor/roblox-tools): compilar las cuatro tarda 8–17 min en cada chat. Acá se verifica el SHA-256 del archivo contra
  # versions.lock.json, se extrae a un directorio temporal, se comprueba que CADA programa arranca y dice la versión fijada, y recién entonces se instalan. Si algo no cuadra devuelve 1
  # (paso opcional) y queda `cargo`, que compila como antes. Al terminar bien marca también `cargo`: su trabajo (tener las cuatro herramientas en la versión fijada) ya está hecho.
  local plat arc sha dst="$PREFIX/cargo/bin" tmp n i crate ver
  plat="$(jget roblox_tools.platform)"
  n=$(python3 -c "import json;print(len(json.load(open('$LOCK'))['cargo']))")
  roblox_listas() {   # ¿ya están las cuatro, en la versión fijada?
    for ((i = 0; i < n; i++)); do
      crate=$(jget cargo.$i.crate); ver=$(jget cargo.$i.version)
      [[ -x "$dst/$crate" ]] && "$dst/$crate" --version 2>&1 | grep -q "$ver" || return 1
    done
  }
  if roblox_listas; then log "roblox: rojo, lune, stylua y selene ya están en las versiones fijadas"; touch "$(marker cargo cargo)"; return 0; fi
  if [[ "$(uname -s)-$(uname -m)" != "$plat" ]]; then
    log "roblox: los binarios de la rama son para $plat y esta máquina es $(uname -sm): se compilan con cargo (paso diferido)"; return 1
  fi
  arc="$REPO/$(jget roblox_tools.archive)"; sha="$(jget roblox_tools.sha256)"
  [[ -f "$arc" ]] || { die "roblox: falta $arc (¿checkout parcial?): se compilan con cargo"; return 1; }
  echo "$sha  $arc" | sha256sum -c - >/dev/null 2>&1 || { die "roblox: $(basename "$arc") no coincide con el SHA-256 de versions.lock.json (¿lo cambiaste sin actualizar el lock?): NO se usa; se compilan con cargo"; return 1; }
  mkdir -p "$PREFIX/cache" "$dst" || return 1
  tmp="$(mktemp -d "$PREFIX/cache/roblox.XXXXXX")" || return 1
  if command -v xz >/dev/null; then xz -dc "$arc" | tar -x -C "$tmp" --no-same-owner
  else python3 -c 'import lzma, shutil, sys; shutil.copyfileobj(lzma.open(sys.argv[1]), sys.stdout.buffer)' "$arc" | tar -x -C "$tmp" --no-same-owner; fi
  [[ ${PIPESTATUS[0]} -eq 0 && ${PIPESTATUS[1]} -eq 0 ]] || { rm -rf "$tmp"; die "roblox: no se pudo extraer $(basename "$arc")"; return 1; }
  for ((i = 0; i < n; i++)); do
    crate=$(jget cargo.$i.crate); ver=$(jget cargo.$i.version)
    if ! { [[ -x "$tmp/bin/$crate" ]] && "$tmp/bin/$crate" --version 2>&1 | grep -q "$ver"; }; then
      rm -rf "$tmp"; die "roblox: $crate no arranca o no es la versión $ver (los binarios piden glibc ≥ $(jget roblox_tools.min_glibc); acá: $(ldd --version 2>&1 | head -1)): se compilan con cargo"; return 1
    fi
  done
  for ((i = 0; i < n; i++)); do
    crate=$(jget cargo.$i.crate)
    install -m 0755 "$tmp/bin/$crate" "$dst/.$crate.new" && mv -f "$dst/.$crate.new" "$dst/$crate" || { rm -rf "$tmp"; die "roblox: no se pudo instalar $crate en $dst"; return 1; }
  done
  mkdir -p "$PREFIX/cargo/share/doc" && rm -rf "$PREFIX/cargo/share/doc/roblox-tools" && cp -r "$tmp/share/doc/roblox-tools" "$PREFIX/cargo/share/doc/" 2>/dev/null
  rm -rf "$tmp"
  roblox_listas || { die "roblox: tras instalar, las herramientas no quedaron en las versiones fijadas"; return 1; }
  log "roblox: rojo, lune, stylua y selene instalados desde la rama (SHA-256 verificado)"
  touch "$(marker cargo cargo)"
}

step_cargo() {
  command -v cargo >/dev/null || { log "cargo no disponible: se omiten rojo/lune/stylua/selene"; return 1; }
  export CARGO_INSTALL_ROOT="$PREFIX/cargo" CARGO_BUILD_JOBS="${CARGO_BUILD_JOBS:-$(nproc 2>/dev/null || echo 3)}"   # todos los núcleos pero con `nice 10`: si hay trabajo en primer plano, tiene prioridad
  local n i crate ver feat
  n=$(python3 -c "import json;print(len(json.load(open('$LOCK'))['cargo']))")
  for ((i = 0; i < n; i++)); do
    crate=$(jget cargo.$i.crate); ver=$(jget cargo.$i.version); feat=$(python3 -c "import json;print(json.load(open('$LOCK'))['cargo'][$i].get('features',''))")
    [[ -x "$CARGO_INSTALL_ROOT/bin/$crate" ]] && "$CARGO_INSTALL_ROOT/bin/$crate" --version 2>&1 | grep -q "$ver" && continue
    log "cargo install $crate@$ver (compila; unos minutos)"
    if [[ -n "$feat" ]]; then nice -n 10 cargo install --locked --version "$ver" --features "$feat" "$crate" >>"$LOG" 2>&1 || die "cargo install $crate falló"
    else nice -n 10 cargo install --locked --version "$ver" "$crate" >>"$LOG" 2>&1 || die "cargo install $crate falló"; fi
  done
}

step_godot_mcp() {
  command -v npm >/dev/null || { log "npm no disponible: se omite godot-mcp"; return 1; }
  local src="$REPO/$(jget godot_mcp.vendor_dir)" dst="$PREFIX/mcp/godot-mcp"
  rm -rf "$dst" && mkdir -p "$dst" && cp -r "$src/dist" "$src/package.json" "$src/package-lock.json" "$src/LICENSE" "$src/NOTICE" "$dst/" || return 1
  (cd "$dst" && npm ci --omit=dev --no-audit --no-fund >>"$LOG" 2>&1) || die "npm ci falló"
}

step_android() {
  local A="$PREFIX/android-sdk" bt pl JH
  for bt in $(jlist android.build_tools); do
    mkdir -p "$A/build-tools/$bt"; ln -sf "$(command -v apksigner)" "$A/build-tools/$bt/apksigner"; ln -sf "$(command -v zipalign)" "$A/build-tools/$bt/zipalign"
    printf 'Pkg.Revision=%s\n' "$bt" > "$A/build-tools/$bt/source.properties"
  done
  for pl in $(jlist android.platforms); do mkdir -p "$A/platforms/$pl"; printf 'Pkg.Revision=%s\n' "${pl#android-}" > "$A/platforms/$pl/source.properties"; done
  mkdir -p "$A/platform-tools" "$A/cmdline-tools/latest/bin"
  ln -sf "$(command -v adb)" "$A/platform-tools/adb"
  printf '#!/bin/sh\necho "sdkmanager no disponible (capa mínima del motor)"; exit 1\n' > "$A/cmdline-tools/latest/bin/sdkmanager"; chmod +x "$A/cmdline-tools/latest/bin/sdkmanager"
  JH=$(dirname "$(dirname "$(readlink -f "$(command -v javac || command -v java)")")")
  local ks="$PREFIX/xdg/debug.keystore"
  mkdir -p "$PREFIX/xdg/config/godot"
  [[ -f "$ks" ]] || keytool -genkeypair -keystore "$ks" -storepass android -alias androiddebugkey -keypass android -keyalg RSA -keysize 2048 -validity 10000 \
    -dname "CN=Android Debug,O=Android,C=US" >>"$LOG" 2>&1
  cat > "$PREFIX/xdg/config/godot/editor_settings-4.8.tres" <<EOF
[gd_resource type="EditorSettings" format=3]

[resource]
export/android/android_sdk_path = "$A"
export/android/java_sdk_path = "$JH"
export/android/debug_keystore = "$ks"
export/android/debug_keystore_user = "androiddebugkey"
export/android/debug_keystore_pass = "android"
EOF
}

step_whisper() {
  # El modelo de reconocimiento de voz se baja con curl, a una REVISIÓN FIJA del repo y verificando el SHA-256 de cada archivo (versions.lock.json), sin huggingface_hub:
  # (1) huggingface_hub usa el protocolo Xet (cas-server.xethub.hf.co), un host que un entorno de red restringida rechaza; (2) así el modelo queda fijado por hash, no por
  # «lo último de main». Por HTTPS normal solo toca huggingface.co y el CDN al que huggingface.co redirige el archivo grande. Medido en el entorno restringido de la nube:
  # desde la sesión (con el proxy) ese CDN es us.aws.cdn.hf.co (permitido) y desde la fase del script de instalación (sin proxy) es us.gcp.cdn.hf.co, que no resuelve
  # («curl: (6) Could not resolve host») salvo que se agregue a los hosts permitidos del entorno. Por eso whisper es un paso BLANDO: en el núcleo, si falla, queda pendiente
  # y lo completa `engine ensure` (--all) ya dentro de la sesión.
  [[ -x "$PREFIX/venv/bin/python" ]] || { die "falta el venv (paso venv)"; return 1; }
  local repo rev dst f sha
  repo="$(jget whisper.repo)"; rev="$(jget whisper.revision)"; dst="$PREFIX/$(jget whisper.dir)"
  mkdir -p "$dst"
  while read -r f sha; do
    fetch "https://huggingface.co/$repo/resolve/$rev/$f" "$dst/$f" "$sha" \
      || { die "no se pudo bajar $f del modelo de reconocimiento de voz (si la red es restringida, hacen falta huggingface.co y el CDN al que redirige: us.aws.cdn.hf.co y, desde la fase de instalación de la nube, us.gcp.cdn.hf.co)"; return 1; }
  done < <(python3 - "$LOCK" <<'PY'
import json, sys
for name, sha in json.load(open(sys.argv[1]))["whisper"]["files"].items():
    print(name, sha)
PY
)
  # carga de prueba sin red: si los archivos están bien, el modelo abre
  HF_HUB_OFFLINE=1 "$PREFIX/venv/bin/python" -I - "$dst" >>"$LOG" 2>&1 <<'PY' || { die "el modelo de reconocimiento de voz bajó pero no abre"; return 1; }
import sys
from faster_whisper import WhisperModel
WhisperModel(sys.argv[1], device="cpu", compute_type="int8")
print("modelo de reconocimiento de voz listo")
PY
}

step_material_maker() {
  local dst="$PREFIX/material-maker" tmp="$PREFIX/cache/mm-src" commit
  commit="$(jget material_maker.commit)"
  if [[ ! -f "$dst/project.godot" ]]; then
    rm -rf "$tmp" && mkdir -p "$tmp" && (cd "$tmp" && git init -q && git remote add origin "$(jget material_maker.repo)" \
      && GIT_LFS_SKIP_SMUDGE=1 git fetch -q --depth 1 origin "$commit" && git checkout -q FETCH_HEAD) >>"$LOG" 2>&1 \
      || { log "Material Maker: no se pudo clonar (¿repo no adjunto a la sesión con add_repo?). Paso opcional omitido."; return 1; }
    [[ -z "$(find "$tmp" -maxdepth 1 -name '*:*' 2>/dev/null)" ]] || { die "nombres sospechosos en el clon"; return 1; }
    mkdir -p "$dst" && (cd "$tmp" && tar --exclude=.git -cf - .) | (cd "$dst" && tar xf -)
    rm -rf "$tmp"
  fi
  (cd "$REPO/engine/core" && "$PREFIX/venv/bin/python" -c "from kengine import matmaker; print('parche 0001:', matmaker.ensure_patched())") >>"$LOG" 2>&1 || return 1
  timeout 900 "$PREFIX/godot/current/godot" --headless --path "$dst" --import >>"$LOG" 2>&1 || true
  [[ -d "$dst/.godot" ]] || die "la importación de Material Maker no generó .godot"
}

step_finalize() {
  # `pending` = pasos diferidos o blandos que todavía no tienen su marca: el núcleo queda registrado (engine status: core_ready) pero up_to_date solo es true sin pendientes.
  local pend=() s
  for s in "${DEFERRED[@]}" "${SOFT[@]}"; do
    [[ -f "$(marker "$s" "${SECTION[$s]}")" ]] || pend+=("$s")
  done
  python3 - "$LOCK" "$PREFIX" ${pend[@]+"${pend[@]}"} <<'PY'
import hashlib, json, sys, time
lock, prefix, *pending = sys.argv[1:]
h = hashlib.sha256(open(lock, "rb").read()).hexdigest()[:16]
json.dump({"lock_hash": h, "finished": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "prefix": prefix, "pending": pending},
          open(f"{prefix}/installed.json", "w"), indent=1)
print("instalación registrada (lock", h + ")" + ("; pendiente: " + ", ".join(pending) if pending else ""))
PY
}

# ----------------------------------------------------------------------------- ejecución
# Solo para pruebas (comprobación «bootstrap» de engine verify): un archivo que redefine pasos, dependencias y listas con pasos de mentira, para probar el planificador sin instalar nada.
[[ -n "${KENGINE_BOOTSTRAP_TEST:-}" ]] && source "$KENGINE_BOOTSTRAP_TEST"

FAILED=() PENDING_SOFT=()
in_list() { [[ " $2 " == *" $1 "* ]]; }   # in_list ELEMENTO "a b c"
required_failed() {  # ¿falló algún paso que no sea opcional?
  local f
  for f in ${FAILED[@]+"${FAILED[@]}"}; do in_list "$f" "${OPTIONAL[*]}" || return 0; done
  return 1
}
soft_ok() { [[ $ALL -eq 0 && -z "$ONLY" ]] && in_list "$1" "${SOFT[*]}"; }   # un paso blando que falla en el núcleo queda pendiente; pedido a propósito (--all/--only) es fallo

# Estado de cada paso: todo (por hacer) · run (corriendo) · ok · fail · skip (fuera por --only/--skip: se da por presente) · deferred (fuera del núcleo)
declare -A ST=() T0=() DUR=() PID2S=()
for s in "${STEPS[@]}"; do
  [[ "$s" == finalize ]] && continue
  if ! want "$s"; then ST[$s]=skip; continue; fi
  if in_list "$s" "${DEFERRED[*]}" && [[ $ALL -eq 0 && ",$ONLY," != *",$s,"* ]]; then
    ST[$s]=deferred; log "· $s: diferido (lo completa engine ensure / bootstrap.sh --all)"; continue
  fi
  ST[$s]=todo
done

# Planificador: arranca cada paso apenas están listos los que necesita (DEPS), con a lo sumo $JOBS a la vez, y espera a que termine uno cualquiera.
T_START=$SECONDS
running=0
while :; do
  progressed=0
  for s in "${STEPS[@]}"; do
    [[ "${ST[$s]:-}" == todo ]] || continue
    blocked=0 baddep=""
    for d in ${DEPS[$s]:-}; do
      case "${ST[$d]:-skip}" in
        ok|skip|deferred) ;;
        fail) baddep="$d" ;;
        *) blocked=1 ;;
      esac
    done
    for d in ${AFTER[$s]:-}; do   # solo orden: espera a que termine, haya salido bien o mal
      [[ "${ST[$d]:-skip}" =~ ^(ok|skip|deferred|fail)$ ]] || blocked=1
    done
    if [[ -n "$baddep" ]]; then ST[$s]=fail; FAILED+=("$s"); log "✘ $s (no se intenta: falló $baddep)"; progressed=1; continue; fi
    [[ $blocked -eq 1 ]] && continue
    m="$(marker "$s" "${SECTION[$s]}")"
    if done_already "$m"; then ST[$s]=ok; log "· $s: ya hecho"; progressed=1; continue; fi
    (( running >= JOBS )) && continue
    log "▶ $s"
    T0[$s]=$SECONDS
    ( CUR_STEP="$s"; "step_${s//-/_}" ) &
    PID2S[$!]="$s"; ST[$s]=run; running=$((running + 1)); progressed=1
  done
  if (( running > 0 )); then
    wait -n -p donepid; rc=$?
    s="${PID2S[$donepid]}"; running=$((running - 1)); DUR[$s]=$((SECONDS - T0[$s]))
    if [[ $rc -eq 0 ]]; then
      touch "$(marker "$s" "${SECTION[$s]}")"; ST[$s]=ok; log "✔ $s (${DUR[$s]} s)"
    else
      ST[$s]=fail
      if soft_ok "$s"; then PENDING_SOFT+=("$s"); log "· $s: queda pendiente (ver $LOG); lo reintenta engine ensure (${DUR[$s]} s)"
      else FAILED+=("$s"); log "✘ $s (ver $LOG; ${DUR[$s]} s)"; fi
    fi
    continue
  fi
  (( progressed )) && continue
  break
done
for s in "${STEPS[@]}"; do   # lo que nunca pudo arrancar (no debería pasar: dependencias sin resolver)
  if [[ "${ST[$s]:-}" == todo ]]; then ST[$s]=fail; FAILED+=("$s"); log "✘ $s (dependencias sin resolver)"; fi
done

if want finalize; then
  # Siempre se vuelve a registrar (es barato) y solo si no falló nada obligatorio: así `engine status` (up_to_date) ni se queda viejo tras cambiar el lock ni miente tras un fallo.
  if required_failed; then log "· finalize: no se registra la instalación (falló un paso obligatorio)"; else step_finalize && log "✔ finalize"; fi
fi
log "tiempo total de esta corrida: $((SECONDS - T_START)) s (perfil: $([[ $ALL -eq 1 ]] && echo todo || echo núcleo), $JOBS en paralelo)"
if [[ ${#FAILED[@]} -gt 0 ]]; then
  log "pasos con fallo: ${FAILED[*]}"
  # los pasos opcionales (OPTIONAL) no impiden dar el motor por instalado; cualquier otro, sí
  required_failed && exit 1
  log "(opcionales sin instalar: ${FAILED[*]})"
fi
[[ ${#PENDING_SOFT[@]} -gt 0 ]] && log "(pendientes que completa engine ensure: ${PENDING_SOFT[*]})"
exit 0
