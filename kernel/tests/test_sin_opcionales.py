"""Kernel SIN las bibliotecas opcionales (OpenCV, scikit-image, trimesh, PyTorch): lo que ve el ejecutable empaquetado, Termux y el entorno limpio de GitHub Actions.

Por qué existe: en la máquina de desarrollo esas bibliotecas están instaladas, así que un `import cv2` olvidado en el camino normal (el modo píxel al repintar
una referencia) pasó todas las pruebas locales y habría roto la aplicación entregada. Acá cada operación que una persona hace con la app corre en un proceso
aparte donde esas bibliotecas figuran como NO instaladas (tests/ocultar.py: el buscador de módulos no las encuentra, igual que si faltaran), con los 6 modos de estilo.
La corrida entera de la suite en ese estado: `KERNEL_BLOCK_OPTIONAL=1 pytest -m "not slow"` (ver conftest.py); la más fiel: un entorno virtual nuevo con solo `pip install -e ".[server,test]"`.
"""
import importlib.util
import json
import os
import re
import subprocess
import sys
import zipfile
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
FIX = Path(__file__).resolve().parent / "fixtures"
MODOS = ("painterly", "smooth", "flat", "cel", "line", "pixel")

# El «ejecutable»: Kernel con las opcionales ausentes. Cualquier `import cv2` (o skimage, trimesh, torch) levanta ModuleNotFoundError, como en el paquete.
DRIVER = '''
import sys
from ocultar import ocultar
ocultar()
from kernel_ai.cli import main
sys.exit(main(sys.argv[1:]))
'''


