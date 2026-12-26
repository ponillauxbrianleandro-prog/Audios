"""AssetSpec / EnvSpec → Scene (partes SDF con roles de color). Une el parser con los constructores paramétricos."""
from __future__ import annotations

import numpy as np

from ..render import builders, sdf, world
from ..vision import color
from .parser import AssetSpec, EnvSpec

HUMAN_ROLES = {"hair": "hair", "skin": "skin", "outfit": "cloth_a", "cape": "cape", "hat": "hat", "boots": "boots", "eyes": "eye", "blade": "metal", "pants": "pants"}
PROP_ROLES = {"tree": ["leaf", "leaf_dark"], "pine": ["leaf_dark", "leaf"], "bush": ["leaf", "leaf_dark"], "rock": ["stone"], "house": ["accent"], "chest": ["wood"],
              "potion": ["accent"], "coin": ["gold"], "gem": ["gem"], "crate": ["wood"], "flower": ["accent"], "cloud": ["white"], "sword": ["metal"]}
BIOME_LOOK = {   # (cielo arriba, cielo abajo, color suelo, props)
    "meadow": ("#7fc4f0", "#e9f6ff", "#6bb552", ["tree", "bush", "flower"]), "forest": ("#7fb6d9", "#d7ecde", "#4f9d4a", ["tree", "pine", "bush", "tree"]),
    "jungle": ("#6fc0b0", "#cdeed0", "#2f8f5b", ["tree", "bush", "tree"]), "desert": ("#f2c27a", "#fbe7bf", "#d9b36a", ["rock", "rock"]),
    "snow": ("#b9cde6", "#f1f6fb", "#e8f0f7", ["pine", "pine", "rock"]), "beach": ("#8fd0ee", "#f4f1dc", "#e8d79c", ["rock", "bush"]),
    "mountain": ("#8fb5dc", "#e4eef7", "#7f9a79", ["rock", "pine", "rock"]), "castle": ("#9fb8dc", "#efe6d6", "#7fa86a", ["house", "tree"]),
    "cave": ("#2d2a3a", "#4a4560", "#5a5568", ["rock", "rock", "gem"]), "village": ("#8cc6ee", "#f3efe2", "#79b25e", ["house", "tree", "flower"]),
    "city": ("#a7bfd8", "#e8e4dc", "#8a8f98", ["house", "house"]), "dungeon": ("#26232f", "#3b3547", "#5d5868", ["crate", "chest", "rock"]),
    "space": ("#0b0d24", "#2a2150", "#44405a", ["rock", "gem"]), "volcano": ("#7a3b2e", "#f0a45a", "#4a3b3a", ["rock", "rock"]), "swamp": ("#7d9a7a", "#c9d6b2", "#5f7b4a", ["tree", "bush"]),
    "": ("#7fc4f0", "#e9f6ff", "#6bb552", ["tree", "bush"]),
}


def _tint(hex_, time, mood):
    lab = color.rgb_to_oklab(color.hex_to_rgb(hex_))
    L, C, h = [float(v) for v in color.to_oklch(lab)]
    if time == "night":
        L, C, h = L * 0.42, C * 0.7, h + 0.5 * (((265 - h + 180) % 360) - 180)
    elif time == "sunset":
        L, C, h = L * 0.92, C * 1.2, h + 0.25 * (((40 - h + 180) % 360) - 180)
    elif time == "dawn":
        L, C, h = L * 0.96, C * 0.9, h + 0.2 * (((20 - h + 180) % 360) - 180)
    if "dark" in mood or "storm" in mood:
        L, C = L * 0.7, C * 0.7
    return color.rgb_to_hex(color.oklab_to_rgb(color.from_oklch(np.array([min(L, 0.98), max(C, 0.0), h], np.float32))))


