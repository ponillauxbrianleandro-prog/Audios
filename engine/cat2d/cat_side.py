"""Profile cat of round 6: a FAT naked body (body.py volume lobes) + a fur coat (coat.py) on top. Faces right. Local units = px at scale 1, ground y = 0, up = negative y.
`build(pose, ox, oy, s, coat=True)` returns the draw list in fixed z-order; `draw_all` paints it. `coat=False` gives the "body only" test the owner asked for."""
from __future__ import annotations

import math

import numpy as np
from shapely import affinity
from shapely.geometry import Polygon
from shapely.ops import unary_union

from . import body as BD, draw2d as D, rig2 as R

HEAD_ANCHOR = np.array([385.0, -395.0])
NECK = np.array([300.0, -360.0])
PIVOT = np.array([0.0, -300.0])


class Frame:
    def __init__(self, pose, ox, oy, s):
        self.ox, self.oy, self.s = ox, oy, s
        self.pitch = pose.pitch
        self.nod = pose.head_nod
        self.bob = pose.bob

    def _aff(self, g, rot, origin, dy=0.0):
        g = affinity.rotate(g, rot, origin=tuple(origin)) if rot else g
        g = affinity.translate(g, 0, dy)
        g = affinity.scale(g, self.s, self.s, origin=(0, 0))
        return affinity.translate(g, self.ox, self.oy)

    def torso(self, g):
        return self._aff(g, self.pitch, PIVOT, self.bob)

    def ground(self, g):
        return self._aff(g, 0.0, PIVOT, 0.0)

    def head(self, g):
        """g in head-local px (skull centre = 0,0)."""
        g = affinity.rotate(g, self.nod, origin=(0, 0))
        g = affinity.translate(g, *HEAD_ANCHOR)
        return self.torso(g)

    def pts_torso(self, pts):
        a = np.asarray(pts, float).reshape(-1, 2)
        c, s_ = math.cos(math.radians(self.pitch)), math.sin(math.radians(self.pitch))
        d = a - PIVOT
        r = np.stack([d[:, 0] * c - d[:, 1] * s_, d[:, 0] * s_ + d[:, 1] * c], 1) + PIVOT + [0, self.bob]
        return np.stack([self.ox + r[:, 0] * self.s, self.oy + r[:, 1] * self.s], 1)

    def pts_head(self, pts):
        a = np.asarray(pts, float).reshape(-1, 2)
        c, s_ = math.cos(math.radians(self.nod)), math.sin(math.radians(self.nod))
        r = np.stack([a[:, 0] * c - a[:, 1] * s_, a[:, 0] * s_ + a[:, 1] * c], 1) + HEAD_ANCHOR
        return self.pts_torso(r)

    def pts_ground(self, pts):
        a = np.asarray(pts, float).reshape(-1, 2)
        return np.stack([self.ox + a[:, 0] * self.s, self.oy + a[:, 1] * self.s], 1)


E = BD.ellipse

BARREL_PARTS = [(-6, -306, 262, 176), (176, -312, 132, 172), (-178, -300, 150, 168)]


def barrel_geom():
    return BD.blob([E(*p) for p in BARREL_PARTS], close=36)


def paw_shape(contact, toe_deg, ankle):
    cx, cy = contact
    g = BD.blob([E(cx + 12, cy - 30, 66, 36), E(cx + 62, cy - 20, 30, 24), E(cx + 38, cy - 14, 26, 18)], close=10)
    return affinity.rotate(g, toe_deg, origin=tuple(ankle))


def leg_shape(joints, widths, extra=None):
    ring, _, _ = D.tube([tuple(j) for j in joints], widths, n=10)
    sh = D.poly(ring)
    if extra is not None:
        sh = unary_union([sh, extra])
    if sh.geom_type != "Polygon":
        sh = max(sh.geoms, key=lambda g: g.area)
    return BD.smooth(sh.buffer(10, 10).buffer(-10, 10), 3)


