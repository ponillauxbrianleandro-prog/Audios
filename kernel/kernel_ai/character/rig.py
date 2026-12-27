"""Esqueleto de 15 puntos sobre la silueta: estimación geométrica (cuello, entrepierna, extremidades más lejanas por distancia geodésica) combinada
con MoveNet cuando está seguro. Los lados L/R son los de la IMAGEN (L = izquierda de la pantalla). La persona puede arrastrar cualquier punto."""
from __future__ import annotations

import numpy as np
from scipy import ndimage as ndi
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra

from ..nn import models
from ..vision import color

JOINTS = ("head_top", "neck", "pelvis",
          "shoulder_L", "elbow_L", "wrist_L", "shoulder_R", "elbow_R", "wrist_R",
          "hip_L", "knee_L", "ankle_L", "hip_R", "knee_R", "ankle_R")

# huesos: nombre -> (articulación de origen, articulación final)
BONES = {
    "torso": ("pelvis", "neck"), "head": ("neck", "head_top"),
    "upperarm_L": ("shoulder_L", "elbow_L"), "forearm_L": ("elbow_L", "wrist_L"),
    "upperarm_R": ("shoulder_R", "elbow_R"), "forearm_R": ("elbow_R", "wrist_R"),
    "thigh_L": ("hip_L", "knee_L"), "shin_L": ("knee_L", "ankle_L"),
    "thigh_R": ("hip_R", "knee_R"), "shin_R": ("knee_R", "ankle_R"),
}
PARENT = {"torso": None, "head": "torso", "upperarm_L": "torso", "forearm_L": "upperarm_L", "upperarm_R": "torso", "forearm_R": "upperarm_R",
          "thigh_L": "torso", "shin_L": "thigh_L", "thigh_R": "torso", "shin_R": "thigh_R"}
_WORK = 256
_CHIN_SEEDS = (0.1, 0.13, 0.16, 0.2, 0.24, 0.28, 0.32, 0.36, 0.4)     # alturas (de la silueta) donde buscar la cara


def _small(mask):
    ys, xs = np.nonzero(mask)
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    k = min(1.0, _WORK / max(y1 - y0, x1 - x0))
    crop = mask[y0:y1, x0:x1].astype(np.float32)
    if k < 1:
        crop = ndi.zoom(crop, k, order=1)
    crop = np.pad(crop > 0.5, 2)
    def back(p):                                     # de coordenadas chicas a la imagen
        return (float((p[0] - 2) / k + x0), float((p[1] - 2) / k + y0))
    return crop, back, lambda y_full: (y_full - y0) * k + 2


def _central_run(row, xc):
    idx = np.nonzero(row)[0]
    if not len(idx):
        return None
    splits = np.split(idx, np.nonzero(np.diff(idx) > 1)[0] + 1)
    best = min(splits, key=lambda s: 0 if s[0] <= xc <= s[-1] else min(abs(s[0] - xc), abs(s[-1] - xc)))
    return int(best[0]), int(best[-1])


def _geodesic(mask, sources):
    """Distancia por dentro de la máscara desde los píxeles `sources` (lista de (x, y)) y predecesores para reconstruir el camino."""
    h, w = mask.shape
    idx = np.full(mask.shape, -1, np.int64)
    n = int(mask.sum())
    idx[mask] = np.arange(n)
    rows, cols, vals = [], [], []
    for dy, dx, cost in ((0, 1, 1.0), (1, 0, 1.0), (1, 1, 1.414), (1, -1, 1.414)):
        a = idx[max(0, -dy):h - max(0, dy), max(0, -dx):w - max(0, dx)]
        b = idx[max(0, dy):h - max(0, -dy), max(0, dx):w - max(0, -dx)]
        ok = (a >= 0) & (b >= 0)
        rows.append(a[ok]); cols.append(b[ok]); vals.append(np.full(int(ok.sum()), cost, np.float32))
    graph = coo_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(n, n)).tocsr()
    src = []
    for x, y in sources:
        x, y = int(round(x)), int(round(y))
        if not (0 <= x < w and 0 <= y < h) or not mask[y, x]:
            d = np.argwhere(mask)
            y, x = d[np.argmin((d[:, 0] - y) ** 2 + (d[:, 1] - x) ** 2)]
        src.append(int(idx[y, x]))
    dist, pred, _ = dijkstra(graph, directed=False, indices=src, return_predecessors=True, min_only=True)
    coords = np.argwhere(mask)[:, ::-1]               # (x, y)
    full = np.full(mask.shape, np.inf, np.float32)
    full[mask] = dist
    return full, coords, pred, idx


