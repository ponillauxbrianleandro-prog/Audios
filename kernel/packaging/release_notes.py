#!/usr/bin/env python3
"""Arma lo que se publica en la página de descargas (el pre-release fijo `kernel-latest`): SHA256SUMS.txt, las notas y la lista de archivos que se adjuntan.

    python packaging/release_notes.py status --os Windows --runner windows-2022 [--archive a.json] [--smoke s.json] [--ui ui-smoke.json] --out estado-Windows.json
    python packaging/release_notes.py notes --artifacts CARPETA --notes notas.md --sums SHA256SUMS.txt --publish publicar.txt --run-url URL --sha SHA --branch RAMA
                                            [--repo DUEÑO/REPO] [--latest-out kernel-latest.json]

`status` junta, para un sistema, los resultados que dejaron los pasos del flujo (lo que falta cuenta como fallo: un paso que no corrió no prueba nada).
`notes` lee los estado-*.json de CADA sistema (bajados de los artefactos de la corrida) y escribe una tabla con los números reales. Un archivo se ADJUNTA solo si
(a) se extrae y el programa corre desde ahí, (b) pasó TODAS las comprobaciones de `smoke.py` y (c) su huella SHA-256 al publicar es la que se calculó al armarlo.
Lo que falló o no corrió figura así en las notas, con todas las letras: no hay una versión «optimista» del texto. El resultado de la interfaz en el navegador se informa pero no impide publicar.

El APK de Android (`kernel-android.apk`) sigue la misma regla con lo que dejó android.yml: se adjunta solo si está armado, su huella es la de la compilación, la revisión por dentro
(apk_check.py) pasó TODAS las comprobaciones y, si el emulador corrió, pasaron también las pruebas instrumentadas de la app y la prueba de humo por API. Si el emulador no pudo correr
(sin KVM en la máquina de GitHub) el APK se adjunta con el aviso explícito «sin prueba de ejecución»; si corrió y falló, NO se adjunta.

`kernel-latest.json` es lo que lee «Buscar actualización» dentro de Kernel: commit, fecha, huellas y, si el APK se publica, su versionCode (Android solo actualiza hacia un número mayor)."""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

for _flujo in (sys.stdout, sys.stderr):                  # en Windows la tubería de la consola puede ser cp1252: lo que se imprime acá (acentos, flechas) no tiene que romper la herramienta
    try:
        _flujo.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

ORDER = ["Windows", "Linux", "macOS"]
NAMES = {"Windows": "Windows 10/11 (64 bits)", "Linux": "Linux (64 bits, x86_64)", "macOS": "macOS 14 o más nuevo (Apple Silicon: M1 o más nuevo)"}
PARA = {"Windows": "Windows", "Linux": "Linux", "macOS": "macOS 14+ (Apple Silicon)"}


def load(p) -> dict | None:
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return None


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def mark(ok) -> str:
    return "✅" if ok else "❌"


def junit_text(path) -> str:
    """El resultado de las pruebas unitarias (`pytest --junitxml`) en una frase. Lo que no corrió, o no se puede leer, cuenta como que no corrió."""
    if not path:
        return "❌ no corrieron"
    try:
        root = ET.parse(path).getroot()
    except (OSError, ET.ParseError):
        return "❌ no se pudo leer su resultado"
    suites = [root] if root.tag == "testsuite" else list(root)
    total = sum(int(s.get("tests", 0)) for s in suites)
    bad = sum(int(s.get("failures", 0)) + int(s.get("errors", 0)) for s in suites)
    skipped = sum(int(s.get("skipped", 0)) for s in suites)
    if total == 0:
        return "❌ 0 pruebas"
    return f"{mark(bad == 0)} {total} pruebas, {bad} con falla" + (f", {skipped} omitidas (cada una declara su motivo: procesos POSIX, xvfb, PyTorch…)" if skipped else "")


