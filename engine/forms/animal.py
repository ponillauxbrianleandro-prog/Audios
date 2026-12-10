"""Quadruped rig + sculpt builder for a fat fluffy house cat (centimetres; +x = forward, y up, z = cat's left; paws touch y = 0).

`cat_pose(t, gait)` gives joint targets (analytic trot/walk/idle cycle with 2-bone IK for the legs, spine undulation, tail wave, head bob);
`build_cat(field, params, pose)` turns them into sculpt strokes (fat torso masses, neck, wide cheeky head, ears, eyes + lids, legs, paws, tail).
The strokes keep stable names so `engine.fur` can grow fur on them with the same dense sampling the sculpt used.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .sculpt import Field, Stroke

FUR, EYE, IRIS, NOSE, MOUTH, INNER, PAD, LID = range(8)       # material ids


def Rz(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]], np.float32)


def Ry(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]], np.float32)


def Rx(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]], np.float32)


@dataclass
class CatParams:
    fat: float = 1.12                 # girth of torso / thighs
    scale: float = 1.0
    cheek: float = 1.15               # wide fluffy cheeks
    eye_size: float = 1.15
    gaze: tuple = (1.0, 0.0, 0.0)     # head space
    look: tuple | None = None         # WORLD direction the eyes should point along (e.g. toward the camera); overrides gaze
    blink: float = 0.0                # 0 open .. 1 closed
    mouth: float = 0.0                # 0 closed smile .. 1 open
    ear_flick: tuple = (0.0, 0.0)     # radians, (left, right)
    head: tuple = (0.0, 0.0, 0.0)     # extra head yaw, pitch, roll (radians)


# ----------------------------------------------------------------------------- pose
def ik2(h, t, l1, l2, bend):
    """Planar 2-bone IK in (x, y). bend=+1: joint pushes toward +x, -1 toward -x."""
    d = t - h
    dist = float(np.clip(np.linalg.norm(d), 1e-3, l1 + l2 - 1e-3))
    a = np.arctan2(d[1], d[0])
    cA = np.clip((l1 * l1 + dist * dist - l2 * l2) / (2 * l1 * dist), -1, 1)
    A = np.arccos(cA)
    # direction down (a ~ -90deg): joint forward means angle a + A (counter-clockwise turns toward +x when pointing down)
    k = h + l1 * np.array([np.cos(a + bend * A), np.sin(a + bend * A)], np.float32)
    foot = h + dist * np.array([np.cos(a), np.sin(a)], np.float32)
    return k.astype(np.float32), foot.astype(np.float32)


def cat_pose(t: float, gait: str = "trot", amp: float = 1.0) -> dict:
    """t in seconds. gait: 'trot' | 'walk' | 'idle'. Returns joint targets in the cat's local frame."""
    if gait == "idle":
        br = np.sin(t * 2 * np.pi * 0.35)
        feet = dict(LF=(13.5, 0.0), RF=(13.5, 0.0), LH=(-14.5, 0.0), RH=(-14.5, 0.0))
        return dict(bounce=0.0, pitch=0.01 * br, sway=0.0, breathe=0.012 * br, feet=feet, lifts=dict(LF=0, RF=0, LH=0, RH=0),
                    tail=[0.35 + 0.08 * np.sin(t * 1.3 + i * 0.7) for i in range(7)], head=(0.0, 0.03 * br, 0.0), phase=0.0)
    freq, stride, lift = (1.9, 26.0, 7.0) if gait == "trot" else (1.15, 20.0, 5.5)
    stance = 0.62 if gait == "trot" else 0.72
    phase = (t * freq) % 1.0
    offs = dict(LF=0.0, RH=0.0, RF=0.5, LH=0.5) if gait == "trot" else dict(LH=0.0, LF=0.25, RH=0.5, RF=0.75)
    homes = dict(LF=13.5, RF=13.5, LH=-13.5, RH=-13.5)
    feet, lifts = {}, {}
    for k, o in offs.items():
        p = (phase + o) % 1.0
        if p < stance:
            s = p / stance
            x = homes[k] + stride * amp * (0.5 - s)
            y = 0.0
        else:
            s = (p - stance) / (1 - stance)
            e = s * s * (3 - 2 * s)
            x = homes[k] - stride * amp * 0.5 + stride * amp * e
            y = lift * amp * np.sin(np.pi * s) ** 0.8
        feet[k] = (x, y)
        lifts[k] = y
    w = 2 * np.pi * phase
    bounce = (0.9 if gait == "trot" else 0.45) * amp * np.cos(2 * w)
    pitch = 0.035 * amp * np.sin(2 * w + 0.6)
    sway = 0.06 * amp * np.sin(w)
    tail = [0.55 + 0.30 * np.sin(w - i * 0.65) * (0.4 + i * 0.15) for i in range(7)]
    head = (0.05 * np.sin(w + 0.4), -0.04 * np.cos(2 * w), 0.02 * np.sin(w))
    return dict(bounce=bounce, pitch=pitch, sway=sway, breathe=0.01 * np.sin(w * 3), feet=feet, lifts=lifts, tail=tail, head=head, phase=phase)


