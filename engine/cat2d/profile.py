"""The 2D cat in PROFILE (facing right), drawn by code as vector polygons in layers (fixed z-order).

Construction, Albion style: clean big forms first (barrel, thick legs with big toed paws, wedge head with a small muzzle and tall ears), then a FEW BIG
fur clumps (folded shards) over them, then the shadow colours added (crescent planes + cast shadows). Colours come from the GTA VI poster ramp.
All coordinates are canvas pixels, y down. `build()` returns the draw list (z-order) so the gates can test it.
"""
from __future__ import annotations

import numpy as np

from . import clumps as CL
from . import draw2d as D

LIGHT = np.array([-0.55, -0.83])               # unit vector pointing TOWARD the light (upper left)
HC = (820.0, 520.0)                            # head scale centre
HSC = 1.16                                     # the head is big, like Albion's


def HT(x, y):
    return (HC[0] + (x - HC[0]) * HSC, HC[1] + (y - HC[1]) * HSC)


def part(pts, top, bot, corners=(), k_shadow=0.30, k_light=0.12, simplify=4.0, grad=90, name="", n=7):
    """Rounded form: smooth silhouette + hard-edged shadow/light crescents (offsets are a fraction of the form's width) + gradient inside."""
    ring = D.catmull(pts, True, n, corners)
    shape = D.poly(ring)
    x0, y0, x1, y1 = shape.bounds
    wd = min(x1 - x0, y1 - y0)
    li, sh = D.crescents(shape, LIGHT, k_shadow * wd, k_light * wd, simplify=simplify)
    return dict(kind="part", name=name, shape=shape, light=li, shadow=sh, top=top, bot=bot, angle=grad)


def draw_part(cv, p, alpha=1.0):
    cv.fill(p["shape"], p["top"], p["bot"], p["angle"], alpha)
    if not p["shadow"].is_empty:
        cv.fill(p["shadow"], D.shade_of(p["bot"], 1.2), D.shade_of(p["bot"], 2.0), 90, 0.88 * alpha)
    if not p["light"].is_empty:
        cv.fill(p["light"], D.light_of(p["top"], 1.3), alpha=0.60 * alpha)


TAIL_CENTRE = []
GROUND = 990.0
TORSO_Y0 = 360.0                               # top of the back after the lift (a taller-legged, Albion-chunky stance)


def TY(x, y):
    """Upper-body transform: the old barrel coordinates (418..792) are lifted and flattened onto 360..660."""
    return (x, TORSO_Y0 + (y - 418.0) * 0.80)


def LY(x, y):
    """Leg transform: stretch the leg columns so the legs are long (top at ~520, paws on the ground)."""
    return (x, GROUND - (GROUND - y) * 1.22)


def HY(x, y):
    """Head: scale about HC and lift ~92 px."""
    hx, hy = HT(x, y)
    return (hx, hy - 92.0)