def cmd_status(a) -> int:
    archive, smoke, ui = (load(p) if p else None for p in (a.archive, a.smoke, a.ui))
    doc = {
        "os": a.os, "runner": a.runner,
        "archive": archive,
        "smoke": smoke and {k: smoke.get(k) for k in ("version", "ok", "total", "bad", "seconds", "platform", "compare_source")},
        "ui": ui and {"ok": ui.get("okSteps"), "total": ui.get("totalSteps"), "failed": [s["name"] for s in ui.get("steps", []) if not s.get("ok")],
                      "problems": sum(len(v) for v in (ui.get("problems") or {}).values()), "platform": ui.get("platform")},
    }
    Path(a.out).write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(doc, ensure_ascii=False))
    return 0


def smoke_text(sm: dict | None) -> tuple[str, bool]:
    if not sm:
        return "❌ no corrió", False
    ok = sm["total"] > 0 and sm["ok"] == sm["total"]
    return f"{mark(ok)} {sm['ok']}/{sm['total']} comprobaciones" + (f" · fallaron: {', '.join(sm['bad'])[:200]}" if sm.get("bad") else ""), ok


def ui_text(ui: dict | None) -> tuple[str, bool]:
    if not ui:
        return "❌ no corrió", False
    ok = ui["total"] > 0 and ui["ok"] == ui["total"] and ui["problems"] == 0
    return (f"{mark(ok)} {ui['ok']}/{ui['total']} pasos" + (f" · {ui['problems']} problemas de consola/HTTP" if ui["problems"] else "")
            + (f" · fallaron: {'; '.join(ui['failed'])[:200]}" if ui["failed"] else "")), ok


def android_state(find) -> dict:
    """Lo que dejó el flujo de Android (android.yml): el APK, la revisión por dentro, las pruebas instrumentadas, la prueba de humo por API y la interfaz. Lo que falta cuenta como fallo."""
    load_named = lambda name: (load(find(name)) if find(name) else None)
    apk, chk = find("kernel-android.apk"), load_named("android-apk-check.json")
    ins, api, ui, emu = load_named("android-instrument.json"), load_named("android-smoke-api.json"), load_named("android-ui-smoke.json"), load_named("android-emulator.json")
    intact = bool(apk and chk and chk.get("sha256") and sha256(apk) == chk["sha256"])
    check_ok = bool(chk and chk.get("total") and chk.get("ok") == chk.get("total"))
    ran = bool(emu and emu.get("ran"))
    ins_ok = bool(ins and ins.get("total", 0) > 0 and not ins.get("problems"))
    api_ok = bool(api and api.get("total") and api.get("ok") == api.get("total"))
    ui_red = ui and {"ok": ui.get("okSteps"), "total": ui.get("totalSteps"), "failed": [s["name"] for s in ui.get("steps", []) if not s.get("ok")],
                     "problems": sum(len(v) for v in (ui.get("problems") or {}).values()), "platform": ui.get("platform")}
    publish = bool(apk and intact and check_ok and (not ran or (ins_ok and api_ok)))
    return {"apk": apk, "chk": chk, "ins": ins, "api": api, "ui": ui_red or None, "emu": emu, "intact": intact, "check_ok": check_ok, "ran": ran, "ins_ok": ins_ok, "api_ok": api_ok,
            "publish": publish}


