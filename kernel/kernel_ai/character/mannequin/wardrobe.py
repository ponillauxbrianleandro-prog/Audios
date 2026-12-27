"""Ropa, pelo y sombreros del maniquí: cada prenda es una cáscara suave sobre el cuerpo ya posado (sigue a las articulaciones).

Todo sale de la ficha de diseño; nada mira ninguna imagen."""
from __future__ import annotations

import math

import numpy as np

from . import body as B
from . import sdf3 as S
from .skeleton import Rig, Rx, Rz, frame_from, unit

F = np.float32
RC, E = S.RoundCone, S.Ellipsoid

TOP_GROW = {"tank": 0.006, "tshirt": 0.008, "shirt": 0.009, "blouse": 0.008, "hoodie": 0.016, "jacket": 0.014, "coat": 0.017, "vest": 0.013,
            "armor": 0.021, "dress": 0.007, "uniform": 0.012}
TOP_DEFAULT_HEM = {"tank": "hip", "tshirt": "hip", "shirt": "hip", "blouse": "hip", "hoodie": "hip", "jacket": "hip", "coat": "knee", "vest": "hip",
                   "armor": "waist", "dress": "knee", "uniform": "thigh"}
HEM_LEN = {"waist": -0.02, "hip": 0.045, "thigh": 0.15, "knee": 0.26, "ankle": 0.44}      # cuánto baja desde la articulación de la cadera


def coverage(card: dict) -> dict:
    """Qué regiones del cuerpo tapa la ropa (el cuerpo no se dibuja ahí)."""
    t, bt, ft, hd = card["top"], card["bottom"], card["feet"], card["hands"]
    cv = {}
    if t["kind"] not in ("none",):
        cv["torso"] = True
        sl = t["sleeve"] if t["kind"] not in ("tank", "vest", "dress") or t["sleeve"] != "short" else "none"
        if t["kind"] in ("tank", "vest"):
            sl = "none"
        for s in ("l", "r"):
            cv["upper_" + s] = sl in ("three_quarter", "long")
            cv["fore_" + s] = sl == "long"
    if bt["kind"] in ("pants", "leggings", "cargo"):
        for s in ("l", "r"):
            cv["thigh_" + s] = cv["shin_" + s] = True
    elif bt["kind"] == "shorts":
        for s in ("l", "r"):
            cv["thigh_" + s] = True
    if ft["kind"] in ("shoes", "sneakers", "boots", "boots_tall", "heels"):
        for s in ("l", "r"):
            cv["foot_" + s] = True
            if ft["kind"] == "boots_tall":
                cv["shin_" + s] = True
    if hd["kind"] == "gloves":
        for s in ("l", "r"):
            cv["hand_" + s] = True
    return cv


def _frame_axis(a, b, hint=(0, 0, 1)):
    return S.rot_from_axis(np.asarray(b, F) - np.asarray(a, F), hint)


def _point_on_leg(rig: Rig, side: str, length: float):
    """Punto a `length` (unidades de altura) de la cadera siguiendo el muslo y, si pasa la rodilla, la pantorrilla."""
    d, J = rig.dims, rig.J
    hip, kn, an = J["hip_" + side], J["kn_" + side], J["an_" + side]
    if length <= d.thigh:
        return hip + (kn - hip) * (length / d.thigh)
    return kn + (an - kn) * min(1.0, (length - d.thigh) / d.shin)