def build_scene(spec: AssetSpec, seed=0) -> sdf.Scene:
    pal = {}
    if spec.kind == "humanoid":
        for k, v in spec.colors.items():
            if k in HUMAN_ROLES:
                pal[HUMAN_ROLES[k]] = v
        params = {k: v for k, v in spec.params.items() if k in ("hair", "outfit", "held", "hat", "build", "pose", "cape", "eyes", "mouth", "head_ratio", "held_hand", "scale")}
        if "outfit" in spec.colors and "pants" not in spec.colors:
            pal["pants"] = spec.colors["outfit"]
        return builders.humanoid(params, pal, seed)
    if spec.kind == "creature":
        if "fur" in spec.colors:
            pal["fur"] = spec.colors["fur"]
            lab = color.rgb_to_oklab(color.hex_to_rgb(spec.colors["fur"]))
            pal["fur_light"] = color.rgb_to_hex(color.oklab_to_rgb(lab + np.array([0.18, -0.02, 0.0], np.float32)))
        return world.creature({"species": spec.params.get("species", "fox")}, pal, seed)
    if spec.kind == "blob":
        p = {"kind": spec.params.get("kind", "slime")}
        if "body" in spec.colors:
            pal["body_color"] = spec.colors["body"]
            p["hue"] = "body_color"
        return world.blob(p, pal, seed)
    k = spec.params.get("kind", "tree")
    if "main" in spec.colors:
        roles = PROP_ROLES.get(k, [])
        for i, r in enumerate(roles):
            lab = color.rgb_to_oklab(color.hex_to_rgb(spec.colors["main"]))
            pal[r] = spec.colors["main"] if i == 0 else color.rgb_to_hex(color.oklab_to_rgb(lab - np.array([0.12, 0.0, 0.0], np.float32)))
    return world.prop({"kind": k}, pal, seed)


# Elementos de paisaje que se reparten en varias copias (cantidad, escala mín–máx, desplazamiento vertical mín–máx: más abajo = más cerca). El resto (casa, cofre…) aparece una vez.
SCATTER = {"tree": (3, 0.38, 0.62, 0.06, 0.16), "pine": (3, 0.36, 0.6, 0.06, 0.16), "bush": (3, 0.22, 0.34, 0.14, 0.24), "rock": (3, 0.16, 0.3, 0.16, 0.26),
           "flower": (8, 0.2, 0.32, 0.14, 0.26), "cloud": (2, 0.3, 0.5, -0.2, -0.05)}


def _scatter_props(kinds, r):
    """-> [(tipo, escala, dx, dy)] ordenado de lejos a cerca. Cada tipo se reparte en franjas parejas de ancho con una sacudida (nunca todos en el mismo lugar), y las copias
    de un mismo tipo varían de tamaño; los tipos sin entrada en SCATTER van una sola vez, repartidos como siempre."""
    uniq = list(dict.fromkeys(kinds))[:6]
    out = []
    for i, k in enumerate(uniq):
        n, s0, s1, d0, d1 = SCATTER.get(k, (1, 0.35, 0.6, 0.1, 0.22))
        for j in range(n):
            if n == 1:
                dx = -0.34 + 0.68 * (i + 0.5) / max(1, len(uniq)) + r.uniform(-0.04, 0.04)
            else:
                dx = -0.4 + 0.8 * (j + r.uniform(0.15, 0.85)) / n
            out.append((k, float(r.uniform(s0, s1)), float(dx), float(r.uniform(d0, d1))))
    return sorted(out, key=lambda t: t[3])


def build_env(env: EnvSpec, size=512, seed=0):
    """-> (Scene del suelo y props, fondo RGB del cielo). El suelo y los props quedan en 2D, listos para pintarse con cualquier estilo.
    Árboles, flores, arbustos, rocas y nubes salen en varias copias (un «prado con flores» no es una sola flor gigante)."""
    top, bottom, ground_c, props = BIOME_LOOK.get(env.biome or "", BIOME_LOOK[""])
    top, bottom = env.colors.get("sky", top), env.colors.get("sky", bottom) if env.colors.get("sky") else bottom
    ground_c = env.colors.get("ground", ground_c)
    t = lambda h: _tint(h, env.time, env.mood)
    pal = {"grass": t(ground_c), "leaf": t(ground_c), "leaf_dark": _tint(ground_c, "night", []) if env.time == "night" else t(_dark(ground_c)), "earth": t(_dark(ground_c, 0.18))}
    sc = world.ground(pal, level=0.8 if env.biome not in ("cave", "dungeon") else 0.84, seed=seed)
    objs = list(env.props) or props
    r = np.random.default_rng(seed)
    parts = [sc]
    for i, (k, s, dx, dy) in enumerate(_scatter_props(objs, r)):
        parts.append(sdf.place(world.prop({"kind": k}, {"leaf": pal["leaf"], "leaf_dark": pal["leaf_dark"]}, seed + i), s=s, dx=dx, dy=dy))
    scene = sdf.merge(*parts)
    return scene, world.sky(size, size, t(top), t(bottom))


def _dark(hex_, d=0.14):
    lab = color.rgb_to_oklab(color.hex_to_rgb(hex_))
    return color.rgb_to_hex(color.oklab_to_rgb(lab - np.array([d, 0.0, 0.0], np.float32)))
