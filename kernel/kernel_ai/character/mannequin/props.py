"""Equipo del maniquí: armas, mochilas, fundas, insignias, máscaras… Cada pieza se arma en su propio marco (z = hacia donde apunta) y se coloca en la
mano o en su lugar del cuerpo siguiendo el esqueleto. Todo sale de la ficha."""
from __future__ import annotations

import math

import numpy as np

from . import body as B
from . import sdf3 as S
from .skeleton import Rig, Rx, Ry, Rz, frame_from, unit

F = np.float32
RC, E, RB = S.RoundCone, S.Ellipsoid, S.RBox
HELD = ("pistol", "revolver", "rifle", "shotgun", "knife", "sword", "staff", "bow", "shield", "torch", "bottle")
TWO_HAND = ("rifle", "shotgun", "bow", "staff")
SIZES = {"pistol": 1.0, "revolver": 1.1, "rifle": 1.45, "shotgun": 1.45, "knife": 1.0, "sword": 1.0, "staff": 1.0, "bow": 1.0, "shield": 1.0, "torch": 1.0, "bottle": 1.0}
# punto de agarre principal y de apoyo en el marco del arma (x lado, y arriba, z adelante), en unidades de altura
GRIP = {"pistol": ((0, -0.036, -0.012), None), "revolver": ((0, -0.040, -0.016), None), "rifle": ((0, -0.040, -0.040), (0, -0.012, 0.135)),
        "shotgun": ((0, -0.040, -0.040), (0, -0.010, 0.120)), "knife": ((0, 0, -0.04), None), "sword": ((0, 0, -0.05), None), "staff": ((0, 0, 0.0), (0, 0, 0.30)),
        "bow": ((0, 0, 0.0), (0, 0, 0.0)), "shield": ((0, 0, 0.0), None), "torch": ((0, 0, -0.06), None), "bottle": ((0, -0.02, 0), None)}


def held_item(card: dict):
    """(índice, ítem) del arma que va en la mano, o (None, None)."""
    for i, g in enumerate(card["gear"]):
        if g["kind"] in HELD and g["slot"] in ("hand_r", "hand_l"):
            return i, g
    return None, None


def prop_frame(rig: Rig, card: dict, item: dict):
    """Marco 3×3 del arma en la mano principal según `pose['aim']` ({'dir': (dx,dy,dz) en el marco del pecho, 'roll': grados})."""
    side = "r" if item["slot"] == "hand_r" else "l"
    aim = rig.pose.get("aim") or {}
    Rc = rig.Fm["chest"]
    dirc = np.asarray(aim.get("dir", [0.0, 0.0, 1.0]), F)
    z = unit(Rc @ dirc)
    y0 = Rc[:, 1]
    y = y0 - z * float(np.dot(y0, z))
    if np.linalg.norm(y) < 1e-3:
        y = Rc[:, 2]
    y = unit(y)
    x = np.cross(y, z)
    R = np.stack([unit(x), y, z], 1).astype(F)
    roll = float(aim.get("roll", 0.0))
    if roll:
        R = R @ Rz(roll)
    gm, _ = GRIP[item["kind"]]
    sz = item["size"] * SIZES.get(item["kind"], 1.0)
    palm = rig.J["wr_" + side] + unit(rig.J["wr_" + side] - rig.J["el_" + side]) * 0.04
    origin = palm - R @ (np.asarray(gm, F) * sz)
    return R, origin, side, sz


GUN_THICK = {"pistol": 1.15, "revolver": 1.15, "rifle": 1.25, "shotgun": 1.25}     # armas un poco más robustas que las reales: a 40–80 px de alto un caño de 1 px desaparece
# y el arma es lo que más cuenta de quién es el personaje (la del soldado de tu imagen es enorme y gruesa, como suele dibujarse en un juego).