def kernel(home, *args, timeout=300):
    env = {**os.environ, "KERNEL_HOME": str(home), "PYTHONPATH": os.pathsep.join((str(ROOT), str(ROOT / "tests"))), "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
    for k in ("KERNEL_GODOT", "GODOT_BIN"):                       # que el juego no intente verificarse con un Godot de la máquina
        env.pop(k, None)
    r = subprocess.run([sys.executable, "-c", DRIVER, *map(str, args)], cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8", timeout=timeout)
    return r.returncode, r.stdout, r.stderr


@pytest.fixture(scope="module")
def mundo(tmp_path_factory):
    """Una carpeta de datos nueva con dos referencias reales (un óleo y pixel art, ambos CC0) y un estilo aprendido por cada modo."""
    home = tmp_path_factory.mktemp("sin_opcionales")
    rc, out, err = kernel(home, "add", FIX / "cma_2014.12.jpg", FIX / "kenney_tiny_dungeon.png", "--license", "CC0")
    assert rc == 0, out + err
    caps = {}
    for modo in MODOS:
        seq = 2 if modo == "pixel" else 1                       # el estilo píxel se aprende del pixel art; los demás, del óleo
        rc, out, err = kernel(home, "fit", "--seqs", seq, "--name", f"sin-{modo}", "--mode", modo, "--quiet")
        assert rc == 0, f"fit {modo}: {out[-300:]} {err[-600:]}"
        m = re.search(r"\(([a-z]+)\) aprendido.*· id ([0-9a-f]{6,})", out)
        assert m and m.group(1) == modo, f"fit {modo}: {out[-300:]}"
        caps[modo] = m.group(2)
    return {"home": home, "caps": caps}


def test_el_bloqueo_de_opcionales_funciona_de_verdad(tmp_path):
    """Control: sin esto, el resto podría pasar porque nunca hubo bloqueo."""
    probe = ("import importlib.util as u, sys\n"
             "{ocultar}"
             "r = []\n"
             "for m in ('cv2','skimage','trimesh','torch'):\n"
             "    try:\n        __import__(m); r.append(m)\n    except ImportError:\n        pass\n"
             "print(r, [m for m in ('cv2','torch') if u.find_spec(m)], [m for m in ('cv2','torch') if m in sys.modules])")
    env = {**os.environ, "PYTHONPATH": os.pathsep.join((str(ROOT), str(ROOT / "tests")))}
    run = lambda ocultar: subprocess.run([sys.executable, "-c", probe.format(ocultar=ocultar)], cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120).stdout.strip()
    assert run("from ocultar import ocultar; ocultar()\n") == "[] [] []", "las opcionales siguen a la vista (importables, encontrables o en sys.modules)"
    if importlib.util.find_spec("cv2") is not None:               # control negativo: sin ocultar, acá SÍ están (si no, el bloqueo no se estaría probando)
        assert "cv2" in run(""), "sin ocultar, OpenCV debería poder importarse en esta máquina"
    rc, so, se = kernel(tmp_path, "doctor", "--json")
    mods = json.loads(so)["modules"] if so.strip().startswith("{") else {}
    assert rc == 0 and mods and not any(mods.get(m) for m in ("cv2", "skimage", "torch", "trimesh")), (so[-400:], se[-300:])


@pytest.mark.parametrize("modo", MODOS)
def test_repintar_una_referencia_funciona_sin_opcionales_en_cada_modo(mundo, modo, tmp_path):
    seq = 2 if modo == "pixel" else 1
    out_png = tmp_path / f"repintada-{modo}.png"
    rc, so, se = kernel(mundo["home"], "repaint", seq, "--capsule", mundo["caps"][modo], "--size", 128, "--seconds", 5, "--out", out_png, "--quiet")
    assert rc == 0 and out_png.is_file(), f"{modo}: {so[-300:]} {se[-800:]}"
    im = np.asarray(Image.open(out_png).convert("RGB"))
    assert im.shape[1] >= 128 * 2 and im.std() > 8, f"{modo}: la imagen salió lisa o chica {im.shape}"
    right = im[:, (im.shape[1] - 8) // 2 + 8:]                   # la mitad repintada (a la izquierda va el original, con un hueco de 8 px)
    colores = len({tuple(c) for c in right.reshape(-1, 3)})
    if modo == "pixel":
        assert colores <= 80, f"el modo píxel tiene que dar pocos colores y dio {colores}"
    elif modo in ("painterly", "smooth"):
        assert colores > 200, f"un estilo pictórico tiene que dar muchos matices y dio {colores}"


@pytest.mark.parametrize("modo", ("painterly", "pixel"))
def test_pintar_un_sujeto_nuevo_funciona_sin_opcionales(mundo, modo, tmp_path):
    out_png = tmp_path / f"pintada-{modo}.png"
    rc, so, se = kernel(mundo["home"], "paint", "un caballero con capa roja en un bosque de noche", "--capsule", mundo["caps"][modo], "--size", 128, "--out", out_png, "--quiet")
    assert rc == 0 and out_png.is_file(), f"{modo}: {so[-300:]} {se[-800:]}"
    assert np.asarray(Image.open(out_png).convert("RGB")).std() > 8


def test_los_juegos_se_arman_sin_opcionales(mundo, tmp_path):
    godot = tmp_path / "juego-godot.zip"
    rc, so, se = kernel(mundo["home"], "game", "--platform", "steam", "--dimension", "2d", "--capsule", mundo["caps"]["pixel"], "--quick", "--no-verify", "--no-research",
                        "--exports", "none", "--out", godot, "--quiet", timeout=600)
    assert rc == 0 and godot.is_file(), f"godot 2D: {so[-300:]} {se[-800:]}"
    names = zipfile.ZipFile(godot).namelist()
    assert any(n.endswith("project.godot") for n in names) and not any(n.endswith((".exe", ".dll", ".so")) for n in names)
    roblox = tmp_path / "juego-roblox.zip"
    rc, so, se = kernel(mundo["home"], "game", "--platform", "roblox", "--capsule", mundo["caps"]["flat"], "--no-verify", "--no-research", "--out", roblox, "--quiet", timeout=600)
    assert rc == 0 and roblox.is_file(), f"roblox: {so[-300:]} {se[-800:]}"
    assert any(n.endswith("default.project.json") for n in zipfile.ZipFile(roblox).namelist())
