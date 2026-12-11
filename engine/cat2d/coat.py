"""The fur COAT of round 6: ~60 big clumps with BLUNT, rounded lobes (never spears, never shark teeth) laid like roof tiles over the fat body of `cat_side`.

A clump = ONE big form first (a leaf of rounded lobes whose scalloped border faces the shade), then the shadow colours are ADDED (cast shadow, shade plane, light sliver, notch creases).
Geometry is built once per spec in the clump's own frame (u along the flow, v across, v>0 = shaded side), cached, and each frame it is only re-posed: root on the body frame, heading from the
flow field, and a curved spine (`a` = whole-clump swing, `b` = tip bend, both from secondary.py) - so the shape never changes topology and never self-crosses. Draw order is fixed
(lower rows first, crest last, rear before front inside a row), so clumps cannot pass through each other.

Anchors: ('torso', x, y) / ('head', x, y) in rest coordinates of that frame; ('leg', name, f, side) a point along a leg polyline; ('tail', f, side) a point along the tail centre line.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from functools import lru_cache

import numpy as np
import skia
from shapely import affinity
from shapely.geometry import LineString, Polygon, box
from shapely.ops import unary_union

from . import body as BD, draw2d as D

LIGHT_AWAY = np.array([0.55, 0.83])        # direction the shade faces (down-right, opposite to the key light)


@dataclass
class Spec:
    name: str
    slot: str
    anchor: tuple
    heading: float                         # rest heading, degrees (0 = +x, 90 = down) in the anchor's frame
    L: float
    W: float
    nl: int = 3                            # lobes at the blunt end
    seed: int = 0
    tone: float = 0.2                      # 0 = hot pink (top) .. 1 = violet (bottom)
    pale: float = 0.0                      # weight of the pale-pink patch colour
    z: int = 0
    region: str = ""
    flip: float = 1.0                      # which side of the spine is the shaded one; fixed per clump from its rest heading, so it never flickers


# ----------------------------------------------------------------------------- geometry of one clump
def _ell(cu, cv, ru, rv, n=40):
    return affinity.translate(affinity.scale(Polygon([(math.cos(a), math.sin(a)) for a in np.linspace(0, 2 * math.pi, n, endpoint=False)]), ru, rv, origin=(0, 0)), cu, cv)


@lru_cache(maxsize=4096)
def rest_shape(L, W, nl, seed):
    """Closed polygons of a clump in its own frame. Returns dict(outline, upper, lower, sliver, creases, lobes)."""
    rng = np.random.default_rng(seed)
    parts = []
    for s, wf in ((0.12, 0.26), (0.28, 0.44), (0.44, 0.54), (0.60, 0.56)):          # trunk: narrow root, full belly
        parts.append(_ell(s * L, 0.0, 0.20 * L, wf * W * 0.82 * (1 + 0.05 * rng.uniform(-1, 1))))
    # blunt lobes at the end: spread across the width, biased to the shaded side, each ending at a different u
    nl = int(nl)
    span = 0.74 * W
    vs = np.linspace(-0.30 * W, -0.30 * W + span, nl)
    rv = 0.62 * span / nl * 1.0 + 0.04 * W
    ends = []
    for j, v in enumerate(vs):
        end = L * (0.84 + 0.16 * rng.uniform(0.0, 1.0)) * (1.0 - 0.10 * abs(j - (nl - 1) / 2) / max(nl, 1))
        ru = 0.30 * L
        parts.append(_ell(end - ru, v + rng.uniform(-0.03, 0.03) * W, ru, rv))
        ends.append((end, v))
    u = unary_union(parts)
    r = 0.045 * W
    u = u.buffer(r, 8).buffer(-r, 8)                      # closing: notches between lobes become shallow and round
    r2 = 0.06 * W
    u = u.buffer(-r2, 10).buffer(r2, 10)                  # opening: every tip is rounded
    if u.geom_type != "Polygon":
        u = max(u.geoms, key=lambda g: g.area)
    outline = u
    # planes: ridge a little on the lit side of the spine; lower (shade) below it
    uu = np.linspace(-0.3 * L, 1.3 * L, 24)
    ridge_v = 0.14 * W * np.sin(np.clip(uu / L, 0, 1) * math.pi) - 0.02 * W
    lower_half = Polygon(list(zip(uu, ridge_v)) + [(1.3 * L, 3 * W), (-0.3 * L, 3 * W)])
    lower = outline.intersection(lower_half)
    upper = outline.difference(lower_half)
    sliver = upper.difference(affinity.translate(upper, 0, 0.16 * W)).intersection(box(0.12 * L, -3 * W, 1.2 * L, 3 * W))
    creases = []
    for j in range(nl - 1):
        vm = 0.5 * (vs[j] + vs[j + 1]) + 0.04 * W
        e = min(ends[j][0], ends[j + 1][0])
        creases.append(np.array([[0.50 * L, vm], [0.62 * L, vm - 0.01 * W], [e - 0.06 * L, vm]]))
    return dict(outline=outline, upper=upper, lower=lower, sliver=sliver, creases=creases, ends=ends)


def tip_angles(shape):
    """Interior angles (deg) at the convex corners of the blunt end of a clump (outline simplified at 2 % of its width): the 'never a spear' test."""
    ring = np.array(shape.simplify(0.02 * max(shape.bounds[3] - shape.bounds[1], 1.0)).exterior.coords)[:-1]
    x1 = shape.bounds[2]
    x0 = shape.bounds[0]
    out = []
    n = len(ring)
    ccw = Polygon(ring).exterior.is_ccw
    for i in range(n):
        a, b, c = ring[i - 1], ring[i], ring[(i + 1) % n]
        if b[0] < x0 + 0.55 * (x1 - x0):
            continue
        v1, v2 = a - b, c - b
        cross = v1[0] * v2[1] - v1[1] * v2[0]
        convex = (cross < 0) if ccw else (cross > 0)
        if not convex:
            continue
        ang = math.degrees(math.acos(float(np.clip(v1 @ v2 / (np.linalg.norm(v1) * np.linalg.norm(v2) + 1e-9), -1, 1))))
        out.append(ang)
    return out


def notch_count(spec_or_shape) -> int:
    """Concave corners on the border of the blunt end (the shallow notches between lobes)."""
    sh = spec_or_shape
    ring = np.array(sh.simplify(0.02 * max(sh.bounds[3] - sh.bounds[1], 1.0)).exterior.coords)[:-1]
    ccw = Polygon(ring).exterior.is_ccw
    x0, x1 = sh.bounds[0], sh.bounds[2]
    k = 0
    n = len(ring)
    for i in range(n):
        a, b, c = ring[i - 1], ring[i], ring[(i + 1) % n]
        if b[0] < x0 + 0.55 * (x1 - x0):
            continue
        v1, v2 = a - b, c - b
        cross = v1[0] * v2[1] - v1[1] * v2[0]
        if ((cross > 0) if ccw else (cross < 0)):
            k += 1
    return k


# ----------------------------------------------------------------------------- posing
def _ring_arrays(g):
    return [np.array(p.exterior.coords) for p in ([g] if g.geom_type == "Polygon" else list(getattr(g, "geoms", []))) if not p.is_empty and p.geom_type == "Polygon"]


def _spine(L, h0, a, b, n=26):
    """Curved spine (unit scale): heading(u) = h0 + a + b*(u/L)^2 (degrees). Returns grid u, x, y, heading(rad)."""
    ug = np.linspace(0.0, 1.35 * L, n)
    hg = np.radians(h0 + a + b * (ug / L) ** 2)
    dx, dy = np.cos(hg), np.sin(hg)
    du = np.diff(ug, prepend=0.0)
    return ug, np.cumsum(dx * du), np.cumsum(dy * du), hg


def _pose_pts(pts_local, flip, ug, xg, yg, hg, root, s):
    u = np.clip(pts_local[:, 0], 0, ug[-1])
    v = pts_local[:, 1] * flip
    x = np.interp(u, ug, xg)
    y = np.interp(u, ug, yg)
    h = np.interp(u, ug, hg)
    # points beyond the grid (u<0): continue straight
    x = x + np.where(pts_local[:, 0] < 0, pts_local[:, 0] * np.cos(hg[0]), 0.0) - v * np.sin(h)
    y = y + np.where(pts_local[:, 0] < 0, pts_local[:, 0] * np.sin(hg[0]), 0.0) + v * np.cos(h)
    return np.stack([root[0] + x * s, root[1] + y * s], 1)


@dataclass
class Clump:
    spec: Spec
    outline: list
    upper: list
    lower: list
    sliver: list
    creases: list
    base: tuple
    s: float = 1.0
    heading: float = 0.0                   # world heading of the root (deg)
    root: tuple = (0.0, 0.0)
    meta: dict = field(default_factory=dict)


def base_colour(sp: Spec):
    rng = np.random.default_rng(sp.seed + 17)
    c = D.air(0.05 + 0.32 * sp.tone)
    c = D.mix(c, D.PALE, 0.10 + 0.62 * sp.pale)
    return D.lightness(c, 0.025 * rng.uniform(-1, 1)) if hasattr(D, "lightness") else c


def pose_clump(sp: Spec, root, heading, s, a=0.0, b=0.0):
    """root (canvas px), heading (world degrees at rest + frame rotation), scale s, a/b = secondary motion (degrees)."""
    sh = rest_shape(sp.L, sp.W, sp.nl, sp.seed)
    flip = sp.flip
    ug, xg, yg, hg = _spine(sp.L, heading, a, b)
    P = lambda g: [_pose_pts(r, flip, ug, xg, yg, hg, root, s) for r in _ring_arrays(g)]
    cr = [_pose_pts(c, flip, ug, xg, yg, hg, root, s) for c in sh["creases"]]
    return Clump(sp, P(sh["outline"]), P(sh["upper"]), P(sh["lower"]), P(sh["sliver"]), cr, base_colour(sp), s, heading, tuple(root))


def draw(cv: D.Canvas, c: Clump):
    base = c.base
    sh = D.shade_of(base, 0.62 - 0.28 * c.spec.pale)
    li = D.light_of(base, 0.9)
    s = c.s
    # 1) shadow ADDED on whatever lies under the clump (soft, translucent poster indigo)
    pth = skia.Path()
    for r in c.outline:
        pth.moveTo(float(r[0][0] + 5 * s), float(r[0][1] + 9 * s))
        for q in r[1:]:
            pth.lineTo(float(q[0] + 5 * s), float(q[1] + 9 * s))
        pth.close()
    pt = skia.Paint(AntiAlias=True)
    pt.setColor4f(skia.Color4f(*D.DARKEST, 0.30))
    pt.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, 4.5 * s))
    cv.cv.drawPath(pth, pt)
    # 2) the shade plane, 3) the lit plane, 4) the light sliver on the lit edge, 5) creases between lobes
    for r in c.lower:
        cv.fill(r, sh, D.shade_of(sh, 0.55), angle=90)
    for r in c.upper:
        cv.fill(r, li, base, angle=90)
    for r in c.sliver:
        cv.fill(r, D.light_of(base, 1.0), alpha=0.75)
    for cr in c.creases:
        cv.stroke(cr, D.shade_of(base, 1.0), 5.0 * s, 0.45)


# ----------------------------------------------------------------------------- the coat of the profile cat
def _barrel_top(barrel, x):
    ln = LineString([(x, -900), (x, 0)])
    it = barrel.intersection(ln)
    return it.bounds[1] if not it.is_empty else -300.0


def profile_specs() -> list:
    """~60 clumps in rest pose. Order in the list = draw order inside each slot."""
    from . import cat_side as CS
    barrel = CS.barrel_geom()
    rng = np.random.default_rng(606)
    S = []

    def add(**kw):
        if kw.get("region") in ("crest", "flank_mid", "flank_low", "thigh", "shoulder"):
            kw["heading"] = kw["heading"] + rng.uniform(-9, 9)             # no two neighbours parallel: the coat flows, it is not combed
        if kw.get("nl") == 3 and kw["W"] >= 115:
            kw["nl"] = 4                                                     # big clumps get 4 blunt lobes -> 3 shallow notches
        S.append(Spec(seed=int(rng.integers(1, 10 ** 6)), **kw))

    def jit(v, a):
        return v * (1 + a * rng.uniform(-1, 1))

    # --- back: belly fringe first (lowest), then lower flank, upper flank, crest last (tips lie over the next roots)
    for i, x in enumerate(np.linspace(150, -150, 5)):
        add(name=f"belly{i}", slot="back", anchor=("torso", x, -168 + 30), heading=96 + 14 * math.sin(i * 1.7), L=jit(118, .1), W=jit(104, .1), nl=2, tone=0.75, pale=0.85, region="belly")
    for i, x in enumerate(np.linspace(-210, 190, 5)[::-1]):
        top = _barrel_top(barrel, x)
        add(name=f"low{i}", slot="back", anchor=("torso", x, top + 236), heading=112 + 10 * math.sin(i * 2.1), L=jit(126, .12), W=jit(128, .1), nl=3, tone=0.62, region="flank_low")
    for i, x in enumerate(np.linspace(-250, 238, 7)[::-1]):
        top = _barrel_top(barrel, x)
        add(name=f"mid{i}", slot="back", anchor=("torso", x, top + 148), heading=150 + 10 * math.sin(i * 1.3), L=jit(190, .1), W=jit(132, .08), nl=3, tone=0.45, region="flank_mid")
    for i, x in enumerate(np.linspace(-290, 240, 10)[::-1]):
        top = _barrel_top(barrel, x)
        x2 = x - 8
        t2 = _barrel_top(barrel, x2)
        tang = math.degrees(math.atan2(t2 - top, x2 - x))                    # heading along the crest, toward the tail
        add(name=f"crest{i}", slot="back", anchor=("torso", x, top + 26), heading=tang % 360 + 8, L=jit(196, .1), W=jit(124, .08), nl=3, tone=0.05 + 0.12 * (i % 3) / 2, region="crest")
    # --- thigh (haunch pantaloons) over the near hind leg
    for i, (x, y, h) in enumerate([(-262, -380, 152), (-196, -430, 128), (-118, -420, 112), (-230, -330, 138), (-150, -330, 104)]):
        add(name=f"thigh{i}", slot="thigh", anchor=("torso", x, y), heading=h, L=jit(150, .1), W=jit(118, .1), nl=3, tone=0.40 + 0.1 * (i % 2), pale=0.15 * (i > 2), region="thigh")
    add(name="hock0", slot="thigh", anchor=("leg", "near_hind", 0.62, -1), heading=105, L=108, W=88, nl=2, tone=0.5, pale=0.55, region="legfur")
    add(name="hock1", slot="thigh", anchor=("leg", "near_hind", 0.40, -1), heading=118, L=118, W=92, nl=2, tone=0.45, pale=0.35, region="legfur")
    # --- chest: bib, shoulder ruff, mane, elbow fringe
    for i, (x, y, h) in enumerate([(300, -330, 98), (352, -300, 88), (306, -238, 104), (352, -214, 92)]):
        add(name=f"bib{i}", slot="chest", anchor=("torso", x, y), heading=h, L=jit(112, .1), W=jit(124, .1), nl=3, tone=0.3 + 0.1 * (i // 2), pale=0.9, region="bib")
    for i, (x, y, h) in enumerate([(236, -420, 150), (196, -352, 130), (180, -280, 116)]):
        add(name=f"shoulder{i}", slot="chest", anchor=("torso", x, y), heading=h, L=jit(150, .1), W=jit(116, .1), nl=3, tone=0.25 + 0.12 * i, pale=0.1, region="shoulder")
    for i, (x, y, h) in enumerate([(318, -498, 188), (262, -496, 184)]):
        add(name=f"mane{i}", slot="chest", anchor=("torso", x, y), heading=h, L=jit(150, .1), W=jit(104, .1), nl=3, tone=0.05, region="mane")
    add(name="elbow0", slot="chest", anchor=("leg", "near_front", 0.55, -1), heading=110, L=104, W=84, nl=2, tone=0.5, pale=0.55, region="legfur")
    # --- head: cheek ruff, crown tufts, chin ruff (head frame, skull centre = 0,0)
    for i, (x, y, h) in enumerate([(-100, 36, 166), (-72, 92, 150), (-18, 126, 126), (-110, 110, 142), (30, 138, 108)]):
        add(name=f"cheek{i}", slot="cheek", anchor=("head", x, y), heading=h, L=jit(156, .1), W=jit(108, .1), nl=3, tone=0.12 + 0.05 * i, pale=0.8, region="cheek")
    for i, (x, y, h) in enumerate([(-104, -52, 178), (-110, 2, 168)]):
        add(name=f"crown{i}", slot="cheek", anchor=("head", x, y), heading=h, L=jit(118, .1), W=jit(86, .1), nl=2, tone=0.04, pale=0.0, region="crown")
    for i, (x, y, h) in enumerate([(70, 150, 86), (118, 126, 70)]):
        add(name=f"chin{i}", slot="cheek", anchor=("head", x, y), heading=h, L=jit(92, .1), W=jit(80, .1), nl=2, tone=0.2, pale=0.9, region="chin")
    # --- tail plume (drawn right after the tail lobe, behind the body)
    for i, (f, side, dh) in enumerate([(0.12, -1, 22), (0.30, 1, -18), (0.46, -1, 22), (0.62, 1, -18), (0.78, -1, 20), (0.93, 1, 0)]):
        add(name=f"tail{i}", slot="tail", anchor=("tail", f, side), heading=dh, L=jit(120 - 8 * i, .08), W=jit(100 - 6 * i, .08), nl=3 if i < 5 else 3, tone=0.3 + 0.07 * i, pale=0.10 * (i == 5), region="tail")
    for i, sp in enumerate(S):
        sp.z = i
        h0 = (200.0 + sp.heading) if sp.anchor[0] == "tail" else sp.heading
        nrm = np.array([-math.sin(math.radians(h0)), math.cos(math.radians(h0))])
        sp.flip = 1.0 if float(nrm @ LIGHT_AWAY) >= 0 else -1.0
    return S


@lru_cache(maxsize=1)
def specs():
    return profile_specs()


# ----------------------------------------------------------------------------- anchors -> canvas
def _seg_point(pts, f):
    """Point and heading (deg) at fraction f along a polyline."""
    pts = np.asarray(pts, float)
    d = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    cum = np.concatenate([[0], np.cumsum(d)])
    t = f * cum[-1]
    k = int(min(np.searchsorted(cum, t, side="right") - 1, len(d) - 1))
    q = (t - cum[k]) / max(d[k], 1e-9)
    p = pts[k] + q * (pts[k + 1] - pts[k])
    v = pts[k + 1] - pts[k]
    return p, math.degrees(math.atan2(v[1], v[0])), float(d[k])


def anchor_of(sp: Spec, F, pose):
    """(root canvas px, world heading deg) of a clump's anchor for this pose/frame, before secondary motion."""
    kind = sp.anchor[0]
    if kind == "torso":
        return F.pts_torso([sp.anchor[1:3]])[0], sp.heading + F.pitch
    if kind == "head":
        return F.pts_head([sp.anchor[1:3]])[0], sp.heading + F.pitch + F.nod
    if kind == "bust":
        return F([sp.anchor[1:3]])[0], sp.heading + math.degrees(F.rot)
    if kind == "leg":
        _, name, f, side = sp.anchor
        p, hd, _ = _seg_point(pose.legs[name]["joints"], f)
        nrm = np.array([-math.sin(math.radians(hd)), math.cos(math.radians(hd))])
        return F.pts_ground([p + nrm * side * 36.0])[0], sp.heading
    if kind == "tail":
        _, f, side = sp.anchor
        p, hd, _ = _seg_point(pose.tail, f)
        nrm = np.array([-math.sin(math.radians(hd)), math.cos(math.radians(hd))])
        wi = np.interp(f, np.linspace(0, 1, len(pose.tail_w)), pose.tail_w)
        return F.pts_ground([p + nrm * side * 0.34 * wi])[0], hd + sp.heading
    raise ValueError(kind)


