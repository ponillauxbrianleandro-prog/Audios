"""Painterly deferred shading of a visibility buffer with the GTA VI poster palette, plus sky, fog, DoF, bloom and grade.

Look rules (owner's Albion reference): crisp facets, soft 3-band painterly light ramp, warm key / periwinkle-violet fill (shadows go violet-blue,
never black), pink rim, hand-painted gradient inside each facet (corner colours), slight per-facet value jitter, big expressive eyes.
Linear rgb everywhere inside; `to_srgb8` at the end.
"""
from __future__ import annotations

import cv2
import numba as nb
import numpy as np

from .. import palette_gta6 as PAL
from .raster import Cam, LightCam, VisBuf, face_normals, shadow_depth, ssao

DEFAULT, FUR, SKIN, EYE, WHISKER, WALL, GLASS, PALM, ASPHALT, CONCRETE, NEON, PAD = range(12)
NMAT = 12


def mat_table(style=None):
    """per material: smooth_k, spec, rim, ao_gain, jitter, shadow_strength, noise_amp, env flag (world sun + city shadow map)"""
    t = np.zeros((NMAT, 12), np.float32)
    #                  smooth spec  rim   ao   jit   shad  noise
    t[DEFAULT][:10] = (0.0, 0.0, 0.25, 0.8, 0.03, 0.7, 0.0, 0, 0.0, 0.0)
    t[FUR][:10] = (0.0, 0.25, 0.55, 0.9, 0.06, 0.75, 0.0, 0, 0.0, 0.0)
    t[SKIN][:10] = (0.6, 0.30, 0.35, 0.8, 0.02, 0.7, 0.0, 0, 0.0, 0.0)
    t[EYE][:10] = (1.0, 1.0, 0.0, 0.2, 0.0, 0.2, 0.0, 0, 0.0, 0.0)
    t[WHISKER][:10] = (0.0, 0.0, 0.7, 0.3, 0.0, 0.1, 0.0, 0, 0.0, 0.0)
    t[WALL][:10] = (0.0, 0.05, 0.2, 1.0, 0.02, 0.8, 0.10, 0, 0.0, 0.0)
    t[GLASS][:10] = (0.0, 0.8, 0.1, 0.6, 0.0, 0.6, 0.0, 0, 0.0, 0.0)
    t[PALM][:10] = (0.0, 0.1, 0.5, 0.9, 0.05, 0.8, 0.0, 0, 0.0, 0.0)
    t[ASPHALT][:10] = (0.0, 0.15, 0.1, 1.0, 0.0, 0.8, 0.16, 0, 0.0, 0.0)
    t[CONCRETE][:10] = (0.0, 0.05, 0.1, 1.0, 0.0, 0.8, 0.12, 0, 0.0, 0.0)
    t[NEON][:10] = (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0, 0.0, 0.0)
    t[PAD][:10] = (0.7, 0.2, 0.2, 0.8, 0.0, 0.6, 0.0, 0, 0.0, 0.0)
    t[:, 10] = 1.0                                          # 3-band cel quantisation strength (1 = legacy bands, 0 = smooth painted ramp)
    for m_ in (WALL, GLASS, PALM, ASPHALT, CONCRETE):
        t[m_, 7] = 1.0
    t[ASPHALT, 8] = 1.0                                     # asphalt aggregate normal jitter + tyre-wear lanes (legacy look)
    t[ASPHALT, 6] = 0.42
    if style == "albion":                  # clean painted planes: no specular, soft rim, light contact AO, no procedural noise, little per-facet jitter
        t[:, 1] = 0.0
        t[:, 2] *= 0.30
        t[:, 3] = np.minimum(t[:, 3], 0.55)
        t[:, 4] *= 0.5
        t[:, 6] = 0.0
        t[WALL, 6] = 0.025
        t[ASPHALT, 6] = 0.0
        t[ASPHALT, 8] = 0.0
        t[:, 9] = 1.0                                        # lighter ambient in the world-sun (city) materials: clean pastel shadows, not a dark canyon
        t[EYE, 3] = 0.1
    if style == "albion2":                 # round 4: smooth painted ramp, vertex normals drive the facets, wide value range, no spec, almond eye
        t[:, 1] = 0.0
        t[:, 2] *= 0.25
        t[:, 3] = np.minimum(t[:, 3], 0.55)
        t[:, 4] = 0.0
        t[:, 6] = 0.0
        t[WALL, 6] = 0.025
        t[ASPHALT, 6] = 0.0; t[ASPHALT, 8] = 0.0
        t[:, 9] = 1.0
        t[:, 10] = 0.0
        t[SKIN, 0] = 0.62                                  # body/head: soft vertex normals blended with the face normal (big planes, soft inside, hard where split)
        t[FUR, 0] = 0.75                                   # plates: mostly the skin normal (clean sheets), a little facet
        t[EYE, 3] = 0.1; t[EYE, 11] = 1.0                 # almond eye shader
    return t