def _pistol(sc, R, o, sz, role, rolem, revolver=False):
    P = lambda x, y, z: o + R @ (np.array([x, y, z], F) * sz)  # noqa: E731
    s = sz
    T = GUN_THICK["revolver" if revolver else "pistol"]
    sc.add(RC(P(0, 0.022, 0.015), P(0, 0.022, 0.118 if revolver else 0.105), 0.0068 * s * T), rolem, "gun")
    sc.add(RB(P(0, 0.016, 0.004), (0.0085 * s * T, 0.017 * s * T, 0.040 * s), R, 0.004 * s), rolem, "gun")
    if revolver:
        Rz_ = S.rot_from_axis(R @ np.array([0, 0, 1], F), tuple(R @ np.array([0, 1, 0], F)))
        sc.add(S.Frustum(P(0, 0.018, 0.036), 0.020 * s * (1 + (T - 1) * 0.6), (0.0175 * s * T, 0.0175 * s * T), (0.0175 * s * T, 0.0175 * s * T), Rz_, r=0.003 * s), rolem, "gun")
        sc.add(RB(P(0, 0.040, -0.026), (0.0035 * s * T, 0.009 * s, 0.006 * s), R, 0.002 * s), rolem, "gun")           # martillo
    else:
        sc.add(RB(P(0, 0.026, 0.040), (0.0105 * s * T, 0.0125 * s * T, 0.072 * s), R, 0.004 * s), rolem, "gun")        # corredera
    gr = R @ Rx(-17)
    sc.add(RB(P(0, -0.030, -0.014), (0.0105 * s * T, 0.039 * s, 0.0165 * s * T), gr, 0.004 * s), role, "grip")
    sc.add(S.Ring(P(0, -0.0005, 0.020), 0.0085 * s, 0.0135 * s, 0.0032 * s, R @ Rx(90) @ Rz(0)), rolem, "gun")
    sc.add(RC(P(0, 0.004, 0.012), P(0, -0.008, 0.008), 0.0026 * s), rolem, "gun")


def _rifle(sc, R, o, sz, role, rolem, shotgun=False):
    P = lambda x, y, z: o + R @ (np.array([x, y, z], F) * sz)  # noqa: E731
    s = sz
    T = GUN_THICK["shotgun" if shotgun else "rifle"]
    sc.add(RB(P(0, 0.006, 0.0), (0.0115 * s * T, 0.021 * s * T, 0.078 * s), R, 0.004 * s), rolem, "gun")                    # caja
    sc.add(RC(P(0, 0.012, 0.07), P(0, 0.012, 0.32), 0.0068 * s * T), rolem, "gun")                                        # cañón
    sc.add(RC(P(0, 0.030, 0.10), P(0, 0.030, 0.23), 0.0048 * s * T), rolem, "gun")                                        # tubo de gases
    sc.add(RB(P(0, 0.002, 0.135), (0.0125 * s * T, 0.0150 * s * T, 0.058 * s), R, 0.005 * s), role, "handguard")             # guardamanos
    sc.add(RB(P(0, 0.030, 0.30), (0.0030 * s * T, 0.0080 * s * T, 0.0030 * s), R, 0.001 * s), rolem, "gun")                  # mira
    sc.add(S.Ring(P(0, 0.012, 0.325), 0.0085 * s * T, 0.0085 * s * T, 0.003 * s, R @ Rx(90)), rolem, "gun")
    sc.add(RB(P(0, -0.013, -0.155), (0.0095 * s * T, 0.027 * s * T, 0.085 * s), R @ Rx(7), 0.005 * s), role, "stock")
    sc.add(RB(P(0, -0.040, -0.040), (0.0095 * s * T, 0.032 * s, 0.0135 * s * T), R @ Rx(-20), 0.004 * s), role, "grip")
    sc.add(S.Blob([RC(P(0, -0.018, 0.035), P(0, -0.062, 0.045), 0.0105 * s * T, 0.0105 * s * T), RC(P(0, -0.062, 0.045), P(0, -0.098, 0.070), 0.0105 * s * T, 0.0105 * s * T)], 0.006 * s), rolem, "mag")
    sc.add(S.Ring(P(0, -0.020, -0.001), 0.0085 * s, 0.025 * s * T, 0.003 * s, R @ Rx(90)), rolem, "gun")
    if shotgun:
        sc.add(RB(P(0, -0.003, 0.17), (0.0135 * s * T, 0.0125 * s * T, 0.05 * s), R, 0.005 * s), role, "handguard")