def skirt_blob(rig: Rig, length: float, flare: float, grow: float, follow: float = 0.6, top_r=None, dress: bool = False):
    """Falda / faldón: un tronco desde la cintura más un cono por pierna: el borde acompaña el movimiento de las piernas.
    `dress`: línea A discreta (el tronco apenas se ensancha y cada muslo lleva su funda ajustada: no hay «bombachas» ni piernas que atraviesen)."""
    d, J, Fm = rig.dims, rig.J, rig.Fm
    Rp = Fm["pelvis"]
    parts = []
    wc = J["waist"] - Rp[:, 1] * 0.03
    hem_y = float(0.5 * (J["hip_l"][1] + J["hip_r"][1])) - length          # el borde cuelga de la cadera DE AHORA (agachada la falda baja con ella)
    drop = max(0.05, float(wc[1] - hem_y))
    if dress:
        parts.append(S.Frustum(wc + Rp[:, 1] * (-drop / 2 + 0.0), drop / 2, (d.hip_w * 0.5 + 0.006 + flare * 0.08 + grow, d.hip_d * 0.5 + 0.006 + flare * 0.07 + grow),
                               (d.waist_w * 0.5 + grow, d.waist_d * 0.5 + grow), Rp, r=0.012))
        for s in ("l", "r"):
            end = _point_on_leg(rig, s, max(length * 0.9, 0.02))
            parts.append(RC(J["hip_" + s] + Rp[:, 1] * 0.02, end, 0.058 * d.build + grow, 0.037 * d.build + grow + 0.002))
        return S.Blob(parts, 0.012)
    parts.append(S.Frustum(wc + Rp[:, 1] * (-drop / 2 + 0.0), drop / 2, (d.hip_w * 0.5 + 0.02 + flare * 0.13 + grow, d.hip_d * 0.5 + 0.018 + flare * 0.11 + grow),
                           (d.waist_w * 0.5 + grow, d.waist_d * 0.5 + grow), Rp, r=0.012))
    for s, sx in (("l", 1.0), ("r", -1.0)):
        end = _point_on_leg(rig, s, max(length, 0.02))
        straight = np.array([J["hip_" + s][0] * 1.0 + sx * flare * 0.03, hem_y, J["hip_" + s][2]], F)
        end = straight * (1 - follow) + end * follow
        parts.append(RC(J["hip_" + s] + Rp[:, 1] * 0.02, end, 0.066 + grow + flare * 0.012, 0.040 + grow + flare * 0.075))
    return S.Blob(parts, 0.045)


def torso_hem(rig: Rig, grow: float, length: float, flare: float = 0.0):
    """Faldón recto de camisas/abrigos: sigue la inclinación de la pelvis."""
    d, J, Fm = rig.dims, rig.J, rig.Fm
    Rp = Fm["pelvis"]
    top = J["pelvis"] + Rp[:, 1] * 0.02
    drop = max(0.03, length + (d.y_hip - d.y_pelvis) * -1 + 0.02)
    return S.Frustum(top - Rp[:, 1] * (drop / 2), drop / 2, (d.hip_w * 0.5 + grow + flare * 0.05, d.hip_d * 0.5 + grow + flare * 0.04),
                     (d.waist_w * 0.5 + grow, d.waist_d * 0.5 + grow), Rp, r=0.012)


def cuff(scene, a, b, r, role, part, t=0.0045):
    R = S.rot_from_axis(np.asarray(b, F) - np.asarray(a, F), (0, 0, 1))
    scene.add(S.Ring(b, r + t * 0.6, r + t * 0.6, t, R), role, part)