@nb.njit(cache=True, fastmath=True)
def _hash(n):
    n = (n << 13) ^ n
    return ((n * (n * n * 15731 + 789221) + 1376312589) & 0x7fffffff) / 2147483647.0


@nb.njit(cache=True, fastmath=True)
def _vn(x, y, z):
    xi, yi, zi = int(np.floor(x)), int(np.floor(y)), int(np.floor(z))
    fx, fy, fz = x - xi, y - yi, z - zi
    fx = fx * fx * (3 - 2 * fx); fy = fy * fy * (3 - 2 * fy); fz = fz * fz * (3 - 2 * fz)
    s = 0.0
    for dx in range(2):
        for dy in range(2):
            for dz in range(2):
                h = _hash(xi + dx + (yi + dy) * 57 + (zi + dz) * 131)
                s += h * (fx if dx else 1 - fx) * (fy if dy else 1 - fy) * (fz if dz else 1 - fz)
    return s


@nb.njit(cache=True, fastmath=True)
def _shadow(p, sm, c, r, u, f, k, res, bias, spread=1.0, rad=1):
    """Percentage-closer filtered lookup (returns -1 outside the map). rad == 1: 3x3 grid; rad > 1: 16 spiral taps with a per-point random rotation
    out to rad*spread texels, i.e. a soft penumbra that turns into fine noise instead of visible texel blocks."""
    d0, d1, d2 = p[0] - c[0], p[1] - c[1], p[2] - c[2]
    sx = res * 0.5 + k * (d0 * r[0] + d1 * r[1] + d2 * r[2])
    sy = res * 0.5 - k * (d0 * u[0] + d1 * u[1] + d2 * u[2])
    z = d0 * f[0] + d1 * f[1] + d2 * f[2]
    m = rad * spread + 2
    if sx < m or sy < m or sx > res - m - 1 or sy > res - m - 1:
        return -1.0
    lit = 0.0
    if rad <= 1:
        for dy in range(-1, 2):
            for dx in range(-1, 2):
                if z - bias <= sm[int(sy) + dy, int(sx) + dx]:
                    lit += 1.0
        return lit / 9.0
    a0 = _hash(int(p[0] * 13.0) * 7919 + int(p[2] * 17.0) * 104729 + int(p[1] * 11.0)) * 6.2831853
    for i in range(16):
        rr = rad * spread * np.sqrt((i + 0.5) / 16.0)
        a = a0 + i * 2.39996323
        ix, iy = int(sx + np.cos(a) * rr), int(sy + np.sin(a) * rr)
        if z - bias <= sm[iy, ix]:
            lit += 1.0
    return lit / 16.0


