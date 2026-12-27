"""Agente de pixel art: construye sprites y escenas en rejilla con paleta limitada, rampas con cambio de tono, sombreado por bandas
(con tramado ordenado opcional), contorno selectivo y limpieza de píxeles huérfanos. Todo es procedural y determinista; cada paso
queda en un registro de operaciones (`PixelArt.log`) para poder explicar qué se hizo. No usa ningún modelo generativo de imágenes.

Entrada típica: una `Scene` (render/sdf.py) + una `StyleCapsule` de modo «pixel». Salida: `PixelArt` (índices + paleta)."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from scipy import ndimage as ndi

from ..core.rng import rng
from ..render import sdf
from ..vision import color, palette as PAL
from ..vision.imageio import area_resize
from . import npr
from .capsule import StyleCapsule

BAYER4 = (np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], np.float32) + 0.5) / 16.0
COOL_HUE, WARM_HUE = 265.0, 85.0           # convención de pixel art: sombras hacia el frío, luces hacia el cálido


@dataclass
class PixelSpec:
    grid: int = 64                 # lado mayor de la rejilla (píxeles de pixel art)
    n_colors: int = 24             # tope de colores de la paleta (incluye contorno)
    ramp_len: int = 4              # tonos por rampa (sombra profunda → luz)
    dither: float = 0.0            # 0 = bandas planas; 1 = tramado ordenado ancho en los bordes de banda
    outline: str = "outer"         # none | outer (agrega 1 px por fuera) | inner (come 1 px de la silueta)
    outline_colored: bool = True   # contorno con el tono de la rampa vecina (selectivo) en vez de un negro único
    outline_color: str = "#1d1a24"
    hue_shift: float = 14.0        # grados máximos de cambio de tono entre sombra y luz
    inner_lines: bool = False      # separar partes de distinto grupo con una línea oscura de 1 px
    cleanup: bool = True
    ssaa: int = 6                  # supermuestreo del render base antes de reducir a la rejilla
    seed: int = 0

    def to_dict(self):
        return dict(self.__dict__)


def spec_from_capsule(cap: StyleCapsule, grid=None, **over) -> PixelSpec:
    """Traduce lo medido en la cápsula a parámetros del agente (se pueden pisar con `over`)."""
    px, ln, tone = cap.pixel or {}, cap.line or {}, cap.tone or {}
    sp = PixelSpec()
    if px.get("n_colors"):
        sp.n_colors = int(np.clip(px["n_colors"], 8, 64))
    if px.get("dithering") is not None:
        sp.dither = float(np.clip(px["dithering"] * 25.0, 0.0, 1.0))
    sp.outline = "outer" if ln.get("outlined", True) else "none"
    sp.outline_colored = bool(ln.get("colored", True))
    if ln.get("color"):
        sp.outline_color = ln["color"]
    shift = abs(float(tone.get("shadow_hue_shift_deg") or 0.0))
    sp.hue_shift = float(np.clip(max(shift, 8.0), 8.0, 30.0))
    if tone.get("bands"):
        sp.ramp_len = int(np.clip(tone["bands"], 3, 5))
    if grid:
        sp.grid = int(grid)
    for k, v in over.items():
        setattr(sp, k, v)
    return sp


# ------------------------------------------------------------------------------------------ rampas
def make_ramp(rgb, n, hue_shift=14.0):
    """Rampa de `n` tonos (oscuro → claro) alrededor del color `rgb`; el color base queda en el penúltimo escalón (n ≥ 3).
    Las sombras viran hacia el frío y las luces hacia el cálido (como en la práctica del pixel art), sin salir de gamut."""
    lab = color.rgb_to_oklab(np.asarray(rgb, np.float32))
    L0, C0, h0 = [float(v) for v in color.to_oklch(lab)]
    base_i = n - 2 if n >= 3 else n - 1
    step = 0.115 if n >= 4 else 0.14
    out = []
    for k in range(n):
        d = k - base_i
        L = float(np.clip(L0 + d * step * (1.0 if d >= 0 else 1.0), 0.10, 0.97))
        if d < 0:                                    # sombra: hacia el frío, algo menos saturada
            t = -d / max(1, base_i)
            tgt, amt = COOL_HUE, hue_shift * t
            C = C0 * (1.0 - 0.10 * t)
        elif d > 0:                                  # luz: hacia el cálido, menos saturada al acercarse al blanco
            t = d / max(1, n - 1 - base_i)
            tgt, amt = WARM_HUE, hue_shift * 0.5 * t
            C = C0 * (1.0 - 0.28 * t)
        else:
            tgt, amt, C = h0, 0.0, C0
        dh = ((tgt - h0 + 180.0) % 360.0) - 180.0
        h = h0 + float(np.clip(dh, -amt, amt))
        out.append(_in_gamut(L, C, h))
    return np.stack(out).astype(np.float32)


def _in_gamut(L, C, h):
    for _ in range(14):
        lab = color.from_oklch(np.array([L, C, h], np.float32))
        if color.in_gamut(lab, 1e-3):
            break
        C *= 0.9
    return color.oklab_to_rgb(color.from_oklch(np.array([L, C, h], np.float32)))


@dataclass
class RampSet:
    bases: np.ndarray               # (B,3) color base de cada rampa (sRGB)
    ramps: np.ndarray               # (B,n,3)
    ink: np.ndarray                 # (B,3) color de contorno derivado de cada rampa
    ink_default: np.ndarray         # (3,)

    def colors(self):
        return self.ramps.reshape(-1, 3)


def build_ramps(albedo_rgb, mask, spec: PixelSpec, weights=None, force=None) -> RampSet:
    """Agrupa los colores del sujeto en pocas bases (k-means en OKLab) y arma una rampa por base.
    `force`: colores que SIEMPRE tienen rampa propia (ojos, labios, insignias: ocupan pocos píxeles y el k-means los fusionaría con otros)."""
    m = mask > 0.5
    px = albedo_rgb[m]
    if len(px) == 0:
        px = np.array([[0.5, 0.5, 0.5]], np.float32)
    if spec.outline == "none":
        n_base = spec.n_colors // spec.ramp_len
    elif spec.outline_colored:                       # cada base cuesta su rampa + una tinta propia
        n_base = spec.n_colors // (spec.ramp_len + 1)
    else:
        n_base = (spec.n_colors - 1) // spec.ramp_len
    n_base = int(np.clip(n_base - (len(force) if force is not None else 0), 2, 14))
    lab = color.rgb_to_oklab(px.astype(np.float32))
    if len(lab) > 30000:
        lab = lab[rng(spec.seed, "pxs").choice(len(lab), 30000, replace=False)]
    cent, lbl, _ = PAL.kmeans(lab, min(n_base * 2, len(lab)), seed=spec.seed)         # sobre-segmenta y fusiona colores casi iguales
    wts = np.bincount(lbl, minlength=len(cent)).astype(np.float32)
    keep = []
    for i in np.argsort(-wts):
        if wts[i] / wts.sum() < 0.004:
            continue
        for k in keep:
            if color.delta_e(cent[i], cent[k[0]]) < 6.0:
                k[1] += wts[i]
                break
        else:
            keep.append([i, float(wts[i])])
    keep = sorted(keep, key=lambda t: -t[1])[:n_base] or [[int(np.argmax(wts)), 1.0]]
    bases = color.oklab_to_rgb(cent[[k[0] for k in keep]]).astype(np.float32)
    if force is not None:
        for c in force:
            c = np.asarray(c, np.float32)
            if not len(bases) or min(color.delta_e(color.rgb_to_oklab(c), color.rgb_to_oklab(b)) for b in bases) >= 5.0:
                bases = np.concatenate([bases, c[None]]).astype(np.float32)
    return ramps_from_bases(bases, spec)


def ramps_from_bases(bases, spec: PixelSpec) -> RampSet:
    """Una rampa (oscuro → claro, con corrimiento de matiz) por cada color base, más su tinta de contorno."""
    bases = np.asarray(bases, np.float32)
    ramps = np.stack([make_ramp(b, spec.ramp_len, spec.hue_shift) for b in bases])
    ink = np.stack([_in_gamut(max(0.08, float(color.rgb_to_oklab(r[0])[0]) - 0.14), float(color.to_oklch(color.rgb_to_oklab(r[0]))[1]) * 0.9,
                              float(color.to_oklch(color.rgb_to_oklab(r[0]))[2])) for r in ramps])
    return RampSet(bases, ramps, ink.astype(np.float32), np.asarray(color.hex_to_rgb(spec.outline_color), np.float32))


def n_bases_for(spec: PixelSpec) -> int:
    if spec.outline == "none":
        return max(2, spec.n_colors // spec.ramp_len)
    if spec.outline_colored:
        return max(2, spec.n_colors // (spec.ramp_len + 1))
    return max(2, (spec.n_colors - 1) // spec.ramp_len)


def dominant_bases(albedo_rgb, mask, n_base: int, tau: float = 2.0, boost=None) -> np.ndarray:
    """Colores base de un sujeto de colores PLANOS (como el albedo del maniquí): los colores exactos, unidos de a pares con el criterio de Ward (se unen
    primero los más parecidos y de menos superficie) hasta quedar `n_base`. `boost` (HxW, ≥ 1) da más peso a ciertos píxeles: así los rasgos chicos
    (ojos, boca, hebilla) no se pierden y un color grande como el pelo no se funde con la piel mientras haya lugar."""
    m = np.asarray(mask) > 0.5
    px = albedo_rgb[m]
    if len(px) == 0:
        return np.array([[0.5, 0.5, 0.5]], np.float32)
    q = np.clip(px * 255 + 0.5, 0, 255).astype(np.int32)
    key = (q[:, 0] << 16) | (q[:, 1] << 8) | q[:, 2]
    u, inv = np.unique(key, return_inverse=True)
    wsum = np.bincount(inv, weights=(np.asarray(boost)[m].astype(np.float64) if boost is not None else None), minlength=len(u))
    order = np.argsort(-wsum)[:500]
    cols = np.stack([(u[order] >> 16) & 255, (u[order] >> 8) & 255, u[order] & 255], 1).astype(np.float32) / 255
    lab = color.rgb_to_oklab(cols).astype(np.float64)
    w = wsum[order].astype(np.float64)
    n = len(cols)
    alive = np.ones(n, bool)
    rep = cols.copy()
    D = np.full((n, n), np.inf)

    def cost(i):
        d2 = (100.0 * np.linalg.norm(lab - lab[i], axis=-1)) ** 2
        c = d2 * (w * w[i]) / (w + w[i])
        c[~alive] = np.inf
        c[i] = np.inf
        return c

    for i in range(n):
        D[i, :] = cost(i)
    while alive.sum() > n_base and alive.sum() > 1:
        k = int(np.argmin(D))
        i, j = divmod(k, n)
        if not np.isfinite(D[i, j]):
            break
        if w[j] > w[i]:
            i, j = j, i                                    # `i` es el más pesado: queda con su color
        lab[i] = (lab[i] * w[i] + lab[j] * w[j]) / (w[i] + w[j])
        w[i] += w[j]
        alive[j] = False
        D[j, :] = np.inf
        D[:, j] = np.inf
        c = cost(i)
        D[i, :] = c
        D[:, i] = c
    idx = np.nonzero(alive)[0]
    idx = idx[np.argsort(-w[idx])][:n_base]
    return rep[idx].astype(np.float32)


# ------------------------------------------------------------------------------------------ resultado
@dataclass
class PixelArt:
    index: np.ndarray                      # HxW int16: índice en `palette`; -1 = transparente
    palette: np.ndarray                    # (K,3) float sRGB
    spec: PixelSpec
    log: list = field(default_factory=list)
    ramps: RampSet | None = None
    part_id: np.ndarray | None = None      # HxW int16 (-1 = nada), para recolorear por parte
    kind_map: np.ndarray | None = None     # HxW int8: 0 fondo, 1 relleno, 2 contorno

    @property
    def size(self):
        return self.index.shape[1], self.index.shape[0]

    def used_colors(self):
        return int(len(np.unique(self.index[self.index >= 0])))

    def rgba(self, scale=1, bg=None):
        h, w = self.index.shape
        rgb = np.where((self.index >= 0)[..., None], self.palette[np.clip(self.index, 0, None)], 0.0).astype(np.float32)
        a = (self.index >= 0).astype(np.float32)
        if bg is not None:
            rgb = rgb * a[..., None] + np.asarray(bg, np.float32) * (1 - a[..., None])
            a = np.ones_like(a)
        if scale > 1:
            rgb = np.repeat(np.repeat(rgb, scale, 0), scale, 1)
            a = np.repeat(np.repeat(a, scale, 0), scale, 1)
        return rgb, a

    def save_png(self, path, scale=1):
        from PIL import Image
        rgb, a = self.rgba(scale)
        arr = np.dstack([np.clip(rgb * 255 + 0.5, 0, 255), a * 255]).astype(np.uint8)
        from pathlib import Path
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(arr, "RGBA").save(path)
        return path

    def trim(self, pad=0):
        ys, xs = np.nonzero(self.index >= 0)
        if len(ys) == 0:
            return self
        y0, y1, x0, x1 = max(0, ys.min() - pad), ys.max() + 1 + pad, max(0, xs.min() - pad), xs.max() + 1 + pad
        sl = (slice(y0, y1), slice(x0, x1))
        return PixelArt(self.index[sl].copy(), self.palette, self.spec, self.log + [{"step": "trim", "box": [int(x0), int(y0), int(x1), int(y1)]}],
                        self.ramps, None if self.part_id is None else self.part_id[sl].copy(), None if self.kind_map is None else self.kind_map[sl].copy())

    def to_dict(self):
        return {"size": list(self.size), "palette": [color.rgb_to_hex(c) for c in self.palette], "spec": self.spec.to_dict(),
                "colors_used": self.used_colors(), "log": self.log}


# ------------------------------------------------------------------------------------------ pasos
def _bayer(h, w):
    return BAYER4[np.arange(h)[:, None] % 4, np.arange(w)[None, :] % 4]


def _cell_mode(ids, k, n_ids):
    """Valor más frecuente por celda de k×k (ids ≥ 0; -1 = nada ya excluido)."""
    H, W = ids.shape
    g = ids.reshape(H // k, k, W // k, k).transpose(0, 2, 1, 3).reshape(H // k, W // k, k * k)
    counts = np.stack([(g == i).sum(-1) for i in range(n_ids)], -1)
    return counts.argmax(-1), counts.max(-1)


def pixelize(scene: sdf.Scene, cap: StyleCapsule | None = None, spec: PixelSpec | None = None, *, light_az=None, ramps: RampSet | None = None,
             palette_strength=1.0) -> PixelArt:
    """Escena → sprite en rejilla. Si `ramps` viene de otro sprite, se reutilizan (paleta compartida entre personajes y fondo)."""
    spec = spec or (spec_from_capsule(cap) if cap else PixelSpec())
    log = []
    G, k = int(spec.grid), int(spec.ssaa)
    az = light_az if light_az is not None else (cap.tone.get("light_azimuth_deg", 135.0) if cap else 135.0)
    big = sdf.render_scene(scene, G * k, light=npr.light_vector(az))
    mask_big = big["mask"] > 0.5
    albedo = big["albedo"]
    if cap is not None and cap.palette:
        albedo = npr.map_palette(albedo, big["mask"], cap, strength=palette_strength, transfer=0.6)
        log.append({"step": "map_palette", "from": "cápsula", "strength": palette_strength, "n_palette": len(cap.palette)})
    if ramps is None:
        ramps = build_ramps(albedo, big["mask"], spec)
        log.append({"step": "build_ramps", "bases": int(len(ramps.bases)), "ramp_len": spec.ramp_len, "hue_shift_deg": spec.hue_shift,
                    "colors": int(len(ramps.bases) * spec.ramp_len)})
    else:
        log.append({"step": "reuse_ramps", "bases": int(len(ramps.bases))})
    nb, n = ramps.ramps.shape[:2]
    # base de cada pixel grande = rampa más cercana en OKLab (sin considerar luminosidad: la luz la pone la banda)
    lab_all = color.rgb_to_oklab(albedo)
    lab_b = color.rgb_to_oklab(ramps.bases)
    d = ((lab_all[:, :, None, :] - lab_b[None, None]) ** 2 * np.array([0.35, 1.0, 1.0], np.float32)).sum(-1)
    base_id = d.argmin(-1).astype(np.int32)
    base_id[~mask_big] = -1
    # reducción a la rejilla: cobertura > 50 % y base más frecuente (mantiene siluetas nítidas, sin colores intermedios)
    cover = big["mask"].reshape(G, k, G, k).mean((1, 3))
    fg = cover > 0.5
    bid_cell, _ = _cell_mode(np.where(base_id < 0, nb, base_id), k, nb + 1)
    bid_cell = np.where(bid_cell >= nb, 0, bid_cell)
    lt = big["light"]
    inside = lt[mask_big]
    lo, hi = (np.percentile(inside, 3), np.percentile(inside, 97)) if inside.size else (0.0, 1.0)
    ltn = np.clip((lt - lo) / max(1e-4, hi - lo), 0, 1)
    wsum = np.maximum(mask_big.reshape(G, k, G, k).sum((1, 3)), 1)
    light_cell = (ltn * mask_big).reshape(G, k, G, k).sum((1, 3)) / wsum
    pos = light_cell * n - 0.5                     # centro de cada banda en 0, 1, …, n-1
    lvl = np.floor(pos + 0.5)
    if spec.dither > 0:
        frac = pos - np.floor(pos)                 # 0..1 entre dos bandas
        zone = 0.5 * spec.dither
        t = _bayer(G, G)
        up = (frac > (0.5 - zone)) & (frac < (0.5 + zone)) & (t < (frac - (0.5 - zone)) / max(1e-6, 2 * zone))
        lvl = np.where((frac > (0.5 - zone)) & (frac < (0.5 + zone)), np.floor(pos) + up.astype(np.float32), lvl)
        log.append({"step": "dither", "amount": spec.dither, "pattern": "Bayer 4x4 en bordes de banda"})
    lvl = np.clip(lvl, 0, n - 1).astype(np.int32)
    pid_cell, _ = _cell_mode(np.where(big["part_id"] < 0, len(scene.parts), big["part_id"]), k, len(scene.parts) + 1)
    pid_cell = np.where(fg, pid_cell, -1)
    # paleta global: rampas + tintas (una por base si el contorno es de color)
    pal = [ramps.ramps.reshape(-1, 3)]
    ink_off = None
    if spec.outline != "none":
        if spec.outline_colored:
            pal.append(ramps.ink)
            ink_off = nb * n
        else:
            pal.append(ramps.ink_default[None])
            ink_off = nb * n
    palette = np.concatenate(pal).astype(np.float32)
    idx = np.where(fg, bid_cell * n + lvl, -1).astype(np.int16)
    kind = np.where(fg, 1, 0).astype(np.int8)
    part = pid_cell.astype(np.int16)
    log.append({"step": "shade_bands", "bands": int(n), "grid": [G, G], "foreground_px": int(fg.sum())})
    if spec.inner_lines:
        idx, kind, nline = _inner_lines(idx, kind, part, scene, ramps, ink_off, spec, bid_cell)
        log.append({"step": "inner_lines", "pixels": nline})
    if spec.cleanup:
        idx, nfix = _remove_orphans(idx)
        log.append({"step": "remove_orphans", "pixels": int(nfix)})
    if spec.outline != "none":
        idx, kind, part, no = _outline(idx, kind, part, bid_cell, ramps, ink_off, spec)
        log.append({"step": "outline", "mode": spec.outline, "colored": spec.outline_colored, "pixels": int(no)})
    art = PixelArt(idx, palette, spec, log, ramps, part, kind)
    art.log.append({"step": "done", "colors_used": art.used_colors(), "palette_size": int(len(palette)), "size": list(art.size)})
    return art


def pixelize_image(rgb, cap: StyleCapsule | None = None, spec: PixelSpec | None = None, *, palette_strength=0.6) -> PixelArt:
    """Imagen (H×W×3, 0–1) → pixel art en rejilla. Para repintar una REFERENCIA (la entrada de `pixelize` es una escena, no una imagen):
    reduce a la rejilla promediando por área, lleva los colores hacia la paleta del estilo, arma pocas rampas con cambio de tono
    (k-means en OKLab, las mismas que usa el agente) y asigna cada píxel al tono más cercano, con tramado ordenado si el estilo lo usa.
    Es reducción + cuantización + limpieza, todo determinista; no hay modelo generativo."""
    spec = spec or (spec_from_capsule(cap) if cap else PixelSpec())
    arr = np.asarray(rgb, np.float32)
    if arr.ndim != 3 or arr.shape[2] < 3 or arr.shape[0] < 1 or arr.shape[1] < 1:
        raise ValueError(f"se esperaba una imagen de alto×ancho×3 y llegó {arr.shape}")
    img = np.clip(arr[..., :3], 0.0, 1.0)
    H, W = img.shape[:2]
    G = max(4, int(spec.grid))
    sc = G / max(H, W)
    gw, gh = max(1, int(round(W * sc))), max(1, int(round(H * sc)))
    small = area_resize(img, (gw, gh))                   # promedio por superficie (sin OpenCV: no viaja en el ejecutable ni en Termux)
    log = [{"step": "reduce_to_grid", "from": [int(W), int(H)], "to": [gw, gh]}]
    full = np.ones((gh, gw), np.float32)
    if cap is not None and cap.palette and palette_strength > 0:
        small = npr.map_palette(small, full, cap, strength=palette_strength, transfer=0.6)
        log.append({"step": "map_palette", "from": "cápsula", "strength": palette_strength, "n_palette": len(cap.palette)})
    flat = PixelSpec(**{**spec.to_dict(), "outline": "none"})           # una imagen entera no tiene silueta que delinear: todos los colores van a las rampas
    ramps = build_ramps(small, full, flat)
    pal = ramps.colors().astype(np.float32)
    log.append({"step": "build_ramps", "bases": int(len(ramps.bases)), "ramp_len": flat.ramp_len, "colors": int(len(pal))})
    lab = color.rgb_to_oklab(small).astype(np.float32)
    if spec.dither > 0:
        lab[..., 0] += (_bayer(gh, gw) - 0.5) * 0.14 * float(spec.dither)
        log.append({"step": "ordered_dither", "amount": float(spec.dither)})
    d = ((lab[:, :, None, :] - color.rgb_to_oklab(pal)[None, None]) ** 2).sum(-1)
    idx = d.argmin(-1).astype(np.int16)
    if spec.cleanup and spec.dither <= 0.05:
        idx, n = _remove_orphans(idx)
        log.append({"step": "remove_orphans", "pixels": n})
    return PixelArt(idx, pal, spec, log, ramps)


def _remove_orphans(idx):
    """Un píxel cuyos 4 vecinos coinciden entre sí y difieren de él es ruido (salvo en tramados deliberados). Lo toma del vecino."""
    p = np.pad(idx, 1, constant_values=-1)
    n, s, w, e = p[:-2, 1:-1], p[2:, 1:-1], p[1:-1, :-2], p[1:-1, 2:]
    orphan = (idx >= 0) & (n == s) & (s == w) & (w == e) & (n != idx) & (n >= 0)
    out = idx.copy()
    out[orphan] = n[orphan]
    return out, int(orphan.sum())


def _inner_lines(idx, kind, part, scene, ramps, ink_off, spec, bid):
    """Línea de 1 px entre partes de distinto grupo: se pinta en el píxel de la parte que queda detrás (menor z)."""
    z = np.array([p.z for p in scene.parts] + [-10**6])
    grp = [p.group or p.name for p in scene.parts] + [""]
    gid = np.array([hash(g) % 10007 for g in grp])
    H, W = idx.shape
    out, kk, cnt = idx.copy(), kind.copy(), 0
    zp = z[np.clip(part, 0, len(z) - 1)]
    gp = gid[np.clip(part, 0, len(gid) - 1)]
    for dy, dx in ((0, 1), (1, 0)):
        a = (slice(0, H - dy), slice(0, W - dx))
        b = (slice(dy, H), slice(dx, W))
        diff = (idx[a] >= 0) & (idx[b] >= 0) & (gp[a] != gp[b]) & (part[a] >= 0) & (part[b] >= 0)
        back_a = diff & (zp[a] < zp[b])
        back_b = diff & (zp[a] > zp[b])
        for m, sl in ((back_a, a), (back_b, b)):
            ys, xs = np.nonzero(m)
            ys, xs = ys + sl[0].start, xs + sl[1].start
            for y, x in zip(ys, xs):
                if kk[y, x] == 1:
                    out[y, x] = ink_off + (bid[y, x] if spec.outline_colored else 0) if ink_off is not None else out[y, x]
                    kk[y, x] = 3
                    cnt += 1
    return out, kk, cnt


def _outline(idx, kind, part, bid, ramps, ink_off, spec):
    fg = idx >= 0
    H, W = idx.shape
    if spec.outline == "outer":
        pad = 1
        idx = np.pad(idx, pad, constant_values=-1); kind = np.pad(kind, pad); part = np.pad(part, pad, constant_values=-1)
        bid = np.pad(bid, pad)
        fg = idx >= 0
        ring = ndi.binary_dilation(fg, structure=ndi.generate_binary_structure(2, 1)) & ~fg
        # el color de la tinta sale del vecino de relleno más cercano (contorno selectivo)
        _, (iy, ix) = ndi.distance_transform_edt(~fg, return_indices=True)
        near_bid = bid[iy, ix]
        new = ink_off + (near_bid if spec.outline_colored else 0)
        idx = np.where(ring, new, idx).astype(np.int16)
        kind = np.where(ring, 2, kind).astype(np.int8)
        part = np.where(ring, part[iy, ix], part).astype(np.int16)
        return idx, kind, part, int(ring.sum())
    # inner: la fila exterior de la silueta se convierte en tinta
    edge = fg & ~ndi.binary_erosion(fg, structure=ndi.generate_binary_structure(2, 1), border_value=0)
    new = ink_off + (bid if spec.outline_colored else 0)
    idx = np.where(edge, new, idx).astype(np.int16)
    kind = np.where(edge, 2, kind).astype(np.int8)
    return idx, kind, part, int(edge.sum())


# ------------------------------------------------------------------------------------------ utilidades de composición y análisis
def sprite_sheet(frames, cols=None, pad=1, bg=None):
    """Hoja de sprites (nearest) con celdas del tamaño del cuadro más grande. frames: lista de PixelArt."""
    cols = cols or len(frames)
    w = max(f.index.shape[1] for f in frames) + pad
    h = max(f.index.shape[0] for f in frames) + pad
    rows = math.ceil(len(frames) / cols)
    out = np.zeros((rows * h + pad, cols * w + pad, 3), np.float32)
    al = np.zeros(out.shape[:2], np.float32)
    if bg is not None:
        out[:] = np.asarray(bg, np.float32)
        al[:] = 1
    for i, f in enumerate(frames):
        rgb, a = f.rgba(1)
        y0, x0 = pad + (i // cols) * h, pad + (i % cols) * w
        fh, fw = a.shape
        out[y0:y0 + fh, x0:x0 + fw] = np.where(a[..., None] > 0, rgb, out[y0:y0 + fh, x0:x0 + fw])
        al[y0:y0 + fh, x0:x0 + fw] = np.maximum(al[y0:y0 + fh, x0:x0 + fw], a)
    return out, al


def pixel_metrics(art: PixelArt, scene: sdf.Scene | None = None, side=None):
    """Métricas de calidad del sprite: colores usados, huérfanos, rampas monótonas, y (si hay escena) IoU de silueta contra el render base."""
    fg = art.index >= 0
    p = np.pad(art.index, 1, constant_values=-1)
    n, s, w, e = p[:-2, 1:-1], p[2:, 1:-1], p[1:-1, :-2], p[1:-1, 2:]
    orphan = int(((art.index >= 0) & (n == s) & (s == w) & (w == e) & (n != art.index) & (n >= 0)).sum())
    out = {"size": list(art.size), "colors_used": art.used_colors(), "palette_size": int(len(art.palette)), "orphans": orphan,
           "foreground_frac": float(fg.mean())}
    if art.ramps is not None:
        Ls = [[float(color.rgb_to_oklab(c)[0]) for c in r] for r in art.ramps.ramps]
        out["ramps_monotonic"] = bool(all(all(a < b for a, b in zip(r, r[1:])) for r in Ls))
    if scene is not None:
        G = art.spec.grid
        base = sdf.render_scene(scene, G * 4)
        m = base["mask"].reshape(G, 4, G, 4).mean((1, 3)) > 0.5
        h, w_ = fg.shape
        if art.spec.outline == "outer":                        # el contorno exterior agrega 1 px por lado: la rejilla del relleno queda desplazada 1
            m = np.pad(m, 1)
            fillfg = (art.kind_map == 1) | (art.kind_map == 3)
        else:
            fillfg = fg
        m = m[:h, :w_]
        out["silhouette_iou_vs_base"] = float((fillfg & m).sum() / max(1, (fillfg | m).sum()))
    return out
