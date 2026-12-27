"""Arte de un juego pintado con el estilo del usuario (cápsula): personajes con animación, enemigos, objetos, tiles, fondos y texturas, listos para Godot.

Nada de IA generativa de imágenes: todo sale de los constructores paramétricos (`render/`: partes SDF con roles de color) pintados con el motor de pinceles
(`artistic.npr.stylize`) o con el agente de píxel art (`artistic.pixelart.pixelize`) según el modo de la cápsula. Cada archivo es un PNG RGBA y el informe
(`data/art.json` en el juego) dice el tamaño, la escala y el ancla de cada pieza, para que el juego no tenga cifras escritas a mano.

Convenciones:
  · los sprites de personajes se anclan en los PIES (abajo al centro); todos los cuadros de un personaje comparten lienzo y recorte;
  · los tiles son periódicos (se pintan en una disposición 3×3 y se recorta el centro) para que se repitan sin costura de color;
  · en modo píxel los PNG van a resolución de celda y el juego los escala con vecino más cercano (`scale` entero); en los demás modos van a tamaño final (`scale` = 1)."""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

from ..artistic import capsule as capsule_mod
from ..artistic import npr, painter, pixelart
from ..artistic.capsule import StyleCapsule
from ..core.rng import rng
from ..render import builders, sdf, world
from ..render.sdf import Scene
from ..vision import color

TILE = 64                      # tamaño de una casilla del mundo 2D, en píxeles lógicos
PS = 3                         # modo píxel: cada píxel del arte mide PS×PS píxeles lógicos en TODO el juego (personajes, suelo, fondos)
HEROES = {"hair": ("short", "spiky", "bob", "ponytail", "long"), "outfit": ("tunic", "overalls", "robe", "armor"), "hat": (None, None, "cap", "pointed", "helmet")}


# ============================================================================================ paleta y estilo
def default_capsule(palette=None, mode="cel", name="Kernel") -> StyleCapsule:
    """Estilo de respaldo cuando el proyecto no tiene uno: bandas de la paleta dada (o una por defecto) ajustadas como si fueran una referencia plana."""
    hexes = list(palette or ["#3f7fcf", "#e8b43c", "#6bb552", "#d9553f", "#8b6a47", "#fbf8f0", "#2b2a33"])
    n = len(hexes)
    img = np.zeros((192, 192, 3), np.float32)
    for i, h in enumerate(hexes):
        x0, x1 = i * 192 // n, (i + 1) * 192 // n
        img[:, x0:x1] = color.hex_to_rgb(h)
    yy = np.linspace(0.92, 1.0, 192, dtype=np.float32)[:, None, None]
    return capsule_mod.fit([np.clip(img * yy, 0, 1)], name=name, mode=mode, origin="kernel", license="propia")


def _hex(rgb) -> str:
    return color.rgb_to_hex(np.clip(np.asarray(rgb, np.float32), 0, 1))


def style_palette(cap: StyleCapsule, strength: float = 0.75) -> dict:
    """Colores de los roles semánticos (pasto, tierra, cielo, acento…) llevados hacia la paleta de la cápsula: así el 3D plano, la interfaz y los sprites hablan el mismo idioma."""
    roles = list(builders.DEFAULT_PALETTE.items())
    img = np.array([[color.hex_to_rgb(h) for _, h in roles]], np.float32)
    mapped = npr.map_palette(img, np.ones(img.shape[:2], np.float32), cap, strength=strength, transfer=0.5)
    return {r: _hex(mapped[0, i]) for i, (r, _) in enumerate(roles)}


def pick_colors(cap: StyleCapsule, seed: int, n: int) -> list[str]:
    """`n` colores de la paleta bien separados en tono y con croma decente (para personaje, enemigos y acentos)."""
    pal = [p for p in cap.palette if p.get("C", 0) > 0.04] or list(cap.palette) or [{"hex": "#3f7fcf", "h": 250, "C": 0.1}]
    r = rng(seed, "pickcolors")
    order = list(r.permutation(len(pal)))
    chosen: list[dict] = []
    for i in order:
        h = pal[i].get("h", 0)
        if all(min(abs(h - c.get("h", 0)), 360 - abs(h - c.get("h", 0))) > 35 for c in chosen):
            chosen.append(pal[i])
        if len(chosen) == n:
            break
    for i in order:                                                       # paleta chica: completar repitiendo
        if len(chosen) >= n:
            break
        chosen.append(pal[i])
    return [c["hex"] for c in chosen]


def contrast_colors(cap: StyleCapsule, env_hexes: list[str], n: int, seed: int) -> list[str]:
    """`n` colores para personajes que se despegan del entorno: primero de la paleta del estilo (los más lejanos al color medio del entorno y con croma),
    y si la paleta no alcanza (estilos casi monocromos), colores sintéticos de tono opuesto y luminosidad contraria."""
    env = np.array([color.rgb_to_oklab(color.hex_to_rgb(h)) for h in env_hexes], np.float32)
    mu = env.mean(0)
    cands = []
    for p in cap.palette:
        lab = np.asarray(p["oklab"], np.float32)
        d = float(np.linalg.norm(lab - mu))
        cands.append((d + 0.6 * float(np.hypot(lab[1], lab[2])), d, p["hex"], lab))
    cands.sort(key=lambda t: -t[0])
    out: list[tuple[str, np.ndarray]] = []
    for _, d, hx, lab in cands:
        if d < 0.14:
            break
        if all(float(np.linalg.norm(lab - o[1])) > 0.09 for o in out):
            out.append((hx, lab))
        if len(out) == n:
            break
    h0 = math.degrees(math.atan2(float(mu[2]), float(mu[1]))) % 360
    i = 0
    while len(out) < n:
        hue = (h0 + 150 + 65 * i + 13 * (seed % 5)) % 360
        L = 0.80 if mu[0] < 0.55 else 0.42
        lab = color.from_oklch(np.array([L, 0.13, hue], np.float32))
        out.append((_hex(color.oklab_to_rgb(lab)), lab))
        i += 1
    return [o[0] for o in out]