# ----------------------------------------------------------------------------- builder
def build_cat(F: Field, P: CatParams, pose: dict, origin=(0, 0, 0), yaw: float = 0.0) -> dict:
    Rc = (Ry(yaw) * P.scale).astype(np.float32)
    o = np.asarray(origin, np.float32)
    f = P.fat
    S = {}

    def W(p):                                           # cat-local -> world
        return (np.asarray(p, np.float32) @ Rc.T + o).astype(np.float32)

    def add(name, pts, rad, mat=FUR, k=0.0, mode="add", amount=1.0, tag="", shape=(1, 1, 1), rot=None, up=(0, 1, 0), paint=False, tint=None):
        pts = np.asarray(pts, np.float32).reshape(-1, 3)
        rad = np.asarray(rad, np.float32)
        rad = np.full(len(pts), float(rad), np.float32) if rad.ndim == 0 else rad
        if len(pts) == 1:
            pts = np.vstack([pts, pts + np.array([[0, 0, 1e-3]], np.float32)])
            rad = np.array([rad[0], rad[0]], np.float32)
        fixed = rot is not None
        R0 = Rc @ (np.asarray(rot, np.float32) if fixed else np.eye(3, dtype=np.float32))
        st = F.add(Stroke(W(pts), rad * P.scale, mat=mat, k=k * P.scale, mode=mode, amount=amount, name=name, tag=tag, shape=tuple(shape), fixed=fixed,
                          rot=R0 if fixed else None, up=tuple(Rc @ np.asarray(up, np.float32)), paint=paint, tint=tint))
        S[name] = st
        return st

    def ell(name, c, ax, rot=None, **kw):
        return add(name, [c], 1.0, shape=ax, rot=np.eye(3, dtype=np.float32) if rot is None else rot, **kw)

    bn, pt, sw, br = pose["bounce"] + 3.0, pose["pitch"], pose["sway"], pose["breathe"]
    # ---------------------------------------------------------------- torso (three fat masses blended)
    Rch, Rhp = Rz(pt) @ Ry(sw), Rz(-0.7 * pt) @ Ry(-sw)
    ell("chest", (10, 26 + bn, 0), (13.2 * (1 + br), 12.6 * f * (1 + br), 12.0 * f), Rch, k=6.0, tag="body")
    ell("belly", (-1, 22.6 + bn, 0), (14.2, 11.4 * f, 12.4 * f), Rz(0.5 * pt), k=6.0, tag="body")
    ell("hips", (-12, 25 + bn, 0), (12.4, 12.4 * f, 11.2 * f), Rhp, k=6.0, tag="body")
    for sz, nm in ((1, "L"), (-1, "R")):
        ell("shoulder" + nm, (11.5, 21.5 + bn, sz * 8.0), (6.8, 8.5, 5.4), Rch, k=4.0, tag="body")
        ell("thigh" + nm, (-12.5, 19.5 + bn, sz * 8.6), (7.6, 9.6, 6.0), Rhp, k=4.0, tag="body")
    # ---------------------------------------------------------------- neck and head
    add("neck", [(17, 32 + bn, 0), (22, 36.5 + bn, 0), (26.5, 39.5 + bn, 0)], [9.2, 8.6, 8.4], k=4.0, tag="neck")
    hy, hp, hr = pose["head"][0] + P.head[0], pose["head"][1] + P.head[1], pose["head"][2] + P.head[2]
    Rh = Rz(hp) @ Ry(hy) @ Rx(hr)
    hc = np.array([31.0, 41.0 + bn, 0.0], np.float32)

    def H(p):
        return hc + Rh @ np.asarray(p, np.float32)

    cz = P.cheek
    ell("skull", H((0, 0, 0)), (9.8, 8.8, 10.4), Rh, k=4.0, tag="head")
    for sz, nm in ((1, "L"), (-1, "R")):
        ell("cheek" + nm, H((2.4, -3.2, sz * 6.8 * cz)), (5.4, 4.6, 4.2 * cz), Rh, k=3.6, tag="head")
        ell("browpad" + nm, H((5.0, 3.6, sz * 4.0)), (2.4, 1.5, 2.8), Rh, k=2.0, tag="head")
    ell("muzzle", H((8.6, -3.3, 0)), (3.8, 3.2, 4.8), Rh, k=3.0, tag="muzzle")
    ell("chin", H((7.0, -5.9, 0)), (2.6, 2.0, 3.1), Rh, k=2.5, tag="muzzle")
    add("nosepad", [H((11.8, -1.4, 0))], 1.1, mat=NOSE, mode="bump", amount=0.5, tag="nose", paint=True)
    add("nosebridge", [H((10.0, 1.0, 0)), H((11.6, -1.0, 0))], 1.2, mode="bump", amount=0.25, tag="muzzle")
    mo = P.mouth
    add("mouth", [H((10.9, -2.5, 0)), H((10.4, -3.8 - 1.2 * mo, 0)), H((9.2, -4.6 - 1.8 * mo, 2.6)), H((7.4, -4.9 - 1.4 * mo, 4.6))], 0.38, mat=MOUTH, mode="bump", amount=0.5, tag="mouth", paint=True)
    add("mouth2", [H((10.9, -2.5, 0)), H((10.4, -3.8 - 1.2 * mo, 0)), H((9.2, -4.6 - 1.8 * mo, -2.6)), H((7.4, -4.9 - 1.4 * mo, -4.6))], 0.38, mat=MOUTH, mode="bump", amount=0.5, tag="mouth", paint=True)
    # ears: flat tapered cups facing forward; inner part painted lighter later
    for sz, nm, fl in ((1, "L", P.ear_flick[0]), (-1, "R", P.ear_flick[1])):
        Re = Rx(sz * fl)
        base, tip = np.array([-1.5, 6.6, sz * 6.2], np.float32), np.array([-3.4 - 0.8 * np.sin(fl), 15.8, sz * (9.8 + 2.0 * np.sin(fl))], np.float32)
        mid = 0.5 * (base + tip) + np.array([0.6, 0, sz * 0.3], np.float32)
        add("ear" + nm, [H(base), H(mid), H(tip)], [4.2, 2.9, 0.5], k=1.2, tag="ear", shape=(1, 1.15, 0.38), up=tuple(Rh @ np.array([1, 0, 0], np.float32)))
        add("earinner" + nm, [H(base + np.array([1.0, 0.5, 0])), H(mid + np.array([1.0, 0, 0]))], [2.2, 1.4], mat=INNER, mode="bump", amount=0.1, tag="earinner", paint=True,
            shape=(1, 1.1, 0.5), up=tuple(Rh @ np.array([1, 0, 0], np.float32)))
    # eyes: ball + lids wrapped around it (blink moves the margins)
    er = 2.7 * P.eye_size
    for sz, nm in ((1, "L"), (-1, "R")):
        ec = H((7.4, 1.8, sz * 5.0))
        eye = add("eye" + nm, [ec], er, mat=EYE, tag="eye")
        if P.look is not None:
            eye.extra["gaze"] = np.asarray(P.look, np.float32) / np.linalg.norm(P.look)
        else:
            eye.extra["gaze"] = (Rc / P.scale @ Rh @ np.asarray(P.gaze, np.float32)).astype(np.float32)
        eye.extra["center"] = ec
        eye.extra["radius"] = er * P.scale
        open_h = (1 - P.blink) * 1.8 * P.eye_size
        n = 9
        up_pts, lo_pts = [], []
        for u in np.linspace(-1, 1, n):
            z = 2.25 * u * P.eye_size
            for sgn, store, h_ in ((1, up_pts, open_h * (1 - u * u) * 0.9 + 0.1), (-1, lo_pts, open_h * (1 - u * u) * 0.9 * 0.7 + 0.08)):
                y = 1.8 + sgn * h_
                rr2 = (er + 0.35) ** 2 - z * z - (sgn * h_) ** 2
                store.append(H((7.4 + np.sqrt(max(rr2, 0.01)), y, sz * 5.0 + z)))
        if P.blink > 0.04:                                  # lids only exist while blinking: open eyes are bare big eyeballs framed by short fur
            add("upperlid" + nm, up_pts, 0.45, mat=LID, k=0.3, tag="lid")
            add("lowerlid" + nm, lo_pts, 0.40, mat=LID, k=0.3, tag="lid")
    # ---------------------------------------------------------------- legs (2-bone IK) and paws
    legs = dict(LF=(12.0, 21.0 + bn, 7.4, "F"), RF=(12.0, 21.0 + bn, -7.4, "F"), LH=(-13.0, 20.5 + bn, 8.2, "H"), RH=(-13.0, 20.5 + bn, -8.2, "H"))
    for k, (hx, hy_, hz, kind) in legs.items():
        fx, fy = pose["feet"][k]
        hip = np.array([hx, hy_], np.float32)
        if kind == "F":
            elbow, foot = ik2(hip, np.array([fx, fy + 4.2], np.float32), 10.5, 11.0, -1)
            pts = [(hip[0], hip[1], hz), (elbow[0], elbow[1], hz * 1.05), (foot[0], foot[1], hz)]
            add("leg" + k, pts, [6.8, 5.4, 4.6], k=2.5, tag="leg")
            pw = (fx + 1.6, fy + 1.9, hz)
        else:
            knee, hock = ik2(hip, np.array([fx - 3.0, fy + 7.0], np.float32), 12.5, 12.5, +1)
            pts = [(hip[0], hip[1], hz), (knee[0], knee[1], hz * 1.05), (hock[0], hock[1], hz)]
            add("leg" + k, pts, [7.6, 5.2, 4.2], k=2.5, tag="leg")
            add("foot" + k, [(hock[0], hock[1], hz), (fx - 0.5, fy + 2.5, hz)], [3.9, 3.6], k=1.5, tag="leg")
            pw = (fx + 1.0, fy + 1.9, hz)
        ell("paw" + k, pw, (4.4, 2.3, 3.3), Rz(-0.25 * min(max(fy / 8, 0), 1)), k=1.5, tag="paw")
        for j, dz in enumerate((-1.5, 0, 1.5)):
            add(f"toe{k}{j}", [(pw[0] + 3.3, pw[1] - 0.5, pw[2] + dz)], 1.15, mode="bump", amount=0.3, tag="paw")
    # ---------------------------------------------------------------- tail (fluffy chain)
    p = np.array([-21.0, 27.0 + bn, 0.0], np.float32)
    ang = 0.0
    pts = [p.copy()]
    for i, a in enumerate(pose["tail"]):
        ang = a * (1.0 if i else 0.9)
        d = np.array([-np.cos(ang * 0.9), np.sin(ang * 0.9), 0.35 * np.sin(sw * 8 + i * 0.5)], np.float32)
        p = p + 5.4 * d / np.linalg.norm(d)
        pts.append(p.copy())
    add("tail", pts, [3.6, 3.9, 4.0, 3.8, 3.4, 2.8, 2.2, 1.6], k=2.5, tag="tail")
    S["_head_frame"] = (hc, Rh)
    return S
