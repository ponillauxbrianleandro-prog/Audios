"""Ajuste: MIDE un personaje en una imagen y escribe su ficha de diseño (colores por pieza, prendas, equipo, proporciones, hacia dónde mira).

Es el ÚNICO módulo que mira píxeles del usuario para armar un personaje: devuelve una ficha de datos (`mannequin.card`, ≤ 8 KB, sin imágenes). Lo que se
dibuja después sale de esa ficha, nunca de la imagen. Cada campo trae su evidencia («medido» o «inferido» por reglas de vestuario) y su confianza, para
mostrarlo en la interfaz y poder corregirlo."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy import ndimage as ndi

from ..vision import color, palette as PAL
from . import parsing
from .mannequin import card as C

F = np.float32
P = parsing.PART_NAMES


@dataclass
class Fit:
    card: dict
    evidence: dict = field(default_factory=dict)       # campo -> {"fuente": "medido"|"inferido", "conf": 0..1, "texto": str}
    notes: list = field(default_factory=list)
    yaw: float = 0.0                                    # hacia dónde mira en la imagen (grados; 0 = de frente, negativo = mira a la izquierda)
    facing: str = "front"
    measures: dict = field(default_factory=dict)


# ------------------------------------------------------------------------------------------------------------------ color
def _hex(c) -> str:
    return color.rgb_to_hex(np.clip(np.asarray(c, np.float32), 0, 1))


def lch_of(rgb_px):
    return color.to_oklch(color.rgb_to_oklab(np.asarray(rgb_px, np.float32)))


def skin_like(rgb_px) -> np.ndarray:
    """¿Color de piel? (matiz durazno/marrón, croma medio-bajo, no muy oscuro). Es solo una pista para elegir el color de piel del personaje: después
    se reconoce la piel contra ESE color (el pelo rubio y la piel clara se parecen demasiado por matiz)."""
    L, Cc, h = np.moveaxis(lch_of(rgb_px), -1, 0)
    return (h > 28) & (h < 90) & (Cc > 0.03) & (Cc < 0.12) & (L > 0.35)


def clusters(rgb_px, k=3, seed=0):
    """-> lista [(parte del total, color sRGB medio, centroide OKLab)] de mayor a menor."""
    px = np.asarray(rgb_px, np.float32).reshape(-1, 3)
    if len(px) == 0:
        return []
    lab = color.rgb_to_oklab(px)
    if len(lab) > 6000:
        lab = lab[np.random.default_rng(seed).choice(len(lab), 6000, replace=False)]
    cent, lbl, _ = PAL.kmeans(lab, min(k, max(1, len(lab) // 8)), seed=seed)
    cnt = np.bincount(lbl, minlength=len(cent)).astype(np.float32)
    out = []
    for i in np.argsort(-cnt):
        if cnt[i] > 0:
            out.append((float(cnt[i] / cnt.sum()), color.oklab_to_rgb(cent[i]).astype(np.float32), cent[i]))
    return out


def dominant_color(rgb_px, k=3, prefer_light=False, min_share=0.12):
    """Color base de una pieza. Con `prefer_light`, el grupo más claro entre los que pesan al menos `min_share` (el tono iluminado de la pieza =
    su albedo; la sombra y el contorno los vuelve a poner el maniquí); si no, el grupo más grande."""
    cl = clusters(rgb_px, k)
    if not cl:
        return None, 0.0
    best = cl[0]
    if prefer_light:
        cand = [c for c in cl if c[0] >= min_share]
        best = max(cand, key=lambda c: c[2][0]) if cand else cl[0]
    return best[1], best[0]


def de(a, b) -> float:
    return float(color.delta_e(color.rgb_to_oklab(np.asarray(a, np.float32)), color.rgb_to_oklab(np.asarray(b, np.float32))))


def interior_mask(rgb: np.ndarray, tol: float = 7.0) -> np.ndarray:
    """Píxeles «de adentro»: ninguno de sus 8 vecinos cambia de color más que `tol` (ΔE×100). Sin contornos finos ni bordes entre piezas:
    sirve para medir el color BASE de una pieza (en pixel art el contorno oscuro pesaría más que el color de la prenda)."""
    lab = color.rgb_to_oklab(rgb) * 100
    h, w = lab.shape[:2]
    pad = np.pad(lab, ((1, 1), (1, 1), (0, 0)), mode="edge")
    worst = np.zeros((h, w), np.float32)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            if dy or dx:
                nb = pad[1 + dy:1 + dy + h, 1 + dx:1 + dx + w]
                worst = np.maximum(worst, np.linalg.norm(nb - lab, axis=-1))
    return worst < tol


def _px(rgb, interior, region, min_n=40):
    """Píxeles de una región, solo los «de adentro» si alcanzan."""
    inner = region & interior
    return rgb[inner] if inner.sum() >= min_n else rgb[region]


def same_material(rgb_px, ref, tol_ab=8.0, tol_L=0.30):
    """¿Es de la misma tela? Mismo matiz y croma (plano a-b de OKLab ×100) aunque la sombra cambie el brillo."""
    if len(rgb_px) == 0:
        return np.zeros(0, bool)
    lab = color.rgb_to_oklab(np.asarray(rgb_px, np.float32))
    r = color.rgb_to_oklab(np.asarray(ref, np.float32))
    return (100 * np.linalg.norm(lab[:, 1:] - r[1:], axis=-1) < tol_ab) & (np.abs(lab[:, 0] - r[0]) < tol_L)


def near_color(rgb_px, ref, tol=9.0):
    if len(rgb_px) == 0:
        return np.zeros(0, bool)
    lab = color.rgb_to_oklab(np.asarray(rgb_px, np.float32))
    return 100 * np.linalg.norm(lab - color.rgb_to_oklab(np.asarray(ref, np.float32)), axis=-1) < tol


# ------------------------------------------------------------------------------------------------------------------ ayudas de forma
def _region(parts, name):
    return parts == P.index(name)


def _erode(m, it=1):
    e = ndi.binary_erosion(m, iterations=it)
    return e if e.sum() >= 0.5 * m.sum() else m


def _bbox(m):
    ys, xs = np.nonzero(m)
    if not len(ys):
        return None
    return int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())


def _row_width(mask, y, x0=None, x1=None):
    r = mask[int(np.clip(y, 0, mask.shape[0] - 1))]
    if x0 is not None:
        r = r[int(x0):int(x1)]
    xs = np.nonzero(r)[0]
    return float(xs.max() - xs.min() + 1) if len(xs) else 0.0


# ------------------------------------------------------------------------------------------------------------------ cabeza
def find_glow(rgb, head, mask):
    """Ojos que brillan: manchas chicas muy saturadas (rojo/amarillo/cian) y claras dentro de la cabeza. -> dict o None."""
    ys, xs = np.nonzero(head)
    if len(ys) < 30:
        return None
    px = rgb[ys, xs]
    L, Cc, h = np.moveaxis(lch_of(px), -1, 0)
    hot = (Cc > 0.17) & ((h < 35) | (h > 330) | ((h > 80) & (h < 115))) & (L > 0.5)
    hot_m = np.zeros_like(mask)
    hot_m[ys[hot], xs[hot]] = True
    lbl, n = ndi.label(hot_m)
    blobs = []
    for i in range(1, n + 1):
        a = float((lbl == i).sum())
        if 2 <= a <= 0.05 * head.sum():
            cy, cx = ndi.center_of_mass(lbl == i)
            blobs.append((float(cx), float(cy), a, i))
    if not blobs:
        return None
    return {"color": np.mean([rgb[lbl == b[3]].mean(0) for b in blobs], 0), "blobs": blobs, "mask": hot_m}


def analyze_head(rgb, mask, parts, J, H, ev, interior=None, skin_ref=None, det_face=None):
    """Piel, pelo, sombrero/casco, máscara de gas y ojos brillantes a partir de lo que se ve en la cabeza.
    `skin_ref`: piel medida en brazos y manos (la cara se reconoce contra ese color; el pelo rubio y la piel clara se parecen demasiado por matiz).
    `det_face`: ojos y nariz que vio la red de poses: con ellos se sabe dónde termina la coronilla (por posición, no solo por color) y dónde está el mentón."""
    head = _region(parts, "head") & mask
    interior = interior if interior is not None else np.ones_like(mask)
    out = {"skin": None, "hair": None, "hat": None, "mask": None, "glow": None, "face_center": None, "hat_brim_ratio": 1.0}
    if head.sum() < 30:
        return out
    px = rgb[head]
    sk = near_color(px, skin_ref, 9.0) if skin_ref is not None else skin_like(px)
    ys, xs = np.nonzero(head)
    y0, y1 = ys.min(), ys.max()
    hh = max(1, y1 - y0 + 1)
    # coronilla y mentón por POSICIÓN: el pelo rubio y la piel clara tienen el mismo matiz, y la región «cabeza» baja hasta el cuello y el cuello de la camisa
    eye_y = None
    if det_face:
        e = [float(det_face[k][1]) for k in ("eye_L", "eye_R") if k in det_face]
        eye_y = float(np.mean(e)) if e else (float(det_face["nose"][1]) - 0.05 * H if "nose" in det_face else None)
    if eye_y is not None and not (y0 + 0.10 * hh < eye_y < y0 + 0.80 * hh):
        eye_y = None
    crown_y = y0 + 0.5 * (eye_y - y0) if eye_y is not None else y0 + 0.30 * hh
    chin_y = min(y0 + 0.82 * hh, eye_y + 1.05 * (eye_y - y0)) if eye_y is not None else y0 + 0.80 * hh
    out["crown_y"], out["chin_y"] = float(crown_y), float(chin_y)
    cr = (ys < crown_y) & (~sk) & (interior[ys, xs] if interior is not None else True)
    if cr.sum() >= 40:                                                  # la coronilla solo tiene pelo o sombrero: de ahí sale el color base (plano) y el iluminado (render/foto)
        lab = color.rgb_to_oklab(px[cr])
        order = np.argsort(lab[:, 0])
        n_c = len(order)
        pick = lambda q: np.median(lab[order[max(0, int(q * n_c) - n_c // 8): min(n_c, int(q * n_c) + n_c // 8 + 1)]], axis=0)  # noqa: E731
        out["crown"] = {"flat": color.oklab_to_rgb(pick(0.5)), "lit": color.oklab_to_rgb(pick(0.92)), "dark": color.oklab_to_rgb(pick(0.2)), "n": int(n_c)}
        # ¿hay pelo por debajo del mentón? (largo): píxeles de la cabeza, bajo el mentón, con el color de la coronilla
        cx0, cx1 = float(xs[cr].min()), float(xs[cr].max())
        pad = 0.15 * (cx1 - cx0 + 1)
        under = (ys > chin_y) & ~sk & (xs >= cx0 - pad) & (xs <= cx1 + pad)                # solo bajo la cabeza (no manos ni armas que entran en la región)
        if under.sum() >= 20:
            ref_lab = pick(0.5)
            lab_u = color.rgb_to_oklab(px[under])
            d_lab = np.sqrt(((lab_u - ref_lab) ** 2).sum(1)) * 100.0
            c_ref, h_ref = float(np.hypot(ref_lab[1], ref_lab[2])), float(np.degrees(np.arctan2(ref_lab[2], ref_lab[1])))
            c_u, h_u = np.hypot(lab_u[:, 1], lab_u[:, 2]), np.degrees(np.arctan2(lab_u[:, 2], lab_u[:, 1]))
            dh = np.abs((h_u - h_ref + 180.0) % 360.0 - 180.0)
            same = (d_lab < 9.0) & ((dh < 16.0) | (c_ref < 0.02)) & (c_u > 0.5 * c_ref)         # mismo color, mismo matiz y no más apagado (una chaqueta oscura no es pelo)
            out["hair_below"] = (float(same.mean()), int(under.sum()))
    # óvalo de la cara por geometría (ojos que vio la red): lo de adentro es cara aunque esté en sombra; el pelo es lo de afuera
    face_oval = None
    if det_face and "eye_L" in det_face and "eye_R" in det_face and eye_y is not None:
        (lx, ly), (rx, ry) = det_face["eye_L"], det_face["eye_R"]
        d = float(np.hypot(rx - lx, ry - ly))
        if 0.12 * hh <= d <= 0.62 * hh:
            ccx, ccy = 0.5 * (lx + rx), 0.5 * (ly + ry) + 0.28 * d
            face_oval = ((xs - ccx) / (1.30 * d)) ** 2 + ((ys - ccy) / (1.60 * d)) ** 2 <= 1.0
            out["face_oval"] = (float(ccx), float(ccy), float(1.30 * d), float(1.60 * d))
    below = ys >= crown_y
    sk = sk & below                                        # sobre la frente solo hay pelo o sombrero (una cabeza pelada queda con el color de la piel: se ve calva igual)
    skin_share = float(sk[below].mean()) if below.any() else 0.0
    skin_col = None
    if sk.sum() >= 8:
        skin_col = skin_ref if skin_ref is not None else dominant_color(px[sk & interior[head]] if (sk & interior[head]).sum() >= 8 else px[sk], 2, prefer_light=True)[0]
        sm = np.zeros_like(mask)
        face_px = sk & (ys <= chin_y)                       # la cara: sin el cuello ni el pecho
        if face_px.sum() < 8:
            face_px = sk
        sm[ys[face_px], xs[face_px]] = True
        fy, fx = ndi.center_of_mass(sm)
        out["face_center"] = (float(fx), float(fy))
        out["skin_bbox"] = _bbox(sm)
    elif skin_ref is not None:
        skin_col = skin_ref
    out["skin"], out["skin_share"] = skin_col, skin_share
    glow = find_glow(rgb, head, mask)
    hot_m = glow["mask"] if glow else np.zeros_like(mask)
    if glow is not None and skin_share < 0.18:
        out["glow"] = {"color": glow["color"], "blobs": glow["blobs"]}
    # lo que no es piel: grupos por color y por altura
    nonskin = np.zeros_like(mask)
    keep = ~sk & (ys <= chin_y)                             # lo que está bajo el mentón (cuello, cuello de la camisa, hombros) no es pelo ni sombrero
    if face_oval is not None:
        keep &= ~(face_oval & below)                        # la cara (aunque esté a oscuras) no es pelo; la frente sobre la coronilla sí puede serlo
    nonskin[ys[keep], xs[keep]] = True
    if out["glow"]:
        nonskin &= ~ndi.binary_dilation(hot_m, iterations=1)
    if nonskin.sum() < 20:
        return out
    inner_ns = nonskin & interior
    use = inner_ns if inner_ns.sum() >= 40 else nonskin
    cl = clusters(rgb[use], 4)
    ny, nx = np.nonzero(use)
    lab_all = color.rgb_to_oklab(rgb[use])
    assign = np.stack([((lab_all - c[2]) ** 2).sum(1) for c in cl], 1).argmin(1)
    info = []
    for i, (share, col, cen) in enumerate(cl):
        sel = assign == i
        if sel.sum() < 6:
            continue
        cy = (ny[sel].mean() - y0) / hh
        cx = nx[sel].mean()
        top = (ny[sel].min() - y0) / hh
        wd = float(nx[sel].max() - nx[sel].min() + 1)
        Lc, Ccc, hc = color.to_oklch(cen)
        info.append({"i": i, "share": share, "color": col, "cy": float(cy), "top": float(top), "w": wd, "L": float(Lc), "C": float(Ccc), "h": float(hc), "n": int(sel.sum())})
    out["clusters"] = info
    if not info:
        return out
    hair_like = lambda c: 0.15 < c["L"] < 0.92 and 0.02 < c["C"] < 0.16 and 20 < c["h"] < 112  # noqa: E731
    topc = min(info, key=lambda c: c["top"] + 0.5 * c["cy"])
    head_len = float(np.linalg.norm(np.asarray(J["head_top"], float) - np.asarray(J["neck"], float)))
    face_w = 0.72 * head_len                                  # ancho esperado de una cabeza (sin sombrero) con esa altura
    head_w = float(xs.max() - xs.min() + 1)
    others = [c for c in info if c["i"] != topc["i"]]
    top_rows = [int(np.ptp(np.nonzero(head[r])[0]) + 1) for r in range(int(y0), int(y0 + 0.40 * hh)) if head[r].any()]
    out["hat_brim_ratio"] = (max(top_rows) if top_rows else topc["w"]) / max(1.0, face_w)
    # sombrero: lo más alto no es de color de pelo, o hay otro grupo de pelo debajo, o es mucho más ancho que la cara
    wide = out["hat_brim_ratio"] >= 1.4 and topc["cy"] < 0.45
    def same_family(a, b):
        if a["C"] < 0.025 or b["C"] < 0.025:
            return a["C"] < 0.025 and b["C"] < 0.025
        dh = abs(a["h"] - b["h"])
        return min(dh, 360 - dh) < 45.0
    haircol = [c for c in others if hair_like(c) and c["cy"] >= topc["cy"] and c["share"] >= 0.12 and c["C"] > 0.07 and not same_family(c, topc)]
    # pelo largo: el color de más arriba también enmarca la cara a los costados (un sombrero no baja a los lados de la cara); ancho de pelo ≠ ala
    flanked = False
    if hair_like(topc) and out["hat_brim_ratio"] < 1.9:
        r0, r1 = (eye_y - 0.10 * hh, eye_y + 0.15 * hh) if eye_y is not None else (y0 + 0.40 * hh, y0 + 0.62 * hh)
        in_rows = (ys >= r0) & (ys <= r1)
        face_x = xs[sk & in_rows]
        if len(face_x) >= 6:
            fx0, fx1 = np.percentile(face_x, 3), np.percentile(face_x, 97)
            rows = (ny >= r0) & (ny <= r1)
            side = rows & ((nx < fx0 - 1) | (nx > fx1 + 1))
            if side.sum() >= 12:
                ids, cnt = np.unique(assign[side], return_counts=True)
                fc = next((c for c in info if c["i"] == int(ids[cnt.argmax()])), None)           # el color que más enmarca la cara…
                flanked = fc is not None and (fc["i"] == topc["i"] or (same_family(fc, topc) and abs(fc["L"] - topc["L"]) < 0.25))   # …¿es del mismo pelo que lo de arriba?
    wide = wide and not flanked
    glow_mask = out["glow"] is not None and skin_share < 0.18
    if glow_mask:
        hatc = topc
        maskc = [c for c in others if c["cy"] > topc["cy"] + 0.08]
        out["hat"] = hatc
        out["mask"] = max(maskc, key=lambda c: c["share"]) if maskc else None
        rest = [c for c in others if c is not out["mask"]]
        out["hair"] = None
        out["rest"] = rest
    else:
        is_hat = (not hair_like(topc)) or bool(haircol) or wide
        if is_hat:
            out["hat"] = topc
            hr = [c for c in others if hair_like(c)] or others
            out["hair"] = max(hr, key=lambda c: c["share"]) if hr else None
        else:
            out["hair"] = topc
            rest = [c for c in others if c["share"] >= 0.15 and hair_like(c)]
            out["hair2"] = rest[0] if rest else None
    return out


# ------------------------------------------------------------------------------------------------------------------ torso y brazos
def _frac_color(rgb_px, ref, tol=14.0):
    if len(rgb_px) == 0:
        return 0.0
    lab = color.rgb_to_oklab(rgb_px)
    d = 100 * np.linalg.norm(lab - color.rgb_to_oklab(np.asarray(ref, np.float32)), axis=-1)
    return float((d < tol).mean())


def analyze_torso(rgb, mask, parts, J, H, skin_col, interior=None):
    torso = _erode(_region(parts, "torso") & mask)
    interior = interior if interior is not None else np.ones_like(mask)
    px = _px(rgb, interior, torso, 40)
    if len(px) < 30:
        return None
    sk = near_color(px, skin_col, 9.0) if skin_col is not None else skin_like(px)
    cl = clusters(px[~sk], 4) if (~sk).sum() > 30 else []
    out = {"skin_share": float(sk.mean()), "clusters": cl, "n": int(torso.sum())}
    if cl:
        base, share = dominant_color(px[~sk], 4, prefer_light=True)
        out["color"], out["color_share"] = base, share
        sec = [c for c in cl if c[0] >= 0.08 and de(c[1], base) > 12]
        out["color2"] = sec[0][1] if sec else None
    return out


def sleeve_kind(rgb, mask, parts, J, H, skin_col, interior=None):
    """Largo de manga por cuánto del brazo NO es piel (sin contar contornos): 'none' (piel desde el hombro), 'short', 'three_quarter', 'long'."""
    res = []
    interior = interior if interior is not None else np.ones_like(mask)
    for side in ("l", "r"):
        arm = _region(parts, "arm_" + side) & mask
        if arm.sum() < 20:
            continue
        inner = arm & interior
        use = inner if inner.sum() >= 14 else arm
        s, e, w = (np.asarray(J[n + side.upper()], float) for n in ("shoulder_", "elbow_", "wrist_"))
        ys, xs = np.nonzero(use)
        P2 = np.stack([xs, ys], 1).astype(float)
        axis = w - s
        t = ((P2 - s) @ axis) / max(float(axis @ axis), 1e-6)
        px = rgb[ys, xs]
        skin = skin_like(px) | (near_color(px, skin_col, 14.0) if skin_col is not None else False)
        covered = []
        for a, b in ((0.0, 0.3), (0.3, 0.62), (0.62, 1.0)):
            sel = (t >= a) & (t < b)
            covered.append(float((~skin[sel]).mean()) if sel.sum() > 3 else np.nan)
        res.append(covered)
    if not res:
        return None
    r = np.nanmean(np.array(res, float), 0)
    if not np.isfinite(r).any():
        return None
    a, b, c = (float(np.nan_to_num(v, nan=0.0)) for v in r)
    if a < 0.4:
        return "none"
    if c >= 0.55:
        return "long"
    if b >= 0.55:
        return "three_quarter"
    return "short"


# ------------------------------------------------------------------------------------------------------------------ piernas, calzado, cinturón
def analyze_legs(rgb, mask, parts, J, H, skin_col, top_col, interior=None):
    out = {}
    ths, shs, fts = [], [], []
    interior = interior if interior is not None else np.ones_like(mask)
    for side in ("l", "r"):
        leg = _region(parts, "leg_" + side) & mask & interior
        foot = _region(parts, "foot_" + side) & mask & interior
        hip, kn, an = (np.asarray(J[n + side.upper()], float) for n in ("hip_", "knee_", "ankle_"))
        ys, xs = np.nonzero(leg)
        if len(ys) < 20:
            continue
        P2 = np.stack([xs, ys], 1).astype(float)
        axis = an - hip
        t = ((P2 - hip) @ axis) / max(float(axis @ axis), 1e-6)
        ths.append(rgb[ys[(t > 0.05) & (t < 0.42)], xs[(t > 0.05) & (t < 0.42)]])
        shs.append(rgb[ys[(t > 0.55) & (t <= 1.0)], xs[(t > 0.55) & (t <= 1.0)]])
        fy, fx = np.nonzero(foot)
        fts.append(rgb[fy, fx])
    cat = lambda L: np.concatenate(L) if L else np.zeros((0, 3), np.float32)  # noqa: E731
    out["thigh"], out["shin"], out["foot"] = cat(ths), cat(shs), cat(fts)
    return out


# ------------------------------------------------------------------------------------------------------------------ equipo
def held_object(rgb, mask, parts, J, H, skin_mask_global=None):
    """Objeto en una mano. Desde cada muñeca se tiran rayos en 24 direcciones (menos hacia el codo): el objeto es lo que la silueta prolonga más allá de
    la mano (revólver hacia arriba, fusil hacia adelante). Se corta al entrar en la cabeza o el tronco. -> dict (`ext` en alturas) o None."""
    h, w = mask.shape
    Jd = {k: np.asarray(v, float) for k, v in J.items()}
    head_m = parts == P.index("head")
    core = np.zeros((h, w), bool)
    for a, b, r in (("neck", "pelvis", 0.085), ("hip_L", "knee_L", 0.05), ("hip_R", "knee_R", 0.05)):
        core |= parsing._capsule((h, w), Jd[a], Jd[b], r * H)
    stop = head_m | core
    best = None
    for side in ("L", "R"):
        wr, el = Jd["wrist_" + side], Jd["elbow_" + side]
        back = (el - wr) / max(np.linalg.norm(el - wr), 1e-6)
        hand_len = 0.30 * float(np.linalg.norm(wr - el))
        for ang in np.arange(0, 360, 15):
            d = np.array([np.cos(np.radians(ang)), np.sin(np.radians(ang))])
            if float(d @ back) > 0.82:                      # hacia el codo: es el propio brazo
                continue
            L, gap, last = 0.0, 0, 0.0
            while L < 0.6 * H:
                q = wr + d * (L + 1.0)
                x, y = int(round(q[0])), int(round(q[1]))
                if not (0 <= x < w and 0 <= y < h) or stop[y, x]:
                    break
                if mask[y, x]:
                    gap, last = 0, L + 1.0
                else:
                    gap += 1
                    if gap > 2:
                        break
                L += 1.0
            reach = last
            if best is None or reach > best["reach"]:
                best = {"reach": reach, "dir": d, "side": side, "wr": wr, "hand": hand_len}
    if best is None:
        return None
    ext = max(0.0, best["reach"] - best["hand"]) / H
    if ext < 0.07:
        return None
    d, wr = best["dir"], best["wr"]
    # máscara del objeto: franja alrededor del rayo, sin piel ni cabeza
    yy, xx = np.mgrid[:h, :w]
    rel = np.stack([xx - wr[0], yy - wr[1]], -1).astype(np.float32)
    t = rel @ d.astype(np.float32)
    u = np.abs(rel @ np.array([-d[1], d[0]], np.float32))
    strip = (t >= best["hand"] * 0.6) & (t <= best["reach"]) & (u <= 0.03 * H) & mask & ~stop
    if skin_mask_global is not None:
        strip &= ~skin_mask_global
    if strip.sum() < 6:
        return None
    ys, xs = np.nonzero(strip)
    pts = np.stack([xs, ys], 1).astype(float)
    sep = float(np.linalg.norm(Jd["wrist_L"] - Jd["wrist_R"])) / H
    other = Jd["wrist_" + ("R" if best["side"] == "L" else "L")]
    perp = abs((other - wr) @ np.array([-d[1], d[0]])) / H
    along = float((other - wr) @ d) / H
    two = bool(perp < 0.07 and 0.10 < along < best["reach"] / H + 0.20)
    if two:
        ext = max(0.0, best["reach"] - along * H - best["hand"]) / H        # lo que pasa de la SEGUNDA mano (la primera mano y el antebrazo no son el objeto)
        if ext < 0.07:
            return None
    return {"side": best["side"], "area": float(strip.sum()), "ext": ext, "wid": 0.06, "elong": 3.0, "mask": strip, "dir": d, "center": pts.mean(0),
            "score": ext, "two_hands": two, "wrist_sep": sep}


def small_blob_in(rgb, region, ref_cols, min_de=16.0, min_area=0.0004, max_area=0.006, H=1.0, chroma=0.0):
    """Mancha compacta dentro de `region` distinta de los colores de referencia (insignia, funda, bolsa). -> (centro, color, área) o None."""
    ys, xs = np.nonzero(region)
    if len(ys) < 10:
        return None
    px = rgb[ys, xs]
    lab = color.rgb_to_oklab(px)
    d = np.min([100 * np.linalg.norm(lab - color.rgb_to_oklab(np.asarray(r, np.float32)), axis=-1) for r in ref_cols], 0) if ref_cols else np.full(len(px), 99.0)
    Cc = np.hypot(lab[:, 1], lab[:, 2])
    sel = (d > min_de) & (Cc >= chroma)
    m = np.zeros_like(region)
    m[ys[sel], xs[sel]] = True
    lbl, n = ndi.label(m, structure=np.ones((3, 3)))
    best = None
    for i in range(1, n + 1):
        comp = lbl == i
        a = float(comp.sum()) / (H * H)
        if min_area <= a <= max_area:
            cy, cx = ndi.center_of_mass(comp)
            col = rgb[comp].mean(0)
            if best is None or a > best[2]:
                best = ((float(cx), float(cy)), col, a)
    return best


# ------------------------------------------------------------------------------------------------------------------ vista
def facing_of(head_info, J, det_face, view_hint=None):
    """Hacia dónde mira: -1 (izquierda de la imagen) … +1; y la etiqueta."""
    hc = (np.asarray(J["head_top"], float) + np.asarray(J["neck"], float)) / 2
    hw = max(1.0, np.linalg.norm(np.asarray(J["head_top"], float) - np.asarray(J["neck"], float)) * 0.6)
    pts = []
    if det_face:
        for k in ("eye_L", "eye_R", "nose"):
            if k in det_face:
                pts.append(det_face[k][0])
    if head_info.get("glow"):
        pts = [b[0] for b in head_info["glow"]["blobs"]]
    off = None
    if pts:
        off = (float(np.mean(pts)) - hc[0]) / hw
    elif head_info.get("face_center"):
        off = (head_info["face_center"][0] - hc[0]) / hw
    if off is None:
        return 0.0, "front"
    n_eyes = len([k for k in ("eye_L", "eye_R") if det_face and k in det_face])
    if head_info.get("glow"):
        n_eyes = min(2, len(head_info["glow"]["blobs"]))
    o = float(np.clip(off, -1.0, 1.0))
    if abs(o) < 0.12 and n_eyes >= 2:
        return 0.0, "front"
    if abs(o) < 0.30:
        return float(np.sign(o) * 40.0), "3q"
    return float(np.sign(o) * 80.0), "side"


# ------------------------------------------------------------------------------------------------------------------ ajuste principal
def fit_card(rgb: np.ndarray, iso, parts: np.ndarray, *, name: str = "Personaje", det_face: dict | None = None, view: str | None = None, flat: bool = True) -> Fit:
    """`rgb` float32 HxWx3 en [0,1]; `iso`: `parsing.Isolation` (máscara, esqueleto, parcial); `parts`: mapa de partes. -> Fit (con la ficha).
    `flat`: dibujo plano (pixel art, cel); si es False (render, foto, pintura con luz) el color medido ya trae sombra: el color BASE se toma de las zonas iluminadas."""
    mask = iso.mask > 0.5
    J = iso.joints
    H = float(iso.height_px)
    ev: dict = {}
    notes: list = []
    card: dict = {"name": name, "body": {}, "face": {}, "hair": {}, "hat": {}, "top": {}, "bottom": {}, "feet": {}, "hands": {}, "belt": {}, "gear": []}

    def put(path, value, source="medido", conf=0.7, text=""):
        ks = path.split(".")
        d = card
        for k in ks[:-1]:
            d = d.setdefault(k, {})
        d[ks[-1]] = value
        ev[path] = {"fuente": source, "conf": round(float(conf), 2), "texto": text}

    interior = interior_mask(rgb)
    ring = np.zeros_like(mask)
    ring[:3] = ring[-3:] = True
    ring[:, :3] = ring[:, -3:] = True
    bg_cols = [c[1] for c in clusters(rgb[ring & ~mask], 4) if c[0] >= 0.12]
    is_bg = lambda col: any(de(col, b) < 8.0 for b in bg_cols)  # noqa: E731
    skin_limb = None
    cand_px = []
    for nm in ("hand_l", "hand_r", "arm_l", "arm_r"):
        reg = _region(parts, nm) & mask
        px = _px(rgb, interior, reg, 10)
        if len(px):
            cand_px.append(px[skin_like(px)])
    cand_px = np.concatenate(cand_px) if cand_px else np.zeros((0, 3), np.float32)
    if len(cand_px) >= 8:
        skin_limb, _ = dominant_color(cand_px, 3, prefer_light=True, min_share=0.06)
    glow0 = find_glow(rgb, _region(parts, "head") & mask, mask)
    covered = glow0 is not None
    if covered:
        skin_limb = None                                    # ojos brillantes sobre algo oscuro: casco o máscara; lo de las manos son guantes
    nose_skin = None
    if det_face and "nose" in det_face and not covered:
        nx, ny = det_face["nose"]
        yy, xx = np.mgrid[:mask.shape[0], :mask.shape[1]]
        disk = ((xx - nx) ** 2 + (yy - ny) ** 2) <= (0.022 * H) ** 2
        dpx = rgb[disk & mask]
        if len(dpx) >= 12 and skin_like(dpx).mean() > 0.4:
            nose_skin, _ = dominant_color(dpx[skin_like(dpx)], 2, prefer_light=True, min_share=0.2)
    if nose_skin is not None:
        skin_limb = nose_skin
    elif skin_limb is not None and (len(cand_px) < 0.0016 * H * H or is_bg(skin_limb)):
        skin_limb = None                                   # muy poca piel a la vista: probablemente son adornos amarillos, no piel
    head = analyze_head(rgb, mask, parts, J, H, ev, interior, skin_limb, det_face=det_face)
    skin_col = head["skin"] if head["skin"] is not None else skin_limb
    if skin_col is not None:
        put("skin", _hex(skin_col), "medido", 0.8, "color de piel medido en la cara o las manos")
    else:
        put("skin", "#d9a98a", "inferido", 0.25, "no se ve piel (máscara, casco, guantes): tono neutro")
    # ---- pelo / sombrero / máscara
    hat, hair = head.get("hat"), head.get("hair")
    if hair is not None:
        sk_ref = head.get("skin")
        fam = [c for c in (head.get("clusters") or []) if c["L"] > 0.12 and c["C"] > 0.02 and c["share"] >= 0.08 and not (c["L"] > 0.9 and c["C"] < 0.09) and abs(((c["h"] - hair["h"] + 180) % 360) - 180) < 45.0 and c is not hat
               and (sk_ref is None or de(c["color"], sk_ref) > 9.0)]               # un tono de piel en sombra no es pelo
        if len(fam) >= 2:
            fam.sort(key=lambda c: c["L"])
            tot = sum(c["share"] for c in fam)
            acc = 0.0
            lit_q = 0.6 if flat else 0.85                      # en un render/foto la mayor parte del pelo está en sombra: el color base es el de las zonas iluminadas
            for c in fam:
                acc += c["share"] / tot
                if acc >= lit_q:
                    hair = dict(hair, color=c["color"])
                    break
        cw = head.get("crown")
        if cw is not None and hat is None:                                   # sin sombrero la coronilla ES el pelo
            hair = dict(hair, color=cw["flat"] if flat else cw["lit"])
        put("hair.color", _hex(hair["color"]), "medido", 0.7, "color del pelo" + ("" if flat else " (de las zonas iluminadas: el color medido ya trae sombra)"))
        long_ = False
        torso_y = float(J["neck"][1])
        hair_reg = np.zeros_like(mask)
        hy = (_region(parts, "head") & mask)
        # largo: ¿hay pelo por debajo de la mandíbula? (píxeles del color del pelo en el torso superior, cerca del cuello)
        t_up = _region(parts, "torso") & mask
        yy, xx = np.nonzero(t_up)
        sel = yy < torso_y + 0.16 * H
        hb = head.get("hair_below")
        if hb is not None and cw is not None and hat is None:
            long_ = hb[0] > 0.22 and hb[1] >= 20                                       # pelo bajo el mentón, medido contra el color de la coronilla
        else:
            long_ = float(_frac_color(rgb[yy[sel], xx[sel]], hair["color"], 11.0)) > 0.06 if sel.sum() > 10 else False
        hy_y, hy_x = np.nonzero(hy)
        if long_ or hair["share"] > 0.55 and head.get("skin_share", 0) < 0.45:
            style = "wavy_long" if long_ else "medium"
        else:
            style = "short"
        put("hair.style", style, "medido" if long_ else "inferido", 0.5, "largo del pelo (hay pelo bajo el mentón)" if long_ else "largo del pelo estimado")
        h2 = head.get("hair2")
        if h2 is not None:
            put("hair.color2", _hex(h2["color"]), "medido", 0.5, "mechones / segunda tonalidad")
        else:
            lab = color.rgb_to_oklab(hair["color"])
            lab2 = lab.copy(); lab2[0] = min(1.0, lab2[0] + 0.07)
            put("hair.color2", _hex(color.oklab_to_rgb(lab2)), "inferido", 0.4, "reflejo del pelo")
    elif head.get("glow"):
        put("hair.style", "buzz", "inferido", 0.3, "con casco no se ve el pelo")
        put("hair.color", "#3a2a1e", "inferido", 0.2, "con casco no se ve el pelo")
    else:
        put("hair.style", "short", "inferido", 0.2, "no se distingue el pelo")
    if hat is not None:
        r = head.get("hat_brim_ratio", 1.0)
        light_hat = hat["L"] > 0.75 and hat["C"] < 0.05
        if head.get("glow"):
            kind = "helmet"
        elif r >= 1.4:
            kind = "cowboy"
        elif hat["top"] < 0.02 and hat["cy"] < 0.3 and hat["share"] > 0.45:
            kind = "cap"
        else:
            kind = "cowboy" if r >= 1.25 else "cap"
        put("hat.kind", kind, "medido", 0.6, f"cubre la parte alta de la cabeza; ancho respecto de la cara ×{r:.2f}")
        hat_col, hat_why = hat["color"], "color del sombrero/casco"
        cw_h = head.get("crown")
        if hat["C"] < 0.05 and hat["L"] > 0.5 and cw_h is not None and cw_h["n"] >= 40 and not head.get("glow"):
            hat_col = cw_h["flat"] if flat else cw_h["lit"]                          # sobre la coronilla solo hay sombrero: un sombrero blanco con sombras grises no es gris
            hat_why = "color del sombrero (la parte alta, que no trae las sombras del ala ni del pelo)"
        put("hat.color", _hex(hat_col), "medido", 0.7, hat_why)
        lab = color.rgb_to_oklab(hat["color"]); lab2 = lab.copy(); lab2[0] = max(0.08, lab2[0] - 0.25)
        put("hat.band", _hex(color.oklab_to_rgb(lab2)), "inferido", 0.4, "cinta: tono más oscuro del sombrero")
        put("hat.brim", float(np.clip(0.7 + 0.5 * (r - 1.0), 0.5, 1.6)), "medido", 0.4, "ancho del ala")
    else:
        put("hat.kind", "none", "medido", 0.5, "no hay nada sobre el pelo")
    # ---- ojos / cara
    if head.get("glow"):
        put("face.eyes", "glow", "medido", 0.85, "ojos que brillan (manchas saturadas sobre fondo oscuro)")
        put("face.glow", _hex(head["glow"]["color"]), "medido", 0.85, "color del brillo")
    # ---- torso
    top = analyze_torso(rgb, mask, parts, J, H, skin_col, interior)
    top_col = None
    if top and top.get("color") is not None:
        top_col = top["color"]
        put("top.color", _hex(top_col), "medido", 0.75, "color dominante del torso")
        if top.get("color2") is not None:
            put("top.color2", _hex(top["color2"]), "medido", 0.5, "segundo tono del torso (forro, correas, sombra)")
    # mangas
    sleeve = sleeve_kind(rgb, mask, parts, J, H, skin_col, interior) if top_col is not None else None
    # ---- piernas, calzado
    legs = analyze_legs(rgb, mask, parts, J, H, skin_col, top_col, interior)
    thigh_col = shin_col = foot_col = None
    if len(legs["thigh"]) > 20:
        thigh_sk = skin_like(legs["thigh"]).mean()
        thigh_col, _ = dominant_color(legs["thigh"], 3)
    else:
        thigh_sk = 0.0
    if len(legs["shin"]) > 20:
        shin_col, _ = dominant_color(legs["shin"], 3)
    if len(legs["foot"]) > 12:
        foot_col, _ = dominant_color(legs["foot"], 2)
    part = iso.partial or {}
    legs_hidden = bool(part.get("legs")) or thigh_col is None
    hem = None
    if top_col is not None:
        # la prenda de arriba baja hasta: ¿el color del torso sigue en las piernas?
        tcol = float(same_material(legs["thigh"], top_col).mean()) if len(legs["thigh"]) else 0.0
        scol = float(same_material(legs["shin"], top_col).mean()) if len(legs["shin"]) else 0.0
        if tcol > 0.55:
            hem = "ankle" if scol > 0.5 else "knee"
    if hem is not None:
        ky = int((float(J["knee_L"][1]) + float(J["knee_R"][1])) / 2)
        hy = int((float(J["hip_L"][1]) + float(J["hip_R"][1])) / 2)
        ky = int(np.clip(ky, 0, mask.shape[0] - 1))
        xs_row = np.nonzero(mask[ky])[0]
        gap = False
        if len(xs_row) > 3:
            segs_ = np.diff(xs_row) > max(2, int(0.02 * H))
            gap = bool(segs_.any())
        w_hip = _row_width(mask, hy)
        w_knee = _row_width(mask, ky)
        legs_fully_hidden = bool(part.get("legs"))
        if gap and not legs_fully_hidden:
            hem = None                                     # hay un hueco entre las piernas a la altura de las rodillas: es pantalón, no vestido
        elif not legs_fully_hidden and w_knee < 1.2 * w_hip:
            hem = None                                     # sin hueco pero tampoco se ensancha como una falda: piernas juntas de perfil, es pantalón
    if hem == "ankle" and bool(part.get("legs")):
        hem = "knee"                                        # el largo real queda fuera de cuadro: se supone «hasta la rodilla» (marcado inferido)
    dress = hem is not None
    if sleeve is None and top_col is not None:
        sleeve = "long"
    if top_col is not None:
        arms_skin = sleeve == "none"
        if dress:
            kind = "dress"
        elif top and top["skin_share"] > 0.6:
            kind = "none"
        elif arms_skin:
            kind = "tank"
        else:
            multi = len([c for c in top["clusters"] if c[0] >= 0.12]) >= 3
            kind = "armor" if (multi and sleeve == "long" and head.get("glow")) else ("tshirt" if sleeve in ("short", "three_quarter") else "shirt")
        put("top.kind", kind, "medido", 0.55, "prenda de arriba deducida del color del torso, las mangas y si baja hasta las piernas")
        put("top.sleeve", sleeve if sleeve != "none" else "none", "medido", 0.55, "largo de manga según cuánto del brazo tiene el color de la prenda")
        put("top.hem", hem or "waist", "medido" if hem else "inferido", 0.5, "dónde termina la prenda")
        put("top.collar", True, "inferido", 0.3, "cuello")
    else:
        put("top.kind", "none", "inferido", 0.2, "no se distingue prenda de arriba")
    if not dress:
        if thigh_col is not None and thigh_sk < 0.5:
            put("bottom.color", _hex(thigh_col), "medido", 0.7, "color de las piernas")
            put("bottom.kind", "cargo" if head.get("glow") else "pants", "medido", 0.5, "pantalón")
            lab = color.rgb_to_oklab(thigh_col); lab2 = lab.copy(); lab2[0] = max(0.06, lab2[0] - 0.08)
            put("bottom.color2", _hex(color.oklab_to_rgb(lab2)), "inferido", 0.4, "sombra del pantalón")
        elif thigh_col is not None and thigh_sk >= 0.5:
            put("bottom.kind", "shorts", "medido", 0.4, "piernas con piel a la vista")
        else:
            put("bottom.kind", "pants", "inferido", 0.2, "piernas fuera de cuadro")
    else:
        put("bottom.kind", "none", "medido", 0.5, "el vestido cubre las piernas")
    # calzado
    if legs_hidden and (foot_col is None or len(legs["foot"]) < 12):
        put("feet.kind", "shoes", "inferido", 0.25, "los pies están fuera de cuadro: calzado simple por reglas de vestuario")
        put("feet.color", "#2c2420", "inferido", 0.2, "los pies están fuera de cuadro")
    else:
        ref_leg = thigh_col if thigh_col is not None else (top_col if top_col is not None else np.array([0.2, 0.2, 0.2], np.float32))
        boot = None
        sh_cl = clusters(legs["shin"], 3) if len(legs["shin"]) > 20 else []
        for share_, col_, cen_ in sh_cl:
            if is_bg(col_):
                continue
            if share_ >= 0.20 and de(col_, ref_leg) > 11.0 and (not skin_like(col_[None])[0] or de(col_, skin_col if skin_col is not None else col_) > 25):
                boot = (share_, col_)
                break
        if boot is not None:
            put("feet.kind", "boots_tall" if boot[0] >= 0.38 else "boots", "medido", 0.55, "parte de la pierna de otro color que el pantalón: botas")
            put("feet.color", _hex(boot[1]), "medido", 0.65, "color de las botas")
        elif foot_col is not None:
            put("feet.kind", "boots" if head.get("glow") else "shoes", "medido", 0.5, "calzado")
            put("feet.color", _hex(foot_col), "medido", 0.6, "color del calzado")
        else:
            put("feet.kind", "shoes", "inferido", 0.2, "calzado no visible")
    if (card.get("feet") or {}).get("color"):
        lab = color.rgb_to_oklab(color.hex_to_rgb(card["feet"]["color"])); lab2 = lab.copy(); lab2[0] = max(0.05, lab2[0] - 0.14)
        put("feet.sole", _hex(color.oklab_to_rgb(lab2)), "inferido", 0.4, "suela más oscura")
    # ---- manos: guantes
    glove_px = []
    for nm_ in ("hand_l", "hand_r"):
        hp = rgb[_region(parts, nm_) & mask]
        if len(hp) > 14:
            glove_px.append((float(near_color(hp, skin_col, 14.0).mean()) if skin_col is not None else float(skin_like(hp).mean()), hp))
    if len(glove_px) >= 2 and all(f < 0.30 for f, _ in glove_px):
        hc, _ = dominant_color(np.concatenate([p for _, p in glove_px]), 2)
        put("hands.kind", "gloves", "medido", 0.5, "las manos no tienen color de piel: guantes")
        put("hands.color", _hex(hc), "medido", 0.5, "color de los guantes")
    # ---- cinturón
    belt_info = None
    try:
        py = float(J["pelvis"][1])
        band = np.zeros_like(mask)
        y0, y1 = int(py - 0.05 * H), int(py + 0.03 * H)
        band[max(0, y0):y1, :] = True
        band &= mask & (_region(parts, "torso") | _region(parts, "leg_l") | _region(parts, "leg_r"))
        refs = [c for c in (top_col, thigh_col) if c is not None]
        sm = small_blob_in(rgb, band, refs, min_de=12.0, min_area=0.0004, max_area=0.03, H=H)
        if sm is not None and not dress:
            belt_info = sm
    except Exception:  # noqa: BLE001 — el cinturón es un detalle: nunca debe frenar el ajuste
        belt_info = None
    # ---- equipo
    gear = []
    sk_all = near_color(rgb.reshape(-1, 3), skin_col, 9.0).reshape(mask.shape) if skin_col is not None else np.zeros_like(mask)
    obj = held_object(rgb, mask, parts, J, H, sk_all)
    if obj is not None:
        col, _ = dominant_color(rgb[obj["mask"]], 3)
        cl = clusters(rgb[obj["mask"]], 3)
        col2 = cl[1][1] if len(cl) > 1 else None
        L = obj["ext"]
        vertical = abs(float(obj["dir"][1])) > 0.75              # apuntando hacia arriba/abajo: un arma larga así se vería mucho más alta
        long_ok = L >= (0.30 if vertical else 0.16) or (obj.get("two_hands") and L >= 0.10 and not vertical)
        kind = "rifle" if long_ok else ("revolver" if L >= 0.10 else "pistol")
        slot = "hand_r"
        gear.append({"kind": kind, "slot": slot, "color": _hex(col), "color2": _hex(col2 if col2 is not None else col), "size": float(np.clip(L / (0.22 if kind == "rifle" else (0.13 if kind == "revolver" else 0.10)), 0.7, 1.4))})
        ev["gear.held"] = {"fuente": "medido", "conf": 0.6, "texto": f"objeto alargado en la mano (largo {L:.2f} de la altura): {kind}"}
    if head.get("glow") and head.get("mask") is not None:
        mk = head["mask"]
        c2 = None
        for c in (head.get("rest") or []):
            if c["L"] > mk["L"] + 0.08:
                c2 = c["color"]
        gear.append({"kind": "gas_mask", "slot": "face", "color": _hex(mk["color"]), "color2": _hex(c2 if c2 is not None else mk["color"]), "size": 1.0})
        ev["gear.mask"] = {"fuente": "medido", "conf": 0.6, "texto": "ojos brillantes dentro de una zona oscura sin piel: máscara"}
    # insignia en el pecho
    try:
        t_up = _erode(_region(parts, "torso") & mask)
        ys, xs = np.nonzero(t_up)
        if len(ys) > 40:
            tc = (np.asarray(J["shoulder_L"], float) + np.asarray(J["shoulder_R"], float)) / 2
            sel = (ys < J["pelvis"][1] - 0.12 * H) & (np.abs(xs - tc[0]) < 0.10 * H)
            reg = np.zeros_like(mask)
            reg[ys[sel], xs[sel]] = True
            refs = [c for c in (top_col, skin_col) if c is not None]
            sm = small_blob_in(rgb, reg, refs, min_de=22.0, min_area=0.0003, max_area=0.004, H=H, chroma=0.07)
            if sm is not None:
                gear.append({"kind": "badge", "slot": "chest", "color": _hex(sm[1]), "color2": _hex(sm[1]), "size": float(np.clip(sm[2] / 0.0012, 0.7, 1.4))})
                ev["gear.badge"] = {"fuente": "medido", "conf": 0.5, "texto": "mancha chica y vistosa en el pecho: insignia/prendedor"}
    except Exception:  # noqa: BLE001
        pass
    # funda / bolsa en la cadera: mancha de otro color fuera del pantalón, a la altura de la cintura
    try:
        py = float(J["pelvis"][1])
        reg = np.zeros_like(mask)
        reg[int(py - 0.05 * H):int(py + 0.14 * H), :] = True
        reg &= mask & ~_region(parts, "head") & ~_region(parts, "foot_l") & ~_region(parts, "foot_r")
        refs = [c for c in (top_col, thigh_col, skin_col) if c is not None]
        sm = small_blob_in(rgb, reg, refs, min_de=15.0, min_area=0.0016, max_area=0.03, H=H)
        if sm is not None:
            cx = sm[0][0]
            side = "hip_r" if cx < J["pelvis"][0] else "hip_l"
            Lc, Cc, hc = color.to_oklch(color.rgb_to_oklab(sm[1]))
            yellow = 80 < hc < 115 and Cc > 0.10
            kind = "pouch" if yellow or head.get("glow") else "holster"
            gear.append({"kind": kind, "slot": side, "color": _hex(sm[1]), "color2": _hex(sm[1]), "size": 1.0})
            ev["gear." + kind] = {"fuente": "medido", "conf": 0.4, "texto": "mancha de otro color en la cadera"}
    except Exception:  # noqa: BLE001
        pass
    card["gear"] = gear
    # ---- cinturón (si se vio)
    if belt_info is not None:
        put("belt.on", True, "medido", 0.5, "banda de otro color en la cintura")
        put("belt.color", "#3a2a1c", "inferido", 0.3, "color del cinturón")
        put("belt.buckle", _hex(belt_info[1]), "medido", 0.5, "hebilla: mancha vistosa en la cintura")
    # ---- proporciones
    ys = np.nonzero(mask.any(1))[0]
    top_y, bot_y = float(J["head_top"][1]), float(ys.max())
    head_len = float(np.linalg.norm(np.asarray(J["head_top"], float) - np.asarray(J["neck"], float)))
    hat_k = (card.get("hat") or {}).get("kind", "none")
    head_len *= 0.80 if hat_k not in ("none",) and hat_k != "helmet" else (0.9 if hat_k == "helmet" else 1.0)
    figure_h = bot_y - top_y
    if part.get("feet") or part.get("legs"):
        heads = 7.2
        ev["body.heads"] = {"fuente": "inferido", "conf": 0.25, "texto": "las piernas están fuera de cuadro: proporción realista por defecto"}
    else:
        heads = figure_h / max(head_len, 1.0)
        ev["body.heads"] = {"fuente": "medido", "conf": 0.6, "texto": f"altura total / alto de la cabeza = {heads:.1f}"}
    heads = float(np.clip(heads, 4.0, 9.0))
    card["body"]["heads"] = round(heads, 2)
    front = True
    sh_w = abs(J["shoulder_L"][0] - J["shoulder_R"][0]) / max(figure_h, 1.0)
    hp_w = abs(J["hip_L"][0] - J["hip_R"][0]) / max(figure_h, 1.0)
    yaw, facing = facing_of(head, J, det_face)
    if facing == "front":
        card["body"]["shoulders"] = float(np.clip(sh_w * 1.05, 0.16, 0.32))
        wy = (J["pelvis"][1] * 0.45 + J["neck"][1] * 0.55)
        ww = _row_width(mask & (_region(parts, "torso")), wy) / max(figure_h, 1.0)
        card["body"]["waist"] = float(np.clip(ww * 0.62, 0.11, 0.24))
        card["body"]["hips"] = float(np.clip(max(hp_w * 1.5, 0.15), 0.14, 0.26))
        ev["body.shoulders"] = {"fuente": "medido", "conf": 0.5, "texto": "ancho de hombros de frente"}
    else:
        ev["body.shoulders"] = {"fuente": "inferido", "conf": 0.2, "texto": "de perfil no se mide el ancho: valores por defecto"}
    legs_len = (bot_y - float(J["pelvis"][1])) / max(figure_h, 1.0)
    if not (part.get("legs") or part.get("feet")):
        card["body"]["legs"] = float(np.clip(legs_len + 0.02, 0.44, 0.57))
    feminine = (card["body"].get("hips", 0.19) / max(card["body"].get("shoulders", 0.22), 0.01) > 0.9) and (card["body"].get("waist", 0.16) / max(card["body"].get("hips", 0.19), 0.01) < 0.82)
    card["body"]["bust"] = 0.5 if feminine else 0.0
    card["body"]["build"] = float(np.clip(1.0 + (card["body"].get("shoulders", 0.22) - 0.22) * 4.0, 0.8, 1.35))
    card["view"] = "front" if facing == "front" else ("3q" if facing == "3q" else "side")
    ev["view"] = {"fuente": "medido", "conf": 0.5, "texto": f"mira hacia {'la izquierda' if yaw < 0 else ('la derecha' if yaw > 0 else 'el frente')} ({facing})"}
    # ---- si faltan cosas por estar fuera de cuadro
    if part.get("legs"):
        notes.append("Las piernas quedan fuera de cuadro: se completan por reglas de vestuario (marcado «inferido»).")
    if skin_col is None:
        notes.append("No se ve la piel (casco, máscara, guantes): se usa un tono neutro, editable.")
    nc = C.normalize(card)
    out = Fit(nc, ev, notes, yaw, facing, {"H_px": H, "heads": heads, "legs_hidden": legs_hidden, "dress": dress})
    return out