def android_row(a: dict) -> str:
    """La fila de Android de la tabla «Qué se probó»: armado y revisado por dentro / pruebas en la app y por API / interfaz / máquina."""
    chk = a["chk"]
    if not a["apk"] and not chk:
        return "| Android (APK, Chaquopy) | ❌ no se armó o no terminó | — | — | — |"
    built = (f"{mark(a['check_ok'] and a['intact'])} armado y revisado por dentro ({chk['ok']}/{chk['total']}: firma, ABIs, NumPy/SciPy/Pillow, interfaz, permisos)" if chk else "❌ no se revisó por dentro")
    if chk and a["apk"] and not a["intact"]:
        built += " · ¡la huella no coincide con la de la compilación!"
    if a["ran"]:
        ins, api = a["ins"], a["api"]
        smoke = (f"{mark(a['ins_ok'])} {ins['ok']}/{ins['total']} pruebas instrumentadas en la app" + (f" · fallaron: {', '.join(ins['failed'])[:160]}" if ins.get("failed") else "") if ins else "❌ las pruebas en la app no corrieron")
        smoke += " + " + (smoke_text(api)[0] + " por la API" if api else "❌ la prueba de humo por API no corrió")
        ui_t = ui_text(a["ui"])[0] if a["ui"] else "❌ no corrió"
        emu = a["emu"] or {}
        machine = f"emulador Android {emu.get('release', '?')} (API {emu.get('api', '?')}, {emu.get('abi', '?')}) en GitHub · **no probado en un teléfono real**"
    else:
        why = (a["emu"] or {}).get("why") or "el emulador no corrió"
        smoke = f"❌ sin prueba de ejecución: {why}"
        ui_t, machine = "— (no se probó)", "**no probado en un teléfono real ni en un emulador**"
    return f"| Android (APK, Chaquopy) | {built} | {smoke} | {ui_t} | {machine} |"


def android_limits(a: dict) -> str:
    base = ("**Android (APK):** es la app con Python 3.10 adentro (Chaquopy), NumPy 1.23.3 y SciPy 1.8.1 (las últimas que existen para ese Python en Android: están **fuera de soporte**, solo viven dentro de la app y su "
            "servidor exige una clave). La firma es una **llave de depuración pública** del repositorio (ver `kernel/android/signing/README.md`): sirve para que cada versión se instale encima de la anterior sin perder datos, "
            "no es una identidad. No lleva PyTorch (no entrena la red de estilo), ni Godot, ni Rojo, ni ffmpeg: esas funciones dicen «no está» en Ajustes. Las bibliotecas nativas arm64 que usa un teléfono "
            "como el Redmi viajan en el mismo APK pero **en CI no se ejecutan** (el emulador es x86_64). ")
    if a["publish"] and a["ran"]:
        return base + "Probado solo en ese emulador; nada de esto se probó en un teléfono real."
    if a["publish"]:
        return base + "**Sin prueba de ejecución:** el emulador no pudo correr en esta compilación; el APK está armado y revisado por dentro, pero nadie lo abrió."
    return "**Android (APK):** no hay un APK en esta compilación (ver la tabla: no pasó las comprobaciones). Termux sigue siendo el camino (rueda + `install-termux.sh`); la interfaz se puede instalar como app web (PWA)."


def kernel_version() -> str:
    text = (Path(__file__).resolve().parents[1] / "kernel_ai" / "__init__.py").read_text(encoding="utf-8")
    m = re.search(r'''__version__\s*=\s*["']([^"']+)["']''', text)
    return m.group(1) if m else "?"


def latest_info(a, files, digest, droid) -> dict:
    android = None
    if droid["publish"] and droid["chk"] and str(droid["chk"].get("version_code") or "").isdigit():
        apk = droid["apk"]
        android = {"apk": apk.name, "sha256": digest[apk.name], "size": apk.stat().st_size, "version_code": int(droid["chk"]["version_code"]),
                   "version_name": droid["chk"].get("version_name") or kernel_version()}
    return {"schema": 1, "version": kernel_version(), "commit": a.sha, "date": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "branch": a.branch, "page": f"https://github.com/{a.repo}/releases/tag/kernel-latest" if a.repo else "",
            "android": android, "files": [{"name": f.name, "sha256": digest[f.name], "size": f.stat().st_size} for _, f in files]}


