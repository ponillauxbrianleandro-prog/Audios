"""Prueba una exportación Web de un juego de Godot en un navegador REAL (Chromium por Playwright, WebGL por software): arranca, muestra el menú, empieza el nivel 1,
dibuja y responde al teclado, sin errores de consola. Hace falta Node.js con Playwright; si no están, las pruebas que lo usan se omiten y lo dicen."""
import contextlib
import functools
import http.server
import json
import shutil
import subprocess
import threading
from pathlib import Path

import numpy as np
from PIL import Image

RUNNER = Path(__file__).resolve().parent / "ui" / "web_boot.mjs"


def _node():
    node = shutil.which("node")
    if not node:
        return None
    return node if subprocess.run([node, "-e", "require('playwright')"], capture_output=True, timeout=60).returncode == 0 else None


NODE = _node()


class _Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a, **k):
        pass


@contextlib.contextmanager
def serve(directory):
    """Sirve una carpeta por HTTP en 127.0.0.1 (puerto libre): lo que hace falta para abrir una exportación web (el navegador no la abre desde un archivo)."""
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Quiet, directory=str(directory)))
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    try:
        yield f"http://127.0.0.1:{srv.server_address[1]}/index.html"
    finally:
        srv.shutdown()
        srv.server_close()
        th.join(5)


def boot(build_dir, shots_prefix, *, timeout_ms=120_000, size=(960, 540)):
    """Abre `build_dir/index.html` en Chromium; devuelve lo que vio el navegador (menú, nivel, errores, lienzo) y deja las capturas `<prefijo>_inicio.png`/`_despues.png`."""
    with serve(build_dir) as url:
        p = subprocess.run([NODE, str(RUNNER), url, str(shots_prefix), str(timeout_ms), str(size[0]), str(size[1])], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout_ms / 1000 + 120)
    out = [ln for ln in p.stdout.splitlines() if ln.startswith("RESULT:")]
    assert out, f"el navegador no devolvió resultado (código {p.returncode}).\n{p.stdout[-1500:]}\n{p.stderr[-1500:]}"
    res = json.loads(out[-1][len("RESULT:"):])
    res["rc"] = p.returncode
    return res


def luma(path):
    return np.asarray(Image.open(path).convert("L"), dtype=np.float32)


def assert_game_ran(res, shots_prefix):
    """Lo que tiene que cumplirse para decir «el juego web corre»: menú, nivel, sin errores, imagen que no está en blanco y que cambia al jugar."""
    assert res["rc"] == 0 and res["ready_ms"] is not None and res["level_ms"] is not None, res
    assert res["canvas"] and not res["errors"], res
    a, b = luma(f"{shots_prefix}_inicio.png"), luma(f"{shots_prefix}_despues.png")
    assert a.std() > 12 and b.std() > 12, f"la imagen está casi lisa (desvío {a.std():.1f} / {b.std():.1f}): no se dibujó el juego"
    assert float(np.abs(a - b).mean()) > 1.5, "después de jugar la imagen no cambió: el juego no avanzó o no recibió el teclado"
