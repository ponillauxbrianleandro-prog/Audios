"""Interfaz web en un navegador real: Chromium (Playwright) manejando la aplicación contra un servidor REAL.
Recorre el uso de verdad —crear un personaje, entrenarlo y ver su procedimiento, subir referencias, aprender un estilo, exportarlo e importarlo, mezclar, describir, elegir plataforma, pintar, repintar y comparar,
producir, investigar, ajustes, idiomas, temas, celular, sin conexión, clave— y falla si hay errores de consola, violaciones de la CSP o respuestas HTTP de error no previstas.
Hace falta Node.js con Playwright (`require('playwright')`); si no están, la prueba se omite y lo dice. Las capturas quedan en KERNEL_UI_SHOTS (o en una carpeta temporal)."""
import json
import os
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from conftest import make_scene
from kernel_ai.game import godot
from kernel_ai.research.http import Polite
from kernel_ai.server import ops
from test_characters import hero
from test_importer import git_init, permitir_file
from test_server import Running, png

ROOT = Path(__file__).resolve().parents[1]
RUNNER = ROOT / "tests" / "ui" / "ui_check.mjs"
FIX = ROOT / "tests" / "fixtures"


def _node():
    node = shutil.which("node")
    if not node:
        return None
    ok = subprocess.run([node, "-e", "require('playwright')"], capture_output=True, timeout=60).returncode == 0
    return node if ok else None


NODE = _node()


def _fake_net():
    """Red falsa (los tests no salen a internet). La obra 1 trae un título hostil: tiene que mostrarse como texto y nunca ejecutarse."""
    img = png(make_scene(96, 0))
    hostile = "Paisaje 1 <img src=x onerror=window.__xss=1>"
    art = lambda i, title, lic="CC0": {"id": i, "title": title, "creators": [{"description": "Ana Pintora (1850)"}], "url": f"https://museo.test/obra/{i}", "share_license_status": lic,
                                       "creation_date": "1880", "images": {"web": {"url": f"https://img.museo.test/{i}.png", "width": 96, "height": 96}}}
    routes = {"https://openaccess-api.clevelandart.org/api/artworks/": (200, {"Content-Type": "application/json"},
                                                                        json.dumps({"data": [art(1, hostile), art(2, "Paisaje 2"), art(3, "Paisaje 3", "Copyrighted")]}).encode()),
              "https://api.openverse.org/robots.txt": (200, {"Content-Type": "text/plain"}, b"User-agent: *\nDisallow: /v1/images/\n"),
              "https://img.museo.test/1.png": (200, {"Content-Type": "image/png"}, img), "https://img.museo.test/2.png": (404, {}, b""),
              "https://img.museo.test/3.png": (200, {"Content-Type": "image/png"}, img)}

    def transport(url, headers, timeout, max_bytes):
        for pre in sorted(routes, key=len, reverse=True):
            if url.startswith(pre):
                st, hd, body = routes[pre]
                return st, {k.lower(): v for k, v in hd.items()}, body[:max_bytes], len(body) > max_bytes
        return 404, {}, b"", False
    return Polite(transport=transport, sleep=lambda s: None, min_delay=0.0)


@pytest.mark.skipif(NODE is None, reason="hace falta Node.js con Playwright (require('playwright')) para probar la interfaz en un navegador")
def test_interfaz_completa_en_navegador_real(tmp_path, monkeypatch):
    _recorrido(tmp_path, monkeypatch, con_godot=False)


@pytest.mark.slow
@pytest.mark.skipif(NODE is None, reason="hace falta Node.js con Playwright (require('playwright')) para probar la interfaz en un navegador")
@pytest.mark.skipif(not godot.find(), reason="no hay Godot en esta máquina")
def test_la_interfaz_produce_un_juego_de_godot_verificado_con_el_motor_real(tmp_path, monkeypatch):
    """El mismo recorrido, más un paso lento: desde la pantalla se arma un juego híbrido (borrador), el motor lo verifica y se exporta la versión web."""
    _recorrido(tmp_path, monkeypatch, con_godot=True)