def build(ox=0.0, oy=0.0, s=1.0):
    T = lambda pts: [(ox + x * s, oy + y * s) for x, y in pts]
    TT = lambda pts: T([TY(x, y) for x, y in pts])
    TL = lambda pts: T([LY(x, y) for x, y in pts])
    TH = lambda pts: T([HY(x, y) for x, y in pts])
    ring, centre, _ = D.tube(T([(215, 470), (150, 440), (112, 370), (118, 290), (156, 224), (206, 190), (250, 196)]), [96, 84, 70, 58, 46, 36, 26])
    TAIL_CENTRE[:] = [tuple(q) for q in centre]
    G = groups(ox, oy, s)
    out = []
    pink_hot, orchid = D.air(0.02), D.air(0.30)
    leg_top = D.mix(D.air(0.30), D.PALE, 0.30)
    leg_bot = D.air(0.52)
    paw_c = D.mix(D.PALE, D.air(0.30), 0.12)

    out.append(dict(kind="ground", cx=ox + 560 * s, cy=oy + 992 * s, rx=500 * s, ry=34 * s))

    # --- far legs (behind, two steps darker)
    far = lambda pts, nm: part(T(pts), D.shade_of(leg_top, 1.6), D.shade_of(leg_bot, 2.4), k_shadow=0.2, name=nm)
    out.append(far([(540, 540), (650, 536), (676, 640), (664, 760), (650, 850), (640, 905), (676, 930), (686, 992), (560, 994), (552, 935), (566, 880), (552, 790), (520, 650)], "far_front_leg"))
    out.append(far([(250, 480), (350, 470), (400, 560), (380, 680), (340, 780), (330, 860), (350, 905), (372, 930), (374, 992), (262, 994), (246, 935), (232, 890), (206, 820), (230, 740), (214, 640)], "far_hind_leg"))

    # --- tail (thick S-curve rising behind the rump): behind the torso so its root hides
    tail_shape = D.poly(ring)
    li, sh = D.crescents(tail_shape, LIGHT, 20, 10, simplify=4.0)
    out.append(dict(kind="part", name="tail", shape=tail_shape, light=li, shadow=sh, top=D.air(0.18), bot=D.air(0.50), angle=90))

    # --- torso barrel (hot pink -> orchid), strong form shadow underneath
    out.append(part(TT([(590, 440), (470, 418), (350, 425), (240, 462), (172, 545), (176, 650), (235, 735), (360, 782), (520, 792), (640, 775), (715, 700), (735, 590), (690, 490)]),
                    pink_hot, orchid, k_shadow=0.30, k_light=0.10, simplify=6.0, name="torso"))
    out += G["tail"] + G["back"] + G["flank"]

    # --- near hind leg: big thigh, knee forward, hock back, long metatarsus, big toed paw
    out.append(part(T([(205, 470), (300, 440), (405, 495), (436, 590), (428, 690), (390, 770), (376, 850), (402, 905), (436, 930), (440, 992), (318, 994), (300, 935), (262, 890), (232, 835),
                       (262, 770), (232, 700), (190, 600)]), leg_top, leg_bot, corners=(9, 10, 12), k_shadow=0.26, name="near_hind_leg"))
    out += paw(T, 300, 440, 930, paw_c, "hind")
    out += G["thigh"]

    # --- near front leg: shoulder, elbow, straight forearm, big toed paw
    out.append(part(T([(572, 520), (692, 514), (738, 610), (730, 740), (712, 830), (702, 900), (730, 930), (740, 992), (606, 994), (598, 935), (610, 880), (602, 790), (562, 660)]),
                    leg_top, leg_bot, corners=(5, 6), k_shadow=0.26, name="near_front_leg"))
    out += paw(T, 596, 756, 930, paw_c, "front")
    out += G["chest"] + G["neck"]

    # --- head: wedge, SMALL muzzle, tall ears
    out.append(part(TH([(742, 440), (770, 296), (832, 438)]), D.shade_of(D.air(0.22), 0.9), D.shade_of(D.air(0.40), 1.2), simplify=0, k_shadow=0.25, k_light=0.1, name="ear_far"))
    out.append(part(TH([(700, 500), (722, 440), (790, 415), (860, 425), (912, 470), (948, 525), (950, 560), (912, 590), (870, 618), (800, 632), (735, 610), (696, 560)]),
                    D.air(0.12), D.air(0.40), corners=(5, 6), k_shadow=0.26, k_light=0.12, simplify=5.0, name="head"))
    out.append(dict(kind="facet", pts=TH([(724, 446), (790, 418), (860, 428), (905, 470), (850, 492), (770, 480)]), c=D.light_of(D.air(0.12), 1.4), a=0.45))      # forehead plane (lit)
    out.append(dict(kind="facet", pts=TH([(700, 530), (770, 560), (850, 600), (800, 632), (735, 610), (696, 560)]), c=D.shade_of(D.air(0.40), 1.6), a=0.38))     # cheek/jaw plane (shade)
    out.append(part(TH([(884, 520), (930, 520), (950, 545), (944, 578), (905, 600), (870, 590), (868, 552)]), D.mix(D.PALE, D.air(0.12), 0.20), D.mix(D.PALE, D.air(0.4), 0.45),
                    simplify=1.0, k_shadow=0.2, k_light=0.1, name="muzzle"))
    out.append(part(TH([(752, 445), (800, 280), (868, 440)]), D.air(0.10), D.air(0.34), simplify=0, k_shadow=0.22, k_light=0.1, name="ear_near"))
    out.append(dict(kind="ear_inner", pts=TH([(776, 432), (803, 322), (842, 432)])))
    out += G["cheek"]
    out.append(dict(kind="face", s=s, ox=ox, oy=oy))
    return out


