"""Comprobaciones del núcleo: Godot (render, Movie Maker), GdUnit4 y godot-mcp."""
from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

from . import env, godot, imaging
from .registry import SMOKE, check, ev, ffprobe_frames, tmp_copy


@check("godot", "versión 4.8 estable")
def _godot_version():
    v = godot.version()
    return v.startswith("4.8.stable"), v, []


@check("godot", "render por software: captura con luz y color")
def _godot_render():
    out = ev("godot") / "smoke_shot.png"
    godot.shot(SMOKE, out, size="640x360")
    st = imaging.stats(out) if out.exists() else {"unique_colors": 0}
    # el cubo es naranja (R alto, B bajo): debe ocupar una fracción visible y haber iluminación (varios tonos)
    cube = imaging.color_fraction(out, lambda r, g, b: (r > 150) & (b < 110) & (r > g + 40)) if out.exists() else 0.0
    ok = out.exists() and st["unique_colors"] >= 5 and cube > 0.004
    return ok, f"{st} | fracción de píxeles del cubo={cube:.4f}", [out]


@check("godot", "Movie Maker: 1 s a 30 fps, 30 fotogramas, con movimiento", quick=False)
def _godot_movie():
    evd = ev("godot")
    mp4 = evd / "smoke_movie.mp4"
    frames_dir = Path(tempfile.mkdtemp(prefix="kmov_"))
    info = godot.movie(SMOKE, mp4, seconds=1.0, fps=30, size="640x360", keep_frames=str(frames_dir))
    n = ffprobe_frames(mp4) if mp4.exists() else 0
    pngs = sorted(frames_dir.glob("frame*.png"))
    moved = imaging.changed_fraction(pngs[0], pngs[-1]) if len(pngs) > 1 else 0.0
    sheet = imaging.contact_sheet([pngs[0], pngs[len(pngs) // 2], pngs[-1]], evd / "smoke_movie_sheet.jpg", labels=["frame 0", "frame 15", "frame 29"])
    shutil.rmtree(frames_dir, ignore_errors=True)
    meta = mp4.with_suffix(".capture.json")
    ok = info.get("ok", False) and n == 30 and moved > 0.001 and meta.exists()
    return ok, f"mp4 fotogramas={n}, píxeles que cambian entre primer y último={moved:.4f}", [sheet, meta]


@check("gdunit4", "suite con render 3/3 + control negativo (un fallo provocado se detecta)")
def _gdunit():
    evd = ev("gdunit4")
    p = tmp_copy(SMOKE)
    r = godot.run_tests(p, "res://test", render=True)
    good = r["ok"] and r["tests"] == 3 and r["failures"] == 0 and r["errors"] == 0
    if r.get("junit"):
        shutil.copy(r["junit"], evd / "results_ok.xml")
    # Control negativo: un test que DEBE fallar tiene que producir fallo y salida distinta de 0
    q = tmp_copy(SMOKE)
    (q / "test" / "test_must_fail.gd").write_text("extends GdUnitTestSuite\nfunc test_must_fail() -> void:\n\tassert_int(1).is_equal(2)\n")
    n = godot.run_tests(q, "res://test", render=False)
    detected = (not n["ok"]) and (n["failures"] or 0) >= 1
    if n.get("junit"):
        shutil.copy(n["junit"], evd / "results_negative_control.xml")
    return good and detected, f"suite ok={good} ({r['tests']} tests); control negativo detectado={detected} (failures={n['failures']})", \
        [evd / "results_ok.xml", evd / "results_negative_control.xml"]


@check("godot", "xvfb-run no deja servidores Xvfb huérfanos (salida normal, plazo vencido, cierre de un servidor MCP) y el método anterior SÍ los dejaba (control negativo)", quick=False)
def _xvfb_sin_huerfanos():
    import json
    import os
    import signal
    import subprocess
    import time
    sys.path.insert(0, str(env.ENGINE / "tests"))
    from mcp_client import McpClient
    size, screen = "317x211", "317x211x24"            # tamaño de pantalla único: solo se cuentan los servidores de ESTA comprobación

    def vivos():
        return [pid for pid, _ in env.xvfb_servers(screen=screen)]

    def esperar_cero(maximo=6.0):
        t0 = time.time()
        while vivos() and time.time() - t0 < maximo:
            time.sleep(0.2)
        return vivos()

    def locks_muertos():                              # /tmp/.X<n>-lock cuyo servidor ya no existe: lo que deja un Xvfb matado a la fuerza
        res = set()
        for lock in Path("/tmp").glob(".X*-lock"):
            try:
                if not env.pid_alive(int(lock.read_text().strip())):
                    res.add(lock.name)
            except (OSError, ValueError):
                pass
        return res

    previos, locks_antes = vivos(), locks_muertos()
    med: dict = {"servidores_previos_con_ese_tamano": len(previos)}
    env.run(env.with_xvfb(["true"], size), timeout=60)
    med["salida_normal_quedan"] = len(esperar_cero())
    venció = False
    try:
        env.run(env.with_xvfb(["sleep", "40"], size), timeout=2)
    except subprocess.TimeoutExpired:
        venció = True
    med["plazo_vencido"] = venció
    med["plazo_vencido_quedan"] = len(esperar_cero())
    c = McpClient(["xvfb-run", "-a", "-s", f"-screen 0 {screen}", "sleep", "40"])     # un servidor que NO se va al cerrarle la entrada
    time.sleep(1.5)
    med["mcp_servidores_mientras_corre"] = len(vivos())
    c.close(wait=1.0)
    med["mcp_cerrado_quedan"] = len(esperar_cero())
    for _ in range(3):                                 # servidor MCP que SÍ se va al cerrarle la entrada: xvfb-run limpia su Xvfb y no hay que pisarlo con un SIGKILL
        g = McpClient(["xvfb-run", "-a", "-s", f"-screen 0 {screen}", sys.executable, "-c", "import sys; sys.stdin.read()"])
        time.sleep(1.0)
        g.close(wait=8.0)
    med["mcp_gracioso_quedan"] = len(esperar_cero())
    # control negativo: el método anterior (subprocess.run con plazo) tiene que dejar el servidor; si no lo deja, esta medición no podría detectar nada
    try:
        subprocess.run(env.with_xvfb(["sleep", "40"], size), capture_output=True, text=True, timeout=2, env=env.tool_env())
    except subprocess.TimeoutExpired:
        pass
    time.sleep(1.0)
    dejados = env.xvfb_servers(screen=screen)
    med["metodo_anterior_deja"] = len(dejados)
    for pid, tmp in dejados:                           # se limpia lo que dejó la propia demostración (SIGTERM: el servidor borra solo su socket y su candado)
        try:
            os.kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)
    med["quedan_al_terminar"] = len(esperar_cero(3.0))
    for pid in vivos():
        os.kill(pid, signal.SIGKILL)
    med["candados_X_muertos_nuevos"] = len(locks_muertos() - locks_antes)
    evid = ev("godot") / "xvfb_huerfanos.json"
    evid.write_text(json.dumps(med, indent=2, ensure_ascii=False))
    ok = (not previos and venció and med["salida_normal_quedan"] == 0 and med["plazo_vencido_quedan"] == 0 and med["mcp_servidores_mientras_corre"] == 1
          and med["mcp_cerrado_quedan"] == 0 and med["mcp_gracioso_quedan"] == 0 and med["metodo_anterior_deja"] >= 1 and med["quedan_al_terminar"] == 0 and med["candados_X_muertos_nuevos"] == 0)
    return ok, json.dumps(med, ensure_ascii=False), [evid]


@check("godot-mcp-fulviuus", "MCP real: 11 pasos contra Godot 4.8 (info, validar, build, run, árbol, eval, captura, stop)", quick=False)
def _mcp():
    sys.path.insert(0, str(env.ENGINE / "tests"))
    import mcp_godot_check
    evd = ev("godot-mcp-fulviuus")
    mcp_dir = env.HOME / "mcp" / "godot-mcp"
    r = mcp_godot_check.run(str(SMOKE), str(mcp_dir), str(env.GODOT), str(evd))
    failed = [s["step"] for s in r["steps"] if not s["ok"]]
    return r["ok"], f"{len(r['steps'])} pasos; fallidos={failed}", [Path(e) for e in r["evidence"]]


def _export_smoke(preset: str, name: str, workdir: Path, debug: bool = False) -> dict:
    proj = workdir / "smoke"
    if not proj.exists():
        shutil.copytree(SMOKE, proj, ignore=shutil.ignore_patterns(".godot", "reports", "addons", "override.cfg", "test"))
    return godot.export(proj, preset, workdir / "out" / name, debug=debug)


@check("godot-export-templates", "exporta Linux (el binario corre y dibuja), Windows (PE x86_64 válido), Web (corre en Chromium) y Android (APK firmado verificado)", quick=False)
def _exports():
    import struct
    import subprocess
    import threading
    import functools
    import http.server
    work = Path(tempfile.mkdtemp(prefix="kexp_"))
    e = ev("godot-export-templates")
    notes = []
    # --- Linux: se EJECUTA el binario exportado
    lin = _export_smoke("Linux", "smoke.x86_64", work)
    shot = work / "linux_shot.png"
    ran = False
    if lin["ok"]:
        r = env.run(env.with_xvfb([work / "out" / "smoke.x86_64", "--rendering-driver", "opengl3", "--resolution", "640x360", "--", f"--shot={shot}"]), timeout=120)
        ran = shot.exists()
    frac = imaging.color_fraction(shot, lambda r, g, b: (r > 150) & (b < 110) & (r > g + 40)) if shot.exists() else 0.0
    linux_ok = lin["ok"] and ran and frac > 0.004
    notes.append(f"Linux {lin['size'] // 1_000_000} MB, ejecutado={ran}, cubo={frac:.4f}")
    if shot.exists():
        shutil.copy(shot, e / "linux_export_run.png")
    # --- Windows: estructura PE (no se ejecuta: no hay Windows ni Wine)
    win = _export_smoke("Windows", "smoke.exe", work)
    pe_ok = False
    if win["ok"]:
        raw = (work / "out" / "smoke.exe").read_bytes()[:4096]
        off = struct.unpack_from("<I", raw, 0x3C)[0]
        machine = struct.unpack_from("<H", raw, off + 4)[0]
        pe_ok = raw[:2] == b"MZ" and raw[off:off + 4] == b"PE\0\0" and machine == 0x8664 and win["size"] > 50_000_000
    notes.append(f"Windows {win['size'] // 1_000_000} MB, PE x86_64={pe_ok} (NO ejecutado)")
    # --- Web: se sirve y se ejecuta en Chromium
    web = _export_smoke("Web", "web/index.html", work)
    web_ok, wfrac = False, 0.0
    if web["ok"]:
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(work / "out" / "web"))
        handler.log_message = lambda *a, **k: None
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        png = work / "web_shot.png"
        r = env.run(["node", env.ENGINE / "tests" / "web_check.js", f"http://127.0.0.1:{srv.server_address[1]}/index.html", png, "12000"], timeout=180)
        srv.shutdown()
        if png.exists():
            wfrac = imaging.color_fraction(png, lambda r, g, b: (r > 150) & (b < 110) & (r > g + 40))
            shutil.copy(png, e / "web_export_run.png")
        wasm = (work / "out" / "web" / "index.wasm")
        web_ok = wasm.exists() and wasm.read_bytes()[:4] == b"\0asm" and wfrac > 0.004
    notes.append(f"Web index.wasm válido y corrido en Chromium={web_ok}, cubo={wfrac:.4f}")
    # --- Android: APK de depuración firmado (no se ejecuta: no hay dispositivo/emulador)
    import zipfile
    apk = _export_smoke("Android", "smoke.apk", work, debug=True)
    apk_ok = False
    if apk["ok"]:
        v = env.run(["apksigner", "verify", "--print-certs", work / "out" / "smoke.apk"], timeout=120)
        names = zipfile.ZipFile(work / "out" / "smoke.apk").namelist()
        apk_ok = (v.returncode == 0 and "AndroidManifest.xml" in names and "lib/arm64-v8a/libgodot_android.so" in names)
    notes.append(f"Android APK {apk['size'] // 1_000_000} MB, firma verificada con apksigner={apk_ok} (NO ejecutado; AAB/Play Store requiere Gradle + SDK oficial)")
    return linux_ok and pe_ok and web_ok and apk_ok, " | ".join(notes), [p for p in (e / "linux_export_run.png", e / "web_export_run.png") if p.exists()]