def head_shapes(jc=0.0):
    skull = BD.blob([E(0, 0, 168, 152), E(-6, 58 + jc, 168, 104 + 0.4 * abs(jc)), E(120, 58, 84, 66), E(56, 94 + 0.5 * jc, 116, 58)], close=30)
    muzzle = BD.blob([E(132, 56, 70, 54), E(92, 78, 64, 40)], close=10)
    ear_n = BD.smooth(Polygon([(-70, -92), (-18, -268), (86, -110)]), 4).buffer(10, 8)
    ear_f = BD.smooth(Polygon([(-120, -70), (-96, -240), (-6, -112)]), 4).buffer(10, 8)
    return skull, muzzle, ear_n, ear_f


def build(pose, ox=0.0, oy=0.0, s=1.0, coat=True, coat_fn=None):
    F = Frame(pose, ox, oy, s)
    out = []
    top_t, bot_t = D.air(0.04), D.air(0.38)
    leg_t, leg_b = D.mix(D.air(0.26), D.PALE, 0.32), D.air(0.56)
    paw_t = D.mix(D.PALE, D.air(0.2), 0.10)
    out.append(dict(kind="ground", cx=ox, cy=oy + 6 * s, rx=470 * s, ry=34 * s))

    def lobe(shape, top, bot, name, **kw):
        out.append(dict(kind="lobe", shape=shape, top=top, bot=bot, name=name, kw=kw))

    def leg(name, far):
        L = pose.legs[name]
        front = name.endswith("front")
        J = [tuple(j) for j in L["joints"]]
        wd = (122, 88, 74) if front else (150, 104, 74, 68)
        extra = E(J[0][0] + (6 if front else -8), J[0][1] + 10, 92 if front else 112, 104 if front else 120) if not far else None
        shp = F.ground(leg_shape(J, wd, extra))
        top, bot = (D.shade_of(leg_t, 1.6), D.shade_of(leg_b, 2.2)) if far else (leg_t, leg_b)
        lobe(shp, top, bot, name, bulge=0.95, shadow=not far, facets=7, seed=hash(name) % 97)
        pc = D.shade_of(paw_t, 1.6) if far else paw_t
        lobe(F.ground(paw_shape(L["paw"], L["toe"], L["ankle"])), pc, D.mix(pc, D.air(0.5), 0.5), name + "_paw", bulge=1.0, shadow=not far, facets=4, seed=7)

    leg("far_hind", True); leg("far_front", True)
    # tail: thick tube (plume) behind the body
    ring, centre, _ = D.tube([tuple(p) for p in pose.tail], list(pose.tail_w), n=10)
    tail = BD.smooth(D.poly(ring).buffer(8, 10), 2)
    tail = unary_union([tail, E(pose.tail[-1][0], pose.tail[-1][1], pose.tail_w[-1] * 0.5, pose.tail_w[-1] * 0.5)])
    lobe(F.ground(tail), D.air(0.14), D.air(0.50), "tail", bulge=0.95, facets=8, seed=11)
    if coat_fn:
        out += coat_fn("tail", F, pose)
    # barrel + belly pouch (the pouch jiggles with pose.sec['belly'])
    sec = getattr(pose, "sec", None) or {}
    jb, jc = float(sec.get("belly", 0.0)), float(sec.get("cheek", 0.0))
    barrel = barrel_geom()
    lobe(F.torso(barrel), top_t, bot_t, "torso", bulge=0.97, facets=18, seed=3)
    pouch = E(-4, -168 + jb, 214, 86 + 6 * abs(jb) / 10)
    lobe(F.torso(pouch), D.mix(D.PALE, D.air(0.2), 0.25), D.air(0.46), "belly", bulge=0.9, facets=6, seed=5, shadow=False)
    if coat_fn:
        out += coat_fn("back", F, pose)
    # near hind leg + haunch, near front leg + shoulder
    leg("near_hind", False)
    if coat_fn:
        out += coat_fn("thigh", F, pose)
    leg("near_front", False)
    neck = BD.blob([E(300, -380, 118, 134, rot=-18), E(292, -268, 128, 150)], close=22)
    lobe(F.torso(neck), D.air(0.10), D.air(0.42), "neck_chest", bulge=0.95, facets=9, seed=9)
    if coat_fn:
        out += coat_fn("chest", F, pose)
    # head
    skull, muzzle, ear_n, ear_f = head_shapes(jc)
    lobe(F.head(ear_f), D.shade_of(D.air(0.18), 1.0), D.shade_of(D.air(0.40), 1.4), "ear_far", bulge=1.0, facets=4, seed=2, shadow=False)
    lobe(F.head(skull), D.air(0.08), D.air(0.40), "head", bulge=0.96, facets=16, seed=21)
    lobe(F.head(muzzle), D.mix(D.PALE, D.air(0.14), 0.18), D.mix(D.PALE, D.air(0.42), 0.5), "muzzle", bulge=1.0, facets=5, seed=4, shadow=False)
    lobe(F.head(ear_n), D.air(0.06), D.air(0.34), "ear_near", bulge=1.0, facets=4, seed=6)
    out.append(dict(kind="ear_inner", pts=F.pts_head([(-40, -110), (-4, -226), (58, -118)])))
    if coat_fn:
        out += coat_fn("cheek", F, pose)
    out.append(dict(kind="face", F=F, blink=pose.blink, s=s))
    return out