def paw(T, x0, x1, y_top, col, nm):
    """A big paw with toe notches (Albion's paws are huge, with steps for the toes)."""
    w = x1 - x0
    pts = [(x0 + 0.02 * w, y_top + 40), (x0 + 0.20 * w, y_top + 8), (x0 + 0.62 * w, y_top), (x0 + 0.86 * w, y_top + 14), (x1 + 6, y_top + 40), (x1 + 12, y_top + 62), (x1 - 2, y_top + 64),
           (x1 - 14, y_top + 52), (x1 - 0.12 * w, y_top + 64), (x1 - 0.26 * w, y_top + 52), (x1 - 0.30 * w, y_top + 64), (x0, y_top + 64)]
    p = part(T(pts), col, D.mix(col, D.air(0.55), 0.55), corners=(4, 5, 6, 7, 8, 9, 10), k_shadow=0.28, k_light=0.14, simplify=1.5, name=nm + "_paw")
    notch = dict(kind="toe_lines", lines=[T([(x1 - 0.28 * w, y_top + 36), (x1 - 0.30 * w, y_top + 64)]), T([(x1 - 0.14 * w, y_top + 34), (x1 - 0.12 * w, y_top + 62)])])
    return [p, notch]


def clump_set(ox, oy, s):
    P = lambda x, y: (ox + x * s, oy + y * s)
    cs = []

    def mk(group, root, ang, L, W, t, teeth=4, bend=0.06, pale=0.0, tooth_depth=0.12):
        c = CL.make(P(*root), ang, L * s, W * s, teeth=teeth, bend=bend, tooth_depth=tooth_depth, base=D.mix(D.air(t), D.PALE, pale), name=f"{group}{sum(1 for it in cs if it['g'] == group)}")
        cs.append(dict(kind="clump", c=c, g=group))

    # back: plates lying along the spine and sweeping backward, slightly rising (no upright spikes)
    for i, (x, y, a) in enumerate([(380, 372, 196), (470, 364, 200), (560, 368, 204), (640, 388, 208)]):
        mk("back", (x, y), a, 250 - 12 * i, 150, 0.52 - 0.07 * i, teeth=3)
    # flank: BIG shingles fanning backward over the barrel (varied flow, front plates over the rear ones)
    for i, (x, y, a_, L_, W_) in enumerate([(420, 520, 150, 300, 200), (500, 560, 168, 310, 190), (575, 500, 184, 320, 205), (650, 520, 160, 280, 180)]):
        mk("flank", (x, y), a_, L_, W_, 0.34 + 0.06 * i, teeth=4, tooth_depth=0.16)
    # thigh feathering
    for i, (x, y, a) in enumerate([(380, 560, 118), (320, 610, 112)]):
        mk("thigh", (x, y), a, 190, 130, 0.52 + 0.06 * i, teeth=3)
    # chest ruff: big pale plates pointing down
    for i, (x, y, a) in enumerate([(640, 540, 84), (692, 530, 80), (726, 505, 74)]):
        mk("chest", (x, y), a, 215, 150, 0.10, teeth=3, pale=0.78)
    # neck ruff behind the head: big violet-grey plates (Albion's collar plates), pointing back and down
    for i, (x, y, a) in enumerate([(736, 392, 190), (726, 452, 172)]):
        mk("neck", (x, y), a, 250, 165, 0.46 + 0.08 * i, teeth=3, pale=0.05)
    # cheek ruff: two big pale plates under the head pointing backward
    for i, (x, y, a) in enumerate([(868, 504, 164), (832, 524, 158)]):
        mk("cheek", (x, y), a, 220, 120, 0.10, teeth=3, pale=0.80)
    # tail plates: shingles along the tail centreline, each pointing toward the tail tip (follow the tangent)
    ctr = np.array(TAIL_CENTRE)
    if len(ctr):
        n = len(ctr)
        for i, k in enumerate([0.22, 0.46, 0.70]):
            j = int(k * (n - 1))
            d = ctr[min(j + 6, n - 1)] - ctr[max(j - 6, 0)]
            ang = float(np.degrees(np.arctan2(d[1], d[0])))
            q = ctr[j]
            mk("tail", ((q[0] - ox) / s, (q[1] - oy) / s), ang, 190 - 20 * i, 120 - 16 * i, 0.16 + 0.10 * i, teeth=3, bend=0.04)
    return cs


