"""Medios pictóricos para el dibujo 2D: vuelve a pintar la figura ya resuelta como óleo, acuarela, carbonilla, lápiz o tinta,
con los pinceles de MyPaint. La forma y los colores salen del dibujo; el medio decide cómo se deposita la pintura."""
from __future__ import annotations

import dataclasses

import numpy as np
from scipy import ndimage as ndi

from ..artistic import brush as B
from ..artistic import myb

PAPEL = np.array([0.94, 0.92, 0.86], np.float32)
MEDIOS = ("óleo", "acuarela", "carbonilla", "lápiz", "tinta")


def _puntos(m: np.ndarray, paso: float, r) -> np.ndarray:
    h, w = m.shape
    xs, ys = np.meshgrid(np.arange(0, w, paso), np.arange(0, h, paso))
    p = np.stack([xs.ravel(), ys.ravel()], 1) + r.uniform(0, paso, (xs.size, 2))
    p = p[(p[:, 0] < w) & (p[:, 1] < h)]
    p = p[m[p[:, 1].astype(int), p[:, 0].astype(int)]]
    return p[r.permutation(len(p))]


def _trazo(lienzo, r, a, b, ancho, color, alpha, pincel):
    lienzo.paint(B.Stroke(pts=[tuple(a), tuple((a + b) / 2 + r.normal(0, ancho * 0.25, 2)), tuple(b)], w0=ancho, w1=ancho * 0.65,
                          color=tuple(np.clip(color, 0, 1).tolist()), alpha=alpha, brush=dataclasses.asdict(pincel),
                          seed=int(r.integers(1 << 30))), record=False)