def add_rim(img: np.ndarray, rim_hex: str, width: int) -> np.ndarray:
    """Borde de «pegatina» de `width` px alrededor del sprite (se usa solo si el personaje no contrasta con el entorno)."""
    a = img[..., 3] > 0.05
    pad = width + 1
    big = np.pad(img, ((pad, pad), (pad, pad), (0, 0)))
    ab = np.pad(a, pad)
    st = ndi.generate_binary_structure(2, 1 if width <= 1 else 2)
    grown = ndi.binary_dilation(ab, st, iterations=width)
    rim = grown & ~ab
    out = big.copy()
    out[rim, :3] = color.hex_to_rgb(rim_hex)
    out[rim, 3] = 1.0
    return out


def _mean_lab(img: np.ndarray) -> np.ndarray:
    m = img[..., 3] > 0.5
    return color.rgb_to_oklab(img[..., :3][m].mean(0)) if m.any() else np.zeros(3, np.float32)


# ============================================================================================ pintar una escena → RGBA
def _clean_edges(rgba: np.ndarray) -> np.ndarray:
    """El borde suave del alfa trae color de papel mezclado: se reemplaza por el del interior más cercano (sin halos al componer sobre fondos oscuros)."""
    a = rgba[..., 3]
    core = a > 0.97
    if not core.any() or core.all():
        return rgba
    idx = ndi.distance_transform_edt(~core, return_distances=False, return_indices=True)
    out = rgba.copy()
    nearest = rgba[..., :3][idx[0], idx[1]]
    out[..., :3] = np.where((a < 0.97)[..., None], nearest, rgba[..., :3])
    return out