@nb.njit(cache=True, fastmath=True)
def _eye(u, v, ang_off, ramp):
    """Cat eye on the unit disc (u,v): near-black pupil, aurora iris ramp, pink rim. Returns r,g,b (linear) and an extra darkness."""
    r = np.sqrt(u * u + v * v)
    a = (np.arctan2(v, u) + ang_off) / 6.2831853 + 0.5
    n = ramp.shape[0]
    if r > 1.0:
        return 0.9, 0.35, 0.55
    if r > 0.93:                                   # pink eyelid rim
        t = (r - 0.93) / 0.07
        return 0.95 * (1 - t) + 0.9 * t, 0.42 * (1 - t) + 0.34 * t, 0.62 * (1 - t) + 0.52 * t
    pup = 0.30 + 0.03 * np.sin(a * 6.2831853 * 3.0)
    if r < pup:
        return 0.012, 0.006, 0.02
    rr = (r - pup) / (0.93 - pup)                   # 0 at pupil edge .. 1 at the rim
    # aurora: ramp position drifts with angle (curtains) and radius
    t = rr * 0.75 + 0.25 * (0.5 + 0.5 * np.sin(a * 6.2831853 * 2.0 + rr * 3.0))
    t = min(max(t, 0.0), 0.999) * (n - 1)
    i = int(t); f = t - i
    cr = ramp[i, 0] * (1 - f) + ramp[i + 1, 0] * f
    cg = ramp[i, 1] * (1 - f) + ramp[i + 1, 1] * f
    cb = ramp[i, 2] * (1 - f) + ramp[i + 1, 2] * f
    q = min(max((rr - 0.30) / 0.7, 0.0), 1.0)
    dk = 0.10 + 0.90 * q ** 1.1                      # dark next to the pupil, aurora glow toward the rim
    return cr * dk * 1.5, cg * dk * 1.5, cb * dk * 1.5


@nb.njit(cache=True, fastmath=True)
def _eye2(u, v):
    """Albion-style almond eye on the visible cap (u lateral, v up, unit disc): bright green iris with a darker limbal ring, vertical slit pupil, dark upper lid, small catchlight."""
    vv = v * 1.18
    r = np.sqrt(u * u + vv * vv)
    if r > 1.0:
        return 0.05, 0.025, 0.06
    lid = min(max((v - 0.18) / 0.5, 0.0), 1.0)                      # shadow of the upper lid
    low = min(max((-v - 0.55) / 0.4, 0.0), 1.0)
    t = min(r, 1.0)
    cr = 0.12 * (1 - t) + 0.015 * t
    cg = 0.62 * (1 - t) + 0.20 * t
    cb = 0.34 * (1 - t) + 0.12 * t
    rim = min(max((r - 0.80) / 0.2, 0.0), 1.0)
    cr, cg, cb = cr * (1 - 0.8 * rim), cg * (1 - 0.8 * rim), cb * (1 - 0.7 * rim)
    pw = 0.15 * (1.0 - 0.55 * abs(v))
    if abs(u) < pw and r < 0.86:
        return 0.008, 0.004, 0.012
    k = 1.0 - 0.78 * lid - 0.35 * low
    cr, cg, cb = cr * k, cg * k, cb * k
    hx, hy = u + 0.30, v - 0.34
    if hx * hx + hy * hy < 0.012:
        return 1.2, 1.15, 1.25
    return cr, cg, cb


