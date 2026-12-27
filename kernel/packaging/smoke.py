#!/usr/bin/env python3
"""Prueba de humo de Kernel INSTALADO o EMPAQUETADO: corre el programa de verdad (no el código fuente) y mira que haga trabajo real.

    python packaging/smoke.py RUTA/AL/ejecutable/kernel [--compare-source PYTHON] [--json-out RESUMEN.json]

Pasos (cada uno dice OK o MAL; sale con código 0 solo si todos pasan):
  1. `kernel --version` y `kernel doctor --json` (qué hay en la máquina; el servidor y los exportadores tienen que figurar disponibles);
  2. aprende un estilo de una pintura CC0, y pinta con él (PNG real, con tamaño y variación);
  3. arma un juego de Godot 2D (borrador, sin verificar: acá no hace falta el motor) → un zip con las plantillas, el arte, el sonido y los datos;
  4. arma también un proyecto de Roblox (Rojo) → un zip con las plantillas Luau;
  5. levanta el servidor, baja la página y sus archivos con los encabezados de seguridad, y ve el estilo aprendido por la API;
  6. segundo plano: `serve --daemon` arranca, contesta, un segundo arranque no lo duplica, `stop` lo cierra y deja de contestar;
  7. los 6 modos de estilo (pictórico, suave, plano, cel, línea y PÍXEL): cada uno se aprende y se usa para repintar una referencia (el modo píxel de una versión
     anterior fallaba en el paquete porque nadie lo probaba ahí) y se mira que el resultado tenga la técnica que dice (pixel art = pocos colores);
  8. sin argumentos (lo que pasa con un doble clic) arranca la aplicación, abre el navegador (simulado con BROWSER) y se cierra con `stop`;
  9. con --compare-source: repite 2–4 con el código fuente (otro PYTHON) y compara: el paquete tiene que dar EXACTAMENTE lo mismo
     (si falta una plantilla o un dato en el paquete, esta es la comprobación que lo ve; solo se ignoran los tiempos de pared anotados en los informes).
Usa una carpeta de datos temporal (KERNEL_HOME): no toca tus datos."""
import argparse
import hashlib
import io
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

for _flujo in (sys.stdout, sys.stderr):                  # en Windows la tubería de la consola puede ser cp1252: lo que se imprime acá (acentos, flechas) no tiene que romper la herramienta
    try:
        _flujo.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures"
RESULTS: list[tuple[bool, str]] = []
MODOS = ("painterly", "smooth", "flat", "cel", "line", "pixel")


def check(ok: bool, name: str, detail: str = "") -> bool:
    RESULTS.append((bool(ok), name))
    print(f"{'OK ' if ok else 'MAL'}  {name}" + (f"   → {detail}" if detail and not ok else ""), flush=True)
    return bool(ok)


def _run(cmd, env, timeout=600, cwd=None):
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, env=env, cwd=cwd)
    return p.returncode, p.stdout, p.stderr


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def get(url, timeout=10):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read()


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


# Lo ÚNICO que cambia de una corrida a otra con las mismas entradas son los tiempos de pared que el generador anota en sus informes (cuánto tardó cada sprite).
# Se quitan solo esos campos y solo de esos dos archivos: todo lo demás (arte, niveles, código, paleta, semilla) tiene que coincidir byte a byte.
TIEMPOS = {"data/art.json": ("seconds",), "kernel_game.json": ("seconds", "art_seconds")}


def sin_tiempos(nombre: str, data: bytes) -> bytes:
    campos = next((v for k, v in TIEMPOS.items() if nombre.endswith("/" + k) or nombre == k), None)
    if campos is None:
        return data
    doc = json.loads(data.decode("utf-8"))
    for c in campos:
        doc.pop(c, None)
    if nombre.endswith("kernel_game.json"):        # la huella de art.json (que lleva tiempos) también deja de contar
        (doc.get("files") or {}).pop("data/art.json", None)
    return json.dumps(doc, sort_keys=True, ensure_ascii=False).encode("utf-8")


def zip_digest(path: Path) -> dict:
    """Nombre → huella de cada archivo del zip (los metadatos del zip, como la fecha, no cuentan; los tiempos anotados, tampoco: ver TIEMPOS)."""
    with zipfile.ZipFile(path) as z:
        return {n: sha(sin_tiempos(n, z.read(n))) for n in sorted(z.namelist()) if not n.endswith("/")}


