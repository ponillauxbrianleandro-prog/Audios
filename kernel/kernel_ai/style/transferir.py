"""Pasar un personaje A al estilo de B sin tocar su silueta ni sus partes: se cambian los COLORES (estadística de color en OKLab de B sobre las rampas de A, con el orden de luz de A)
y la regla de CONTORNO (B lo tiene oscuro y continuo → se pinta en el borde interior de A; B no lo tiene → se disuelve en el color vecino). Trabaja sobre lo que vio `seer` y se vuelve a
construir el modelo: no se mueven píxeles, se repintan trazos."""
from __future__ import annotations

import copy

import numpy as np
from scipy import ndimage as ndi

from ..character.replica import seer
from ..vision import color
from . import descriptores as D


def _lab(palette):
    return D._hex_lab(palette)


def _hex(lab):
    rgb = color.oklab_to_rgb(np.asarray(lab, np.float32) / 100.0, clip=True)
    return ["#%02x%02x%02x" % tuple(int(round(float(v) * 255)) for v in c) for c in rgb]


def _stats(lab, idx):
    used, counts = np.unique(idx[idx >= 0], return_counts=True)
    w = counts / counts.sum()
    l = lab[used]
    mu = (l * w[:, None]).sum(0)
    sd = np.sqrt(((l - mu) ** 2 * w[:, None]).sum(0))
    return mu, np.maximum(sd, 1e-3), used


def _boundary(m):
    return m & ~ndi.binary_erosion(m, structure=ndi.generate_binary_structure(2, 1), border_value=0)


def restilar(a, b, *, fuerza: float = 1.0, contorno: bool = True):
    """-> (a restilado, informe). `a`, `b`: `seer.Seen`. `fuerza` 0 = A tal cual, 1 = estadística de color completa de B."""
    out = copy.deepcopy(a)
    LA = D._layer(out)
    LB = D._layer(b)
    labA, labB = _lab(out.palette), _lab(b.palette)
    muA, sdA, usedA = _stats(labA, LA.idx)
    muB, sdB, _ = _stats(labB, LB.idx)
    ratio = np.clip(sdB / sdA, 0.35, 2.5)
    new_lab = labA.copy()
    new_lab[usedA] = (labA[usedA] - muA) * (1 + fuerza * (ratio - 1)) + (muA + fuerza * (muB - muA))
    new_lab[:, 0] = np.clip(new_lab[:, 0], 2.0, 98.0)
    # las colores nuevos van al final de la paleta; solo el personaje los usa (el escenario y la interfaz de A no cambian)
    # niveles de rampa: si B usa menos colores, A se reduce a esa cantidad (k-medias ponderadas en OKLab); si B usa más, no se inventan niveles (se informa)
    kB = len(np.unique(LB.idx[LB.idx >= 0]))
    info_q = {"colores_A": int(len(usedA)), "colores_B": kB}
    qmap = {int(c): int(c) for c in usedA}
    if kB < len(usedA):
        from scipy.cluster.vq import kmeans2
        cnt = np.array([(LA.idx == c).sum() for c in usedA], float)
        reps = np.maximum(1, np.rint(cnt / cnt.sum() * 3000).astype(int))
        pts = np.repeat(new_lab[usedA], reps, axis=0).astype(np.float64)
        cen, _ = kmeans2(pts, kB, minit="++", seed=3)
        for c in usedA:
            qmap[int(c)] = int(np.argmin(((cen - new_lab[c]) ** 2).sum(1)))
        cen_hex_lab = cen.astype(np.float32)
        info_q["reducido_a"] = kB
    else:
        cen_hex_lab = None
        info_q["reducido_a"] = None
    base_n = len(out.palette)
    if cen_hex_lab is not None:
        out.palette = list(out.palette) + _hex(cen_hex_lab)
        remap = {int(c): base_n + qmap[int(c)] for c in usedA}
    else:
        out.palette = list(out.palette) + _hex(new_lab[usedA])
        remap = {int(c): base_n + i for i, c in enumerate(usedA)}
    idx = LA.idx.copy()
    for c, n in remap.items():
        idx[LA.idx == c] = n
    info = {"colores_cambiados": len(remap), "media_A": [round(float(v), 2) for v in muA], "media_B": [round(float(v), 2) for v in muB], "escala": [round(float(v), 2) for v in ratio], "niveles": info_q}
    # contorno
    dA, dB = D.pixel(a)["contorno_oscuro"], D.pixel(b)["contorno_oscuro"]
    m = idx >= 0
    edge = _boundary(m)
    labN = _lab(out.palette)
    if contorno and dB >= 0.6 and dA < 0.5:
        used_now = np.unique(idx[m])
        dark = used_now[np.argmin(labN[used_now, 0])]
        idx[edge] = dark
        info["contorno"] = "pintado en el borde interior con el color más oscuro de la rampa"
    elif contorno and dB < 0.4 and dA >= 0.6:
        inner = m & ~edge
        # cada celda del borde toma el color más frecuente de sus vecinas de adentro
        for y, x in zip(*np.nonzero(edge)):
            ys, xs = slice(max(0, y - 1), y + 2), slice(max(0, x - 1), x + 2)
            vals = idx[ys, xs][inner[ys, xs]]
            if len(vals):
                idx[y, x] = np.bincount(vals).argmax()
        info["contorno"] = "disuelto en el color de la celda vecina de adentro"
    else:
        info["contorno"] = "se deja como está (A y B ya coinciden)"
    LA.idx = idx
    return out, info