# ------------------------------------------------------------------------------------------------------------ prendas
def add_top(scene, rig: Rig, card: dict, lod=2):
    t = card["top"]
    kind = t["kind"]
    if kind == "none":
        return
    d, J, Fm = rig.dims, rig.J, rig.Fm
    Rc = Fm["chest"]
    g = TOP_GROW[kind] * (0.8 + 0.6 * t["fit"])
    hem = t["hem"] if t["hem"] in HEM_LEN else TOP_DEFAULT_HEM[kind]
    torso = B.torso_blob(rig, grow=g, shoulders=kind != "tank", neck=False, k=0.05, pelvis=hem != "waist")
    scene.add(torso, "top", "top")
    L = HEM_LEN[hem]
    if kind == "dress":
        scene.add(skirt_blob(rig, max(L, 0.2), 0.20 if L < 0.3 else 0.30, g * 0.8, dress=True), "top", "top")
    elif L > 0.06 and kind not in ("tank", "armor"):
        if kind in ("coat", "uniform", "jacket", "hoodie") and L > 0.12:
            scene.add(skirt_blob(rig, L, 0.30, g, follow=0.25), "top", "top")
        else:
            scene.add(torso_hem(rig, g, L), "top", "top")
    # mangas
    sl = t["sleeve"]
    if kind in ("tank", "vest"):
        sl = "none"
    if kind == "dress" and sl == "short":
        sl = "short"
    up_to = {"none": 0.0, "short": 0.52, "three_quarter": 1.0, "long": 1.0}[sl]
    fo_to = {"none": 0.0, "short": 0.0, "three_quarter": 0.55, "long": 1.0}[sl]
    sg = g + 0.003
    for s in ("l", "r"):
        if sl == "none":
            continue
        parts = B.arm_parts(rig, s, grow=sg, upper=True, fore=fo_to > 0, upper_to=up_to)
        if fo_to > 0:
            parts = B.arm_parts(rig, s, grow=sg, upper=True, fore=False, upper_to=1.0)
            el, wr = J["el_" + s], J["wr_" + s]
            end = el + (wr - el) * fo_to
            parts.append(S.Sphere(el, 0.0255 * d.build + sg))
            parts.append(RC(el, end, 0.0245 * d.build + sg, (0.0245 + (0.0175 - 0.0245) * fo_to) * d.build + sg))
        scene.add(S.Blob(parts, 0.012), "top", "sleeve_" + s)
        sh, el, wr = J["sh_" + s], J["el_" + s], J["wr_" + s]
        if sl in ("long", "three_quarter"):
            e = el + (wr - el) * fo_to
            cuff(scene, el, e, (0.0245 + (0.0175 - 0.0245) * fo_to) * d.build + sg, "top2" if kind != "tshirt" else "top", "cuff_" + s)
        else:
            e = sh + (el - sh) * up_to
            cuff(scene, sh, e, (0.031 + (0.025 - 0.031) * up_to) * d.build + sg, "top2", "cuff_" + s)
    # cuello y solapas
    if t["collar"] and kind not in ("tank", "armor"):
        nb = J["neck_base"]
        Rn = Fm["neck"]
        rad = 0.040 * d.build ** 0.5 + g * 0.5
        if kind in ("shirt", "blouse", "jacket", "coat", "uniform"):
            scene.add(S.Ring(nb + Rn[:, 1] * 0.012, rad + 0.003, rad * 0.95, 0.0075, Rn), "top2", "collar")
        elif kind in ("hoodie",):
            scene.add(S.Ring(nb + Rn[:, 1] * 0.006, rad + 0.012, rad * 1.05, 0.016, Rn), "top", "collar")
        else:
            scene.add(S.Ring(nb + Rn[:, 1] * 0.004, rad, rad * 0.92, 0.0045, Rn), "top2", "collar")
    # botones / abertura / vivos
    if kind in ("shirt", "blouse", "jacket", "coat", "uniform", "vest") and lod >= 1:
        n = 5 if kind in ("shirt", "blouse", "uniform") else 4
        for i in range(n):
            f = (i + 0.5) / n
            p = J["chest"] + Rc @ np.array([0.0, 0.06 - 0.17 * f, d.chest_d * 0.5 + g * 0.98], F)
            scene.add(S.Sphere(p, 0.0046), "trim" if kind in ("jacket", "coat", "uniform", "vest") else "top2", "button")
        if t["open"] or kind in ("jacket", "coat", "vest"):
            a = J["chest"] + Rc @ np.array([0.0, 0.075, d.chest_d * 0.5 + g * 0.9], F)
            b = J["chest"] + Rc @ np.array([0.0, -0.12, d.chest_d * 0.5 + g * 0.9], F)
            scene.add(RC(a, b, 0.0022, 0.0022), "top2", "seam")
    if kind == "armor":
        for s, sx in (("l", 1.0), ("r", -1.0)):
            scene.add(E(J["sh_" + s] + Rc @ np.array([sx * 0.012, 0.018, 0], F), (0.050, 0.030, 0.050), Rc), "top2", "pauldron_" + s)


