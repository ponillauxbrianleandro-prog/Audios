#!/usr/bin/env python3
"""Revisa POR DENTRO el APK de Kernel antes de probarlo en un emulador (y sin él): que lo que tiene que viajar esté, ABI por ABI, y que esté firmado como se espera.

    python packaging/apk_check.py app-release.apk [--abis arm64-v8a,x86_64] [--apksigner RUTA] [--aapt2 RUTA] [--expect-cert-sha256 HUELLA]
                                  [--min-size-mb 40] [--json-out RESUMEN.json] [--list]

Cada comprobación dice OK o MAL con la causa; sale con código 0 solo si TODAS pasan (lo que no se puede mirar cuenta como fallo, no como «no aplica»):
  · el zip está sano y trae el manifiesto, el código (classes.dex) y los recursos;
  · para CADA ABI: el motor de Python de Chaquopy (libchaquopy_java.so, libpython3.10) y, dentro de los archivos .imy de Chaquopy (zips de zips), NumPy, SciPy (ndimage, optimize,
    spatial) y Pillow con sus bibliotecas NATIVAS de esa ABI: el APK que corre en el emulador (x86_64) y el que se baja al teléfono (arm64-v8a) son el mismo archivo, así que lo único
    que el emulador no prueba (las bibliotecas arm64) se mira acá al menos por su presencia;
  · el código de Kernel y su interfaz web (index.html, JavaScript, plantillas de Godot y de Roblox, imágenes de ejemplo) y los avisos de licencias;
  · con --aapt2: paquete, versión mínima y de destino, ABIs, permisos (sin ninguno de más) y el filtro de «Compartir» (SEND / SEND_MULTIPLE con imágenes y texto);
  · con --apksigner: firma válida con el esquema v3 (con minSdk 29 el sistema verifica v3; Gradle ya no agrega v2 ni v1), un solo firmante y, si se pasa --expect-cert-sha256, que sea ESE certificado (la llave pública del repositorio o la tuya).
`--list` imprime lo que hay (los .imy abiertos) para ver rápido cómo quedó armado."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path

for _flujo in (sys.stdout, sys.stderr):                  # en Windows la tubería de la consola puede ser cp1252: lo que se imprime acá (acentos, flechas) no tiene que romper la herramienta
    try:
        _flujo.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

PACKAGE = "local.kernel.app"
# Permisos que la app declara (y NINGUNO más): una app que pide de más no es la que se diseñó.
PERMISOS = {"android.permission.INTERNET", "android.permission.FOREGROUND_SERVICE", "android.permission.FOREGROUND_SERVICE_SPECIAL_USE", "android.permission.POST_NOTIFICATIONS",
            "android.permission.WAKE_LOCK"}
# Permisos que los escáneres de seguridad de los teléfonos (Play Protect, Xiaomi, etc.) marcan como riesgo en una app: Kernel NO los pide y este revisor falla si vuelven.
PROHIBIDOS = {"android.permission.REQUEST_INSTALL_PACKAGES": "instalar aplicaciones (Kernel no instala nada: «Buscar actualización» abre la página de descargas)",
              "android.permission.REQUEST_DELETE_PACKAGES": "borrar aplicaciones", "android.permission.QUERY_ALL_PACKAGES": "ver todas las aplicaciones instaladas",
              "android.permission.SYSTEM_ALERT_WINDOW": "dibujar encima de otras aplicaciones", "android.permission.BIND_ACCESSIBILITY_SERVICE": "servicio de accesibilidad",
              "android.permission.READ_SMS": "leer mensajes", "android.permission.RECEIVE_SMS": "recibir mensajes", "android.permission.READ_CONTACTS": "leer contactos",
              "android.permission.MANAGE_EXTERNAL_STORAGE": "acceso total al almacenamiento", "android.permission.READ_PHONE_STATE": "leer el estado del teléfono"}
RESULTS: list[tuple[bool, str]] = []


def check(ok, name: str, detail: str = "") -> bool:
    RESULTS.append((bool(ok), name))
    print(f"{'OK ' if ok else 'MAL'}  {name}" + (f"   → {detail}" if detail and not ok else ""), flush=True)
    return bool(ok)


def nested_zips(z: zipfile.ZipFile) -> dict[str, list[str]]:
    """Los archivos .imy de Chaquopy (assets/chaquopy/*.imy) son zips: nombre → lista de lo que contienen. Un .imy que no se puede abrir se informa con una lista vacía."""
    out: dict[str, list[str]] = {}
    for n in z.namelist():
        if n.startswith("assets/chaquopy/") and n.endswith(".imy"):
            try:
                out[n] = zipfile.ZipFile(io.BytesIO(z.read(n))).namelist()
            except (zipfile.BadZipFile, OSError, RuntimeError):
                out[n] = []
    return out


def _abi_tags(abi: str) -> tuple[str, ...]:
    """Cómo aparece una ABI en el nombre de un archivo nativo (`…cpython-310-aarch64-linux-android.so`) o de su contenedor (`requirements-arm64-v8a.imy`)."""
    return {"arm64-v8a": ("aarch64", "arm64-v8a", "arm64"), "x86_64": ("x86_64",), "armeabi-v7a": ("armv7", "armeabi-v7a", "arm-linux"), "x86": ("i686", "x86-")}.get(abi, (abi,))


def _abis_named(text: str) -> set[str]:
    return {a for a in ("arm64-v8a", "x86_64") if any(t in text for t in _abi_tags(a))}


def native_in(nested: dict[str, list[str]], abi: str, pattern: str) -> list[str]:
    """Archivos de los .imy que casan con `pattern` y son de esa ABI. Manda el nombre del archivo (`…cpython-310-aarch64-linux-android.so`); si no nombra ninguna ABI, manda el de su
    contenedor (`requirements-arm64-v8a.imy`). Una ABI no cuenta lo de la otra, ni siquiera si un contenedor trae algo de la ajena."""
    rx = re.compile(pattern)
    return [f"{Path(cont).name}:{n}" for cont, names in nested.items() for n in names if rx.search(n) and abi in (_abis_named(Path(n).name) or _abis_named(Path(cont).name))]


def check_zip(apk: Path, abis: list[str], min_mb: float, show_list: bool) -> None:
    size_mb = apk.stat().st_size / 1e6
    check(size_mb >= min_mb, f"el APK pesa lo esperable ({size_mb:.0f} MB; con NumPy y SciPy de dos ABI no puede ser menos de {min_mb:g} MB)", f"{size_mb:.1f} MB")
    try:
        z = zipfile.ZipFile(apk)
    except zipfile.BadZipFile as e:
        check(False, "el APK es un zip válido", str(e))
        return
    bad = z.testzip()
    names = set(z.namelist())
    check(bad is None, "el zip está sano (todas las sumas de control coinciden)", f"primer archivo roto: {bad}")
    check({"AndroidManifest.xml", "classes.dex", "resources.arsc"} <= names, "trae el manifiesto, el código (classes.dex) y los recursos", f"faltan: {sorted({'AndroidManifest.xml', 'classes.dex', 'resources.arsc'} - names)}")
    libs = {a: sorted(n for n in names if n.startswith(f"lib/{a}/")) for a in abis}
    for a in abis:
        check(f"lib/{a}/libchaquopy_java.so" in names and any(re.fullmatch(rf"lib/{re.escape(a)}/libpython3\.10[^/]*\.so", n) for n in names),
              f"[{a}] el motor de Python de Chaquopy (libchaquopy_java + libpython3.10)", f"lib/{a}/ tiene: {[Path(n).name for n in libs[a]][:12]}")
    otras = sorted({n.split("/")[1] for n in names if n.startswith("lib/") and n.count("/") >= 2} - set(abis))
    check(not otras, "no sobran ABIs (el APK pesaría de más sin servir a nadie)", f"sobran: {otras}")
    nested = nested_zips(z)
    if show_list:
        for cont, ns in sorted(nested.items()):
            print(f"     {cont}: {len(ns)} archivos")
    check(bool(nested) and all(nested.values()), "los archivos .imy de Chaquopy (código y paquetes de Python) se pueden abrir", f"{ {k: len(v) for k, v in nested.items()} }")
    todos = [n for v in nested.values() for n in v]
    for a in abis:
        for etiqueta, patron in (("NumPy", r"numpy/core/_multiarray_umath[^/]*\.so$"), ("NumPy (álgebra lineal)", r"numpy/linalg/_umath_linalg[^/]*\.so$"),
                                 ("SciPy ndimage", r"scipy/ndimage/_nd_image[^/]*\.so$"), ("SciPy optimize (linear_sum_assignment)", r"scipy/optimize/_lsap[^/]*\.so$"),
                                 ("SciPy spatial (casco convexo)", r"scipy/spatial/[^/]*qhull[^/]*\.so$"), ("Pillow", r"PIL/_imaging[^/]*\.so$")):
            hits = native_in(nested, a, patron)
            check(hits, f"[{a}] {etiqueta}: biblioteca nativa presente", f"no encontré /{patron}/ para {a}; nombres parecidos: {[n for n in todos if patron.split('/')[1].split('[')[0] in n][:6]}")
    for etiqueta, patron in (("starlette", r"^starlette/applications\.pyc?$"), ("uvicorn", r"^uvicorn/main\.pyc?$"), ("Kernel (arranque de la app)", r"^kernel_ai/android\.py$"),
                             ("Kernel (servidor)", r"^kernel_ai/server/app\.py$"), ("la interfaz web (index.html)", r"^kernel_ai/ui/index\.html$"),
                             ("la interfaz web (JavaScript)", r"^kernel_ai/ui/js/app\.js$"), ("la interfaz web (idiomas)", r"^kernel_ai/ui/js/lang/es\.js$"),
                             ("las plantillas del juego de Godot", r"^kernel_ai/game/templates/godot_game/scripts/game\.gd$"), ("las plantillas del juego de Roblox", r"\.luau$"),
                             ("el sello de compilación (para «Buscar actualización»)", r"^kernel_ai/data/build\.json$"),
                             ("las imágenes de ejemplo (CC0)", r"^kernel_ai/data/examples/[^/]+\.(jpg|png)$"),
                             ("la red de recorte del personaje (U²-Netp)", r"^kernel_ai/models/u2netp\.npz$"), ("la red del esqueleto (MoveNet)", r"^kernel_ai/models/movenet_lightning\.npz$")):
        check(any(re.search(patron, n) for n in todos), f"trae {etiqueta}", f"no encontré /{patron}/ en ningún .imy")
    # Chaquopy puede compilar a bytecode de Python 3.10 (el de la app); lo que NO puede estar es bytecode de OTRA versión: sería un cache de la máquina que armó el APK
    ajenos = [n for n in todos if n.startswith("kernel_ai/") and re.search(r"\.cpython-\d+\.pyc$", n) and not n.endswith(".cpython-310.pyc")]
    check(not ajenos, "no lleva bytecode de otra versión de Python (caches de la máquina que lo armó)", f"sobran: {ajenos[:4]}")
    # La carpeta de pruebas de Kernel (tests/, con las capturas de juegos de terceros de refs_usuario) es del repositorio: NUNCA va en lo que se descarga
    de_pruebas = sorted({n for n in [*names, *todos] if re.search(r"refs_usuario|^(kernel/)?tests/|^kernel_ai/tests/", n)})
    check(not de_pruebas, "no lleva la carpeta de pruebas ni las referencias de terceros (tests/, refs_usuario)", f"sobran: {de_pruebas[:4]}")
    check("assets/THIRD_PARTY_NOTICES.txt" in names, "lleva el archivo de avisos de licencias (assets/THIRD_PARTY_NOTICES.txt)")


def run(cmd: list[str], timeout: int = 120) -> tuple[int, str]:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
        return p.returncode, p.stdout + p.stderr
    except (OSError, subprocess.TimeoutExpired) as e:
        return 127, f"{type(e).__name__}: {e}"


def parse_badging(text: str) -> dict:
    """De `aapt2 dump badging`: paquete, versiones, ABIs y permisos."""
    g = lambda rx: (re.search(rx, text) or [None, None])[1]
    return {"package": g(r"package: name='([^']+)'"), "version_name": g(r"versionName='([^']*)'"), "version_code": g(r"versionCode='(\d+)'"), "min_sdk": g(r"(?m)^sdkVersion:'(\d+)'"),
            "target_sdk": g(r"targetSdkVersion:'(\d+)'"), "abis": sorted(re.findall(r"'([a-z0-9_\-]+)'", g(r"native-code:((?: *'[^']+')+)") or "")),
            "permissions": sorted(set(re.findall(r"uses-permission(?:-sdk-23)?: name='([^']+)'", text))), "launchable": g(r"launchable-activity: name='([^']+)'")}


def parse_signer(text: str) -> dict:
    """De `apksigner verify --verbose --print-certs`."""
    g = lambda rx: (re.search(rx, text) or [None, None])[1]
    return {"verifies": bool(re.search(r"(?m)^Verifies\s*$", text)), "v2": g(r"scheme \(APK Signature Scheme v2\): (\w+)") == "true", "v3": g(r"scheme \(APK Signature Scheme v3\): (\w+)") == "true",
            "signers": int(g(r"Number of signers: (\d+)") or 0), "cert_sha256": (g(r"Signer #1 certificate SHA-256 digest: ([0-9a-fA-F]+)") or "").lower()}


def check_manifest(apk: Path, aapt2: str, abis: list[str]) -> dict:
    rc, out = run([aapt2, "dump", "badging", str(apk)])
    info = parse_badging(out) if rc == 0 else {}
    check(rc == 0 and info.get("package") == PACKAGE, f"aapt2: el paquete es {PACKAGE}", out[-300:] if rc else str(info.get("package")))
    check(info.get("min_sdk") == "29" and info.get("target_sdk") == "34", "versión mínima de Android 10 (API 29) y de destino API 34", f"min {info.get('min_sdk')} destino {info.get('target_sdk')}")
    check(sorted(info.get("abis") or []) == sorted(abis), f"las ABIs declaradas son exactamente {', '.join(abis)}", str(info.get("abis")))
    extra, faltan = sorted(set(info.get("permissions") or []) - PERMISOS), sorted(PERMISOS - set(info.get("permissions") or []))
    check(not extra and not faltan, "los permisos son exactamente los de diseño (Internet, servicio en primer plano, notificaciones y wake lock) y ninguno más", f"de más: {extra} · faltan: {faltan}")
    riesgosos = {p: PROHIBIDOS[p] for p in sorted(set(info.get("permissions") or []) & set(PROHIBIDOS))}
    check(not riesgosos, "no pide ningún permiso que los escáneres de seguridad del teléfono marquen como riesgo (instalar o borrar aplicaciones, ver las instaladas, accesibilidad, SMS, contactos…)",
          "; ".join(f"{p.rsplit('.', 1)[-1]}: {why}" for p, why in riesgosos.items()))
    rc, xml = run([aapt2, "dump", "xmltree", "--file", "AndroidManifest.xml", str(apk)])
    share = {k: (k in xml) for k in ('android.intent.action.SEND"', 'android.intent.action.SEND_MULTIPLE"', "image/*", "text/plain")}
    check(rc == 0 and all(share.values()), "el filtro de «Compartir» recibe imágenes (una y varias) y enlaces (texto)", f"{share}" if rc == 0 else xml[-300:])
    check(info.get("launchable") == f"{PACKAGE}.MainActivity", "la actividad que abre el ícono es MainActivity", str(info.get("launchable")))
    check("com.chaquo.python.android.PyApplication" in xml, "la aplicación arranca Python (PyApplication de Chaquopy)")
    return info


def check_signature(apk: Path, apksigner: str, expect: str | None) -> None:
    rc, out = run([apksigner, "verify", "--verbose", "--print-certs", str(apk)])
    s = parse_signer(out) if rc == 0 else {}
    check(rc == 0 and s.get("verifies"), "apksigner: la firma es válida", out[-300:])
    # Con minSdk 29 el APK solo se instala en Android 10+, que verifica el esquema v3 (desde Android 9). Gradle (apksig) omite v1 y v2 cuando v3 los cubre: se mira lo que de verdad hay.
    check(s.get("v3"), "firmado con el esquema v3 (el que verifica Android 9 o más nuevo; esta app pide Android 10)", f"v2={s.get('v2')} v3={s.get('v3')}")
    check(s.get("signers") == 1, "un solo firmante", f"{s.get('signers')}")
    if expect:
        check(s.get("cert_sha256") == expect.lower().replace(":", ""), "el certificado de la firma es el esperado (la llave del repositorio o la propia, no otra)", f"{s.get('cert_sha256')} ≠ {expect}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("apk", type=Path)
    ap.add_argument("--abis", default="arm64-v8a,x86_64")
    ap.add_argument("--apksigner")
    ap.add_argument("--aapt2")
    ap.add_argument("--expect-cert-sha256")
    ap.add_argument("--min-size-mb", type=float, default=40.0)
    ap.add_argument("--json-out", type=Path)
    ap.add_argument("--list", action="store_true", help="lista los .imy abiertos")
    a = ap.parse_args()
    abis = [x for x in a.abis.split(",") if x]
    badging: dict = {}
    if not a.apk.is_file():
        check(False, "el APK existe", str(a.apk))
    else:
        check_zip(a.apk, abis, a.min_size_mb, a.list)
        if a.aapt2:
            badging = check_manifest(a.apk, a.aapt2, abis)
        if a.apksigner:
            check_signature(a.apk, a.apksigner, a.expect_cert_sha256)
    bad = [n for ok, n in RESULTS if not ok]
    print(f"\n{a.apk.name}: {len(RESULTS) - len(bad)}/{len(RESULTS)} comprobaciones bien" + ("" if not bad else f" · MAL: {bad}"), flush=True)
    if a.json_out:
        a.json_out.parent.mkdir(parents=True, exist_ok=True)
        size = a.apk.stat().st_size if a.apk.is_file() else 0
        sha = hashlib.sha256(a.apk.read_bytes()).hexdigest() if a.apk.is_file() else ""
        a.json_out.write_text(json.dumps({"ok": len(RESULTS) - len(bad), "total": len(RESULTS), "bad": bad, "apk": a.apk.name, "size_bytes": size, "sha256": sha,
                                          "version_code": badging.get("version_code"), "version_name": badging.get("version_name")}, ensure_ascii=False, indent=2),
                              encoding="utf-8")
    return 1 if bad or not RESULTS else 0


if __name__ == "__main__":
    sys.exit(main())