def paint_rgba(scene: Scene, cap: StyleCapsule, *, size: int, seed: int = 0, grid: int | None = None, outline: bool | None = None, broken=None,
               strength: float | None = None, transfer: float | None = None) -> np.ndarray:
    """Escena → imagen RGBA float (H×W×4, alfa recto). `size` = lado del lienzo en modo pinceles; `grid` = celdas por lado en modo píxel.
    `strength`/`transfer`: cuánto se llevan los colores hacia la paleta del estilo (menos = el personaje conserva su color y se lee mejor)."""
    if cap.mode == "pixel":
        spec = pixelart.spec_from_capsule(cap, grid=grid or max(16, size // 6))
        art = pixelart.pixelize(scene, cap, spec, palette_strength=1.0 if strength is None else strength)
        rgb, a = art.rgba(1)
        return np.dstack([rgb, a]).astype(np.float32)
    out = npr.stylize(scene, cap, size=size, bg=None, shadow=False, seed=seed, outline=outline, broken=broken, painted_bg=False, palette_strength=strength,
                      palette_transfer=0.6 if transfer is None else transfer)
    img = np.clip(out.image(), 0, 1).astype(np.float32)
    cover = np.clip(out.canvas.cover * 1.6, 0, 1) if getattr(out.canvas, "cover", None) is not None else 0
    alpha = np.clip(np.maximum(out.mask, cover), 0, 1).astype(np.float32)
    return _clean_edges(np.dstack([img, alpha]))


def _bbox(a: np.ndarray, thr=0.04):
    ys, xs = np.where(a > thr)
    if len(xs) == 0:
        return 0, 0, a.shape[1], a.shape[0]
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


def _fit_group(scenes: list[Scene], margin=0.05) -> list[Scene]:
    """La misma escala y el mismo apoyo (pies abajo, centrado) para todos los cuadros de un personaje."""
    boxes = []
    for sc in scenes:
        m = sdf.render_scene(sc, 192)["mask"] > 0.3
        ys, xs = np.where(m)
        boxes.append((xs.min() / 192, (xs.max() + 1) / 192, ys.min() / 192, (ys.max() + 1) / 192))
    x0, x1 = min(b[0] for b in boxes), max(b[1] for b in boxes)
    y0, y1 = min(b[2] for b in boxes), max(b[3] for b in boxes)
    s = (1 - 2 * margin) / max(x1 - x0, y1 - y0)
    cx = (x0 + x1) / 2
    dx = 0.5 - (s * cx + 0.5 - 0.5 * s)
    dy = (1 - margin) - (s * y1 + 0.5 - 0.5 * s)
    return [sdf.place(sc, s=s, dx=dx, dy=dy) for sc in scenes]


def _crop_group(frames: list[np.ndarray], pad=1) -> list[np.ndarray]:
    boxes = [_bbox(f[..., 3]) for f in frames]
    x0, y0 = min(b[0] for b in boxes), min(b[1] for b in boxes)
    x1, y1 = max(b[2] for b in boxes), max(b[3] for b in boxes)
    H, W = frames[0].shape[:2]
    x0, y0, x1, y1 = max(0, x0 - pad), max(0, y0 - pad), min(W, x1 + pad), min(H, y1 + pad)
    return [f[y0:y1, x0:x1] for f in frames]


def _save(a: np.ndarray, path: Path) -> tuple[int, int]:
    path.parent.mkdir(parents=True, exist_ok=True)
    u8 = np.clip(a * 255 + 0.5, 0, 255).astype(np.uint8)
    u8[..., :3] = np.where(u8[..., 3:4] > 0, u8[..., :3], 0)                  # color neutro donde no hay nada (comprime mejor)
    Image.fromarray(u8, "RGBA").save(path, "PNG", optimize=True)
    return u8.shape[1], u8.shape[0]


def _resize_rgba(a: np.ndarray, k: float) -> np.ndarray:
    """Cambia el tamaño de una imagen RGBA float por el factor `k` (Lanczos, con alfa premultiplicado: sin halos)."""
    u8 = np.clip(a * 255 + 0.5, 0, 255).astype(np.uint8)
    im = Image.fromarray(u8, "RGBA")
    im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
    return np.asarray(im, np.float32) / 255.0


def _scale_for(cap: StyleCapsule, h: int, world_h: float) -> float:
    """Escala con que el juego dibuja un sprite de `h` px de alto para que mida `world_h` px lógicos (entera en modo píxel: los píxeles no se mezclan)."""
    s = world_h / max(1, h)
    return float(max(1, round(s))) if cap.mode == "pixel" else round(s, 4)


# ============================================================================================ escenas propias de juego
def _pal(over=None) -> dict:
    p = dict(builders.DEFAULT_PALETTE)
    p.update(over or {})
    return p


def scene_spikes(over=None) -> Scene:
    """Un módulo de una casilla de ancho (3 púas) que se repite de borde a borde."""
    sc = Scene(palette=_pal(over), meta={"kind": "spikes"})
    for i in range(3):
        sc.add(f"spike{i}", {"type": "poly", "pts": [(i / 3 + 0.01, 0.94), ((i + 1) / 3 - 0.01, 0.94), ((i + 0.5) / 3, 0.22)], "round": 0.01}, "metal" if i % 2 else "stone", z=i, inflate=0.05, spec=0.4, group="spikes")
    sc.add("base", {"type": "rbox", "c": (0.5, 0.95), "size": (1.0, 0.1), "round": 0.0}, "dark", z=-1, inflate=0.0, shade=0.3, group="base")
    return sc


def scene_flag(raised: bool, over=None) -> Scene:
    sc = Scene(palette=_pal(over), meta={"kind": "flag"})
    sc.add("pole", {"type": "rbox", "c": (0.38, 0.52), "size": (0.045, 0.9), "round": 0.02}, "metal", z=0, inflate=0.02, group="pole")
    sc.add("ball", {"type": "circle", "c": (0.38, 0.07), "r": 0.045}, "gold", z=2, inflate=0.04, spec=0.5, group="pole")
    y = 0.14 if raised else 0.62
    sc.add("cloth", {"type": "poly", "pts": [(0.405, y), (0.86, y + 0.12), (0.405, y + 0.26)], "round": 0.015}, "accent" if raised else "stone", z=1, inflate=0.05, group="cloth")
    sc.add("foot", {"type": "ellipse", "c": (0.38, 0.97), "r": (0.14, 0.035)}, "stone", z=-1, inflate=0.03, group="base")
    return sc


def scene_goal(over=None) -> Scene:
    """Portal de llegada: dos pilares, un arco y una gema que brilla en el centro."""
    sc = Scene(palette=_pal(over), meta={"kind": "goal"})
    for nm, x in (("l", 0.22), ("r", 0.78)):
        sc.add("pillar_" + nm, {"type": "rbox", "c": (x, 0.62), "size": (0.14, 0.72), "round": 0.03}, "stone", z=0, inflate=0.06, group="pillar")
        sc.add("cap_" + nm, {"type": "rbox", "c": (x, 0.24), "size": (0.2, 0.08), "round": 0.03}, "metal", z=1, inflate=0.04, group="pillar")
    sc.add("arch", {"type": "rbox", "c": (0.5, 0.2), "size": (0.7, 0.1), "round": 0.05}, "stone", z=2, inflate=0.06, group="arch")
    sc.add("gem", {"type": "poly", "pts": [(0.5, 0.36), (0.6, 0.5), (0.5, 0.68), (0.4, 0.5)], "round": 0.02}, "gem", z=3, inflate=0.07, spec=0.7, group="gem")
    sc.add("floor", {"type": "rbox", "c": (0.5, 0.97), "size": (0.9, 0.05), "round": 0.02}, "dark", z=-1, inflate=0.0, shade=0.4, group="base")
    return sc


def scene_heart(over=None) -> Scene:
    sc = Scene(palette=_pal(over), meta={"kind": "heart"})
    sc.add("l", {"type": "circle", "c": (0.34, 0.38), "r": 0.22}, "accent", z=0, inflate=0.2, spec=0.5, group="heart")
    sc.add("r", {"type": "circle", "c": (0.66, 0.38), "r": 0.22}, "accent", z=0, inflate=0.2, spec=0.5, group="heart")
    sc.add("v", {"type": "poly", "pts": [(0.14, 0.5), (0.86, 0.5), (0.5, 0.92)], "round": 0.05}, "accent", z=0, inflate=0.12, group="heart")
    return sc


def scene_orb(over=None) -> Scene:
    """Mota de luz: esfera brillante con un núcleo claro (para el modo 3D híbrido y la interfaz)."""
    sc = Scene(palette=_pal(over), meta={"kind": "orb"})
    sc.add("glow", {"type": "circle", "c": (0.5, 0.5), "r": 0.42}, "gold", z=0, inflate=0.42, spec=0.8, group="orb")
    sc.add("core", {"type": "circle", "c": (0.42, 0.42), "r": 0.14}, "white", z=1, inflate=0.14, shade=0.2, alpha=0.85, group="orb")
    return sc


def hero_scenes(cap: StyleCapsule, seed: int, over: dict | None = None, colors: list[str] | None = None):
    """Los cuadros del héroe: (nombre, escena, espejar). El ciclo de carrera alterna las poses y sus espejos (de frente, como los personajes chibi)."""
    r = rng(seed, "hero")
    look = dict(hair=str(r.choice(HEROES["hair"])), outfit=str(r.choice(HEROES["outfit"])), hat=HEROES["hat"][int(r.integers(0, len(HEROES["hat"])))],
                cape=bool(r.random() < 0.5), held=None, head_ratio=0.34, build="normal")
    c = colors or pick_colors(cap, seed, 3)
    pal = {"cloth_a": c[0], "pants": c[1], "cape": c[2], "hat": c[0], "cloth_b": c[2]}
    pal.update(over or {})
    pose = lambda p: builders.humanoid({**look, "pose": p}, pal, seed)   # noqa: E731
    frames = [("idle", pose("idle"), False), ("walk", pose("walk"), False), ("run", pose("run"), False), ("walk_m", pose("walk"), True), ("run_m", pose("run"), True),
              ("jump", pose("jump"), False), ("cheer", pose("cheer"), False)]
    return frames, look


def enemy_scene(kind: str, cap: StyleCapsule, seed: int, over: dict | None = None, body: str | None = None) -> Scene:
    c = body or pick_colors(cap, seed + 11, 2)[1]
    if kind in ("slime", "ghost", "bird", "mushroom"):
        return world.blob({"kind": kind, "hue": "body_color"}, {**(over or {}), "body_color": c}, seed)
    return world.creature({"species": kind}, {"fur": c}, seed)


# ============================================================================================ tiles periódicos
def _tile_elements(kind: str, seed: int, pal: dict) -> list[tuple]:
    """Partes de UN tile (coordenadas 0–1 del tile) como (nombre, forma, rol, z, inflate, shade, alpha). Siempre se repiten en 3×3."""
    r = rng(seed, "tile", kind)
    el: list[tuple] = []
    if kind == "earth":
        el.append(("fill", {"type": "rbox", "c": (0.5, 0.5), "size": (1.0, 1.0), "round": 0.0}, "earth", -5, 0.0, 0.0, 1.0))
        for i in range(10):
            x, y, rr = float(r.random()), float(r.random()), float(0.04 + 0.05 * r.random())
            el.append((f"stone{i}", {"type": "ellipse", "c": (x, y), "r": (rr * 1.3, rr)}, "stone" if i % 3 else "wood", i % 4, rr * 0.9, 0.7, 0.9))
            for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, 1), (-1, 1), (1, -1)):    # copias envolventes: lo que sale por un borde entra por el opuesto
                if -rr * 1.4 < x + dx < 1 + rr * 1.4 and -rr * 1.4 < y + dy < 1 + rr * 1.4:
                    el.append((f"stone{i}_w{dx}{dy}", {"type": "ellipse", "c": (x + dx, y + dy), "r": (rr * 1.3, rr)}, "stone" if i % 3 else "wood", i % 4, rr * 0.9, 0.7, 0.9))
        for i in range(14):
            x, y = float(r.random()), float(r.random())
            el.append((f"speck{i}", {"type": "circle", "c": (x, y), "r": 0.012 + 0.012 * float(r.random())}, "dark", 6, 0.0, 0.0, 0.45))
    elif kind == "grass":                      # franja con borde de pasto arriba: periódica solo en x
        el.append(("soil", {"type": "rbox", "c": (0.5, 0.74), "size": (1.0, 0.52), "round": 0.0}, "earth", -5, 0.0, 0.0, 1.0))
        el.append(("turf", {"type": "rbox", "c": (0.5, 0.36), "size": (1.0, 0.28), "round": 0.0}, "grass", -4, 0.0, 0.0, 1.0))
        n = 9
        for i in range(n):
            x = (i + 0.5) / n
            h = 0.12 + 0.07 * float(r.random())
            for dx in (-1, 0, 1):
                el.append((f"blade{i}_{dx}", {"type": "poly", "pts": [(x + dx - 0.055, 0.34), (x + dx + 0.055, 0.34), (x + dx + 0.01 * float(r.normal()), 0.34 - h)], "round": 0.01},
                           "leaf" if i % 2 else "leaf_dark", 2, 0.03, 0.8, 1.0))
        for i in range(5):
            x = float(r.random())
            for dx in (-1, 0, 1):
                el.append((f"drip{i}_{dx}", {"type": "ellipse", "c": (x + dx, 0.5 + 0.02 * float(r.random())), "r": (0.05, 0.035 + 0.02 * float(r.random()))}, "grass", -3, 0.0, 0.0, 1.0))
        for i in range(6):
            x, y = float(r.random()), 0.62 + 0.3 * float(r.random())
            for dx in (-1, 0, 1):
                el.append((f"pebble{i}_{dx}", {"type": "ellipse", "c": (x + dx, y), "r": (0.05, 0.035)}, "stone", 1, 0.03, 0.7, 0.9))
    elif kind == "plank":                      # losa flotante: madera con canto claro arriba, periódica en x
        el.append(("body", {"type": "rbox", "c": (0.5, 0.5), "size": (1.0, 0.36), "round": 0.0}, "stone", -5, 0.0, 0.0, 1.0))
        el.append(("rim", {"type": "rbox", "c": (0.5, 0.375), "size": (1.0, 0.11), "round": 0.0}, "grass", -4, 0.0, 0.0, 1.0))
        for i in range(2):
            x = 0.25 + 0.5 * i
            for dx in (-1, 0, 1):
                el.append((f"nail{i}_{dx}", {"type": "circle", "c": (x + dx, 0.54), "r": 0.022}, "metal", 2, 0.02, 0.6, 1.0))
        el.append(("seam", {"type": "rbox", "c": (0.5, 0.62), "size": (1.0, 0.012), "round": 0.0}, "dark", 1, 0.0, 0.0, 0.4))
    elif kind == "meadow":                     # pradera: pasto con matas y manchas más claras, periódica en x e y (suelo del modo híbrido)
        el.append(("fill", {"type": "rbox", "c": (0.5, 0.5), "size": (1.0, 1.0), "round": 0.0}, "grass", -5, 0.0, 0.0, 1.0))
        wrap = ((0, 0), (-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, 1), (-1, 1), (1, -1))
        for i in range(7):
            x, y, rr = float(r.random()), float(r.random()), float(0.09 + 0.07 * r.random())
            for dx, dy in wrap:
                if -rr * 1.5 < x + dx < 1 + rr * 1.5 and -rr * 1.5 < y + dy < 1 + rr * 1.5:
                    el.append((f"patch{i}_{dx}{dy}", {"type": "ellipse", "c": (x + dx, y + dy), "r": (rr * 1.4, rr)}, "leaf" if i % 2 else "leaf_dark", -3, 0.0, 0.0, 0.32))
        for i in range(34):
            x, y, hh = float(r.random()), float(r.random()), float(0.05 + 0.05 * r.random())
            for dx, dy in wrap:
                if -0.08 < x + dx < 1.08 and -0.02 < y + dy < 1.12:
                    el.append((f"blade{i}_{dx}{dy}", {"type": "poly", "pts": [(x + dx - 0.028, y + dy), (x + dx + 0.028, y + dy), (x + dx + 0.012 * float(r.normal()), y + dy - hh)], "round": 0.008},
                               "leaf" if i % 3 else "leaf_dark", 1 + i % 3, 0.015, 0.8, 0.9))
        for i in range(5):
            x, y = float(r.random()), float(r.random())
            for dx, dy in wrap:
                if -0.05 < x + dx < 1.05 and -0.05 < y + dy < 1.05:
                    el.append((f"flower{i}_{dx}{dy}", {"type": "circle", "c": (x + dx, y + dy), "r": 0.018}, "gold" if i % 2 else "white", 5, 0.01, 0.5, 0.95))
    elif kind == "sand":                       # arena: relleno con ondas suaves y guijarros (el color de fondo se pasa en `over["earth"]`)
        el.append(("fill", {"type": "rbox", "c": (0.5, 0.5), "size": (1.0, 1.0), "round": 0.0}, "earth", -5, 0.0, 0.0, 1.0))
        wrap = ((0, 0), (-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, 1), (-1, 1), (1, -1))
        for i in range(6):
            x, y = float(r.random()), float(r.random())
            for dx, dy in wrap:
                if -0.3 < x + dx < 1.3 and -0.1 < y + dy < 1.1:
                    el.append((f"ripple{i}_{dx}{dy}", {"type": "ellipse", "c": (x + dx, y + dy), "r": (0.22, 0.012)}, "dark", 0, 0.0, 0.0, 0.18))
        for i in range(9):
            x, y, rr = float(r.random()), float(r.random()), float(0.012 + 0.014 * r.random())
            for dx, dy in wrap:
                if -0.05 < x + dx < 1.05 and -0.05 < y + dy < 1.05:
                    el.append((f"pebble{i}_{dx}{dy}", {"type": "ellipse", "c": (x + dx, y + dy), "r": (rr * 1.3, rr)}, "stone", 2, rr * 0.7, 0.6, 0.85))
    elif kind == "rock":
        el.append(("fill", {"type": "rbox", "c": (0.5, 0.5), "size": (1.0, 1.0), "round": 0.0}, "stone", -5, 0.0, 0.0, 1.0))
        for i in range(9):
            x, y, rr = float(r.random()), float(r.random()), float(0.07 + 0.08 * r.random())
            for dx, dy in ((0, 0), (-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, 1), (-1, 1), (1, -1)):
                if -rr * 1.5 < x + dx < 1 + rr * 1.5 and -rr * 1.5 < y + dy < 1 + rr * 1.5:
                    el.append((f"chunk{i}_{dx}{dy}", {"type": "ellipse", "c": (x + dx, y + dy), "r": (rr * 1.2, rr)}, "stone" if i % 2 else "metal", i % 3, rr * 0.8, 0.8, 0.6))
    elif kind == "bark":
        el.append(("fill", {"type": "rbox", "c": (0.5, 0.5), "size": (1.0, 1.0), "round": 0.0}, "wood", -5, 0.0, 0.0, 1.0))
        for i in range(7):
            x = (i + 0.5) / 7 + 0.02 * float(r.normal())
            for dx in (-1, 0, 1):
                el.append((f"ridge{i}_{dx}", {"type": "rbox", "c": (x + dx, 0.5), "size": (0.045, 1.0), "round": 0.02}, "dark" if i % 2 else "earth", 1, 0.03, 0.6, 0.55))
    elif kind == "leaf":
        el.append(("fill", {"type": "rbox", "c": (0.5, 0.5), "size": (1.0, 1.0), "round": 0.0}, "leaf", -5, 0.0, 0.0, 1.0))
        for i in range(11):
            x, y = float(r.random()), float(r.random())
            for dx, dy in ((0, 0), (-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, 1), (-1, 1), (1, -1)):
                if -0.2 < x + dx < 1.2 and -0.2 < y + dy < 1.2:
                    el.append((f"lobe{i}_{dx}{dy}", {"type": "ellipse", "c": (x + dx, y + dy), "r": (0.11, 0.075), "rot": float(r.random() * 180)}, "leaf_dark" if i % 2 else "grass", i % 3, 0.06, 0.8, 0.7))
    else:
        raise KeyError(kind)
    return el


