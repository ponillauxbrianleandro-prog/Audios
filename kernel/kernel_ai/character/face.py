"""Ojos y boca dentro de la cabeza, y expresiones dibujadas con pinceladas sobre ellos (cambios simples: ojos, cejas y boca)."""
from __future__ import annotations

import math

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

from ..artistic import brush as B
from ..vision import color


def detect(puppet) -> dict:
    """-> {"eye_L": {"c": [x,y], "rx", "ry"}, "eye_R": …, "mouth": …, "skin": [r,g,b], "ink": [r,g,b]} en píxeles del recorte de la cabeza."""
    head = puppet.part("head")
    if head is None:
        return {}
    rgb, a = head.arrays()
    ox, oy = head.origin
    J = puppet.joints
    top, neck = J["head_top"], J["neck"]
    hh = max(8.0, math.dist(top, neck))
    cx, cy = (top[0] + neck[0]) / 2 - ox, (top[1] + neck[1]) / 2 - oy
    h, w = a.shape
    yy, xx = np.mgrid[0:h, 0:w]
    face_zone = (((xx - cx) / (0.55 * hh)) ** 2 + ((yy - (cy + 0.1 * hh)) / (0.45 * hh)) ** 2 < 1) & (a > 0.9)
    if face_zone.sum() < 50:
        return {}
    lab = color.rgb_to_oklab(rgb)
    # piel: el color más común del centro de la cara (mediana robusta)
    central = face_zone & (((xx - cx) / (0.3 * hh)) ** 2 + ((yy - (cy + 0.15 * hh)) / (0.25 * hh)) ** 2 < 1)
    skin_lab = np.median(lab[central if central.sum() > 20 else face_zone], axis=0)
    diff = 100 * np.linalg.norm(lab - skin_lab, axis=-1)
    # rasgos = manchas oscuras respecto de SU alrededor (el sombreado suave de la cara no cuenta)
    size = max(5, int(hh * 0.2)) | 1
    blackhat = ndi.grey_closing(lab[..., 0], size=size) - lab[..., 0]
    dark = (a > 0.9) & (blackhat > 0.11) & (diff > 10) & (lab[..., 0] < skin_lab[0] - 0.08)
    dark = ndi.binary_fill_holes(ndi.binary_closing(dark, iterations=1)) & (a > 0.9)
    lbl, n = ndi.label(dark, structure=np.ones((3, 3)))
    # el pelo y los contornos salen de la zona de la cara: solo valen las manchas que quedan enteras adentro
    outside = set(np.unique(lbl[~face_zone & (lbl > 0)]).tolist())
    cands = []
    head_area = math.pi * (hh / 2) ** 2
    for i in range(1, n + 1):
        if i in outside:
            continue
        ys, xs = np.nonzero(lbl == i)
        area = len(ys)
        if not (0.0012 * head_area <= area <= 0.09 * head_area):
            continue
        # no tocar el borde de la zona (pelo)
        if np.abs((ys.mean() - cy) / hh) > 0.45 or np.abs((xs.mean() - cx) / hh) > 0.45:
            continue
        cands.append({"c": (float(xs.mean()), float(ys.mean())), "rx": float(max(1.5, (xs.max() - xs.min() + 1) / 2)),
                      "ry": float(max(1.5, (ys.max() - ys.min() + 1) / 2)), "area": area, "label": i})
    best, best_score = None, 0.0
    for i, p in enumerate(cands):
        for q in cands[i + 1:]:
            l, r = sorted([p, q], key=lambda v: v["c"][0])
            dx = r["c"][0] - l["c"][0]
            dy = abs(r["c"][1] - l["c"][1])
            mid = (l["c"][0] + r["c"][0]) / 2
            if not (0.18 * hh < dx < 0.7 * hh and dy < 0.1 * hh and abs(mid - cx) < 0.16 * hh):
                continue
            score = min(l["area"], r["area"]) / max(l["area"], r["area"]) * (1 - abs(mid - cx) / (0.2 * hh)) * math.sqrt(min(l["area"], r["area"]))
            if score > best_score:
                best, best_score = (l, r), score
    face = {"skin": [float(v) for v in color.oklab_to_rgb(skin_lab)]}
    if best is None:
        return face
    l, r = best
    ink = rgb[(lbl == l["label"]) | (lbl == r["label"])]
    lum = color.rgb_to_oklab(ink[None])[0][:, 0]
    face["ink"] = [float(v) for v in np.median(ink[lum <= np.percentile(lum, 40)], axis=0)]
    face["eye_L"] = {"c": list(l["c"]), "rx": l["rx"], "ry": l["ry"]}
    face["eye_R"] = {"c": list(r["c"]), "rx": r["rx"], "ry": r["ry"]}
    eye_y = (l["c"][1] + r["c"][1]) / 2
    mouths = [p for p in cands if p is not l and p is not r and p["c"][1] > eye_y + 0.12 * hh and abs(p["c"][0] - cx) < 0.2 * hh]
    if mouths:
        m = min(mouths, key=lambda p: abs(p["c"][0] - (l["c"][0] + r["c"][0]) / 2))
        face["mouth"] = {"c": list(m["c"]), "rx": m["rx"], "ry": m["ry"]}
    return face


