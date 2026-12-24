"""Materiales (metal, oro, piedra, madera…) y estados (mojado, transpirado, sucio, seco) sobre las piezas del títere.

Un material conserva la forma y las luces de la pieza y cambia su superficie; también cambia cómo se mueve (lo rígido no se balancea)."""
from __future__ import annotations

import dataclasses
import math

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

from ..vision import color
from .rig import BONES

MATERIALS = {
    "metal": {"label": "metal", "soft": 0.0, "stops": [(0.0, (0.08, 0.09, 0.12)), (0.35, (0.33, 0.37, 0.43)), (0.6, (0.55, 0.6, 0.67)),
                                                      (0.82, (0.82, 0.86, 0.91)), (1.0, (1.0, 1.0, 1.0))]},
    "oro": {"label": "oro", "soft": 0.0, "stops": [(0.0, (0.16, 0.09, 0.01)), (0.4, (0.6, 0.41, 0.07)), (0.65, (0.87, 0.67, 0.2)),
                                                  (0.85, (1.0, 0.86, 0.45)), (1.0, (1.0, 0.98, 0.85))]},
    "bronce": {"label": "bronce", "soft": 0.0, "stops": [(0.0, (0.12, 0.06, 0.03)), (0.45, (0.5, 0.3, 0.16)), (0.75, (0.78, 0.54, 0.3)),
                                                        (1.0, (1.0, 0.86, 0.66))]},
    "piedra": {"label": "piedra", "soft": 0.0, "stops": [(0.0, (0.14, 0.14, 0.13)), (0.5, (0.45, 0.45, 0.43)), (1.0, (0.82, 0.8, 0.76))]},
    "madera": {"label": "madera", "soft": 0.0, "stops": [(0.0, (0.14, 0.08, 0.04)), (0.5, (0.52, 0.33, 0.17)), (1.0, (0.86, 0.66, 0.42))]},
    "plastico": {"label": "plástico", "soft": 0.1, "stops": None},
    "cristal": {"label": "cristal", "soft": 0.0, "stops": [(0.0, (0.1, 0.25, 0.35)), (0.5, (0.45, 0.72, 0.85)), (1.0, (0.96, 1.0, 1.0))]},
}
STATES = ("mojado", "transpirado", "sucio", "seco")


def _ramp(lum, stops):
    xs = np.array([s[0] for s in stops], np.float32)
    cols = np.array([s[1] for s in stops], np.float32)
    return np.stack([np.interp(lum, xs, cols[:, i]) for i in range(3)], -1).astype(np.float32)


def _noise(shape, scale, seed):
    r = np.random.default_rng(seed)
    h, w = shape
    small = r.random((max(2, int(h / scale) + 2), max(2, int(w / scale) + 2))).astype(np.float32)
    big = np.asarray(Image.fromarray(small).resize((w, h), Image.BICUBIC), np.float32)
    return np.clip(big, 0, 1)


def _axis(puppet, name, shape, origin):
    """Coordenadas a lo largo (u) y a lo ancho (v) del hueso de la pieza."""
    bone = name if name in BONES else "torso"
    a, b = puppet.joints[BONES[bone][0]], puppet.joints[BONES[bone][1]]
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = math.hypot(dx, dy) or 1.0
    dx, dy = dx / L, dy / L
    h, w = shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    xx, yy = xx + origin[0] - a[0], yy + origin[1] - a[1]
    return xx * dx + yy * dy, -xx * dy + yy * dx, L