def render_tile(kind: str, cap: StyleCapsule, *, cells: int, px: int, seed: int, over=None, rows: tuple[float, float] | None = None, arrange: str = "xy") -> np.ndarray:
    """Tile periódico RGBA. `px`: lado final (modo pinceles); `cells`: celdas por lado (modo píxel). `rows`: franja vertical (0–1) a recortar (tiras)."""
    pal = _pal(over)
    el = _tile_elements(kind, seed, pal)
    sc = Scene(palette=pal, meta={"kind": "tile", "tile": kind})
    base = Scene(palette=pal)
    for (nm, shp, role, z, inflate, shade, alpha) in el:
        base.add(nm, shp, role, z=z, inflate=inflate, shade=shade, alpha=alpha, group="tile")
    jj = range(3) if arrange == "xy" else (1,)
    for i in range(3):
        for j in jj:
            sc.parts.extend(sdf.place(base, s=1 / 3, dx=(i - 1) / 3, dy=(j - 1) / 3, z_offset=0).parts)
    if cap.mode == "pixel":
        img = paint_rgba(sc, cap, size=px * 3, seed=seed, grid=cells * 3)
    else:
        img = paint_rgba(sc, cap, size=px * 3, seed=seed, outline=False, broken=0.25)
    H = img.shape[0]
    t = H // 3
    out = img[t:2 * t, t:2 * t]
    if rows is not None:
        out = out[int(rows[0] * t):int(rows[1] * t)]
    return out