def _blade(sc, R, o, sz, role, rolem, length, width):
    P = lambda x, y, z: o + R @ (np.array([x, y, z], F) * sz)  # noqa: E731
    sc.add(RB(P(0, 0, length * 0.5 + 0.01), (0.0025 * sz, width * sz, length * 0.5 * sz), R, 0.0015 * sz), rolem, "blade")
    sc.add(RB(P(0, 0, 0.005), (0.004 * sz, width * 1.7 * sz, 0.004 * sz), R, 0.002 * sz), rolem, "guard")
    sc.add(RC(P(0, 0, -0.05), P(0, 0, 0.0), 0.0085 * sz), role, "grip")


def add_held(scene, rig: Rig, card: dict):
    i, it = held_item(card)
    if it is None:
        return None
    R, o, side, sz = prop_frame(rig, card, it)
    role, rolem = f"g{i}", f"g{i}b"
    k = it["kind"]
    if k in ("pistol", "revolver"):
        _pistol(scene, R, o, sz, role, rolem, revolver=k == "revolver")
    elif k in ("rifle", "shotgun"):
        _rifle(scene, R, o, sz, role, rolem, shotgun=k == "shotgun")
    elif k == "knife":
        _blade(scene, R, o, sz, role, rolem, 0.12, 0.011)
    elif k == "sword":
        _blade(scene, R, o, sz, role, rolem, 0.42, 0.016)
    elif k == "staff":
        scene.add(RC(o + R @ np.array([0, 0, -0.35], F) * sz, o + R @ np.array([0, 0, 0.55], F) * sz, 0.0085 * sz), role, "staff")
        scene.add(S.Sphere(o + R @ np.array([0, 0, 0.58], F) * sz, 0.022 * sz), rolem, "staff")
    elif k == "torch":
        scene.add(RC(o + R @ np.array([0, 0, -0.06], F) * sz, o + R @ np.array([0, 0, 0.12], F) * sz, 0.009 * sz, 0.012 * sz), role, "torch")
        scene.add(E(o + R @ np.array([0, 0, 0.16], F) * sz, (0.022 * sz, 0.022 * sz, 0.035 * sz), R), "glow", "flame")
    elif k == "shield":
        scene.add(S.Frustum(o + R @ np.array([0, 0, 0.03], F) * sz, 0.012 * sz, (0.085 * sz, 0.11 * sz), (0.085 * sz, 0.11 * sz), R @ Rx(90), r=0.006 * sz), role, "shield")
        scene.add(S.Sphere(o + R @ np.array([0, 0, 0.045], F) * sz, 0.02 * sz), rolem, "shield")
    elif k == "bow":
        pts = [o + R @ np.array([0, y, 0.02 * (1 - (y / 0.30) ** 2)], F) * sz for y in np.linspace(-0.30, 0.30, 9)]
        for a, b in zip(pts[:-1], pts[1:]):
            scene.add(RC(a, b, 0.0055 * sz), role, "bow")
        scene.add(RC(pts[0], pts[-1], 0.0012 * sz), rolem, "string")
    elif k == "bottle":
        scene.add(S.Blob([RC(o + R @ np.array([0, -0.03, 0], F) * sz, o + R @ np.array([0, 0.03, 0], F) * sz, 0.014 * sz), RC(o + R @ np.array([0, 0.03, 0], F) * sz, o + R @ np.array([0, 0.07, 0], F) * sz, 0.007 * sz)], 0.01), role, "bottle")
    flash = float((rig.pose.get("fx") or {}).get("muzzle", 0.0))
    if flash > 0.0 and k in MUZZLE:
        _muzzle_flash(scene, R, o, sz, k, min(flash, 1.0))
    return {"item": i, "side": side, "frame": R, "origin": o, "size": sz}


# boca del arma en su marco (x, y, z) en unidades de altura
MUZZLE = {"pistol": (0, 0.022, 0.105), "revolver": (0, 0.022, 0.118), "rifle": (0, 0.012, 0.325), "shotgun": (0, 0.012, 0.325)}