def apply_material(rgba: np.ndarray, material: str, puppet, part, seed: int = 0) -> np.ndarray:
    """rgba float32 HxWx4 de la pieza -> la misma pieza «hecha de» `material`."""
    spec = MATERIALS.get(material)
    if spec is None:
        return rgba
    rgb, a = rgba[..., :3], rgba[..., 3]
    solid = a > 0.5
    if not solid.any():
        return rgba
    lab = color.rgb_to_oklab(rgb)
    lum = lab[..., 0]
    lo, hi = np.percentile(lum[solid], [4, 97])
    norm = np.clip((lum - lo) / max(0.05, hi - lo), 0, 1)
    u, v, L = _axis(puppet, part.name, a.shape, part.origin)
    r = puppet.radii.get(part.name, 0.08 * L + 4)
    edge = ndi.distance_transform_edt(solid)
    vol = np.clip(edge / max(2.0, r), 0, 1)                     # volumen redondeado
    if material == "plastico":
        chroma = lab[..., 1:] * 1.35
        out = color.oklab_to_rgb(np.dstack([np.clip(lum * 1.04, 0, 1), chroma]))
    else:
        shade = np.clip(0.62 * norm + 0.38 * (0.25 + 0.75 * np.sqrt(vol)), 0, 1)
        out = _ramp(shade, spec["stops"])
    if material in ("metal", "oro", "bronce", "cristal", "plastico"):
        stripe = np.exp(-(((v + 0.38 * r) / (0.16 * r + 1)) ** 2))     # brillo alargado sobre el eje
        out = out + (stripe * (0.45 if material != "plastico" else 0.3))[..., None] * solid[..., None]
        seg = max(14.0, r * 1.5)
        line = np.abs(((u + seg * 0.5) % seg) - seg * 0.5) < max(0.8, r * 0.035)
        if material in ("metal", "bronce", "oro") and part.name != "head":
            out = np.where((line & (edge > 1))[..., None], out * 0.45, out)
            hi_line = np.abs(((u + seg * 0.5 - max(1.5, r * 0.09)) % seg) - seg * 0.5) < max(0.6, r * 0.025)
            out = np.where((hi_line & (edge > 1))[..., None], np.minimum(1, out * 1.25), out)
            # remaches junto a cada junta
            ru = ((u % seg) - seg * 0.22)
            rv = np.abs(v) - r * 0.55
            rivet = (ru ** 2 + rv ** 2) < max(1.2, r * 0.075) ** 2
            out = np.where((rivet & (edge > 2))[..., None], _ramp(np.clip(0.55 - rv / (r * 0.2 + 1), 0, 1), spec["stops"]), out)
        rim = (edge <= max(1.5, r * 0.08)) & solid
        out = np.where(rim[..., None], out * 0.55, out)
    if material == "piedra":
        grain = _noise(a.shape, 3, seed) - 0.5
        blotch = _noise(a.shape, max(6, r * 0.8), seed + 1) - 0.5
        out = out + (grain * 0.18 + blotch * 0.16)[..., None]
        cracks = np.abs(_noise(a.shape, max(8, r * 0.9), seed + 2) - 0.5) < 0.012
        out = np.where((cracks & (edge > 2))[..., None], out * 0.55, out)
    if material == "madera":
        wob = _noise(a.shape, max(10, r), seed + 3) * r * 0.7
        grain = 0.5 + 0.5 * np.sin((v + wob) / max(1.6, r * 0.11) * 2.2)
        out = out * (0.8 + 0.3 * grain)[..., None]
    alpha = a * (0.82 if material == "cristal" else 1.0)
    return np.dstack([np.clip(out, 0, 1), alpha]).astype(np.float32)


def _drops(out, a, count, size, seed, zone=None):
    """Gotas: una pequeña lente oscura abajo y un punto de luz arriba."""
    r = np.random.default_rng(seed)
    cand = np.argwhere((a > 0.95) & (zone if zone is not None else True))
    if not len(cand):
        return out
    h, w = a.shape
    for _ in range(count):
        y, x = cand[r.integers(len(cand))]
        rad = size * (0.6 + r.random())
        y0, y1, x0, x1 = max(0, int(y - 3 * rad)), min(h, int(y + 3 * rad) + 1), max(0, int(x - 2 * rad)), min(w, int(x + 2 * rad) + 1)
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        body = ((xx - x) / rad) ** 2 + ((yy - y) / (rad * 1.45)) ** 2
        k = np.clip(1.4 - body, 0, 1)[..., None] * (a[y0:y1, x0:x1] > 0.9)[..., None]
        base = out[y0:y1, x0:x1]
        lens = np.where((yy > y + rad * 0.4)[..., None], np.minimum(1, base * 1.28 + 0.08), base * 0.82 + np.array([0.02, 0.05, 0.1]))
        base = base * (1 - k) + lens * k
        spark = np.clip(1.2 - (((xx - x + rad * 0.3) / (rad * 0.38)) ** 2 + ((yy - y + rad * 0.55) / (rad * 0.38)) ** 2), 0, 1)[..., None]
        out[y0:y1, x0:x1] = base * (1 - spark) + spark
    return out