def groups(ox, oy, s):
    g = {}
    for it in clump_set(ox, oy, s):
        g.setdefault(it["g"], []).append(it)
    return g


def draw_face(cv, s=1.0, ox=0.0, oy=0.0):
    P = lambda x, y: (ox + HY(x, y)[0] * s, oy + HY(x, y)[1] * s)
    # eye: a normal almond cat eye - dark lid, indigo/periwinkle iris with a slit pupil, a catchlight (owner's sketch: big, dark, pink lid)
    eye = D.catmull([P(826, 524), P(862, 496), P(906, 502), P(924, 530), P(886, 552), P(844, 546)], True, 6, corners=(0, 3))
    cv.fill(eye, D.INK, D.mix(D.INK, D.BLUE, 0.35), 90)
    iris = D.catmull([P(852, 516), P(878, 502), P(906, 512), P(900, 538), P(874, 546), P(854, 532)], True, 6)
    cv.fill(iris, D.mix(D.BLUE, D.PALE, 0.30), D.mix(D.air(0.55), D.PALE, 0.15), 90)
    cv.ellipse(*P(880, 524), 6.5 * s, 17 * s, D.INK, rot=8)
    cv.ellipse(*P(893, 512), 5.5 * s, 5.5 * s, (1, 1, 1))
    cv.stroke([P(832, 522), P(864, 500), P(902, 506), P(916, 528)], D.mix(D.air(0.02), D.INK, 0.25), 6 * s)           # upper lid (pink-dark)
    cv.stroke([P(846, 504), P(874, 490), P(906, 496)], D.shade_of(D.air(0.14), 1.4), 5 * s, 0.7)                    # brow
    nose = D.catmull([P(938, 532), P(955, 537), P(951, 553), P(937, 550)], True, 5)
    cv.fill(nose, D.mix((0.29, 0.25, 0.36), D.INK, 0.15))
    cv.stroke([P(944, 556), P(939, 580), P(910, 594)], D.INK, 4 * s)
    for dy, ex, ey in [(-6, 1040, 505), (4, 1058, 560), (14, 1030, 610)]:
        cv.stroke([P(906, 566 + dy), P(956, 558 + dy * 0.6), P((906 + ex) / 2 + 30, (566 + ey) / 2 + dy * 0.3), P(ex, ey)], D.PALE, 3 * s, 0.95)


def silhouette(items):
    """Union of every body part and clump outline: the cat's 2D silhouette (a valid shapely geometry)."""
    from shapely.ops import unary_union
    from shapely.geometry import Polygon
    gs = []
    for it in items:
        if it["kind"] == "part":
            gs.append(it["shape"])
        elif it["kind"] == "clump":
            gs.append(Polygon(it["c"].outline).buffer(0))
    return unary_union(gs)


def finish(cv, items, strength=1.0):
    """Light pass ON the finished cat only (SrcATop): warm rim along the upper-left edge, a cool form shadow sliding to the lower right, contact shadow under the belly.
    These are painted shapes with gradients, not a 3D light."""
    import skia
    from shapely import affinity
    sil = silhouette(items)
    x0, y0, x1, y1 = sil.bounds
    # 1) form shadow: gradient from clear (upper left) to poster indigo (lower right)
    pt = skia.Paint(AntiAlias=True)
    pt.setBlendMode(skia.BlendMode.kSrcATop)
    a, b = skia.Point(x0 + 0.35 * (x1 - x0), y0), skia.Point(x1, y1)
    c0, c1 = skia.Color4f(*D.deep(0.9), 0.0), skia.Color4f(*D.deep(0.95), 0.20 * strength)
    pt.setShader(skia.GradientShader.MakeLinear([a, b], [c0, c1], [0.0, 1.0], skia.TileMode.kClamp))
    cv.cv.drawRect(skia.Rect(x0 - 5, y0 - 5, x1 + 5, y1 + 5), pt)
    # 2) rim: the silhouette minus itself shifted away from the light = a thin crescent on the lit edge, pale pink
    rim = sil.difference(affinity.translate(sil, 7, 10))
    cv.fill(rim, D.light_of(D.PALE, 0.5), alpha=0.60 * strength, blend=skia.BlendMode.kSrcATop)
    # 3) core shadow of the underside: the lowest strip of the silhouette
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
            draw_face(cv, it["s"], it["ox"], it["oy"])
        elif k == "clump":
            CL.draw(cv, it["c"])
