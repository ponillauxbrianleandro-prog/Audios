"""The 2D cat in PROFILE (faces right), built from a `rig.Pose`. Albion order of work: clean big forms (barrel, thick legs, big toed paws, wedge head, tall ears),
then a FEW BIG fur clumps (leaf-shaped folded shards) and then the shadow colours added on top. Poster-ramp colours. Fixed z-order => nothing can cross.
`build()` returns the draw list (so the gates can test it); `draw_all()` paints it."""
from __future__ import annotations

import math

import numpy as np
from shapely import affinity
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union

from . import clumps as CL
from . import draw2d as D
from . import rig as R

LIGHT = np.array([-0.55, -0.83])               # unit vector pointing TOWARD the light (upper left)
HEAD_ANCHOR = np.array([338.0, -300.0])        # head centre in torso space
HEAD_S = 1.02                                  # scale applied to the head drawing coordinates (below)
HEAD_REF = np.array([815.0, 520.0])            # the head is authored around this point (canvas px of the first drawing)
NECK = np.array([262.0, -262.0])               # pivot of the head nod


def part_from_shape(shape, top, bot, k_shadow=0.30, k_light=0.12, simplify=4.0, grad=90, name=""):
    x0, y0, x1, y1 = shape.bounds
    wd = min(x1 - x0, y1 - y0)
    li, sh = D.crescents(shape, LIGHT, k_shadow * wd, k_light * wd, simplify=simplify)
    return dict(kind="part", name=name, shape=shape, light=li, shadow=sh, top=top, bot=bot, angle=grad)


def part(pts, top, bot, corners=(), n=7, **kw):
    return part_from_shape(D.poly(D.catmull(pts, True, n, corners)), top, bot, **kw)


def draw_part(cv, p, alpha=1.0):
    cv.fill(p["shape"], p["top"], p["bot"], p["angle"], alpha)
    if not p["shadow"].is_empty:
        cv.fill(p["shadow"], D.shade_of(p["bot"], 1.2), D.shade_of(p["bot"], 2.0), 90, 0.88 * alpha)
    if not p["light"].is_empty:
        cv.fill(p["light"], D.light_of(p["top"], 1.3), alpha=0.60 * alpha)


def _ell(cx, cy, rx, ry, rot=0.0):
    e = affinity.scale(Point(cx, cy).buffer(1.0, 24), rx, ry)
    return affinity.rotate(e, rot, origin=(cx, cy)) if rot else e


class Frame:
    """local px -> canvas px, with the torso pitch/bob and the head nod applied on demand."""

    def __init__(self, pose, ox, oy, s):
        self.ox, self.oy, self.s = ox, oy, s
        self.pitch = math.radians(pose.pitch)
        self.pivot = np.array([0.0, -240.0])
        self.lift = R.LIFT
        self.nod = math.radians(pose.head_nod)

    def ground(self, pts):                                 # no body motion (paws, ground shadow)
        a = np.asarray(pts, float).reshape(-1, 2)
        return np.stack([self.ox + a[:, 0] * self.s, self.oy + a[:, 1] * self.s], 1)

    def torso(self, pts, bob=0.0):
        a = np.asarray(pts, float).reshape(-1, 2) - self.pivot
        c, s_ = math.cos(self.pitch), math.sin(self.pitch)
        r = np.stack([a[:, 0] * c - a[:, 1] * s_, a[:, 0] * s_ + a[:, 1] * c], 1) + self.pivot + np.array([0.0, bob - self.lift])
        return self.ground(r)

    def head(self, pts, bob=0.0):
        """pts are in the head drawing coordinates (HEAD_REF = centre of the skull)."""
        a = (np.asarray(pts, float).reshape(-1, 2) - HEAD_REF) * HEAD_S + HEAD_ANCHOR - NECK
        c, s_ = math.cos(self.nod), math.sin(self.nod)
        r = np.stack([a[:, 0] * c - a[:, 1] * s_, a[:, 0] * s_ + a[:, 1] * c], 1) + NECK
        return self.torso(r, bob)


