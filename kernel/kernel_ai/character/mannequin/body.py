"""Cuerpo desnudo del maniquí: torso, cabeza, brazos, manos, piernas y pies como blobs suaves a partir del esqueleto ya resuelto.

La ropa (`wardrobe.py`) se construye sobre las mismas medidas y las mismas articulaciones; si una prenda tapa del todo una región, el cuerpo de
esa región no se dibuja (`cover`)."""
from __future__ import annotations

import math

import numpy as np

from . import sdf3 as S
from .skeleton import Rig, frame_from, unit

F = np.float32


def lerp(a, b, t):
    return np.asarray(a, F) * (1 - t) + np.asarray(b, F) * t


def torso_blob(rig: Rig, grow=0.0, hem=None, shoulders=True, bust=True, k=0.045, neck=True, pelvis=True):
    """Pelvis + cintura + pecho (+ hombros, + busto) unidos suavemente. `grow` los infla (para la ropa); `hem` (0..1) corta la pelvis."""
    d, J, Fm = rig.dims, rig.J, rig.Fm
    Rp, Rw, Rc = Fm["pelvis"], Fm["waist"], Fm["chest"]
    b = d.build
    parts = []
    pel_ry = 0.060
    pel_c = J["pelvis"] + Rp[:, 1] * 0.004
    if pelvis:
        parts.append(S.Ellipsoid(pel_c, (d.hip_w * 0.50 + grow, pel_ry + grow, d.hip_d * 0.50 + grow), Rp))
    wa_c = lerp(J["waist"], J["pelvis"], 0.2)
    parts.append(S.Ellipsoid(wa_c, (d.waist_w * 0.50 + grow, 0.072 + grow, d.waist_d * 0.50 + grow), Rw))
    ch_c = J["chest"] + Rc[:, 1] * 0.022
    parts.append(S.Ellipsoid(ch_c, (d.sh_w * 0.41 + grow, 0.092 + grow, d.chest_d * 0.50 + grow), Rc))
    if shoulders:
        for s in ("l", "r"):
            parts.append(S.Sphere(J["sh_" + s], 0.033 * b + grow))
        sh_top = J["shoulder_c"] + Rc[:, 1] * (-0.01)
        parts.append(S.Ellipsoid(sh_top, (d.sh_w * 0.40 + grow, 0.030 + grow, d.chest_d * 0.42 + grow), Rc))
    if neck:
        parts.append(S.RoundCone(J["shoulder_c"] - Rc[:, 1] * 0.03, J["head_base"] + Fm["neck"][:, 1] * 0.012, 0.037 * b ** 0.5 + grow * 0.6, 0.027 * b ** 0.5 + grow * 0.4))
    if bust and d.bust > 0.01:
        for sx in (1.0, -1.0):
            parts.append(S.Ellipsoid(J["chest"] + Rc @ np.array([sx * 0.044, 0.028, d.chest_d * 0.40], F), (0.036 + grow, 0.034 + grow, 0.034 * (0.6 + d.bust) + grow), Rc))
    return S.Blob(parts, k)


def arm_parts(rig: Rig, side: str, grow=0.0, upper=True, fore=True, upper_to=1.0, hand_cap=False):
    d, J = rig.dims, rig.J
    b = d.build
    sh, el, wr = J["sh_" + side], J["el_" + side], J["wr_" + side]
    parts = []
    if upper:
        end = lerp(sh, el, upper_to)
        parts.append(S.RoundCone(sh, end, 0.031 * b + grow, (0.031 + (0.025 - 0.031) * upper_to) * b + grow))
        if upper_to >= 0.999:
            parts.append(S.Sphere(el, 0.0255 * b + grow))
    if fore:
        parts.append(S.RoundCone(el, wr, 0.0245 * b + grow, 0.0175 * b + grow))
        if hand_cap:
            parts.append(S.Sphere(wr, 0.0175 * b + grow))
    return parts


def hand_frame(rig: Rig, side: str):
    d, J = rig.dims, rig.J
    sx = 1.0 if side == "l" else -1.0
    fingers = unit(J["wr_" + side] - J["el_" + side])
    inward = np.array([-sx, 0.0, 0.0], F)
    chest = rig.Fm["chest"]
    inward = chest @ inward
    x = unit(inward - fingers * float(np.dot(inward, fingers)))
    z = sx * np.cross(x, fingers)
    return np.stack([x, fingers, unit(z)], 1).astype(F)