def _path(coords, pred, start):
    out = [start]
    while pred[out[-1]] >= 0:
        out.append(int(pred[out[-1]]))
    return coords[out[::-1]]                            # de la fuente al extremo


def _point_along(path, frac):
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(path, axis=0).T))]
    t = frac * d[-1]
    i = int(np.clip(np.searchsorted(d, t), 1, len(path) - 1))
    a = (t - d[i - 1]) / max(1e-6, d[i] - d[i - 1])
    return tuple(path[i - 1] * (1 - a) + path[i] * a)


def _neck_from_widths(m, cx, y0, H) -> float | None:
    """El cuello como primer angostamiento claro de la silueta bajando desde la coronilla."""
    h = m.shape[0]
    widths = np.zeros(h)
    for y in range(y0, min(h, int(y0 + 0.65 * H))):
        run = _central_run(m[y], cx)
        widths[y] = 0 if run is None else run[1] - run[0] + 1
    sw = ndi.gaussian_filter1d(widths, 1.2)
    peak = y0
    for y in range(y0 + 1, int(y0 + 0.5 * H)):
        if sw[y] >= sw[peak]:
            peak = y
        elif sw[peak] > 0.08 * H and sw[y] < 0.78 * sw[peak]:
            low = y
            for z in range(y + 1, int(y0 + 0.55 * H)):
                if sw[z] < sw[low]:
                    low = z
                elif sw[z] > 1.2 * sw[low]:
                    return float(low) if y0 + 0.1 * H <= low <= y0 + 0.5 * H else None
            return None
    return None


def _consensus(values, tol: float) -> float:
    """La altura en la que coinciden más semillas (entre empates, la de más abajo: el mentón está debajo del casco o la frente)."""
    values = sorted(values)
    groups = [[values[0]]]
    for v in values[1:]:
        if v - groups[-1][-1] <= tol:
            groups[-1].append(v)
        else:
            groups.append([v])
    best = max(groups, key=lambda g: (len(g), g[-1]))
    return float(np.median(best))


def _head(m, edt, xc, y0, H, probe, back, fwd_y, nose, shoulder=None):
    """-> (hx, hy, radio, altura del cuello) en la imagen chica, combinando la forma, el mentón visto en la imagen y el angostamiento."""
    h, w = m.shape
    yy, xx = np.mgrid[0:h, 0:w]

    def circle(limit):
        # el círculo inscripto más grande de la parte alta, cerca del eje (no una mano levantada ni un arma)
        upper = m & (yy < limit) & (np.abs(xx - xc) < 0.22 * H)
        score = np.where(upper, edt, 0) * (1.0 - 0.45 * np.clip((yy - y0) / H, 0, 1))
        cy, cx = np.unravel_index(int(np.argmax(score)), m.shape)
        return float(cx), float(cy), max(2.0, float(edt[cy, cx]))

    cx, cy, cr = circle(y0 + 0.55 * H)
    chin = None
    sh = None if shoulder is None else (fwd_y(shoulder) - y0) / H
    if probe is not None:
        def height(c):
            return None if c is None else (fwd_y(c) - y0) / H

        # varias semillas a distintas alturas: con casco o sombrero las de arriba caen en él, y con cabeza chica las de abajo en el cuerpo
        seeds = [back((cx, y0 + k * H)) for k in _CHIN_SEEDS] + [back((cx, cy + 0.25 * cr))]
        by_nose = height(probe(tuple(nose))) if nose is not None else None
        found = [v for v in [height(probe(sd)) for sd in seeds] + [by_nose] if v is not None and 0.08 <= v <= 0.5]
        rel = None
        if sh is not None:                                   # la red ve los hombros: el mentón está por ahí
            low = sh - 0.05
            if nose is not None:
                nh = (fwd_y(nose[1]) - y0) / H
                low = max(low, nh + 0.3 * max(0.0, sh - nh))
            inside = [v for v in found if low <= v <= sh + 0.16]
            if inside:
                rel = _consensus(inside, 0.03)
            elif by_nose is not None and 0.08 <= by_nose <= 0.5:
                rel = by_nose
            else:
                rel = sh - 0.012
        else:                                                # sin red: la nariz si vale, si no la mediana de tres semillas
            if by_nose is not None and 0.12 <= by_nose <= 0.5:
                rel = by_nose
            else:
                three = [height(probe(back((cx, y0 + k * H)))) for k in (0.16, 0.24)] + [height(probe(back((cx, cy + 0.25 * cr))))]
                three = [v for v in three if v is not None and 0.12 <= v <= 0.5]
                rel = float(np.median(three)) if three else None
        if rel is not None:
            chin = y0 + rel * H
    narrow = _neck_from_widths(m, cx, y0, H)
    if narrow is not None and (chin is None or narrow < chin - 0.08 * H) and (sh is None or narrow >= y0 + (sh - 0.05) * H):
        neck_y = narrow                                      # (el angostamiento de un ala de sombrero queda muy arriba de los hombros)
    elif chin is not None:                                   # pelo largo o capucha: el cuello está donde termina la cara
        neck_y = chin + 0.012 * H
    else:
        neck_y = cy + 0.95 * cr
    neck_y = float(np.clip(neck_y, y0 + 0.1 * H, y0 + 0.62 * H))
    hx, hy, hr = circle(neck_y)
    hr = max(hr, 0.35 * (neck_y - y0))
    return hx, hy, hr, neck_y