def paw_poly(contact, toe_deg, ankle):
    """Big toed paw (Albion's paws are huge and chunky): local outline rotated by the toe angle about the ankle."""
    pts = np.array([(-26, -30), (-14, -42), (24, -46), (50, -36), (64, -18), (68, -2), (56, 0), (48, -10), (42, 0), (28, 0), (22, -9), (14, 0), (-22, 0), (-30, -14)], float)
    pts = pts + np.asarray(contact, float)
    c, s_ = math.cos(math.radians(toe_deg)), math.sin(math.radians(toe_deg))
    a = pts - np.asarray(ankle, float)
    return np.stack([a[:, 0] * c - a[:, 1] * s_, a[:, 0] * s_ + a[:, 1] * c], 1) + np.asarray(ankle, float)


def leg_shape(joints, widths, haunch=None):
    ring, ctr, _ = D.tube([tuple(j) for j in joints], widths, n=8)
    sh = D.poly(ring)
    if haunch is not None:
        sh = unary_union([sh, haunch])
    if sh.geom_type != "Polygon":
        sh = max(sh.geoms, key=lambda g: g.area)
    return sh


def build(pose, ox=0.0, oy=0.0, s=1.0):
    F = Frame(pose, ox, oy, s)
    out = []
    pink_hot, orchid = D.air(0.02), D.air(0.30)
    leg_top, leg_bot = D.mix(D.air(0.30), D.PALE, 0.30), D.air(0.52)
    paw_c = D.mix(D.PALE, D.air(0.30), 0.12)
    bob = pose.bob
    out.append(dict(kind="ground", cx=ox + 0 * s, cy=oy + 4 * s, rx=420 * s, ry=30 * s))

    def leg(name, far):
        L = pose.legs[name]
        front = name.endswith("front")
        J = [F.ground(j)[0] if False else j for j in L["joints"]]
        # leg joints come in 'ground' space already (they include the bob through the root), so they are mapped without the torso pitch
        pts = [tuple(F.ground(j)[0]) for j in J]
        wd = (92, 68, 58) if front else (112, 78, 56, 52)
        hp = None
        if not far:
            r = L["joints"][0]
            hp = Polygon(F.ground(_ell(r[0] + (4 if front else -6), r[1] + 6, 78 if front else 92, 96 if front else 104).exterior.coords))
        shp = leg_shape(pts, [w * s for w in wd], hp)
        top = D.shade_of(leg_top, 1.6) if far else leg_top
        bot = D.shade_of(leg_bot, 2.4) if far else leg_bot
        its = [part_from_shape(shp, top, bot, k_shadow=0.22 if far else 0.26, simplify=3.0, name=name)]
        pw = F.ground(paw_poly(L["paw"], L["toe"], L["ankle"]))
        pc = D.shade_of(paw_c, 1.6) if far else paw_c
        pshape = D.poly(pw)
        its.append(part_from_shape(pshape, pc, D.mix(pc, D.air(0.55), 0.55), k_shadow=0.28, k_light=0.14, simplify=1.5, name=name + "_paw"))
        if not far:
            toe = [F.ground(np.array(L["paw"]) + np.array(q)) for q in ([(34, -22), (32, 0)], [(52, -22), (50, -2)])]
            its.append(dict(kind="toe_lines", lines=[np.vstack(t) for t in toe]))
        return its

    out += leg("far_hind", True) + leg("far_front", True)

    # --- tail: S-curve tube, root behind the rump
    ring, centre, _ = D.tube([tuple(F.ground(p)[0]) for p in pose.tail], [w * s for w in pose.tail_w], n=8)
    tshape = D.poly(ring)
    tip = F.ground(pose.tail[-1:])[0]
    tshape = unary_union([tshape, Point(tip[0], tip[1]).buffer(pose.tail_w[-1] * s * 0.5, 16)])
    out.append(part_from_shape(tshape, D.air(0.18), D.air(0.50), k_shadow=0.30, k_light=0.14, simplify=4.0, name="tail"))
    tail_centre = centre

    # --- torso barrel
    body = [(100, -336), (190, -326), (250, -290), (276, -235), (262, -180), (205, -150), (100, -140), (-20, -146), (-130, -156), (-215, -172), (-262, -215), (-262, -275), (-215, -318), (-100, -336)]
    out.append(part(F.torso(body, bob), pink_hot, orchid, k_shadow=0.30, k_light=0.10, simplify=6.0, name="torso"))
    G = clump_groups(pose, F, bob, s, tail_centre, ox, oy)
    out += G["back"] + G["flank_a"]

    # --- near hind leg then thigh clumps ; near front leg then chest / neck clumps
    out += leg("near_hind", False) + G["thigh"]
    out += leg("near_front", False) + G["chest"] + G["neck"]

    # --- head (follows the nod)
    H = lambda pts: F.head(pts, bob)
    ear_rot = pose.ear * 7.0

    def ear_pts(pts):
        a = np.asarray(pts, float)
        base = np.array([(a[0][0] + a[-1][0]) / 2, a[0][1]])
        c, s_ = math.cos(math.radians(-ear_rot)), math.sin(math.radians(-ear_rot))
        d = a - base
        return np.stack([base[0] + d[:, 0] * c - d[:, 1] * s_, base[1] + d[:, 0] * s_ + d[:, 1] * c], 1)

    out.append(part(H(ear_pts([(742, 440), (770, 296), (832, 438)])), D.shade_of(D.air(0.22), 0.9), D.shade_of(D.air(0.40), 1.2), simplify=0, k_shadow=0.25, k_light=0.1, name="ear_far"))
    out.append(part(H([(700, 500), (722, 440), (790, 415), (860, 425), (912, 470), (948, 525), (950, 560), (912, 590), (870, 618), (800, 632), (735, 610), (696, 560)]),
                    D.air(0.12), D.air(0.40), corners=(5, 6), k_shadow=0.26, k_light=0.12, simplify=5.0, name="head"))
    out.append(dict(kind="facet", pts=H([(724, 446), (790, 418), (860, 428), (905, 470), (850, 492), (770, 480)]), c=D.light_of(D.air(0.12), 1.4), a=0.45))
    out.append(dict(kind="facet", pts=H([(700, 530), (770, 560), (850, 600), (800, 632), (735, 610), (696, 560)]), c=D.shade_of(D.air(0.40), 1.6), a=0.38))
    out.append(part(H([(884, 520), (930, 520), (950, 545), (944, 578), (905, 600), (870, 590), (868, 552)]), D.mix(D.PALE, D.air(0.12), 0.20), D.mix(D.PALE, D.air(0.4), 0.45),
                    simplify=1.0, k_shadow=0.2, k_light=0.1, name="muzzle"))
    out.append(part(H(ear_pts([(752, 445), (800, 280), (868, 440)])), D.air(0.10), D.air(0.34), simplify=0, k_shadow=0.22, k_light=0.1, name="ear_near"))
    out.append(dict(kind="ear_inner", pts=H(ear_pts([(776, 432), (803, 322), (842, 432)]))))
    out += G["cheek"]
    out.append(dict(kind="face", H=H, blink=pose.blink, s=s))
    return out