def _erase(rgb, a, center, rx, ry, skin_hint):
    """Tapa un rasgo continuando el sombreado de la piel de alrededor."""
    h, w = a.shape
    yy, xx = np.mgrid[0:h, 0:w]
    inner = ((xx - center[0]) / (rx * 1.28 + 1.5)) ** 2 + ((yy - center[1]) / (ry * 1.22 + 1.5)) ** 2 <= 1
    ring = (((xx - center[0]) / (rx * 1.9 + 3)) ** 2 + ((yy - center[1]) / (ry * 1.7 + 3)) ** 2 <= 1) & ~inner & (a > 0.9)
    if not ring.any():
        return rgb
    lum = color.rgb_to_oklab(rgb)[..., 0]
    size = max(5, int(2.4 * max(rx, ry))) | 1
    other = (ndi.grey_closing(lum, size=size) - lum) > 0.1          # cejas, pelo fino: no sirven de referencia
    src = ring & ~ndi.binary_dilation(other, iterations=1)
    if src.sum() < 12:
        src = ring
    k = np.clip(ndi.gaussian_filter(inner.astype(np.float32), 0.8), 0, 1)[..., None]
    return rgb * (1 - k) + _harmonic(rgb, inner, src) * k


def _harmonic(rgb, hole, known, iterations=400):
    """Rellena `hole` continuando suavemente el sombreado de los píxeles `known` que lo rodean (interpolación armónica)."""
    ys, xs = np.nonzero(hole)
    y0, y1, x0, x1 = max(1, ys.min() - 3), min(rgb.shape[0] - 1, ys.max() + 4), max(1, xs.min() - 3), min(rgb.shape[1] - 1, xs.max() + 4)
    sub = rgb[y0 - 1:y1 + 1, x0 - 1:x1 + 1].copy()
    h = hole[y0 - 1:y1 + 1, x0 - 1:x1 + 1]
    kn = known[y0 - 1:y1 + 1, x0 - 1:x1 + 1]
    _d, idx = ndi.distance_transform_edt(~kn, return_indices=True)
    fill = h | ~kn                                     # lo que no es piel conocida no contamina el relleno
    sub[fill] = sub[idx[0], idx[1]][fill]
    for _ in range(iterations):
        avg = (np.roll(sub, 1, 0) + np.roll(sub, -1, 0) + np.roll(sub, 1, 1) + np.roll(sub, -1, 1)) / 4
        sub[fill] = avg[fill]
    out = rgb.copy()
    out[y0:y1, x0:x1][hole[y0:y1, x0:x1]] = sub[1:-1, 1:-1][hole[y0:y1, x0:x1]]
    return out


def _arc(cv, c, half_w, bend, width, col, seed=0):
    """Arco (bend > 0 curva hacia abajo en el centro: sonrisa)."""
    p0 = (c[0] - half_w, c[1] - bend * 0.35)
    p1 = (c[0], c[1] + bend)
    p2 = (c[0] + half_w, c[1] - bend * 0.35)
    cv.paint(B.Stroke(pts=[p0, p1, p2], w0=width, w1=width, color=col, alpha=1.0, brush="ink_pen", seed=seed))