def geometric(mask: np.ndarray, probe=None, info: dict | None = None, nose=None, shoulder: float | None = None) -> dict:
    """Puntos estimados con la silueta (personaje de frente). `probe` (de chin_probe), `nose` y `shoulder` (altura de los hombros
    según la red) ayudan a encontrar el mentón.
    -> {nombre: (x, y)} en píxeles de `mask`."""
    m, back, fwd_y = _small(np.asarray(mask) > 0.5)
    h, w = m.shape
    ys, xs = np.nonzero(m)
    y0, y1 = int(ys.min()), int(ys.max())
    H = max(8, y1 - y0)
    edt = ndi.distance_transform_edt(m)
    band = (ys > y0 + 0.25 * H) & (ys < y0 + 0.7 * H)
    wgt = edt[ys, xs] ** 3 * (band if band.any() else 1)
    xc = float((xs * wgt).sum() / max(1e-9, wgt.sum()))
    yy, xx = np.mgrid[0:h, 0:w]
    hx, hy, hr, neck_y = _head(m, edt, xc, y0, H, probe, back, fwd_y, nose, shoulder)
    top_cols = m[:int(neck_y), max(0, int(hx - 0.7 * hr)):int(hx + 0.7 * hr) + 1]
    head_top = float(np.nonzero(top_cols.any(1))[0].min()) if top_cols.any() else float(y0)
    # entrepierna: la fila más alta (bajo el cuello) donde el eje queda afuera con pierna a ambos lados
    crotch = None
    xci = int(round(xc))
    for y in range(int(neck_y + 0.18 * (y1 - neck_y)), y1):
        if not m[y, xci]:
            left = m[y, max(0, xci - int(0.22 * H)):xci].any()
            right = m[y, xci + 1:xci + 1 + int(0.22 * H)].any()
            if left and right:
                crotch = y
                break
    default_pelvis = neck_y + 0.47 * (y1 - neck_y)
    # una falda o una túnica tapan la entrepierna: nunca mucho más abajo que la proporción típica
    pelvis_y = default_pelvis if crotch is None or crotch - neck_y > 0.75 * (y1 - neck_y) else float(min(crotch - 0.02 * H, default_pelvis + 0.06 * (y1 - neck_y)))
    pelvis_y = float(max(pelvis_y, neck_y + 0.25 * (y1 - neck_y)))
    torso = (np.abs(xx - xc) < 0.15 * H) & (yy > neck_y) & (yy < pelvis_y)
    tr = float(np.percentile(edt[torso & m], 90)) if (torso & m).any() else 0.08 * H
    j = {"head_top": (float(hx), head_top), "neck": (float(xc * 0.5 + hx * 0.5), neck_y), "pelvis": (xc, pelvis_y)}
    sy = neck_y + 0.14 * (pelvis_y - neck_y)
    run = _central_run(m[int(sy)], xc) or (int(xc - tr), int(xc + tr))
    for side, sgn, edge in (("L", -1, run[0]), ("R", 1, run[1])):
        sx = xc + sgn * min(abs(edge - xc), tr * 1.15) * 0.8
        j[f"shoulder_{side}"] = (float(sx), float(sy))
        j[f"hip_{side}"] = (float(xc + sgn * tr * 0.5), float(pelvis_y))
    # pies: lo más bajo de cada lado
    for side, sgn in (("L", -1), ("R", 1)):
        half = m & ((xx - xc) * sgn > 0) & (yy > pelvis_y)
        if half.any():
            hy_low = int(np.nonzero(half.any(1))[0].max())
            zone = half & (yy > hy_low - 0.07 * H)
            zy, zx = np.nonzero(zone)
            ank = (float(zx.mean()), float(max(pelvis_y + 0.1 * H, zy.mean() - 0.015 * H)))
        else:
            ank = (float(xc + sgn * tr * 0.5), float(y1))
        hip = j[f"hip_{side}"]
        j[f"ankle_{side}"] = ank
        j[f"knee_{side}"] = ((hip[0] + ank[0]) / 2, (hip[1] + ank[1]) / 2)
    # manos: el punto más lejano (por dentro de la silueta) desde cada hombro, sin pasar por la cabeza ni las piernas
    # partes finas y largas (brazos despegados del cuerpo): se pueden recorrer aunque pasen junto a la cabeza
    rad = max(2, int(round(0.055 * H)))
    ry_, rx_ = np.mgrid[-rad:rad + 1, -rad:rad + 1]
    thin = m & ~ndi.binary_opening(m, structure=(rx_ ** 2 + ry_ ** 2) <= rad * rad)
    block = ((xx - hx) ** 2 + (yy - hy) ** 2 < (0.85 * hr) ** 2) & (yy < neck_y) & ~thin
    block |= (yy > pelvis_y + 0.02 * H) & (np.abs(xx - xc) < tr * 1.05)
    try:                                                                  # las piernas enteras (también abiertas) no son brazos
        _d, coords_l, pred_l, idx_l = _geodesic(m, [j["pelvis"] if "pelvis" in j else (xc, pelvis_y)])
        legs = np.zeros(m.shape, np.uint8)
        for side in ("L", "R"):
            ax, ay = (int(round(v)) for v in j[f"ankle_{side}"])
            ay, ax = min(h - 1, max(0, ay)), min(w - 1, max(0, ax))
            if not m[ay, ax]:
                near_pts = np.argwhere(m)
                ay, ax = near_pts[np.argmin((near_pts[:, 0] - ay) ** 2 + (near_pts[:, 1] - ax) ** 2)]
            for x, y in _path(coords_l, pred_l, int(idx_l[ay, ax])):
                if y > pelvis_y + 0.04 * H:
                    legs[y, x] = 1
        if legs.any():
            dist_leg, near_idx = ndi.distance_transform_edt(legs == 0, return_indices=True)
            radius = np.minimum(edt[near_idx[0], near_idx[1]], tr * 0.8) * 1.25 + 1
            block |= (dist_leg <= radius) & (yy > pelvis_y + 0.04 * H)
    except (ValueError, IndexError):
        pass
    core = (np.abs(xx - xc) < tr * 0.75) & (yy > neck_y) & (yy <= pelvis_y + 0.02 * H)
    walk = m & ~block
    # los brazos despegados tienen prioridad sobre las esquinas de polleras o capas
    thin_lbl, n_thin = ndi.label(thin & walk, structure=np.ones((3, 3)))
    for side, sgn in (("L", -1), ("R", 1)):
        sh = j[f"shoulder_{side}"]
        try:
            dist, coords, pred, idx = _geodesic(walk, [sh])
        except ValueError:
            dist = None
        ok = np.zeros_like(m)
        limb, ey, ex = np.zeros_like(m), 0, 0
        if dist is not None:
            ok = walk & np.isfinite(dist) & ((xx - xc) * sgn > tr * 0.2) & ~core & (yy < pelvis_y + 0.16 * H)
        if ok.any():
            limb = np.zeros_like(m)
            for k in range(1, n_thin + 1):
                comp = (thin_lbl == k) & np.isfinite(dist)
                if comp.sum() <= 6 or dist[comp].max() - dist[comp].min() <= 0.11 * H:
                    continue
                cy_, cx_ = np.nonzero(comp)
                first = int(np.argmin(dist[cy_, cx_]))                   # por dónde se une al cuerpo
                # un brazo nace más cerca del hombro que de la cabeza (una coleta, al revés) y no en la cadera (una pierna)
                to_shoulder = np.hypot(cx_[first] - sh[0], cy_[first] - sh[1])
                to_head = np.hypot(cx_[first] - hx, cy_[first] - hy)
                if to_shoulder < 0.24 * H and to_shoulder < 1.15 * to_head and to_head > 0.95 * hr:
                    limb |= comp
            ok &= (yy >= neck_y - 0.02 * H) | limb                       # sobre el cuello solo vale un brazo (no pelo ni sombrero)
            val = np.where(ok, dist + 0.35 * np.abs(xx - xc) + np.where(limb, 0.4 * H, 0), -np.inf)
            ey, ex = np.unravel_index(int(np.argmax(val)), m.shape)
            path = _path(coords, pred, int(idx[ey, ex])).astype(np.float64)
        else:
            path = None
        reach = float(np.hypot(*(path[-1] - path[0])) / H) if path is not None and len(path) > 3 else 0.0
        if info is not None:
            info[f"reach_{side}"] = reach
            info[f"limb_{side}"] = bool(reach > 0.12 and limb[ey, ex])
        if reach > 0.12:
            d = float(np.hypot(*np.diff(path, axis=0).T).sum())
            wrist = _point_along(path, max(0.5, 1 - 0.045 * H / max(d, 1e-6)))
            elbow = _point_along(path, 0.5 * max(0.5, 1 - 0.045 * H / max(d, 1e-6)))
        else:                                           # brazo pegado al cuerpo o tapado: proporciones típicas
            wrist = (sh[0] + sgn * 0.05 * H, min(float(y1), pelvis_y + 0.02 * H))
            elbow = ((sh[0] + wrist[0]) / 2 + sgn * 0.01 * H, (sh[1] + wrist[1]) / 2)
        j[f"wrist_{side}"] = (float(wrist[0]), float(wrist[1]))
        j[f"elbow_{side}"] = (float(elbow[0]), float(elbow[1]))
    return {k: back(v) for k, v in j.items()}