@nb.njit(parallel=True, fastmath=True, cache=True)
def _shade(tid, b1, b2, depth, P, C, N, UV, mat, gid, em, ex, Nf, campos, key, keycol, ambtop, ambbot, rimdir, rimcol, hazeLUT, hazeK, hazeH,
           ao, mt, sm0, c0, r0, u0, f0, k0, res0, sm1, c1, r1, u1, f1, k1, res1, ekey, ekeycol, sm2, c2, r2, u2, f2, k2, res2, eye_ramp, fog_ref, out, alpha):
    H, W = tid.shape
    for y in nb.prange(H):
        for x in range(W):
            i = tid[y, x]
            if i < 0:
                alpha[y, x] = 0.0
                continue
            alpha[y, x] = 1.0
            w1, w2 = b1[y, x], b2[y, x]
            w0 = 1.0 - w1 - w2
            p = np.empty(3); col = np.empty(3); nv = np.empty(3)
            for a in range(3):
                p[a] = w0 * P[i, 0, a] + w1 * P[i, 1, a] + w2 * P[i, 2, a]
                col[a] = w0 * C[i, 0, a] + w1 * C[i, 1, a] + w2 * C[i, 2, a]
                nv[a] = w0 * N[i, 0, a] + w1 * N[i, 1, a] + w2 * N[i, 2, a]
            uu = w0 * UV[i, 0, 0] + w1 * UV[i, 1, 0] + w2 * UV[i, 2, 0]
            vv = w0 * UV[i, 0, 1] + w1 * UV[i, 1, 1] + w2 * UV[i, 2, 1]
            m = mat[i]
            vx, vy, vz = campos[0] - p[0], campos[1] - p[1], campos[2] - p[2]
            dist = np.sqrt(vx * vx + vy * vy + vz * vz)
            vx /= dist; vy /= dist; vz /= dist
            nx, ny, nz = Nf[i, 0], Nf[i, 1], Nf[i, 2]
            flip = 1.0
            if nx * vx + ny * vy + nz * vz < 0:
                flip = -1.0
            nx *= flip; ny *= flip; nz *= flip
            sk = mt[m, 0]
            nl = nv[0] * nv[0] + nv[1] * nv[1] + nv[2] * nv[2]
            if sk > 0 and nl > 0.1:
                il = 1.0 / np.sqrt(nl)
                sx_, sy_, sz_ = nv[0] * il * flip, nv[1] * il * flip, nv[2] * il * flip
                if sx_ * vx + sy_ * vy + sz_ * vz < 0:
                    sx_, sy_, sz_ = -sx_, -sy_, -sz_
                nx = nx * (1 - sk) + sx_ * sk; ny = ny * (1 - sk) + sy_ * sk; nz = nz * (1 - sk) + sz_ * sk
                il = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
                nx *= il; ny *= il; nz *= il
            if m == 8 and mt[m, 8] > 0.5:                       # asphalt aggregate: jitter the normal so the sun glints like wet stone
                jx = _vn(p[0] * 0.9, 3.0, p[2] * 0.9) - 0.5; jz = _vn(p[0] * 0.9 + 9.0, 7.0, p[2] * 0.9) - 0.5
                nx += jx * 0.55; nz += jz * 0.55
                il = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz); nx *= il; ny *= il; nz *= il
                tr = np.exp(-((abs(p[0]) - 150.0) / 38.0) ** 2) * (0.5 + _vn(p[0] * 0.02, 1.0, p[2] * 0.004))
                col[0] *= 1.0 - 0.30 * tr; col[1] *= 1.0 - 0.30 * tr; col[2] *= 1.0 - 0.22 * tr
            # ---- procedural weathering for architecture / ground (world space, hand-made look)
            na = mt[m, 6]
            if na > 0:
                q = _vn(p[0] * 0.05, p[1] * 0.05, p[2] * 0.05) * 0.6 + _vn(p[0] * 0.4, p[1] * 0.4, p[2] * 0.4) * 0.3 + _vn(p[0] * 2.0, p[1] * 2.0, p[2] * 2.0) * 0.1
                g = 1.0 + na * (q - 0.5) * 2.0
                q2 = _vn(p[0] * 0.021 + 17.0, p[1] * 0.021, p[2] * 0.021 + 5.0)
                col[0] *= g * (1.0 + 0.30 * (q2 - 0.5)); col[1] *= g; col[2] *= g * (1.0 - 0.30 * (q2 - 0.5))
                if m == 5:
                    gr = 0.70 + 0.30 * min(max(p[1] / 700.0, 0.0), 1.0)
                    col[0] *= gr; col[1] *= gr; col[2] *= gr
            # ---- lighting: cat/props use the camera-relative studio key (+ cat-only shadow maps), the city uses the world sun + city shadow map
            env = mt[m, 7] > 0.5
            if env:
                kx_, ky_, kz_ = ekey[0], ekey[1], ekey[2]
                kc0, kc1, kc2 = ekeycol[0], ekeycol[1], ekeycol[2]
            else:
                kx_, ky_, kz_ = key[0], key[1], key[2]
                kc0, kc1, kc2 = keycol[0], keycol[1], keycol[2]
            ndl = nx * kx_ + ny * ky_ + nz * kz_
            wrap = 0.5 + 0.5 * ndl
            sh = 1.0
            ss = mt[m, 5]
            if ss > 0 and ndl > -0.2:
                if env:
                    sh = _shadow(p, sm2, c2, r2, u2, f2, k2, res2, 3.0 / k2 + 5.0, 1.5, 3)
                    if sh < 0.0:
                        sh = 1.0
                else:
                    sh = _shadow(p, sm0, c0, r0, u0, f0, k0, res0, 0.9 / k0 + 0.6)
                    if sh < 0.0:
                        sh = _shadow(p, sm1, c1, r1, u1, f1, k1, res1, 2.2 / k1 + 3.0)
                    if sh < 0.0:
                        sh = 1.0
            I = wrap * wrap * 1.15 - 0.10
            I = I * (1.0 - ss * (1.0 - sh) * 0.85)
            I = min(max(I, 0.0), 1.0)
            # soft 3-band painterly quantisation
            qb = I * 3.0
            qi = np.floor(qb)
            fr = qb - qi
            st = qi + min(max((fr - 0.35) / 0.3, 0.0), 1.0)
            qI = 0.45 * I + 0.55 * (st / 3.0)
            qI = qI * mt[m, 10] + (I * I * (3.0 - 2.0 * I) * 0.55 + I * 0.45) * (1.0 - mt[m, 10])
            hy = 0.5 + 0.5 * ny
            ar = ambbot[0] * (1 - hy) + ambtop[0] * hy
            ag = ambbot[1] * (1 - hy) + ambtop[1] * hy
            ab = ambbot[2] * (1 - hy) + ambtop[2] * hy
            if env:
                if mt[m, 9] > 0.5:
                    ar *= 1.0; ag *= 0.97; ab *= 1.02
                else:
                    ar *= 0.62; ag *= 0.55; ab *= 0.70
            ge = 0.5 + 0.5 * (nx * rimdir[0] + ny * rimdir[1] + nz * rimdir[2])
            ndv = nx * vx + ny * vy + nz * vz
            rim = (1.0 - min(max(ndv, 0.0), 1.0)) ** 2.6 * mt[m, 2] * (0.35 + 0.65 * ge)
            hxx, hyy, hzz = kx_ + vx, ky_ + vy, kz_ + vz
            hl = np.sqrt(hxx * hxx + hyy * hyy + hzz * hzz) + 1e-9
            ndh = max((nx * hxx + ny * hyy + nz * hzz) / hl, 0.0)
            jit = 1.0 + (_hash(i * 7 + 3) - 0.5) * mt[m, 4] * 2.0
            if m == 3:                                         # EYE
                if mt[m, 11] > 0.5:
                    er, eg, eb = _eye2(uu, vv)
                else:
                    er, eg, eb = _eye(uu, vv, ex[i], eye_ramp)
                lr = 0.55 + 0.45 * qI
                if mt[m, 11] > 0.5:
                    lr = 0.85 + 0.25 * qI
                col[0], col[1], col[2] = er * lr, eg * lr, eb * lr
                h2x, h2y, h2z = -key[0] * 0.5 + vx, -key[1] * 0.2 + vy, -key[2] * 0.5 + vz
                h2l = np.sqrt(h2x * h2x + h2y * h2y + h2z * h2z) + 1e-9
                nd2 = max((nx * h2x + ny * h2y + nz * h2z) / h2l, 0.0)
                spec = min(max((ndh - 0.972) / 0.016, 0.0), 1.0) * 2.6 + min(max((nd2 - 0.985) / 0.01, 0.0), 1.0) * 1.3
                col[0] += spec; col[1] += spec * 0.97; col[2] += spec
            elif m == 10:                                      # NEON: unlit
                col[0] *= em[i]; col[1] *= em[i]; col[2] *= em[i]
            else:
                lr = ar * (1 - qI) + kc0 * qI
                lg = ag * (1 - qI) + kc1 * qI
                lb = ab * (1 - qI) + kc2 * qI
                col[0] *= lr * jit; col[1] *= lg * jit; col[2] *= lb * jit
                sp = ndh ** 24.0 * mt[m, 1] * (0.3 + 0.7 * sh)
                col[0] += rimcol[0] * rim + sp * 0.9 + (em[i] * C[i, 0, 0] if em[i] > 0 else 0.0)
                col[1] += rimcol[1] * rim + sp * 0.75 + (em[i] * C[i, 0, 1] if em[i] > 0 else 0.0)
                col[2] += rimcol[2] * rim + sp * 0.9 + (em[i] * C[i, 0, 2] if em[i] > 0 else 0.0)
            if m == 8 and mt[m, 8] > 0.5:                       # ASPHALT: wet look, grazing angles reflect the sky
                fr_ = (1.0 - min(max(ndv, 0.0), 1.0)) ** 3.0
                col[0] = col[0] * (1 - 0.65 * fr_) + hazeLUT[8, 0] * 0.85 * fr_
                col[1] = col[1] * (1 - 0.65 * fr_) + hazeLUT[8, 1] * 0.85 * fr_
                col[2] = col[2] * (1 - 0.65 * fr_) + hazeLUT[8, 2] * 0.85 * fr_
            ag_ = mt[m, 3]
            av = ao[y, x]
            av = 1.0 - ag_ * (1.0 - av)
            col[0] *= av; col[1] *= av; col[2] *= av
            # ---- atmospheric perspective (poster ramp by depth) + height fog
            fg = 1.0 - np.exp(-max(depth[y, x] - fog_ref, 0.0) * hazeK)
            fg = min(fg + 0.35 * np.exp(-max(p[1], 0.0) * hazeH) * fg, 0.95)
            hi = min(int(fg * (hazeLUT.shape[0] - 1)), hazeLUT.shape[0] - 1)
            col[0] = col[0] * (1 - fg) + hazeLUT[hi, 0] * fg
            col[1] = col[1] * (1 - fg) + hazeLUT[hi, 1] * fg
            col[2] = col[2] * (1 - fg) + hazeLUT[hi, 2] * fg
            out[y, x, 0] = col[0]; out[y, x, 1] = col[1]; out[y, x, 2] = col[2]