def expression(head_rgba: Image.Image, face: dict, expr: str) -> Image.Image:
    """Devuelve la textura de la cabeza con la expresión pedida (sin tocar nada si no se detectaron los ojos)."""
    if expr in ("neutral", None) or "eye_L" not in face:
        return head_rgba
    arr = np.asarray(head_rgba, np.float32) / 255.0
    rgb, a = arr[..., :3].copy(), arr[..., 3]
    skin = face.get("skin", [0.9, 0.75, 0.6])
    ink = tuple(face.get("ink", [0.12, 0.08, 0.1]))
    L, R, m = face["eye_L"], face["eye_R"], face.get("mouth")
    rx = (L["rx"] + R["rx"]) / 2
    ry = (L["ry"] + R["ry"]) / 2
    dist = R["c"][0] - L["c"][0]
    mouth_c = m["c"] if m else [(L["c"][0] + R["c"][0]) / 2, (L["c"][1] + R["c"][1]) / 2 + dist * 0.75]
    mouth_w = max(m["rx"] if m else dist * 0.25, dist * 0.18)
    lw = max(1.4, ry * 0.42)
    close_eyes = expr in ("cerrados", "feliz")
    change_mouth = expr in ("feliz", "sorprendido", "enojado", "triste", "gritando", "pensativo")
    if close_eyes:
        for e in (L, R):
            rgb = _erase(rgb, a, e["c"], e["rx"], e["ry"], skin)
    if change_mouth and m:
        rgb = _erase(rgb, a, m["c"], m["rx"], m["ry"], skin)
    if expr == "sorprendido":
        base = rgb.copy()
        for e in (L, R):                                    # ojos más grandes: se amplía el propio ojo
            x, y = e["c"]
            pw, ph = int(e["rx"] * 1.6 + 3), int(e["ry"] * 1.6 + 3)
            x0, y0, x1, y1 = max(0, int(x) - pw), max(0, int(y) - ph), min(rgb.shape[1], int(x) + pw), min(rgb.shape[0], int(y) + ph)
            patch = Image.fromarray((base[y0:y1, x0:x1] * 255).astype(np.uint8))
            big = patch.resize((int(patch.width * 1.22), int(patch.height * 1.22)), Image.BICUBIC)
            bx, by = (big.width - patch.width) // 2, (big.height - patch.height) // 2
            big = np.asarray(big.crop((bx, by, bx + patch.width, by + patch.height)), np.float32) / 255
            yy, xx = np.mgrid[y0:y1, x0:x1]
            k = np.clip(1.6 - np.hypot((xx - x) / (e["rx"] * 1.5 + 1), (yy - y) / (e["ry"] * 1.4 + 1)) * 1.6 + 0.0, 0, 1)[..., None]
            rgb[y0:y1, x0:x1] = rgb[y0:y1, x0:x1] * (1 - k) + big * k
    cv = B.Canvas(rgb.shape[1], rgb.shape[0])
    cv.img = rgb.astype(np.float32)
    cv.clip = (a > 0.5).astype(np.float32)
    if expr == "feliz":
        for i, e in enumerate((L, R)):
            _arc(cv, (e["c"][0], e["c"][1]), e["rx"] * 1.25, -e["ry"] * 0.8, lw, ink, i)
        _arc(cv, mouth_c, mouth_w * 1.25, mouth_w * 0.6, lw, ink, 3)
    elif expr == "cerrados":
        for i, e in enumerate((L, R)):
            _arc(cv, (e["c"][0], e["c"][1] + e["ry"] * 0.2), e["rx"] * 1.2, e["ry"] * 0.35, lw * 0.9, ink, i)
    if expr in ("enojado", "triste", "decidido", "pensativo", "gritando", "sorprendido"):
        tilt = {"enojado": 0.9, "decidido": 0.45, "gritando": 0.75, "triste": -0.8, "pensativo": 0.0, "sorprendido": -0.2}[expr]
        lift = {"sorprendido": 1.0, "pensativo": 0.6}.get(expr, 0.0)
        for i, (e, side) in enumerate(((L, -1), (R, 1))):
            y = e["c"][1] - ry * 1.55 - (ry * lift if expr != "pensativo" or side > 0 else 0)
            inner = (e["c"][0] - side * rx * 1.1, y + tilt * ry * 0.45)
            outer = (e["c"][0] + side * rx * 1.25, y - tilt * ry * 0.45)
            mid = ((inner[0] + outer[0]) / 2, (inner[1] + outer[1]) / 2 - ry * 0.2)
            cv.paint(B.Stroke(pts=[inner, mid, outer], w0=lw * 1.15, w1=lw * 0.8, color=ink, alpha=1.0, brush="ink_pen", seed=10 + i))
    if expr == "sorprendido":
        _ellipse_mouth(cv, mouth_c, mouth_w * 0.55, mouth_w * 0.65, ink)
    elif expr == "gritando":
        _ellipse_mouth(cv, (mouth_c[0], mouth_c[1] + mouth_w * 0.2), mouth_w * 0.95, mouth_w * 0.75, ink, tongue=True)
    elif expr == "enojado":
        _arc(cv, mouth_c, mouth_w * 0.9, -mouth_w * 0.35, lw, ink, 5)
    elif expr == "triste":
        _arc(cv, (mouth_c[0], mouth_c[1] + mouth_w * 0.2), mouth_w * 0.8, -mouth_w * 0.55, lw, ink, 6)
    elif expr == "pensativo":
        cv.paint(B.Stroke(pts=[(mouth_c[0] - mouth_w * 0.3, mouth_c[1]), (mouth_c[0] + mouth_w * 0.6, mouth_c[1] - mouth_w * 0.12)],
                          w0=lw, w1=lw, color=ink, alpha=1.0, brush="ink_pen", seed=7))
    out = np.dstack([np.clip(cv.img, 0, 1), a])
    return Image.fromarray((out * 255 + 0.5).astype(np.uint8), "RGBA")


def _ellipse_mouth(cv, c, rx, ry, ink, tongue=False):
    for k in np.linspace(0, 1, max(3, int(ry))):
        y = c[1] - ry + 2 * ry * k
        half = rx * math.sqrt(max(0.0, 1 - ((y - c[1]) / (ry + 1e-6)) ** 2))
        if half < 0.5:
            continue
        col = ink if not (tongue and y > c[1] + ry * 0.35) else (0.82, 0.36, 0.36)
        cv.paint(B.Stroke(pts=[(c[0] - half, y), (c[0] + half, y)], w0=max(1.5, 2 * ry / max(3, int(ry)) + 0.8),
                          w1=max(1.5, 2 * ry / max(3, int(ry)) + 0.8), color=tuple(col), alpha=1.0, brush="round_hard", seed=int(k * 100)))
