"""Upper body for the human builder: torso, shoulders, arms, hands, bomber jacket, collar, turtleneck, hoodie (centimetres; head centre at the origin).

Everything is blocked in with big masses first (chest barrel, shoulders, upper arms, forearms), then secondary forms (pecs under the jacket,
raglan seams, cuffs, collar rolls) and finally cloth carves / bumps (elbow creases, sleeve folds, waistband ribbing). Cloth is painted by material id.
"""
from __future__ import annotations

import numpy as np

from .sculpt import Field, Stroke

(SKIN, EYE_W, IRIS, LIPS, HAIR, TEETH, STUBBLE,
 LEATHER, COLLAR, TURTLE, HOODIE, GLOVE, CUFF, ZIP, SKIN_HAND) = range(15)


def _a(F, name, pts, rad, mat, k=1.5, mode="add", amount=1.0, tag="", shape=(1, 1, 1), fixed=False, up=(0, 1, 0), tint=None, paint=False):
    pts = np.asarray(pts, np.float32).reshape(-1, 3)
    rad = np.asarray(rad, np.float32)
    if rad.ndim == 0:
        rad = np.full(len(pts), float(rad), np.float32)
    if len(pts) == 1:
        pts = np.vstack([pts, pts + np.array([[0, 0, 1e-3]], np.float32)])
        rad = np.array([rad[0], rad[0]], np.float32)
    return F.add(Stroke(pts, rad, mat=mat, k=k, mode=mode, amount=amount, name=name, tag=tag, shape=tuple(shape), fixed=fixed, up=up, tint=tint, paint=paint))


def _blob(F, name, c, ax, mat, k=2.5, tag="", tint=None):
    """Fixed-axis ellipsoid with semi-axes ax = (x, y, z) in cm."""
    return _a(F, name, [c], 1.0, mat, k=k, tag=tag, shape=tuple(ax), fixed=True, tint=tint)


