"""Constructores paramétricos de sujetos 2D (personajes, criaturas, objetos y escenarios) -> Scene (partes SDF con roles de color).
Un sujeto nunca depende de un estilo: los roles de color se resuelven después con una paleta (la de una cápsula o la elegida por el usuario)."""
from __future__ import annotations

import math

import numpy as np

from ..core.rng import rng
from .sdf import Scene

# ------------------------------------------------------------------------------------------ paletas por defecto
DEFAULT_PALETTE = {
    "skin": "#f0c4a0", "hair": "#5a3a22", "eye": "#2a2233", "white": "#fbf8f0", "blush": "#f08c8c",
    "cloth_a": "#3f7fcf", "cloth_b": "#e8b43c", "boots": "#4a3326", "metal": "#c9d3dc", "wood": "#8a5a36",
    "accent": "#d9553f", "leaf": "#4f9d4a", "leaf_dark": "#2f6f3a", "stone": "#9aa0a6", "sky": "#9fd4f2",
    "grass": "#6bb552", "earth": "#8b6a47", "water": "#4aa3d8", "fur": "#e08a3c", "fur_light": "#f7e3c4", "dark": "#2b2a33",
    "gold": "#f3c93e", "gem": "#4de0d0",
    "cape": "#e8b43c", "hat": "#3f7fcf", "pants": "#3f7fcf", "blade": "#c9d3dc",      # roles propios para poder recolorear sin tocar el resto
}


def _v(a, b):
    return (a[0] + b[0], a[1] + b[1])


def _dir(deg):
    a = math.radians(deg)
    return (math.sin(a), math.cos(a))        # 0° = hacia abajo, +° = hacia +x


def _limb(S, L1, L2, a1, a2):
    d1 = _dir(a1); E = (S[0] + L1 * d1[0], S[1] + L1 * d1[1])
    d2 = _dir(a1 + a2); Hh = (E[0] + L2 * d2[0], E[1] + L2 * d2[1])
    return E, Hh, a1 + a2


POSES = {   # (ángulo superior, ángulo relativo del segmento inferior); 0° = hacia abajo; el signo «hacia afuera» difiere por lado
    "idle":   dict(al=(-13, -7), ar=(13, 7), ll=(-5, 0), lr=(5, 0)),
    "walk":   dict(al=(-20, -30), ar=(10, 12), ll=(-16, 6), lr=(18, 12)),
    "run":    dict(al=(-42, -75), ar=(34, 70), ll=(-30, 42), lr=(26, 24)),
    "jump":   dict(al=(-150, -8), ar=(150, 8), ll=(-24, 44), lr=(24, 44)),
    "attack": dict(al=(-105, -30), ar=(18, 10), ll=(-20, 8), lr=(26, 6)),
    "cheer":  dict(al=(-155, 10), ar=(155, -10), ll=(-8, 0), lr=(8, 0)),
    "wave":   dict(al=(-13, -7), ar=(150, -35), ll=(-5, 0), lr=(5, 0)),
}


