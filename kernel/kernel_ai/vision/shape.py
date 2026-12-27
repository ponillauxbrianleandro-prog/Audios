"""Rasgos geométricos de una silueta (máscara binaria). Todo se MIDE sobre la máscara; nada se inventa."""
from __future__ import annotations

import numpy as np
from scipy import ndimage as ndi


_DIRS = [(1, 0), (0, 1), (1, 1), (1, -1), (2, 1), (1, 2), (2, -1), (1, -2), (3, 1), (1, 3), (3, -1), (1, -3), (3, 2), (2, 3), (3, -2), (2, -3)]


def _crofton_weights():
    """Peso angular de cada dirección (mitad de los huecos vecinos) para la fórmula de Crofton con direcciones no equiespaciadas."""
    ang = sorted(np.arctan2(dy, dx) % np.pi for dx, dy in _DIRS)
    w = {}
    for i, a in enumerate(ang):
        prev = (a - ang[i - 1]) % np.pi or np.pi
        nxt = (ang[(i + 1) % len(ang)] - a) % np.pi or np.pi
        w[round(float(a), 9)] = 0.5 * (prev + nxt)
    return [w[round(float(np.arctan2(dy, dx) % np.pi), 9)] for dx, dy in _DIRS]


_DW = _crofton_weights()


def _perimeter(m):
    """Perímetro euclídeo por la fórmula de Crofton con 16 direcciones: P = ½ Σ_d N_d · Δθ_d / |d|, con N_d = cruces del borde entre píxeles a
    distancia d. Error medido contra perímetros analíticos: ≤ 0,7 % en círculos y ≤ 2,5 % en polígonos (contar píxeles de borde subestimaba
    ≈ 20 % y daba compacidades > 1)."""
    p = np.pad(np.asarray(m, bool), 3)
    H, W = p.shape
    tot = 0.0
    for (dx, dy), dth in zip(_DIRS, _DW):
        a = p[max(0, -dy):H - max(0, dy), max(0, -dx):W - max(0, dx)]
        b = p[max(0, dy):H - max(0, -dy), max(0, dx):W - max(0, -dx)]
        tot += np.count_nonzero(a != b) / float(np.hypot(dx, dy)) * dth / 2.0
    return float(tot)


def _hull_area(m):
    """Área del casco convexo de la región tomando cada píxel como un cuadrado (esquinas), de modo que casco ≥ área (solidez ≤ 1)."""
    try:
        from scipy.spatial import ConvexHull
        mm = np.asarray(m, bool)
        edge = mm & ~ndi.binary_erosion(mm)
        ys, xs = np.nonzero(edge)
        if len(ys) < 3:
            return float(mm.sum())
        pts = np.unique(np.concatenate([np.stack([xs + dx, ys + dy], 1) for dx in (-0.5, 0.5) for dy in (-0.5, 0.5)]), axis=0)
        return float(ConvexHull(pts).volume)
    except Exception:
        return None


def features(mask):
    m = np.asarray(mask) > 0.5
    h, w = m.shape
    area = int(m.sum())
    if area < 8:
        return {"empty": True}
    ys, xs = np.nonzero(m)
    cy, cx = ys.mean(), xs.mean()
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    bw, bh = x1 - x0, y1 - y0
    cov = np.cov(np.stack([xs - cx, ys - cy]))
    ev, evec = np.linalg.eigh(cov)
    elong = float(np.sqrt(max(ev[1], 1e-9) / max(ev[0], 1e-9)))
    angle = float(np.degrees(np.arctan2(evec[1, 1], evec[0, 1])) % 180)
    per = _perimeter(m)
    hull = _hull_area(m)
    # simetría izquierda-derecha respecto del centro de la caja
    sub = m[y0:y1, x0:x1]
    sym_lr = float((sub & sub[:, ::-1]).sum() / max(1, (sub | sub[:, ::-1]).sum()))
    sym_ud = float((sub & sub[::-1]).sum() / max(1, (sub | sub[::-1]).sum()))
    # partes salientes: apertura morfológica fuerte quita extremidades finas
    r = max(1, int(round(0.04 * max(bw, bh))))
    core = ndi.binary_opening(sub, structure=np.ones((2 * r + 1,) * 2))
    limb_frac = float(1 - core.sum() / max(1, sub.sum()))
    dt = ndi.distance_transform_edt(sub)
    # perfil de anchura por filas (sirve para cabeza/torso/piernas en personajes)
    rows = sub.sum(1) / max(1, bw)
    prof = np.interp(np.linspace(0, len(rows) - 1, 16), np.arange(len(rows)), rows)
    # curvatura del contorno: ángulo entre tangentes con muestreo grueso
    curv = _contour_angularity(sub)
    return {
        "empty": False, "area_frac": area / (h * w), "bbox": [x0 / w, y0 / h, x1 / w, y1 / h],
        "bbox_aspect": float(bw / bh), "centroid": [float(cx / w), float(cy / h)],
        "fill_of_bbox": float(sub.mean()), "elongation": elong, "orientation_deg": angle,
        "solidity": float(min(1.0, area / hull)) if hull else None,
        "compactness": float(min(1.0, 4 * np.pi * area / max(1.0, per) ** 2)),
        "symmetry_lr": sym_lr, "symmetry_ud": sym_ud,
        "limb_fraction": limb_frac, "thickness_mean": float(dt[sub].mean() / max(bw, bh)),
        "thickness_max": float(dt.max() / max(bw, bh)),
        "width_profile": [float(v) for v in prof], "angularity": curv,
        "n_parts": int(ndi.label(m)[1]),
    }


def _contour_angularity(sub):
    """0 = contorno redondeado, 1 = muy anguloso. Cuenta cambios bruscos de dirección en el contorno muestreado."""
    try:
        import cv2
        cs, _ = cv2.findContours(np.pad(sub, 1).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        if not cs:
            return None
        c = max(cs, key=len)[:, 0, :].astype(np.float32)
    except Exception:
        e = sub & ~ndi.binary_erosion(sub)
        ys, xs = np.nonzero(e)
        if len(ys) < 16:
            return None
        ang = np.arctan2(ys - ys.mean(), xs - xs.mean())
        c = np.stack([xs, ys], 1).astype(np.float32)[np.argsort(ang)]
    n = len(c)
    if n < 24:
        return None
    step = max(2, n // 48)
    p = c[::step]
    v1 = p - np.roll(p, 1, 0)
    v2 = np.roll(p, -1, 0) - p
    cosang = (v1 * v2).sum(1) / (np.linalg.norm(v1, axis=1) * np.linalg.norm(v2, axis=1) + 1e-8)
    turn = np.degrees(np.arccos(np.clip(cosang, -1, 1)))
    return float(np.clip((turn > 35).mean() * 4, 0, 1))


def compare(fa, fb):
    """Distancia entre dos descriptores de silueta (0 = iguales). Informa por rasgo, sin colapsar a un número único."""
    keys = ["bbox_aspect", "fill_of_bbox", "elongation", "solidity", "compactness", "symmetry_lr", "limb_fraction", "thickness_mean"]
    out = {}
    for k in keys:
        a, b = fa.get(k), fb.get(k)
        if a is None or b is None:
            continue
        out[k] = float(abs(a - b) / (abs(a) + abs(b) + 1e-6))
    pa, pb = np.array(fa.get("width_profile", [])), np.array(fb.get("width_profile", []))
    if len(pa) and len(pa) == len(pb):
        out["width_profile_l1"] = float(np.abs(pa - pb).mean())
    return out