def repintar(imagen: np.ndarray, figura: np.ndarray, medio: str, k: float = 1.0, semilla: int = 0, detalle: np.ndarray | None = None) -> np.ndarray:
    """`imagen` es HxWx3 en [0,1], `figura` su máscara; `k` la escala de los pinceles; `detalle` (cara y manos) se trabaja con mano fina."""
    if medio not in MEDIOS:
        return imagen
    r = np.random.default_rng(semilla + 31)
    h, w = figura.shape
    fino = np.zeros(figura.shape, np.float32) if detalle is None else ndi.gaussian_filter(detalle.astype(np.float32), 2 * k)
    nitido = imagen @ np.array([0.30, 0.59, 0.11], np.float32)
    # la línea del propio dibujo: más oscura que su entorno
    trazos = np.clip((ndi.uniform_filter(nitido, max(3, int(7 * k))) - nitido - 0.04) * 6, 0, 1) * ndi.binary_dilation(figura, iterations=2)
    base = ndi.gaussian_filter(imagen, (1.2 * k, 1.2 * k, 0))
    valor = base @ np.array([0.30, 0.59, 0.11], np.float32)
    gy, gx = ndi.sobel(ndi.gaussian_filter(valor, 6 * k), 0), ndi.sobel(ndi.gaussian_filter(valor, 6 * k), 1)

    def rumbo(x, y):                                   # las pinceladas siguen las curvas de valor (envuelven la forma)
        t = np.array([-gy[y, x], gx[y, x]], float)
        n = np.linalg.norm(t)
        return t / n if n > 0.04 else np.array([0.55, 0.83])

    lienzo = B.Canvas(w, h, bg=tuple(PAPEL), seed=semilla)
    bordes = (np.hypot(ndi.sobel(valor, 0), ndi.sobel(valor, 1)) > 0.55) | (figura & ~ndi.binary_erosion(figura, iterations=2))
    libre = figura & (fino < 0.3)
    if medio == "óleo":
        lienzo.img[:] = imagen
        for nombre, paso, largo, ancho, alpha in (("impressionism", 11, 30, 12, 0.9), ("wet_knife", 8, 18, 7, 0.7), ("brush", 5, 9, 3.5, 0.75)):
            pincel, _ = myb.cargar(nombre)
            lienzo.clip = (figura.astype(np.float32) if nombre == "brush" else ndi.binary_dilation(figura, iterations=2).astype(np.float32)) * (1 - fino)
            for p in _puntos(figura, paso * k, r):
                x, y = int(p[0]), int(p[1])
                if nombre == "brush" and not bordes[max(0, y - 2):y + 3, max(0, x - 2):x + 3].any():
                    continue                            # el último pincel solo vuelve a afirmar los detalles
                d = rumbo(x, y) * largo * k / 2
                _trazo(lienzo, r, p - d, p + d, ancho * k, base[y, x] * (1 + r.normal(0, 0.07)), alpha, pincel)
        lienzo.clip = fino * figura
        pincel = myb.cargar("brush")[0]
        for p in _puntos(figura & (fino > 0.2), 2.5 * k, r):       # cara y manos: toques chicos que no borran los rasgos
            x, y = int(p[0]), int(p[1])
            d = rumbo(x, y) * 1.6 * k
            _trazo(lienzo, r, p - d, p + d, 2.6 * k, imagen[y, x] * (1 + r.normal(0, 0.05)), 0.7, pincel)
    elif medio == "acuarela":
        suave = ndi.gaussian_filter(np.where(figura[..., None], imagen, PAPEL), (1.6 * k, 1.6 * k, 0))
        aguada = PAPEL + (np.where(fino[..., None] > 0.3, imagen, suave) - PAPEL) * 0.86
        canto = figura & ~ndi.binary_erosion(figura, iterations=max(2, int(2.5 * k)))
        aguada[canto] *= 0.84                           # el pigmento se junta en el borde al secar
        lienzo.img[:] = np.where(figura[..., None], aguada * (0.92 + 0.16 * lienzo.paper[..., None]), PAPEL)
        lienzo.clip = ndi.binary_dilation(figura, iterations=2).astype(np.float32) * (1 - fino)
        pincel = dataclasses.replace(myb.cargar("brush")[0], hardness=0.55, flow=0.4, mix=0.3, edge_noise=0.6)
        for p in _puntos(libre, 15 * k, r):
            x, y = int(p[0]), int(p[1])
            d = rumbo(x, y) * 9 * k
            _trazo(lienzo, r, p - d, p + d, 12 * k, base[y, x] * (1 + r.normal(0, 0.13)), 0.55, pincel)
        lienzo.clip = None
        linea = (trazos * 0.75)[..., None]
        lienzo.img[:] = lienzo.img * (1 - linea) + np.array([0.24, 0.20, 0.21], np.float32) * linea
    else:                                               # carbonilla, lápiz y tinta: mancha suave, rayado y la línea del dibujo
        pincel = myb.cargar({"carbonilla": "charcoal", "lápiz": "pencil", "tinta": "textured_ink"}[medio])[0]
        tinta = np.array({"carbonilla": (0.15, 0.14, 0.13), "lápiz": (0.30, 0.30, 0.34), "tinta": (0.06, 0.05, 0.08)}[medio], np.float32)
        paso, ancho, largo, mancha = {"carbonilla": (6.5, 5.0, 15.0, 0.55), "lápiz": (4.5, 1.6, 12.0, 0.42), "tinta": (5.0, 1.3, 10.0, 0.12)}[medio]
        oscuro = np.clip((0.86 - valor) / 0.86, 0, 1) * (1 - 0.6 * fino)            # la cara queda clara para que se lean los rasgos
        tono = (oscuro * mancha * figura * (0.7 + 0.6 * lienzo.paper))[..., None]
        lienzo.img[:] = lienzo.img * (1 - tono) + tinta * tono
        lienzo.clip = ndi.binary_dilation(figura, iterations=1).astype(np.float32)
        for ang, umbral in ((None, 0.22), (0.75, 0.55), (-0.75, 0.72)):
            for p in _puntos(libre, paso * k, r):
                x, y = int(p[0]), int(p[1])
                if oscuro[y, x] <= umbral:
                    continue
                t = rumbo(x, y) if ang is None else np.array([np.cos(ang), np.sin(ang)])
                d = t * largo * k / 2
                _trazo(lienzo, r, p - d, p + d, ancho * k, tinta, float(0.25 + 0.55 * oscuro[y, x]), pincel)
        lienzo.clip = None
        linea = (trazos * (0.95 if medio != "lápiz" else 0.8))[..., None]
        lienzo.img[:] = lienzo.img * (1 - linea) + tinta * linea
    return lienzo.image()