def _recorrido(tmp_path, monkeypatch, con_godot):
    imgs = tmp_path / "imagenes"
    imgs.mkdir()
    a = make_scene(160, 0)
    for name, arr in (("a.png", a), ("b.png", a[:, ::-1, [2, 0, 1]].copy()), ("d.png", np.rot90(a).copy())):
        (imgs / name).write_bytes(png(arr))
    shutil.copy(FIX / "cma_1983.155.jpg", imgs / "c.jpg")
    (imgs / "heroe_1.png").write_bytes(hero("idle", size=480, outfit="armor", hat="none", hair="long"))     # personaje original para «Mis personajes»
    (imgs / "heroe_2.png").write_bytes(hero("wave", size=480, outfit="armor", hat="none", hair="long"))
    (imgs / "nota.txt").write_text("esto no es una imagen", encoding="utf-8")
    shots = Path(os.environ.get("KERNEL_UI_SHOTS") or tmp_path / "capturas")
    shots.mkdir(parents=True, exist_ok=True)

    monkeypatch.setattr(ops, "_polite", lambda: _fake_net())
    repo = git_init(tmp_path / "repo_de_estilos")                # el recorrido le agrega un estilo y lo trae «de una rama» (solo file:// se deja pasar; el resto, validación real)
    permitir_file(monkeypatch)
    srv = Running()
    try:
        cache = srv.ws.home / "cache"
        cache.mkdir(exist_ok=True)
        shutil.copy(FIX / "research_roblox_aggregate.json", cache / "research_roblox.json")
        env = {**os.environ, "KERNEL_UI_GIT_REPO": str(repo), **({"KERNEL_UI_GODOT": "1"} if con_godot else {})}
        proc = subprocess.run([NODE, str(RUNNER), f"http://127.0.0.1:{srv.port}", str(shots), str(imgs)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=2400, env=env)
        home = srv.ws.home
        out = [ln for ln in proc.stdout.splitlines() if ln.startswith("RESULT:")]
        assert out, f"el recorrido no terminó (código {proc.returncode}).\n--- salida ---\n{proc.stdout[-2500:]}\n--- errores ---\n{proc.stderr[-2500:]}"
        res = json.loads(out[-1][len("RESULT:"):])
        report = "\n".join(f"{'OK ' if s['ok'] else 'MAL'} {s['ms'] / 1000:6.1f}s  {s['name']}" + ("" if s["ok"] else f"\n      → {s['error']}") for s in res["steps"])
        print("\n" + report)
        failed = [s for s in res["steps"] if not s["ok"]]
        assert not failed, f"{len(failed)} paso(s) fallaron:\n{report}"
        p = res["problems"]
        assert not p["pageerrors"], f"errores de JavaScript sin atrapar: {p['pageerrors']}"
        assert not p["console"], f"errores o avisos en la consola del navegador: {p['console']}"
        assert not p["csp"], f"la política de seguridad bloqueó algo (la interfaz usa estilos o scripts en línea): {p['csp']}"
        assert not p["http"], f"respuestas de error no previstas: {p['http']}"
        assert len(res["steps"]) >= (59 if con_godot else 58), "el recorrido está incompleto"
        if con_godot:
            assert any("Godot" in s["name"] and s["ok"] for s in res["steps"]), "el paso del juego de Godot no corrió"
            assert (shots / "pc-produccion-godot.png").is_file()

        # lo que la interfaz hizo se ve en el disco: nada se perdió, nada se guardó de más
        assert len(list((home / "backups" / "imagenes-quitadas").glob("*.png"))) == 1, "quitar una referencia deja copia"
        assert len(list((home / "backups" / "capsulas-borradas").glob("*"))) == 2, "borrar un estilo (y una mezcla) deja copia"
        inv = home / "datasets" / "investigacion"
        assert inv.exists() and not list(inv.rglob("*.png")) and not list(inv.rglob("*.jpg")), "la investigación guarda rasgos, nunca píxeles"
        settings = json.loads((home / "settings.json").read_text(encoding="utf-8"))
        assert settings["max_upload_mb"] == 30 and settings["lang"] == "es" and settings["theme"] == "light"
        for name in ("pc-produccion.png", "pc-entrenamiento.png", "pc-investigacion.png", "pc-ajustes-oscuro.png", "celular-produccion.png", "celular-ajustes.png", "pc-sin-conexion.png", "pc-clave.png"):
            assert (shots / name).is_file() and Image.open(shots / name).size[0] > 300, f"falta la captura {name}"
        # la captura de celular no puede ser más ancha que el teléfono (desborde horizontal visible)
        assert Image.open(shots / "celular-produccion.png").size[0] <= 412 * 3
    finally:
        srv.stop()
