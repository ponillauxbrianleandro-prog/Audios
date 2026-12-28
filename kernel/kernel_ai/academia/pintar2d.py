"""La dimensión 2D: pintar con sus propias pinceladas una vista nueva del modelo. Sabe qué parte es cada píxel porque la escena lo dice.
Pintado: trazos por parte, como en la Academia. Píxel: formas planas con la paleta del dibujo original."""
from __future__ import annotations

import numpy as np
from scipy.spatial import cKDTree

from ..vision import color as C
from . import juez, pintura, pixel
from .cuaderno import Cuaderno


def cuantizar(img: np.ndarray, paleta: np.ndarray) -> np.ndarray:
    """Cada píxel al color más parecido de la paleta (en Oklab)."""
    pal = np.unique(np.asarray(paleta, np.uint8).reshape(-1, 3), axis=0)
    arbol = cKDTree(C.rgb_to_oklab(pal.astype(np.float32) / 255.0))
    _, i = arbol.query(C.rgb_to_oklab(img.astype(np.float32) / 255.0).reshape(-1, 3))
    return pal[i].reshape(img.shape)


def pintar(img: np.ndarray, *, figura: np.ndarray, partes: list, puntos: dict | None = None, profundidad: np.ndarray | None = None,
           modo: str = "pintado", paleta: np.ndarray | None = None) -> dict:
    """`partes`: [(nombre, es, máscara)]; `profundidad`: más chico = más lejos. -> {"imagen", "cuaderno", "base", "fidelidad"}."""
    img = np.asarray(img, np.uint8)[..., :3]
    h, w = img.shape[:2]
    obs = {"figura": figura, "partes": partes, "puntos": puntos or {}, "profundidad": profundidad}
    cu = Cuaderno((w, h), modo)
    if modo == "pixel":
        if paleta is not None:
            img = cuantizar(img, paleta)
        pixel.anotar_dibujo(cu, img, obs)
    else:
        pintura.anotar_pintura(cu, img, obs)
    out = cu.dibujar()
    de = juez.de2000(juez.lab(img), juez.lab(out))
    fidelidad = {"de2000_media": round(float(de.mean()), 3), "de2000_region_max": round(max(float(de[sy, sx].mean()) for sy, sx in juez._regiones(h, w)), 3),
                 "ssim": round(float(juez._ssim(img, out)), 4)}
    return {"imagen": out, "cuaderno": cu, "base": img, "fidelidad": fidelidad}
