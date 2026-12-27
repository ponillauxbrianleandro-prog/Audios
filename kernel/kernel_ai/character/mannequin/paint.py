"""Del render del maniquí a la OBRA: estilos (cel y suave), pinceladas de píxel por etapas, imágenes del procedimiento y la pose vista como números.

Nada de acá mira imágenes del usuario: parte de `mannequin.render` (que parte de la ficha y la pose)."""
from __future__ import annotations

import math

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

from ...artistic import brush as B
from ...vision import color

F = np.float32
SEGMENTS = ("upper_arm_L", "fore_arm_L", "upper_arm_R", "fore_arm_R", "thigh_L", "shin_L", "thigh_R", "shin_R", "torso")
_JP = {"upper_arm_L": ("shoulder_L", "elbow_L"), "fore_arm_L": ("elbow_L", "wrist_L"), "upper_arm_R": ("shoulder_R", "elbow_R"), "fore_arm_R": ("elbow_R", "wrist_R"),
       "thigh_L": ("hip_L", "knee_L"), "shin_L": ("knee_L", "ankle_L"), "thigh_R": ("hip_R", "knee_R"), "shin_R": ("knee_R", "ankle_R"), "torso": ("pelvis", "neck")}


# ------------------------------------------------------------------------------------------------------------------ pose como números
def joints2d(r: dict) -> dict:
    """Articulaciones del render en píxeles, con los nombres de `rig.JOINTS` (L/R = lados de la IMAGEN, como en `rig.detect`)."""
    rg, cam, m = r["rig"], r["cam"], r["mask"] > 0.5
    P = {}
    for k, v in rg.J.items():
        x, y = cam.to_pixels(float(v[0]), float(v[1]))
        P[k] = (float(x), float(y))
    out = {"pelvis": P["pelvis"], "neck": P["neck_base"]}
    for a, b, nm in (("sh", "shoulder", None), ("el", "elbow", None), ("wr", "wrist", None), ("hip", "hip", None), ("kn", "knee", None), ("an", "ankle", None)):
        pl, pr = P[a + "_l"], P[a + "_r"]
        left, right = (pl, pr) if pl[0] <= pr[0] else (pr, pl)           # «L» = el que cae más a la izquierda en la imagen
        out[b + "_L"], out[b + "_R"] = left, right
    hx, hy = P["head"]
    cols = np.nonzero(m.any(0))[0]
    ppu = cam.ppu
    near = m[:, max(0, int(hx - 0.07 * ppu)):int(hx + 0.07 * ppu) + 1]
    rows = np.nonzero(near.any(1))[0]
    out["head_top"] = (hx, float(rows.min()) if len(rows) else hy - 0.07 * ppu)
    return out


def pose_vector(joints: dict) -> dict:
    """Ángulo (grados, 0 = hacia abajo, positivo = hacia la derecha de la imagen) de cada segmento que se pueda medir."""
    v = {}
    for seg, (a, b) in _JP.items():
        if a in joints and b in joints and joints[a] is not None and joints[b] is not None:
            (x0, y0), (x1, y1) = joints[a], joints[b]
            ang = math.degrees(math.atan2(x1 - x0, y1 - y0)) if seg != "torso" else math.degrees(math.atan2(x1 - x0, -(y1 - y0)))
            v[seg] = ang
    return v


def pose_distance(a: dict, b: dict) -> tuple[float, int]:
    """Diferencia media (grados) entre dos poses sobre los segmentos que ambas tienen. -> (grados, cuántos segmentos se compararon)."""
    keys = [k for k in a if k in b]
    if not keys:
        return 0.0, 0
    d = []
    for k in keys:
        x = abs(a[k] - b[k]) % 360.0
        d.append(min(x, 360.0 - x))
    return float(np.mean(d)), len(keys)