# ----------------------------------------------------------------------------- scene parameters
class Light:
    def __init__(self, key=(-0.45, 0.62, 0.65), keycol=(1.32, 1.06, 0.96), ambtop=None, ambbot=None, rimdir=(0.8, 0.25, -0.5), rimcol=(1.0, 0.36, 0.60),
                 haze_k=0.00018, haze_h=0.002, fog_ref=300.0, sun=(-0.14, 0.36, 0.92), suncol=(1.75, 1.12, 0.92), style=None):
        self.style = style
        if style == "albion":
            from ..palette_albion import pastelize
            keycol = (1.04, 0.98, 0.92) if keycol == (1.32, 1.06, 0.96) else keycol
            rimcol = (0.95, 0.60, 0.78) if rimcol == (1.0, 0.36, 0.60) else rimcol
            suncol = (1.08, 0.98, 0.90) if suncol == (1.75, 1.12, 0.92) else suncol
            ambtop = (pastelize(PAL.air(0.80)) * 1.08 + 0.03) if ambtop is None else ambtop
            ambbot = (pastelize(PAL.deep(0.50)) * 0.95 + 0.03) if ambbot is None else ambbot
        if style == "albion2":
            keycol = (1.28, 1.06, 0.90) if keycol == (1.32, 1.06, 0.96) else keycol
            rimcol = (0.30, 0.22, 0.45) if rimcol == (1.0, 0.36, 0.60) else rimcol
            suncol = (1.10, 0.97, 0.86) if suncol == (1.75, 1.12, 0.92) else suncol
            ambtop = np.array([0.17, 0.13, 0.26], np.float32) if ambtop is None else ambtop
            ambbot = np.array([0.08, 0.05, 0.13], np.float32) if ambbot is None else ambbot
        k = np.asarray(key, np.float64); self.key = (k / np.linalg.norm(k)).astype(np.float32)
        self.keycol = np.asarray(keycol, np.float32)
        self.ambtop = (PAL.air(0.80) * 1.45 + 0.05).astype(np.float32) if ambtop is None else np.asarray(ambtop, np.float32)
        self.ambbot = (PAL.deep(0.50) * 1.15 + 0.04).astype(np.float32) if ambbot is None else np.asarray(ambbot, np.float32)
        r = np.asarray(rimdir, np.float64); self.rimdir = (r / np.linalg.norm(r)).astype(np.float32)
        self.rimcol = np.asarray(rimcol, np.float32)
        self.haze_k, self.haze_h, self.fog_ref = haze_k, haze_h, fog_ref
        sv = np.asarray(sun, np.float64); self.sun = (sv / np.linalg.norm(sv)).astype(np.float32)
        self.suncol = np.asarray(suncol, np.float32)

    @staticmethod
    def for_cam(cam, key=(-0.50, 0.55, 0.72), rim=(0.85, 0.25, -0.55), **kw):
        """Studio-style rig that follows the camera: key from upper-left-front, rim from behind-right (key/rim given as (right, up, toward-camera))."""
        kv = key[0] * cam.r + key[1] * cam.u - key[2] * cam.f
        rv = rim[0] * cam.r + rim[1] * cam.u - rim[2] * cam.f
        return Light(key=kv, rimdir=rv, **kw)


