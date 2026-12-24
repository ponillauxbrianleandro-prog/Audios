"""`tests/ui/ui_smoke.mjs` en modo remoto (`--url` + `--token`): es lo que CI le corre al servidor de la app de Android dentro del emulador, por `adb forward`.
El recorrido completo de la interfaz ya lo prueba test_ui.py; acá se prueba lo que el modo remoto agrega: entra con la clave en la dirección, la cambia por una cookie y la saca
de la barra, no arranca ni cierra el servidor, y FALLA (rápido) si la clave no sirve (control negativo)."""
import shutil
import subprocess
from pathlib import Path

import pytest

from test_android_entry import Arranque, _entorno_limpio, app_android  # noqa: F401  (las fixtures se reutilizan tal cual)

RUNNER = Path(__file__).resolve().parent / "ui" / "ui_smoke.mjs"


def _node():
    node = shutil.which("node")
    if not node:
        return None
    return node if subprocess.run([node, "-e", "require('playwright')"], capture_output=True, timeout=60).returncode == 0 else None


NODE = _node()
pytestmark = pytest.mark.skipif(NODE is None, reason="hace falta Node.js con Playwright (require('playwright')) para probar la interfaz en un navegador")


def correr(shots, *args, timeout=120):
    p = subprocess.run([NODE, str(RUNNER), str(shots), *args], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    return p.returncode, p.stdout + p.stderr


def test_con_una_clave_que_no_sirve_falla_enseguida(app_android, tmp_path):
    _, st = app_android
    rc, out = correr(tmp_path / "capturas", "--url", f"http://127.0.0.1:{st['port']}", "--token", "x" * len(st["token"]))
    assert rc == 1 and "rechazó la clave" in out, out


def test_sin_la_clave_no_arranca_y_dice_como_se_usa(app_android, tmp_path):
    _, st = app_android
    rc, out = correr(tmp_path / "capturas", "--url", f"http://127.0.0.1:{st['port']}")
    assert rc == 2 and "uso:" in out, out


@pytest.mark.slow
def test_el_recorrido_completo_pasa_contra_el_servidor_de_la_app(app_android, tmp_path):
    a, st = app_android
    rc, out = correr(tmp_path / "capturas", "--url", f"http://127.0.0.1:{st['port']}", "--token", st["token"], timeout=1200)
    assert rc == 0 and "12/12 pasos bien" in out, out
    assert (tmp_path / "capturas" / "ui-smoke.json").is_file()
    import json
    import urllib.request
    # el servidor NO lo cerró el recorrido: sigue contestando (es de la app, no suyo)
    req = urllib.request.Request(f"http://127.0.0.1:{st['port']}/api/status", headers={"Authorization": f"Bearer {st['token']}"})
    assert json.loads(urllib.request.urlopen(req, timeout=10).read())["app"] == "kernel"