def _muzzle_flash(scene, R, o, sz, kind, k):
    """Fogonazo: un núcleo alargado hacia adelante y cuatro puntas cruzadas, de luz propia (rol `flash`). `k` ∈ (0, 1] es su intensidad (tamaño)."""
    tip = o + R @ (np.array(MUZZLE[kind], F) * sz)
    P = lambda x, y, z: tip + R @ (np.array([x, y, z], F) * sz * k)  # noqa: E731
    scene.add(E(P(0, 0, 0.030), (0.016 * sz * k, 0.016 * sz * k, 0.046 * sz * k), R), "flash", "flash")
    for ax, ay in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        scene.add(RC(P(0, 0, 0.004), P(ax * 0.062, ay * 0.062, 0.020), 0.0062 * sz * k, 0.0015 * sz * k), "flash", "flash")
    for ax, ay in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
        scene.add(RC(P(0, 0, 0.004), P(ax * 0.040, ay * 0.040, 0.030), 0.0045 * sz * k, 0.0012 * sz * k), "flash", "flash")
    scene.add(RC(P(0, 0, 0.010), P(0, 0, 0.115), 0.0050 * sz * k, 0.0010 * sz * k), "flash", "flash")


def support_target(rig: Rig, card: dict):
    """Punto del mundo donde va la mano de apoyo (armas de dos manos), usando la pose ya resuelta del brazo principal."""
    i, it = held_item(card)
    if it is None or it["kind"] not in TWO_HAND:
        return None, None
    R, o, side, sz = prop_frame(rig, card, it)
    _, gs = GRIP[it["kind"]]
    if gs is None:
        return None, None
    return ("l" if side == "r" else "r"), o + R @ (np.asarray(gs, F) * sz)