def add_bottom(scene, rig: Rig, card: dict, lod=2):
    bt = card["bottom"]
    kind = bt["kind"]
    if kind == "none":
        return
    d, J, Fm = rig.dims, rig.J, rig.Fm
    Rp = Fm["pelvis"]
    if kind == "skirt":
        L = {"short": 0.10, "knee": 0.27, "long": 0.42}.get("knee")
        scene.add(skirt_blob(rig, 0.27, bt["flare"] + 0.2, 0.006, follow=0.7), "bottom", "skirt")
        return
    g = {"pants": 0.008, "leggings": 0.004, "cargo": 0.010, "shorts": 0.009}[kind]
    pel = S.Blob([E(J["pelvis"] - Rp[:, 1] * 0.01, (d.hip_w * 0.5 + g, 0.058 + g, d.hip_d * 0.5 + g), Rp), S.Sphere(J["hip_l"], 0.058 * d.build + g),
                  S.Sphere(J["hip_r"], 0.058 * d.build + g)], 0.03)
    scene.add(pel, "bottom", "hips")
    for s in ("l", "r"):
        if kind == "shorts":
            parts = B.leg_parts(rig, s, grow=g, thigh=True, shin=False, thigh_to=0.62, knee=False)
            scene.add(S.Blob(parts, 0.02), "bottom", "leg_" + s)
            e = B.lerp(J["hip_" + s], J["kn_" + s], 0.62)
            cuff(scene, J["hip_" + s], e, (0.056 + (0.0345 - 0.056) * 0.62) * d.build + g, "bottom2", "hem_" + s)
        else:
            parts = B.leg_parts(rig, s, grow=g)
            scene.add(S.Blob(parts, 0.02), "bottom", "leg_" + s)
            if bt["cuffs"]:
                cuff(scene, J["kn_" + s], J["an_" + s], 0.0215 * d.build + g, "bottom2", "hem_" + s, 0.006)
        if kind == "cargo":
            side_x = 1.0 if s == "l" else -1.0
            R = S.rot_from_axis(J["kn_" + s] - J["hip_" + s], (0, 0, 1))
            c = B.lerp(J["hip_" + s], J["kn_" + s], 0.5) + R[:, 0] * (side_x * 0.040 * d.build) + R[:, 2] * 0.004
            scene.add(S.RBox(c, (0.014, 0.034, 0.030), R, 0.006), "bottom2", "pocket_" + s)


def add_feet(scene, rig: Rig, card: dict, lod=2):
    ft = card["feet"]
    kind = ft["kind"]
    if kind == "bare":
        return
    d, J, Fm = rig.dims, rig.J, rig.Fm
    for s in ("l", "r"):
        Rf = Fm["foot_" + s]
        an = J["an_" + s]
        k = {"shoes": 0.008, "sneakers": 0.010, "boots": 0.016, "boots_tall": 0.016, "heels": 0.005, "sandals": 0.002}[kind]
        sc = d.foot / 0.152
        wd = d.foot_w / 0.062
        parts = B.foot_parts(rig, s, grow=k, long_=0.004)
        scene.add(S.Blob(parts, 0.016), "boots", "foot_" + s)
        # suela con tacón
        heel_h = 0.026 if kind in ("heels",) else 0.012 if kind in ("boots", "boots_tall") else 0.0
        sole_c = an + Rf @ np.array([0.0, -0.0475 * sc - heel_h * 0.5 + 0.0, 0.040 * sc], F)
        scene.add(S.RBox(sole_c, (0.033 * wd, 0.0065, 0.086 * sc), Rf, 0.004), "sole", "sole_" + s)
        if heel_h > 0:
            scene.add(S.RBox(an + Rf @ np.array([0.0, -0.040 * sc - heel_h * 0.5, -0.030 * sc], F), (0.027 * wd, heel_h * 0.5 + 0.004, 0.026 * sc), Rf, 0.004), "sole", "heel_" + s)
        if kind in ("boots", "boots_tall"):
            frac = 0.34 if kind == "boots" else 0.90
            top = J["an_" + s] + (J["kn_" + s] - J["an_" + s]) * frac
            r_top = (0.0215 + (0.034 - 0.0215) * frac) * d.build + k + 0.002
            scene.add(S.Blob([RC(an - Rf[:, 1] * 0.012, top, 0.0215 * d.build + k + 0.001, r_top), S.Sphere(an, 0.0235 * d.build + k)], 0.01), "boots", "shaft_" + s)
            cuff(scene, an, top, r_top, "boots", "rim_" + s, 0.005)
            if kind == "boots_tall":
                cal = B.lerp(J["kn_" + s], J["an_" + s], 0.30)
                Rs = S.rot_from_axis(J["an_" + s] - J["kn_" + s], (0, 0, 1))
                scene.add(E(cal - Rs[:, 2] * 0.006, (0.0345 * d.build + k, 0.075, 0.0385 * d.build + k), Rs), "boots", "shaft_" + s)
        elif kind == "sneakers":
            scene.add(S.Ring(an + Rf @ np.array([0, -0.01, 0.005], F), 0.030 * wd, 0.034 * sc, 0.004, Rf), "white", "lace_" + s)