def humanoid(p=None, palette=None, seed=0):
    """Personaje de frente. p: head_ratio, build (slim|normal|stocky), pose, hair (short|long|spiky|ponytail|bald|bob),
    hat (None|pointed|helmet|crown|cap), outfit (tunic|robe|armor|dress|overalls), held (None|sword|staff|shield|bow|axe|torch|wand),
    held_hand (l|r), eyes (round|oval|happy), mouth (smile|open|flat), cape (bool), scale."""
    q = dict(head_ratio=0.3, build="normal", pose="idle", hair="short", hat=None, outfit="tunic", held=None, held_hand="r",
             eyes="round", mouth="smile", cape=False, scale=1.0, cx=0.5)
    q.update(p or {})
    pal = dict(DEFAULT_PALETTE); pal.update(palette or {})
    sc = Scene(palette=pal, meta={"kind": "humanoid", "params": q})
    bw = {"slim": 0.82, "normal": 1.0, "stocky": 1.28}[q["build"]]
    Ht = 0.8 * q["scale"]
    fy = 0.92
    cx = q["cx"]
    hr = q["head_ratio"]
    head_h = Ht * hr
    scale = Ht * (1 - hr)
    torso_h = 0.44 * scale
    leg_h = 0.56 * scale
    top = fy - Ht
    head_c = (cx, top + head_h / 2)
    rx, ry = head_h * 0.54, head_h * 0.5
    torso_top = top + head_h * 0.96
    hip_y = torso_top + torso_h
    tw = 0.30 * scale * bw
    pose = POSES[q["pose"]]
    ar = 0.050 * scale * math.sqrt(bw)
    lr = 0.064 * scale * math.sqrt(bw)

    # cuerpo
    def side_limbs(sign, which):
        S = (cx + sign * tw * 0.5, torso_top + 0.10 * torso_h)
        a1, a2 = pose["al" if sign < 0 else "ar"]
        E, Hd, ang = _limb(S, 0.27 * scale, 0.26 * scale, a1, a2)
        return S, E, Hd, ang

    # articulaciones reales (coordenadas normalizadas; L/R = lado de la IMAGEN): sirven para medir el esqueleto automático del motor de personajes
    joints = {"head_top": (cx, top), "neck": (cx, torso_top), "pelvis": (cx, hip_y)}
    for sgn, side in ((-1, "L"), (1, "R")):
        S, E, Hd, _ang = side_limbs(sgn, None)
        H0 = (cx + sgn * tw * 0.26, hip_y - 0.01)
        K, F, _a = _limb(H0, 0.28 * scale, 0.28 * scale, *pose["ll" if sgn < 0 else "lr"])
        joints.update({f"shoulder_{side}": S, f"elbow_{side}": E, f"wrist_{side}": Hd, f"hip_{side}": H0, f"knee_{side}": K, f"ankle_{side}": F})
    sc.meta["joints"] = {k: [round(float(x), 5), round(float(y), 5)] for k, (x, y) in joints.items()}

    # capa (detrás)
    if q["cape"]:
        sc.add("cape", {"type": "poly", "pts": [(cx - tw * 0.55, torso_top + 0.02), (cx + tw * 0.55, torso_top + 0.02),
                                                 (cx + tw * 1.2, hip_y + leg_h * 0.7), (cx - tw * 1.2, hip_y + leg_h * 0.7)], "round": 0.015},
               "cape", z=-20, inflate=0.05, group="cape")
    # pelo trasero largo
    if q["hair"] == "long":
        for sgn in (-1, 1):
            sc.add(f"hair_back_{sgn}", {"type": "bezier_ribbon", "ctrl": [(cx + sgn * rx * 0.85, head_c[1]), (cx + sgn * rx * 1.15, head_c[1] + ry * 0.9),
                                                                       (cx + sgn * rx * 0.9, torso_top + torso_h * 0.5)], "widths": [rx * 0.55, rx * 0.6, rx * 0.3]},
                   "hair", z=-18, inflate=0.03, group="hair")
    # piernas
    for sgn, key in ((-1, "ll"), (1, "lr")):
        H0 = (cx + sgn * tw * 0.26, hip_y - 0.01)
        a1, a2 = pose[key]
        K, F, ang = _limb(H0, 0.28 * scale, 0.28 * scale, a1, a2)
        sc.add(f"leg_up_{sgn}", {"type": "capsule", "a": H0, "b": K, "r0": lr, "r1": lr * 0.9}, "cloth_a" if q["outfit"] == "overalls" else "cloth_b" if q["outfit"] == "armor" else "skin", z=4 + (sgn > 0), inflate=lr, group=f"leg_{sgn}")
        sc.add(f"leg_lo_{sgn}", {"type": "capsule", "a": K, "b": F, "r0": lr * 0.9, "r1": lr * 0.78}, ("cloth_a" if q["outfit"] == "overalls" else "boots" if q["outfit"] != "dress" else "skin"), z=4 + (sgn > 0), inflate=lr, group=f"leg_{sgn}")
        fdir = _dir(ang + 90 * (1 if sgn > 0 else 1))
        sc.add(f"foot_{sgn}", {"type": "ellipse", "c": (F[0] + sgn * 0.012, F[1] + 0.006), "r": (lr * 1.55, lr * 0.85), "rot": 0}, "boots", z=5, inflate=lr * 0.8, group=f"leg_{sgn}")
    # torso
    sc.add("torso", {"type": "poly", "pts": [(cx - tw * 0.5, torso_top), (cx + tw * 0.5, torso_top), (cx + tw * 0.44, hip_y), (cx - tw * 0.44, hip_y)], "round": 0.022 * math.sqrt(bw)},
           "cloth_b" if q["outfit"] == "overalls" else "cloth_a", z=6, inflate=0.05 * bw, group="torso")
    outfit = q["outfit"]
    if outfit in ("tunic", "dress", "robe"):
        flare = {"tunic": 0.55, "dress": 0.95, "robe": 0.8}[outfit]
        ext = {"tunic": 0.16, "dress": 0.34, "robe": 0.62}[outfit] * leg_h
        sc.add("skirt", {"type": "poly", "pts": [(cx - tw * 0.46, hip_y - torso_h * 0.28), (cx + tw * 0.46, hip_y - torso_h * 0.28),
                                                  (cx + tw * flare, hip_y + ext), (cx - tw * flare, hip_y + ext)], "round": 0.02},
               "cloth_a", z=7, inflate=0.05, group="torso")
        sc.add("belt", {"type": "rbox", "c": (cx, hip_y - torso_h * 0.28), "size": (tw * 1.0, 0.026), "round": 0.01}, "cloth_b", z=8, inflate=0.02, group="torso")
        sc.add("buckle", {"type": "rbox", "c": (cx, hip_y - torso_h * 0.28), "size": (0.028, 0.026), "round": 0.005}, "gold", z=9, inflate=0.015, spec=0.5, group="torso")
    if outfit == "overalls":
        sc.add("bib", {"type": "rbox", "c": (cx, torso_top + torso_h * 0.62), "size": (tw * 0.62, torso_h * 0.7), "round": 0.012}, "cloth_a", z=8, inflate=0.03, group="torso")
    if outfit == "armor":
        sc.add("chest_plate", {"type": "poly", "pts": [(cx - tw * 0.52, torso_top), (cx + tw * 0.52, torso_top), (cx + tw * 0.42, hip_y - torso_h * 0.1), (cx - tw * 0.42, hip_y - torso_h * 0.1)], "round": 0.02},
               "metal", z=8, inflate=0.04, spec=0.6, group="torso")
        sc.add("belt", {"type": "rbox", "c": (cx, hip_y - torso_h * 0.06), "size": (tw * 0.95, 0.028), "round": 0.01}, "boots", z=9, inflate=0.02, group="torso")
    # brazos
    held = q["held"]
    for sgn in (-1, 1):
        S, E, Hd, ang = side_limbs(sgn, None)
        sleeve = outfit in ("tunic", "robe", "armor", "dress")
        z0 = 10 + (sgn > 0)
        sc.add(f"arm_up_{sgn}", {"type": "capsule", "a": S, "b": E, "r0": ar * 1.05, "r1": ar}, "cloth_a" if sleeve and outfit != "dress" else "skin", z=z0, inflate=ar, group=f"arm_{sgn}")
        sc.add(f"arm_lo_{sgn}", {"type": "capsule", "a": E, "b": Hd, "r0": ar, "r1": ar * 0.85}, "skin" if outfit != "armor" else "metal", z=z0, inflate=ar, group=f"arm_{sgn}")
        sc.add(f"hand_{sgn}", {"type": "circle", "c": Hd, "r": ar * 1.25}, "skin", z=z0 + 1, inflate=ar, group=f"arm_{sgn}")
        hand_side = -1 if q["held_hand"] == "r" else 1       # la mano derecha del personaje está a la izquierda de la imagen
        if held and sgn == hand_side:
            _held_item(sc, held, Hd, ang, scale, z0 + 3)
    # cuello y cabeza
    sc.add("neck", {"type": "rbox", "c": (cx, top + head_h * 0.96), "size": (tw * 0.34, head_h * 0.16), "round": 0.01}, "skin", z=9, inflate=0.02, group="head")
    for sgn in (-1, 1):
        sc.add(f"ear_{sgn}", {"type": "ellipse", "c": (cx + sgn * rx * 0.97, head_c[1] + ry * 0.1), "r": (rx * 0.14, ry * 0.2)}, "skin", z=19, inflate=0.015, group="head")
    sc.add("head", {"type": "ellipse", "c": head_c, "r": (rx, ry)}, "skin", z=20, inflate=min(rx, ry) * 0.95, group="head")
    _face(sc, head_c, rx, ry, q)
    _hair(sc, head_c, rx, ry, q, hip_y, torso_top, torso_h)
    if q["hat"]:
        _hat(sc, head_c, rx, ry, q["hat"])
    return sc


