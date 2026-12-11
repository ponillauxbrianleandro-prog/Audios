"""Front-facing bust of the cat (the owner's sketch: wide pink-mauve head, big dark glossy eyes with pink lids, big dark-violet nose, smile, long white whiskers,
white-tufted pointed ears), built the same way as the profile cat: clean big forms -> a few BIG leaf-shaped fur clumps -> added shadow colours.
Local space: head centre (0,0), +x right, y down, ~560 px wide. Painted in fixed z-order, so nothing can cross."""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from . import clumps as CL
from . import draw2d as D
from . import side as S

TAU = 2 * math.pi
NECK = np.array([0.0, 200.0])


@dataclass
class BustPose:
    t: float = 0.0
    tilt: float = 0.0                 # degrees
    dx: float = 0.0
    dy: float = 0.0
    breath: float = 0.0               # -1..1
    blink: float = 0.0
    gaze: tuple = (0.0, 0.0)          # -1..1
    ear_l: float = 0.0
    ear_r: float = 0.0
    sway: np.ndarray = None
    mouth: float = 0.0


def bust_pose(t, blink_times=(1.1, 3.6, 5.2), look=(0.0, 0.0)):
    p = BustPose(t=t)
    p.tilt = 2.4 * math.sin(TAU * t / 4.4) + 0.8 * math.sin(TAU * t / 1.9 + 1.0)
    p.dx = 7.0 * math.sin(TAU * t / 5.6)
    p.dy = 4.0 * math.sin(TAU * t / 3.2 + 0.4)
    p.breath = math.sin(TAU * t / 3.0)
    p.blink = max((math.sin(math.pi * min(max((t - t0) / 0.18, 0), 1)) ** 1.2 if 0 <= (t - t0) <= 0.18 else 0.0) for t0 in blink_times)
    p.gaze = (look[0] + 0.25 * math.sin(TAU * t / 6.1), look[1] + 0.15 * math.sin(TAU * t / 4.7 + 0.8))
    p.ear_l = max(0.0, math.sin(TAU * t / 4.9 + 0.3)) ** 14
    p.ear_r = max(0.0, math.sin(TAU * t / 6.3 + 2.1)) ** 14
    k = np.arange(16)
    p.sway = np.clip(0.03 * np.sin(TAU * t / 2.4 - 0.7 * k) + 0.015 * np.sin(TAU * t / 3.7 + k), -0.08, 0.08)
    return p


class Frame:
    def __init__(self, pose, ox, oy, s):
        self.ox, self.oy, self.s = ox, oy, s
        self.rot = math.radians(pose.tilt)
        self.d = np.array([pose.dx, pose.dy])

    def __call__(self, pts, rigid=False):
        a = np.asarray(pts, float).reshape(-1, 2)
        if not rigid:
            c, s_ = math.cos(self.rot), math.sin(self.rot)
            q = a - NECK
            a = np.stack([q[:, 0] * c - q[:, 1] * s_, q[:, 0] * s_ + q[:, 1] * c], 1) + NECK + self.d
        return np.stack([self.ox + a[:, 0] * self.s, self.oy + a[:, 1] * self.s], 1)


def mir(pts):
    a = np.asarray(pts, float)
    return np.stack([-a[:, 0], a[:, 1]], 1)


