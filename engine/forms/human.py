"""Human anatomy built from scratch with sculpt strokes (units: centimetres; head centre at the origin, face toward +z, y up).

Layers, in the order a painter would block them in: skull and jaw masses → brow / cheekbone / nose / lip planes → sockets and creases
(carves) → eyes, lids → neck muscles → ears. Everything is a parameter, so the same builder makes Niko, a villain or a tourist.
`HeadParams` carries the proportions; `build_head` returns the strokes' names so the painter can query them.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .sculpt import Field, Stroke

SKIN, EYE_W, IRIS, LIPS, HAIR, TEETH, STUBBLE = 0, 1, 2, 3, 4, 5, 6      # material ids reserved for the human builder


@dataclass
class HeadParams:
    height: float = 23.0
    width: float = 15.4
    depth: float = 19.5
    brow: float = 1.0            # brow-ridge heaviness
    nose_len: float = 1.0
    nose_w: float = 1.0
    nose_bridge: float = 1.0
    cheek: float = 1.0           # cheekbone prominence
    jaw_w: float = 1.0           # jaw angle width
    jaw_sq: float = 1.0          # squareness of the chin
    chin: float = 1.0
    lip_full: float = 1.0
    eye_sep: float = 1.0
    eye_size: float = 1.0
    ear: float = 1.0
    skin_tint: tuple = (1.0, 1.0, 1.0)
    gaze: tuple = (0.0, 0.0, 1.0)   # object space
    expression: dict = field(default_factory=lambda: dict(brow_down=0.0, mouth_corner=0.0, squint=0.0))


def _mirror(pts, sx=-1):
    p = np.array(pts, np.float32).copy()
    p[:, 0] *= sx
    return p


def euler(yaw=0.0, pitch=0.0, roll=0.0) -> np.ndarray:
    cy_, sy_, cp, sp, cr, sr = np.cos(yaw), np.sin(yaw), np.cos(pitch), np.sin(pitch), np.cos(roll), np.sin(roll)
    Ry = np.array([[cy_, 0, sy_], [0, 1, 0], [-sy_, 0, cy_]])
    Rx = np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]])
    Rz = np.array([[cr, -sr, 0], [sr, cr, 0], [0, 0, 1]])
    return (Rz @ Rx @ Ry).astype(np.float32)


def build_head(F: Field, P: HeadParams, origin=(0, 0, 0), mats=None, pose=(0.0, 0.0, 0.0), neck_pivot=(0.0, -14.0, -1.0)) -> dict:
    """Adds the head and neck strokes to the field. Returns {name: Stroke}. `pose` = (yaw, pitch, roll) of the head about the neck pivot."""
    mats = mats or dict(skin=SKIN, eye=EYE_W, lips=LIPS)
    o = np.asarray(origin, np.float32)
    S = {}
    sc = P.height / 23.0
    sw = P.width / 15.4
    skin = mats["skin"]

    Rh = euler(*pose)
    piv = np.asarray(neck_pivot, np.float32)

    def T(p):   # to world: scale proportions, rotate the head about the neck pivot, offset
        p = np.asarray(p, np.float32) * np.array([sw, sc, sc], np.float32)
        return ((p - piv) @ Rh.T + piv + o).astype(np.float32)

    def add(name, pts, rad, mat=skin, k=0.0, tag="skin", zs=1.0, mode="add", amount=1.0, tint=None, shape=(1, 1, 1), fixed=False, up=(0, 1, 0), paint=False):
        pts = np.asarray(pts, np.float32)
        pts = T(pts) if pts.ndim == 2 else T(pts.reshape(1, 3))
        rad = (np.asarray(rad, np.float32) * sc)
        if rad.ndim == 0:
            rad = np.full(len(pts), float(rad), np.float32)
        if len(pts) == 1:
            pts = np.vstack([pts, pts + np.array([[0, 0, 1e-3]], np.float32)])
            rad = np.array([rad[0], rad[0]], np.float32)
        st = F.add(Stroke(pts, rad, mat=mat, k=k * sc, mode=mode, amount=amount, name=name, tag=tag, zs=zs, tint=tint, shape=tuple(shape), fixed=fixed, up=tuple(Rh @ np.asarray(up, np.float32)), paint=paint, rot=Rh))
        S[name] = st
        return st

    # --------------------------------------------------------------- 1. masses (one continuous skull + lower-face mass; features are low relief on top)
    add("cranium", [[0, 3.6, -4.2], [0, 3.8, -0.2]], 7.5, k=3.0)
    add("occiput", [[0, 0.0, -5.6]], 6.2, k=2.5)
    add("midface", [[0, -1.2, 2.4]], 5.9, k=3.0, shape=(1, 1.05, 1), fixed=True)
    add("lowerface", [[0, -6.4, 1.6]], 5.6, k=3.0, shape=(1.05, 1.05, 1.05), fixed=True)
    jw = 5.2 * P.jaw_w
    for sx, nm in ((1, "R"), (-1, "L")):
        add("mandible" + nm, [[sx * jw, -2.0, -1.4], [sx * (jw - 0.7), -6.2, -0.4], [sx * 3.5 * P.jaw_sq, -9.7, 2.6], [sx * 1.8 * P.jaw_sq, -11.0, 4.3]], [1.4, 1.4, 1.35, 1.3], k=2.6)
        add("masseter" + nm, [[sx * (jw - 0.1), -3.8, 0.2], [sx * (jw - 0.8), -6.8, 1.2]], 1.2, k=2.4, tag="muscle", shape=(1, 1, 0.7))
    add("chin", [[0, -11.0 * P.chin, 4.5], [0, -10.9 * P.chin, 4.9]], [1.35, 1.25], k=2.6, tag="bone", shape=(1.3, 1, 0.9))
    add("maxilla", [[-2.2, -4.7, 5.0], [0, -4.9, 5.5], [2.2, -4.7, 5.0]], 2.3, k=2.0)
    # --------------------------------------------------------------- 2. planes
    b = P.brow
    add("brow_ridge", [[-5.7, 2.4, 4.6], [-3.4, 3.0, 6.5], [0, 2.9, 6.9], [3.4, 3.0, 6.5], [5.7, 2.4, 4.6]], [1.5 * b, 1.7 * b, 1.7 * b, 1.7 * b, 1.5 * b], mode="bump", amount=0.42 * b, tag="bone")
    add("glabella", [[0, 2.2, 7.1]], 1.6, mode="bump", amount=0.3, tag="bone")
    for sx, nm in ((1, "R"), (-1, "L")):
        c = P.cheek
        add("zygoma" + nm, [[sx * 4.7, -1.4, 5.5], [sx * 6.3, -1.3, 3.3]], [2.0 * c, 2.0 * c], mode="bump", amount=0.28 * c, tag="bone")
        add("cheek_pad" + nm, [[sx * 3.6, -3.7, 5.4]], 3.1, mode="bump", amount=0.34, tag="fat", tint=(1.04, 0.93, 0.90, 0.7))
        add("temple" + nm, [[sx * 6.0, 2.0, 2.2]], 2.5, mode="bump", amount=0.15)
        add("nasolabial" + nm, [[sx * 2.5, -4.7, 7.3], [sx * 3.3, -6.2, 6.8], [sx * 3.4, -7.8, 6.2]], 0.75, mode="carve", amount=0.55, tag="fat")
    # nose
    nl, nw = P.nose_len, P.nose_w
    add("nose_bridge", [[0, 1.4, 7.2], [0, -0.8, 8.0], [0, -3.0 * nl, 8.8]], [1.1 * P.nose_bridge, 1.25, 1.5], mode="bump", amount=0.95, tag="bone")
    add("nose_tip", [[0, -3.5 * nl, 9.2 + 0.4 * nl]], 1.25, mode="bump", amount=0.9, tint=(1.04, 0.92, 0.88, 0.8))
    for sx, nm in ((1, "R"), (-1, "L")):
        add("ala" + nm, [[sx * 1.45 * nw, -3.8 * nl, 8.5 + 0.3 * nl]], 0.95, mode="bump", amount=0.7, tint=(1.04, 0.92, 0.88, 0.8))
        add("nostril" + nm, [[sx * 0.85, -4.3 * nl, 9.0 + 0.3 * nl]], 0.5, mode="carve", amount=1.0)
    # lips
    lf = P.lip_full
    add("upper_lip", [[-3.0, -6.9, 6.4], [-1.3, -6.4, 7.3], [0, -6.1, 7.7], [1.3, -6.4, 7.3], [3.0, -6.9, 6.4]], [0.95 * lf, 1.15 * lf, 1.25 * lf, 1.15 * lf, 0.95 * lf], mat=mats["lips"], mode="bump", amount=0.30 * lf, tag="lip", paint=True)
    add("lower_lip", [[-2.7, -8.1, 6.4], [-1.1, -8.2, 7.2], [0, -8.25, 7.4], [1.1, -8.2, 7.2], [2.7, -8.1, 6.4]], [1.0 * lf, 1.25 * lf, 1.35 * lf, 1.25 * lf, 1.0 * lf], mat=mats["lips"], mode="bump", amount=0.33 * lf, tag="lip", paint=True)
    mc = P.expression.get("mouth_corner", 0.0)
    add("mouth_line", [[-3.4, -7.3 - mc, 6.2], [-1.5, -7.25, 7.4], [0, -7.2, 7.7], [1.5, -7.25, 7.4], [3.4, -7.3 - mc, 6.2]], 0.32, mode="carve", amount=0.85)
    add("philtrum", [[0, -4.9, 8.4], [0, -6.0, 8.0]], 0.5, mode="carve", amount=0.3)
    add("mentolabial", [[-2.0, -9.2, 7.0], [0, -9.4, 7.3], [2.0, -9.2, 7.0]], 0.8, mode="carve", amount=0.4)
    # --------------------------------------------------------------- 3. eyes (ball in a socket, lids wrapped around it)
    ex = 3.4 * P.eye_sep
    er = 1.3 * P.eye_size
    ey, ez = 0.7, 6.0                    # eye-ball centre (y, z)
    sq = P.expression.get("squint", 0.0)
    bd = P.expression.get("brow_down", 0.0)
    def lid_margin(sx, open_h, lift, n=9):
        """Points of a lid margin hugging the eyeball: open_h = height of the margin over the ball centre (+ upper / - lower)."""
        pts = []
        for u in np.linspace(-1, 1, n):
            x = ex + sx * 1.55 * u * P.eye_size * (1 if sx > 0 else 1)
            dx = (x - sx * ex) * sx if False else 1.55 * u * P.eye_size
            y = ey + open_h * (1 - u * u) + lift * (0.3 + 0.7 * abs(u)) * 0.0
            rr2 = (er + 0.28) ** 2 - dx * dx - (open_h * (1 - u * u)) ** 2
            zz = ez + np.sqrt(max(rr2, 0.01))
            xx = sx * ex + (dx if sx > 0 else -dx) * 1.0
            # lateral canthus (u>0) sits slightly higher, medial (u<0) lower and deeper (outer corner up = alert look)
            pts.append([xx, y + 0.18 * u, zz - 0.18 * (1 - abs(u)) * 0.0])
        return pts
    for sx, nm in ((1, "R"), (-1, "L")):
        add("socket" + nm, [[sx * ex, ey + 0.2, ez + 0.6]], 2.3 * P.eye_size, mode="carve", amount=0.30)
        eye = add("eye" + nm, [[sx * ex, ey, ez]], er, mat=mats["eye"], k=0.0, tag="eye")
        eye.extra["gaze"] = (Rh @ np.asarray(P.gaze, np.float32)).astype(np.float32)
        eye.extra["center"] = np.asarray(T([sx * ex, ey, ez]), np.float32).reshape(3)
        eye.extra["radius"] = er * sc
        up = max(0.30, 0.86 - 0.34 * sq - 0.14 * bd)      # opening of the upper lid margin
        lo = -max(0.18, 0.66 - 0.28 * sq)                 # lower lid margin
        add("upper_lid" + nm, lid_margin(sx, up, 0), [0.30, 0.38, 0.42, 0.40, 0.35, 0.31, 0.29, 0.28, 0.26], k=0.35, tag="lid")
        add("lower_lid" + nm, lid_margin(sx, lo, 0), [0.22, 0.26, 0.30, 0.32, 0.32, 0.30, 0.27, 0.24, 0.22], k=0.35, tag="lid")
        add("lid_crease" + nm, [[sx * (ex - 1.3), ey + up + 0.9, ez + 0.9], [sx * ex, ey + up + 1.05, ez + 1.0], [sx * (ex + 1.5), ey + up + 0.7, ez + 0.6]], 0.3, mode="carve", amount=0.45)
        add("eyebag" + nm, [[sx * (ex - 1.2), ey + lo - 0.55, ez + 0.9], [sx * (ex + 1.2), ey + lo - 0.45, ez + 0.5]], 0.5, k=0.6, tag="fat", tint=(0.9, 0.82, 0.84, 0.5))
        add("inner_canthus" + nm, [[sx * (ex - 1.75), ey - 0.05, ez + 0.9]], 0.3, k=0.3, tint=(1.05, 0.7, 0.68, 0.9))
    # --------------------------------------------------------------- 4. ears
    es = P.ear
    for sx, nm in ((1, "R"), (-1, "L")):
        add("ear" + nm, [[sx * 7.35, -0.6, -0.9]], 1.8 * es, k=0.4, tag="ear", tint=(1.05, 0.9, 0.86, 0.5), shape=(0.32, 1.6, 0.95), fixed=True)
        add("concha" + nm, [[sx * 7.7, -0.2, -0.3]], 0.9, mode="carve", amount=0.5)
        add("helix" + nm, [[sx * 7.6, 1.6, -1.6], [sx * 7.8, -0.2, -2.0], [sx * 7.6, -2.2, -1.3]], 0.35, k=0.2, tag="ear", tint=(1.05, 0.88, 0.84, 0.5))
    # --------------------------------------------------------------- 5. neck
    add("neck", [[0, -9.5, -1.8], [0, -15.0, -1.9], [0, -20.0, -1.3]], [5.5, 5.7, 6.0], k=2.4)
    add("adams_apple", [[0, -13.3, 3.3]], 0.95, k=0.8, tag="bone")
    for sx, nm in ((1, "R"), (-1, "L")):
        add("scm" + nm, [[sx * 5.1, -5.5, -1.2], [sx * 4.0, -11.0, 1.0], [sx * 1.9, -19.0, 2.4]], [1.35, 1.35, 1.2], k=1.0, tag="muscle", zs=0.8)
        add("trapezius" + nm, [[sx * 3.5, -8.0, -5.2], [sx * 7.5, -16.5, -3.2], [sx * 14.5, -21.0, -1.2]], [2.2, 2.7, 2.9], k=1.8, tag="muscle", zs=0.9)
        add("clavicle" + nm, [[sx * 1.8, -20.3, 3.1], [sx * 8.5, -20.8, 2.4], [sx * 15.5, -20.2, -0.1]], 0.9, k=0.8, tag="bone", zs=0.85)
    return S
