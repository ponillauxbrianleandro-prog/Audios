"""Entrenar hasta igualar: pinta, mide contra la referencia y corrige en rondas. Acá SÍ se mira la imagen (es el entrenamiento); `verify` repite todo sin ella."""
from __future__ import annotations

import copy

import numpy as np
from scipy import ndimage as ndi

from . import build as B
from . import model as M
from . import paint, seer

GATES = {"cells_equal_pct": 99.5, "raw_de5_pct": 97.0, "silhouette_iou": 0.999, "one_cell_ratio": M.ONE_CELL_MAX_PIXEL_ART}
ABSORB_CAPS = (16.0, 24.0, 40.0)                                # una celda suelta que cambia más que el tope es un detalle de verdad (un ojo, un brillo): primero no se toca; solo si el límite no entra se sube el tope, y queda en el historial


def measure(model: dict, u8: np.ndarray, seen, target_layers) -> dict:
    """Lo que se mira en cada ronda: celdas iguales al objetivo limpio, píxeles a ΔE<5 de la imagen cruda, IoU de silueta, trazos de una celda."""
    lay = paint.paint_layers(model)
    tot = eq = 0
    for L in target_layers:
        a, b = lay[L.name], L.idx
        tot += a.size
        eq += int((a == b).sum())
    img = paint.repaint(model)
    d = np.linalg.norm(seer.to_lab100(img) - seer.to_lab100(u8), axis=2)
    sil = paint.paint_layers(model, stages=("silueta",), only_layers={"personaje"})
    out = {"cells_equal_pct": round(100.0 * eq / max(1, tot), 3), "raw_de5_pct": round(float((d < 5).mean() * 100), 2), "raw_de_mean": round(float(d.mean()), 3)}
    pers = next((L for L in target_layers if L.name == "personaje"), None)
    if pers is not None:
        a = sil["personaje"] >= 0
        b = pers.idx >= 0
        out["silhouette_iou"] = round(float((a & b).sum() / max(1, (a | b).sum())), 5)
    v = M.validate(model)
    out["one_cell_ratio"] = v["stats"]["one_cell_ratio"]
    out["strokes"] = v["stats"]["strokes"]
    out["problems"] = v["problems"]
    return out


def passes(m: dict) -> bool:
    return (m["raw_de5_pct"] >= GATES["raw_de5_pct"] and m.get("silhouette_iou", 1.0) >= GATES["silhouette_iou"] and m["one_cell_ratio"] <= GATES["one_cell_ratio"]
            and m["cells_equal_pct"] >= GATES["cells_equal_pct"])


def _singles(L, pal_lab, cap):
    """Celdas sueltas (sin vecina de su color) con el color mayoritario de sus vecinas y lo que cuesta pasarse a él (ΔE en Oklab×100)."""
    idx = L.idx
    H, W = idx.shape
    out = []
    for c in np.unique(idx[idx >= 0]):
        lab_c, n = ndi.label(idx == c, structure=np.ones((3, 3), bool))
        if not n:
            continue
        sizes = ndi.sum(idx == c, lab_c, range(1, n + 1))
        for k in np.nonzero(sizes == 1)[0] + 1:
            y, x = (int(v[0]) for v in np.nonzero(lab_c == k))
            neigh = [int(idx[yy, xx]) for yy, xx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)) if 0 <= yy < H and 0 <= xx < W and idx[yy, xx] >= 0]
            if len(neigh) < 2:
                continue
            vals, cn = np.unique(neigh, return_counts=True)
            a = int(vals[np.argmax(cn)])
            cost = float(np.linalg.norm(pal_lab[c] - pal_lab[a]))
            if cost <= cap:
                out.append((cost, L, y, x, a))
    return out


def fit(u8: np.ndarray, seen, max_rounds: int = 14) -> tuple[dict, list, object]:
    """-> (modelo, historial de rondas, lo visto ya corregido). Ronda 0 = lo que vio `seer`. Cada ronda absorbe, de más barata a más cara, las celdas sueltas que sobran
    (una celda suelta que casi no cambia el color es ruido de pincelada, no un trazo), y se vuelve a medir contra la imagen. No hay umbral fijo: se absorbe lo mínimo para entrar en el límite."""
    s = copy.deepcopy(seen)
    pal_lab = seer.to_lab100(np.array([[tuple(int(h[i:i + 2], 16) for i in (1, 3, 5)) for h in s.palette]], np.uint8))[0]
    history = []
    model = B.build(s)
    m = measure(model, u8, s, s.layers)
    history.append({"ronda": 0, "absorbidas": 0, "costo_max": 0.0, **m})
    for r in range(1, max_rounds + 1):
        if passes(m):
            break
        n_one = round(m["one_cell_ratio"] * m["strokes"])
        lim = GATES["one_cell_ratio"] * 0.92
        need = int(np.ceil((n_one - lim * m["strokes"]) / (1 - lim)))
        if need <= 0:
            break                                                     # el límite ya entra: lo que falla es otra cosa
        take = []
        for cap in ABSORB_CAPS:
            cand = sorted((c for L in s.layers for c in _singles(L, pal_lab, cap)), key=lambda t: t[0])
            if len(cand) >= need or cap == ABSORB_CAPS[-1]:
                take = cand[: max(10, int(need * 1.05))]
                break
        if not take:
            break
        for _, L, y, x, a in take:
            L.idx[y, x] = a
        model = B.build(s)
        m = measure(model, u8, s, s.layers)
        history.append({"ronda": r, "absorbidas": len(take), "costo_max": round(take[-1][0], 2), "tope": cap, **m})
    return model, history, s