def build(pose, ox=0.0, oy=0.0, s=1.0):
    F = Frame(pose, ox, oy, s)
    out = []
    base_top, base_bot = D.air(0.10), D.air(0.40)
    br = 1.0 + 0.012 * pose.breath

    # ground / soft contact shadow is not needed for a bust; the chest ruff sits on the frame edge
    # --- chest ruff behind the head (breathes)
    chest = [(-600, 1000 * br), (-570, 520), (-490, 330), (-340, 226), (-190, 168), (0, 148), (190, 168), (340, 226), (490, 330), (570, 520), (600, 1000 * br)]
    out.append(S.part(F(chest), D.mix(D.air(0.16), D.PALE, 0.35), D.air(0.45), corners=(0, 10), k_shadow=0.22, simplify=4.0, name="chest"))
    G = _clumps(pose, F, s)
    out += G["chin"]
    # --- ears (behind the head): tall, pointed, pale-tufted
    for sgn, tw in ((1, pose.ear_r), (-1, pose.ear_l)):
        er = lambda pts, tw=tw, sgn=sgn: _twitch(pts, tw * 7.0 * sgn, (sgn * 200.0, -150.0))
        outer = [(sgn * 120, -170), (sgn * 175, -345), (sgn * 270, -150), (sgn * 280, -60)]
        out.append(S.part(F(er(outer)), D.air(0.08) if sgn < 0 else D.air(0.10), D.air(0.34), corners=(0, 1, 2, 3), n=5, simplify=0, k_shadow=0.22, k_light=0.10, name=f"ear_{'l' if sgn < 0 else 'r'}"))
        inner = [(sgn * 150, -170), (sgn * 182, -290), (sgn * 238, -160)]
        out.append(dict(kind="ear_inner", pts=F(er(inner))))
        tuft = [(sgn * 168, -200), (sgn * 190, -262), (sgn * 214, -196)]
        out.append(dict(kind="tuft", pts=F(er(tuft))))

    # --- head: wide skull, full cheeks, small chin
    head = [(0, -232), (120, -222), (215, -176), (278, -92), (296, 20), (262, 128), (176, 204), (0, 236), (-176, 204), (-262, 128), (-296, 20), (-278, -92), (-215, -176), (-120, -222)]
    out.append(S.part(F(head), base_top, base_bot, k_shadow=0.22, k_light=0.10, simplify=5.0, name="head"))
    # forehead light plane and cheek shade planes (hard-edged, added after the big form)
    out.append(dict(kind="facet", pts=F([(-190, -168), (0, -212), (190, -168), (120, -96), (0, -120), (-120, -96)]), c=D.light_of(base_top, 1.4), a=0.40))
    out.append(dict(kind="facet", pts=F([(170, 40), (290, 20), (258, 130), (172, 202), (110, 150)]), c=D.shade_of(base_bot, 1.6), a=0.36))
    out.append(dict(kind="facet", pts=F([(-170, 60), (-90, 150), (-150, 205), (-250, 130), (-290, 30)]), c=D.shade_of(base_bot, 1.0), a=0.22))
    # pale brow patches (owner's sketch)
    for sgn in (-1, 1):
        out.append(dict(kind="patch", pts=F([(sgn * 60, -118), (sgn * 130, -148), (sgn * 190, -110), (sgn * 120, -96)]), c=D.light_of(D.PALE, 0.2), a=0.85))

    out += G["top"]

    # --- muzzle: pale two-lobed pad under the nose
    pad = [(0, 76), (46, 70), (92, 92), (98, 140), (52, 168), (0, 158), (-52, 168), (-98, 140), (-92, 92), (-46, 70)]
    out.append(S.part(F(pad), D.mix(D.PALE, D.air(0.12), 0.18), D.mix(D.PALE, D.air(0.4), 0.45), n=6, simplify=1.0, k_shadow=0.18, k_light=0.1, name="muzzle"))
    out += G["cheek"]
    out.append(dict(kind="bust_face", F=F, pose=pose, s=s))
    return out


def _twitch(pts, deg, pivot):
    a = np.asarray(pts, float)
    c, s_ = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    q = a - np.asarray(pivot)
    return np.stack([q[:, 0] * c - q[:, 1] * s_, q[:, 0] * s_ + q[:, 1] * c], 1) + np.asarray(pivot)


def _clumps(pose, F, s):
    g = {"top": [], "cheek": [], "chin": []}
    k = [0]

    def mk(group, root, ang, L, W, t, teeth=3, pale=0.0, bend=0.04):
        p = F([root])[0]
        sw = float(pose.sway[k[0] % len(pose.sway)]); k[0] += 1
        c = CL.make(tuple(p), ang + math.degrees(F.rot), L * s, W * s, teeth=teeth, bend=bend, sway=sw, tooth_depth=0.15, base=D.mix(D.air(t), D.PALE, pale), name=f"{group}{k[0]}")
        g[group].append(dict(kind="clump", c=c, g=group))

    # cheek ruff: big pale plates lying along the cheek and sweeping outward-down (not horizontal wings)
    for sgn, a0 in ((-1, 158.0), (1, 22.0)):
        mk("cheek", (sgn * 190, 40), a0, 170, 88, 0.12, pale=0.74)
        mk("cheek", (sgn * 170, 112), a0 - sgn * -14 * 0 + (-18 if sgn < 0 else 18), 150, 80, 0.18, pale=0.80)
    # crown plates lying along the skull top, sweeping toward the ears (they follow the contour: no horns)
    for sgn, ang in ((-1, 196.0), (1, 344.0)):
        mk("top", (sgn * 36, -205), ang, 150, 62, 0.10, pale=0.15)
    for sgn, ang in ((-1, 214.0), (1, 326.0)):
        mk("top", (sgn * 150, -178), ang, 130, 58, 0.16, pale=0.10)
    # chest shingles in two rows, pale pink -> mauve, pointing down (the Albion collar of plates)
    for i, x in enumerate((-400, -270, -135, 0, 135, 270, 400)):
        mk("chin", (x, 215 + 0.00055 * x * x), 90 + (x / 400.0) * 18, 215, 112, 0.12 + 0.015 * abs(i - 3), pale=0.78)
    for i, x in enumerate((-340, -205, -68, 68, 205, 340)):
        mk("chin", (x, 350 + 0.0004 * x * x), 90 + (x / 400.0) * 14, 215, 112, 0.30 + 0.02 * i, pale=0.45)
    return g


