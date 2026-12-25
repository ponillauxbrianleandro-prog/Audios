"""Ver bien (de punta a punta): de una imagen a «qué personaje hay, de qué está hecho y cuánto de él se ve».

Une el recorte, el aislamiento (`parsing`), el mapa de partes y la medición de la ficha (`fit`) y guarda todo en la caché del personaje. Este módulo y
`fit`/`parsing` son los ÚNICOS que leen píxeles de tus imágenes; el maniquí que dibuja lo nuevo recibe solo la ficha (ver `mannequin/__init__.py`).

La detección de «pixel art» mide el tamaño del píxel de verdad (los bordes se repiten cada N píxeles de la imagen), no adivina por la paleta."""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

from ..core import jsonio
from ..nn import models
from ..vision import color, palette as PAL
from . import cutout as cutout_mod, fit as fit_mod, parsing
from .library import CharacterError, Library

SEE_VERSION = 6                      # subir al cambiar el aislamiento, las partes o la ficha: lo guardado se rehace solo


@dataclass
class Seen:
    seq: int
    rgb: np.ndarray                  # tamaño de trabajo, float32 [0,1]
    mask: np.ndarray                 # SOLO el personaje, float32 [0,1]
    excluded: list                   # [{id, name, reason, bbox, frac}]
    excluded_ids: np.ndarray         # uint8 HxW: 0 = nada, k = pieza excluida k
    joints: dict
    joints_source: dict
    partial: dict
    height_px: float
    parts: np.ndarray                # int8 HxW (-1 afuera)
    part_names: list
    card: dict
    evidence: dict
    notes: list
    yaw: float
    facing: str
    kind: str                        # «character» | «environment»
    steps: list                      # texto del procedimiento de «ver»
    pixel: dict                      # {"is_pixel": bool, "block": px de la imagen por píxel del dibujo, "native_h": alto del personaje en píxeles del dibujo}
    palette: list                    # colores dominantes del personaje (#rrggbb)
    seconds: float = 0.0
    warnings: list = field(default_factory=list)
    bg_color: list = field(default_factory=lambda: [0.62, 0.62, 0.66])      # color de fondo MEDIDO (lo más frecuente fuera del personaje): telón del dibujo nuevo


def background_color(rgb: np.ndarray, mask: np.ndarray, excluded_ids: np.ndarray) -> list:
    """Color del fondo de la imagen (lo más frecuente fuera del personaje y de lo excluido). Es una MEDIDA: el taller no vuelve a leer píxeles."""
    outside = (mask < 0.5) & (excluded_ids == 0)
    if outside.sum() < 200:
        return [0.62, 0.62, 0.66]
    px = rgb[outside]
    q = (np.clip(px, 0, 1) * 15 + 0.5).astype(np.int32)
    key = q[:, 0] * 256 + q[:, 1] * 16 + q[:, 2]
    top = np.bincount(key).argmax()
    return [round(float(v), 4) for v in np.median(px[key == top], axis=0)]


