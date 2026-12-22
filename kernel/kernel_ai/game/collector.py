"""Arquetipo «coleccionista» (simulador de progresión con compañeros, huevos, zonas y renacer): DATOS del juego a partir de una especificación.

La LÓGICA vive en Luau (plantilla `templates/roblox_collector`, probada con Lune); acá solo se generan los datos: contenido (zonas, mejoras,
compañeros, huevos, curvas), tema visual (paleta de la cápsula de estilo) y textos. Misma semilla + misma paleta → mismo juego, byte por byte."""
from __future__ import annotations

import itertools
import re

import numpy as np

from ..core.rng import rng
from ..vision import color
from .spec import GameSpec

RARITIES = [("common", "Común", "Common", (205, 205, 215)), ("uncommon", "Poco común", "Uncommon", (110, 215, 130)), ("rare", "Rara", "Rare", (90, 150, 255)),
            ("epic", "Épica", "Epic", (190, 100, 255)), ("legendary", "Legendaria", "Legendary", (255, 190, 60)), ("mythic", "Mítica", "Mythic", (255, 90, 150))]
ZONE_IDS = ["meadow", "caves", "peaks", "isles"]
# Matiz con el que «suena» cada zona (pasto, cristal violeta, hielo, cielo cálido): la paleta aprendida tiñe el mundo, pero un prado tiene que leerse como prado.
ZONE_HUE_ANCHOR = {"meadow": 135.0, "caves": 285.0, "peaks": 215.0, "isles": 25.0}
ZONE_HUE_PULL = 0.55          # cuánto se acerca el matiz de cada zona al de su ancla (0 = solo la paleta, 1 = solo el ancla)
LEAF_HUE = 140.0              # matiz de una hoja: el follaje de cada zona se acerca a él en un 65 % (un árbol es verde aunque la isla sea de otro color)
WORLD_CHROMA_FLOOR = 0.85     # la intensidad de los colores del MUNDO no baja de acá aunque la paleta sea apagada; la interfaz sigue a la paleta tal cual
SHAPES = ["fox", "bunny", "cat", "bird", "jelly", "dragon", "round", "star"]
LADDER = [0, 0, 1, 1, 2, 3, 4, 5]          # rareza de cada uno de los 8 compañeros de una zona
EGG_WEIGHTS = {0: 38.0, 1: 25.0, 2: 20.0, 3: 10.0, 4: 5.5, 5: 1.5}
SPECIES = {"fox": ("Zorro", "Fox"), "bunny": ("Conejo", "Bunny"), "cat": ("Gato", "Cat"), "bird": ("Pájaro", "Bird"), "jelly": ("Medusa", "Jelly"),
           "dragon": ("Dragón", "Dragon"), "round": ("Bola", "Blob"), "star": ("Estrella", "Star")}

# Léxico del tema: 4 zonas en orden de progresión (nombre es/en + adornos que el mundo sabe construir) y epítetos de compañeros por zona.
THEMES = {
    "luz": {
        "title": ("Jardín de Luz", "Garden of Light"), "motes": ("motas de luz", "light motes"), "lantern": ("Farol del Alba", "Dawn Lantern"),
        "zones": [(("Prado Brillante", "Bright Meadow"), ["tree", "flower", "rock", "mushroom"]), (("Cuevas de Cristal", "Crystal Caves"), ["crystal", "mushroom", "rock"]),
                  (("Cumbres Heladas", "Frozen Peaks"), ["pine", "crystal", "rock"]), (("Islas del Cielo", "Sky Isles"), ["cloud", "flower", "crystal", "tree"])],
        "epithets": [["Brote", "Pétalo", "Trébol", "Rocío", "Miel", "Alba"], ["Geoda", "Eco", "Cuarzo", "Brillo", "Lumbre", "Gruta"],
                     ["Escarcha", "Nevisca", "Copo", "Aurora", "Hielo", "Cierzo"], ["Nimbo", "Brisa", "Celeste", "Estrella", "Cometa", "Zafiro"]],
        "epithets_en": [["Sprout", "Petal", "Clover", "Dew", "Honey", "Dawn"], ["Geode", "Echo", "Quartz", "Gleam", "Ember", "Grotto"],
                        ["Frost", "Flurry", "Flake", "Aurora", "Ice", "Gale"], ["Nimbus", "Breeze", "Azure", "Star", "Comet", "Sapphire"]],
    },
}

