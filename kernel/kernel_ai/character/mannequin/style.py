"""Estilizadores del maniquí: del render 3D (albedo, luz, partes) a pixel art con paleta limitada, a cel, o a pintura por pinceladas con etapas.

Los tres trabajan sobre el MODELO que dibuja el maniquí (nunca sobre la imagen del usuario): el estilo viene de la cápsula (paleta, rampas, trazo)."""
from __future__ import annotations

import math

import re

import numpy as np
from scipy import ndimage as ndi

from ...artistic import npr, pixelart as PX
from ...vision import color
from ...vision.imageio import area_resize

F = np.float32
FEATURE_ROLES = ("eye", "brow", "lip", "glow", "white", "buckle", "trim", "flash")


_GUN_METAL = re.compile(r"g\d+b$")


def feature_roles(roles) -> list:
    """Roles chicos que no pueden perderse al elegir los colores base del pixel art: rasgos de la cara, hebillas y la parte metálica de lo que lleva en la mano."""
    return [r for r in roles if r in FEATURE_ROLES or _GUN_METAL.match(r)]


# Centro (en luz cruda) de cada escalón de la rampa. El color de la ficha cae en el escalón «base» (penúltimo; luz ≈ 1.0), la sombra va por debajo y SOLO lo más
# iluminado llega al escalón claro: así una ropa oscura sigue siendo oscura (antes se reescalaba por cuadro y todo salía lavado y parpadeaba).
_CENTERS = {2: (0.80, 1.15), 3: (0.58, 0.97, 1.22), 4: (0.50, 0.76, 1.00, 1.22), 5: (0.45, 0.62, 0.80, 1.00, 1.22)}


def band_centers(n: int) -> np.ndarray:
    n = int(n)
    if n in _CENTERS:
        return np.asarray(_CENTERS[n], F)
    return np.concatenate([np.linspace(0.45, 0.80, max(0, n - 2)), [1.00, 1.22]]).astype(F)[-n:] if n > 2 else np.asarray(_CENTERS[2], F)


FAR_DARKEN = 0.74           # el brazo o la pierna del lado de atrás se pinta en el tono de sombra: así se lee qué miembro es cuál cuando se cruzan
FAR_MIN_GAP = 0.04          # solo si de verdad están a distinta profundidad (de frente no se oscurece ninguno)


def far_limb_cells(r: dict, gh: int, gw: int, k: int) -> np.ndarray:
    """Celdas (gh×gw) que pertenecen al brazo o a la pierna que queda detrás en esta vista (menor profundidad media). Nada se oscurece si los dos lados están a la par."""
    pm = r["part"][:gh * k, :gw * k]
    dep = r["depth"][:gh * k, :gw * k]
    msk = r["mask"][:gh * k, :gw * k] > 0.5
    names = list(r["parts"])
    gid = np.array([group_of(n) for n in names] + [""], dtype=object)[np.where(pm < 0, len(names), pm)]
    far = np.zeros(msk.shape, bool)
    for a, b in (("arml", "armr"), ("legl", "legr")):
        ma, mb = msk & (gid == a), msk & (gid == b)
        if ma.sum() < 6 or mb.sum() < 6:
            continue
        da, db = float(dep[ma].mean()), float(dep[mb].mean())
        if abs(da - db) > FAR_MIN_GAP:
            far |= ma if da < db else mb
    return far.reshape(gh, k, gw, k).mean((1, 3)) > 0.5


def group_of(part: str) -> str:
    p = part
    if p[-2:] in ("_l", "_r"):
        base, side = p[:-2], p[-2:]
        if base in ("arm", "hand", "sleeve", "cuff", "glove", "gauntlet", "pauldron"):
            return "arm" + side
        return "leg" + side
    if p in ("skull", "nose", "ears", "jaw", "head", "lens", "lens_rim", "goggles", "glasses", "mask", "filter"):
        return "head"
    if p in ("hair", "hair_hi"):
        return "hair"
    if p in ("hat", "brim", "hat_band", "visor"):
        return "hat"
    if p in ("top", "torso", "collar", "button", "seam", "hips", "skirt", "belt", "buckle", "neck", "pad", "badge", "scarf", "necklace", "pendant", "cape", "bandolier", "ammo"):
        return "torso"
    return "gear:" + p