def draw_face(cv, F, blink, s):
    P = lambda x, y: tuple(F.pts_head([(x, y)])[0])
    yc = -6.0
    sq = 1.0 - 0.94 * blink

    def Q(x, y):
        return P(x, yc + (y - yc) * sq)

    eye = D.catmull([Q(48, -4), Q(86, -36), Q(138, -30), Q(160, 4), Q(112, 30), Q(66, 24)], True, 6, corners=(0, 3))
    cv.fill(eye, D.INK, D.mix(D.INK, D.BLUE, 0.35), 90)
    if blink < 0.7:
        iris = D.catmull([Q(78, -8), Q(108, -28), Q(142, -14), Q(136, 16), Q(104, 26), Q(80, 12)], True, 6)
        cv.fill(iris, D.mix(D.BLUE, D.PALE, 0.30), D.mix(D.air(0.55), D.PALE, 0.15), 90)
        cv.ellipse(*Q(110, -2), 9 * s, 22 * s * sq, D.INK, rot=8)
        cv.ellipse(*Q(130, -20), 8 * s, 8 * s * max(sq, 0.2), (1, 1, 1))
    cv.stroke([P(52, -6), P(88, -38), P(138, -32), P(158, 2)], D.mix(D.air(0.02), D.INK, 0.25), 8 * s)
    cv.stroke([P(70, -58), P(108, -72), P(150, -60)], D.shade_of(D.air(0.14), 1.4), 7 * s, 0.7)
    nose = D.catmull([P(194, 30), P(216, 36), P(212, 58), P(192, 54)], True, 5)
    cv.fill(nose, D.mix((0.29, 0.25, 0.36), D.INK, 0.15))
    cv.stroke([P(204, 60), P(198, 92), P(160, 108)], D.INK, 6 * s)
    for dy, ex, ey in [(-8, 330, 40), (6, 350, 100), (20, 320, 150)]:
        cv.stroke(D.catmull([P(150, 70 + dy), P(210, 66 + dy * 0.6), P((150 + ex) / 2 + 30, (70 + ey) / 2 + dy * 0.3), P(ex, ey)], False, 8), D.PALE, 4 * s, 0.95)


def draw_all(cv, items):
    import skia
    for it in items:
        k = it["kind"]
        if k == "ground":
            cv.ellipse(it["cx"], it["cy"], it["rx"], it["ry"], D.DARKEST, alpha=0.42)
        elif k == "lobe":
            BD.draw_lobe(cv, it["shape"], it["top"], it["bot"], **it["kw"])
        elif k == "ear_inner":
            cv.fill(np.array(D.catmull(it["pts"], True, 5)), D.mix(D.ORANGE, D.air(0.1), 0.45), D.mix(D.air(0.05), D.PALE, 0.3), 90)
        elif k == "face":
            draw_face(cv, it["F"], it["blink"], it["s"])
        elif k == "clump":
            from . import coat as CT
            CT.draw(cv, it["c"])