def cmd_notes(a) -> int:
    root = Path(a.artifacts)
    find = lambda name: next(iter(sorted(root.rglob(name))), None)
    states = {o: (load(find(f"estado-{o}.json")) if find(f"estado-{o}.json") else None) for o in ORDER}
    termux = load(find("estado-termux.json")) if find("estado-termux.json") else None
    unit_win = junit_text(find("pruebas-windows.xml"))

    rows, files, para = [], [], {}                               # files: [(para quién, Path)]
    published = {}
    for o in ORDER:
        st = states[o]
        if not st:
            rows.append(f"| {NAMES[o]} | ❌ no se armó o no terminó | — | — | — |")
            published[o] = False
            continue
        ar = st.get("archive") or {}
        smoke_t, smoke_ok = smoke_text(st.get("smoke"))
        ui_t, _ = ui_text(st.get("ui"))
        f = find(ar["archive"]) if ar.get("archive") else None
        intact = bool(f) and sha256(f) == ar.get("sha256")
        arch_ok = bool(ar.get("runs_after_extract")) and intact
        arch_t = (f"{mark(arch_ok)} corre tras extraerlo" + ("" if intact or not ar else " · ¡la huella no coincide con la de la compilación!")) if ar else "❌ no se armó"
        rows.append(f"| {NAMES[o]} | {arch_t} | {smoke_t} | {ui_t} | {st.get('runner', '')} |")
        published[o] = bool(arch_ok and smoke_ok and f)
        if published[o]:
            files.append((PARA[o], f))

    droid = android_state(find)
    if droid["publish"]:
        files.append(("Android 10 o más nuevo (Redmi y otros teléfonos)", droid["apk"]))
    whl = find("*.whl")
    inst = find("install-termux.sh")
    if whl:
        files.append(("Python (`pip install`) y Android con Termux", whl))
    if inst:
        files.append(("Android: instalador para Termux", inst))

    sums = [f"{sha256(f)}  {f.name}" for _, f in sorted(files, key=lambda x: x[1].name)]
    Path(a.sums).write_text("\n".join(sums) + "\n", encoding="utf-8")
    digest = {line.split("  ", 1)[1]: line.split("  ", 1)[0] for line in sums}

    dl = ["| Para | Archivo | Tamaño | SHA-256 (primeros 16) |", "|---|---|---|---|"]
    for who, f in files:
        dl.append(f"| {who} | **{f.name}** | {f.stat().st_size / 1e6:.1f} MB | `{digest[f.name][:16]}…` |")
    missing = [PARA[o] for o in ORDER if not published[o]] + ([] if droid["publish"] else ["Android (APK)"])
    if missing:
        dl.append(f"| {', '.join(missing)} | _no disponible en esta compilación: no pasó las comprobaciones (ver abajo)_ | — | — |")

    sm = (termux or {}).get("smoke")
    s_t, s_ok = smoke_text(sm)
    inst_ok = bool(termux and termux.get("installed"))
    rows.append(f"| Android (Termux, en un contenedor x86_64 de Linux) | {mark(inst_ok)} instala desde la rueda" if termux else "| Android (Termux, en un contenedor x86_64 de Linux) | ❌ no corrió")
    rows[-1] += f" | {s_t} | — (la interfaz no se probó acá) | **no probado en un teléfono real** |"
    rows.insert(len(ORDER), android_row(droid))

    notes = f"""# Kernel — compilación automática de `{a.branch}` ({a.sha[:7]})

Esta página la arma y la prueba solo GitHub Actions ([corrida]({a.run_url})) y **se reemplaza en cada compilación**. Las tablas son los resultados reales de ESTA
compilación, no una promesa: lo que no se pudo probar figura como no probado.

## Descargas

{chr(10).join(dl)}

Antes de abrir un archivo comprobá su huella con `SHA256SUMS.txt` (en esta misma página). Los pasos para abrirlo están en `LEEME_PRIMERO.txt`, dentro de cada archivo.

## Qué se probó en esta compilación

| Sistema | Archivo armado | Prueba de humo del programa (`smoke.py`, con el código fuente como referencia) | Interfaz en un navegador real (Chromium) | Máquina |
|---|---|---|---|---|
{chr(10).join(rows)}

* **Prueba de humo:** el programa empaquetado aprende y pinta con los 6 estilos, repinta referencias, arma juegos de Godot y de Roblox, levanta el servidor, corre en segundo plano
  y arranca sin argumentos como con un doble clic; después repite el trabajo con el código fuente y compara archivo por archivo.
* **Interfaz:** abre la aplicación empaquetada, usa las imágenes de ejemplo (reales, CC0), aprende un estilo de óleo y uno de pixel art, pinta, repinta y arma un juego de Roblox,
  también en pantalla de celular; falla ante cualquier error de consola, violación de la política de seguridad o respuesta HTTP de error. Las capturas quedan como artefacto `ui-<sistema>` de la corrida.
* Un archivo solo se adjunta si se extrae y corre, pasó **todas** las comprobaciones de la prueba de humo y su huella es la de la compilación.
* **Android (APK):** se arma con Gradle + Chaquopy y se revisa por dentro (`apk_check.py`: firma (esquema v3, el que Android 9+ usa), las dos ABI, NumPy, SciPy y Pillow nativos, interfaz, permisos y filtro de «Compartir»).
  Después se prueba en un emulador Android 14 (x86_64) de GitHub con la app de verdad: arranca Python y el servidor, el WebView muestra la interfaz, la clave es obligatoria, compartir una imagen la agrega
  como referencia, las descargas llegan a «Descargas», se respalda y se restaura, se cierra y se reabre; además corre la API completa (6 estilos, repintar, juegos) y la interfaz en Chromium contra ese mismo servidor.
  Se adjunta solo si todo eso pasó (o, si el emulador no pudo correr, con el aviso de que no tuvo prueba de ejecución). Las capturas del emulador quedan como artefacto `ui-Android` de la corrida.
* **Pruebas unitarias del código en Windows** (`pytest`; informativa: no frena la publicación): {unit_win}.

## Límites, sin rodeos

* **Ningún ejecutable de escritorio está firmado.** Windows (SmartScreen), macOS (Gatekeeper) y algunos antivirus van a avisar; `LEEME_PRIMERO.txt` explica cómo seguir. Firmar requiere un certificado propio de quien publica.
* **macOS:** solo Apple Silicon (M1 o más nuevo) con macOS 14 (Sonoma) o más nuevo: es lo que piden las bibliotecas numéricas que lleva dentro (se midió en sus encabezados). {"Probado en la máquina de GitHub (ver tabla)." if published["macOS"] else "NO está verificado en esta compilación (ver tabla)."}
* {android_limits(droid)}
* **No incluye** Godot, Blender ni Rojo (se usan si están instalados en la PC); entrenar la red de estilo (StyleNet) necesita PyTorch, que no viene en el programa.
"""
    Path(a.notes).write_text(notes, encoding="utf-8")
    extra = [str(Path(a.sums).resolve())]
    if a.latest_out:
        Path(a.latest_out).write_text(json.dumps(latest_info(a, files, digest, droid), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        extra.insert(0, str(Path(a.latest_out).resolve()))
    Path(a.publish).write_text("\n".join([str(f) for _, f in files] + extra) + "\n", encoding="utf-8")
    print(notes)
    print("Se adjuntan:", ", ".join(f.name for _, f in files), "+ SHA256SUMS.txt")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("status")
    s.add_argument("--os", required=True)
    s.add_argument("--runner", default="")
    s.add_argument("--archive")
    s.add_argument("--smoke")
    s.add_argument("--ui")
    s.add_argument("--out", required=True)
    s.set_defaults(fn=cmd_status)
    n = sub.add_parser("notes")
    n.add_argument("--artifacts", required=True)
    n.add_argument("--notes", required=True)
    n.add_argument("--sums", required=True)
    n.add_argument("--publish", required=True)
    n.add_argument("--run-url", default="")
    n.add_argument("--sha", default="0000000")
    n.add_argument("--branch", default="")
    n.add_argument("--repo", default="")
    n.add_argument("--latest-out")
    n.set_defaults(fn=cmd_notes)
    a = ap.parse_args()
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
