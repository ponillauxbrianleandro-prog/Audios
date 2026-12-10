"""Materials and character lighting for sculpted fields (engine.forms.sculpt.Field).

Turns depth/normals/material-ids into light: wrap-lit skin with red subsurface bleeding at the terminator, oily specular, leather and
cloth sheen, wet eyes with a catch-light, ambient occlusion, cast shadows from the key light, coloured fill and rim. All parameters are
data: a `Material` per id, a `Lighting` per scene. Stroke tints (`Field.tint`) let a muscle, a cheek pad or an eye socket carry its own colour.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import cv2
import numpy as np

from .forms.sculpt import Field


def _fbm(h, w, scale, seed, octaves=4):
    """Cheap value-noise fBm in [0,1] via blurred random fields."""
    rng = np.random.default_rng(seed)
    out = np.zeros((h, w), np.float32)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        s = max(2, int(scale / (2 ** o)))
        n = rng.random((h // s + 2, w // s + 2)).astype(np.float32)
        n = cv2.resize(n, (w, h), interpolation=cv2.INTER_CUBIC)
        out += amp * n
        tot += amp
        amp *= 0.5
    out /= tot
    return (out - out.min()) / max(out.max() - out.min(), 1e-6)


def srgb2lin(x):
    x = np.asarray(x, np.float32)
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4).astype(np.float32)


def lin2srgb(x):
    x = np.clip(x, 0, None)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(x, 1 / 2.4) - 0.055).astype(np.float32)


@dataclass
class Material:
    name: str
    base: tuple = (0.6, 0.5, 0.4)      # sRGB 0..1
    spec: float = 0.1                   # specular strength
    spec_pow: float = 30.0
    sss: float = 0.0                    # subsurface wrap / bleed 0..1
    sss_color: tuple = (0.9, 0.25, 0.12)
    micro: float = 0.0                  # pore / grain bump strength
    micro_scale: float = 2.0
    vary: float = 0.0                   # large-scale colour variation (0..1)
    vary_color: tuple = (0.9, 0.5, 0.4)
    sheen: float = 0.0                  # grazing-angle brightening (cloth / velvet / fur)
    id: int = 0


@dataclass
class Lighting:
    key_dir: tuple = (-0.55, -0.55, 0.65)      # screen space (x right, y down, z to viewer), pointing TOWARD the light
    key_color: tuple = (1.25, 1.02, 0.80)      # linear
    fill_dir: tuple = (0.7, -0.1, 0.55)
    fill_color: tuple = (0.18, 0.24, 0.36)
    rim_dir: tuple = (0.9, -0.3, -0.2)
    rim_color: tuple = (0.55, 0.62, 0.8)
    sky: tuple = (0.20, 0.22, 0.28)
    ground: tuple = (0.10, 0.07, 0.06)
    ao_strength: float = 0.85
    shadow: bool = True
    shadow_strength: float = 0.88


class Palette:
    """Material registry (id <-> Material)."""

    def __init__(self):
        self.mats: list[Material] = []

    def add(self, **kw) -> int:
        m = Material(**kw)
        m.id = len(self.mats)
        self.mats.append(m)
        return m.id

    def lut(self, attr):
        return np.array([getattr(m, attr) for m in self.mats], np.float32)


def _norm(v):
    v = np.asarray(v, np.float32)
    return v / np.linalg.norm(v)


def stroke_luts(field: Field):
    """Per-stroke arrays: tint (n,3) multiplicative sRGB, tint_amount (n,), uv-less extras."""
    n = len(field.strokes)
    tint = np.ones((n + 1, 3), np.float32)
    amt = np.zeros(n + 1, np.float32)
    for i, s in enumerate(field.strokes):
        t = getattr(s, "tint", None)
        if t is not None:
            tint[i] = np.asarray(t[:3], np.float32)
            amt[i] = t[3] if len(t) > 3 else 1.0
    return tint, amt


def paint_eyes(field: Field, base: np.ndarray, iris=(0.30, 0.44, 0.50), seed=5, aurora=None, pupil=0.19, slit=0.0, iris_r=0.62) -> np.ndarray:
    """Paints iris (radial fibres, limbal ring), pupil and a darker sclera edge on every stroke tagged "eye" using its gaze direction."""
    h, w = field.h, field.w
    cam = field.cam
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    rng = np.random.default_rng(seed)
    for st in field.strokes:
        if st.tag != "eye" or "gaze" not in st.extra:
            continue
        sel = field.sid == st.sid
        if not sel.any():
            continue
        c = cam.project(st.extra["center"].reshape(1, 3))[0]
        r = float(st.extra["radius"]) * cam.scale
        nx, ny = (xx - c[0]) / r, (yy - c[1]) / r
        rr = nx * nx + ny * ny
        nz = np.sqrt(np.clip(1 - rr, 0, 1))
        g = cam.project_dir(st.extra["gaze"].reshape(1, 3))[0]
        g /= np.linalg.norm(g)
        cosang = nx * g[0] + ny * g[1] + nz * g[2]
        ang = np.arccos(np.clip(cosang, -1, 1))
        # angular frame around the gaze axis for radial fibres
        u = np.cross(g, [0, 0, 1.0]) if abs(g[2]) < 0.99 else np.array([1.0, 0, 0])
        u /= np.linalg.norm(u)
        v = np.cross(g, u)
        px, py_, pz = nx, ny, nz
        a = np.arctan2(px * v[0] + py_ * v[1] + pz * v[2], px * u[0] + py_ * u[1] + pz * u[2])
        fib = 0.5 + 0.5 * np.sin(a * 23 + 3 * np.sin(a * 5 + rng.random() * 6))
        fib2 = 0.5 + 0.5 * np.sin(a * 41 + 2.0)
        irs, pup = 0.50, pupil + 0.04 * np.sin(a * 3)
        if aurora is not None:
            irs = iris_r
        t = np.clip(ang / irs, 0, 1)
        col = np.array(iris, np.float32)
        inner = np.clip(col * 1.35 + np.array([0.22, 0.16, 0.0], np.float32), 0, 1)   # warm ring near the pupil (like real hazel/blue eyes)
        ring = np.clip((t - 0.25) / 0.45, 0, 1)[..., None]
        icol = inner * (1 - ring) + col * ring
        icol = icol * (0.72 + 0.4 * (0.6 * fib + 0.4 * fib2))[..., None]
        limb = np.clip((t - 0.78) / 0.22, 0, 1)[..., None]
        icol = icol * (1 - 0.75 * limb)
        if aurora is not None:
            # aurora curtains: radial colour ramp (pupil rim -> limbus) warped by angular waves, brighter streaks along the fibres
            from . import strands as _S
            tw = np.clip(t + 0.10 * np.sin(a * 4 + 1.3) + 0.06 * np.sin(a * 9 + 0.4), 0, 1)
            icol = _S.ramp(aurora, tw) * (0.75 + 0.5 * fib)[..., None]
            icol = np.clip(_S.lin_to_srgb(icol), 0, 1)
            limb = np.clip((t - 0.86) / 0.14, 0, 1)[..., None]
            icol = icol * (1 - 0.65 * limb)
        iris_m = np.clip((irs - ang) / 0.035, 0, 1)
        if slit > 0:
            gx, gy = ang * np.cos(a), ang * np.sin(a)
            pup_m = np.clip((pup - np.sqrt((gx / (1 + slit)) ** 2 + (gy * (1 + slit * 1.6)) ** 2)) / 0.03, 0, 1)
        else:
            pup_m = np.clip((pup - ang) / 0.03, 0, 1)
        icol = icol * (1 - pup_m[..., None]) + np.array([0.02, 0.02, 0.025], np.float32) * pup_m[..., None]
        sclera = base[sel]
        edge = np.clip((np.sqrt(rr) - 0.55) / 0.45, 0, 1)[..., None]
        scl = np.array([0.93, 0.90, 0.86], np.float32) * (1 - 0.35 * edge) + np.array([0.9, 0.62, 0.58], np.float32) * 0.0
        full = scl * (1 - iris_m[..., None]) + icol * iris_m[..., None]
        base[sel] = full[sel]
    return base


def shade(field: Field, pal: Palette, light: Lighting, seed: int = 1, detail_px: float = 1.0, iris=(0.30, 0.44, 0.50), eye_kw=None) -> dict:
    """Returns dict(rgb=linear lit colour (h,w,3), albedo=sRGB, N, ao, shadow, spec) for the covered pixels (background = 0)."""
    h, w = field.h, field.w
    m = field.mask
    N = field.normals().copy()
    mid = np.clip(field.mat, 0, len(pal.mats) - 1)
    # ---- albedo with per-stroke tint and large-scale variation
    base = np.stack([pal.lut("base")[:, c][mid] for c in range(3)], -1)
    tint, tamt = stroke_luts(field)
    sid = np.where(field.sid >= 0, field.sid, len(field.strokes))
    base = base * (1 - tamt[sid][..., None]) + base * tint[sid] * tamt[sid][..., None]
    base = paint_eyes(field, base.copy(), iris, **(eye_kw or {}))
    vary = pal.lut("vary")[mid]
    if vary.max() > 0:
        n1 = _fbm(h, w, 90, seed)
        vc = np.stack([pal.lut("vary_color")[:, c][mid] for c in range(3)], -1)
        k = (vary * (n1 - 0.5) * 2)[..., None]
        base = np.clip(base + (vc - base) * np.clip(k, -0.6, 0.6) * 0.6, 0, 1)
    # ---- micro bump (pores / leather grain) perturbs the normal
    micro = pal.lut("micro")[mid]
    if micro.max() > 0:
        sc = pal.lut("micro_scale")[mid].mean() if micro.max() > 0 else 2
        g = _fbm(h, w, max(2, int(3 * detail_px * sc)), seed + 7, octaves=3)
        gx = cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3)
        gy = cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3)
        N[..., 0] -= gx * micro * 2.2
        N[..., 1] -= gy * micro * 2.2
        N /= np.linalg.norm(N, axis=-1, keepdims=True)
    A = srgb2lin(base)
    # ---- terms
    ao = field.ao()
    ao = 1 - light.ao_strength * (1 - ao)
    K = _norm(light.key_dir)
    F = _norm(light.fill_dir)
    R = _norm(light.rim_dir)
    ndl = N @ K
    sh = field.shadow(K) if light.shadow else np.ones((h, w), np.float32)
    sh = 1 - light.shadow_strength * (1 - sh)
    sss = pal.lut("sss")[mid]
    wrap = 0.5 * sss
    diff = np.clip((ndl + wrap) / (1 + wrap), 0, 1)
    straight = np.clip(ndl, 0, 1)
    sss_col = np.stack([pal.lut("sss_color")[:, c][mid] for c in range(3)], -1)
    key = np.array(light.key_color, np.float32)
    direct = (A * (straight * sh)[..., None]) * key
    # subsurface: light that wraps past the terminator picks up the blood colour; soft shadows let it through
    bleed = np.clip(diff - straight, 0, 1) * (0.35 + 0.65 * sh) * sss
    direct = direct + (A * srgb2lin(sss_col) * 0.85)[...] * bleed[..., None] * key
    fill = A * np.clip(N @ F, 0, 1)[..., None] * np.array(light.fill_color, np.float32) * (0.45 + 0.55 * ao[..., None])
    up = -N[..., 1:2]                                    # screen y is down: up-facing normals have -y
    amb = (np.array(light.sky, np.float32) * (0.5 + 0.5 * up) + np.array(light.ground, np.float32) * (0.5 - 0.5 * up)) * A * ao[..., None]
    facing = np.clip(1 - N[..., 2], 0, 1)
    rim = (facing ** 2.2 * np.clip(N @ R + 0.15, 0, 1))[..., None] * np.array(light.rim_color, np.float32) * (0.4 + 0.6 * A) * ao[..., None]
    sheen = pal.lut("sheen")[mid]
    rim = rim + (facing ** 1.5 * sheen)[..., None] * A * 1.2 * key * 0.5
    Hh = _norm(K + np.array([0, 0, 1], np.float32))
    ndh = np.clip(N @ Hh, 0, 1)
    spec_amt = pal.lut("spec")[mid] * 1.0
    sp = (spec_amt * ndh ** pal.lut("spec_pow")[mid] * sh * np.clip(ndl * 4, 0, 1))[..., None] * key
    rgb = (direct + fill + amb + rim + sp) * m[..., None]
    return dict(rgb=rgb.astype(np.float32), albedo=base, N=N, ao=ao, shadow=sh, spec=sp, mid=mid)


def tonemap_painterly(rgb_lin: np.ndarray, mask: np.ndarray, exposure=1.0, contrast=1.08, sat=1.05, painterly=1.0, seed=3) -> np.ndarray:
    """Filmic curve + gentle painterly smoothing. Returns sRGB float 0..1 (background left black, alpha is the mask)."""
    x = rgb_lin * exposure
    a, b, c, d, e = 2.51, 0.03, 2.43, 0.59, 0.14
    x = np.clip((x * (a * x + b)) / (x * (c * x + d) + e), 0, 1)
    img = lin2srgb(x)
    y = (img * np.array([0.2126, 0.7152, 0.0722], np.float32)).sum(-1, keepdims=True)
    img = np.clip(y + (img - y) * sat, 0, 1)
    img = np.clip((img - 0.5) * contrast + 0.5, 0, 1)
    if painterly > 0:
        u8 = (img * 255).astype(np.uint8)
        sm = cv2.bilateralFilter(u8, d=0, sigmaColor=14 * painterly, sigmaSpace=3.0 * painterly).astype(np.float32) / 255
        img = img * (1 - 0.6 * min(painterly, 1)) + sm * 0.6 * min(painterly, 1)
    return img.astype(np.float32)