def _movenet_points(rgb, mask, check=None):
    ys, xs = np.nonzero(mask > 0.5)
    box = (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1)
    bg = np.ones_like(rgb) * 0.5                        # sin fondo: MoveNet ve solo al personaje
    soft = np.clip(mask, 0, 1)[..., None]
    pts = models.movenet((rgb * soft + bg * (1 - soft)).astype(np.float32), box, check)
    if pts is None:
        return {}
    out = {}
    for name in ("shoulder", "elbow", "wrist", "hip", "knee", "ankle"):
        a, b = pts[f"{name}_l"], pts[f"{name}_r"]
        left, right = sorted([a, b], key=lambda p: p[0])      # lados de la IMAGEN
        out[f"{name}_L"], out[f"{name}_R"] = left, right
    out["nose"] = pts["nose"]
    out["eye_L"], out["eye_R"] = sorted([pts["eye_l"], pts["eye_r"]], key=lambda p: p[0])
    return out


def chin_probe(rgb: np.ndarray, mask: np.ndarray):
    """-> función(semilla) que da la altura del mentón bajando por la franja de color «cara» desde esa semilla (o None)."""
    m = np.asarray(mask) > 0.5
    ys = np.nonzero(m.any(1))[0]
    H = float(ys.max() - ys.min() + 1)
    lab = color.rgb_to_oklab(rgb)
    return lambda seed: _chin_from(rgb, lab, m, seed, H)