TUNING = {"bagBase": 24, "bagPerLevel": 14, "walkSpeed": 18, "speedPerLevel": 1.0, "magnetBase": 7.0, "magnetPerLevel": 1.6, "moteRespawn": 4.0, "motesPerZone": 34,
          "moteValue": 1, "bagCost": [22, 1.30, 30], "speedCost": [80, 1.34, 15], "magnetCost": [60, 1.32, 20], "valueCost": [45, 1.29, 60], "luckCost": [250, 1.45, 20],
          "eggCoins": [120, 1500, 18000, 220000], "gemEgg": 30, "rebirthBase": 22000, "rebirthGrowth": [200.0, 58.0, 2.5, 1.6, 2.2], "rebirthMult": 0.5, "valuePerLevel": 0.25,
          "zoneCost": [0, 700, 25000, 400000], "zoneRebirths": [0, 0, 1, 2], "wispBase": 0.08, "passiveFactor": 0.35, "pityAt": 25, "gemPityAt": 8,
          "rarityMult": [1.0, 1.7, 3.0, 5.5, 10.0, 20.0], "zoneValue": [1.0, 2.5, 6.0, 15.0], "zoneWisp": [1.0, 2.0, 4.0, 8.0], "fusionTier": [1, 1.8, 3.2],
          "startTickets": 1}


