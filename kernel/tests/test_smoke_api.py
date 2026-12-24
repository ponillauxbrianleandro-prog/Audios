"""La prueba de humo por API (packaging/smoke_api.py) que CI le corre al servidor de la app de Android dentro del emulador, probada acá contra un servidor REAL en un hilo.

Una prueba que no puede fallar no prueba nada: además de que pase contra un servidor correcto (clave obligatoria), se comprueba que FALLA contra uno que no pide clave,
con una clave equivocada y sin servidor. La corrida completa (6 estilos, repintados, juegos) es lenta: va marcada `slow` y se corre a mano antes de subir cambios al script."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

from test_android_entry import Arranque, _entorno_limpio, app_android  # noqa: F401  (las fixtures se reutilizan tal cual)
from test_server import Running

SCRIPT = Path(__file__).resolve().parents[1] / "packaging" / "smoke_api.py"


def correr(url, token, tmp_path, *extra, timeout=120):
    out = tmp_path / "resumen.json"
    p = subprocess.run([sys.executable, str(SCRIPT), "--url", url, "--token", token, "--json-out", str(out), "--out-dir", str(tmp_path / "png"), *extra],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    return p.returncode, p.stdout + p.stderr, (json.loads(out.read_text(encoding="utf-8")) if out.is_file() else None)


def test_los_controles_de_seguridad_pasan_contra_un_servidor_que_exige_la_clave(app_android, tmp_path):
    _, st = app_android
    rc, out, res = correr(f"http://127.0.0.1:{st['port']}", st["token"], tmp_path, "--only", "auth")
    assert rc == 0, out
    assert res["ok"] == res["total"] >= 8 and not res["bad"], out


def test_con_una_clave_equivocada_la_prueba_falla(app_android, tmp_path):
    _, st = app_android
    rc, out, res = correr(f"http://127.0.0.1:{st['port']}", "x" * len(st["token"]), tmp_path, "--only", "auth")
    assert rc == 1 and res["bad"], out                                    # entra con la clave de verdad y sin ella no: con una mala, «con la clave entra» falla


def test_contra_un_servidor_que_no_pide_clave_la_prueba_falla(tmp_path):
    srv = Running(lan=False)                                              # el servidor de escritorio de siempre: acepta pedidos sin clave
    try:
        rc, out, res = correr(f"http://127.0.0.1:{srv.port}", "cualquiera", tmp_path, "--only", "auth")
        assert rc == 1, out
        assert any("NO deja pasar un pedido sin clave" in b or "sin la clave no pasa NADA" in b for b in res["bad"]), res["bad"]
    finally:
        srv.stop()


def test_sin_servidor_la_prueba_falla_y_lo_dice(tmp_path):
    rc, out, res = correr("http://127.0.0.1:1", "x", tmp_path, "--only", "auth", timeout=60)
    assert rc == 1 and res and "el servidor responde" in res["bad"][0], out


@pytest.mark.slow
def test_la_corrida_completa_pasa_contra_el_servidor_de_la_app(app_android, tmp_path):
    """Lo mismo que corre CI en el emulador: subir referencias, 6 estilos aprendidos y repintados, una pintura, los juegos de Godot 2D y de Roblox, el estilo exportado."""
    _, st = app_android
    rc, out, res = correr(f"http://127.0.0.1:{st['port']}", st["token"], tmp_path, timeout=1500)
    # En la computadora de desarrollo hay PyTorch, Godot y/o Rojo: el diagnóstico de la app de Android dice que NO los trae, y acá sí. Lo único que puede fallar es esa verdad.
    malas = [b for b in (res or {"bad": ["sin resumen"]})["bad"] if "dice la verdad sobre lo que no trae" not in b]
    assert not malas, out
    assert (tmp_path / "png" / "repintada-pixel.png").is_file() and (tmp_path / "png" / "pintura-nueva.png").is_file()