# ------------------------------------------------------------------------------------------------------------------ tamaño del píxel
def pixel_block(rgb: np.ndarray, mask: np.ndarray | None = None) -> dict:
    """¿Es pixel art? Los saltos de color de un dibujo hecho con píxeles gordos caen cada `block` píxeles de la imagen: se busca ese período en el
    perfil de bordes (autocorrelación). -> {"is_pixel", "block", "strength", "colors"}."""
    g = color.rgb_to_oklab(rgb)[..., 0]
    if mask is not None and (mask > 0.5).sum() > 400:
        ys, xs = np.nonzero(mask > 0.5)
        y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        g = g[y0:y1, x0:x1]
    h, w = g.shape
    if min(h, w) < 24:
        return {"is_pixel": False, "block": 1.0, "strength": 0.0}
    res = []
    for axis in (0, 1):
        d = np.abs(np.diff(g, axis=1 - axis))                 # cambio entre vecinos a lo largo del eje
        prof = d.sum(axis=axis)
        prof = prof - ndi.uniform_filter1d(prof, 9)           # sin tendencia
        n = len(prof)
        ac = np.correlate(prof, prof, "full")[n - 1:]
        ac = ac / max(ac[0], 1e-9)
        res.append(ac)
    n = min(len(res[0]), len(res[1]))
    ac = (res[0][:n] + res[1][:n]) / 2
    best, strength = 1.0, 0.0
    for lag in range(2, min(40, n // 3)):
        if ac[lag] > ac[lag - 1] and ac[lag] >= ac[lag + 1]:   # pico local
            # un múltiplo del período también es pico: se queda el más chico que sea claro
            a0 = (lag - 1, lag, lag + 1)
            denom = ac[a0[0]] - 2 * ac[a0[1]] + ac[a0[2]]
            off = 0.5 * (ac[a0[0]] - ac[a0[2]]) / denom if abs(denom) > 1e-9 else 0.0
            per = lag + float(np.clip(off, -0.5, 0.5))
            if ac[lag] > 0.22 and ac[lag] > strength * 0.6:
                if strength == 0.0 or ac[lag] > 0.7 * strength:
                    if strength == 0.0:
                        best, strength = per, float(ac[lag])
                    break
    return {"is_pixel": strength >= 0.22, "block": round(float(best), 2), "strength": round(float(strength), 3)}


def _dominant_palette(rgb, mask, n=8):
    m = mask > 0.5
    px = color.rgb_to_oklab(rgb[m])
    if len(px) < 20:
        return []
    sub = px[np.random.default_rng(3).choice(len(px), min(6000, len(px)), replace=False)]
    cent, labels, _ = PAL.kmeans(sub, n, seed=3)
    counts = np.bincount(labels, minlength=n)
    order = np.argsort(-counts)
    return [color.rgb_to_hex(np.clip(color.oklab_to_rgb(cent[i]), 0, 1)) for i in order if counts[i] > 0]


# ------------------------------------------------------------------------------------------------------------------ ver
def see(lib: Library, cid: str, seq: int, max_side: int = 640, *, check=None, force: bool = False) -> Seen:
    """Mira una imagen del personaje y devuelve todo lo medido (con caché)."""
    meta = lib.get(cid)
    o = meta["refs"].get(str(int(seq)), {})
    key = {"v": SEE_VERSION, "side": int(max_side), "rev": o.get("rev", 0), "kind": meta.get("kind")}
    folder = lib.dir(cid) / "cache" / str(int(seq)) / "see"
    rgb, alpha = lib.work_image(cid, seq, max_side)
    info = folder / "see.json"
    if not force and info.exists():
        try:
            d = jsonio.read_json(info)
            if d["key"] == key:
                mask = np.asarray(Image.open(folder / "mask.png"), np.float32) / 255.0
                ex = np.asarray(Image.open(folder / "excluded.png"), np.uint8)
                pm = np.asarray(Image.open(folder / "parts.png"), np.int16).astype(np.int8) - 1
                return Seen(int(seq), rgb, mask, d["excluded"], ex, d["joints"], d["joints_source"], d["partial"], d["height_px"], pm, d["part_names"],
                            d["card"], d["evidence"], d["notes"], d["yaw"], d["facing"], d["kind"], d["steps"], d["pixel"], d["palette"], d["seconds"],
                            d.get("warnings", []), d.get("bg_color", [0.62, 0.62, 0.66]))
        except (ValueError, KeyError, OSError):
            pass
    t0 = time.time()
    has_alpha = float(alpha.min()) < 0.99
    cut = cutout_mod.cutout(rgb, alpha if has_alpha else None, check=check)
    mask0 = cut.mask
    add, rem = lib._mask_overrides(cid, seq, mask0.shape)
    sal = None
    if not has_alpha:
        sal = models.saliency_u2net(rgb, 320)
        sal = np.asarray(sal, np.float32) if sal is not None else None
    iso = parsing.isolate(rgb, mask0, check=check, user_add=add, user_rem=rem, saliency=sal, bg_uniformity=1.0 if has_alpha else float(cut.bg_uniformity),
                          choose_kind="character" if meta.get("kind") == "character" else None)
    mask = iso.mask
    if (mask > 0.5).sum() < 200:
        raise CharacterError(f"en la imagen {seq} no encuentro un protagonista: corregí la silueta con el pincel o cambiá la ficha a escenario")
    joints, source = dict(iso.joints), dict(iso.det.get("source", {}))
    h, w = mask.shape
    for name, (x, y) in o.get("joints", {}).items():
        joints[name] = [round(x * w, 2), round(y * h, 2)]
        source[name] = "vos"
    iso.joints = joints
    parts, names = parsing.parts_map(mask, joints, iso.height_px)
    view = o.get("view") if o.get("view") not in (None, "auto") else None
    pix = pixel_block(rgb, mask)
    ft = fit_mod.fit_card(rgb, iso, parts, name=meta.get("name", "Personaje"), det_face=(iso.det or {}).get("face"), view=view, flat=bool(pix["is_pixel"]))
    ys, xs = np.nonzero(mask > 0.5)
    fig_h = float(ys.max() - ys.min() + 1)
    pix["native_h"] = round(fig_h / max(pix["block"], 1.0), 1) if pix["is_pixel"] else None
    ex_ids = np.zeros(mask.shape, np.uint8)
    ex_list = []
    seen_ex = set()
    for e in iso.excluded:
        sig = (e["name"], tuple(int(v) for v in e["bbox"]))
        if sig in seen_ex:
            continue                                          # la misma pieza anotada dos veces
        seen_ex.add(sig)
        k = len(ex_list) + 1
        mk = iso.excluded_masks.get(e.get("mask_id", e.get("id")))
        if mk is not None:
            ex_ids[np.asarray(mk, bool)] = min(255, k)
        ex_list.append({"id": k, "name": e["name"], "reason": e["reason"], "bbox": [int(v) for v in e["bbox"]], "frac": round(float(e["frac"]), 4)})
    palette = _dominant_palette(rgb, mask)
    bg_color = background_color(rgb, mask, ex_ids)
    steps = list(iso.steps) + [
        {"step": "partes", "texto": "Dividí al personaje en cabeza, torso, brazos, manos, piernas y pies midiendo el esqueleto: " +
         ", ".join(f"{n} {100 * float(v):.0f} %" for n, v in parsing.visible_parts(parts, names, iso.height_px).items() if n in ("head", "torso", "leg_l", "foot_l")) + " visibles."},
        {"step": "ficha", "texto": f"Medí la ficha de diseño ({len(json.dumps(ft.card))} bytes: colores, prendas, equipo, proporciones). Cada dato dice si lo medí o lo inferí."},
    ]
    if pix["is_pixel"]:
        steps.append({"step": "pixel", "texto": f"Es pixel art: cada píxel del dibujo mide ≈ {pix['block']:.1f} px de la imagen (el personaje tiene ≈ {pix['native_h']:.0f} píxeles de alto)."})
    folder.mkdir(parents=True, exist_ok=True)
    Image.fromarray((np.clip(mask, 0, 1) * 255 + 0.5).astype(np.uint8)).save(folder / "mask.png")
    Image.fromarray(ex_ids).save(folder / "excluded.png")
    Image.fromarray((parts.astype(np.int16) + 1).astype(np.uint8)).save(folder / "parts.png")
    seconds = round(time.time() - t0, 2)
    jsonio.write_json(info, {"key": key, "excluded": ex_list, "joints": joints, "joints_source": source, "partial": {k: bool(v) for k, v in iso.partial.items()},
                             "height_px": float(iso.height_px), "part_names": names, "card": ft.card, "evidence": ft.evidence, "notes": ft.notes,
                             "yaw": float(ft.yaw), "facing": ft.facing, "kind": iso.kind, "steps": steps, "pixel": pix, "palette": palette, "seconds": seconds,
                             "warnings": list(ft.notes), "bg_color": bg_color})
    return Seen(int(seq), rgb, mask, ex_list, ex_ids, joints, source, {k: bool(v) for k, v in iso.partial.items()}, float(iso.height_px), parts, names,
                ft.card, ft.evidence, ft.notes, float(ft.yaw), ft.facing, iso.kind, steps, pix, palette, seconds, list(ft.notes), bg_color)


# ------------------------------------------------------------------------------------------------------------------ dibujos del procedimiento
def isolation_image(seen: Seen, label: bool = True) -> Image.Image:
    """La imagen con el personaje en su color, lo EXCLUIDO marcado en rojo y el fondo atenuado."""
    from PIL import ImageDraw

    rgb = seen.rgb
    m = (seen.mask > 0.5)[..., None]
    base = np.where(m, rgb, rgb * 0.35 + 0.55)
    ex = seen.excluded_ids > 0
    base = np.where(ex[..., None], base * 0.5 + np.array([0.5, 0.0, 0.0]), base)
    edge = m[..., 0] & ~ndi.binary_erosion(m[..., 0], iterations=max(1, int(max(rgb.shape[:2]) / 300)))
    base = np.where(edge[..., None], np.array([0.1, 0.75, 0.3]), base)
    im = Image.fromarray((np.clip(base, 0, 1) * 255 + 0.5).astype(np.uint8))
    if label:
        d = ImageDraw.Draw(im)
        for e in seen.excluded:
            x0, y0, x1, y1 = e["bbox"]
            d.rectangle([x0, y0, x1, y1], outline=(230, 30, 30), width=max(1, int(max(rgb.shape[:2]) / 250)))
            d.text((x0 + 3, max(0, y0 - 12)), f"no es del personaje: {e['name']}", fill=(230, 30, 30))
    return im


PART_COLORS = [(231, 76, 60), (52, 152, 219), (46, 204, 113), (241, 196, 15), (155, 89, 182), (230, 126, 34), (26, 188, 156), (52, 73, 94), (236, 240, 241), (127, 140, 141)]


def parts_image(seen: Seen) -> Image.Image:
    rgb = (np.clip(seen.rgb, 0, 1) * 255).astype(np.uint8).astype(np.float32) / 255
    out = rgb * 0.35 + 0.6
    for i in range(len(seen.part_names)):
        sel = seen.parts == i
        out[sel] = rgb[sel] * 0.45 + 0.55 * np.asarray(PART_COLORS[i % len(PART_COLORS)], np.float32) / 255
    return Image.fromarray((np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8))
