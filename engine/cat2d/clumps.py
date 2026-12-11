"""Fur clumps (mechones) the Albion way: ONE BIG folded shard first (two flat planes meeting at a ridge, jagged lower border, pointed tip),
then the shadow colours are ADDED on top (cast shadow, shade plane, light sliver). Every clump is a closed, valid polygon set so the gates
can test it; clumps are drawn in a fixed order, so they cannot pass through each other."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from shapely.geometry import Polygon

from . import draw2d as D


@dataclass
class Clump:
    outline: np.ndarray                 # (n,2) full silhouette
    upper: np.ndarray                   # facing the light (between the top edge and the ridge)
    lower: np.ndarray                   # in shade (between the ridge and the toothed border)
    sliver: np.ndarray                  # thin light plane along the top edge
    ridge: np.ndarray                   # (m,2) the crease line
    base: tuple = (1, 1, 1)             # sRGB base colour
    z: int = 0
    teeth: int = 5
    name: str = ""
    shadow_off: tuple = (5.0, 9.0)
    meta: dict = field(default_factory=dict)


def _rot(pts, ang_deg, origin):
    c, s = math.cos(math.radians(ang_deg)), math.sin(math.radians(ang_deg))
    p = np.asarray(pts, np.float64)
    return np.stack([origin[0] + p[:, 0] * c - p[:, 1] * s, origin[1] + p[:, 0] * s + p[:, 1] * c], 1)


def make(root, angle, length, width, teeth=5, bend=0.12, flip=None, base=(1, 1, 1), z=0, name="", tooth_depth=0.22, sway=0.0):
    """root = (x, y) in pixels; angle = direction of the spine in degrees (0 = +x, 90 = down since y points down); `flip` = which side is the toothed
    (shaded) border: +1 -> toward +v (clockwise of the spine). `sway` bends the tip (used by the rig)."""
    L, W = float(length), float(width)
    if flip is None:                                                   # toothed (shaded) border on the side facing away from the light
        nrm = np.array([-math.sin(math.radians(angle)), math.cos(math.radians(angle))])
        flip = 1 if float(nrm @ np.array([0.55, 0.83])) >= 0 else -1
    bend_total = bend + sway
    # outline in local (u along the spine, v across); v>0 is the toothed / shaded side
    top_s = np.array([0.0, 0.12, 0.30, 0.55, 0.80, 0.94, 1.0])      # leaf-shaped: pointed root AND tip, so no plank-like cut ends
    top_v = np.array([0.0, -0.28, -0.46, -0.42, -0.27, -0.12, 0.0]) * W
    n = int(teeth)
    tip_s = np.linspace(0.93, 0.30, n)                          # outer points of the teeth, from the tip toward the root
    gap = (0.93 - 0.30) / max(n - 1, 1)
    bot = [(1.0, 0.0)]
    for i, s in enumerate(tip_s):
        depth = (0.50 - 0.16 * (i / max(n - 1, 1))) * W          # teeth get shorter toward the root
        bot.append((s, depth))                                   # outer point of the tooth
        bot.append((s - gap * 0.55, depth * (1.0 - tooth_depth * 2.2)))   # notch between this tooth and the next one (sawtooth: tips lead to the tip)
    bot = bot[:-1]
    bot.append((0.10, 0.20 * W))
    bot.append((0.0, 0.0))
    bot_s = np.array([b[0] for b in bot])
    bot_v = np.array([b[1] for b in bot])
    ridge_s = np.array([0.0, 0.3, 0.6, 0.85, 1.0])
    ridge_v = np.array([0.02, -0.12, -0.10, -0.05, 0.0]) * W

    def to_xy(s, v):
        u = s * L
        vv = v * flip + bend_total * L * (s ** 2)
        return _rot(np.stack([u, vv], 1), angle, root)

    top = to_xy(top_s, top_v)
    bt = to_xy(bot_s, bot_v)
    rg = to_xy(ridge_s, ridge_v)
    outline = np.concatenate([top, bt[1:]], 0)                   # root -> tip along the top edge, tip -> root along the teeth
    upper = np.concatenate([top, rg[::-1][1:-1]], 0)
    lower = np.concatenate([rg, bt[1:]], 0)
    k = (top_s >= 0.2) & (top_s <= 0.93)
    a = to_xy(top_s[k], top_v[k])
    b = to_xy(top_s[k], top_v[k] + 0.20 * W * (1 - top_s[k] * 0.8))
    sliver = np.concatenate([a, b[::-1]], 0)
    return Clump(outline=outline, upper=upper, lower=lower, sliver=sliver, ridge=rg, base=base, z=z, teeth=n, name=name,
                 meta=dict(root=tuple(root), angle=angle, length=L, width=W))


def draw(cv: D.Canvas, c: Clump, shade_amt=1.0):
    base = c.base
    sh = D.shade_of(base, shade_amt)
    li = D.light_of(base, 1.0)
    # 1) shadow ADDED on whatever lies under the clump: same outline shifted down-right, in the poster's indigo, translucent
    cv.fill(c.outline + np.array(c.shadow_off), D.deep(0.95), alpha=0.30)
    # 2) shade plane (lower facet with the toothed border): shade -> deeper toward the border
    cv.fill(c.lower, sh, D.shade_of(sh, 0.8), angle=90)
    # 3) lit facet: base -> light
    cv.fill(c.upper, base, li, angle=90)
    # 4) light sliver on the top edge
    cv.fill(c.sliver, D.light_of(base, 1.6), alpha=0.85)


def valid(c: Clump) -> bool:
    try:
        return all(Polygon(r).is_valid and Polygon(r).area > 10 for r in (c.outline, c.upper, c.lower))
    except Exception:
        return False
