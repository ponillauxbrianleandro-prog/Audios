#!/usr/bin/env bash
# engine/bootstrap.sh — reconstruye el motor desde cero en $KERNEL_ENGINE_HOME (por defecto /opt/kernel-engine).
# Idempotente: cada paso deja una marca ligada al hash de su sección de versions.lock.json y se omite si ya está hecho.
# Todo lo que se descarga se verifica contra el SHA-256 fijado en versions.lock.json.
#
# Uso:  engine/bootstrap.sh [--list] [--only paso[,paso]] [--skip paso[,paso]] [--force]
# Pasos: apt godot templates blender ucupaint venv torch cargo godot-mcp android whisper material-maker finalize
set -uo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOCK="$REPO/engine/versions.lock.json"
PREFIX="${KERNEL_ENGINE_HOME:-/opt/kernel-engine}"
export KERNEL_ENGINE_HOME="$PREFIX"
STEPS=(apt godot templates blender ucupaint venv torch cargo godot-mcp android whisper material-maker finalize)
OPTIONAL=(material-maker torch)        # si solo fallan estos, el motor se da por instalado (el log dice cuál faltó)
ONLY="" SKIP="" FORCE=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --list) printf '%s\n' "${STEPS[@]}"; exit 0 ;;
    --only) ONLY="$2"; shift 2 ;;
    --skip) SKIP="$2"; shift 2 ;;
    --force) FORCE=1; shift ;;
    *) echo "opción desconocida: $1" >&2; exit 2 ;;
  esac
done

mkdir -p "$PREFIX"/{cache,logs,bin,installed.d}
LOG="$PREFIX/logs/bootstrap.log"
# Una sola instalación a la vez (el hook de inicio, `engine ensure` y otro chat podrían coincidir).
exec 9>"$PREFIX/bootstrap.lock"
if ! flock -n 9; then echo "bootstrap: ya hay otra instalación en curso en $PREFIX (log: $LOG)" >&2; exit 0; fi
log() { printf '[%s] %s\n' "$(date +%H:%M:%S)" "$*" | tee -a "$LOG" >&2; }
die() { log "ERROR: $*"; return 1; }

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

want() {  # ¿hay que ejecutar este paso?
  local s="$1"
  [[ -n "$ONLY" && ",$ONLY," != *",$s,"* ]] && return 1
  [[ ",$SKIP," == *",$s,"* ]] && return 1
  return 0
}
marker() { echo "$PREFIX/installed.d/$1.$(section_hash "$2")"; }
done_already() { [[ $FORCE -eq 0 && -f "$1" ]]; }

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

step_cargo() {
  command -v cargo >/dev/null || { log "cargo no disponible: se omiten rojo/lune/stylua/selene"; return 1; }
  export CARGO_INSTALL_ROOT="$PREFIX/cargo" CARGO_BUILD_JOBS="${CARGO_BUILD_JOBS:-3}"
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
  # (1) en la fase del script de instalación de la nube Python no resolvía nombres (httpx «Name or service not known») aunque curl, git, uv y npm sí; (2) huggingface_hub usa el
  # protocolo Xet (cas-server.xethub.hf.co), un host que un entorno de red restringida rechaza; (3) así el modelo queda fijado por hash, no por «lo último de main».
  # Por HTTPS normal solo toca huggingface.co y us.aws.cdn.hf.co.
  [[ -x "$PREFIX/venv/bin/python" ]] || { die "falta el venv (paso venv)"; return 1; }
  local repo rev dst f sha
  repo="$(jget whisper.repo)"; rev="$(jget whisper.revision)"; dst="$PREFIX/$(jget whisper.dir)"
  mkdir -p "$dst"
  while read -r f sha; do
    fetch "https://huggingface.co/$repo/resolve/$rev/$f" "$dst/$f" "$sha" \
      || { die "no se pudo bajar $f del modelo de reconocimiento de voz (si la red es restringida, hacen falta huggingface.co y us.aws.cdn.hf.co)"; return 1; }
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
  python3 - "$LOCK" "$PREFIX" <<'PY'
import hashlib, json, sys, time
lock, prefix = sys.argv[1:3]
h = hashlib.sha256(open(lock, "rb").read()).hexdigest()[:16]
json.dump({"lock_hash": h, "finished": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "prefix": prefix}, open(f"{prefix}/installed.json", "w"), indent=1)
print("instalación registrada (lock", h + ")")
PY
}

# ----------------------------------------------------------------------------- ejecución
declare -A SECTION=([apt]=apt [godot]=godot [templates]=export_templates [blender]=blender [ucupaint]=ucupaint [venv]=python [torch]=python [cargo]=cargo
                    [godot-mcp]=godot_mcp [android]=android [whisper]=whisper [material-maker]=material_maker [finalize]=schema_version)
FAILED=()
required_failed() {  # ¿falló algún paso que no sea opcional?
  local f
  for f in ${FAILED[@]+"${FAILED[@]}"}; do [[ " ${OPTIONAL[*]} " == *" $f "* ]] || return 0; done
  return 1
}
for s in "${STEPS[@]}"; do
  want "$s" || continue
  if [[ "$s" == finalize ]]; then
    # Siempre se vuelve a registrar (es barato) y solo si no falló nada obligatorio: así `engine status` (up_to_date) ni se queda viejo tras cambiar el lock ni miente tras un fallo.
    if required_failed; then log "· finalize: no se registra la instalación (falló un paso obligatorio)"; else step_finalize && log "✔ finalize"; fi
    continue
  fi
  m="$(marker "$s" "${SECTION[$s]}")"
  if done_already "$m"; then log "· $s: ya hecho"; continue; fi
  log "▶ $s"
  if "step_${s//-/_}"; then touch "$m"; log "✔ $s"; else FAILED+=("$s"); log "✘ $s (ver $LOG)"; fi
done
if [[ ${#FAILED[@]} -gt 0 ]]; then
  log "pasos con fallo: ${FAILED[*]}"
  # los pasos opcionales (OPTIONAL) no impiden dar el motor por instalado; cualquier otro, sí
  required_failed && exit 1
  log "(opcionales sin instalar: ${FAILED[*]})"
fi
exit 0
