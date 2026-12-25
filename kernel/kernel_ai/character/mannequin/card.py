"""Ficha de diseño del personaje: lo ÚNICO que el generador conoce de un personaje.

Es un JSON chico (≤ 8 KB) con números, palabras de una lista y colores hexadecimales. No puede llevar píxeles: `normalize` descarta lo que no
esté en el esquema, limita rangos y rechaza cualquier cosa que haga pasar la ficha de ese tamaño. Por eso un personaje dibujado a partir de una
ficha no puede ser un recorte de nadie: el generador nunca recibe una imagen."""
from __future__ import annotations

import copy
import hashlib
import json

import numpy as np
import re

VERSION = 1
MAX_BYTES = 8192
HEX = re.compile(r"^#[0-9a-fA-F]{6}$")

TOPS = ("none", "tank", "tshirt", "shirt", "blouse", "hoodie", "jacket", "coat", "vest", "armor", "dress", "uniform")
SLEEVES = ("none", "short", "three_quarter", "long")
HEMS = ("waist", "hip", "thigh", "knee", "ankle")
BOTTOMS = ("none", "pants", "shorts", "skirt", "leggings", "cargo")
FEET = ("bare", "shoes", "sneakers", "boots", "boots_tall", "heels", "sandals")
HATS = ("none", "cowboy", "cap", "beanie", "helmet", "hood", "beret", "bandana", "headband", "sunhat")
HAIRS = ("bald", "buzz", "short", "medium", "long", "wavy_long", "bob", "ponytail", "bun", "braid", "spiky", "curly", "mohawk", "pigtails")
HANDS = ("bare", "gloves", "fingerless")
GEARS = ("pistol", "revolver", "rifle", "shotgun", "knife", "sword", "staff", "bow", "shield", "torch", "backpack", "pouch", "holster", "badge", "scarf",
         "gas_mask", "goggles", "shoulder_pads", "knee_pads", "bottle", "bag", "bandolier", "cape", "necklace", "earrings", "glasses", "mask")
SLOTS = ("hand_r", "hand_l", "hip_r", "hip_l", "thigh_r", "thigh_l", "back", "chest", "neck", "head", "face", "shoulders", "knees", "waist", "ears", "belt")
EXPRS = ("neutral", "smile", "grin", "worried", "scared", "angry", "sad", "surprised", "smirk", "closed", "serious", "shout")
EYES = ("open", "closed", "glow", "hidden", "narrow", "big")
VIEWS = ("front", "3q", "side")

# ruta -> (mínimo, máximo, valor por defecto) para los números
NUM = {
    "body": {"heads": (4.0, 9.0, 7.4), "legs": (0.42, 0.58, 0.53), "shoulders": (0.14, 0.34, 0.23), "waist": (0.10, 0.28, 0.16), "hips": (0.13, 0.30, 0.19),
             "build": (0.6, 1.7, 1.0), "arm_len": (0.7, 1.3, 1.0), "neck": (0.4, 1.8, 1.0), "head_w": (0.7, 1.4, 1.0), "hand": (0.6, 1.6, 1.0),
             "foot": (0.6, 1.5, 1.0), "bust": (0.0, 1.0, 0.0)},
    "face": {"eye_size": (0.5, 1.8, 1.0), "eye_sep": (0.7, 1.4, 1.0), "eye_y": (-0.3, 0.3, 0.0), "brow_w": (0.4, 2.0, 1.0), "brow_tilt": (-1.0, 1.0, 0.0),
             "nose": (0.4, 1.8, 1.0), "mouth": (0.5, 1.6, 1.0), "jaw": (0.7, 1.3, 1.0), "cheek": (0.0, 1.0, 0.0), "freckles": (0.0, 1.0, 0.0)},
    "hair": {"length": (0.3, 1.6, 1.0), "volume": (0.6, 1.6, 1.0)},
    "hat": {"brim": (0.5, 1.6, 1.0)},
    "top": {"fit": (0.0, 1.0, 0.5)},
    "bottom": {"flare": (0.0, 1.0, 0.3)},
}
COLORS = {
    "skin": "#e6b995", "face.eye_color": "#4a6a8a", "face.brow": "#5a4426", "face.lip": "#b8665f", "face.glow": "#ff2a2a",
    "hair.color": "#4a3320", "hair.color2": "#6a4a2c", "hat.color": "#8a6a4a", "hat.band": "#3a2a1c", "top.color": "#4a6a8a", "top.color2": "#2e3a4a",
    "top.trim": "#d8c070", "bottom.color": "#2c2f3a", "bottom.color2": "#1e2028", "feet.color": "#4a3324", "feet.sole": "#241812", "hands.color": "#2a2a2a",
    "belt.color": "#4a3324", "belt.buckle": "#d8b040", "outline": "#1d1a24",
}
ENUMS = {"top.kind": TOPS, "top.sleeve": SLEEVES, "top.hem": HEMS, "bottom.kind": BOTTOMS, "feet.kind": FEET, "hat.kind": HATS, "hair.style": HAIRS,
         "hands.kind": HANDS, "face.expr": EXPRS, "face.eyes": EYES, "view": VIEWS}