GRIPS = {                    # curvatura de falanges (grados) por dedo: índice, medio, anular, meñique; pulgar
    "open": ([6, 6, 8, 10], 8), "relaxed": ([28, 32, 38, 44], 22), "fist": ([85, 90, 92, 95], 55), "pistol": ([8, 88, 92, 95], 40),
    "rifle": ([60, 70, 75, 80], 45), "hold": ([50, 55, 60, 65], 35), "point": ([5, 88, 92, 95], 20),
}


def hand_parts(rig: Rig, side: str, grow=0.0, fingers=True, grip=None):
    """Palma + dedos (si hay resolución) en el marco de la mano. Devuelve lista de primitivas (para un blob de mano)."""
    d, J = rig.dims, rig.J
    s = d.hand / 0.108
    R = hand_frame(rig, side)
    c = J["wr_" + side] + R[:, 1] * (0.040 * s)
    parts = [S.Ellipsoid(c, (0.0125 * s + grow, 0.039 * s + grow, 0.0245 * s + grow), R)]
    if not fingers:
        parts.append(S.Ellipsoid(J["wr_" + side] + R[:, 1] * (0.07 * s) + R[:, 0] * 0.002, (0.010 * s + grow, 0.030 * s + grow, 0.020 * s + grow), R))
        return parts
    g = grip or rig.pose.get("grip_" + side, "relaxed")
    curls, thumb = GRIPS.get(g, GRIPS["relaxed"])
    zs = (-0.0155, -0.0055, 0.0045, 0.0140)
    seg = (0.019 * s, 0.013 * s, 0.011 * s)
    for i, z in enumerate(zs):
        p = c + R @ np.array([0.0, 0.034 * s, z * s], F)
        phi = 0.0
        for j, L in enumerate(seg):
            phi += math.radians(curls[i] * (0.55 if j == 0 else 0.75 if j == 1 else 0.5))
            q = p + R @ np.array([math.sin(phi) * L, math.cos(phi) * L, 0.0], F)
            parts.append(S.RoundCone(p, q, (0.0058 - 0.0006 * j) * s + grow, (0.0052 - 0.0006 * j) * s + grow))
            p = q
    tb = c + R @ np.array([0.0, -0.010 * s, 0.021 * s], F)
    t1 = tb + R @ np.array([0.004 * s, 0.020 * s, 0.014 * s], F)
    ang = math.radians(thumb)
    t2 = t1 + R @ np.array([math.sin(ang) * 0.015 * s, math.cos(ang) * 0.017 * s, 0.003 * s], F)
    parts.append(S.RoundCone(tb, t1, 0.0085 * s + grow, 0.0070 * s + grow))
    parts.append(S.RoundCone(t1, t2, 0.0068 * s + grow, 0.0055 * s + grow))
    return parts


def leg_parts(rig: Rig, side: str, grow=0.0, thigh=True, shin=True, thigh_to=1.0, shin_from=0.0, knee=True):
    d, J = rig.dims, rig.J
    b = d.build
    hip, kn, an = J["hip_" + side], J["kn_" + side], J["an_" + side]
    parts = []
    if thigh:
        end = lerp(hip, kn, thigh_to)
        parts.append(S.RoundCone(hip, end, 0.056 * b + grow, (0.056 + (0.0345 - 0.056) * thigh_to) * b + grow))
        if thigh_to >= 0.999 and knee:
            parts.append(S.Sphere(kn, 0.0345 * b + grow))
    if shin:
        start = lerp(kn, an, shin_from)
        parts.append(S.RoundCone(start, an, (0.034 + (0.021 - 0.034) * shin_from) * b + grow, 0.0215 * b + grow))
        calf = lerp(kn, an, 0.30 + shin_from * 0.0)
        Rs = S.rot_from_axis(an - kn, (0, 0, 1))
        parts.append(S.Ellipsoid(calf - Rs[:, 2] * 0.006, (0.0345 * b + grow, 0.075 + grow * 0.4, 0.0385 * b + grow), Rs))
    return parts


def foot_parts(rig: Rig, side: str, grow=0.0, long_=0.0):
    d, J, Fm = rig.dims, rig.J, rig.Fm
    Rf = Fm["foot_" + side]
    an = J["an_" + side]
    s = d.foot / 0.152
    w = d.foot_w / 0.062
    L = lambda x, y, z: an + Rf @ np.array([x * w, y * s, z * s], F)  # noqa: E731
    parts = [S.Ellipsoid(L(0, -0.028, -0.026), (0.026 * w + grow, 0.024 * s + grow, 0.034 * s + grow), Rf),                    # talón
             S.Ellipsoid(L(0, -0.030, 0.030), (0.029 * w + grow, 0.0155 * s + grow, 0.060 * s + grow + long_ * 0.5), Rf),      # empeine y planta
             S.Ellipsoid(L(0, -0.0325, 0.081 + long_), (0.0300 * w + grow, 0.0115 * s + grow, 0.034 * s + grow), Rf)]          # puntera
    return parts


