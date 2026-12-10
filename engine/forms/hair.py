"""Head hair, eyebrows and stubble for the human builder (strand based, see engine.strands). Object space = the head's (origin at its centre)."""
from __future__ import annotations

import numpy as np

from .. import strands as S
from .human import HAIR, STUBBLE
from .sculpt import Field


def object_coords(F: Field):
    """Object-space coordinates of every covered pixel -> (h,w,3) (garbage where uncovered)."""
    h, w = F.h, F.w
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    return S.unproject(F.cam, xx, yy, np.where(F.z > -1e8, F.z, 0))


def hair_region(F: Field, O, hairline=7.5, side=-3.2) -> np.ndarray:
    x, y, z = O[..., 0], O[..., 1], O[..., 2]
    ax = np.abs(x)
    hl = np.where(ax < 3.6, hairline - 0.15 * ax, hairline - 0.5 - (ax - 3.6) * 1.55)
    top = y > hl
    sideburn = (ax > 5.5) & (y > side) & (z < 3.8)
    ear = (ax > 6.6) & (y < 2.6) & (y > -3.8) & (z > -3.2) & (z < 1.8)
    return (top | sideburn) & ~ear & F.mask & (y > -9)


def head_hair(F: Field, O, n=36000, seed=4, length_top=2.1, length_side=0.55, colors=((0, (0.04, 0.022, 0.016)), (0.55, (0.12, 0.055, 0.03)), (1, (0.22, 0.10, 0.05))),
              hairline=7.5, paint_scalp=True, part=0.35):
    rng = np.random.default_rng(seed)
    reg = hair_region(F, O, hairline)
    if paint_scalp:
        import cv2
        er = cv2.erode(reg.astype(np.uint8), np.ones((15, 15), np.uint8)) > 0
        F.mat[er & (F.mat == 0)] = HAIR
    P, Nn, px = S.scatter(F, reg, n, rng, soft=7)
    ax = np.abs(P[:, 0])
    # length: longer on top, cropped at the sides
    t = np.clip((P[:, 1] - 3.0) / 6.0, 0, 1) * np.clip(1.4 - ax / 5.0, 0, 1)
    L = length_side + (length_top - length_side) * t
    def flow(p):
        top = np.stack([part * np.sign(p[:, 0] + 1e-3) * 0.6, 0.15 + 0 * p[:, 1], -1.0 + 0 * p[:, 2]], -1)     # combed back, slight side part
        side = np.stack([np.sign(p[:, 0]) * 0.55, -0.9 + 0 * p[:, 1], -0.35 + 0 * p[:, 2]], -1)               # down and back over the ears
        k = np.clip((np.abs(p[:, 0]) - 4.0) / 2.5, 0, 1)[:, None]
        return top * (1 - k) + side * k
    pts, wd = S.grow(P, Nn, L, flow=flow, m=6, lift=0.4, curl=0.18, wobble=0.08, seed=seed, width=0.10, taper=0.85, gravity=(0, -0.15, 0))
    tt = np.linspace(0, 1, pts.shape[1], dtype=np.float32)[None, :].repeat(len(pts), 0)
    lab_shift = (rng.random(len(pts)).astype(np.float32) - 0.5) * 0.35
    base = S.ramp(list(colors), np.clip(tt * 0.9 + lab_shift[:, None], 0, 1))
    return S.Strands(pts, wd, base, np.full(len(pts), 0.95, np.float32), Nn, spec=0.35, spec_pow=35, spec_tint=(1.0, 0.8, 0.6), tag="hair")


def eyebrows(F: Field, O, n=1500, seed=9, anger=0.6, thick=1.0, color=(0.11, 0.06, 0.04)):
    rng = np.random.default_rng(seed)
    x, y, z = O[..., 0], O[..., 1], O[..., 2]
    ax = np.abs(x)
    cy = 2.5 + 0.5 * np.clip((ax - 1.2) / 4.2, 0, 1) - anger * 0.8 * np.clip(1 - (ax - 1.0) / 2.5, 0, 1) * 0.5
    reg = (np.abs(y - cy) < 0.65 * thick) & (ax > 0.9) & (ax < 5.7) & (z > 3.0) & F.mask
    P, Nn, px = S.scatter(F, reg, n, rng, soft=2.5)
    def flow(p):
        sx = np.sign(p[:, 0])
        a = np.abs(p[:, 0])
        up = 0.30 - 0.28 * np.clip((a - 3.6) / 2.0, 0, 1) * 2.0
        return np.stack([sx * 1.0, up + 0 * a, -0.15 + 0 * a], -1)
    pts, wd = S.grow(P, Nn, 1.0, flow=flow, m=4, lift=0.45, seed=seed, width=0.045, taper=0.6, jitter=0.3)
    base = np.broadcast_to(S.srgb_to_lin(np.array(color, np.float32)), pts.shape).copy() * (0.8 + 0.5 * rng.random((len(pts), 1, 1))).astype(np.float32)
    return S.Strands(pts, wd, base.astype(np.float32), np.full(len(pts), 0.95, np.float32), Nn, spec=0.15, spec_pow=25, tag="brow")


def stubble(F: Field, O, n=45000, seed=11, color=(0.16, 0.10, 0.07), density_falloff=True, paint=False):
    rng = np.random.default_rng(seed)
    x, y, z = O[..., 0], O[..., 1], O[..., 2]
    ax = np.abs(x)
    lips = (ax < 3.6) & (y < -5.6) & (y > -9.5) & (z > 6.0)
    zone = ((y < -3.6) & (y > -12.8) & (ax < 6.2) & (z > 0.2) & F.mask & ~lips) | ((y < -5.2) & (ax < 4.0) & (y > -6.0) & (z > 5.0) & ~lips & F.mask)
    zone &= F.mat == 0
    if paint:
        F.mat[zone] = STUBBLE
    P, Nn, px = S.scatter(F, zone, n, rng, soft=12)
    pts, wd = S.grow(P, Nn, 0.22, flow=None, m=2, lift=1.0, seed=seed, width=0.05, taper=0.3, jitter=0.5,
                     gravity=(0, -0.7, 0))
    base = np.broadcast_to(S.srgb_to_lin(np.array(color, np.float32)), pts.shape).copy() * (0.6 + 0.9 * rng.random((len(pts), 1, 1))).astype(np.float32)
    return S.Strands(pts, wd, base.astype(np.float32), (0.18 + 0.30 * rng.random(len(pts))).astype(np.float32), Nn, spec=0.05, spec_pow=15, tag="stubble")