DEFAULT_ENUM = {"top.kind": "tshirt", "top.sleeve": "short", "top.hem": "hip", "bottom.kind": "pants", "feet.kind": "shoes", "hat.kind": "none",
                "hair.style": "short", "hands.kind": "bare", "face.expr": "neutral", "face.eyes": "open", "view": "front"}
BOOLS = {"top.collar": True, "belt.on": False, "top.open": False, "bottom.cuffs": False, "face.lashes": False}
GEAR_NUM = {"size": (0.5, 1.6, 1.0)}


def _get(d, path, default=None):
    for p in path.split("."):
        if not isinstance(d, dict) or p not in d:
            return default
        d = d[p]
    return d


def _set(d, path, v):
    ks = path.split(".")
    for k in ks[:-1]:
        d = d.setdefault(k, {})
    d[ks[-1]] = v


def default_card() -> dict:
    return normalize({})


def _num(v, lo, hi, dflt):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return dflt
    if x != x or x in (float("inf"), float("-inf")):
        return dflt
    return round(min(max(x, lo), hi), 4)


def _color(v, dflt):
    return v.lower() if isinstance(v, str) and HEX.match(v) else dflt


def _name(v, dflt=""):
    if not isinstance(v, str):
        return dflt
    return re.sub(r"[^\w .\-áéíóúñÁÉÍÓÚÑüÜ]", "", v)[:60].strip() or dflt


def normalize(card: dict | None) -> dict:
    """Devuelve una ficha limpia: solo claves del esquema, números dentro de rango, palabras de la lista y colores `#rrggbb`. Falla si pesa > 8 KB."""
    src = card if isinstance(card, dict) else {}
    out: dict = {"v": VERSION, "name": _name(src.get("name"), "Personaje")}
    for grp, items in NUM.items():
        g = src.get(grp) if isinstance(src.get(grp), dict) else {}
        for k, (lo, hi, dflt) in items.items():
            _set(out, f"{grp}.{k}", _num(g.get(k), lo, hi, dflt))
    for path, dflt in COLORS.items():
        _set(out, path, _color(_get(src, path), dflt))
    for path, allowed in ENUMS.items():
        v = _get(src, path)
        _set(out, path, v if v in allowed else DEFAULT_ENUM[path])
    for path, dflt in BOOLS.items():
        v = _get(src, path)
        _set(out, path, bool(v) if isinstance(v, (bool, int)) else dflt)
    for path in ("face.eye_color", "face.brow", "face.lip"):
        pass
    gear = []
    for g in (src.get("gear") if isinstance(src.get("gear"), list) else [])[:10]:
        if not isinstance(g, dict) or g.get("kind") not in GEARS:
            continue
        gear.append({"kind": g["kind"], "slot": g.get("slot") if g.get("slot") in SLOTS else "belt", "color": _color(g.get("color"), "#4a4036"),
                     "color2": _color(g.get("color2"), "#9aa0a6"), "size": _num(g.get("size"), *GEAR_NUM["size"])})
    out["gear"] = gear
    out["notes"] = [(_name(n, "")[:40]) for n in (src.get("notes") if isinstance(src.get("notes"), list) else [])[:6] if isinstance(n, str)]
    blob = json.dumps(out, ensure_ascii=False, separators=(",", ":"))
    if len(blob.encode("utf-8")) > MAX_BYTES:
        raise ValueError("la ficha de diseño pesa más de 8 KB: no puede llevar imágenes")
    return out


def digest(card: dict) -> str:
    return hashlib.sha256(json.dumps(normalize(card), sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]


def hex_rgb(h: str):
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (1, 3, 5))


def rgb_hex(c) -> str:
    return "#%02x%02x%02x" % tuple(int(round(min(max(float(v), 0.0), 1.0) * 255)) for v in c[:3])