def clump_groups(pose, F, bob, s, tail_centre, ox, oy):
    cs = []
    k = [0]

    def mk(group, root, ang, L, W, t, teeth=4, bend=0.05, pale=0.0, tooth_depth=0.14, frame="torso", z_in_group=0):
        p = F.torso([root], bob)[0] if frame == "torso" else F.head([root], bob)[0] if frame == "head" else F.ground([root])[0]
        sway = float(pose.sway[k[0] % len(pose.sway)]); k[0] += 1
        a = ang + math.degrees(F.pitch) if frame == "torso" else ang + (math.degrees(F.nod) if frame == "head" else 0.0)
        c = CL.make(tuple(p), a, L * s, W * s, teeth=teeth, bend=bend, sway=sway, tooth_depth=tooth_depth, base=D.mix(D.air(t), D.PALE, pale), name=f"{group}{k[0]}")
        cs.append(dict(kind="clump", c=c, g=group))

    for i, (x, y, a) in enumerate([(130, -302, 184), (45, -308, 188), (-40, -306, 192), (-125, -296, 196), (-205, -284, 202)]):
        mk("back", (x, y), a, 175 - 6 * i, 84, 0.50 - 0.04 * i, teeth=3)
    for i, (x, y, a) in enumerate([(190, -272, 150), (112, -268, 158), (32, -266, 162), (-50, -262, 166), (-130, -262, 172)]):
        mk("flank_a", (x, y), a, 210, 112, 0.40 + 0.02 * i, teeth=4, tooth_depth=0.16)
    for i, (x, y, a) in enumerate([(-150, -250, 98), (-190, -236, 112)]):
        mk("thigh", (x, y), a, 150, 100, 0.50 + 0.06 * i, teeth=3)
    for i, (x, y, a) in enumerate([(236, -250, 86), (262, -236, 80), (272, -208, 74)]):
        mk("chest", (x, y), a, 150, 100, 0.10, teeth=3, pale=0.78)
    for i, (x, y, a) in enumerate([(268, -322, 186), (262, -286, 170)]):
        mk("neck", (x, y), a, 190, 112, 0.46 + 0.08 * i, teeth=3, pale=0.05)
    for i, (x, y, a) in enumerate([(868, 504, 164), (832, 524, 158)]):
        mk("cheek", (x, y), a, 150, 82, 0.10, teeth=3, pale=0.80, frame="head")
    # tail plates follow the tail tangent (the canvas-space centre line), root hidden under each previous plate
    ctr = np.asarray(tail_centre)
    n = len(ctr)
    for i, kk in enumerate([0.20, 0.45, 0.70]):
        j = int(kk * (n - 1))
        d = ctr[min(j + 6, n - 1)] - ctr[max(j - 6, 0)]
        ang = float(np.degrees(np.arctan2(d[1], d[0])))
        q = ctr[j]
        local = ((q[0] - ox) / s, (q[1] - oy) / s)
        mk("tail", local, ang, 150 - 18 * i, 92 - 12 * i, 0.16 + 0.10 * i, teeth=3, bend=0.04, frame="ground")
    g = {}
    for it in cs:
        g.setdefault(it["g"], []).append(it)
    return g