def place(sp: Spec, F, pose, sec=None):
    """Return the posed Clump for this frame (no drawing)."""
    root, heading = anchor_of(sp, F, pose)
    a = b = 0.0
    if sec and "clump" in sec and sp.name in sec["clump"]:
        a, b = sec["clump"][sp.name]
    return pose_clump(sp, root, heading, F.s, a, b)


def bust_specs() -> list:
    """The coat of the front view (head-local px, head centre = 0,0, +x right): cheek ruff, crown tufts, chin ruff, two rows of chest shingles, shoulders."""
    rng = np.random.default_rng(707)
    S = []

    def add(**kw):
        if kw.get("nl") == 3 and kw["W"] >= 115:
            kw["nl"] = 4                                                     # big clumps get 4 blunt lobes -> 3 shallow notches
        S.append(Spec(seed=int(rng.integers(1, 10 ** 6)), **kw))

    def jit(v, a):
        return v * (1 + a * rng.uniform(-1, 1))

    # chest: a broad bib of overlapping clumps pointing in different directions (never a comb): lower row first so the upper row lies over its roots
    for i, x in enumerate((-330, -190, -55, 75, 205, 335)):
        add(name=f"chestB{i}", slot="chest", anchor=("bust", x + rng.uniform(-24, 24), 372 + 0.0004 * x * x + rng.uniform(-18, 18)), heading=90 + (x / 400.0) * 22 + rng.uniform(-24, 24), L=jit(230, .18), W=jit(210, .12), nl=3, tone=0.40 + 0.03 * i, pale=0.30, region="chest_low")
    for i, x in enumerate((-380, -230, -85, 60, 205, 350)):
        add(name=f"chestA{i}", slot="chest", anchor=("bust", x + rng.uniform(-26, 26), 240 + 0.00055 * x * x + rng.uniform(-18, 18)), heading=90 + (x / 420.0) * 24 + rng.uniform(-26, 26), L=jit(214, .2), W=jit(196, .12), nl=3, tone=0.16 + 0.02 * abs(i - 3), pale=0.78, region="chest_up")
    for sgn in (-1, 1):
        add(name=f"shoulder{sgn}", slot="chest", anchor=("bust", sgn * 470, 330), heading=90 + sgn * 52, L=210, W=170, nl=3, tone=0.30, pale=0.2, region="shoulder")
    # cheek ruff: pale plates sweeping outward and down; head-slot clumps lie over the head lobe
    for sgn in (-1, 1):
        for i, (x, y, h) in enumerate([(262, 30, 24), (268, 116, 44), (226, 190, 66)]):
            add(name=f"cheek{sgn}_{i}", slot="cheek", anchor=("bust", sgn * x, y), heading=(h if sgn > 0 else 180 - h), L=jit(176 - 10 * i, .06), W=jit(124, .06), nl=3, tone=0.10 + 0.05 * i, pale=0.76, region="cheek")
    for sgn in (-1, 1):
        for i, (x, y, h) in enumerate([(40, -212, -14), (140, -196, -30), (236, -140, -46)]):
            add(name=f"crown{sgn}_{i}", slot="top", anchor=("bust", sgn * x, y), heading=(h if sgn > 0 else 180 - h) % 360, L=jit(120, .06), W=jit(92, .06), nl=3, tone=0.06 + 0.03 * i, pale=0.12, region="crown")
    for i, (x, y, h) in enumerate([(-90, 236, 118), (96, 236, 64)]):
        add(name=f"chin{i}", slot="chin", anchor=("bust", x, y), heading=h, L=jit(130, .06), W=jit(140, .06), nl=3, tone=0.20, pale=0.86, region="chin")
    for i, sp in enumerate(S):
        sp.z = i
        nrm = np.array([-math.sin(math.radians(sp.heading)), math.cos(math.radians(sp.heading))])
        sp.flip = 1.0 if float(nrm @ LIGHT_AWAY) >= 0 else -1.0
    return S


@lru_cache(maxsize=1)
def bust_specs_cached():
    return bust_specs()


def make_coat_fn(slots_only=None, which="side"):
    """coat_fn(slot, F, pose) for cat_side.build / cat_front.build: returns the draw items of that slot (fixed order)."""
    allspecs = specs() if which == "side" else bust_specs_cached()

    def fn(slot, F, pose):
        if slots_only is not None and slot not in slots_only:
            return []
        sec = getattr(pose, "sec", None)
        return [dict(kind="clump", c=place(sp, F, pose, sec)) for sp in allspecs if sp.slot == slot]

    return fn