def add_gloves(scene, rig: Rig, card: dict, lod=2):
    if card["hands"]["kind"] == "bare":
        return
    for s in ("l", "r"):
        parts = B.hand_parts(rig, s, grow=0.003, fingers=lod >= 2)
        scene.add(S.Blob(parts, 0.008), "gloves", "glove_" + s)
        if card["hands"]["kind"] == "gloves":
            el, wr = rig.J["el_" + s], rig.J["wr_" + s]
            scene.add(RC(wr - unit(wr - el) * 0.045, wr + unit(wr - el) * 0.01, 0.0205 * rig.dims.build, 0.0215 * rig.dims.build), "gloves", "gauntlet_" + s)


def add_belt(scene, rig: Rig, card: dict):
    bl = card["belt"]
    if not bl["on"]:
        return
    d, J, Fm = rig.dims, rig.J, rig.Fm
    Rp = Fm["pelvis"]
    hip_r = d.hip_w * 0.5
    c = J["pelvis"] + Rp[:, 1] * 0.040
    sx = hip_r * 0.92 + 0.021
    sz = d.hip_d * 0.5 * 0.92 + 0.021
    scene.add(S.Ring(c, sx, sz, 0.0085, Rp), "belt", "belt")
    scene.add(S.RBox(c + Rp @ np.array([0, 0, sz + 0.004], F), (0.017, 0.0125, 0.0055), Rp, 0.003), "buckle", "buckle")
    scene.add(S.RBox(c + Rp @ np.array([0, 0, sz + 0.0075], F), (0.009, 0.0065, 0.003), Rp, 0.002), "belt", "buckle")


# ------------------------------------------------------------------------------------------------------------ pelo
def _hp(rig, card):
    c, Rh, r, jaw = B.head_geometry(rig, card)
    hh = rig.dims.head_h
    w = rig.dims.head_w / hh
    H = lambda x, y, z: c + Rh @ np.array([x * hh, y * hh, z * hh], F)  # noqa: E731
    return c, Rh, hh, w, H