def draw_face(cv, H, blink, s):
    """Normal cat face: almond eye with dark lid, indigo iris, slit pupil, catchlight, small dark-violet nose, thin smile, long white whiskers."""
    P = lambda x, y: tuple(H([(x, y)])[0])
    yc = 526.0
    sq = 1.0 - 0.93 * blink                                            # blink = vertical squash of the whole eye about its centre line

    def Q(x, y):
        return P(x, yc + (y - yc) * sq)

    eye = D.catmull([Q(826, 524), Q(862, 496), Q(906, 502), P(924, 530) if False else Q(924, 530), Q(886, 552), Q(844, 546)], True, 6, corners=(0, 3))
    cv.fill(eye, D.INK, D.mix(D.INK, D.BLUE, 0.35), 90)
    if blink < 0.7:
        iris = D.catmull([Q(852, 516), Q(878, 502), Q(906, 512), Q(900, 538), Q(874, 546), Q(854, 532)], True, 6)
        cv.fill(iris, D.mix(D.BLUE, D.PALE, 0.30), D.mix(D.air(0.55), D.PALE, 0.15), 90)
        cv.ellipse(*Q(880, 524), 6.5 * s, 17 * s * sq, D.INK, rot=8)
        cv.ellipse(*Q(893, 512), 5.5 * s, 5.5 * s * max(sq, 0.2), (1, 1, 1))
    cv.stroke([Q(832, 522), Q(864, 500), Q(902, 506), Q(916, 528)], D.mix(D.air(0.02), D.INK, 0.25), 6 * s)
    cv.stroke([P(846, 504), P(874, 490), P(906, 496)], D.shade_of(D.air(0.14), 1.4), 5 * s, 0.7)
    nose = D.catmull([P(938, 532), P(955, 537), P(951, 553), P(937, 550)], True, 5)
    cv.fill(nose, D.mix((0.29, 0.25, 0.36), D.INK, 0.15))
    cv.stroke([P(944, 556), P(939, 580), P(910, 594)], D.INK, 4 * s)
    for dy, ex, ey in [(-6, 1040, 505), (4, 1058, 560), (14, 1030, 610)]:
        cv.stroke([P(906, 566 + dy), P(956, 558 + dy * 0.6), P((906 + ex) / 2 + 30, (566 + ey) / 2 + dy * 0.3), P(ex, ey)], D.PALE, 3 * s, 0.95)