def _face(sc, c, rx, ry, q):
    ex = rx * 0.4
    ey = c[1] + ry * 0.1
    if q["eyes"] == "happy":
        for sgn in (-1, 1):
            sc.add(f"eye_{sgn}", {"type": "bezier_ribbon", "ctrl": [(c[0] + sgn * ex - rx * 0.16, ey + ry * 0.04), (c[0] + sgn * ex, ey - ry * 0.16), (c[0] + sgn * ex + rx * 0.16, ey + ry * 0.04)],
                                  "widths": [ry * 0.05, ry * 0.07, ry * 0.05]}, "eye", z=24, inflate=0, shade=0, group="face")
    else:
        er = (rx * (0.12 if q["eyes"] == "round" else 0.1), ry * (0.17 if q["eyes"] == "round" else 0.22))
        for sgn in (-1, 1):
            sc.add(f"eye_{sgn}", {"type": "ellipse", "c": (c[0] + sgn * ex, ey), "r": er}, "eye", z=24, inflate=0, shade=0, group="face")
            sc.add(f"eye_hl_{sgn}", {"type": "circle", "c": (c[0] + sgn * ex - er[0] * 0.3, ey - er[1] * 0.35), "r": er[0] * 0.36}, "white", z=25, inflate=0, shade=0, group="face")
    for sgn in (-1, 1):
        sc.add(f"blush_{sgn}", {"type": "ellipse", "c": (c[0] + sgn * rx * 0.58, c[1] + ry * 0.42), "r": (rx * 0.16, ry * 0.09)}, "blush", z=23, inflate=0, shade=0, alpha=0.55, group="face")
    my = c[1] + ry * 0.52
    if q["mouth"] == "smile":
        sc.add("mouth", {"type": "bezier_ribbon", "ctrl": [(c[0] - rx * 0.2, my), (c[0], my + ry * 0.2), (c[0] + rx * 0.2, my)], "widths": [ry * 0.045, ry * 0.055, ry * 0.045]}, "eye", z=24, inflate=0, shade=0, group="face")
    elif q["mouth"] == "open":
        sc.add("mouth", {"type": "ellipse", "c": (c[0], my + ry * 0.04), "r": (rx * 0.14, ry * 0.12)}, "eye", z=24, inflate=0, shade=0, group="face")
    else:
        sc.add("mouth", {"type": "capsule", "a": (c[0] - rx * 0.14, my), "b": (c[0] + rx * 0.14, my), "r0": ry * 0.03}, "eye", z=24, inflate=0, shade=0, group="face")