def add_hair(scene, rig: Rig, card: dict, lod=2):
    st = card["hair"]["style"]
    if st == "bald":
        return
    d = rig.dims
    c, Rh, hh, w, H0 = _hp(rig, card)
    vol = card["hair"]["volume"]
    ln = card["hair"]["length"]
    hat = card["hat"]["kind"] != "none"
    hr, hr2 = "hair", "hair2"
    # movimiento secundario: lo que cuelga (largo, coleta, trenza) gira sobre la nuca; el casquete y el flequillo no se mueven
    sw, sd = float(rig.pose.get("hair_swing", 0.0)), float(rig.pose.get("hair_side", 0.0))
    pivot = np.array([0.0, 0.12, -0.28], F)
    Rsw = (Rx(sw) @ Rz(sd)).astype(F) if (sw or sd) else None

    def H(x, y, z, hang=False):
        if hang and Rsw is not None:
            q = pivot + Rsw @ (np.array([x, y, z], F) - pivot)
            return H0(float(q[0]), float(q[1]), float(q[2]))
        return H0(x, y, z)
    cx = 0.5 * w * 0.98 + 0.012 * vol
    cap_r = (cx, 0.47 + 0.02 * vol, 0.505 + 0.01 * vol)
    cap = E(H(0, 0.105, -0.095), tuple(v * hh for v in cap_r), Rh)
    parts = [cap]
    if st in ("buzz",):
        scene.add(E(H(0, 0.075, -0.045), (cx * hh * 0.985, 0.445 * hh, 0.47 * hh), Rh), hr, "hair")
        return
    # flequillo / frente
    fringe = {"short": 0.7, "medium": 0.9, "long": 0.8, "wavy_long": 1.0, "bob": 1.0, "ponytail": 0.5, "bun": 0.3, "braid": 0.5, "spiky": 0.6, "curly": 1.0,
              "mohawk": 0.0, "pigtails": 0.6}.get(st, 0.5)
    if fringe > 0.05:
        side = -0.06 * fringe if st in ("wavy_long", "medium", "long") else 0.0
        for sx, off in ((-1, 0.0), (1, 0.0)):
            c0 = H(sx * 0.16 * w + side * sx, 0.275, 0.36)
            parts.append(E(c0, (0.22 * hh * w, 0.085 * hh * fringe + 0.02 * hh, 0.10 * hh), Rh @ _ry(sx * 14)))
        parts.append(E(H(0, 0.325, 0.33), (0.30 * hh * w, 0.06 * hh, 0.12 * hh), Rh))
    sc = scene
    if st in ("long", "wavy_long", "medium", "bob", "curly", "pigtails"):
        length = {"medium": 0.55, "bob": 0.42, "long": 1.15, "wavy_long": 1.0, "curly": 0.7, "pigtails": 0.5}[st] * ln
        back_c = H(0, -0.10 - length * 0.18, -0.30, True)
        parts.append(E(back_c, (cx * hh * 1.08, (0.34 + length * 0.30) * hh, 0.26 * hh * vol), Rh))
        for sx in (-1, 1):
            sc_c = H(sx * (cx * 0.95), 0.0 - length * 0.12, -0.08, True)
            parts.append(E(sc_c, (0.075 * hh * vol, (0.30 + length * 0.22) * hh, 0.20 * hh), Rh))
        if st == "wavy_long":
            for i, sx in enumerate((-1, 1)):
                for j in range(3):
                    cc = H(sx * (cx * 0.95 + 0.03 * (j % 2)), -0.20 - j * 0.20 * length, -0.02 - 0.05 * j, True)
                    sc.add(E(cc, (0.085 * hh, 0.10 * hh, 0.09 * hh), Rh), hr2 if j == 1 else hr, "hair")
    if st == "ponytail":
        base = H(0, 0.10, -0.50)
        tip = H(0.0, 0.10 - 0.55 * ln, -0.50 - 0.20, True)
        mid = (base + tip) * 0.5 + Rh @ np.array([0, 0, -0.10 * hh], F)
        parts.append(S.Sphere(base, 0.07 * hh))
        sc.add(S.Blob([RC(base, mid, 0.07 * hh, 0.085 * hh), RC(mid, tip, 0.085 * hh, 0.035 * hh)], 0.03), hr, "hair")
    if st == "pigtails":
        for sx in (-1, 1):
            base = H(sx * 0.50 * w, 0.04, -0.10)
            tip = H(sx * 0.50 * w + sx * 0.10, 0.04 - 0.55 * ln, -0.10, True)
            sc.add(RC(base, tip, 0.075 * hh, 0.03 * hh), hr, "hair")
    if st == "bun":
        parts.append(S.Sphere(H(0, 0.50, -0.30), 0.19 * hh))
    if st == "braid":
        pts = [H(0, 0.05, -0.52), H(0.02, -0.40, -0.55, True), H(-0.02, -0.85, -0.50, True), H(0.02, -1.25, -0.48, True)]
        for i in range(3):
            sc.add(RC(pts[i], pts[i + 1], (0.085 - 0.012 * i) * hh, (0.085 - 0.012 * (i + 1)) * hh), hr2 if i == 1 else hr, "hair")
    if st == "spiky":
        for i, (x, z, ang) in enumerate([(-0.25, 0.1, -35), (0.0, 0.0, 0), (0.25, 0.1, 35), (-0.15, -0.25, -20), (0.15, -0.25, 20), (0.0, 0.3, 0)]):
            base = H(x * w, 0.42, z)
            tip = base + Rh @ np.array([math.sin(math.radians(ang)) * 0.30 * hh, 0.34 * hh, 0.0], F)
            parts.append(RC(base, tip, 0.12 * hh, 0.015 * hh))
    if st == "mohawk":
        for i in range(6):
            z = 0.28 - i * 0.12
            sc.add(E(H(0, 0.52 - 0.04 * abs(z), z), (0.05 * hh, 0.17 * hh, 0.07 * hh), Rh), hr, "hair")
    if st == "curly":
        for i in range(10):
            a = i / 10 * 2 * math.pi
            sc.add(S.Sphere(H(math.cos(a) * 0.30 * w, 0.30 + 0.05 * math.sin(i * 2), math.sin(a) * 0.32 - 0.05), 0.13 * hh * vol), hr, "hair")
    sc.add(S.Blob(parts, 0.035 * hh), hr, "hair")
    if lod >= 2 and st not in ("buzz", "spiky", "mohawk"):                  # mechones claros que dan textura
        for i in range(5):
            x = (-0.25 + 0.12 * i) * w
            a = H(x, 0.46, 0.05 - 0.05 * i % 3)
            b = H(x * 1.1, 0.30, -0.35)
            sc.add(RC(a, b, 0.016 * hh, 0.012 * hh), hr2, "hair_hi")