def role_colors(card: dict) -> dict:
    """Rol de color -> sRGB (0..1). Los roles de cada pieza de equipo se llaman `g0`, `g0b`, `g1`, ..."""
    c = normalize(card)
    r = {"skin": c["skin"], "hair": c["hair"]["color"], "hair2": c["hair"]["color2"], "eye": c["face"]["eye_color"], "brow": c["face"]["brow"],
         "lip": c["face"]["lip"], "glow": c["face"]["glow"], "white": "#f4f1ea", "hat": c["hat"]["color"], "hat2": c["hat"]["band"],
         "top": c["top"]["color"], "top2": c["top"]["color2"], "trim": c["top"]["trim"], "bottom": c["bottom"]["color"], "bottom2": c["bottom"]["color2"],
         "boots": c["feet"]["color"], "sole": c["feet"]["sole"], "gloves": c["hands"]["color"], "belt": c["belt"]["color"], "buckle": c["belt"]["buckle"],
         "metal": "#8c929a", "grip": "#2a2622", "dark": "#1a1820", "flash": "#fff0b8"}
    for i, g in enumerate(c["gear"]):
        r[f"g{i}"], r[f"g{i}b"] = g["color"], g["color2"]
    out = {k: hex_rgb(v) for k, v in r.items()}
    _legible_weapons(c, out)
    return out


ARMED = ("pistol", "revolver", "rifle", "shotgun", "knife", "sword")
SEPARATION = {"metal": 0.12, "body": 0.07}       # diferencia mínima de luminosidad entre el arma y la ropa que la rodea (0 = igual, 1 = negro contra blanco)


def _lum(c) -> float:
    return 0.2126 * float(c[0]) + 0.7152 * float(c[1]) + 0.0722 * float(c[2])


def _separate(L0: float, others, gap: float) -> float:
    """Luminosidad más cercana a `L0` que se aleja `gap` de todas las de `others`. Un arma oscura solo puede aclararse (el metal sube; no se hunde en lo negro)
    y una clara solo oscurecerse. Si no hay ninguna, queda como está."""
    if all(abs(L0 - o) >= gap for o in others):
        return L0
    grid = np.arange(0.04, 0.60, 0.01)
    grid = grid[grid >= L0] if L0 < 0.35 else (grid[grid <= L0] if L0 > 0.60 else grid)
    ok = [x for x in grid if all(abs(x - o) >= gap for o in others)]
    return float(min(ok, key=lambda x: abs(x - L0))) if ok else L0


def _legible_weapons(c: dict, out: dict) -> None:
    """Regla de dibujo (no toca la ficha): un arma negra sobre ropa negra no se ve, y el arma suele ser lo que más dice del personaje. El metal y el cuerpo del arma se
    llevan lo justo para separarse de la ropa vecina (torso, pantalón, guantes); si ya se distinguen, no cambian."""
    near = [_lum(out[k]) for k in ("top", "top2", "bottom", "gloves") if k in out]
    for i, g in enumerate(c["gear"]):
        if g["kind"] not in ARMED:
            continue
        for role, gap in ((f"g{i}b", SEPARATION["metal"]), (f"g{i}", SEPARATION["body"])):
            col = np.asarray(out[role], np.float32)
            L0 = _lum(col)
            L1 = _separate(L0, near + ([_lum(out[f"g{i}b"])] if role == f"g{i}" else []), gap)
            if abs(L1 - L0) > 1e-4:
                out[role] = tuple(float(x) for x in np.clip(col + (L1 - L0), 0.0, 1.0))


def gloss_roles(card: dict) -> dict:
    c = normalize(card)
    g = {"metal": 0.9, "buckle": 0.8, "eye": 0.5, "boots": 0.12, "sole": 0.05, "lip": 0.12, "skin": 0.05, "glow": 0.6, "white": 0.2}
    for i, it in enumerate(c["gear"]):
        if it["kind"] in ("pistol", "revolver", "rifle", "shotgun", "knife", "sword"):
            g[f"g{i}b"] = 0.9
    return g


def diff(a: dict, b: dict, prefix="") -> list:
    """Lista de rutas que cambian entre dos fichas (para mostrar «qué se modificó» sin inventar nada)."""
    out = []
    a, b = normalize(a), normalize(b)

    def walk(x, y, p):
        if isinstance(x, dict) and isinstance(y, dict):
            for k in sorted(set(x) | set(y)):
                walk(x.get(k), y.get(k), f"{p}{k}.")
        elif x != y:
            out.append(p[:-1])

    walk(a, b, prefix)
    return out


def copy_card(card: dict) -> dict:
    return copy.deepcopy(normalize(card))