# ------------------------------------------------------------------------------------------------------------ cabeza
def head_geometry(rig: Rig, card: dict):
    """Centro, marco y semiejes del cráneo (para la cara y el pelo)."""
    d = rig.dims
    f = card.get("face", {})
    Rh = rig.Fm["head"]
    c = rig.J["head"]
    rx, ry, rz = d.head_w * 0.5, d.head_h * 0.5, d.head_d * 0.5
    return c, Rh, np.array([rx, ry, rz], F), float(f.get("jaw", 1.0))


def head_parts(rig: Rig, card: dict, grow=0.0):
    d = rig.dims
    c, Rh, r, jaw = head_geometry(rig, card)
    f = card.get("face", {})
    hh = d.head_h
    sk = S.Ellipsoid(c + Rh[:, 1] * (hh * 0.06), (r[0] * 1.00 + grow, r[1] * 0.88 + grow, r[2] * 1.00 + grow), Rh)
    jw = S.Ellipsoid(c + Rh @ np.array([0, -hh * 0.20, hh * 0.04], F), (r[0] * 0.80 * jaw + grow, hh * 0.31 + grow, r[2] * 0.86 + grow), Rh)
    ch = S.Ellipsoid(c + Rh @ np.array([0, -hh * 0.40, hh * 0.20], F), (r[0] * 0.40 * jaw + grow, hh * 0.12 + grow, r[2] * 0.40 + grow), Rh)
    parts = [sk, jw, ch]
    return S.Blob(parts, 0.028), {"nose": float(f.get("nose", 1.0))}


def add_body(scene: S.Scene3, rig: Rig, card: dict, cover: dict, lod: int = 2):
    """Piel: solo lo que ninguna prenda tapa. `cover` = {torso, upper_l/r, fore_l/r, hand_l/r, thigh_l/r, shin_l/r, foot_l/r: True si lo tapa la ropa}."""
    d = rig.dims
    cover = cover or {}
    if not cover.get("torso"):
        scene.add(torso_blob(rig), "skin", "torso")
    else:
        scene.add(S.RoundCone(rig.J["shoulder_c"] - rig.Fm["chest"][:, 1] * 0.03, rig.J["head_base"] + rig.Fm["neck"][:, 1] * 0.012,
                              0.037 * d.build ** 0.5, 0.027 * d.build ** 0.5), "skin", "neck")
    hb, extra = head_parts(rig, card)
    scene.add(hb, "skin", "head")
    c, Rh, r, jaw = head_geometry(rig, card)
    hh = d.head_h
    nz = extra["nose"]
    scene.add(S.Ellipsoid(c + Rh @ np.array([0, -hh * 0.07, r[2] * 0.93], F), (hh * 0.040 * nz, hh * 0.085 * nz, hh * 0.060 * nz), Rh), "skin", "head")
    for sx in (1.0, -1.0):
        scene.add(S.Ellipsoid(c + Rh @ np.array([sx * r[0] * 0.98, -hh * 0.02, -r[2] * 0.05], F), (hh * 0.030, hh * 0.085, hh * 0.060), Rh), "skin", "head")
    for side in ("l", "r"):
        arm = []
        up_c, fo_c = cover.get("upper_" + side), cover.get("fore_" + side)
        arm += arm_parts(rig, side, upper=not up_c, fore=not fo_c, hand_cap=True)
        if not up_c and fo_c:
            arm.append(S.Sphere(rig.J["el_" + side], 0.0255 * d.build))
        if arm:
            scene.add(S.Blob(arm, 0.012), "skin", "arm_" + side)
        if not cover.get("hand_" + side):
            hp = hand_parts(rig, side, fingers=lod >= 2)
            scene.add(S.Blob(hp, 0.006) if lod >= 2 else S.Blob(hp, 0.01), "skin", "hand_" + side)
        leg = leg_parts(rig, side, thigh=not cover.get("thigh_" + side), shin=not cover.get("shin_" + side))
        if leg:
            scene.add(S.Blob(leg, 0.02), "skin", "leg_" + side)
        if not cover.get("foot_" + side):
            scene.add(S.Blob(foot_parts(rig, side), 0.012), "skin", "foot_" + side)
