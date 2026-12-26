"""Delineado por pinceladas: contornos de máscaras y de partes -> pinceladas de tinta con grosor variable (más gruesas del lado de la sombra)."""
from __future__ import annotations

import math

import numpy as np
from scipy import ndimage as ndi

from ..core import geom
from ..core.rng import rng
from . import brush as B
from .painter import fit_cubic


def _contours_of(mask, smooth=0.7):
    m = ndi.gaussian_filter(np.asarray(mask, np.float32), smooth)
    return geom.marching_squares(np.pad(m, 1), 0.5)      # padding: los objetos que tocan el borde también cierran


def _pieces(poly, corner_deg, max_len):
    out = []
    closed = len(poly) > 3 and np.allclose(poly[0], poly[-1], atol=1e-6)
    sm = geom.chaikin(geom.simplify([(x - 1, y - 1) for x, y in poly], 0.55), 2, closed=False)
    for part in geom.split_at_corners(sm, corner_deg):
        L = geom.polyline_length(part)
        if L < 2:
            continue
        if L > max_len:                                   # tramos largos: partir con un pequeño solape
            n = int(math.ceil(L / max_len))
            r = np.asarray(geom.resample(part, max(1.0, L / (n * 6))))
            k = max(2, len(r) // n)
            for i in range(0, len(r) - 1, k):
                out.append(r[i:min(len(r), i + k + 2)].tolist())
        else:
            out.append(part)
    return out, closed


def ink_strokes(mask, *, thickness_px=3.0, color=(0.1, 0.08, 0.12), light=None, variation=0.35, part_id=None,
                inner_ratio=0.55, corner_deg=70.0, brush="ink_line", seed=0, max_piece=90.0, min_len=5.0):
    """-> lista de Stroke. `mask`: silueta del sujeto. `part_id` (opcional): mapa de etiquetas para líneas internas.
    `light` (opcional, 0..1): el trazo engrosa donde hay sombra."""
    m = np.asarray(mask, np.float32)
    h, w = m.shape
    r = rng(seed, "ink")
    strokes = []

    def width_at(x, y, base):
        if light is None:
            return base
        xi, yi = int(np.clip(x, 0, w - 1)), int(np.clip(y, 0, h - 1))
        return base * (1 + variation * (0.5 - float(light[yi, xi])) * 2.0)

    def add_poly(poly, base, closed_hint):
        pieces, closed = _pieces(poly, corner_deg, max_piece)
        n = len(pieces)
        for i, pc in enumerate(pieces):
            if geom.polyline_length(pc) < min_len:
                continue
            ctrl = fit_cubic(pc)
            w0 = max(0.8, width_at(*pc[0], base))
            w1 = max(0.8, width_at(*pc[-1], base))
            b = brush
            if not closed and (i == 0 or i == n - 1):
                b = "ink_pen"
            strokes.append(B.Stroke(pts=ctrl, w0=w0, w1=w1, color=tuple(float(v) for v in color), alpha=1.0, brush=b, seed=int(r.integers(1 << 30))))

    for poly in _contours_of(m > 0.5):
        if len(poly) >= 4:
            add_poly(poly, thickness_px, True)
    if part_id is not None:
        dist_out = ndi.distance_transform_edt(m > 0.5)
        for pid in np.unique(part_id):
            if pid < 0:
                continue
            pm = (part_id == pid)
            if pm.sum() < 30:
                continue
            for poly in _contours_of(pm.astype(np.float32)):
                # solo tramos interiores (lejos de la silueta exterior), para no duplicar el contorno
                keep = []
                for x, y in poly:
                    xi, yi = int(np.clip(round(x - 1), 0, w - 1)), int(np.clip(round(y - 1), 0, h - 1))
                    ok = dist_out[yi, xi] > max(2.0, thickness_px * 0.8)
                    if ok:
                        keep.append((x, y))
                    elif len(keep) > 3:
                        add_poly(keep, thickness_px * inner_ratio, False)
                        keep = []
                    else:
                        keep = []
                if len(keep) > 3:
                    add_poly(keep, thickness_px * inner_ratio, False)
    return strokes