def silhouette(items):
    gs = []
    for it in items:
        if it["kind"] == "part":
            gs.append(it["shape"])
        elif it["kind"] == "clump":
            gs.append(Polygon(it["c"].outline).buffer(0))
    return unary_union(gs)


def finish(cv, items, strength=1.0):
    """Light pass ON the finished cat only (SrcATop): cool form shadow sliding to the lower right, warm rim on the lit edge, core shadow underneath."""
    import skia
    sil = silhouette(items)
    x0, y0, x1, y1 = sil.bounds
    pt = skia.Paint(AntiAlias=True)
    pt.setBlendMode(skia.BlendMode.kSrcATop)
    a, b = skia.Point(x0 + 0.35 * (x1 - x0), y0), skia.Point(x1, y1)
    c0, c1 = skia.Color4f(*D.deep(0.9), 0.0), skia.Color4f(*D.deep(0.95), 0.20 * strength)
    pt.setShader(skia.GradientShader.MakeLinear([a, b], [c0, c1], [0.0, 1.0], skia.TileMode.kClamp))
    cv.cv.drawRect(skia.Rect(x0 - 5, y0 - 5, x1 + 5, y1 + 5), pt)
    rim = sil.difference(affinity.translate(sil, 7, 10))
    cv.fill(rim, D.light_of(D.PALE, 0.5), alpha=0.60 * strength, blend=skia.BlendMode.kSrcATop)
    under = sil.difference(affinity.translate(sil, 0, -40))
    cv.fill(under, D.deep(0.9), alpha=0.20 * strength, blend=skia.BlendMode.kSrcATop)


def draw_all(cv, items):
    for it in items:
        k = it["kind"]
        if k == "ground":
            cv.ellipse(it["cx"], it["cy"], it["rx"], it["ry"], D.deep(0.9), alpha=0.32)
        elif k == "part":
            draw_part(cv, it)
        elif k == "facet":
            cv.fill(np.array(it["pts"]), it["c"], alpha=it["a"])
        elif k == "toe_lines":
            for ln in it["lines"]:
                cv.stroke(ln, D.shade_of(D.air(0.5), 2.0), 5, 0.55)
        elif k == "ear_inner":
            cv.fill(np.array(D.catmull(it["pts"], True, 5)), D.mix(D.ORANGE, D.air(0.1), 0.45), D.mix(D.air(0.05), D.PALE, 0.3), 90)
        elif k == "face":
            draw_face(cv, it["H"], it["blink"], it["s"])
        elif k == "clump":
            CL.draw(cv, it["c"])
