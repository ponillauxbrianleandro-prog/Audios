"""Generador de estilos sintéticos con ETIQUETA CONOCIDA: se muestrea un ADN de pincelada + una paleta + una escena, se pinta con el
pintor de Kernel y se guarda la imagen junto con los parámetros que la produjeron. Sirve para entrenar y MEDIR (con estilos y escenas
no vistos) los modelos que estiman el ADN a partir de una imagen. Nada de esto usa modelos generativos de imágenes."""
from __future__ import annotations

import math

import numpy as np

from ..artistic import npr
from ..artistic.capsule import StyleCapsule
from ..core.rng import rng
from ..render import builders, sdf, world
from ..vision import color

BRUSHES = ["oil_bristle", "flat_bristle", "dry_brush", "gouache", "round_soft", "pencil", "charcoal", "marker"]
MODES = ["painterly", "smooth", "flat", "cel"]
# parámetros continuos que se estiman (y su escala): (nombre, min, max, log?)
TARGETS = [("radius_max", 0.02, 0.085, True), ("radius_min", 0.003, 0.03, True), ("max_len", 2.5, 12.0, True),
           ("curvature", 0.5, 0.92, False), ("jitter_color", 0.0, 0.03, False), ("alpha", 0.7, 1.0, False), ("threshold", 2.0, 7.0, True)]


def norm_target(name, v):
    for n, lo, hi, lg in TARGETS:
        if n == name:
            v = float(np.clip(v, lo, hi))
            return (math.log(v / lo) / math.log(hi / lo)) if lg else (v - lo) / (hi - lo)
    raise KeyError(name)


def denorm_target(name, t):
    for n, lo, hi, lg in TARGETS:
        if n == name:
            t = float(np.clip(t, 0, 1))
            return lo * (hi / lo) ** t if lg else lo + t * (hi - lo)
    raise KeyError(name)


def sample_palette(r, n=None):
    n = n or int(r.integers(4, 8))
    h0 = float(r.uniform(0, 360))
    scheme = r.choice(["analogous", "complementary", "triadic", "mono"])
    offs = {"analogous": [0, 25, -25, 50, -50], "complementary": [0, 180, 15, 195, -15], "triadic": [0, 120, 240, 10, 130],
            "mono": [0, 6, -6, 12, -12]}[scheme]
    key = float(r.uniform(0.45, 0.8))
    chroma = float(r.uniform(0.03, 0.16))
    cols = []
    for i in range(n):
        h = (h0 + offs[i % len(offs)] + r.normal(0, 4)) % 360
        L = float(np.clip(key + r.normal(0, 0.17) + (0.1 if i == 0 else 0), 0.18, 0.92))
        C = float(np.clip(chroma * r.uniform(0.5, 1.4), 0.01, 0.2))
        lab = color.from_oklch(np.array([L, C, h], np.float32))
        rgb = color.oklab_to_rgb(lab)
        cols.append({"hex": color.rgb_to_hex(rgb), "oklab": [float(x) for x in lab], "weight": float(r.uniform(0.5, 1.5)), "L": L, "C": C, "h": h})
    w = sum(c["weight"] for c in cols)
    for c in cols:
        c["weight"] /= w
    paper = color.rgb_to_hex(color.oklab_to_rgb(color.from_oklch(np.array([float(r.uniform(0.9, 0.97)), float(r.uniform(0.0, 0.03)), h0], np.float32))))
    return cols, paper