def haze_lut(n=64, pastel=False):
    t = np.linspace(0, 1, n, dtype=np.float32)
    h = PAL.air(0.52 + 0.45 * t).astype(np.float32)
    if pastel:
        from ..palette_albion import pastelize
        h = pastelize(h, 1.0, l_shift=0.10)
    return h


def eye_ramp(n=16, pastel=False):
    """Aurora iris colours from the poster path with an orange accent: periwinkle -> violet -> hot pink -> orange spark."""
    stops = [(0.0, PAL.hex2rgb("#4C46BE")), (0.25, PAL.hex2rgb("#7A79D7")), (0.5, PAL.hex2rgb("#B279B6")), (0.75, PAL.hex2rgb("#E65694")), (1.0, PAL.hex2rgb(PAL.ACCENT_ORANGE))]
    from ..strands import ramp
    r = ramp(stops, np.linspace(0, 1, n)).astype(np.float32)
    if pastel:
        from ..palette_albion import pastelize
        r = pastelize(r, 0.55, l_shift=0.06)
    return r


def shade(vb: VisBuf, cam: Cam, light: Light, shadows=None, ao_radius=14.0, ao_strength=1.1, with_ao=True) -> tuple:
    """Returns (rgb linear float32 HxWx3, alpha HxW). `shadows` = up to three (LightCam, depth): cat near, cat wide (studio key) and the world-sun city map."""
    S = vb.soup
    H, W = vb.tid.shape
    Nf = face_normals(S["P"])
    ao = ssao(vb.depth, cam.fpx, ao_radius, ao_strength, 12) if with_ao else np.ones((H, W), np.float32)
    dummy_lc = LightCam(light.key, (0, 0, 0), 100, 8)
    dummy = np.full((8, 8), np.inf, np.float32)
    sh = list(shadows or [])
    while len(sh) < 3:
        sh.append((dummy_lc, dummy))
    (l0, d0), (l1, d1), (l2, d2) = sh[0], sh[1], sh[2]
    f32 = lambda a: np.asarray(a, np.float32)
    out = np.zeros((H, W, 3), np.float32); alpha = np.zeros((H, W), np.float32)
    pastel = light.style in ("albion", "albion2")
    mt = mat_table(light.style)
    _shade(vb.tid, vb.b1, vb.b2, vb.depth, S["P"], S["C"], S["N"], S["UV"], S["mat"], S["gid"], S["em"], S["ex"], Nf, f32(cam.pos), f32(light.key),
           light.keycol, light.ambtop, light.ambbot, light.rimdir, light.rimcol, haze_lut(pastel=pastel), np.float32(light.haze_k), np.float32(light.haze_h), ao, mt,
           d0, f32(l0.c), f32(l0.r), f32(l0.u), f32(l0.f), np.float32(l0.k), np.float32(l0.res), d1, f32(l1.c), f32(l1.r), f32(l1.u), f32(l1.f),
           np.float32(l1.k), np.float32(l1.res), light.sun, light.suncol, d2, f32(l2.c), f32(l2.r), f32(l2.u), f32(l2.f), np.float32(l2.k), np.float32(l2.res),
           eye_ramp(pastel=pastel), np.float32(light.fog_ref), out, alpha)
    return out, alpha