def apply_state(rgba: np.ndarray, state: str, puppet, part, skin=None, seed: int = 0) -> np.ndarray:
    """Estado de la superficie (mojado, transpirado, sucio, seco) sobre una pieza."""
    rgb, a = rgba[..., :3], rgba[..., 3]
    solid = a > 0.5
    if not solid.any():
        return rgba
    lab = color.rgb_to_oklab(rgb)
    r = puppet.radii.get(part.name, 12.0)
    size = max(1.3, r * 0.07)
    skin_mask = None
    if skin is not None:
        s = color.rgb_to_oklab(np.asarray(skin, np.float32)[None, None])[0, 0]
        skin_mask = (100 * np.linalg.norm(lab[..., 1:] - s[1:], axis=-1) < 5.5) & (np.abs(lab[..., 0] - s[0]) < 0.22) & solid
    seed = seed + sum(map(ord, part.name))
    out = rgb.copy()
    if state == "mojado":
        dark = color.oklab_to_rgb(np.dstack([lab[..., 0] * 0.84, lab[..., 1] * 1.18, lab[..., 2] * 1.18]))
        out = dark
        u, v, _L = _axis(puppet, part.name, a.shape, part.origin)
        if part.name != "head":                       # en la cabeza un brillo largo cruzaría la cara
            gloss = np.exp(-(((v + 0.45 * r) / (0.12 * r + 1)) ** 2)) * (_noise(a.shape, max(5, r * 0.5), seed) ** 2)
            out = out + (gloss * (0.4 if part.name == "torso" else 0.65))[..., None] * solid[..., None]
        out = _drops(out, a, int(8 + solid.sum() / max(1.0, (r * r) * 1.2)), size, seed + 1)
    elif state == "transpirado":
        if skin_mask is not None and skin_mask.sum() > 30:
            u, v, _L = _axis(puppet, part.name, a.shape, part.origin)
            if part.name != "head":
                gloss = np.exp(-(((v + 0.4 * r) / (0.2 * r + 1)) ** 2)) * 0.2
                out = out + (gloss * skin_mask)[..., None]
            else:
                out = np.where(skin_mask[..., None], out + 0.035, out)
            out = _drops(out, a, int(3 + skin_mask.sum() / max(1.0, (r * r) * 1.6)), size * 0.85, seed + 2, ndi.binary_erosion(skin_mask, iterations=2))
    elif state == "sucio":
        heavy = {"shin_L": 0.62, "shin_R": 0.62, "thigh_L": 0.52, "thigh_R": 0.52, "forearm_L": 0.45, "forearm_R": 0.45}.get(part.name, 0.35)
        n1 = _noise(a.shape, max(7, r * 0.75), seed)
        n2 = _noise(a.shape, 2.5, seed + 1)
        amount = np.clip((n1 - (1 - heavy)) * 4.0, 0, 1) * (0.65 + 0.35 * n2)
        mud = np.array([0.30, 0.20, 0.11], np.float32)
        k = (amount * 0.82)[..., None] * solid[..., None]
        out = out * (1 - k) + mud * (0.75 + 0.5 * n2[..., None]) * k
        speck = (_noise(a.shape, 1.6, seed + 5) > 0.83) & solid
        out = np.where(speck[..., None], out * 0.62, out)
    elif state == "seco":
        dry = np.dstack([np.clip(lab[..., 0] * 1.03 + 0.015, 0, 1), lab[..., 1] * 0.66, lab[..., 2] * 0.72])
        out = color.oklab_to_rgb(dry)
        dust = (_noise(a.shape, 2.0, seed) - 0.5) * 0.14
        out = out + dust[..., None] * solid[..., None]
        zone = skin_mask if skin_mask is not None and skin_mask.sum() > 30 else solid
        cracks = (np.abs(_noise(a.shape, max(6, r * 0.45), seed + 3) - 0.5) < 0.014) & (_noise(a.shape, max(14, r * 1.4), seed + 4) > 0.55)
        out = np.where((cracks & zone)[..., None], out * 0.68, out)
    return np.dstack([np.clip(out, 0, 1), a]).astype(np.float32)


SELECTORS = ("all", "body", "skin", "clothes", "hair")      # además de los nombres de las piezas