def _mode_cells(ids, k, n):
    H, W = ids.shape
    g = ids.reshape(H // k, k, W // k, k).transpose(0, 2, 1, 3).reshape(H // k, W // k, k * k)
    counts = np.stack([(g == i).sum(-1) for i in range(n)], -1).astype(F)
    return counts


def pixelize_render(r: dict, cap=None, grid_h: int = 120, *, ssaa: int | None = None, spec_over: dict | None = None, ramps=None, palette_strength=0.7,
                    inner_lines=True, depth_cue=True) -> PX.PixelArt:
    """`r` = salida de `mannequin.render` hecha a (grid_h·ssaa) píxeles de alto. Devuelve un PixelArt (índices + paleta)."""
    H, W = r["mask"].shape
    k = int(ssaa or max(1, round(H / grid_h)))
    gh, gw = H // k, W // k
    spec = PX.spec_from_capsule(cap, grid=max(gh, gw), **(spec_over or {})) if cap is not None else PX.PixelSpec(grid=max(gh, gw), **(spec_over or {}))
    log = []
    m = r["mask"][:gh * k, :gw * k] > 0.5
    albedo = r["albedo"][:gh * k, :gw * k]
    if cap is not None and getattr(cap, "palette", None) and palette_strength > 0:
        albedo = npr.map_palette(albedo, m.astype(F), cap, strength=palette_strength, transfer=0.6)
        log.append({"step": "map_palette", "from": "cápsula", "strength": palette_strength, "n_palette": len(cap.palette)})
    roles = r["roles"]
    if ramps is None:
        feat = np.zeros(m.shape, F)
        rl = r["role"][:gh * k, :gw * k]
        for nm in feature_roles(roles):                               # los rasgos chicos pesan más para no perderse al elegir los colores base
            feat[m & (rl == roles.index(nm))] = 1.0
        bases = PX.dominant_bases(albedo, m.astype(F), PX.n_bases_for(spec), boost=1.0 + 25.0 * feat)
        ramps = PX.ramps_from_bases(bases, spec)
        log.append({"step": "build_ramps", "from": "colores de la ficha (cada rol = una rampa)", "bases": int(len(ramps.bases)), "ramp_len": spec.ramp_len,
                    "hue_shift_deg": spec.hue_shift, "colors": int(len(ramps.bases) * spec.ramp_len)})
    else:
        log.append({"step": "reuse_ramps", "bases": int(len(ramps.bases))})
    nb, n = ramps.ramps.shape[:2]
    lab = color.rgb_to_oklab(albedo)
    lab_b = color.rgb_to_oklab(ramps.bases)
    d = ((lab[:, :, None, :] - lab_b[None, None]) ** 2 * np.array([0.35, 1.0, 1.0], F)).sum(-1)
    base_id = d.argmin(-1).astype(np.int32)
    base_id[~m] = nb
    counts = _mode_cells(base_id, k, nb + 1)
    prio = np.ones(nb + 1, F)
    rolemap = r["role"][:gh * k, :gw * k]
    for nm in feature_roles(roles):                                  # los rasgos chicos (ojos, boca, hebilla, metal del arma) ganan aunque ocupen menos de la mitad de la celda
        if (m & (rolemap == roles.index(nm))).any():
            prio[int(base_id[m & (rolemap == roles.index(nm))].min() if False else np.bincount(base_id[m & (rolemap == roles.index(nm))]).argmax())] = 2.6
    for nm_col in ("eye_iris", "pupil"):
        pass
    bid = (counts * prio).argmax(-1)
    bid = np.where(bid >= nb, 0, bid)
    cover = m.reshape(gh, k, gw, k).mean((1, 3))
    fg = cover > 0.5
    lt = r["light"][:gh * k, :gw * k] + 0.8 * r["spec"][:gh * k, :gw * k]       # el brillo del metal (cañón, hebilla, ojos) llega al tono más claro de su rampa
    wsum = np.maximum(m.reshape(gh, k, gw, k).sum((1, 3)), 1)
    light_cell = (lt * m).reshape(gh, k, gw, k).sum((1, 3)) / wsum              # luz cruda: 1.0 = el color de la ficha tal cual; no se reescala por cuadro (no parpadea)
    if depth_cue:
        far = far_limb_cells(r, gh, gw, k)
        light_cell = np.where(far, light_cell * FAR_DARKEN, light_cell)
        log.append({"step": "depth_cue", "cells": int(far.sum()), "what": "el brazo y la pierna que quedan detrás, un tono más oscuros"})
    pos = np.interp(light_cell, band_centers(n), np.arange(n, dtype=F))         # coordenada continua en «escalones de la rampa»
    lvl = np.floor(pos + 0.5)
    if spec.dither > 0:
        frac = pos - np.floor(pos)
        zone = 0.5 * spec.dither
        t = PX._bayer(gh, gw)
        up = (frac > (0.5 - zone)) & (frac < (0.5 + zone)) & (t < (frac - (0.5 - zone)) / max(1e-6, 2 * zone))
        lvl = np.where((frac > (0.5 - zone)) & (frac < (0.5 + zone)), np.floor(pos) + up.astype(F), lvl)
        log.append({"step": "dither", "amount": spec.dither, "pattern": "Bayer 4x4 en bordes de banda"})
    lvl = np.clip(lvl, 0, n - 1).astype(np.int32)
    pal = [ramps.ramps.reshape(-1, 3)]
    ink_off = None
    if spec.outline != "none":
        pal.append(ramps.ink if spec.outline_colored else ramps.ink_default[None])
        ink_off = nb * n
    palette = np.concatenate(pal).astype(F)
    idx = np.where(fg, bid * n + lvl, -1).astype(np.int16)
    kind = np.where(fg, 1, 0).astype(np.int8)
    part_names = r["parts"]
    gid_of_part = {nm: i for i, nm in enumerate(sorted({group_of(p) for p in part_names}))}
    part_to_gid = np.array([gid_of_part[group_of(p)] for p in part_names] + [-1], np.int16)
    pm = r["part"][:gh * k, :gw * k]
    gcounts = _mode_cells(np.where(pm < 0, len(part_names), pm), k, len(part_names) + 1)
    pid_cell = np.where(fg, gcounts.argmax(-1), len(part_names)).astype(np.int16)
    part = np.where(fg, part_to_gid[np.clip(pid_cell, 0, len(part_names))], -1).astype(np.int16)
    log.append({"step": "shade_bands", "bands": int(n), "grid": [gw, gh], "foreground_px": int(fg.sum())})
    if inner_lines and spec.inner_lines is not False:
        zc = r["depth"][:gh * k, :gw * k]
        zc = np.where(m, zc, -9.0)
        zcell = zc.reshape(gh, k, gw, k).max((1, 3))
        idx, kind, nline = _inner_lines(idx, kind, part, zcell, ink_off, spec, bid)
        log.append({"step": "inner_lines", "pixels": nline})
    if spec.cleanup:
        idx, nfix = PX._remove_orphans(idx)
        log.append({"step": "remove_orphans", "pixels": int(nfix)})
    if spec.outline != "none":
        idx, kind, part, no = PX._outline(idx, kind, part, bid, ramps, ink_off, spec)
        log.append({"step": "outline", "mode": spec.outline, "colored": spec.outline_colored, "pixels": int(no)})
    art = PX.PixelArt(idx, palette, spec, log, ramps, part, kind)
    art.log.append({"step": "done", "colors_used": art.used_colors(), "palette_size": int(len(palette)), "size": list(art.size)})
    return art


def _inner_lines(idx, kind, grp, depth, ink_off, spec, bid):
    """Línea de 1 px entre grupos distintos, sobre el píxel del grupo que queda detrás (menor profundidad)."""
    H, W = idx.shape
    out, kk, cnt = idx.copy(), kind.copy(), 0
    for dy, dx in ((0, 1), (1, 0)):
        a = (slice(0, H - dy), slice(0, W - dx))
        b = (slice(dy, H), slice(dx, W))
        diff = (idx[a] >= 0) & (idx[b] >= 0) & (grp[a] != grp[b]) & (grp[a] >= 0) & (grp[b] >= 0) & (np.abs(depth[a] - depth[b]) > 0.012)
        for sel, sl in ((diff & (depth[a] < depth[b]), a), (diff & (depth[a] > depth[b]), b)):
            ys, xs = np.nonzero(sel)
            ys, xs = ys + sl[0].start, xs + sl[1].start
            ok = kk[ys, xs] == 1
            ys, xs = ys[ok], xs[ok]
            if ink_off is not None and len(ys):
                out[ys, xs] = (ink_off + (bid[ys, xs] if spec.outline_colored else 0)).astype(np.int16)
                kk[ys, xs] = 3
                cnt += len(ys)
    return out, kk, cnt


def art_rgba(art: PX.PixelArt, scale=1, bg=None):
    return art.rgba(scale, bg)


def sprite_row(frames, gap=2, scale=1, bg=(0.0, 0.0, 0.0), baseline=True):
    """Pone varios PixelArt en una fila alineados por los pies (borde inferior)."""
    rgbs = [f.rgba(1) for f in frames]
    h = max(a.shape[0] for _, a in rgbs)
    w = sum(a.shape[1] for _, a in rgbs) + gap * (len(rgbs) + 1)
    out = np.zeros((h + 2 * gap, w, 3), F)
    out[:] = np.asarray(bg, F)
    x = gap
    for rgb, a in rgbs:
        fh, fw = a.shape
        y0 = gap + h - fh
        reg = out[y0:y0 + fh, x:x + fw]
        out[y0:y0 + fh, x:x + fw] = np.where(a[..., None] > 0, rgb, reg)
        x += fw + gap
    if scale > 1:
        out = np.repeat(np.repeat(out, scale, 0), scale, 1)
    return out