# ------------------------------------------------------------------------------------------------------------------ estilos
def _smooth(x, lo, hi):
    t = np.clip((x - lo) / max(1e-6, hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def ink_edges(r: dict, width: float = 1.0) -> np.ndarray:
    """Contorno de tinta: silueta + cambios bruscos de profundidad + cambios de parte (donde una cosa pasa delante de otra)."""
    m = r["mask"] > 0.5
    d = np.where(m, r["depth"], np.nan)
    d = np.where(np.isfinite(d), d, 0.0)
    gy, gx = np.gradient(ndi.gaussian_filter(d, 0.6))
    jump = np.hypot(gx, gy) > 0.012 * 1.0
    pid = r["part"]
    ch = np.zeros_like(m)
    ch[:, 1:] |= pid[:, 1:] != pid[:, :-1]
    ch[1:, :] |= pid[1:, :] != pid[:-1, :]
    rl = r["role"]
    ch2 = np.zeros_like(m)
    ch2[:, 1:] |= rl[:, 1:] != rl[:, :-1]
    ch2[1:, :] |= rl[1:, :] != rl[:-1, :]
    sil = m & ~ndi.binary_erosion(m, iterations=1)
    e = (sil | (m & (jump | (ch & (np.abs(gx) + np.abs(gy) > 0.004)) | (ch2 & ndi.binary_dilation(jump, iterations=1)))))
    n = int(round(width))
    if n >= 2:
        e = ndi.binary_dilation(e, iterations=n - 1) & m
    return e


def cel_render(r: dict, levels: int = 4, ink: bool = True, soft: float = 0.16, grain: float = 0.0, seed: int = 0) -> tuple[np.ndarray, np.ndarray]:
    """Sombreado de dibujo animado: la luz del render se parte en `levels` bandas con borde suave, las sombras se enfrían un poco y la tinta marca el contorno.
    -> (rgb float HxWx3, máscara float HxW)."""
    m = (r["mask"] > 0.5)
    albedo, light = r["albedo"].astype(F), np.clip(r["light"].astype(F), 0, 1.2)
    inside = light[m]
    lo, hi = (np.percentile(inside, 2), np.percentile(inside, 98)) if inside.size else (0.0, 1.0)
    ln = np.clip((light - lo) / max(1e-4, hi - lo), 0, 1)
    t = ln * levels
    f = np.floor(np.minimum(t, levels - 1e-4))
    frac = t - f
    band = (f + _smooth(frac, 0.5 - soft, 0.5 + soft)) / max(1, levels - 1)
    band = np.clip(band, 0, 1)
    shade = 0.58 + 0.52 * band
    cool = np.array([0.93, 0.97, 1.08], F)
    tint = 1.0 + (cool[None, None, :] - 1.0) * (1.0 - band)[..., None]
    rgb = np.clip(albedo * shade[..., None] * tint + r["spec"][..., None] * 0.55, 0, 1)
    if grain > 0:
        rng = np.random.default_rng(seed)
        rgb = np.clip(rgb + (rng.standard_normal(m.shape).astype(F) * grain)[..., None], 0, 1)
    if ink:
        e = ink_edges(r, width=max(1.0, m.shape[0] / 360.0))
        ink_c = np.clip(albedo * 0.30, 0, 1) + np.array([0.02, 0.015, 0.035], F)
        rgb = np.where(e[..., None], ink_c, rgb)
    return (rgb * m[..., None]).astype(F), m.astype(F)


def smooth_render(r: dict, ao: float = 0.55, rim: float = 0.10) -> tuple[np.ndarray, np.ndarray]:
    """Sombreado suave, semirrealista: la luz continua del render + oclusión ambiental barata (rincones más oscuros) + un reborde de luz fría."""
    m = r["mask"] > 0.5
    albedo, light = r["albedo"].astype(F), np.clip(r["light"].astype(F), 0, 1.3)
    if m.any():                                                   # la luz se normaliza: el color medido en la imagen YA trae su luz; sin esto el dibujo sale ~25 % más oscuro
        light = np.clip(light * (0.97 / max(0.25, float(light[m].mean()))), 0, 1.35)
    d = np.where(m, r["depth"], 0.0)
    k = max(2.0, m.shape[0] / 90.0)
    blur = ndi.gaussian_filter(d, k)
    cav = np.clip((blur - d) / 0.05, 0, 1) * ao                       # lo que está más hundido que su entorno
    n = r["normal"]
    nz = np.clip(n[..., 2], 0, 1)
    rim_term = (1 - nz) ** 2.2 * rim
    rgb = albedo * (light * (1 - cav))[..., None] + r["spec"][..., None] * 0.85
    rgb = rgb + np.array([0.55, 0.65, 0.85], F)[None, None, :] * rim_term[..., None] * 0.5
    return (np.clip(rgb, 0, 1) * m[..., None]).astype(F), m.astype(F)


def flat_colors(r: dict) -> np.ndarray:
    m = r["mask"] > 0.5
    return (r["albedo"] * m[..., None]).astype(F)


def volume_image(r: dict) -> np.ndarray:
    """Los volúmenes sin color: gris con la luz (así se ve el bloqueo de formas del maniquí antes de ponerle ropa de color)."""
    m = r["mask"] > 0.5
    g = np.clip(r["light"], 0, 1.2) * 0.8
    out = np.repeat(g[..., None], 3, -1) * 0.9 + 0.05
    return (np.clip(out, 0, 1) * m[..., None]).astype(F)


def skeleton_image(r: dict, bg=(0.93, 0.93, 0.92)) -> Image.Image:
    """Esqueleto sobre la silueta pálida: huesos y articulaciones en la pose, como el boceto de construcción de un dibujante."""
    m = r["mask"] > 0.5
    base = np.where(m[..., None], np.array([0.80, 0.80, 0.82], F), np.asarray(bg, F))
    im = Image.fromarray((np.clip(base, 0, 1) * 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    J = joints2d(r)
    w = max(2, int(im.height / 160))
    for a, b in (("neck", "pelvis"), ("neck", "shoulder_L"), ("neck", "shoulder_R"), ("shoulder_L", "elbow_L"), ("elbow_L", "wrist_L"), ("shoulder_R", "elbow_R"),
                 ("elbow_R", "wrist_R"), ("pelvis", "hip_L"), ("pelvis", "hip_R"), ("hip_L", "knee_L"), ("knee_L", "ankle_L"), ("hip_R", "knee_R"),
                 ("knee_R", "ankle_R"), ("neck", "head_top")):
        d.line([J[a], J[b]], fill=(40, 90, 200), width=w)
    for p in J.values():
        d.ellipse([p[0] - w * 1.6, p[1] - w * 1.6, p[0] + w * 1.6, p[1] + w * 1.6], fill=(230, 60, 50))
    return im


# ------------------------------------------------------------------------------------------------------------------ pinceladas de píxel
def pixel_strokes(art, *, bg=None) -> tuple[list, list]:
    """Las pinceladas con las que se arma un pixel art, por etapas (cada una es una pasada de «lápiz» por filas):
    1 fondo (liso) → 3 colores base (el tono medio de cada rampa) → 4 volumen (sombras y luces) → 5 detalles (contorno y líneas internas).
    La suma de las pinceladas reproduce EXACTAMENTE el pixel art terminado. -> (strokes [(etapa, Stroke)], etapas con su cantidad)."""
    idx, pal = art.index, art.palette
    H, W = idx.shape
    ramps = art.ramps
    n = ramps.ramps.shape[1] if ramps is not None else 1
    nb = ramps.ramps.shape[0] if ramps is not None else 0
    kind = art.kind_map if art.kind_map is not None else np.where(idx >= 0, 1, 0)
    strokes: list = []
    counts: dict = {}
    if bg is not None:                                                  # etapa 1: una sola pasada ancha con el color del fondo
        strokes.append((1, B.Stroke(pts=[(0.0, H / 2.0), (float(W), H / 2.0)], w0=float(H), w1=float(H), color=tuple(float(c) for c in bg[:3]), alpha=1.0,
                                    brush="pixel", seed=0)))
        counts[1] = 1

    def runs(mask_idx: np.ndarray, colors_of, stage: int):
        c0 = len(strokes)
        for y in range(H):
            row = mask_idx[y]
            x = 0
            while x < W:
                v = row[x]
                if v < 0:
                    x += 1
                    continue
                x2 = x + 1
                while x2 < W and row[x2] == v:
                    x2 += 1
                col = tuple(float(c) for c in colors_of(int(v)))
                strokes.append((stage, B.Stroke(pts=[(x, y + 0.5), (x2, y + 0.5)], w0=1.0, w1=1.0, color=col, alpha=1.0, brush="pixel", seed=0)))
                x = x2
        counts[stage] = counts.get(stage, 0) + len(strokes) - c0

    fill = (idx >= 0) & (kind == 1)
    ink = (idx >= 0) & (kind != 1)
    base_lvl = n // 2
    # etapa 3: cada pieza con el tono medio de su rampa
    base_idx = np.full((H, W), -1, np.int32)
    if ramps is not None and nb:
        b = np.where(fill, idx // max(1, n), -1)
        base_idx = np.where(b >= 0, b * n + base_lvl, -1)
    else:
        base_idx = np.where(fill, idx, -1)
    runs(base_idx, lambda v: pal[v], 3)
    # etapa 4: lo que se aparta del tono medio (sombras y luces)
    diff = np.where(fill & (idx != base_idx), idx, -1)
    runs(diff, lambda v: pal[v], 4)
    # etapa 5: contorno y líneas internas (y cualquier píxel de tinta)
    runs(np.where(ink, idx, -1), lambda v: pal[v], 5)
    return strokes, [{"stage": s, "strokes": c} for s, c in sorted(counts.items())]


def replay_pixel_strokes(strokes: list, W: int, H: int, bg=(0.0, 0.0, 0.0), upto: int | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Vuelve a pintar las pinceladas de píxel en un lienzo (para verificar que suman el dibujo y para las fotos intermedias). -> (rgb, cobertura)."""
    img = np.zeros((H, W, 3), F)
    img[:] = np.asarray(bg, F)
    cover = np.zeros((H, W), bool)
    for stage, s in strokes[:upto]:
        (x0, y), (x1, _) = s.pts[0], s.pts[-1]
        hh = float(s.w0)
        y0, y1 = int(round(y - hh / 2)), int(round(y + hh / 2))
        img[y0:y1, int(round(x0)):int(round(x1))] = np.asarray(s.color[:3], F)
        if stage != 1:
            cover[y0:y1, int(round(x0)):int(round(x1))] = True
    return img, cover


def upscale_nearest(a: np.ndarray, side: int) -> np.ndarray:
    k = max(1, int(side // max(a.shape[:2])))
    return np.repeat(np.repeat(a, k, 0), k, 1)


def palette_strip(colors: list, w: int = 480, h: int = 56) -> Image.Image:
    im = Image.new("RGB", (w, h), (240, 240, 238))
    if not colors:
        return im
    d = ImageDraw.Draw(im)
    cw = w / len(colors)
    for i, c in enumerate(colors):
        rgb = tuple(int(round(v * 255)) for v in (color.hex_to_rgb(c) if isinstance(c, str) else c))
        d.rectangle([i * cw, 0, (i + 1) * cw - 1, h], fill=rgb)
    return im


# ------------------------------------------------------------------------------------------------------------------ pintura rápida (cuadros de animación)
def kuwahara(img: np.ndarray, r: int = 2) -> np.ndarray:
    """Filtro de «óleo»: en cada píxel toma el promedio del cuadrante vecino más parejo (aplana las zonas y conserva los bordes)."""
    k = int(r) + 1
    s = k // 2 + (1 if k % 2 == 0 else 0)
    img = np.asarray(img, F)
    L = img.mean(-1)
    m0 = np.stack([ndi.uniform_filter(img[..., c], k, mode="nearest") for c in range(3)], -1)
    l1 = ndi.uniform_filter(L, k, mode="nearest")
    l2 = ndi.uniform_filter(L * L, k, mode="nearest")
    var0 = np.maximum(l2 - l1 * l1, 0)
    best = None
    out = np.zeros_like(img)
    for sy in (-1, 1):
        for sx in (-1, 1):
            m = np.roll(m0, (-sy * s, -sx * s), (0, 1))
            v = np.roll(var0, (-sy * s, -sx * s), (0, 1))
            if best is None:
                best, out = v, m
            else:
                take = v < best
                best = np.where(take, v, best)
                out = np.where(take[..., None], m, out)
    return out.astype(F)


def skin_keep(r: dict) -> np.ndarray:
    """Píxeles de piel (cara, manos, piernas), con borde suave: ahí NO se aplica el filtro de óleo, que borra las cejas, los ojos y los dedos."""
    roles = list(r.get("roles") or [])
    if "skin" not in roles:
        return np.zeros(r["mask"].shape, F)
    k = ((r["role"] == roles.index("skin")) & (r["mask"] > 0.5)).astype(F)
    return np.clip(ndi.gaussian_filter(k, 0.8) * 1.15 - 0.075, 0, 1).astype(F)


def painterly(rgb: np.ndarray, mask: np.ndarray, *, radius: int | None = None, grain: float = 0.045, seed: int = 3, keep: np.ndarray | None = None) -> np.ndarray:
    """El mismo «pintado» para todos los cuadros: óleo + mancha de color con una textura de lienzo FIJA (no parpadea entre cuadros). Solo adentro de la máscara.
    `keep` (HxW, 0..1): donde vale 1 queda el dibujo fino (sin óleo) y solo recibe el grano del lienzo."""
    H = rgb.shape[0]
    r = radius if radius is not None else max(1, int(round(H / 260)))
    sm = kuwahara(rgb, r)
    if keep is not None:
        kp = np.asarray(keep, F)[..., None]
        sm = sm * (1.0 - kp) + np.asarray(rgb, F) * kp
    rng = np.random.default_rng(seed)
    n = ndi.gaussian_filter(rng.standard_normal(rgb.shape[:2]).astype(F), max(1.0, H / 220.0))
    n = n / (np.abs(n).max() + 1e-6)
    out = np.clip(sm * (1.0 + grain * n[..., None]), 0, 1)
    m = (mask > 0.5)[..., None]
    return np.where(m, out, rgb).astype(F)
