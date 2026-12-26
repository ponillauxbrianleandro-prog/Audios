"""Partes del personaje pintado: cada parte es una región (anillos de vértices enteros), con color base, caja y pivote. Las pinceladas pertenecen a la parte donde cae su punto medio
(se deduce de la región: no se guarda un número por pincelada). Las regiones salen de un boceto de partes trazado a mano (`sketch["partes"]`, en orden de prioridad; la última, «resto»)
recortado con la silueta medida: la partición cubre TODA la silueta y las partes no se pisan. Los límites entre partes los marca el boceto, no la imagen: se informa así."""
from __future__ import annotations

import numpy as np

from . import silueta, vector


def particion(sketch: dict, mask: np.ndarray) -> dict:
    """-> {nombre: bool H×W}, disjuntas y que juntas dan exactamente `mask`. La primera que contiene un píxel se lo queda; «resto» toma lo que no tomó nadie."""
    H, W = mask.shape
    taken = np.zeros_like(mask, bool)
    out = {}
    rest = None
    for part in sketch.get("partes", []):
        if part.get("resto"):
            rest = part["nombre"]
            continue
        m = silueta.sketch_mask(part, (W, H)) & mask & ~taken
        out[part["nombre"]] = m
        taken |= m
    leftover = mask & ~taken
    if rest is None:
        rest = "resto"
    out[rest] = leftover
    return {k: v for k, v in out.items() if v.any()}


def block(parts: dict, ref_u8: np.ndarray) -> list:
    """Lista guardada en el modelo: nombre, región (anillos), color base (mediana del original dentro de la parte), caja, pivote (centro de la caja) y área."""
    res = []
    for name, m in parts.items():
        ys, xs = np.nonzero(m)
        col = np.median(ref_u8[m], axis=0).astype(int)
        res.append({"name": name, "region": vector.rings_of(m), "color": "#%02x%02x%02x" % tuple(int(c) for c in col),
                    "box": [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1],
                    "pivot": [int((xs.min() + xs.max() + 1) // 2), int((ys.min() + ys.max() + 1) // 2)], "area": int(m.sum())})
    return res


def label_map(model: dict) -> tuple:
    """-> (mapa int16 H×W con el índice de la parte de cada píxel, −1 fuera; nombres)."""
    W, H = model["size"]
    lab = np.full((H, W), -1, np.int16)
    names = []
    for i, p in enumerate(model.get("parts", [])):
        lab[vector.fill_rings(p["region"], W, H)] = i
        names.append(p["name"])
    return lab, names


def assign(model: dict, layer: str = "personaje") -> list:
    """Índice de parte de cada pincelada de la capa (el de su punto medio; si cae fuera de toda parte, la más cercana). Mismo orden que los trazos del modelo."""
    from scipy import ndimage as ndi

    lab, _ = label_map(model)
    H, W = lab.shape
    near = None
    if (lab < 0).any():
        near = ndi.distance_transform_edt(lab < 0, return_indices=True)[1]
    out = []
    for s in model["strokes"]:
        if s["t"] != "brush" or s["l"] != layer:
            continue
        p = s["p"]
        x = int(np.clip(round(p[2] / 4.0), 0, W - 1))                  # punto de control del medio, en cuartos de píxel
        y = int(np.clip(round(p[3] / 4.0), 0, H - 1))
        v = int(lab[y, x])
        if v < 0 and near is not None:
            v = int(lab[near[0][y, x], near[1][y, x]])
        out.append(v)
    return out


def por_parte(model: dict, img: np.ndarray, ref: np.ndarray) -> list:
    """Por parte: píxeles, cantidad de pinceladas por etapa, SSIM (gris, 11×11) y ΔE medio contra el original, solo adentro de la parte."""
    from . import pintado, seer

    lab, names = label_map(model)
    idx = assign(model)
    brush = [s for s in model["strokes"] if s["t"] == "brush" and s["l"] == "personaje"]
    de = np.linalg.norm(seer.to_lab100(img) - seer.to_lab100(ref), axis=2)
    ga, gb = pintado._gray(img), pintado._gray(ref)
    out = []
    for i, n in enumerate(names):
        m = lab == i
        if not m.any():
            continue
        st = {}
        for s, k in zip(brush, idx):
            if k == i:
                st[s["st"]] = st.get(s["st"], 0) + 1
        out.append({"parte": n, "pixeles": int(m.sum()), "pinceladas": st, "ssim": round(pintado._ssim(ga, gb, m), 4), "de_mean": round(float(de[m].mean()), 3)})
    return out