# ============================================================================================ fondos
def _circ(c, r) -> dict:
    return {"type": "circle", "c": (float(c[0]), float(c[1])), "r": float(r)}


def _bg_scene(kind: str, seed: int, pal: dict) -> Scene:
    """Capa de fondo periódica en x (una vuelta ocupa todo el ancho de la escena; lo que cruza un borde se repite en el opuesto).
    cloud = nubes altas · far = colinas lejanas · mid = bosque bajo apoyado en la línea de suelo (borde inferior de la escena)."""
    r = rng(seed, "bg", kind)
    sc = Scene(palette=pal, meta={"kind": "bg", "layer": kind})
    if kind == "cloud":
        n = 3
        for i in range(n):
            x, y, k = (i + 0.5) / n + 0.04 * float(r.normal()), 0.44 + 0.05 * float(r.random()) + 0.03 * (i % 2), 0.5 + 0.3 * float(r.random())
            for dx in (-1, 0, 1):
                items = [{"type": "ellipse", "c": (x + dx, y), "r": (0.11 * k, 0.045 * k)}, {"type": "ellipse", "c": (x + dx - 0.05 * k, y - 0.03 * k), "r": (0.06 * k, 0.05 * k)},
                         {"type": "ellipse", "c": (x + dx + 0.05 * k, y - 0.025 * k), "r": (0.07 * k, 0.05 * k)}]
                sc.add(f"cloud{i}_{dx}", {"type": "union", "k": 0.05 * k, "items": items}, "white", z=i, inflate=0.04, shade=0.4, alpha=0.92, group="clouds")
    elif kind == "far":
        n = 4
        for i in range(n):
            cx, rx, ry = (i + 0.5) / n + 0.03 * float(r.normal()), 0.2 + 0.1 * float(r.random()), 0.27 + 0.1 * float(r.random())
            for dx in (-1, 0, 1):
                sc.add(f"hill{i}_{dx}", {"type": "ellipse", "c": (cx + dx, 1.06), "r": (rx, ry)}, "leaf_dark" if i % 2 else "stone", z=i, inflate=0.07, shade=0.35, alpha=1.0, group="hills")
    else:
        for i in range(4):                                                       # lomas bajas que unen el bosque con el suelo
            cx = (i + 0.5) / 4 + 0.03 * float(r.normal())
            for dx in (-1, 0, 1):
                sc.add(f"mound{i}_{dx}", {"type": "ellipse", "c": (cx + dx, 1.045), "r": (0.18 + 0.05 * float(r.random()), 0.07)}, "leaf_dark" if i % 2 else "leaf", z=i, inflate=0.04, shade=0.4, alpha=1.0, group="mounds")
        n = 5
        for i in range(n):
            x = (i + 0.5) / n + 0.025 * float(r.normal())
            H = 0.2 + 0.07 * float(r.random())                                    # alto del árbol (fracción del lienzo)
            for dx in (-1, 0, 1):
                X = x + dx
                sc.add(f"trunk{i}_{dx}", {"type": "rbox", "c": (X, 1.0 - 0.27 * H), "size": (0.03 + 0.03 * H, 0.62 * H), "round": 0.008}, "wood", z=10, inflate=0.02, shade=0.5, group="trunk")
                if i % 5 in (1, 3):                                               # pino: tres pisos
                    for t_, (w, y0) in enumerate([(0.30, 0.20), (0.24, 0.42), (0.17, 0.64)]):
                        sc.add(f"tier{i}_{dx}_{t_}", {"type": "poly", "pts": [(X - w * H, 1 - y0 * H), (X + w * H, 1 - y0 * H), (X, 1 - (y0 + 0.36) * H)], "round": 0.012}, "leaf_dark" if t_ % 2 == 0 else "leaf",
                               z=12 + t_, inflate=0.05, shade=0.5, group="canopy")
                else:                                                             # árbol redondo: copa de cuatro círculos
                    R = 0.3 * H
                    items = [_circ((X - 0.6 * R, 1 - 0.62 * H), R), _circ((X + 0.6 * R, 1 - 0.62 * H), R), _circ((X, 1 - 0.8 * H), 1.08 * R), _circ((X, 1 - 0.5 * H), 0.9 * R)]
                    sc.add(f"canopy{i}_{dx}", {"type": "union", "k": 0.025, "items": items}, "leaf" if i % 2 == 0 else "leaf_dark", z=14, inflate=R * 0.9, shade=0.6, group="canopy")
        for i in range(3):                                                        # arbustos entre los árboles
            x = (i + 0.5) / 3 + 0.1 + 0.03 * float(r.normal())
            for dx in (-1, 0, 1):
                items = [_circ((x + dx - 0.022, 0.975), 0.026), _circ((x + dx + 0.022, 0.975), 0.026), _circ((x + dx, 0.958), 0.03)]
                sc.add(f"bush{i}_{dx}", {"type": "union", "k": 0.02, "items": items}, "leaf" if i % 2 else "leaf_dark", z=20, inflate=0.03, shade=0.5, group="bush")
    return sc