def _chin_from(rgb, lab, m, seed_xy, H) -> float | None:
    sx, sy = int(seed_xy[0]), int(seed_xy[1])
    if not (0 <= sx < m.shape[1] and 0 <= sy < m.shape[0]) or not m[sy, sx]:
        return None
    rad = max(2, int(0.012 * H))
    patch = rgb[max(0, sy - rad):sy + rad + 1, max(0, sx - rad):sx + rad + 1].reshape(-1, 3)
    ref = np.median(color.rgb_to_oklab(patch[None])[0], axis=0)
    close = m & (100 * np.linalg.norm(lab[..., 1:] - ref[1:], axis=-1) < 5.0) & (np.abs(lab[..., 0] - ref[0]) < 0.22)
    close = ndi.binary_opening(close, iterations=max(1, int(0.014 * H)))     # separa la cara de brazos finos que la rozan
    lbl, n = ndi.label(close)
    if not n:
        return None
    if lbl[sy, sx]:
        label = int(lbl[sy, sx])
    else:
        near_lbl = lbl[max(0, sy - 3 * rad):sy + 3 * rad + 1, max(0, sx - 3 * rad):sx + 3 * rad + 1]
        vals = near_lbl[near_lbl > 0]
        if not len(vals):
            return None
        label = int(np.bincount(vals).argmax())
    return _chin_below(ndi.binary_fill_holes(lbl == label), sx, sy, H)