def build_body(F: Field, pose: dict | None = None, mats: dict | None = None) -> dict:
    """Bomber jacket over a hoodie and a turtleneck, arms bent with fingerless gloves held at the chest (Niko-style pose; the numbers are
    the pose: change them for another stance)."""
    P = dict(
        shoulder=17.5, chest_y=-34.0,
        elbowL=(-21.0, -44.0, 3.0), wristL=(-6.0, -32.0, 15.5),       # his right arm (screen-left)
        elbowR=(22.0, -45.0, 4.0), wristR=(3.0, -37.0, 16.5),         # his left arm (screen-right)
    )
    if pose:
        P.update(pose)
    m = dict(leather=LEATHER, collar=COLLAR, turtle=TURTLE, hoodie=HOODIE, glove=GLOVE, cuff=CUFF, skin=SKIN_HAND)
    if mats:
        m.update(mats)
    S = {}

    def rec(st):
        S[st.name] = st
        return st

    sh = P["shoulder"]
    # ----------------------------------------------------------- 1. masses
    rec(_blob(F, "chest", (0, -39.0, -1.5), (17.6, 21.0, 11.0), m["leather"], k=4.0, tag="jacket"))
    rec(_blob(F, "belly", (0, -53.0, -1.5), (18.0, 11.0, 10.6), m["leather"], k=4.0, tag="jacket"))
    rec(_blob(F, "waistband", (0, -66.5, -1.0), (18.0, 6.0, 10.6), m["cuff"], k=2.0, tag="jacket"))
    for sx, nm in ((1, "R"), (-1, "L")):
        rec(_blob(F, "shoulder" + nm, (sx * (sh - 1.0), -22.0, -1.5), (7.0, 6.4, 7.0), m["leather"], k=4.0, tag="jacket"))
        rec(_blob(F, "trapjacket" + nm, (sx * 11.0, -17.0, -3.5), (10.5, 5.6, 7.0), m["leather"], k=3.5, tag="jacket"))
    el, wl, er, wr = (np.array(P[k], np.float32) for k in ("elbowL", "wristL", "elbowR", "wristR"))
    for sx, nm, el_, wr_ in ((-1, "L", el, wl), (1, "R", er, wr)):
        sp = np.array([sx * (sh - 0.5), -23.0, -1.5], np.float32)
        mid_u = 0.5 * (sp + el_) + np.array([sx * 1.4, 0, 0.8], np.float32)
        rec(_a(F, "upperarm" + nm, [sp, mid_u, el_], [6.3, 6.2, 5.5], m["leather"], k=3.0, tag="jacket"))
        mid_f = 0.5 * (el_ + wr_) + np.array([0, 1.2, 2.2], np.float32)
        rec(_a(F, "forearm" + nm, [el_, mid_f, wr_], [5.3, 5.0, 4.0], m["leather"], k=2.5, tag="jacket"))
        dirf = (wr_ - el_) / np.linalg.norm(wr_ - el_)
        c0 = wr_ - dirf * 4.2
        rec(_a(F, "cuff" + nm, [c0, wr_ + dirf * 0.3], [4.3, 3.9], m["cuff"], k=1.0, tag="cuff"))
        # elbow bulge and raglan seam bulk
        rec(_blob(F, "elbowpad" + nm, tuple(el_ + np.array([sx * 1.5, -0.5, -2.2], np.float32)), (4.0, 4.0, 3.6), m["leather"], k=2.0, tag="jacket"))
    # ----------------------------------------------------------- 2. clothing layers on the chest
    for sx, nm in ((1, "R"), (-1, "L")):       # jacket front edges (creases) running from the collar down to the hem, opening toward the hem
        rec(_a(F, "jacketedge" + nm, [[2.2 + sx * 1.6, -31.0, 11.6], [2.2 + sx * 3.6, -44.0, 11.8], [2.2 + sx * 5.6, -60.0, 11.0]], 0.55, m["leather"], mode="carve", amount=0.8, tag="fold"))
    rec(_a(F, "zip", [[2.2, -35.0, 11.5], [2.4, -48.0, 11.8], [2.6, -61.0, 11.2]], 0.28, ZIP, mode="carve", amount=0.45, tag="zip"))
    # collar: stand-up wool roll around the neck, opening into lapels
    for sx, nm in ((1, "R"), (-1, "L")):
        rec(_a(F, "collar" + nm, [[sx * 6.2, -9.0, -6.5], [sx * 9.6, -12.2, 0.8], [sx * 7.6, -18.5, 7.4], [sx * 4.6, -25.5, 10.4], [sx * 3.6, -33.0, 11.4]],
               [2.6, 3.0, 2.8, 2.2, 1.8], m["collar"], k=1.6, tag="collar", shape=(1, 1.1, 0.8)))
    rec(_a(F, "collar_back", [[-6.0, -11.5, -7.8], [0, -11.8, -8.8], [6.0, -11.5, -7.8]], 2.8, m["collar"], k=1.6, tag="collar"))
    # turtleneck ring just above the jacket collar (the neck stays covered)
    rec(_a(F, "turtle_ring", [[-4.6, -14.2, 1.4], [0, -14.6, 3.4], [4.6, -14.2, 1.4]], [4.6, 4.8, 4.6], m["turtle"], k=1.0, tag="turtle"))
    # ----------------------------------------------------------- 3. cloth: pecs, folds, creases
    for sx, nm in ((1, "R"), (-1, "L")):
        rec(_a(F, "pec" + nm, [[sx * 8.0, -31.0, 9.5]], 6.2, m["leather"], mode="bump", amount=0.2, tag="jacket"))
        # sleeve folds: carves across the forearm and the crook of the elbow, plus a longitudinal seam
        e = el if sx < 0 else er
        w = wl if sx < 0 else wr
        for i, t in enumerate((0.28, 0.46, 0.62)):
            c = e + (w - e) * t + np.array([0, 2.6, 1.8], np.float32)
            rec(_a(F, f"fold{nm}{i}", [c + np.array([-3.2, 0.8, 0.8]), c + np.array([0, 0, 1.4]), c + np.array([3.2, -0.8, 0.8])], 0.9, m["leather"], mode="carve", amount=0.9, tag="fold"))
        rec(_a(F, "elbowcrease" + nm, [e + np.array([-4.0, 4.0, 3.0]), e + np.array([0, 3.0, 4.5]), e + np.array([4.0, 4.4, 2.8])], 1.1, m["leather"], mode="carve", amount=0.9, tag="fold"))
        rec(_a(F, "chestfold" + nm, [[sx * 13.0, -26.0, 6.0], [sx * 14.5, -33.0, 6.5], [sx * 13.5, -41.0, 6.0]], 1.2, m["leather"], mode="carve", amount=0.55, tag="fold"))
    # ----------------------------------------------------------- 4. hands (fingerless navy gloves): palm, knuckles, four fingers, thumb
    hands = {}
    for sx, nm, w, e in ((-1, "L", wl, el), (1, "R", wr, er)):
        d = (w - e) / np.linalg.norm(w - e)
        base = w + d * 1.0
        # hand orientation: fingers continue the forearm, curling toward the chest
        side = np.cross(d, np.array([0, 1, 0], np.float32))
        side /= np.linalg.norm(side)
        rec(_blob(F, "palm" + nm, tuple(base + d * 2.6), (4.8, 5.4, 2.6), m["glove"], k=1.2, tag="glove"))
        for i, off in enumerate((-2.4, -0.8, 0.8, 2.4)):
            ln = (6.2, 7.2, 6.8, 5.4)[i] * 1.3
            curl = np.array([0, 0.9, 0.6], np.float32) * (1 + 0.3 * i)
            p0 = base + d * 6.0 + side * off * 1.3
            p1 = p0 + d * ln * 0.55 + curl
            p2 = p1 + d * ln * 0.45 + curl * 1.4
            rec(_a(F, f"finger{nm}{i}", [p0, p1, p2], [1.35, 1.22, 1.1], m["glove"] if i < 3 else m["skin"], k=0.6, tag="finger"))
        thumb = [base + d * 1.8 - side * 3.4 * sx, base + d * 4.2 - side * 4.2 * sx + np.array([0, 0.5, 1.4]), base + d * 6.4 - side * 3.6 * sx + np.array([0, 0.8, 2.4])]
        rec(_a(F, "thumb" + nm, thumb, [1.6, 1.4, 1.2], m["skin"], k=0.6, tag="finger"))
        hands[nm] = base
    S["_hands"] = hands
    return S


def paint_hoodie(F: Field, O: np.ndarray, S: dict, mat=HOODIE):
    """Hoodie triangle visible between the jacket edges (object-space test so it is crisp and follows the creases)."""
    x, y, z = O[..., 0], O[..., 1], O[..., 2]
    w = 1.6 + np.clip(-31.0 - y, 0, None) * 0.095
    reg = (y < -31.0) & (y > -62.0) & (np.abs(x - 2.4) < w) & (z > 5.0) & (F.mat == LEATHER) & F.mask
    F.mat[reg] = mat
    return reg