def render_bg_layer(kind: str, cap: StyleCapsule, *, seed: int, px: int, cells: int, over=None) -> np.ndarray:
    """Capa RGBA. Las colinas y el bosque quedan apoyados en el borde inferior; las nubes se recortan por todos lados."""
    pal = _pal(over)
    sc = _bg_scene(kind, seed, pal)
    img = paint_rgba(sc, cap, size=px, seed=seed, grid=cells, outline=False, broken=0.2) if cap.mode != "pixel" else paint_rgba(sc, cap, size=px, seed=seed, grid=cells)
    x0, y0, x1, y1 = _bbox(img[..., 3], 0.04)
    return img[max(0, y0 - 1):(min(img.shape[0], y1 + 1) if kind == "cloud" else img.shape[0]), :]


def render_sky(cap: StyleCapsule, *, seed: int, w: int, h: int, top: str, bottom: str, cells: int | None = None) -> np.ndarray:
    """Cielo en degradado, pintado con las pinceladas del estilo (o en bandas de píxel)."""
    tgt = world.sky(w, h, top, bottom)
    if cap.mode == "pixel":
        spec = pixelart.spec_from_capsule(cap, grid=cells or 56)
        art = pixelart.pixelize_image(tgt, cap, spec, palette_strength=0.4)
        rgb, a = art.rgba(1)
        return np.dstack([rgb, np.ones_like(a)]).astype(np.float32)
    dna = painter.PainterDNA.from_dict({**cap.dna().to_dict(), "n_layers": 2, "seed": seed, "palette": None, "palette_strength": 0.0, "jitter_color": 0.004, "threshold": 8.0})   # cielo calmo: sin saltos de matiz
    pt = painter.paint_image(tgt, dna, bg=tuple(float(v) for v in tgt.mean((0, 1))))
    img = np.clip(pt.image(), 0, 1).astype(np.float32)
    img = 0.4 * img + 0.6 * tgt.astype(np.float32)             # se ve la pincelada pero sin escalones: el cielo es fondo, no protagonista
    return np.dstack([img, np.ones(img.shape[:2], np.float32)])


# ============================================================================================ el juego completo
def _world_heights(mode_dim: str) -> dict:
    return {"hero": 112, "walker": 58, "flyer": 58, "coin": 40, "gem": 48, "heart": 38, "orb": 40, "spikes": 36, "flag": 150, "goal": 190, "tree": 240, "bush": 70, "rock": 58, "flower": 44}