def _hair(sc, c, rx, ry, q, hip_y, torso_top, torso_h):
    style = q["hair"]
    if style == "bald":
        return
    cap_c = (c[0], c[1] - ry * 0.1)
    face_hole = {"type": "ellipse", "c": (c[0], c[1] + ry * 0.42), "r": (rx * 0.86, ry * 0.8)}
    if style in ("short", "long", "bob", "ponytail"):
        base = {"type": "ellipse", "c": cap_c, "r": (rx * 1.1, ry * 1.1)}
        if style == "bob":
            base = {"type": "union", "items": [base, {"type": "rbox", "c": (c[0], c[1] + ry * 0.2), "size": (rx * 2.2, ry * 1.3), "round": rx * 0.5}], "k": 0.03}
        sc.add("hair", {"type": "sub", "a": base, "b": face_hole}, "hair", z=30, inflate=0.03, group="hair")
    if style == "spiky":
        pts = []
        n = 7
        for i in range(n + 1):
            a = math.radians(200 + i * 140 / n)
            r_out = (1.35 if i % 2 == 0 else 1.05)
            pts.append((c[0] + math.cos(a) * rx * r_out * 1.05, c[1] + math.sin(a) * ry * r_out * 1.05 - ry * 0.05))
        pts += [(c[0] + rx * 0.9, c[1] - ry * 0.05), (c[0] - rx * 0.9, c[1] - ry * 0.05)]
        base = {"type": "poly", "pts": pts, "round": 0.004}
        sc.add("hair", {"type": "sub", "a": base, "b": face_hole}, "hair", z=30, inflate=0.03, group="hair")
    if style == "ponytail":
        sc.add("ponytail", {"type": "bezier_ribbon", "ctrl": [(c[0] + rx * 0.7, c[1] - ry * 0.75), (c[0] + rx * 1.9, c[1] - ry * 0.9), (c[0] + rx * 1.5, c[1] + ry * 0.9)], "widths": [rx * 0.28, rx * 0.4, rx * 0.12]},
               "hair", z=-5, inflate=0.025, group="hair")