def sample_style(r):
    """-> (StyleCapsule, etiquetas). Las etiquetas son EXACTAMENTE los parámetros con los que se pintará."""
    mode = str(r.choice(MODES, p=[0.5, 0.2, 0.15, 0.15]))
    rmax = float(math.exp(r.uniform(math.log(0.022), math.log(0.082))))
    rmin = float(np.clip(rmax * r.uniform(0.1, 0.45), 0.0035, 0.028))
    dna = dict(radius_max=rmax, radius_min=min(rmin, rmax * 0.6), max_len=float(math.exp(r.uniform(math.log(2.5), math.log(11.0)))),
               curvature=float(r.uniform(0.5, 0.92)), jitter_color=float(r.uniform(0.0, 0.03)), alpha=float(r.uniform(0.75, 1.0)),
               threshold=float(math.exp(r.uniform(math.log(2.5), math.log(6.5)))), seed=int(r.integers(1 << 30)))
    dna["alpha_fine"] = min(dna["alpha"], 0.9)
    dna["min_len"] = max(1.5, 0.3 * dna["max_len"])
    dna["n_layers"] = int(np.clip(round(math.log2(dna["radius_max"] / dna["radius_min"])) + 1, 3, 6))
    if mode == "painterly":
        brush = str(r.choice(["oil_bristle", "flat_bristle", "dry_brush", "charcoal", "pencil"], p=[0.35, 0.25, 0.2, 0.1, 0.1]))
    elif mode == "smooth":
        brush = "round_soft"
    else:
        brush = str(r.choice(["gouache", "marker"], p=[0.7, 0.3]))
        dna.update(alpha=1.0, alpha_fine=1.0, jitter_color=min(dna["jitter_color"], 0.004), underpaint_brush=None, n_layers=min(dna["n_layers"], 4))
    dna["brush"] = brush
    if r.random() < 0.25:
        dna.update(orientation="fixed", fixed_angle=float(r.uniform(0, math.pi)))
    pal, paper = sample_palette(r)
    cap = StyleCapsule(name="sintetico", mode=mode, palette=pal, paper=paper,
                       tone={"light_azimuth_deg": float(r.uniform(0, 360)), "light_known": True, "bands": 0 if mode in ("painterly", "smooth") else int(r.integers(2, 4)),
                             "contrast": 0.5, "softness": 0.5, "shadow_hue_shift_deg": 0.0, "rim": 0.0},
                       line={"outlined": mode in ("cel", "line") and bool(r.random() < 0.7), "thickness_rel": float(r.uniform(0.008, 0.03)), "color": "#241c28",
                             "colored": False, "variation": 0.3},
                       stroke={"dna": dna, "stats": {}})
    labels = {"mode": MODES.index(mode), "brush": BRUSHES.index(brush) if brush in BRUSHES else -1, "dna": dna}
    return cap, labels


def sample_scene(r):
    """Escena neutra aleatoria (personaje, criatura o props) con su fondo plano."""
    kind = str(r.choice(["human", "creature", "props", "blob"], p=[0.35, 0.25, 0.25, 0.15]))
    if kind == "human":
        sc = builders.humanoid({"pose": str(r.choice(list(builders.POSES))), "hair": str(r.choice(["short", "long", "spiky", "ponytail", "bald", "bob"])),
                                "outfit": str(r.choice(["tunic", "robe", "armor", "dress", "overalls"])),
                                "held": r.choice([None, "sword", "staff", "shield", "torch"]), "build": str(r.choice(["slim", "normal", "stocky"]))})
    elif kind == "creature":
        sc = world.creature({"species": str(r.choice(world.CREATURES)) if hasattr(world, "CREATURES") else "fox"})
    elif kind == "blob":
        sc = world.blob({"kind": str(r.choice(world.BLOBS))})
    else:
        parts = []
        for i in range(int(r.integers(1, 4))):
            parts.append(sdf.place(world.prop({"kind": str(r.choice(["tree", "pine", "bush", "rock", "house", "chest", "potion", "gem", "crate", "flower"]))}),
                                   s=float(r.uniform(0.35, 0.8)), dx=float(r.uniform(-0.25, 0.25)), dy=float(r.uniform(-0.05, 0.2))))
        sc = sdf.merge(*parts)
    if kind != "props" and r.random() < 0.35:
        sc = sdf.merge(world.ground(level=float(r.uniform(0.72, 0.86))), sdf.place(sc, s=float(r.uniform(0.6, 0.95)), dy=0.08))
    return sc, kind


def render_sample(seed, side=128):
    """-> (imagen uint8 HxWx3, etiquetas dict). Totalmente determinista en `seed`."""
    r = rng(seed, "synth")
    cap, labels = sample_style(r)
    sc, kind = sample_scene(r)
    out = npr.stylize(sc, cap, size=side, seed=int(r.integers(1 << 20)), shadow=bool(r.random() < 0.5), time_budget=20.0)
    img = (np.clip(out.image(), 0, 1) * 255 + 0.5).astype(np.uint8)
    labels = {**labels, "scene": kind, "palette": [c["hex"] for c in cap.palette], "paper": cap.paper, "seed": int(seed)}
    return img, labels
