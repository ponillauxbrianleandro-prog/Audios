"""De lo que vio `seer` al modelo de réplica: silueta → partes → volumen → detalle. El modelo guarda polígonos y colores, nunca píxeles de la imagen."""
from __future__ import annotations

import numpy as np
from scipy import ndimage as ndi

from . import model as M
from . import vector

VOL_MIN = 12                                                     # un parche de este tamaño o más es volumen; menos es detalle


def _poly(layer, gx0, gy0, mask, color, stage, part, order, z=0):
    rings = vector.rings_of(mask)
    rings = [[[int(x) + gx0, int(y) + gy0] for x, y in r] for r in rings]
    return {"t": "poly", "l": layer, "st": stage, "c": int(color), "r": rings, "a": int(mask.sum()), "p": part, "z": z, "o": order}


def _dominant(vals):
    v, n = np.unique(vals[vals >= 0], return_counts=True)
    return int(v[np.argmax(n)]) if v.size else -1


def layer_strokes(L, parts=None, part_names=None, first_order=0):
    """Trazos de una capa. Silueta: un bloque con la forma exacta. Partes: un bloque por parte con su color base. Volumen y detalle: los parches de otro color, de mayor a menor."""
    idx = L.idx
    cover = idx >= 0
    out = []
    o = first_order
    if not cover.any():
        return out
    out.append(_poly(L.name, L.gx0, L.gy0, cover, _dominant(idx), "silueta", "silueta", o)); o += 1
    pmap = parts if (parts is not None and parts.shape == idx.shape) else None
    groups = [("capa", cover)] if pmap is None else [((part_names[p] if 0 <= p < len(part_names) else "resto"), cover & (pmap == p)) for p in sorted(set(np.unique(pmap[cover]).tolist()))]
    base_of = {}
    for name, gm in groups:
        if not gm.any():
            continue
        base = _dominant(idx[gm])
        base_of[name] = base
        if pmap is not None:
            out.append(_poly(L.name, L.gx0, L.gy0, gm, base, "partes", name, o)); o += 1
    patches = []
    for name, gm in groups:
        base = base_of.get(name, -1)
        for c in np.unique(idx[gm]):
            if c < 0 or c == base:
                continue
            lab, n = ndi.label(gm & (idx == c), structure=np.ones((3, 3), bool))      # 8 vecinas: una diagonal de pixel art es UN trazo
            for k in range(1, n + 1):
                m = lab == k
                patches.append((int(m.sum()), name, int(c), m))
    patches.sort(key=lambda t: -t[0])
    for a, name, c, m in patches:
        out.append(_poly(L.name, L.gx0, L.gy0, m, c, "volumen" if a >= VOL_MIN else "detalle", name, o)); o += 1
    return out


def build(seen) -> dict:
    layers = [{"name": L.name, "z": L.z, "cell": int(L.cell), "offset": [int(L.offset[0]), int(L.offset[1])], "kind": L.kind} for L in seen.layers]
    strokes = []
    for L in seen.layers:
        parts = seen.parts if L.name == "personaje" else None
        strokes += layer_strokes(L, parts, seen.part_names, first_order=len(strokes))
    return {"version": M.VERSION, "size": [int(seen.size[0]), int(seen.size[1])], "bg": seen.bg_hex, "palette": list(seen.palette), "layers": layers,
            "parts": list(seen.part_names), "strokes": strokes}