def _chin_below(comp: np.ndarray, sx: int, sy: int, H: float) -> float | None:
    """Bajando por el centro de la cara desde la nariz: el mentón es donde la franja de piel se vuelve angosta (cuello) o se corta."""
    rows = np.nonzero(comp.any(1))[0]
    sy = int(np.clip(sy, rows.min(), rows.max()))
    if not comp[sy, sx]:
        xs = np.nonzero(comp[sy])[0]
        if not len(xs):
            return None
        sx = int(xs[np.argmin(np.abs(xs - sx))])

    def run(y):
        r = comp[y]
        if not r[sx]:
            return None
        left = right = sx
        while left > 0 and r[left - 1]:
            left -= 1
        while right < len(r) - 1 and r[right + 1]:
            right += 1
        return left, right

    seg = run(sy)
    fw = seg[1] - seg[0] + 1
    if not 0.07 * H < fw < 0.5 * H:
        return None
    chin = sy
    lo, hi = max(0, int(sx - 0.6 * fw)), int(sx + 0.6 * fw) + 1
    for y in range(sy + 1, int(rows.max()) + 1):
        # la piel que queda a los costados también cuenta: la boca o la nariz no son el mentón
        if int(comp[y, lo:hi].sum()) < 0.45 * fw:
            break
        chin = y
    return float(chin) if chin - sy < 0.3 * H else None


def _level_torso(joints: dict, source: dict, geo: dict, H: float, near: np.ndarray) -> None:
    """Hombros y caderas quedan casi a la misma altura. Un hombro que se fue lejos (pelo largo, capas, un arma que la red toma por
    hombro) se reemplaza por el otro reflejado respecto del cuello. Si las caderas y la pelvis no coinciden, ni la red ni la forma
    aciertan solas: se usa la altura intermedia."""
    cx = joints["neck"][0]
    left, right = joints["shoulder_L"], joints["shoulder_R"]
    if abs(left[1] - right[1]) > 0.07 * H:
        # el equivocado es el que está más lejos de lo que marca la forma
        off = {s: abs(joints[f"shoulder_{s}"][1] - geo[f"shoulder_{s}"][1]) for s in "LR"}
        bad, good = ("L", "R") if off["L"] > off["R"] else ("R", "L")
        g = joints[f"shoulder_{good}"]
        x, y = 2 * cx - g[0], g[1]
        xi, yi = int(np.clip(x, 0, near.shape[1] - 1)), int(np.clip(y, 0, near.shape[0] - 1))
        if not near[yi, xi]:
            x = geo[f"shoulder_{bad}"][0]
        joints[f"shoulder_{bad}"] = [round(float(x), 2), round(float(y), 2)]
        source[f"shoulder_{bad}"] = "reflejo"
    ys = [joints["hip_L"][1], joints["hip_R"][1], joints["pelvis"][1]]
    if max(ys) - min(ys) > 0.08 * H:
        y = round(float((ys[0] + ys[1]) / 4 + ys[2] / 2), 2)
        for k in ("pelvis", "hip_L", "hip_R"):
            joints[k] = [joints[k][0], y]
            source[k] = "ambos"