# ------------------------------------------------------------------------------------------------------------------ estilo pintado de OTRA imagen sobre un personaje pixel
CLAVES_RASTER = ("dureza_de_borde", "luz_clave_relleno", "textura", "croma", "contraste", "grading_b")      # lo que se mide en la imagen, sin trazos


def _cuantiles(x, y, n=256):
    q = np.linspace(0, 100, n)
    return np.interp(x, np.percentile(x, q), np.percentile(y, q))


def pintar_en_estilo_de(x_seen, y_img: np.ndarray, y_mask: np.ndarray, *, k: int = 8, semilla: int = 1, suavizado: float | None = None):
    """El personaje pixel X (silueta, partes y proporciones SIN tocar) pintado con el estilo de la imagen pintada Y: se agranda k veces con los bordes suavizados (la silueta es la misma), la luz toma la
    distribución de luz de Y (cuantiles en OKLab), el color la media y el desvío de Y, y se le pone el grano de Y (la energía de alta frecuencia de Y, con ruido filtrado a la escala de su pincelada).
    No usa píxeles de Y salvo para medirle esas estadísticas. -> (imagen uint8, máscara bool, informe). Es un estilo a nivel de imagen (raster): el modelo de trazos de una réplica pintada aparte."""
    L = D._layer(x_seen)
    idx = L.idx
    pal = np.array([[int(h[i:i + 2], 16) for i in (1, 3, 5)] for h in x_seen.palette], np.uint8)
    H, W = idx.shape
    rgb = np.zeros((H, W, 3), np.uint8)
    m0 = idx >= 0
    rgb[m0] = pal[idx[m0]]
    up = np.kron(rgb, np.ones((k, k, 1), np.uint8)).astype(np.float32) / 255.0
    mask = np.kron(m0, np.ones((k, k), bool))
    # bordes suaves entre celdas (no entre silueta y fondo): se suaviza el color dentro de la máscara
    num = np.stack([ndi.gaussian_filter(up[..., c] * mask, suavizado if suavizado is not None else k / 2.5) for c in range(3)], -1)
    den = ndi.gaussian_filter(mask.astype(np.float32), suavizado if suavizado is not None else k / 2.5)[..., None]
    up = np.where(mask[..., None], num / np.maximum(den, 1e-3), up)
    labx = color.rgb_to_oklab(up) * 100.0
    laby = color.rgb_to_oklab(y_img.astype(np.float32) / 255.0) * 100.0
    out = labx.copy()
    out[..., 0][mask] = _cuantiles(labx[..., 0][mask], laby[..., 0][y_mask])
    for c in (1, 2):
        mx, sx = labx[..., c][mask].mean(), labx[..., c][mask].std() + 1e-3
        my, sy = laby[..., c][y_mask].mean(), laby[..., c][y_mask].std() + 1e-3
        out[..., c][mask] = (labx[..., c][mask] - mx) * (sy / sx) + my
    gy = laby[..., 0]
    hp_y = gy - ndi.gaussian_filter(gy, 1.5)
    energia_y = float((hp_y[y_mask] ** 2).mean())
    rng = np.random.default_rng(semilla)
    ruido = ndi.gaussian_filter(rng.standard_normal(mask.shape).astype(np.float32), 1.0)
    ruido = ruido - ndi.gaussian_filter(ruido, 1.5)
    hp_x = out[..., 0] - ndi.gaussian_filter(out[..., 0], 1.5)
    ex = float((hp_x[mask] ** 2).mean())
    falta = max(0.0, energia_y - ex)
    ruido *= np.sqrt(falta / max(1e-9, float((ruido[mask] ** 2).mean())))
    out[..., 0] = np.where(mask, out[..., 0] + ruido, out[..., 0])
    res = np.clip(color.oklab_to_rgb(out / 100.0, clip=True), 0, 1)
    img = np.where(mask[..., None], np.rint(res * 255), np.rint(up * 255)).astype(np.uint8)
    return img, mask, {"k": k, "energia_de_Y": energia_y, "energia_de_X_antes": ex}


def escala_para(x_seen, y_mask: np.ndarray) -> int:
    """Entero k tal que el personaje X agrandado k veces mida lo mismo de alto que el de Y: los descriptores de pintura (gradiente, espectro, contraste a 2/4/8/16 px) dependen de la escala, así que se comparan
    a igual tamaño."""
    L = D._layer(x_seen)
    ys = np.nonzero((L.idx >= 0).any(1))[0]
    alto_x = int(ys.max() - ys.min() + 1)
    yy = np.nonzero(y_mask.any(1))[0]
    return max(1, int(round((yy.max() - yy.min() + 1) / alto_x)))