# ----------------------------------------------------------------------------- sky / post
def sky(cam: Cam, sun_az=0.0, seed=1, pastel=False) -> np.ndarray:
    """Poster gradient mapped on the view elevation (hot pink zenith -> orchid horizon -> periwinkle below) with painterly cloud streaks and a faint orange glow."""
    H, W = cam.h, cam.w
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    dx = (xs - cam.cx) / cam.fpx; dy = -(ys - cam.cy) / cam.fpx
    d = cam.f[None, None] + dx[..., None] * cam.r[None, None] + dy[..., None] * cam.u[None, None]
    d /= np.linalg.norm(d, axis=-1, keepdims=True)
    el = np.arcsin(np.clip(d[..., 1], -1, 1))
    az = np.arctan2(d[..., 0], d[..., 2])
    t = np.clip(0.60 - el * 1.25, 0, 1)
    rng = np.random.default_rng(seed)
    n = cv2.GaussianBlur(rng.random((64, 128)).astype(np.float32), (0, 0), 2.0)
    n = (n - n.min()) / (np.ptp(n) + 1e-6)
    cl = cv2.resize(n, (W, H), interpolation=cv2.INTER_CUBIC)
    shift = np.clip(0.05 * (cl - 0.5) * 2 * np.exp(-np.abs(el) * 2.2), -0.06, 0.06)
    rgb = PAL.air(np.clip(t + shift, 0, 1))
    glow = np.exp(-((el + 0.02) / 0.10) ** 2) * np.exp(-((az - sun_az) / 0.9) ** 2)
    rgb = rgb + glow[..., None] * PAL.lin(PAL.ACCENT_ORANGE) * (0.06 if pastel else 0.18)
    if pastel:
        from ..palette_albion import pastelize
        rgb = pastelize(rgb, 1.0, l_shift=0.10)
    return rgb.astype(np.float32)


