#!/usr/bin/env bash
# Corre con el emulador YA arrancado (lo invoca reactivecircus/android-emulator-runner desde .github/workflows/android.yml).
# Instala el APK de verdad, corre las pruebas instrumentadas, y después deja la app sirviendo («modo anfitrión») para que el ejecutor de GitHub le corra la prueba de humo
# por API y la interfaz en Chromium por `adb forward`. Todo lo que produce queda en $EMU_OUT. No usa `set -e`: cada etapa deja su resultado aunque la anterior haya fallado.
set -uo pipefail
OUT="${EMU_OUT:-emu-out}"
APK="${APK:-apk/kernel-android.apk}"
TEST_APK="${TEST_APK:-apk/kernel-android-test.apk}"
PKG=local.kernel.app
RUNNER=local.kernel.app.test/androidx.test.runner.AndroidJUnitRunner
KDIR="$(cd "$(dirname "$0")/../.." && pwd)"                       # kernel/
FWD=18765
mkdir -p "$OUT/shots-instrumentadas" "$OUT/ui" "$OUT/api-png"
FAIL=0
say() { echo; echo "════ $* ════"; }
anotar() {  # anotar TÍTULO ARCHIVO: en GitHub deja el final del archivo como anotación del trabajo (se lee por la API aunque los artefactos no se puedan bajar)
  [ -n "${GITHUB_ACTIONS:-}" ] && [ -s "$2" ] || return 0
  printf '::notice title=%s::%s\n' "$1" "$(tail -c 3500 "$2" | tr -d '\r' | sed 's/%/%25/g' | awk '{ printf "%s%%0A", $0 }')"
}
write_emu() {   # $1 = milisegundos hasta que el servidor de la app contestó, $2 = hasta que la interfaz cargó en el WebView (vacíos si no se midió)
  python3 - "$OUT/android-emulator.json" "$REL" "$API" "$ABI" "$PAGE" "${1:-}" "${2:-}" <<'PY'
import json, sys
out, rel, api, abi, page, ready, pagems = sys.argv[1:8]
json.dump({"ran": True, "why": "", "release": rel, "api": int(api) if api.isdigit() else api, "abi": abi, "page_size": page,
           "ready_ms": int(ready) if ready.isdigit() else None, "page_ms": int(pagems) if pagems.isdigit() else None},
          open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
PY
}

say "el emulador"
adb wait-for-device
for p in ro.build.version.release ro.build.version.sdk ro.product.cpu.abi ro.product.model ro.kernel.qemu; do printf '%s=%s\n' "$p" "$(adb shell getprop "$p" | tr -d '\r')"; done | tee "$OUT/props.txt"
REL=$(adb shell getprop ro.build.version.release | tr -d '\r'); API=$(adb shell getprop ro.build.version.sdk | tr -d '\r'); ABI=$(adb shell getprop ro.product.cpu.abi | tr -d '\r')
PAGE=$(adb shell getconf PAGESIZE 2>/dev/null | tr -d '\r'); [ -z "$PAGE" ] && PAGE=unknown
adb shell dumpsys webviewupdate 2>/dev/null | head -12 | tee "$OUT/webview.txt"
# Se anota YA que el emulador corrió: si la corrida se corta después, que NO parezca que no hubo emulador (sin resultados de pruebas, el APK no se publica)
write_emu ""
adb shell cat /proc/meminfo | head -2

say "instalar el APK de verdad (-g: concede el permiso de notificaciones) y el APK de pruebas"
adb install -r -g "$APK" 2>&1 | tee "$OUT/install.txt"
adb install -r -g -t "$TEST_APK" 2>&1 | tee -a "$OUT/install.txt"
PAQUETES=$(adb shell pm list packages | tr -d '\r')                     # primero a una variable: `grep -q` dentro de una tubería con pipefail da falsos «MAL» (SIGPIPE de adb)
if ! grep -qx "package:$PKG" <<<"$PAQUETES" || ! grep -qx "package:$PKG.test" <<<"$PAQUETES"; then
  echo "MAL  no se instalaron los APK"; FAIL=1
else
  echo "OK   instalados: $PKG y $PKG.test"
fi
adb shell dumpsys package "$PKG" | grep -E "versionName|versionCode|firstInstallTime|targetSdk" | head -6 | tee "$OUT/package.txt"

# La app NO pide instalar aplicaciones (REQUEST_INSTALL_PACKAGES): «Buscar actualización» solo avisa y abre la página de descargas; las pruebas comprueban que el permiso no vuelva.
say "pruebas instrumentadas (la app de verdad: Python, servidor, WebView, compartir, imágenes, actualización, descargas, respaldo, cierre y reapertura)"
adb logcat -c
timeout 1800 adb shell am instrument -w -r -e class local.kernel.app.KernelAppTest "$RUNNER" > "$OUT/instrument.txt" 2>&1
echo "am instrument terminó con código $?"
adb logcat -d -v time > "$OUT/logcat-instrumentadas.txt" 2>&1
python3 "$KDIR/packaging/instrument_report.py" "$OUT/instrument.txt" --expect-min 18 --json-out "$OUT/android-instrument.json" | tee "$OUT/instrument-resumen.txt" || FAIL=1
for f in $(adb shell 'ls /sdcard/Download 2>/dev/null' | tr -d '\r' | grep -E '^kernel-ci-.*\.png$'); do adb pull "/sdcard/Download/$f" "$OUT/shots-instrumentadas/$f" > /dev/null; done
ls -l "$OUT/shots-instrumentadas" || true

say "modo anfitrión: datos nuevos y la app sirviendo para la prueba de humo por API y la interfaz en Chromium"
adb shell am force-stop "$PKG"
adb shell pm clear "$PKG" | tr -d '\r'
adb shell pm grant "$PKG" android.permission.POST_NOTIFICATIONS 2>/dev/null || true
adb logcat -c
nohup adb shell am instrument -w -r -e class local.kernel.app.HostModeTest -e kernel.host 1 "$RUNNER" > "$OUT/host.txt" 2>&1 &
HOST_PID=$!
HOSTJSON=""
for _ in $(seq 1 180); do
  HOSTJSON=$(adb logcat -d -v raw -s KernelHost:I 2>/dev/null | tr -d '\r' | sed -n 's/^HOST //p' | tail -1)          # -v raw: solo el mensaje, sin importar el formato de fecha/etiqueta del emulador
  [ -n "$HOSTJSON" ] && break
  sleep 2
done
if [ -z "$HOSTJSON" ]; then
  echo "MAL  la app no anunció su servidor en 6 minutos"; FAIL=1
  adb logcat -d -v time > "$OUT/logcat-anfitrion.txt" 2>&1
else
  PORT=$(python3 -c 'import json,sys; print(json.loads(sys.argv[1])["port"])' "$HOSTJSON")
  TOKEN=$(python3 -c 'import json,sys; print(json.loads(sys.argv[1])["token"])' "$HOSTJSON")
  READY=$(python3 -c 'import json,sys; print(json.loads(sys.argv[1]).get("ready_ms",""))' "$HOSTJSON")
  PAGEMS=$(python3 -c 'import json,sys; print(json.loads(sys.argv[1]).get("page_ms",""))' "$HOSTJSON")
  echo "servidor de la app en el puerto $PORT (listo en ${READY:-?} ms y la interfaz cargada en ${PAGEMS:-?} ms desde el lanzamiento, con datos nuevos)"
  adb forward tcp:$FWD tcp:"$PORT"
  adb exec-out screencap -p > "$OUT/ui/emulador-1-recien-abierta.png" 2>/dev/null || true

  say "prueba de humo por API (6 estilos, repintar, pintar, juegos de Godot y Roblox, exportar el estilo, réplica de la vaquera y personaje nuevo con su sello «sin la imagen» EN ESTE PROCESO: Android no puede lanzar otro Python; la clave es obligatoria)"
  python3 "$KDIR/packaging/smoke_api.py" --url "http://127.0.0.1:$FWD" --token "$TOKEN" --expect-models --sello-en-proceso --json-out "$OUT/android-smoke-api.json" --out-dir "$OUT/api-png" 2>&1 | tee "$OUT/smoke-api.txt"
  [ "${PIPESTATUS[0]}" -eq 0 ] || FAIL=1
  anotar "humo por API (final)" "$OUT/smoke-api.txt"

  say "la interfaz completa en Chromium (escritorio y celular) contra el servidor de la app"
  node "$KDIR/tests/ui/ui_smoke.mjs" "$OUT/ui" --url "http://127.0.0.1:$FWD" --token "$TOKEN" 2>&1 | tee "$OUT/ui-smoke.txt"
  [ "${PIPESTATUS[0]}" -eq 0 ] || FAIL=1
  anotar "interfaz (final)" "$OUT/ui-smoke.txt"
  [ -f "$OUT/ui/ui-smoke.json" ] && cp "$OUT/ui/ui-smoke.json" "$OUT/android-ui-smoke.json"

  adb exec-out screencap -p > "$OUT/ui/emulador-2-despues-del-trabajo.png" 2>/dev/null || true
  say "memoria de la app tras el trabajo"
  adb shell dumpsys meminfo "$PKG" 2>/dev/null | head -45 | tee "$OUT/meminfo.txt" | grep -E "TOTAL|Java Heap|Native Heap|App Summary" | head -6
  adb forward --remove tcp:$FWD 2>/dev/null || true
fi
adb logcat -d -v time 2>&1 | tail -n 30000 > "$OUT/logcat-anfitrion.txt"
adb shell am force-stop "$PKG"
kill "$HOST_PID" 2>/dev/null || true

say "lo que ocupa la app en el teléfono (mejor esfuerzo: la carpeta de datos solo se lee con adb root, que la imagen del emulador permite)"
{
  adb shell pm path "$PKG" 2>/dev/null | tr -d '\r' | sed 's/^package://' | while read -r f; do
    adb shell stat -c %s "$f" 2>/dev/null </dev/null | tr -d '\r' | awk -v f="$f" 'NF { printf "APK instalado: %.1f MiB (%s)\n", $1 / 1048576, f }'
  done
  if adb root >/dev/null 2>&1; then
    adb wait-for-device; sleep 2
    adb shell "du -sk /data/data/$PKG" 2>/dev/null | tr -d '\r' | awk '{ printf "datos de la app tras usarla, con lo que desempaqueta Chaquopy: %.0f MiB\n", $1 / 1024 }'
    adb shell "du -sk /data/data/$PKG/files/chaquopy" 2>/dev/null | tr -d '\r' | awk '{ printf "  de eso, el Python y las bibliotecas desempaquetadas: %.0f MiB\n", $1 / 1024 }'
  else
    echo "adb root no está disponible: no se mide la carpeta de datos"
  fi
} 2>&1 | tee "$OUT/disco.txt" || true

say "resumen del emulador"
write_emu "${READY:-}" "${PAGEMS:-}"
cat "$OUT/android-emulator.json"
echo "FAIL=$FAIL"
exit "$FAIL"