# ------------------------------------------------------------------------------------------------------------ equipo en el cuerpo
def add_worn(scene, rig: Rig, card: dict):
    d, J, Fm = rig.dims, rig.J, rig.Fm
    Rp, Rc, Rh = Fm["pelvis"], Fm["chest"], Fm["head"]
    c_head, _, rr, _ = B.head_geometry(rig, card)
    hh = d.head_h
    for i, it in enumerate(card["gear"]):
        k, slot, sz = it["kind"], it["slot"], it["size"]
        role, rolem = f"g{i}", f"g{i}b"
        if k in HELD and slot in ("hand_r", "hand_l"):
            continue
        if k in HELD:                                              # arma enfundada / colgada en la cadera o la espalda
            side = 1.0 if slot.endswith("_l") else -1.0
            if slot.startswith("back"):
                a = J["chest"] - Rc[:, 2] * 0.07 + Rc[:, 0] * 0.04
                scene.add(RC(a + Rc[:, 1] * 0.16, a - Rc[:, 1] * 0.22 + Rc[:, 0] * 0.07, 0.012 * sz), rolem, "slung")
            continue
        if k in ("holster", "pistol", "revolver"):
            side = 1.0 if slot.endswith("_l") else -1.0
            hip = J["hip_" + ("l" if side > 0 else "r")]
            kn = J["kn_" + ("l" if side > 0 else "r")]
            R = S.rot_from_axis(kn - hip, (0, 0, 1))
            c = hip + (kn - hip) * 0.16 + R[:, 0] * (side * (0.052 * d.build + 0.006)) + R[:, 2] * 0.006
            scene.add(RB(c, (0.017 * sz, 0.050 * sz, 0.024 * sz), R, 0.008 * sz), role, "holster")
            gx = c + R[:, 1] * 0.047 * sz
            scene.add(RB(gx + R[:, 2] * -0.004, (0.0095 * sz, 0.022 * sz, 0.0155 * sz), R @ Rx(-14), 0.004 * sz), rolem if False else "grip", "grip")
            scene.add(RC(c - R[:, 1] * 0.02 + R[:, 0] * side * -0.005, hip + Rp[:, 1] * 0.040 + Rp[:, 0] * side * 0.045, 0.004 * sz), role, "strap")
        elif k == "backpack":
            c = J["chest"] - Rc[:, 2] * (d.chest_d * 0.5 + 0.045 * sz) - Rc[:, 1] * 0.005
            scene.add(RB(c, (0.072 * sz, 0.095 * sz, 0.042 * sz), Rc, 0.022 * sz), role, "pack")
            scene.add(RB(c + Rc[:, 1] * 0.03 - Rc[:, 2] * 0.02, (0.068 * sz, 0.05 * sz, 0.032 * sz), Rc, 0.02 * sz), rolem, "pack")
            for s in (1.0, -1.0):
                scene.add(RC(c + Rc[:, 1] * 0.08 + Rc[:, 0] * s * 0.045, J["sh_" + ("l" if s > 0 else "r")] + Rc[:, 2] * 0.0 + Rc[:, 1] * 0.026, 0.008 * sz), role, "strap")
        elif k == "pouch":
            side = 1.0 if slot.endswith("_l") else -1.0
            c = J["pelvis"] + Rp[:, 1] * 0.015 + Rp[:, 0] * side * (d.hip_w * 0.5 + 0.02) + Rp[:, 2] * 0.03
            scene.add(RB(c, (0.020 * sz, 0.030 * sz, 0.026 * sz), Rp, 0.008 * sz), role, "pouch")
            scene.add(RB(c + Rp[:, 1] * 0.018 + Rp[:, 2] * 0.003, (0.0215 * sz, 0.012 * sz, 0.0275 * sz), Rp, 0.006 * sz), rolem, "pouch")
        elif k == "badge":
            side = 1.0
            c = J["chest"] + Rc @ np.array([side * 0.056, 0.058, d.chest_d * 0.5 + 0.016], F)
            n = Rc @ np.array([0, 0, 1], F)
            for ang in range(5):                                       # estrella de cinco puntas
                a1 = math.radians(90 + ang * 72)
                tip = c + Rc @ np.array([math.cos(a1) * 0.024 * sz, math.sin(a1) * 0.024 * sz, 0.0], F)
                scene.add(RC(c, tip, 0.0048 * sz, 0.0016 * sz), role, "badge")
            scene.add(S.Sphere(c, 0.007 * sz), role, "badge")
        elif k == "scarf":
            nb = J["neck_base"]
            Rn = Fm["neck"]
            scene.add(S.Ring(nb + Rn[:, 1] * 0.012, 0.045, 0.043, 0.014 * sz, Rn), role, "scarf")
            scene.add(RC(nb + Rn @ np.array([0.03, 0.0, 0.04], F), nb + Rc @ np.array([0.05, -0.12 * sz, 0.05], F), 0.013 * sz, 0.010 * sz), role, "scarf")
        elif k in ("gas_mask", "mask"):
            c = c_head + Rh @ np.array([0, -hh * 0.14, hh * 0.31], F)
            scene.add(S.Blob([E(c, (hh * 0.33, hh * 0.31, hh * 0.22), Rh), E(c + Rh @ np.array([0, -hh * 0.18, hh * 0.05], F), (hh * 0.24, hh * 0.22, hh * 0.18), Rh)], 0.03 * hh), role, "mask")
            if k == "gas_mask":
                for s in (1.0, -1.0):
                    scene.add(E(c + Rh @ np.array([s * hh * 0.17, hh * 0.10, hh * 0.15], F), (hh * 0.105, hh * 0.085, hh * 0.05), Rh), "glow", "lens")
                    scene.add(S.Ring(c + Rh @ np.array([s * hh * 0.17, hh * 0.10, hh * 0.14], F), hh * 0.115, hh * 0.095, hh * 0.016, Rh @ Rx(90)), rolem, "lens_rim")
                scene.add(S.Frustum(c + Rh @ np.array([0, -hh * 0.18, hh * 0.22], F), hh * 0.07, (hh * 0.075, hh * 0.075), (hh * 0.095, hh * 0.095), Rh @ Rx(90), r=hh * 0.02), rolem, "filter")
            else:
                scene.add(E(c + Rh @ np.array([0, hh * 0.02, hh * 0.04], F), (hh * 0.35, hh * 0.20, hh * 0.20), Rh), role, "mask")
        elif k == "goggles":
            c = c_head + Rh @ np.array([0, hh * 0.04, hh * 0.38], F)
            for s in (1.0, -1.0):
                scene.add(S.Ring(c + Rh @ np.array([s * hh * 0.17, 0, 0], F), hh * 0.115, hh * 0.115, hh * 0.026, Rh @ Rx(90)), role, "goggles")
                scene.add(E(c + Rh @ np.array([s * hh * 0.17, 0, hh * 0.005], F), (hh * 0.10, hh * 0.10, hh * 0.02), Rh), "glow" if False else rolem, "lens")
            scene.add(S.Ring(c_head + Rh[:, 1] * hh * 0.07, rr[0] * 1.06, rr[2] * 1.06, hh * 0.022, Rh), role, "goggles")
        elif k == "glasses":
            c = c_head + Rh @ np.array([0, hh * 0.01, hh * 0.40], F)
            for s in (1.0, -1.0):
                scene.add(S.Ring(c + Rh @ np.array([s * hh * 0.17, 0, 0], F), hh * 0.095, hh * 0.08, hh * 0.010, Rh @ Rx(90)), role, "glasses")
        elif k in ("shoulder_pads", "knee_pads"):
            if k == "shoulder_pads":
                for s, sx in (("l", 1.0), ("r", -1.0)):
                    scene.add(E(J["sh_" + s] + Rc @ np.array([sx * 0.016, 0.022, 0.0], F), (0.046 * sz, 0.032 * sz, 0.054 * sz), Rc), role, "pad")
                    scene.add(S.Ring(J["sh_" + s] + Rc @ np.array([sx * 0.016, 0.010, 0.0], F), 0.044 * sz, 0.052 * sz, 0.006, Rc), rolem, "pad")
            else:
                for s in ("l", "r"):
                    Rs = S.rot_from_axis(J["an_" + s] - J["kn_" + s], (0, 0, 1))
                    scene.add(E(J["kn_" + s] + Rs[:, 2] * 0.030 * d.build, (0.034 * sz, 0.040 * sz, 0.020 * sz), Rs), role, "pad")
        elif k == "bandolier":
            a = J["sh_r"] + Rc[:, 1] * 0.012 + Rc[:, 2] * 0.0
            b = J["pelvis"] + Rp[:, 0] * 0.05 + Rp[:, 1] * 0.03
            n = Rc[:, 2] * (d.chest_d * 0.5 + 0.018)
            scene.add(RC(a + n * 0.9, b + n * 1.05, 0.008 * sz), role, "bandolier")
            for t in np.linspace(0.15, 0.85, 6):
                scene.add(RB((a * (1 - t) + b * t) + n * 1.05, (0.007 * sz, 0.012 * sz, 0.006 * sz), Rc, 0.002 * sz), rolem, "ammo")
        elif k == "cape":
            top = J["shoulder_c"] - Rc[:, 2] * 0.02
            bot = top - Rc[:, 1] * 0.55 * sz - Rc[:, 2] * 0.05
            scene.add(S.Frustum((top + bot) * 0.5 - Rc[:, 2] * 0.045, 0.28 * sz, (0.11 * sz, 0.014), (0.07, 0.012), Rc @ Rz(0), r=0.006), role, "cape")
        elif k in ("bottle", "bag"):
            side = 1.0 if slot.endswith("_l") else -1.0
            c = J["pelvis"] + Rp[:, 0] * side * (d.hip_w * 0.5 + 0.03) - Rp[:, 2] * 0.02
            scene.add(E(c, (0.030 * sz, 0.036 * sz, 0.024 * sz), Rp), role, "bag")
        elif k == "necklace":
            nb = J["neck_base"]
            scene.add(S.Ring(nb - Fm["neck"][:, 1] * 0.012 + Rc[:, 2] * 0.01, 0.040, 0.044, 0.0032, Fm["neck"] @ Rx(12)), rolem, "necklace")
            scene.add(S.Sphere(nb - Rc[:, 1] * 0.030 + Rc[:, 2] * 0.046, 0.0065), role, "pendant")
        elif k == "earrings":
            for s in (1.0, -1.0):
                scene.add(S.Sphere(c_head + Rh @ np.array([s * rr[0] * 1.0, -hh * 0.10, -rr[2] * 0.05], F), 0.0055), rolem, "earring")


def add_props(scene, rig: Rig, card: dict):
    info = add_held(scene, rig, card)
    add_worn(scene, rig, card)
    return info