def box_downsample(img, W, H):
    return cv2.resize(img, (W, H), interpolation=cv2.INTER_AREA)


def dof(rgb, depth, focus, strength=1.0, max_px=14.0, near_k=1.0, tol=0.2):
    """Layered gather blur: circle of confusion from depth; layers blurred with growing sigma and blended by CoC."""
    z = np.where(np.isfinite(depth), depth, 1e6).astype(np.float32)
    dz = np.maximum(np.abs(z - focus) - tol * focus, 0)
    coc = np.clip(strength * dz / np.maximum(z, 1.0) * max_px * 6.0, 0, max_px)
    coc = np.where(z < focus, coc * near_k, coc)
    levels = [0.0, 1.5, 3.5, 7.0, 12.0]
    stack = [rgb] + [cv2.GaussianBlur(rgb, (0, 0), s) for s in levels[1:]]
    cc = np.clip(coc / (max_px / (len(levels) - 1)), 0, len(levels) - 1.001)
    i = cc.astype(int); f = (cc - i)[..., None]
    out = np.zeros_like(rgb)
    for k in range(len(levels)):
        wk = np.where(i == k, 1 - f[..., 0], 0) + np.where(i == k - 1, f[..., 0], 0)
        out += stack[k] * wk[..., None]
    return out


def bloom(rgb, thr=0.9, amount=0.35, sigma=18.0):
    lum = rgb.max(-1, keepdims=True)
    b = np.clip(rgb - thr, 0, None) * (lum > thr)
    b = cv2.GaussianBlur(b, (0, 0), sigma) + cv2.GaussianBlur(b, (0, 0), sigma * 0.35) * 0.5
    return rgb + amount * b


def to_srgb8(rgb):
    from ..strands import lin_to_srgb
    x = lin_to_srgb(np.clip(rgb, 0, 1.6) / (1 + 0.12 * np.clip(rgb - 1.0, 0, None)))
    return (np.clip(x, 0, 1) * 255 + 0.5).astype(np.uint8)