def _ry(deg):
    from .skeleton import Ry
    return Ry(deg)


# ------------------------------------------------------------------------------------------------------------ sombreros
def add_hat(scene, rig: Rig, card: dict, lod=2):
    h = card["hat"]
    kind = h["kind"]
    if kind == "none":
        return
    d = rig.dims
    c, Rh, hh, w, H = _hp(rig, card)
    brim = h["brim"]
    if kind in ("cowboy", "sunhat"):
        crown_h = 0.42 * hh if kind == "cowboy" else 0.32 * hh
        base = H(0, 0.285, -0.02)
        sc_x = 0.56 * w * hh
        crown = S.Frustum(base + Rh[:, 1] * (crown_h * 0.5), crown_h * 0.5, (sc_x, 0.60 * hh), (sc_x * 0.88, 0.52 * hh), Rh, r=0.04 * hh)
        scene.add(crown, "hat", "hat")
        # abolladura de arriba (pellizco)
        scene.add(E(base + Rh[:, 1] * (crown_h * 0.98), (sc_x * 0.55, 0.035 * hh, 0.30 * hh), Rh), "hat", "hat")
        scene.add(S.Ring(base + Rh[:, 1] * (0.045 * hh), sc_x * 1.01, 0.61 * hh, 0.028 * hh, Rh), "hat2", "hat_band")
        bw, bd = (0.68 + 0.30 * brim) * hh, (0.70 + 0.22 * brim) * hh
        for sx in (-1, 1):                                           # el ala se levanta a los lados y baja adelante y atrás
            R2 = Rh @ _rz(sx * -11)
            scene.add(E(base + Rh @ np.array([sx * bw * 0.40, 0.012 * hh, 0.0], F), (bw * 0.62, 0.017 * hh, bd), R2), "hat", "brim")
        scene.add(E(base + Rh @ np.array([0, -0.012 * hh, bd * 0.30], F), (bw * 0.55, 0.017 * hh, bd * 0.78), Rh @ _rx(-5)), "hat", "brim")
    elif kind == "cap":
        scene.add(S.Blob([E(H(0, 0.16, -0.06), (0.54 * w * hh, 0.43 * hh, 0.55 * hh), Rh), E(H(0, 0.35, -0.02), (0.50 * w * hh, 0.22 * hh, 0.50 * hh), Rh)], 0.03), "hat", "hat")
        scene.add(E(H(0, 0.20, 0.46), (0.40 * w * hh, 0.018 * hh, 0.30 * hh), Rh @ _rx(10)), "hat2", "visor")
        scene.add(S.Ring(H(0, 0.19, -0.04), 0.545 * w * hh, 0.555 * hh, 0.012 * hh, Rh), "hat2", "hat_band")
    elif kind == "beanie":
        scene.add(S.Blob([E(H(0, 0.16, -0.05), (0.535 * w * hh, 0.46 * hh, 0.545 * hh), Rh), S.Sphere(H(0, 0.58, -0.05), 0.07 * hh)], 0.03), "hat", "hat")
        scene.add(S.Ring(H(0, 0.19, -0.05), 0.54 * w * hh, 0.55 * hh, 0.04 * hh, Rh), "hat2", "hat_band")
    elif kind == "helmet":
        # cúpula que deja la cara al descubierto (el borde delantero queda sobre las cejas), cubrenuca atrás y orejeras a los costados
        parts = [E(H(0, 0.31, -0.05), (0.57 * w * hh, 0.36 * hh, 0.60 * hh), Rh), E(H(0, -0.08, -0.30), (0.50 * w * hh, 0.24 * hh, 0.30 * hh), Rh)]
        for sx in (-1, 1):
            parts.append(E(H(sx * 0.50 * w, 0.04, -0.07), (0.09 * hh, 0.20 * hh, 0.22 * hh), Rh))
        scene.add(S.Blob(parts, 0.035), "hat", "hat")
        scene.add(S.Ring(H(0, 0.30, -0.04), 0.585 * w * hh, 0.62 * hh, 0.016 * hh, Rh @ _rx(-6)), "hat2", "hat_band")
    elif kind == "hood":
        scene.add(S.Blob([E(H(0, 0.10, -0.12), (0.62 * w * hh, 0.60 * hh, 0.68 * hh), Rh), E(H(0, -0.45, -0.20), (0.50 * hh, 0.34 * hh, 0.42 * hh), Rh)], 0.06), "hat", "hat")
    elif kind == "beret":
        scene.add(E(H(0.06, 0.34, -0.04), (0.58 * w * hh, 0.14 * hh, 0.60 * hh), Rh @ _rz(-10)), "hat", "hat")
    elif kind == "bandana":
        scene.add(S.Ring(H(0, 0.22, -0.02), 0.545 * w * hh, 0.56 * hh, 0.04 * hh, Rh @ _rx(-6)), "hat", "hat")
        scene.add(E(H(0, 0.30, -0.03), (0.52 * w * hh, 0.14 * hh, 0.54 * hh), Rh), "hat", "hat")
    elif kind == "headband":
        scene.add(S.Ring(H(0, 0.24, -0.03), 0.54 * w * hh, 0.55 * hh, 0.022 * hh, Rh @ _rx(-8)), "hat", "hat")


def _rx(deg):
    from .skeleton import Rx
    return Rx(deg)


def _rz(deg):
    from .skeleton import Rz
    return Rz(deg)


def add_wardrobe(scene, rig: Rig, card: dict, lod=2):
    add_top(scene, rig, card, lod)
    add_bottom(scene, rig, card, lod)
    add_feet(scene, rig, card, lod)
    add_gloves(scene, rig, card, lod)
    add_belt(scene, rig, card)
    add_hair(scene, rig, card, lod)
    add_hat(scene, rig, card, lod)