def build_kit(cap: StyleCapsule | None, out_dir, *, seed: int = 7, dimension: str = "2d", palette=None, progress=None, quick: bool = False) -> dict:
    """Pinta todo el arte del juego en `out_dir/art/` y devuelve el informe (también lo guarda como `data/art.json`). `quick`: tamaños chicos (pruebas)."""
    out = Path(out_dir)
    art_dir = out / "art"
    art_dir.mkdir(parents=True, exist_ok=True)
    cap = cap or default_capsule(palette)
    t_all = time.time()
    pxl = cap.mode == "pixel"
    q = 0.5 if quick else 1.0
    pal_roles = style_palette(cap)
    pal_over = {k: pal_roles[k] for k in ("grass", "earth", "leaf", "leaf_dark", "stone", "wood", "metal", "accent", "gold", "gem", "sky", "water", "dark", "white")}
    wh = _world_heights(dimension)
    env_hexes = [pal_roles[k] for k in ("grass", "earth", "leaf", "stone", "sky")]
    env_lab = np.mean([color.rgb_to_oklab(color.hex_to_rgb(h)) for h in env_hexes], 0)
    c_hero = contrast_colors(cap, env_hexes, 3, seed)
    c_foe = contrast_colors(cap, env_hexes + [c_hero[0]], 1, seed + 5)[0]
    haze = _hex(np.clip(np.asarray(color.hex_to_rgb(pal_roles["sky"])) * 0.45 + 0.55, 0, 1))
    kit: dict = {"mode": cap.mode, "style": cap.name, "tile": TILE, "pixel": pxl, "sprites": {}, "tiles": {}, "layers": {}, "palette": pal_roles, "seconds": {}, "legibility": {}}
    steps = {"3d": ("hero", "items", "icon"), "hybrid": ("hero", "enemies", "items", "terrain", "sky", "icon")}.get(dimension, ("hero", "enemies", "items", "tiles", "background", "icon"))
    step_i = [0]

    def tick(msg):
        step_i[0] += 1
        if progress:
            progress(step_i[0] / (len(steps) + 1), msg)

    def sprite_group(name: str, frames: list[tuple[str, Scene, bool]], world_h: float, size: int, grid: int, *, fit=True, seed_=0, strength=None, check=False):
        """Pinta los cuadros de un sprite. `check`: mide el contraste con el entorno y, si es bajo, agrega un borde de «pegatina» (la legibilidad manda sobre el estilo)."""
        t0 = time.time()
        scenes = [f[1] for f in frames]
        if fit:
            scenes = _fit_group(scenes)
        def paint(grid_):
            out_imgs, cache = [], {}
            for (nm, sc0, mirror), sc in zip(frames, scenes):
                if id(sc0) not in cache:
                    cache[id(sc0)] = paint_rgba(sc, cap, size=size, seed=seed + seed_, grid=grid_, strength=strength, transfer=0.35 if strength is not None else None)
                im = cache[id(sc0)]
                out_imgs.append(im[:, ::-1].copy() if mirror else im)
            return _crop_group(out_imgs)

        imgs = paint(grid)
        if pxl:                                                           # mismo tamaño de píxel en todo el juego: se ajusta la grilla hasta que mida lo que debe
            want = max(6, round(world_h / PS))
            for _ in range(3):
                have = imgs[0].shape[0]
                if abs(have - want) <= 1:
                    break
                grid = max(8, round(grid * want / have))
                imgs = paint(grid)
        info = {"frames": {}, "world_h": world_h}
        if check:
            de = float(np.linalg.norm(_mean_lab(imgs[0]) - env_lab))
            info["contrast_oklab"] = round(de, 3)
            kit["legibility"][name] = {"contrast_oklab": round(de, 3), "rim": False}
            if de < 0.16:
                rim_hex = "#fffbee" if env_lab[0] < 0.62 else "#1b1722"
                imgs = [add_rim(im, rim_hex, 1 if (pxl or im.shape[0] < 80) else max(2, im.shape[0] // 70)) for im in imgs]
                kit["legibility"][name]["rim"] = True
        if not pxl and imgs[0].shape[0] > 2.2 * world_h:                 # 2× del tamaño en pantalla: nítido y sin parpadeo al moverse
            imgs = [_resize_rgba(im, 2.0 * world_h / imgs[0].shape[0]) for im in imgs]
        info["scale"] = float(PS) if pxl else _scale_for(cap, imgs[0].shape[0], world_h)
        for (nm, _, _), im in zip(frames, imgs):
            f = art_dir / f"{name}_{nm}.png"
            _save(im, f)
            info["frames"][nm] = f"art/{f.name}"
        info["w"], info["h"] = int(imgs[0].shape[1]), int(imgs[0].shape[0])
        if pxl:
            info["world_h"] = info["h"] * PS                                # alto real en pantalla
        kit["sprites"][name] = info
        kit["seconds"][name] = round(time.time() - t0, 2)

    S = lambda v: int(v * q)    # noqa: E731
    # ---- héroe
    tick("Pintando al héroe…")
    frames, look = hero_scenes(cap, seed, {k: pal_over[k] for k in ("skin",) if k in pal_over}, colors=c_hero)
    kit["hero_look"] = look
    sprite_group("hero", frames, wh["hero"], size=S(320), grid=36 if not quick else 28, seed_=1, strength=0.45, check=True)
    # ---- enemigos
    if "enemies" in steps:
        tick("Pintando a los enemigos…")
        r = rng(seed, "enemies")
        ground = str(r.choice(["slime", "mushroom"]))
        fly = str(r.choice(["bird", "ghost"]))
        kit["enemies"] = {"walker": ground, "flyer": fly}
        sprite_group("walker", [("a", enemy_scene(ground, cap, seed, pal_over, c_foe), False)], wh["walker"], size=S(224), grid=24 if not quick else 20, seed_=2, strength=0.45, check=True)
        sprite_group("flyer", [("a", enemy_scene(fly, cap, seed, pal_over, c_foe), False)], wh["flyer"], size=S(224), grid=24 if not quick else 20, seed_=3, strength=0.45, check=True)
    # ---- objetos
    tick("Pintando objetos…")
    sprite_group("coin", [("a", world.prop({"kind": "coin"}, pal_over, seed), False)], wh["coin"], size=S(128), grid=16, seed_=4, strength=0.5)
    sprite_group("gem", [("a", world.prop({"kind": "gem"}, pal_over, seed), False)], wh["gem"], size=S(128), grid=18, seed_=5, strength=0.5)
    sprite_group("heart", [("a", scene_heart(pal_over), False)], wh["heart"], size=S(112), grid=14, seed_=6, strength=0.5)
    sprite_group("orb", [("a", scene_orb(pal_over), False)], wh["orb"], size=S(128), grid=16, seed_=7, strength=0.5)
    if dimension != "3d":
        sprite_group("flag", [("off", scene_flag(False, pal_over), False), ("on", scene_flag(True, pal_over), False)], wh["flag"], size=S(224), grid=26, seed_=8, fit=False, strength=0.5)
        sprite_group("goal", [("a", scene_goal(pal_over), False)], wh["goal"], size=S(256), grid=30, seed_=9, fit=False, strength=0.5)
        for k in ("tree", "bush", "rock", "flower"):
            sprite_group(k, [("a", world.prop({"kind": k}, pal_over, seed), False)], wh[k], size=S(224 if k == "tree" else 160), grid=28 if k == "tree" else 18, seed_=10)
    # ---- tiles
    if "tiles" in steps:
        tick("Pintando el suelo…")
        t0 = time.time()
        T = S(128)
        cells = round(2 * TILE / PS) if pxl else (24 if not quick else 16)
        defs = {"earth": dict(arrange="xy"), "grass": dict(arrange="x", rows=(0.12, 1.0)), "plank": dict(arrange="x", rows=(0.30, 0.70))}
        for kind, kw in defs.items():
            img = render_tile(kind, cap, cells=cells, px=T, seed=seed + 20, over=pal_over, **kw)
            f = art_dir / f"tile_{kind}.png"
            w, h = _save(img, f)
            cov = img[..., 3].mean(1)
            surface = int(np.argmax(cov >= 0.6)) if kind != "earth" else 0
            kit["tiles"][kind] = {"file": f"art/{f.name}", "w": w, "h": h, "scale": float(PS) if pxl else _scale_for(cap, w, TILE * 2), "period": w * PS if pxl else TILE * 2, "surface": surface}
        kit["seconds"]["tiles"] = round(time.time() - t0, 2)
    # ---- fondos
    if "terrain" in steps:
        tick("Pintando el terreno…")
        t0 = time.time()
        T = S(256)
        cells = 96 if pxl else (32 if not quick else 20)
        meters = 4.0 if pxl else 5.0
        sand_hex = _hex(np.clip(np.asarray(color.hex_to_rgb(pal_roles["earth"])) * 0.3 + np.asarray(color.hex_to_rgb(pal_roles["gold"])) * 0.3 + 0.4, 0, 1))
        for kind, ov in (("meadow", {}), ("rock", {}), ("sand", {"earth": sand_hex})):
            img = render_tile(kind, cap, cells=cells, px=T, seed=seed + 40, over={**pal_over, **ov})
            f = art_dir / f"tile_{kind}.png"
            w, h = _save(img, f)
            kit["tiles"][kind] = {"file": f"art/{f.name}", "w": w, "h": h, "meters": meters, "scale": 1.0, "period": w}
        kit["seconds"]["terrain"] = round(time.time() - t0, 2)
    if "background" in steps or "sky" in steps:
        tick("Pintando el fondo…")
        t0 = time.time()
        sky_ps = 4 * PS if pxl else 1
        sky = render_sky(cap, seed=seed + 30, w=S(448) if not pxl else 1280 // sky_ps, h=S(252) if not pxl else 720 // sky_ps, top=pal_roles["sky"], bottom=haze, cells=56 if not pxl else 1280 // sky_ps)
        w, h = _save(sky, art_dir / "bg_sky.png")
        kit["layers"]["sky"] = {"file": "art/bg_sky.png", "w": w, "h": h, "scale": float(sky_ps) if pxl else _scale_for(cap, w, 1280)}
        for kind, mist, period in (("cloud", 0.6, 1500), ("far", 0.55, 1200), ("mid", 0.28, 1000))[:1 if dimension == "hybrid" else 3]:
            over = dict(pal_over)
            if kind == "cloud":
                over["white"] = haze
            if pxl:                                                       # bruma: los colores se acercan al cielo ANTES de elegir la entrada de la paleta
                hz = np.asarray(color.hex_to_rgb(haze), np.float32)
                over = {k: _hex(np.asarray(color.hex_to_rgb(v), np.float32) * (1 - mist) + hz * mist) for k, v in over.items()}
            lay = render_bg_layer(kind, cap, seed=seed + 31, px=S(1152), cells=round(period / PS) if pxl else 96, over=over)
            if not pxl:                                                   # perspectiva atmosférica: lo lejano se aclara hacia el color del cielo (así el personaje se despega)
                if mist > 0:
                    hz = np.asarray(color.hex_to_rgb(haze), np.float32)
                    lay = np.dstack([lay[..., :3] * (1 - mist) + hz * mist, lay[..., 3]])
                lay = _resize_rgba(lay, period / lay.shape[1])          # 1 px de imagen = 1 px del mundo (sin submuestreo en el juego)
            w, h = _save(lay, art_dir / f"bg_{kind}.png")
            kit["layers"][kind] = {"file": f"art/bg_{kind}.png", "w": w, "h": h, "scale": float(PS) if pxl else _scale_for(cap, w, period), "period": w * PS if pxl else period, "mist": mist}
            if kind != "cloud":
                row = lay[-2:]
                m = row[..., 3] > 0.5
                kit["layers"][kind]["fill"] = _hex(row[..., :3][m].mean(0)) if m.any() else pal_roles["leaf_dark"]
        kit["seconds"]["background"] = round(time.time() - t0, 2)
    # ---- ícono
    tick("Pintando el ícono…")
    hero = Image.open(art_dir / "hero_idle.png").convert("RGBA")
    bgc = tuple(int(c * 255) for c in color.hex_to_rgb(pal_roles["sky"])) + (255,)
    ico = Image.new("RGBA", (512, 512), bgc)
    k = min(420 / hero.width, 440 / hero.height)
    hh = hero.resize((max(1, int(hero.width * k)), max(1, int(hero.height * k))), Image.NEAREST if pxl else Image.LANCZOS)
    ico.alpha_composite(hh, ((512 - hh.width) // 2, 512 - hh.height - 36))
    ico.save(art_dir / "icon.png", "PNG", optimize=True)
    kit["icon"] = "art/icon.png"
    kit["seconds"]["total"] = round(time.time() - t_all, 2)
    (out / "data").mkdir(exist_ok=True)
    (out / "data" / "art.json").write_text(json.dumps(kit, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return kit


def contact_sheet(art_dir, out_png, cols=8, cell=160, bg=(64, 66, 78)) -> Path:
    """Hoja de contacto de todo el arte (para MIRARLO): se guarda como evidencia."""
    files = sorted(Path(art_dir).glob("*.png"))
    rows = math.ceil(len(files) / cols)
    sheet = Image.new("RGB", (cols * cell, rows * cell), bg)
    for i, f in enumerate(files):
        im = Image.open(f).convert("RGBA")
        k = min((cell - 8) / im.width, (cell - 8) / im.height)
        im = im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.NEAREST if im.width < 100 else Image.LANCZOS)
        tile = Image.new("RGBA", (cell, cell), bg + (255,))
        tile.alpha_composite(im, ((cell - im.width) // 2, (cell - im.height) // 2))
        sheet.paste(tile.convert("RGB"), ((i % cols) * cell, (i // cols) * cell))
    Path(out_png).parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_png)
    return Path(out_png)
