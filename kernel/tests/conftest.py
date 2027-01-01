"""Fixtures comunes. Todas las pruebas usan un KERNEL_HOME temporal: nunca tocan datos reales del usuario."""
import io
import os
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Bibliotecas OPCIONALES: el ejecutable empaquetado, Termux y el entorno limpio de GitHub Actions NO las tienen, pero la máquina de desarrollo sí (y por eso un
# `import cv2` olvidado en el camino normal pasó todas las pruebas locales y rompió el modo píxel del ejecutable). `KERNEL_BLOCK_OPTIONAL=1 pytest -m "not slow"`
# las hace «no instaladas» para todo el proceso: es lo más parecido a esa corrida limpia que se puede hacer acá.
if os.environ.get("KERNEL_BLOCK_OPTIONAL") == "1":
    from ocultar import ocultar
    ocultar()


@pytest.fixture(autouse=True)
def kernel_home(tmp_path, monkeypatch):
    home = tmp_path / "kernel_home"
    monkeypatch.setenv("KERNEL_HOME", str(home))
    return home


@pytest.fixture(autouse=True)
def sin_red_para_investigar(monkeypatch):
    """«Investigar» abre cada corrida: las pruebas no salen a internet (red falsa que siempre falla). Las pruebas de investigación inyectan su propio cliente."""
    from kernel_ai.research import http, investigate

    def sin_red(url, headers, timeout, max_bytes):
        raise http.FetchError("network", "red de pruebas: sin conexión")

    monkeypatch.setattr(investigate, "default_client", lambda home=None: http.Polite(transport=sin_red, sleep=lambda s: None))


def make_sprite(seed=1, n=48, ncol=8):
    from kernel_ai.core.rng import rng
    r = rng(seed, "sprite")
    pal = r.random((ncol, 3)).astype(np.float32)
    g = np.zeros((n, n), int)
    for _ in range(40):
        x, y = r.integers(0, n, 2)
        w, h = r.integers(3, 14, 2)
        g[y:y + h, x:x + w] = r.integers(0, ncol)
    return pal[g]


def upscale(a, k):
    return np.kron(a, np.ones((k, k, 1), np.float32))


def jpeg_roundtrip(a, q=85):
    b = io.BytesIO()
    Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).save(b, "JPEG", quality=q)
    b.seek(0)
    return np.asarray(Image.open(b).convert("RGB"), np.float32) / 255


def make_scene(side=160, seed=0):
    """Imagen sintética con degradado de fondo y tres formas de colores distintos (referencia de prueba para el pintor)."""
    yy, xx = np.mgrid[0:side, 0:side].astype(np.float32) / side
    img = np.stack([0.85 - 0.3 * yy, 0.9 - 0.25 * xx, 0.95 - 0.1 * (xx + yy)], -1)
    d1 = (xx - .3) ** 2 + (yy - .4) ** 2 < .03
    d2 = (np.abs(xx - .68) < .13) & (np.abs(yy - .62) < .2)
    img[d1] = (0.85, 0.2, 0.2)
    img[d2] = (0.15, 0.35, 0.8)
    img[(yy > .85)] = (0.25, 0.5, 0.25)
    return np.clip(img, 0, 1).astype(np.float32)


@pytest.fixture(scope="session")
def scene_img():
    return make_scene()


# el mundo realista no baja nada de internet durante las pruebas
import os
os.environ.setdefault("KERNEL_SIN_RECURSOS", "1")