def _is_number(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and np.isfinite(v)


def validate_tuning(tuning) -> list[str]:
    """Errores del afinado de equilibrio: cifras que no existen (una errata no puede ignorarse en silencio) o con otra forma que la de fábrica."""
    if not isinstance(tuning, dict):
        return ["tuning: tiene que ser un diccionario {cifra: valor}"]
    errs = []
    for key, value in tuning.items():
        if key not in TUNING:
            errs.append(f"tuning.{key}: cifra desconocida (existen: {', '.join(sorted(TUNING))})")
        elif isinstance(TUNING[key], list):
            if not isinstance(value, list) or len(value) != len(TUNING[key]) or not all(_is_number(x) for x in value):
                errs.append(f"tuning.{key}: tiene que ser una lista de {len(TUNING[key])} números")
        elif not _is_number(value):
            errs.append(f"tuning.{key}: tiene que ser un número finito")
    return errs


# ───────────────────────────────────────────────────────────── color
def _rgb255(lch) -> list[int]:
    lab = color.from_oklch(np.asarray(lch, np.float32))
    return [int(round(float(v) * 255)) for v in np.clip(color.oklab_to_rgb(lab), 0, 1)]


def _hex_lch(hx: str) -> list[float]:
    lab = color.rgb_to_oklab(color.hex_to_rgb(hx.lstrip("#")))
    return [float(v) for v in color.to_oklch(lab)]


def _rgb_lch(rgb255) -> list[float]:
    return [float(v) for v in color.to_oklch(color.rgb_to_oklab(np.asarray(rgb255, np.float32) / 255.0))]


def _wcag(rgb) -> float:
    """Luminancia relativa (WCAG 2.x) de un color sRGB 0–255."""
    c = np.asarray(rgb, np.float64) / 255.0
    lin = np.where(c <= 0.03928, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return float(0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2])


def contrast(a, b) -> float:
    """Relación de contraste WCAG entre dos colores sRGB 0–255 (1 = iguales, 21 = blanco sobre negro)."""
    hi, lo = sorted((_wcag(a), _wcag(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def _fit(lch, against, ratio: float, lighter: bool) -> list[int]:
    """Color OKLCH (L, C, h) movido en luminosidad hasta tener al menos `ratio` de contraste con `against`, más claro (`lighter`) o más oscuro."""
    lum, chroma, hue = float(lch[0]), float(lch[1]), float(lch[2])
    rgb = _rgb255([lum, chroma, hue])
    for _ in range(90):
        rgb = _rgb255([lum, chroma, hue])
        if contrast(rgb, against) >= ratio:
            break
        lum = min(0.98, lum + 0.01) if lighter else max(0.04, lum - 0.01)
    return rgb


def palette_roles(spec: GameSpec) -> dict:
    """Roles que el juego toma de la paleta aprendida: matiz base, intensidad media, color más oscuro/claro y acento. Sin paleta usa una cálida por defecto."""
    pal = spec.palette_entries() or [{"hex": "#d9a65a", "weight": 1.0}, {"hex": "#4a3a5c", "weight": 0.6}, {"hex": "#f4e6c8", "weight": 0.5}]
    lch = [_hex_lch(p["hex"]) for p in pal]
    w = np.array([max(float(p.get("weight", 1.0)), 0.01) for p in pal])
    chroma = np.array([c[1] for c in lch])
    accent_i = int(np.argmax(chroma * (0.4 + 0.6 * w / w.max())))
    dark_i = int(np.argmin([c[0] for c in lch]))
    light_i = int(np.argmax([c[0] for c in lch]))
    mean_c = float(np.average(chroma, weights=w))
    hue = lch[accent_i][2] if chroma[accent_i] > 0.03 else 75.0
    return {"hue": float(hue), "k": float(np.clip(mean_c / 0.09, 0.6, 1.4)), "dark": lch[dark_i], "light": lch[light_i], "accent": lch[accent_i], "n": len(pal)}


def _hdiff(a: float, b: float) -> float:
    """Diferencia angular con signo a − b en (−180, 180]."""
    return (float(a) - float(b) + 180.0) % 360.0 - 180.0


def zone_hues(h0: float) -> dict:
    """Matiz de cada zona: las cuatro rotaciones de la paleta (h0, +75, +185, +270) se reparten entre las zonas de modo que cada una quede lo más cerca posible de su ancla
    (la mejor de las 24 permutaciones; en un empate gana la primera, así el resultado es siempre el mismo) y después se acercan un poco más a ella."""
    rot = [float(h0) % 360.0, (h0 + 75.0) % 360.0, (h0 + 185.0) % 360.0, (h0 + 270.0) % 360.0]
    best = min(itertools.permutations(range(4)), key=lambda p: sum(abs(_hdiff(rot[p[i]], ZONE_HUE_ANCHOR[z])) for i, z in enumerate(ZONE_IDS)))
    return {z: (rot[best[i]] + ZONE_HUE_PULL * _hdiff(ZONE_HUE_ANCHOR[z], rot[best[i]])) % 360.0 for i, z in enumerate(ZONE_IDS)}


def build_theme(spec: GameSpec) -> dict:
    """Interfaz, iluminación, isla central y una paleta por zona (indexadas por id), todo derivado de la paleta de la cápsula con rotaciones de matiz en OKLCH."""
    r = palette_roles(spec)
    h0, k = r["hue"], r["k"]
    text = [250, 247, 242]
    ui = {"bg": _rgb255([min(r["dark"][0], 0.24), min(r["dark"][1], 0.05) + 0.015, h0]), "panel": _rgb255([0.31, 0.05 * k, h0]), "panel2": _rgb255([0.38, 0.06 * k, h0]),
          "stroke": _rgb255([0.62, 0.09 * k, h0]), "text": text, "sub": [200, 196, 205], "good": _rgb255([0.78, 0.17, 150])}
    # Fondos de botón con texto claro encima (≥ 3.6:1 en la parte más clara del degradado) y colores de texto sobre los paneles oscuros (≥ 4.5:1).
    ui["accent"] = _fit([0.78, min(0.16 * k, 0.19), (h0 + 15) % 360], text, 3.6, lighter=False)
    ui["accent2"] = _fit([0.74, min(0.15 * k, 0.18), (h0 + 150) % 360], text, 3.6, lighter=False)
    ui["bad"] = _fit([0.66, 0.2, 25], text, 3.6, lighter=False)
    ui["good"] = _fit(_rgb_lch(ui["good"]), ui["panel"], 4.5, lighter=True)
    ui["sub"] = _fit(_rgb_lch(ui["sub"]), ui["panel"], 4.5, lighter=True)
    kz = max(k, WORLD_CHROMA_FLOOR)
    hues = zone_hues(h0)
    lights, chromas = [0.66, 0.52, 0.84, 0.78], [0.12, 0.09, 0.04, 0.10]
    zones = {}
    for i, zid in enumerate(ZONE_IDS):
        h, l, c = hues[zid], lights[i], chromas[i] * kz
        zones[zid] = {"ground": _rgb255([l, c, h]), "rim": _rgb255([l * 0.7, c * 0.7, (h + 20) % 360]), "accent": _fit([0.8, min(0.17 * kz, 0.2), (h + 110) % 360], ui["panel"], 4.5, lighter=True),
                      "foliage": _rgb255([l * 0.88, min(c * 1.3, 0.16), (h + 0.65 * _hdiff(LEAF_HUE, h) - 8) % 360]), "trunk": _rgb255([0.38, 0.05, 55]), "glow": _rgb255([0.9, min(0.14 * kz, 0.17), (h + 55) % 360]),
                      "crystal": _rgb255([0.72, min(0.17 * kz, 0.19), (h + 110) % 360])}     # cristales, dinteles y barandas: color con cuerpo que brilla (el «acento» es casi blanco, para texto)
    light = r["light"]
    sky_h = (245.0 + 0.3 * _hdiff(h0, 245.0)) % 360.0                      # cielo azul teñido un poco hacia la paleta
    glow_h = (40.0 + 0.35 * _hdiff(h0, 40.0)) % 360.0                      # el resplandor del sol, cálido, teñido hacia la paleta
    lighting = {"ClockTime": 16.2, "Brightness": 2.6, "Ambient": _rgb255([0.55, 0.05 * k, h0]), "OutdoorAmbient": _rgb255([0.62, 0.06 * k, h0]), "ColorShift_Top": _rgb255([min(light[0], 0.95), min(light[1], 0.1), light[2]]),
                "ExposureCompensation": 0.1, "EnvironmentDiffuseScale": 0.6, "EnvironmentSpecularScale": 0.5,
                "Atmosphere": {"Density": 0.32, "Offset": 0.2, "Color": _rgb255([0.84, 0.05 * kz, sky_h]), "Decay": _rgb255([0.72, 0.11 * kz, glow_h]), "Glare": 0.25, "Haze": 1.2},
                "Bloom": {"Intensity": 0.45, "Size": 28, "Threshold": 1.0}, "ColorCorrection": {"Brightness": 0.02, "Contrast": 0.1, "Saturation": 0.18, "TintColor": [255, 250, 245]},
                "SunRays": {"Intensity": 0.08, "Spread": 0.6}}
    hub = {"ground": _rgb255([0.7, 0.07 * kz, h0]), "rim": _rgb255([0.46, 0.06 * kz, h0]), "lantern": _rgb255([0.9, min(0.14 * kz, 0.16), (h0 + 40) % 360])}
    return {"ui": ui, "zones": zones, "hub": hub, "lighting": lighting}


# ───────────────────────────────────────────────────────────── contenido
def _genome(shape: str, zone_colors: dict, rarity_i: int, r) -> dict:
    base = _rgb_lch(zone_colors["foliage"])
    body = _rgb255([min(0.9, 0.62 + 0.04 * rarity_i + float(r.uniform(-0.05, 0.05))), min(0.2, base[1] * (0.9 + 0.12 * rarity_i)), (base[2] + float(r.uniform(-18, 18)) + 25 * rarity_i) % 360])
    accent = _rgb255([0.8, 0.15, (base[2] + 140 + float(r.uniform(-20, 20))) % 360])
    return {"shape": shape, "body": body, "accent": accent, "size": round(0.88 + 0.06 * rarity_i + float(r.uniform(-0.04, 0.04)), 3)}


def build_content(spec: GameSpec, theme: dict | None = None) -> dict:
    """Contenido del juego en el idioma de `spec.lang` (zonas, mejoras, compañeros, huevos, economía)."""
    th = THEMES[spec.theme]
    L = 0 if spec.lang == "es" else 1
    r = rng(spec.seed, "collector")
    vis = theme or build_theme(spec)
    tun = {**TUNING, **spec.tuning}
    zones = [{"id": ZONE_IDS[i], "name": zname[L], "valueMult": float(tun["zoneValue"][i]), "unlock": {"coins": int(tun["zoneCost"][i]), "rebirths": int(tun["zoneRebirths"][i])}, "props": list(props)}
             for i, (zname, props) in enumerate(th["zones"])]
    wisps, eggs, used = [], [], set()
    for zi, zone in enumerate(zones):
        epi, epi_en = th["epithets"][zi], th["epithets_en"][zi]
        order = [int(x) for x in r.permutation(len(SHAPES))]
        start = int(r.integers(len(epi)))
        pool = []
        for k, ri in enumerate(LADDER):
            shape = SHAPES[order[k]]
            e = (start + k) % len(epi)                   # 6 epítetos para 8 compañeros: se repiten solo con otra especie
            name = f"{SPECIES[shape][0]} {epi[e]}" if L == 0 else f"{epi_en[e]} {SPECIES[shape][1]}"
            if name in used:
                name += " II"
            used.add(name)
            mult = round(tun["wispBase"] * tun["rarityMult"][ri] * tun["zoneWisp"][zi] * float(r.uniform(0.92, 1.08)), 4)
            wisps.append({"id": f"{zone['id']}_{shape}_{epi_en[e].lower()}", "name": name, "rarity": RARITIES[ri][0], "zone": zone["id"], "mult": mult,
                          "passive": round(mult * tun["passiveFactor"] * tun["zoneWisp"][zi] ** 0.15, 4), "genome": _genome(shape, vis["zones"][zone["id"]], ri, r)})
            pool.append((wisps[-1]["id"], ri))
        by_rarity: dict[int, list[str]] = {}
        for wid, ri in pool:
            by_rarity.setdefault(ri, []).append(wid)
        entries = [{"wisp": wid, "weight": round(EGG_WEIGHTS[ri] / len(by_rarity[ri]), 4)} for wid, ri in pool]
        eggs.append({"id": f"{zone['id']}_egg", "name": f"Huevo: {zone['name']}" if L == 0 else f"Egg: {zone['name']}", "zone": zone["id"], "cost": {"coins": int(tun["eggCoins"][zi])},
                     "pityAt": int(tun["pityAt"]), "pool": entries})
    first = [w for w in wisps if w["zone"] == ZONE_IDS[0] and w["rarity"] in ("rare", "epic", "legendary", "mythic")]
    gem_w = {"rare": 60.0, "epic": 30.0, "legendary": 8.0, "mythic": 2.0}
    eggs.append({"id": "gem_egg", "name": "Huevo de Gemas" if L == 0 else "Gem Egg", "zone": ZONE_IDS[0], "cost": {"gems": int(tun["gemEgg"])}, "pityAt": int(tun["gemPityAt"]),
                 "pool": [{"wisp": w["id"], "weight": gem_w[w["rarity"]]} for w in first]})
    ups = [("bag", ("Bolsa", "Bag"), ("Más motas por viaje.", "More motes per trip."), tun["bagCost"], tun["bagPerLevel"]),
           ("speed", ("Zapatillas", "Sneakers"), ("Corrés más rápido.", "Run faster."), tun["speedCost"], tun["speedPerLevel"]),
           ("magnet", ("Imán de luz", "Light magnet"), ("Atrae motas desde más lejos.", "Pulls motes from farther away."), tun["magnetCost"], tun["magnetPerLevel"]),
           ("value", ("Brillo", "Radiance"), ("Cada mota vale más.", "Every mote is worth more."), tun["valueCost"], tun["valuePerLevel"]),
           ("luck", ("Suerte", "Luck"), ("Mejor chance de rarezas en los huevos.", "Better rarity odds from eggs."), tun["luckCost"], 0.05)]
    upgrades = [{"id": i, "name": n[L], "desc": d[L], "base": c[0], "growth": c[1], "max": int(c[2]), "perLevel": p} for i, n, d, c, p in ups]
    title = spec.name or th["title"][L]
    codes = spec.codes if spec.codes is not None else [{"code": ("BIENVENIDA", "WELCOME")[L], "reward": {"coins": 1500, "tickets": 2}}, {"code": ("LUZ", "LIGHT")[L], "reward": {"gems": 15}},
                                                        {"code": ("SUERTE", "LUCKY")[L], "reward": {"luckSeconds": 900}}]
    return {
        "schema": 1, "id": re.sub(r"[^a-z0-9]+", "_", title.lower().translate(str.maketrans("áéíóúñü", "aeiounu"))).strip("_") or "kernel_game", "title": title, "lang": spec.lang, "seed": int(spec.seed) % 100000 + 11,
        "motes": {"value": tun["moteValue"], "respawn": tun["moteRespawn"], "collectRadius": 8, "perZone": int(tun["motesPerZone"]), "propsPerZone": 34},
        "player": {"walkSpeed": tun["walkSpeed"], "magnetBase": tun["magnetBase"], "bagBase": int(tun["bagBase"]), "slotsBase": 3, "slotsMax": 6, "inventoryMax": 120, "startTickets": int(tun["startTickets"])},
        "zones": zones, "upgrades": upgrades, "rarities": [{"id": i, "name": (n, ne)[L], "color": list(c)} for i, n, ne, c in RARITIES],
        "gacha": {"pityRarity": "epic", "maxBatch": 10}, "wisps": wisps, "eggs": eggs,
        "rebirth": {"baseCoins": int(tun["rebirthBase"]), "growth": [float(g) for g in tun["rebirthGrowth"]], "multPer": tun["rebirthMult"], "gemsBase": 10},
        "fusion": {"need": 3, "maxTier": 3, "tierMult": [float(x) for x in tun["fusionTier"]]},
        "quests": {"perDay": 3, "templates": [{"kind": "collect", "base": 60, "per": 40, "reward": {"gems": 3}}, {"kind": "collect", "base": 150, "per": 90, "reward": {"coins": 2500}},
                                              {"kind": "sell", "base": 2000, "per": 1500, "reward": {"gems": 4}}, {"kind": "hatch", "base": 3, "per": 3, "reward": {"tickets": 1}},
                                              {"kind": "upgrade", "base": 4, "per": 3, "reward": {"gems": 3}}, {"kind": "hatch", "base": 8, "per": 6, "reward": {"gems": 6}}]},
        "daily": {"rewards": [{"coins": 400}, {"coins": 900}, {"gems": 6}, {"coins": 2500}, {"tickets": 1}, {"gems": 12}, {"tickets": 2, "coins": 8000, "gems": 10}]},
        "events": {"cycle": 1200, "duration": 180, "valueMult": 2, "spawnMult": 2, "beaconGoalPerPlayer": 260, "beaconBuff": {"luck": 0.25, "seconds": 300}},
        "codes": codes, "offline": {"capSeconds": 28800, "efficiency": 0.5},
    }


# ───────────────────────────────────────────────────────────── textos
ERR_ES = {"generic": "No se pudo hacer eso", "network": "Sin conexión con el servidor", "server_error": "Error del servidor", "rate_limited": "Más despacio…", "no_session": "Todavía cargando tu partida",
          "not_enough_coins": "Te faltan monedas", "not_enough_funds": "Te falta saldo", "unknown_upgrade": "Mejora desconocida", "max_level": "Ya está al máximo", "bag_empty": "La bolsa está vacía",
          "too_far": "Acercate al farol", "unknown_egg": "Huevo desconocido", "bad_count": "Cantidad no válida", "zone_locked": "Zona bloqueada", "inventory_full": "Inventario lleno",
          "unknown_wisp": "Compañero desconocido", "already_equipped": "Ya está equipado", "no_free_slot": "No hay casillas libres", "not_equipped": "No está equipado", "max_tier": "Ya está al máximo",
          "not_enough_copies": "Faltan copias iguales", "bad_args": "Pedido no válido", "not_ready": "Todavía no alcanzás la meta", "unknown_zone": "Zona desconocida", "already_owned": "Ya la tenés",
          "need_rebirths": "Necesitás más amaneceres", "already_claimed": "Ya lo reclamaste", "not_done": "Todavía no la completaste", "unknown_quest": "Misión desconocida",
          "invalid_code": "Código no válido", "expired_code": "Ese código venció", "already_redeemed": "Ya lo canjeaste", "unknown_action": "Acción desconocida", "bad_action": "Acción no válida"}
ERR_EN = {"generic": "That could not be done", "network": "No connection to the server", "server_error": "Server error", "rate_limited": "Slow down…", "no_session": "Still loading your game",
          "not_enough_coins": "Not enough coins", "not_enough_funds": "Not enough funds", "unknown_upgrade": "Unknown upgrade", "max_level": "Already maxed", "bag_empty": "Your bag is empty",
          "too_far": "Get closer to the lantern", "unknown_egg": "Unknown egg", "bad_count": "Invalid amount", "zone_locked": "Zone locked", "inventory_full": "Inventory full",
          "unknown_wisp": "Unknown companion", "already_equipped": "Already equipped", "no_free_slot": "No free slots", "not_equipped": "Not equipped", "max_tier": "Already maxed",
          "not_enough_copies": "Not enough matching copies", "bad_args": "Invalid request", "not_ready": "You have not reached the goal yet", "unknown_zone": "Unknown zone", "already_owned": "You already own it",
          "need_rebirths": "You need more dawns", "already_claimed": "Already claimed", "not_done": "Not completed yet", "unknown_quest": "Unknown quest",
          "invalid_code": "Invalid code", "expired_code": "That code expired", "already_redeemed": "Already redeemed", "unknown_action": "Unknown action", "bad_action": "Invalid action"}


def build_strings(spec: GameSpec) -> dict:
    th = THEMES[spec.theme]
    mot, lan = th["motes"], th["lantern"]
    es = {
        "level": "Nv %d/%d", "maxed": "MÁX", "zoneLocked": "Desbloqueá la zona", "tickets": "%d boletos gratis", "pity": "Garantía %d/%d", "equipped": "Equipados %d/%d",
        "multiplier": "Multiplicador ×%.2f", "autoEquip": "Mejores", "fuseAll": "Fusionar todo", "fused": "%d fusiones hechas", "nothingToFuse": "No hay 3 iguales para fusionar",
        "equip": "Equipar", "unequip": "Quitar", "dailyTitle": "Premio diario", "claim": "Reclamar", "dailyClaimed": "¡Premio reclamado!", "questClaimed": "¡Misión cumplida!",
        "quest": {"collect": f"Recogé %s {mot[0]}", "sell": "Ganá %s monedas vendiendo", "hatch": "Abrí %s huevos", "upgrade": "Comprá %s mejoras"},
        "rebirthTitle": "Amanecer %d", "rebirthInfo": "Reiniciás monedas, mejoras y zonas, pero conservás a tus compañeros y ganás un multiplicador permanente, más casillas y gemas.",
        "rebirthMult": "Multiplicador ×%.2f → ×%.2f", "rebirthButton": "¡Hacer que amanezca!", "zoneValue": "Valor de las motas ×%s", "zoneNeed": "pide %d amaneceres", "zoneBought": "¡Zona desbloqueada!",
        "codeTitle": "Canjear código", "codePlaceholder": "Escribí tu código", "redeem": "Canjear", "codeOk": "¡Código canjeado!", "boardEmpty": "La tabla se actualiza cada minuto.",
        "panelUpgrades": "Mejoras", "panelHatchery": "Huevos", "panelWisps": "Compañeros", "panelQuests": "Misiones", "panelRebirth": "Amanecer", "panelCodes": "Códigos", "panelBoard": "Top",
        "tapToContinue": "Tocá para continuar", "bag": "Bolsa %d/%d  ·  🪙 %s", "bagFull": "¡LLENA! Andá al farol", "bagFullToast": "Bolsa llena: vendé en el farol",
        "eventActive": "✨ ¡Lluvia de estrellas! %s · motas ×%s", "eventNext": "Próxima lluvia de estrellas en %s", "beaconBuff": "Baliza: suerte +25%% (%s)", "beacon": "Baliza del servidor %s / %s",
        "offline": "Mientras no estabas ganaste 🪙 %s (%s)", "sold": "+🪙 %s por %d motas", "zoneLockedToast": "Esa zona está bloqueada: comprala en su arco", "eventStart": "✨ ¡Empezó la lluvia de estrellas! Motas ×2",
        "eventEnd": "Terminó la lluvia de estrellas", "beaconDone": "¡Baliza completa! Suerte del servidor por %s", "rebirthDone": "Amanecer %d · +%d 💎",
        "sellAction": "Vender", "sellObject": lan[0], "lanternName": lan[0], "lanternHint": "Vendé tus motas acá", "eggAction": "Ver huevo", "eggSign": "Tocá para abrir",
        "zoneCost": "Desbloquear: 🪙 %d", "zoneFree": "Zona inicial", "zoneAction": "Desbloquear", "kickLoad": "No pudimos cargar tu progreso. Probá entrar de nuevo en un minuto.",
        "leaderboardName": "Motas", "err": ERR_ES,
    }
    en = {
        "level": "Lv %d/%d", "maxed": "MAX", "zoneLocked": "Unlock the zone", "tickets": "%d free tickets", "pity": "Pity %d/%d", "equipped": "Equipped %d/%d",
        "multiplier": "Multiplier ×%.2f", "autoEquip": "Best", "fuseAll": "Fuse all", "fused": "%d fusions done", "nothingToFuse": "No 3 matching copies to fuse",
        "equip": "Equip", "unequip": "Unequip", "dailyTitle": "Daily reward", "claim": "Claim", "dailyClaimed": "Reward claimed!", "questClaimed": "Quest complete!",
        "quest": {"collect": f"Collect %s {mot[1]}", "sell": "Earn %s coins by selling", "hatch": "Hatch %s eggs", "upgrade": "Buy %s upgrades"},
        "rebirthTitle": "Dawn %d", "rebirthInfo": "You reset coins, upgrades and zones, but keep your companions and gain a permanent multiplier, more slots and gems.",
        "rebirthMult": "Multiplier ×%.2f → ×%.2f", "rebirthButton": "Bring the dawn!", "zoneValue": "Mote value ×%s", "zoneNeed": "needs %d dawns", "zoneBought": "Zone unlocked!",
        "codeTitle": "Redeem code", "codePlaceholder": "Enter your code", "redeem": "Redeem", "codeOk": "Code redeemed!", "boardEmpty": "The board updates every minute.",
        "panelUpgrades": "Upgrades", "panelHatchery": "Eggs", "panelWisps": "Companions", "panelQuests": "Quests", "panelRebirth": "Dawn", "panelCodes": "Codes", "panelBoard": "Top",
        "tapToContinue": "Tap to continue", "bag": "Bag %d/%d  ·  🪙 %s", "bagFull": "FULL! Go to the lantern", "bagFullToast": "Bag full: sell at the lantern",
        "eventActive": "✨ Star shower! %s · motes ×%s", "eventNext": "Next star shower in %s", "beaconBuff": "Beacon: luck +25%% (%s)", "beacon": "Server beacon %s / %s",
        "offline": "While you were away you earned 🪙 %s (%s)", "sold": "+🪙 %s for %d motes", "zoneLockedToast": "That zone is locked: buy it at its gate", "eventStart": "✨ The star shower began! Motes ×2",
        "eventEnd": "The star shower ended", "beaconDone": "Beacon complete! Server luck for %s", "rebirthDone": "Dawn %d · +%d 💎",
        "sellAction": "Sell", "sellObject": lan[1], "lanternName": lan[1], "lanternHint": "Sell your motes here", "eggAction": "View egg", "eggSign": "Tap to hatch",
        "zoneCost": "Unlock: 🪙 %d", "zoneFree": "Starting zone", "zoneAction": "Unlock", "kickLoad": "We could not load your progress. Please rejoin in a minute.",
        "leaderboardName": "Motes", "err": ERR_EN,
    }
    return {"es": es, "en": en}


def build_asset_ids() -> dict:
    """Identificadores de imágenes subidas a Roblox (opcional). Vacío = el juego usa sus recursos procedurales."""
    return {"icons": {}, "images": {}, "sounds": {}}


# ───────────────────────────────────────────────────────────── Luau
_KEYWORDS = {"and", "break", "do", "else", "elseif", "end", "false", "for", "function", "if", "in", "local", "nil", "not", "or", "repeat", "return", "then", "true", "until", "while", "continue", "export", "type"}


def lua_value(v, indent: int = 0) -> str:
    """Serializa a literal de tabla Luau: claves ordenadas, números enteros sin decimales, determinista."""
    pad, close = "\t" * (indent + 1), "\t" * indent
    if isinstance(v, bool):
        return "true" if v else "false"
    if v is None:
        return "nil"
    if isinstance(v, (int, np.integer)):
        return str(int(v))
    if isinstance(v, (float, np.floating)):
        f = float(v)
        return str(int(f)) if f == int(f) and abs(f) < 1e15 else repr(round(f, 6))
    if isinstance(v, str):
        return '"' + v.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'
    if isinstance(v, (list, tuple)):
        if not v:
            return "{}"
        if len(v) <= 4 and all(isinstance(x, (int, float, np.integer, np.floating)) and not isinstance(x, bool) for x in v):
            return "{ " + ", ".join(lua_value(x) for x in v) + " }"
        return "{\n" + "".join(f"{pad}{lua_value(x, indent + 1)},\n" for x in v) + close + "}"
    if isinstance(v, dict):
        if not v:
            return "{}"
        out = "{\n"
        for k in sorted(v, key=str):
            ks = str(k)
            key = ks if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", ks) and ks not in _KEYWORDS else f'["{ks}"]'
            out += f"{pad}{key} = {lua_value(v[k], indent + 1)},\n"
        return out + close + "}"
    raise TypeError(f"no se puede serializar {type(v)}")


def lua_module(value, header: str) -> str:
    return f"--!nocheck\n-- {header}\nreturn {lua_value(value)}\n"


def generate(spec: GameSpec) -> dict:
    """Todos los módulos generados: {ruta_relativa: texto}."""
    errs = spec.validate()
    if errs:
        raise ValueError("GameSpec no válida: " + "; ".join(errs))
    theme = build_theme(spec)
    content = build_content(spec, theme)
    head = "GENERADO por Kernel (kernel_ai.game.collector). No editar a mano: se pisa al regenerar."
    return {"src/shared/Content.luau": lua_module(content, head), "src/shared/Theme.luau": lua_module(theme, head),
            "src/shared/Strings.luau": lua_module(build_strings(spec), head), "src/shared/AssetIds.luau": lua_module(build_asset_ids(), head)}