def make_env(home: Path) -> dict:
    env = {k: v for k, v in os.environ.items() if not k.startswith("KERNEL_")}
    env.update(KERNEL_HOME=str(home), PYTHONUNBUFFERED="1")
    for k in ("PYTHONPATH", "PYTHONIOENCODING", "PYTHONUTF8"):       # el programa se las arregla solo con la página de códigos de la consola (cli._utf8_streams): no se le da ayuda
        env.pop(k, None)
    return env


def work(cmd: list[str], tag: str, tmp: Path, cwd: Path | None = None) -> dict:
    """Aprende, pinta y arma los juegos con `cmd` (ejecutable o `python -m kernel_ai.cli`); devuelve lo producido.
    `cwd`: carpeta desde donde corre (el paquete corre desde una carpeta neutra para que no pueda leer el código fuente por casualidad; el código fuente, desde `kernel/`)."""
    home = tmp / f"home-{tag}"
    home.mkdir()
    env = make_env(home)
    cwd = cwd or tmp
    out: dict = {"home": home, "env": env, "cwd": cwd}
    run = lambda c, e, t=600: _run(c, e, t, cwd)
    rc, so, se = run(cmd + ["add", str(FIX / "cma_1983.155.jpg"), "--license", "CC0", "--origin", "fixture"], env)
    check(rc == 0, f"[{tag}] agregar una referencia", (so + se)[-300:])
    rc, so, se = run(cmd + ["fit", "--name", "cma", "--mode", "painterly"], env)
    m = re.search(r"\bid ([0-9a-f]{6,})", so)
    check(rc == 0 and m, f"[{tag}] aprender el estilo", (so + se)[-300:])
    cid = m.group(1) if m else "cma"
    out["cid"] = cid
    png = tmp / f"pintura-{tag}.png"
    rc, so, se = run(cmd + ["paint", "un caballero con capa roja en un bosque de noche", "--capsule", cid, "--size", "128", "--seed", "3", "--out", str(png), "--quiet"], env)
    check(rc == 0 and png.is_file(), f"[{tag}] pintar con el estilo", (so + se)[-300:])
    out["png"] = png
    z = tmp / f"godot-{tag}.zip"
    rc, so, se = run(cmd + ["game", "--platform", "steam", "--dimension", "2d", "--capsule", cid, "--name", "Humo", "--seed", "7", "--quick", "--exports", "none", "--no-verify", "--no-research",
                            "--out", str(z), "--quiet"], env, 900)
    check(rc == 0 and z.is_file(), f"[{tag}] armar un juego de Godot 2D", (so + se)[-400:])
    out["godot_zip"] = z
    r = tmp / f"roblox-{tag}.zip"
    rc, so, se = run(cmd + ["game", "--platform", "roblox", "--capsule", cid, "--name", "Humo", "--seed", "7", "--no-verify", "--no-research", "--out", str(r), "--quiet"], env, 900)
    check(rc == 0 and r.is_file(), f"[{tag}] armar un juego de Roblox (Rojo)", (so + se)[-400:])
    out["roblox_zip"] = r
    # Los 6 modos de estilo: cada uno se aprende y repinta una referencia (el píxel se aprende del pixel art; los demás, de la pintura). Es el camino que una versión
    # anterior del paquete tenía roto (el repintado en modo píxel pedía OpenCV, que no viaja): la comprobación existe para que no vuelva a pasar inadvertido.
    rc, so, se = run(cmd + ["add", str(FIX / "kenney_tiny_dungeon.png"), "--license", "CC0", "--origin", "fixture"], env)
    check(rc == 0, f"[{tag}] agregar una segunda referencia (pixel art)", (so + se)[-300:])
    out["modos"] = {}
    for modo in MODOS:
        seq = 2 if modo == "pixel" else 1
        rc, so, se = run(cmd + ["fit", "--seqs", str(seq), "--name", f"modo-{modo}", "--mode", modo, "--quiet"], env)
        mm = re.search(r"\bid ([0-9a-f]{6,})", so)
        dest = tmp / f"repintada-{modo}-{tag}.png"
        ok, det = bool(rc == 0 and mm), (so + se)[-300:]
        if ok:
            rc, so, se = run(cmd + ["repaint", str(seq), "--capsule", mm.group(1), "--size", "128", "--seconds", "5", "--out", str(dest), "--quiet"], env)
            ok, det = bool(rc == 0 and dest.is_file()), (so + se)[-300:]
        check(ok, f"[{tag}] estilo «{modo}»: aprender y repintar una referencia", det)
        out["modos"][modo] = dest
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("kernel", help="ejecutable de Kernel (el del paquete, o el `kernel` instalado con pip)")
    ap.add_argument("--compare-source", metavar="PYTHON", help="Python con Kernel instalado desde el código fuente: se repite el trabajo con él y se compara")
    ap.add_argument("--expect-models", action="store_true", help="falla si no vienen las redes de visión (recorte y esqueleto)")
    ap.add_argument("--expect-commit", help="falla si el paquete no está sellado con este commit")
    ap.add_argument("--json-out", type=Path, help="deja un resumen (cuántas comprobaciones, cuáles fallaron, en qué sistema) en este archivo")
    a = ap.parse_args()
    exe = str(Path(a.kernel).resolve()) if Path(a.kernel).exists() else a.kernel
    tmp = Path(tempfile.mkdtemp(prefix="kernel-smoke-"))
    t0 = time.time()

    env0 = make_env(tmp / "home-base")
    rc, so, se = _run([exe, "--version"], env0, 600, tmp)
    check(rc == 0 and so.strip(), "versión", (so + se)[-200:])
    version = so.strip()
    rc, so, se = _run([exe, "doctor", "--json"], env0, 600, tmp)
    try:
        doc = json.loads(so)
    except ValueError:
        doc = {}
    caps, mods = doc.get("capabilities", {}), doc.get("modules", {})
    check(rc == 0 and mods.get("starlette") is True and mods.get("uvicorn") is True and caps.get("pintar") is True and caps.get("aprender_estilo") is True
          and caps.get("proyecto_godot") is True and caps.get("juego_roblox") is True, "doctor: servidor, pintura y exportadores (Godot y Roblox) disponibles", json.dumps({"capabilities": caps, "modules": mods})[:400])

    if a.expect_commit:
        check((doc.get("build") or {}).get("commit") == a.expect_commit, "doctor: el paquete sabe de qué commit se armó", json.dumps(doc.get("build")))
    if a.expect_models:
        redes = doc.get("redes") or {}
        check(len(redes) == 2 and all(redes.values()), "doctor: las redes de visión (recorte y esqueleto) vienen en el paquete", json.dumps(redes))

    pkg = work([exe], "paquete", tmp)
    if pkg["png"].is_file():
        from PIL import Image
        import numpy as np
        im = np.asarray(Image.open(pkg["png"]).convert("RGB"), dtype=float)
        check(im.shape[:2] == (128, 128) and im.std() > 12, "la pintura tiene el tamaño pedido y no está lisa", f"{im.shape}, desvío {im.std():.1f}")
    if pkg["godot_zip"].is_file():
        names = set(zip_digest(pkg["godot_zip"]))
        need = ["project.godot", "export_presets.cfg", "main.tscn", "scripts/game.gd", "scripts/p2d/level.gd", "scripts/unit_tests.gd", "data/game.json", "data/level_1.json", "data/art.json",
                "audio/music.wav", "kernel_game.json"]
        faltan = [x for x in need if not any(n == x or n.endswith("/" + x) for n in names)]
        check(not faltan, "el proyecto de Godot lleva plantillas, datos, arte y sonido", f"faltan: {faltan}")
        check(not any(n.endswith((".exe", ".so", ".dll")) for n in names), "el proyecto de Godot no lleva binarios")
    if pkg["roblox_zip"].is_file():
        names = set(zip_digest(pkg["roblox_zip"]))
        check(any(n.endswith("default.project.json") for n in names) and any(n.endswith(".luau") or n.endswith(".lua") for n in names), "el juego de Roblox lleva default.project.json y código Luau")

    if all(p.is_file() for p in pkg["modos"].values()):
        from PIL import Image
        import numpy as np
        colores = {}
        for modo, f in pkg["modos"].items():
            im = np.asarray(Image.open(f).convert("RGB"))
            half = im[:, (im.shape[1] - 8) // 2 + 8:]                      # la mitad repintada (a la izquierda va el original)
            colores[modo] = len({tuple(c) for c in half.reshape(-1, 3)})
            check(im.shape[1] >= 192 and im.std() > 8, f"el repintado «{modo}» tiene tamaño y variación", f"{im.shape}, desvío {im.std():.1f}")
        check(colores["pixel"] <= 80 and colores["painterly"] > 200 and colores["smooth"] > 200,
              "el modo píxel da pocos colores y los pictóricos muchos matices (cada modo tiene su técnica)", json.dumps(colores))

    # sin argumentos = lo que pasa con un doble clic: arranca la aplicación y abre el navegador
    dc_port = free_port()
    (pkg["home"] / "settings.json").write_text(json.dumps({"port": dc_port}), encoding="utf-8")
    visitas = tmp / "visitas.txt"
    falso = tmp / "navegador_falso.py"
    falso.write_text("import sys\nopen(sys.argv[1], 'a', encoding='utf-8').write(sys.argv[2] + '\\n')\n", encoding="utf-8")
    env_dc = dict(pkg["env"], BROWSER=f'"{sys.executable}" "{falso}" "{visitas}" %s')
    dc = subprocess.Popen([exe], env=env_dc, cwd=tmp, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    dc_url = f"http://127.0.0.1:{dc_port}/"
    try:
        arriba = False
        for _ in range(120):
            if dc.poll() is not None:
                break
            try:
                arriba = get(dc_url + "api/status", 2)[0] == 200
            except (urllib.error.URLError, OSError, TimeoutError):
                arriba = False
            if arriba:
                break
            time.sleep(0.5)
        abrio = False
        for _ in range(40):
            if visitas.is_file() and dc_url in visitas.read_text(encoding="utf-8"):
                abrio = True
                break
            time.sleep(0.25)
        check(arriba and abrio, "sin argumentos (doble clic): arranca la aplicación y abre el navegador en su dirección",
              f"contesta={arriba} abrió el navegador={abrio} salió con {dc.poll()}")
    finally:
        _run([exe, "stop"], pkg["env"], 90, tmp)
        try:
            dc.wait(timeout=30)
        except subprocess.TimeoutExpired:
            dc.kill()
        (pkg["home"] / "settings.json").unlink(missing_ok=True)

    # servidor
    port = free_port()
    srv = subprocess.Popen([exe, "serve", "--port", str(port)], env=pkg["env"], cwd=tmp, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    base = f"http://127.0.0.1:{port}"
    try:
        up = False
        for _ in range(120):
            if srv.poll() is not None:
                break
            try:
                st, _, body = get(base + "/api/status", 2)
                if st == 200:
                    up = True
                    break
            except (urllib.error.URLError, OSError, TimeoutError):
                pass
            time.sleep(0.5)
        log = ""
        if not up:
            srv.terminate()
            try:
                log = srv.communicate(timeout=10)[0][-600:]
            except subprocess.TimeoutExpired:
                srv.kill()
        check(up, "el servidor arranca y contesta /api/status", log)
        if up:
            st, hd, body = get(base + "/")
            hdl = {k.lower(): v for k, v in hd.items()}
            check(st == 200 and b"<title>" in body and "content-security-policy" in hdl and hdl.get("x-frame-options") == "DENY", "la página principal sale con sus encabezados de seguridad")
            js = [get(base + "/ui/js/" + f)[0] for f in ("app.js", "api.js", "views/produce.js", "lang/es.js")]
            check(js == [200] * 4, "los archivos de la interfaz (JavaScript) están en el paquete", str(js))
            st, _, body = get(base + "/api/capsules")
            ids = [c.get("id") for c in (json.loads(body) if st == 200 else {}).get("capsules", [])] if st == 200 else []
            # El identificador del estilo sale del contenido (mismas referencias y modo = mismo estilo): el de «cma» y el de «modo-painterly» son el mismo archivo, por eso se busca por id y no por nombre.
            check(pkg["cid"] in ids and len(ids) >= len(MODOS) - 1, "la API ve el estilo aprendido desde la consola (mismos datos)", f"{pkg['cid']} en {ids}")
            st, hd, body = get(base + "/api/projects/nada/outputs/x")
            check(st in (400, 404), "una ruta inválida se rechaza", str(st))
    finally:
        if srv.poll() is None:
            srv.terminate()
            try:
                srv.wait(timeout=15)
            except subprocess.TimeoutExpired:
                srv.kill()

    # Segundo plano: arrancar con --daemon, que conteste, que un segundo arranque NO lo duplique (mismo pid), cerrarlo con `stop` y comprobar que dejó de contestar
    # (si `stop` no cerrara nada, "deja de contestar" fallaría: es el control negativo de la prueba).
    bg_port, bg_env = free_port(), pkg["env"]
    bg_url = f"http://127.0.0.1:{bg_port}/api/status"
    pid_of = lambda text: (re.search(r"pid (\d+)", text) or [None, None])[1]
    try:
        rc1, so1, se1 = _run([exe, "serve", "--daemon", "--port", str(bg_port)], bg_env, 120, tmp)
        alive = False
        for _ in range(60):
            try:
                alive = get(bg_url, 2)[0] == 200
            except (urllib.error.URLError, OSError, TimeoutError):
                alive = False
            if alive:
                break
            time.sleep(0.25)
        rc_st, so_st, _ = _run([exe, "status", "--strict"], bg_env, 60, tmp)
        rc2, so2, se2 = _run([exe, "serve", "--daemon", "--port", str(bg_port)], bg_env, 60, tmp)
        rc_st2, so_st2, _ = _run([exe, "status", "--strict"], bg_env, 60, tmp)
        rc3, so3, se3 = _run([exe, "stop"], bg_env, 90, tmp)
        gone = False
        for _ in range(40):
            try:
                get(bg_url, 1)
            except (urllib.error.URLError, OSError, TimeoutError):
                gone = True
                break
            time.sleep(0.25)
        rc_st3, _, _ = _run([exe, "status", "--strict"], bg_env, 60, tmp)
        pid1, pid2 = pid_of(so_st), pid_of(so_st2)
        check(rc1 == 0 and alive and rc_st == 0 and pid1 and rc2 == 0 and pid1 == pid2 and rc3 == 0 and gone and rc_st3 != 0,
              "segundo plano: arranca con --daemon, contesta, no se duplica, se cierra con stop y deja de contestar",
              f"arranque rc={rc1} contesta={alive} status rc={rc_st} pid {pid1}→{pid2} segundo arranque rc={rc2} stop rc={rc3} dejó de contestar={gone} status final rc={rc_st3} · {(so1 + se1 + so3 + se3)[-300:]}")
    finally:
        _run([exe, "stop"], bg_env, 90, tmp)          # solo el que arrancó esta prueba (su propio KERNEL_HOME); si ya estaba cerrado, no hace nada

    if a.compare_source:
        src = work([a.compare_source, "-m", "kernel_ai.cli"], "fuente", tmp, ROOT)
        if pkg["png"].is_file() and src["png"].is_file():
            same = pkg["png"].read_bytes() == src["png"].read_bytes()
            if not same:
                from PIL import Image
                import numpy as np
                d = float(np.abs(np.asarray(Image.open(pkg["png"]).convert("RGB"), float) - np.asarray(Image.open(src["png"]).convert("RGB"), float)).mean())
                check(d < 0.5, "la pintura del paquete coincide con la del código fuente", f"no son idénticas: diferencia media {d:.3f}/255")
            else:
                check(True, "la pintura del paquete es idéntica, byte a byte, a la del código fuente")
        if src["godot_zip"].is_file():
            with zipfile.ZipFile(src["godot_zip"]) as z:
                nom = next(n for n in z.namelist() if n.endswith("/kernel_game.json"))
                doc = json.loads(z.read(nom).decode("utf-8"))
            real, tocado = json.dumps(doc, sort_keys=True).encode(), dict(doc, seed=(doc.get("spec") or {}).get("seed", 0) + 1, style="otro")
            tiempo = dict(doc, seconds=(doc.get("seconds") or 0) + 5.0)
            check(sin_tiempos(nom, json.dumps(tiempo).encode()) == sin_tiempos(nom, json.dumps(doc).encode())
                  and sin_tiempos(nom, json.dumps(tocado).encode()) != sin_tiempos(nom, json.dumps(doc).encode()),
                  "el comparador ignora los tiempos y SÍ ve un cambio real (control negativo)")
        for key, label in (("godot_zip", "el juego de Godot"), ("roblox_zip", "el juego de Roblox")):
            if pkg[key].is_file() and src[key].is_file():
                dp, ds = zip_digest(pkg[key]), zip_digest(src[key])
                solo_p, solo_s = sorted(set(dp) - set(ds)), sorted(set(ds) - set(dp))
                dif = sorted(n for n in set(dp) & set(ds) if dp[n] != ds[n])
                check(not solo_p and not solo_s and not dif, f"{label} del paquete trae exactamente los mismos archivos que el del código fuente ({len(ds)})",
                      f"solo en el paquete: {solo_p[:5]} · solo en el fuente: {solo_s[:5]} · distintos: {dif[:5]}")

    bad = [n for ok, n in RESULTS if not ok]
    print(f"\nKernel {version}: {len(RESULTS) - len(bad)}/{len(RESULTS)} comprobaciones bien en {time.time() - t0:.0f} s" + ("" if not bad else f" · MAL: {bad}"))
    if a.json_out:
        import platform
        a.json_out.parent.mkdir(parents=True, exist_ok=True)
        a.json_out.write_text(json.dumps({"version": version, "ok": len(RESULTS) - len(bad), "total": len(RESULTS), "bad": bad, "seconds": round(time.time() - t0),
                                          "platform": f"{platform.system()} {platform.machine()}", "compare_source": bool(a.compare_source)}, ensure_ascii=False, indent=2), encoding="utf-8")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
