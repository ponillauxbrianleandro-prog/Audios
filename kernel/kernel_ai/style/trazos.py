"""Pintar una imagen-objetivo con PINCELADAS ORIENTADAS (render por trazos): el campo de orientación sale de la estructura de la propia imagen (tensor de estructura suavizado) y cada trazo corre a lo largo
de los bordes, no a través, con pinceles de grueso a fino y solo donde el lienzo todavía no se parece al objetivo. Usa el mismo `paint.stamp` que las réplicas pintadas: lo que se mide es lo que se pinta.
Solo NumPy/SciPy. No usa píxeles de ninguna imagen de estilo: el objetivo ya trae su luz/color; esto pone la ESTRUCTURA de la pincelada (orientación coherente, bordes duros)."""
from __future__ import annotations

import numpy as np
from scipy import ndimage as ndi

from ..character.replica import paint

TAMANOS = (12, 6, 3, 2, 1)                  # ancho de los pinceles en píxeles, de grueso a fino


def _campo(obj: np.ndarray, sigma: float = 5.0):
    g = obj.astype(np.float64) @ np.array([0.299, 0.587, 0.114]) / 255.0
    g = ndi.gaussian_filter(g, 1.2)
    gx, gy = ndi.sobel(g, 1), ndi.sobel(g, 0)
    jxx, jyy, jxy = (ndi.gaussian_filter(a, sigma) for a in (gx * gx, gy * gy, gx * gy))
    ang = 0.5 * np.arctan2(2 * jxy, jxx - jyy)                       # dirección del gradiente dominante
    return ang + np.pi / 2, np.hypot(jxx - jyy, 2 * jxy) / np.maximum(jxx + jyy, 1e-9)    # el trazo va PERPENDICULAR al gradiente (a lo largo del borde); coherencia


def pintar_por_trazos(obj: np.ndarray, mask: np.ndarray, *, semilla: int = 0, umbral: float = 6.0, tamanos=TAMANOS):
    """-> (imagen uint8 (lienzo con el color de fondo medio fuera de la máscara), lista de trazos «brush» con la forma del modelo de réplica pintada)."""
    H, W = obj.shape[:2]
    rng = np.random.default_rng(semilla)
    ang, coh = _campo(obj)
    base = obj[mask].astype(np.float32).mean(0)
    lienzo = np.empty((H, W, 3), np.float32)
    lienzo[:] = base
    trazos = []
    for gi, tam in enumerate(tamanos):
        ref = np.stack([ndi.gaussian_filter(obj[..., c].astype(np.float32), tam * 0.25) for c in range(3)], -1)
        paso = max(1, int(tam * 0.9))
        ys, xs = np.mgrid[0:H:paso, 0:W:paso]
        ys = (ys + rng.integers(0, paso, ys.shape)).clip(0, H - 1).ravel()
        xs = (xs + rng.integers(0, paso, xs.shape)).clip(0, W - 1).ravel()
        orden = rng.permutation(len(ys))
        for i in orden:
            y, x = int(ys[i]), int(xs[i])
            if not mask[y, x]:
                continue
            y0, y1, x0, x1 = max(0, y - tam // 2), y + tam // 2 + 1, max(0, x - tam // 2), x + tam // 2 + 1
            err = np.abs(lienzo[y0:y1, x0:x1] - ref[y0:y1, x0:x1]).sum(-1).mean()
            if err < umbral:
                continue
            col = ref[y, x]
            largo = tam * (1.2 + 2.0 * float(coh[y, x]))            # donde la estructura es coherente el trazo es más largo
            a = float(ang[y, x])
            dx, dy = np.cos(a) * largo / 2, np.sin(a) * largo / 2
            px = [x - dx, y - dy, x, y, x + dx, y + dy]
            if px[0] < 0 or px[2] < 0 or px[4] < 0 or px[1] < 0 or px[3] < 0 or px[5] < 0 or max(px[0], px[2], px[4]) >= W or max(px[1], px[3], px[5]) >= H:
                continue
            k = (int(col[0]) << 16) | (int(col[1]) << 8) | int(col[2])
            st = {"t": "brush", "l": "personaje", "st": "detalle", "k": k, "w": int(tam * 10), "al": 100, "tx": 0, "p": [int(round(v * 4)) for v in px], "o": len(trazos), "z": 0}
            paint.stamp(lienzo, st)
            trazos.append(st)
    out = np.where(mask[..., None], np.clip(np.rint(lienzo), 0, 255), np.rint(base)).astype(np.uint8)
    return out, trazos
