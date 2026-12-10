"""Vice City street canyon from real geometry (centimetres): road, sidewalks, kerbs, buildings with recessed windows / cornices / balconies / awnings /
neon / rooftop clutter, lamp posts, palms. The street runs along z, centre x = 0, camera/cat live around y ~ 0..300.

Colours come from the measured GTA VI poster ramp (`engine.palette_gta6`): pastel pink/orchid/violet walls, deep violet glass, orange accent neon.
"""
from __future__ import annotations

import numpy as np

from .. import palette_gta6 as PAL
from . import geom as G, paint as PT
from .raster import concat, make_soup

ROAD_HALF, WALK_HALF = 480.0, 760.0


def _wallcol(rng, t=None):
    t = rng.choice([0.28, 0.38, 0.52, 0.66, 0.80, 0.92]) if t is None else t
    return np.clip(PAL.air(t) * 1.12 + 0.045, 0, 1.4)


def facade(x_face, sx, z0, z1, H, rng, wall, fh=380.0, bw=330.0, ground_h=520.0, base_y=0.0, glow_p=0.16):
    """One street-facing facade (plane x = x_face, outward normal toward the street centre = sx*(-1)... we only need geometry, shading is double-sided).
    Returns a soup with piers, spandrels, recessed windows (jambs, sill, head, back glass), trim."""
    parts = []
    L = z1 - z0
    nb = max(2, int(L // bw)); bwid = L / nb
    nf = max(2, int((H - ground_h) // fh))
    inward = -sx                                            # direction toward the street centre
    jamb = PAL.deep(0.55) * 0.9
    glass_dark = PAL.deep(0.95) * 0.30
    warm = PAL.lin(PAL.ACCENT_ORANGE); cool = PAL.lin("#FFC6E2")
    depth = 26.0

    def Q(p0, p1, p2, p3, col, **kw):
        parts.append(G.quads(p0, p1, p2, p3, col=col, **kw))
    # full wall strips by floor (spandrels): below / above windows, across the whole length
    ys = [base_y, base_y + ground_h] + [base_y + ground_h + i * fh for i in range(1, nf + 1)]
    ys[-1] = base_y + H
    win_w, win_h = bwid * 0.52, fh * 0.56
    rows = []
    for i in range(len(ys) - 1):
        y0, y1 = ys[i], ys[i + 1]
        if i == 0:                                           # ground floor: shop fronts (bigger glass, recessed deeper)
            wy0, wy1 = y0 + 60, y0 + ground_h - 110
            ww = bwid * 0.78
        else:
            wy0, wy1 = y0 + fh * 0.20, y0 + fh * 0.20 + win_h
            ww = win_w
        rows.append((y0, y1, wy0, wy1, ww))
    for (y0, y1, wy0, wy1, ww) in rows:
        c = wall * (0.95 + 0.1 * rng.random())
        # spandrel strips
        Q((x_face, y0, z0), (x_face, wy0, z0), (x_face, wy0, z1), (x_face, y0, z1), c)
        Q((x_face, wy1, z0), (x_face, y1, z0), (x_face, y1, z1), (x_face, wy1, z1), c * 1.04)
        # piers + windows per bay
        zc = z0 + (np.arange(nb) + 0.5) * bwid
        zl, zr = zc - ww / 2, zc + ww / 2
        zb0, zb1 = zc - bwid / 2, zc + bwid / 2
        n = nb
        xf = np.full(n, x_face)
        v = lambda x, y, z: np.stack([x, np.full(n, y) if np.ndim(y) == 0 else y, z], 1)
        Q(v(xf, wy0, zb0), v(xf, wy1, zb0), v(xf, wy1, zl), v(xf, wy0, zl), c * 0.98)
        Q(v(xf, wy0, zr), v(xf, wy1, zr), v(xf, wy1, zb1), v(xf, wy0, zb1), c * 0.98)
        xb = np.full(n, x_face + inward * depth)
        # recess: jambs, sill, head and back glass
        Q(v(xf, wy0, zl), v(xb, wy0, zl), v(xb, wy1, zl), v(xf, wy1, zl), jamb * 0.85)
        Q(v(xf, wy0, zr), v(xf, wy1, zr), v(xb, wy1, zr), v(xb, wy0, zr), jamb * 0.7)
        Q(v(xf, wy0, zl), v(xf, wy0, zr), v(xb, wy0, zr), v(xb, wy0, zl), jamb * 1.15)          # sill (lit from above)
        Q(v(xf, wy1, zl), v(xb, wy1, zl), v(xb, wy1, zr), v(xf, wy1, zr), jamb * 0.5)
        ground = (y1 - y0) > 450
        lit = rng.random(n) < (0.12 if ground else glow_p)
        gc = np.where(lit[:, None], np.where(((rng.random(n) < 0.35) & (not ground))[:, None], warm[None] * 0.9, cool[None] * (0.6 if ground else 0.9)), glass_dark[None]).astype(np.float32)
        em = np.where(lit, 1.0, 0.0).astype(np.float32)
        Q(v(xb, wy0, zl), v(xb, wy0, zr), v(xb, wy1, zr), v(xb, wy1, zl), gc, mat=PT.GLASS, em=np.tile(em * 0.9, 1))
        # trim: protruding sill slab + lintel
        out = inward * 14.0
        for (yy, hh, col) in ((wy0 - 10, 10, c * 1.12), (wy1, 12, c * 0.9)):
            bx = G.box((x_face + out / 2, yy + hh / 2, 0), (14, hh, 1))  # placeholder size (replaced below per window)
        # sill slabs as vectorised quads on top and front
        xo = np.full(n, x_face + out[0] if np.ndim(out) else x_face + out)
        Q(v(xf, wy0 - 12, zl - 14), v(xo, wy0 - 12, zl - 14), v(xo, wy0 - 12, zr + 14), v(xf, wy0 - 12, zr + 14), c * 0.8)
        Q(v(xo, wy0 - 12, zl - 14), v(xo, wy0, zl - 14), v(xo, wy0, zr + 14), v(xo, wy0 - 12, zr + 14), c * 1.1)
        Q(v(xf, wy0, zl - 14), v(xo, wy0, zl - 14), v(xo, wy0, zr + 14), v(xf, wy0, zr + 14), c * 1.2)
        Q(v(xo, wy1, zl - 10), v(xo, wy1 + 14, zl - 10), v(xo, wy1 + 14, zr + 10), v(xo, wy1, zr + 10), c * 0.88)
    # floor bands + cornice + plinth
    for yb, hh, pro, cm in [(base_y + ground_h - 10, 22, 22, 1.08), (base_y + H - 70, 70, 46, 1.1), (base_y, 40, 16, 0.85)]:
        xo = x_face + inward * pro
        Q((x_face, yb, z0), (xo, yb, z0), (xo, yb, z1), (x_face, yb, z1), wall * cm * 0.8)
        Q((xo, yb, z0), (xo, yb + hh, z0), (xo, yb + hh, z1), (xo, yb, z1), wall * cm)
        Q((x_face, yb + hh, z0), (xo, yb + hh, z0), (xo, yb + hh, z1), (x_face, yb + hh, z1), wall * cm * 1.25)
    # balconies on a few floors
    for i in range(2, nf):
        if rng.random() < 0.45:
            k = rng.integers(0, nb)
            zc = z0 + (k + 0.5) * bwid
            yb = base_y + ground_h + (i - 1) * fh + fh * 0.12
            xo = x_face + inward * 90
            Q((x_face, yb, zc - bwid * 0.4), (xo, yb, zc - bwid * 0.4), (xo, yb, zc + bwid * 0.4), (x_face, yb, zc + bwid * 0.4), wall * 0.78)
            Q((xo, yb, zc - bwid * 0.4), (xo, yb + 14, zc - bwid * 0.4), (xo, yb + 14, zc + bwid * 0.4), (xo, yb, zc + bwid * 0.4), wall * 1.1)
            Q((x_face, yb + 14, zc - bwid * 0.4), (xo, yb + 14, zc - bwid * 0.4), (xo, yb + 14, zc + bwid * 0.4), (x_face, yb + 14, zc + bwid * 0.4), wall * 1.2)
            for zz in np.linspace(zc - bwid * 0.4, zc + bwid * 0.4, 7):
                parts.append(G.box((xo - inward * 3, yb + 14 + 45, zz), (5, 90, 5), col=PAL.deep(0.7) * 0.9))
            parts.append(G.box((xo - inward * 3, yb + 14 + 92, zc), (6, 6, bwid * 0.8), col=PAL.deep(0.6)))
    # awnings over the shop fronts
    for k in range(nb):
        if rng.random() < 0.6:
            zc = z0 + (k + 0.5) * bwid; yb = base_y + ground_h - 90
            xo = x_face + inward * 120
            ac = PAL.air(rng.choice([0.0, 0.2, 0.9])) * 1.1
            Q((x_face, yb + 55, zc - bwid * 0.44), (xo, yb, zc - bwid * 0.44), (xo, yb, zc + bwid * 0.44), (x_face, yb + 55, zc + bwid * 0.44), ac)
            Q((xo, yb, zc - bwid * 0.44), (xo, yb - 28, zc - bwid * 0.44), (xo, yb - 28, zc + bwid * 0.44), (xo, yb, zc + bwid * 0.44), ac * 0.7)
    # neon signs
    for k in range(rng.integers(1, 3)):
        zc = rng.uniform(z0 + 120, z1 - 120); yb = base_y + ground_h + rng.uniform(60, 380)
        col = np.array([PAL.lin(PAL.ACCENT_ORANGE), PAL.air(0.05), PAL.lin("#FF8FC6")][rng.integers(0, 3)]) * 1.3
        xo = x_face + inward * 70
        parts.append(G.box((xo, yb, zc), (12, rng.uniform(60, 140), rng.uniform(14, 26)), col=col, mat=PT.NEON, em=2.2))
    return concat(*parts)


def building(rng, side, z0, z1, H, setback=0.0):
    sx = 1 if side > 0 else -1
    xf = sx * (WALK_HALF + setback)
    wall = _wallcol(rng)
    parts = [facade(xf, sx, z0, z1, H, rng, wall)]
    depth = 1600.0
    xb = xf + sx * depth
    # side walls, roof (street side faces are the facade)
    parts.append(G.quads([xf, 0, z0], [xb, 0, z0], [xb, H, z0], [xf, H, z0], col=wall * 0.82)) if False else None
    for zz in (z0, z1):
        parts.append(G.quad((xf, 0, zz), (xb, 0, zz), (xb, H, zz), (xf, H, zz), col=wall * 0.80))
    parts.append(G.quad((xf, H, z0), (xb, H, z0), (xb, H, z1), (xf, H, z1), col=wall * 0.9))
    # rooftop clutter
    for _ in range(rng.integers(2, 6)):
        c = np.array([xf + sx * rng.uniform(150, 700), H, rng.uniform(z0 + 100, z1 - 100)])
        w, d, h = rng.uniform(80, 260), rng.uniform(80, 260), rng.uniform(60, 220)
        parts.append(G.box(c + np.array([0, h / 2, 0]), (w, h, d), col=wall * rng.uniform(0.7, 1.05)))
    if rng.random() < 0.5:                                    # water tank on legs
        c = np.array([xf + sx * 420, H, (z0 + z1) / 2])
        tank, _ = G.loft(np.stack([c + [0, 190, 0], c + [0, 330, 0]]), 150, 150, sides=10, col=PAL.deep(0.6) * 0.9)
        parts.append(tank)
        for dx, dz in ((-90, -90), (90, -90), (-90, 90), (90, 90)):
            parts.append(G.box(c + np.array([dx, 95, dz]), (12, 190, 12), col=PAL.deep(0.7) * 0.8))
    return concat(*[p for p in parts if p is not None])


def palm(rng, base, h=900.0, lean=0.08, scale=1.0):
    """Palm tree: ringed curved trunk + ~14 drooping fronds + coconuts. Colours: poster palm core (dark violet) with pinker tips."""
    n = 12
    s = np.linspace(0, 1, n)
    d = np.array([rng.uniform(-1, 1), 0, rng.uniform(-1, 1)]); d = d / (np.linalg.norm(d) + 1e-9) * lean * h
    cen = np.stack([base[0] + d[0] * s ** 2, base[1] + h * s, base[2] + d[2] * s ** 2], 1)
    r = (22 - 11 * s) * scale * (1 + 0.10 * np.sin(s * 70))
    trunk, _ = G.loft(cen, r, r, sides=8, jitter=0.04, seed=int(rng.integers(0, 9999)), col=lambda P: PAL.deep(0.35 + 0.0 * P[:, 1]) * 0.30 + PAL.lin("#5A2A55") * 0.25, mat=PT.PALM)
    top = cen[-1]
    nfr = 14
    ang = np.linspace(0, 2 * np.pi, nfr, endpoint=False) + rng.uniform(0, 1)
    dirs = np.stack([np.cos(ang), rng.uniform(0.35, 0.85, nfr), np.sin(ang)], 1)
    L = rng.uniform(300, 380, nfr) * scale
    nrm = np.tile([0, 1.0, 0], (nfr, 1))
    segs = 6
    ramp = np.zeros((nfr, segs + 1, 3), np.float32)
    for k in range(segs + 1):
        f = k / segs
        ramp[:, k] = PAL.palm_core() * (1 - f) + PAL.deep(0.12) * f * 0.9 + PAL.air(0.05) * 0.10 * f
    fr = G.blades(np.tile(top, (nfr, 1)), dirs, nrm, L, np.full(nfr, 90.0) * scale, np.stack([np.zeros(nfr), -L * 0.75, np.zeros(nfr)], 1) + dirs * 0 , ramp, segs=segs, mat=PT.PALM, taper=1.3, ridge=0.5)
    nuts = [G.ellipsoid(top + np.array([rng.uniform(-18, 18), -22, rng.uniform(-18, 18)]), (12, 12, 12), subdiv=1, col=PAL.deep(0.4) * 0.5, mat=PT.PALM) for _ in range(3)]
    return concat(trunk, fr, *nuts)


def lamp(base, side):
    h = 520.0
    post, _ = G.loft(np.array([base, base + [0, h, 0], base + [-side * 70, h + 30, 0]]), [8, 6, 5], [8, 6, 5], sides=6, col=PAL.deep(0.7) * 0.7)
    head = G.box(base + np.array([-side * 80, h + 22, 0]), (46, 12, 26), col=PAL.lin("#FFD0E8") * 1.6, mat=PT.NEON, em=2.0)
    return concat(post, head)


def ground(z0, z1, tile=500.0):
    parts = []
    zs = np.arange(z0, z1, tile)
    asph = PAL.deep(0.78) * 0.55 + PAL.air(0.8) * 0.12
    walk = PAL.air(0.62) * 0.95
    for zz in zs:
        parts.append(G.quad((-ROAD_HALF, 0, zz), (ROAD_HALF, 0, zz), (ROAD_HALF, 0, zz + tile), (-ROAD_HALF, 0, zz + tile), col=asph, mat=PT.ASPHALT))
        for sx in (1, -1):
            a, b = sx * ROAD_HALF, sx * WALK_HALF
            parts.append(G.quad((a, 14, zz), (b, 14, zz), (b, 14, zz + tile), (a, 14, zz + tile), col=walk, mat=PT.CONCRETE))
            parts.append(G.quad((a, 0, zz), (a, 14, zz), (a, 14, zz + tile), (a, 0, zz + tile), col=walk * 0.8, mat=PT.CONCRETE))       # kerb face
        # centre dashed line + edge lines
        z = zz + 40.0
        parts.append(G.quad((-6, 0.6, z), (6, 0.6, z), (6, 0.6, z + 300), (-6, 0.6, z + 300), col=PAL.lin("#FFE4F0") * 0.85))
        for sx in (1, -1):                                   # edge lines
            parts.append(G.quad((sx * (ROAD_HALF - 30) - 5, 0.6, zz), (sx * (ROAD_HALF - 30) + 5, 0.6, zz), (sx * (ROAD_HALF - 30) + 5, 0.6, zz + tile), (sx * (ROAD_HALF - 30) - 5, 0.6, zz + tile), col=PAL.lin("#FFE4F0") * 0.55))
    return concat(*parts)


def build_city(seed=3, z0=-3500.0, z1=9000.0) -> dict:
    rng = np.random.default_rng(seed)
    parts = [ground(z0 - 500, z1 + 500)]
    for side in (1, -1):
        z = z0
        while z < z1:
            w = rng.uniform(1100, 2300)
            H = rng.choice([2600, 3400, 4200, 5200, 6600]) + rng.uniform(-200, 300)
            parts.append(building(rng, side, z, z + w, H, setback=rng.choice([0, 0, 60, 140])))
            z += w + rng.choice([0, 0, 120])
    for side in (1, -1):
        for z in np.arange(z0 + 300, z1, 1500):
            parts.append(palm(rng, np.array([side * (ROAD_HALF + 90), 14, z + rng.uniform(-200, 200)]), h=rng.uniform(780, 1100), lean=rng.uniform(0.04, 0.16) * side))
        for z in np.arange(z0 + 900, z1, 2200):
            parts.append(lamp(np.array([side * (ROAD_HALF + 35), 14, z]), side))
    return concat(*parts)