def resolve(puppet, materials: dict | None) -> dict:
    """{pieza o selector: material} -> {pieza: [(material, selector)]}: primero lo general y después lo nombrado pieza por pieza."""
    plan: dict = {}
    names = [p.name for p in puppet.parts]
    for key, material in (materials or {}).items():
        if material not in MATERIALS:
            continue
        if key in ("all", "body"):
            for n in names:
                if key == "all" or n != "head":
                    plan.setdefault(n, []).insert(0, (material, None))
        elif key == "skin":
            for n in names:
                plan.setdefault(n, []).append((material, "skin"))
        elif key == "clothes":
            for n in names:
                if n != "head":
                    plan.setdefault(n, []).append((material, "clothes"))
        elif key == "hair":
            if "head" in names:
                plan.setdefault("head", []).append((material, "hair"))
        elif key in names:
            plan.setdefault(key, []).append((material, None))
    return plan


def _selection(arr: np.ndarray, selector: str, skin) -> np.ndarray:
    """Máscara HxW [0,1] de los píxeles de la pieza que son piel, ropa o pelo (por color)."""
    rgb, a = arr[..., :3], arr[..., 3]
    solid = a > 0.5
    lab = color.rgb_to_oklab(rgb)
    skin_like = np.zeros_like(solid)
    if skin is not None:
        s = color.rgb_to_oklab(np.asarray(skin, np.float32)[None, None])[0, 0]
        skin_like = (100 * np.linalg.norm(lab[..., 1:] - s[1:], axis=-1) < 6.0) & (np.abs(lab[..., 0] - s[0]) < 0.25) & solid
    if selector == "skin":
        sel = skin_like
    elif selector == "clothes":
        sel = solid & ~skin_like
    else:                                                  # pelo: parecido al color de arriba de la cabeza y que no es piel
        ys = np.nonzero(solid)[0]
        if not len(ys):
            return np.zeros(a.shape, np.float32)
        top = solid & (np.arange(a.shape[0])[:, None] <= ys.min() + (ys.max() - ys.min()) * 0.22)
        h = np.median(lab[top], axis=0)
        sel = solid & ~skin_like & (100 * np.linalg.norm(lab - h, axis=-1) < 17)
        comp, n = ndi.label(sel)                           # solo lo unido a la coronilla: así no caen los ojos ni la boca
        if n > 1:
            sel = np.isin(comp, np.unique(comp[top & sel]))
    soft = ndi.gaussian_filter(sel.astype(np.float32), 0.8)
    return np.clip(soft * 1.4, 0, 1) * solid


def apply_softness(puppet, materials: dict | None):
    """Lo rígido (metal, piedra…) no se balancea: -> títere con la «blandura» de sus piezas ajustada."""
    plan = resolve(puppet, materials)
    if not plan:
        return puppet
    parts = []
    for p in puppet.parts:
        whole = [m for m, sel in plan.get(p.name, []) if sel in (None, "clothes", "hair")]
        parts.append(dataclasses.replace(p, soft=min(p.soft, MATERIALS[whole[-1]]["soft"])) if whole else p)
    return dataclasses.replace(puppet, parts=parts)


def textures(puppet, *, materials: dict | None = None, states: list | None = None, face: dict | None = None, expr: str = "neutral",
             seed: int = 0) -> dict:
    """Texturas modificadas por pieza: {nombre: PIL RGBA}. `materials`: {pieza o selector: material}; `states`: lista de estados."""
    from . import face as face_mod

    out = {}
    plan = resolve(puppet, materials)
    states = [s for s in (states or []) if s in STATES]
    skin = (face or {}).get("skin")
    for part in puppet.parts:
        img = part.image
        if part.name == "head" and face and expr != "neutral":
            img = face_mod.expression(img, face, expr)
        if part.name in plan or states:
            arr = np.asarray(img, np.float32) / 255.0
            rigid_surface = False
            for material, selector in plan.get(part.name, []):
                made = apply_material(arr, material, puppet, part, seed)
                if selector:
                    m = _selection(arr, selector, skin)[..., None]
                    made = arr * (1 - m) + made * m
                else:
                    rigid_surface = True
                arr = made.astype(np.float32)
            for s in states:
                if not (rigid_surface and s in ("transpirado", "seco")):       # el metal no transpira ni se agrieta
                    arr = apply_state(arr, s, puppet, part, skin, seed)
            img = Image.fromarray((np.clip(arr, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA")
        if img is not part.image:
            out[part.name] = img
    return out