def draw_face(cv, F, pose, s):
    P = lambda x, y: tuple(F([(x, y)])[0])
    # eyes: big, dark, glossy, with a pink lower lid (owner's sketch); iris ring + pupil + catchlights follow the gaze
    gx, gy = pose.gaze
    sq = 1.0 - 0.94 * pose.blink
    for sgn in (-1, 1):
        cx, cy = sgn * 108, 6.0
        ring = []
        for a in np.linspace(0, TAU, 28, endpoint=False):
            ring.append(P(cx + 66 * math.cos(a), cy + 60 * math.sin(a) * sq))
        cv.fill(np.array(ring), D.INK, D.mix(D.INK, D.BLUE, 0.30), 90)
        if pose.blink < 0.6:
            ix, iy = cx + gx * 10, cy + gy * 8
            iris = [P(ix + 50 * math.cos(a), iy + 46 * math.sin(a) * sq) for a in np.linspace(0, TAU, 24, endpoint=False)]
            cv.fill(np.array(iris), D.mix(D.INK, D.BLUE, 0.20), D.mix(D.air(0.62), D.BLUE, 0.30), 90, alpha=0.9)
            pup = [P(ix + 26 * math.cos(a), iy + 34 * math.sin(a) * sq) for a in np.linspace(0, TAU, 20, endpoint=False)]
            cv.fill(np.array(pup), (0.05, 0.02, 0.10))
            hx, hy = P(ix - sgn * 22 + 4, iy - 22 * sq)
            cv.ellipse(hx, hy, 17 * s, 21 * s * max(sq, 0.15), (1, 1, 1), rot=-18)
            hx2, hy2 = P(ix + sgn * 20, iy + 20 * sq)
            cv.ellipse(hx2, hy2, 7 * s, 7 * s * max(sq, 0.15), (1, 1, 1), alpha=0.85)
        low = [P(cx + 62 * math.cos(a), cy + 56 * sq + 60 * math.sin(a) * 0.04 * sq) for a in np.linspace(0.15 * math.pi, 0.85 * math.pi, 8)]
        low = [P(cx + 64 * math.cos(a), cy + 58 * math.sin(a) * sq) for a in np.linspace(0.12 * math.pi, 0.88 * math.pi, 9)]
        cv.stroke(low, D.air(0.0), 8 * s, 0.95)                                           # pink lower lid
        up = [P(cx + 70 * math.cos(a), cy + 62 * math.sin(a) * sq) for a in np.linspace(math.pi * 1.05, math.pi * 1.95, 9)]
        cv.stroke(up, D.shade_of(D.air(0.14), 1.4), 7 * s, 0.9)
    # nose: big rounded dark-violet triangle with a soft highlight; thin smile
    nose = D.catmull([P(-46, 66), P(46, 66), P(54, 88), P(0, 126), P(-54, 88)], True, 6)
    cv.fill(nose, D.mix((0.34, 0.27, 0.42), D.INK, 0.10), D.mix((0.26, 0.20, 0.34), D.INK, 0.25), 90)
    cv.ellipse(*P(-14, 80), 16 * s, 7 * s, D.mix((0.5, 0.45, 0.6), D.PALE, 0.3), rot=-12, alpha=0.7)
    m = pose.mouth * 6.0
    cv.stroke([P(0, 126), P(0, 148 + m)], D.mix((0.30, 0.24, 0.38), D.INK, 0.25), 8 * s)
    cv.stroke([P(0, 148 + m), P(-26, 166 + m), P(-62, 160), P(-92, 134)], D.mix((0.30, 0.24, 0.38), D.INK, 0.25), 8 * s)
    cv.stroke([P(0, 148 + m), P(26, 166 + m), P(62, 160), P(92, 134)], D.mix((0.30, 0.24, 0.38), D.INK, 0.25), 8 * s)
    # long white whiskers (3 per side), gentle curve
    wv = 6.0 * math.sin(TAU * pose.t / 3.3)
    for sgn in (-1, 1):
        for i, (dy, ex, ey) in enumerate([(-8, 380, 70), (10, 400, 138), (28, 360, 205)]):
            a = (sgn * 70, 112 + dy)
            b = (sgn * 200, 100 + dy * 0.4 + wv * 0.3)
            c = (sgn * (ex * 0.78), ey - 20 + wv * 0.5)
            d = (sgn * ex, ey + wv)
            cv.stroke(D.catmull([P(*a), P(*b), P(*c), P(*d)], False, 10), D.PALE, 3.4 * s, 0.95)


def silhouette(items):
    return S.silhouette(items)


def finish(cv, items, strength=1.0):
    S.finish(cv, items, strength)


def draw_all(cv, items):
    for it in items:
        k = it["kind"]
        if k == "bust_face":
            draw_face(cv, it["F"], it["pose"], it["s"])
        elif k == "tuft":
            cv.fill(np.array(D.catmull(it["pts"], True, 5)), D.light_of(D.PALE, 0.3), D.PALE, 90, 0.95)
        elif k == "patch":
            cv.fill(np.array(D.catmull(it["pts"], True, 5)), it["c"], alpha=it["a"])
        elif k == "ear_inner":
            cv.fill(np.array(D.catmull(it["pts"], True, 5)), D.mix(D.air(0.02), D.PALE, 0.55), D.mix(D.air(0.05), D.ORANGE, 0.25), 90)
        else:
            S.draw_all(cv, [it])