def _hanging_elbows(joints: dict, source: dict, H: float, near: np.ndarray):
    """Un brazo que cuelga pegado a una armadura o a una capa: por la silueta, el codo se mete hacia el torso y después las piezas se
    reparten mal. Si ese codo viene solo de la forma y queda claramente adentro de la línea hombro–muñeca, se pone sobre esa línea."""
    for side, sgn in (("L", -1), ("R", 1)):
        s, e, w = (joints[f"{k}_{side}"] for k in ("shoulder", "elbow", "wrist"))
        if source[f"elbow_{side}"] != "forma" or w[1] - e[1] < 0.08 * H or w[1] <= s[1]:
            continue                                        # la red lo vio, o el brazo no cuelga (saluda, se cruza, apunta)
        x_line = s[0] + (w[0] - s[0]) * (e[1] - s[1]) / (w[1] - s[1])
        if (x_line - e[0]) * sgn <= 0.035 * H:
            continue
        x, y = (s[0] + w[0]) / 2 + sgn * 0.01 * H, (s[1] + w[1]) / 2
        if near[int(np.clip(y, 0, near.shape[0] - 1)), int(np.clip(x, 0, near.shape[1] - 1))]:
            joints[f"elbow_{side}"] = [round(float(x), 2), round(float(y), 2)]


def detect(rgb: np.ndarray, mask: np.ndarray, *, check=None) -> dict:
    """-> {"joints": {nombre: [x, y]}, "source": {nombre: "forma"|"red"|"ambos"|"reflejo"}, "face": {...}, "confidence": 0..1, "net": 0..1|None}."""
    mv = _movenet_points(rgb, mask, check)
    nose = mv.get("nose")
    info: dict = {}
    shoulders = [mv[n] for n in ("shoulder_L", "shoulder_R") if n in mv]
    shoulder = float(np.mean([p[1] for p in shoulders])) if shoulders and min(p[2] for p in shoulders) >= 0.25 else None
    geo = geometric(mask, chin_probe(rgb, mask), info, (nose[0], nose[1]) if nose and nose[2] > 0.2 else None, shoulder)
    ys, _xs = np.nonzero(mask > 0.5)
    H = float(ys.max() - ys.min() + 1)
    near = ndi.binary_dilation(mask > 0.5, iterations=max(1, int(0.02 * H)))
    joints, source, agree = {}, {}, []
    for name in JOINTS:
        g = geo[name]
        p, src = g, "forma"
        if name in mv:
            x, y, conf = mv[name]
            xi, yi = int(np.clip(x, 0, mask.shape[1] - 1)), int(np.clip(y, 0, mask.shape[0] - 1))
            d = float(np.hypot(x - g[0], y - g[1])) / H
            arm = name.startswith(("elbow", "wrist"))
            clear_arm = arm and info.get(f"limb_{name[-1]}", False) and conf < 0.6           # brazo bien separado: manda la forma
            if conf >= 0.3 and near[yi, xi] and not (clear_arm and d >= 0.09):
                if d < 0.09:
                    w = 0.35 + 0.5 * conf
                    p, src = (g[0] * (1 - w) + x * w, g[1] * (1 - w) + y * w), "ambos"
                elif conf >= (0.4 if arm else 0.6):
                    p, src = (x, y), "red"
            agree.append(max(0.0, 1 - d / 0.15))
        joints[name] = [round(float(p[0]), 2), round(float(p[1]), 2)]
        source[name] = src
    _level_torso(joints, source, geo, H, near)
    _hanging_elbows(joints, source, H, near)
    face = {}
    for k in ("eye_L", "eye_R", "nose"):
        if k in mv and mv[k][2] >= 0.3:
            face[k] = [round(float(mv[k][0]), 2), round(float(mv[k][1]), 2)]
    scores = sorted((v[2] for v in mv.values()), reverse=True)[:8]
    return {"joints": joints, "source": source, "face": face, "confidence": round(float(np.mean(agree)) if agree else 0.4, 3),
            "net": round(float(np.mean(scores)), 3) if scores else None}         # cuánto «cuerpo» ve la red (None: sin red)


def body_height(joints: dict) -> float:
    ys = [p[1] for p in joints.values()]
    return float(max(ys) - min(ys)) or 1.0