def _hat(sc, c, rx, ry, kind):
    if kind == "pointed":
        sc.add("hat_brim", {"type": "ellipse", "c": (c[0], c[1] - ry * 0.62), "r": (rx * 1.55, ry * 0.2)}, "hat", z=34, inflate=0.025, group="hat")
        sc.add("hat", {"type": "poly", "pts": [(c[0] - rx * 0.92, c[1] - ry * 0.62), (c[0] + rx * 0.92, c[1] - ry * 0.62), (c[0] + rx * 0.2, c[1] - ry * 2.0), (c[0] - rx * 0.1, c[1] - ry * 2.2)], "round": 0.01},
               "hat", z=35, inflate=0.04, group="hat")
        sc.add("hat_band", {"type": "rbox", "c": (c[0], c[1] - ry * 0.7), "size": (rx * 1.7, ry * 0.18), "round": 0.006}, "cloth_b", z=36, inflate=0.01, group="hat")
    elif kind == "helmet":
        sc.add("hat", {"type": "inter", "a": {"type": "ellipse", "c": (c[0], c[1] - ry * 0.1), "r": (rx * 1.18, ry * 1.18)},
                       "b": {"type": "rbox", "c": (c[0], c[1] - ry * 0.7), "size": (rx * 3, ry * 1.2), "round": 0.0}}, "metal", z=34, inflate=0.05, spec=0.6, group="hat")
        sc.add("hat_crest", {"type": "rbox", "c": (c[0], c[1] - ry * 1.15), "size": (rx * 0.18, ry * 0.5), "round": 0.01}, "accent", z=35, inflate=0.02, group="hat")
    elif kind == "crown":
        pts = [(c[0] - rx * 0.8, c[1] - ry * 0.7), (c[0] - rx * 0.8, c[1] - ry * 1.5), (c[0] - rx * 0.4, c[1] - ry * 1.1), (c[0], c[1] - ry * 1.65), (c[0] + rx * 0.4, c[1] - ry * 1.1), (c[0] + rx * 0.8, c[1] - ry * 1.5), (c[0] + rx * 0.8, c[1] - ry * 0.7)]
        sc.add("hat", {"type": "poly", "pts": pts, "round": 0.004}, "gold", z=34, inflate=0.025, spec=0.7, group="hat")
        sc.add("gem_hat", {"type": "circle", "c": (c[0], c[1] - ry * 0.95), "r": rx * 0.12}, "accent", z=35, inflate=0.012, spec=0.8, group="hat")
    elif kind == "cap":
        sc.add("hat", {"type": "inter", "a": {"type": "ellipse", "c": (c[0], c[1] - ry * 0.1), "r": (rx * 1.14, ry * 1.14)},
                       "b": {"type": "rbox", "c": (c[0], c[1] - ry * 0.8), "size": (rx * 3, ry * 1.1), "round": 0.0}}, "hat", z=34, inflate=0.04, group="hat")
        sc.add("visor", {"type": "ellipse", "c": (c[0] + rx * 0.2, c[1] - ry * 0.12), "r": (rx * 0.75, ry * 0.16)}, "hat", z=35, inflate=0.02, group="hat")


def _held_item(sc, kind, hand, ang_deg, scale, z):
    # dirección «a lo largo del antebrazo»; el objeto se alza desde la mano
    up = (-math.sin(math.radians(ang_deg)), -math.cos(math.radians(ang_deg)))
    px = (up[1], -up[0])
    def at(t, s=0.0):
        return (hand[0] + up[0] * t + px[0] * s, hand[1] + up[1] * t + px[1] * s)
    if kind == "sword":
        sc.add("blade", {"type": "capsule", "a": at(0.04), "b": at(0.40 * scale / 0.56 * 0.6 + 0.2), "r0": 0.018, "r1": 0.008}, "metal", z=z, inflate=0.014, spec=0.8, group="held")
        sc.add("guard", {"type": "capsule", "a": at(0.04, -0.045), "b": at(0.04, 0.045), "r0": 0.011}, "gold", z=z + 1, inflate=0.01, spec=0.5, group="held")
        sc.add("hilt", {"type": "capsule", "a": at(-0.045), "b": at(0.04), "r0": 0.011}, "boots", z=z + 1, inflate=0.01, group="held")
    elif kind == "axe":
        sc.add("haft", {"type": "capsule", "a": at(-0.05), "b": at(0.34), "r0": 0.011}, "wood", z=z, inflate=0.01, group="held")
        sc.add("axe_head", {"type": "poly", "pts": [at(0.28, 0.0), at(0.36, 0.09), at(0.44, 0.07), at(0.42, -0.02), at(0.34, -0.03)], "round": 0.006}, "metal", z=z + 1, inflate=0.02, spec=0.7, group="held")
    elif kind in ("staff", "wand"):
        L = 0.46 if kind == "staff" else 0.2
        sc.add("staff", {"type": "capsule", "a": at(-0.08), "b": at(L), "r0": 0.011, "r1": 0.009}, "wood", z=z, inflate=0.01, group="held")
        sc.add("orb", {"type": "circle", "c": at(L + 0.025), "r": 0.03 if kind == "staff" else 0.018}, "gem", z=z + 1, inflate=0.025, spec=0.9, group="held")
    elif kind == "torch":
        sc.add("torch", {"type": "capsule", "a": at(-0.04), "b": at(0.22), "r0": 0.011}, "wood", z=z, inflate=0.01, group="held")
        sc.add("flame", {"type": "ellipse", "c": at(0.27), "r": (0.026, 0.045), "rot": -math.degrees(math.atan2(up[0], -up[1]))}, "gold", z=z + 1, inflate=0.03, shade=0.2, group="held")
    elif kind == "shield":
        sc.add("shield", {"type": "poly", "pts": [at(0.1, -0.07), at(0.1, 0.07), at(0.0, 0.07), at(-0.09, 0.0), at(0.0, -0.07)], "round": 0.018}, "cloth_b", z=z, inflate=0.04, spec=0.3, group="held")
        sc.add("emblem", {"type": "circle", "c": at(0.0), "r": 0.022}, "accent", z=z + 1, inflate=0.02, group="held")
    elif kind == "bow":
        sc.add("bow", {"type": "bezier_ribbon", "ctrl": [at(0.26, 0.0), at(0.0, 0.14), at(-0.26, 0.0)], "widths": [0.012, 0.018, 0.012]}, "wood", z=z, inflate=0.012, group="held")
        sc.add("string", {"type": "capsule", "a": at(0.26), "b": at(-0.26), "r0": 0.0025}, "white", z=z + 1, inflate=0, shade=0, group="held")
