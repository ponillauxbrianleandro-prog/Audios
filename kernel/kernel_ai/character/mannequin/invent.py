"""Inventar con la ficha: pedidos con palabras, variantes del mismo personaje y personajes nuevos en el mismo estilo.

Todo trabaja sobre la FICHA DE DISEÑO (números, palabras de una lista y colores): nunca ve una imagen. La cara y la piel no cambian salvo pedido explícito
(«otra cara», «piel oscura»); las variantes cambian ropa, colores y equipo, no a la persona.

`apply_request(card, texto)` entiende frases como «pelo rojo, sin sombrero, con escopeta, vestido azul». Lo que no entiende lo devuelve en `unparsed`
(nunca se inventa una interpretación)."""
from __future__ import annotations

import math
import re
import unicodedata

import numpy as np

from ...vision import color
from . import card as C

F = np.float32


def _norm(t: str) -> str:
    t = unicodedata.normalize("NFD", t.lower())
    return re.sub(r"[^a-z0-9 ñ,+\-]", " ", "".join(ch for ch in t if unicodedata.category(ch) != "Mn")).strip()


# ------------------------------------------------------------------------------------------------------------------ vocabulario
COLORS = {
    "rojo": "#c0392b", "roja": "#c0392b", "rojos": "#c0392b", "rojas": "#c0392b", "red": "#c0392b", "colorado": "#c0392b", "bordo": "#6d1f2b", "bordó": "#6d1f2b",
    "azul": "#2f5fa8", "azules": "#2f5fa8", "blue": "#2f5fa8", "celeste": "#6fb7e0", "turquesa": "#2aa6a0", "marino": "#1f2f56",
    "verde": "#3f8a4a", "verdes": "#3f8a4a", "green": "#3f8a4a", "oliva": "#6b6f3a", "militar": "#59613a",
    "amarillo": "#e3c22e", "amarilla": "#e3c22e", "yellow": "#e3c22e", "naranja": "#e07a2a", "orange": "#e07a2a",
    "violeta": "#7a4fb0", "morado": "#7a4fb0", "morada": "#7a4fb0", "purple": "#7a4fb0", "lila": "#a98bd0", "rosa": "#e08fb0", "rosado": "#e08fb0", "pink": "#e08fb0",
    "negro": "#1f1f24", "negra": "#1f1f24", "negros": "#1f1f24", "negras": "#1f1f24", "black": "#1f1f24",
    "blanco": "#ecebe6", "blanca": "#ecebe6", "blancos": "#ecebe6", "blancas": "#ecebe6", "white": "#ecebe6",
    "gris": "#7d7f86", "grises": "#7d7f86", "gray": "#7d7f86", "grey": "#7d7f86", "plateado": "#b9bec6", "plateada": "#b9bec6", "plata": "#b9bec6", "silver": "#b9bec6",
    "marron": "#6b4a2f", "marrones": "#6b4a2f", "cafe": "#6b4a2f", "brown": "#6b4a2f", "beige": "#cbb48a", "crema": "#e4d6b0", "khaki": "#a89a62",
    "dorado": "#d4a82c", "dorada": "#d4a82c", "dorados": "#d4a82c", "oro": "#d4a82c", "gold": "#d4a82c", "golden": "#d4a82c",
    "bronce": "#a66a2c", "cobre": "#b0643a",
}
HAIR_COLORS = {
    "rubio": "#d9b95a", "rubia": "#d9b95a", "blonde": "#d9b95a", "castano": "#5a3a22", "castana": "#5a3a22", "morocho": "#2e2018", "morocha": "#2e2018",
    "pelirrojo": "#a84a24", "pelirroja": "#a84a24", "colorado": "#a84a24", "redhead": "#a84a24", "canoso": "#b9b9b9", "canosa": "#b9b9b9", "gris": "#b9b9b9",
    "negro": "#1c1a1c", "negra": "#1c1a1c", "black": "#1c1a1c", "blanco": "#ecebe6", "blanca": "#ecebe6", "white": "#ecebe6",
}
SKIN = {"clara": "#f0cdb0", "claro": "#f0cdb0", "palida": "#f4d9c6", "palido": "#f4d9c6", "morena": "#b27a52", "moreno": "#b27a52", "oscura": "#6f4a33",
        "oscuro": "#6f4a33", "bronceada": "#c68b5b", "bronceado": "#c68b5b", "pecosa": "#e6b995", "light": "#f0cdb0", "dark": "#6f4a33", "tan": "#c68b5b"}
HAIR_STYLES = {"calvo": "bald", "calva": "bald", "pelado": "bald", "rapado": "buzz", "rapada": "buzz", "corto": "short", "corta": "short", "short": "short",
               "mediano": "medium", "media melena": "medium", "largo": "long", "larga": "long", "long": "long", "ondulado": "wavy_long", "ondulada": "wavy_long",
               "ondas": "wavy_long", "wavy": "wavy_long", "carre": "bob", "bob": "bob", "colita": "ponytail", "cola": "ponytail", "ponytail": "ponytail",
               "rodete": "bun", "mono": "bun", "bun": "bun", "trenza": "braid", "trenzas": "braid", "braid": "braid", "puntas": "spiky", "erizado": "spiky",
               "spiky": "spiky", "rulos": "curly", "rizos": "curly", "rizado": "curly", "rizada": "curly", "curly": "curly", "cresta": "mohawk", "mohicano": "mohawk",
               "mohawk": "mohawk", "colitas": "pigtails", "coletas": "pigtails", "pigtails": "pigtails"}
HATS_W = {"sombrero": "cowboy", "vaquero": "cowboy", "cowboy": "cowboy", "gorra": "cap", "cap": "cap", "gorro": "beanie", "beanie": "beanie", "casco": "helmet",
          "helmet": "helmet", "capucha": "hood", "hood": "hood", "boina": "beret", "beret": "beret", "panuelo": "bandana", "bandana": "bandana", "vincha": "headband",
          "cinta": "headband", "pamela": "sunhat", "sunhat": "sunhat"}
TOPS_W = {"remera": "tshirt", "playera": "tshirt", "tshirt": "tshirt", "musculosa": "tank", "tank": "tank", "camisa": "shirt", "shirt": "shirt", "blusa": "blouse",
          "blouse": "blouse", "buzo": "hoodie", "hoodie": "hoodie", "campera": "jacket", "chaqueta": "jacket", "jacket": "jacket", "abrigo": "coat", "tapado": "coat",
          "coat": "coat", "chaleco": "vest", "vest": "vest", "armadura": "armor", "armor": "armor", "vestido": "dress", "dress": "dress", "uniforme": "uniform",
          "uniform": "uniform"}
BOTTOMS_W = {"pantalon": "pants", "pantalones": "pants", "pants": "pants", "jeans": "pants", "short": "shorts", "shorts": "shorts", "bermuda": "shorts", "pollera": "skirt",
             "falda": "skirt", "skirt": "skirt", "calzas": "leggings", "leggings": "leggings", "cargo": "cargo"}
FEET_W = {"zapatos": "shoes", "zapato": "shoes", "shoes": "shoes", "zapatillas": "sneakers", "zapatilla": "sneakers", "sneakers": "sneakers", "botas": "boots",
          "bota": "boots", "boots": "boots", "borcegos": "boots", "botas altas": "boots_tall", "tacos": "heels", "taco": "heels", "heels": "heels",
          "sandalias": "sandals", "sandals": "sandals", "descalzo": "bare", "descalza": "bare", "barefoot": "bare"}
GEAR_W = {"pistola": "pistol", "pistol": "pistol", "revolver": "revolver", "escopeta": "shotgun", "shotgun": "shotgun", "fusil": "rifle", "rifle": "rifle",
          "cuchillo": "knife", "knife": "knife", "espada": "sword", "sword": "sword", "baston": "staff", "staff": "staff", "arco": "bow", "bow": "bow",
          "escudo": "shield", "shield": "shield", "antorcha": "torch", "torch": "torch", "botella": "bottle", "bottle": "bottle", "mochila": "backpack",
          "backpack": "backpack", "capa": "cape", "cape": "cape", "bufanda": "scarf", "scarf": "scarf", "anteojos": "glasses", "lentes": "glasses",
          "glasses": "glasses", "gafas": "goggles", "goggles": "goggles", "mascara": "mask", "mask": "mask", "mascara de gas": "gas_mask", "collar": "necklace",
          "aros": "earrings", "pendientes": "earrings", "cartuchera": "bandolier", "bandolera": "bandolier", "funda": "holster", "holster": "holster",
          "bolso": "bag", "bolsa": "bag", "insignia": "badge", "placa": "badge", "estrella": "badge", "hombreras": "shoulder_pads", "rodilleras": "knee_pads"}
HELD = {"pistol", "revolver", "rifle", "shotgun", "knife", "sword", "staff", "bow", "shield", "torch", "bottle"}
WORN_SLOT = {"backpack": "back", "cape": "back", "scarf": "neck", "glasses": "face", "goggles": "face", "mask": "face", "gas_mask": "face", "necklace": "neck",
             "earrings": "ears", "bandolier": "chest", "holster": "hip_r", "bag": "hip_l", "badge": "chest", "shoulder_pads": "shoulders", "knee_pads": "knees",
             "pouch": "hip_l"}
EXPR_W = {"sonriendo": "smile", "sonriente": "smile", "feliz": "smile", "contento": "smile", "contenta": "smile", "enojado": "angry", "enojada": "angry", "furioso": "angry",
          "triste": "sad", "asustado": "scared", "asustada": "scared", "miedo": "scared", "sorprendido": "surprised", "sorprendida": "surprised", "serio": "serious",
          "seria": "serious", "gritando": "shout", "guinando": "smirk", "pillo": "smirk", "preocupado": "worried", "preocupada": "worried", "sonrisa": "smile"}
BODY_W = {"alto": ("heads", 8.0), "alta": ("heads", 8.0), "bajo": ("heads", 6.4), "baja": ("heads", 6.4), "bajito": ("heads", 5.6), "bajita": ("heads", 5.6),
          "chibi": ("heads", 3.8), "caricatura": ("heads", 5.2), "realista": ("heads", 7.4), "fornido": ("build", 1.35), "fornida": ("build", 1.35), "musculoso": ("build", 1.4),
          "musculosa": ("build", 1.4), "robusto": ("build", 1.3), "robusta": ("build", 1.3), "delgado": ("build", 0.8), "delgada": ("build", 0.8), "flaco": ("build", 0.75),
          "flaca": ("build", 0.75), "esbelto": ("build", 0.85), "esbelta": ("build", 0.85)}
MATERIAL_PARTS = {"pelo": "hair", "cabello": "hair", "melena": "hair", "sombrero": "hat", "gorra": "hat", "casco": "hat", "gorro": "hat", "boina": "hat", "remera": "top",
                  "camisa": "top", "camiseta": "top", "campera": "top", "chaqueta": "top", "buzo": "top", "chaleco": "top", "vestido": "top", "blusa": "top", "abrigo": "top",
                  "armadura": "top", "uniforme": "top", "musculosa": "top", "pantalon": "bottom", "pantalones": "bottom", "jeans": "bottom", "short": "bottom", "pollera": "bottom",
                  "falda": "bottom", "calzas": "bottom", "botas": "feet", "bota": "feet", "zapatos": "feet", "zapatillas": "feet", "borcegos": "feet", "guantes": "hands",
                  "cinturon": "belt", "ojos": "eyes", "piel": "skin", "labios": "lip"}

CLOTHES_W = {"ropa", "ropas", "prendas", "outfit", "conjunto", "todo", "toda", "vestimenta", "traje", "atuendo", "clothes", "outfits"}
GENERIC = [   # frases generales -> receta (como las variantes, pero sobre ESTA ficha)
    ("prendas", r"\botr[oa]s? (ropas?|prendas?|outfits?|conjuntos?|vestimentas?|atuendos?)\b|\b(cambia|cambiar|cambiale|cambiar de|cambia de|cambiale la)( la| las| de)? (ropa|ropas|prendas|vestimenta)\b|\bropa (distinta|diferente)\b|\bdistinta ropa\b"),
    ("colores", r"\botr[oa]s? (colou?res?|paletas?|colores)\b|\bcolores? (distintos?|diferentes?)\b|\b(cambia|cambiar|cambiale)( los| el)? colou?res?\b|\bdistintos colores\b"),
    ("peinado", r"\botro (peinado|pelo|corte)\b|\bpeinado (distinto|diferente)\b|\b(cambia|cambiar)( el)? (peinado|pelo)\b"),
    ("equipo", r"\botr[oa]s? (equipo|armas?)\b|\b(arma|equipo) (distint[oa]|diferente)\b"),
    ("sombrero", r"\botro (sombrero|gorro|gorra)\b|\bsombrero (distinto|diferente)\b"),
    ("paleta_fria", r"\b(colores|paleta|tonos) (frios?|fria)\b"),
    ("paleta_calida", r"\b(colores|paleta|tonos) (calidos?|calida)\b"),
    ("invertido", r"\bcolores (opuestos|invertidos)\b|\binvertir (los )?colores\b"),
]

# lo que nunca cambia sin pedido explícito: la persona
IDENTITY_PATHS = ("skin", "face", "body.head_w", "body.neck")


def _lum(hexc: str) -> float:
    return float(color.rgb_to_oklab(np.asarray(color.hex_to_rgb(hexc), np.float32))[0])


def _tone(base_hex: str, ref_hex: str) -> str:
    """El color nuevo con la luminosidad del anterior (un sombrero rojo se ve igual de oscuro que el marrón que reemplaza)."""
    a = color.rgb_to_oklab(np.asarray(color.hex_to_rgb(base_hex), np.float32))
    b = color.rgb_to_oklab(np.asarray(color.hex_to_rgb(ref_hex), np.float32))
    b = b.copy()
    b[0] = 0.65 * b[0] + 0.35 * a[0]
    return color.rgb_to_hex(np.clip(color.oklab_to_rgb(b), 0, 1))


def _shade(hexc: str, dL: float) -> str:
    lab = color.rgb_to_oklab(np.asarray(color.hex_to_rgb(hexc), np.float32)).copy()
    lab[0] = float(np.clip(lab[0] + dL, 0.05, 0.98))
    return color.rgb_to_hex(np.clip(color.oklab_to_rgb(lab), 0, 1))


def set_gear(card: dict, kind: str, *, remove: bool = False, color_hex: str | None = None) -> str:
    gear = [g for g in card.get("gear", [])]
    if remove:
        before = len(gear)
        if kind in ("any_weapon", "arma", "weapon"):
            gear = [g for g in gear if g["kind"] not in HELD]
        else:
            gear = [g for g in gear if g["kind"] != kind]
        card["gear"] = gear
        return "sin " + kind if len(gear) < before else ""
    if kind in HELD:
        gear = [g for g in gear if g["kind"] not in HELD]                     # una sola cosa en la mano
        gear.append({"kind": kind, "slot": "hand_r", "color": color_hex or ("#4a4036" if kind not in ("pistol", "revolver", "rifle", "shotgun") else "#2a2a2e"),
                     "color2": "#9aa0a6", "size": 1.0})
    else:
        gear = [g for g in gear if g["kind"] != kind]
        gear.append({"kind": kind, "slot": WORN_SLOT.get(kind, "belt"), "color": color_hex or "#4a4036", "color2": "#9aa0a6", "size": 1.0})
    card["gear"] = gear[:10]
    return "con " + kind


# ------------------------------------------------------------------------------------------------------------------ pedidos
def apply_request(card: dict, text: str) -> tuple[dict, list, list]:
    """Cambia la ficha según lo que pide la persona. -> (ficha nueva, entendido [str], sin entender [str]). No toca la cara ni la piel salvo pedido."""
    out = C.copy_card(C.normalize(card))
    understood: list = []
    unparsed: list = []
    chunks = [c.strip() for c in re.split(r"[,;]|\by\b|\bcon\b|\band\b|\+", _norm(text)) if c.strip()]
    for ch in chunks:
        words = ch.split()
        if not words:
            continue
        done = _one(out, ch, words, understood)
        if not done:
            unparsed.append(ch)
    return C.normalize(out), understood, unparsed


def _one(card, ch, words, understood) -> bool:
    neg = words[0] in ("sin", "no") or "sin" in words
    ws = [w for w in words if w not in ("sin", "no", "de", "el", "la", "los", "las", "un", "una", "unos", "unas", "color", "mas", "bien", "muy")]
    if not ws:
        return False
    joined = " ".join(ws)
    # cosas que se SACAN
    if neg:
        for w in ws:
            if w in HATS_W or w == "sombrero":
                card["hat"]["kind"] = "none"
                understood.append("sin sombrero")
                return True
            if w in ("guantes",):
                card["hands"]["kind"] = "bare"
                understood.append("sin guantes")
                return True
            if w in ("cinturon",):
                card["belt"]["on"] = False
                understood.append("sin cinturón")
                return True
            if w in ("pelo", "cabello"):
                card["hair"]["style"] = "bald"
                understood.append("sin pelo")
                return True
            if w in ("arma", "armas"):
                set_gear(card, "any_weapon", remove=True)
                understood.append("sin arma")
                return True
            if w in GEAR_W:
                set_gear(card, GEAR_W[w], remove=True)
                understood.append("sin " + w)
                return True
            if w in ("mangas",):
                card["top"]["sleeve"] = "none"
                understood.append("sin mangas")
                return True
        return False
    has_color = any(w in COLORS for w in ws)
    for rc, pat in GENERIC:
        if re.search(pat, ch) and not (has_color and rc == "prendas"):             # «otras ropas de color azul»: el color manda
            c2, name, changes = _recipe(C.normalize(card), rc, np.random.default_rng(abs(hash((rc, ch))) % 2 ** 31))
            card.clear()
            card.update(c2)
            understood.append(name.lower())
            return True
    ok = False
    col = next((COLORS[w] for w in ws if w in COLORS), None)
    part = next((MATERIAL_PARTS[w] for w in ws if w in MATERIAL_PARTS), None)
    # pelo
    hair_only = any(w in HAIR_COLORS and w not in COLORS for w in ws)                # «rubio», «pelirroja»: solo pueden ser del pelo (negro/blanco/gris pueden ser de la ropa)
    if part == "hair" or (hair_only and part is None and not (set(ws) & CLOTHES_W)):
        hc = next((HAIR_COLORS[w] for w in ws if w in HAIR_COLORS), None) or (col if part == "hair" else None)
        if hc and part in ("hair", None):
            card["hair"]["color"], card["hair"]["color2"] = hc, _shade(hc, 0.07)
            understood.append("pelo " + next(w for w in ws if w in HAIR_COLORS or w in COLORS))
            ok = True
    for w in ws:
        if w in HAIR_STYLES:
            card["hair"]["style"] = HAIR_STYLES[w]
            understood.append("pelo " + w)
            ok = True
    # piel (solo si lo piden)
    for w in ws:
        if w in SKIN and part in ("skin", None, "hair") and ("piel" in ws or "pecosa" == w):
            card["skin"] = SKIN[w]
            understood.append("piel " + w)
            ok = True
    # sombreros
    for w in ws:
        if w in HATS_W and not (part == "hair"):
            card["hat"]["kind"] = HATS_W[w]
            if col:
                card["hat"]["color"], card["hat"]["band"] = _tone(card["hat"]["color"], col), _shade(col, -0.25)
            understood.append(w + (" " + next(x for x in ws if x in COLORS) if col else ""))
            ok = True
    # prendas de arriba
    for w in ws:
        if w in TOPS_W:
            card["top"]["kind"] = TOPS_W[w]
            if TOPS_W[w] == "dress":
                card["top"]["hem"] = "knee"
                card["bottom"]["kind"] = "none"
            elif card["bottom"]["kind"] == "none":
                card["bottom"]["kind"] = "pants"
            if TOPS_W[w] in ("tank",):
                card["top"]["sleeve"] = "none"
            if col and part in ("top", None):
                card["top"]["color"], card["top"]["color2"] = col, _shade(col, -0.12)
            understood.append(w + (" " + next(x for x in ws if x in COLORS) if col else ""))
            ok = True
    for w in ws:
        if w in BOTTOMS_W:
            card["bottom"]["kind"] = BOTTOMS_W[w]
            if col and part in ("bottom", None):
                card["bottom"]["color"], card["bottom"]["color2"] = col, _shade(col, -0.08)
            if card["top"]["kind"] == "dress":
                card["top"]["kind"] = "tshirt"
            understood.append(w + (" " + next(x for x in ws if x in COLORS) if col else ""))
            ok = True
    for w in ws:
        if w in FEET_W or (w + " " + (ws[ws.index(w) + 1] if ws.index(w) + 1 < len(ws) else "")) in FEET_W:
            card["feet"]["kind"] = FEET_W.get(w, "boots_tall" if "altas" in ws else "boots")
            if col and part in ("feet", None):
                card["feet"]["color"], card["feet"]["sole"] = col, _shade(col, -0.14)
            understood.append(w + (" " + next(x for x in ws if x in COLORS) if col else ""))
            ok = True
    # colores sueltos sobre una parte ya existente («pantalón negro», «camisa azul» se resolvieron arriba); parte sola con color
    if not ok and col and part:
        tgt = {"hat": "hat.color", "top": "top.color", "bottom": "bottom.color", "feet": "feet.color", "hands": "hands.color", "belt": "belt.color", "eyes": "face.eye_color",
               "lip": "face.lip", "hair": "hair.color"}.get(part)
        if tgt:
            C._set(card, tgt, col)
            if part == "hands":
                card["hands"]["kind"] = "gloves" if card["hands"]["kind"] == "bare" else card["hands"]["kind"]
            if part == "belt":
                card["belt"]["on"] = True
            understood.append(f"{part} {next(x for x in ws if x in COLORS)}")
            ok = True
    if not ok and col and part is None and (set(ws) & CLOTHES_W or all(w in COLORS for w in ws)):     # «ropa azul», «de color azul», «todo negro»
        card["top"]["color"], card["top"]["color2"] = col, _shade(col, -0.12)
        if card["bottom"]["kind"] != "none":
            card["bottom"]["color"], card["bottom"]["color2"] = col, _shade(col, -0.08)
        understood.append("ropa " + next(x for x in ws if x in COLORS))
        ok = True
    if not ok and "guantes" in ws:
        card["hands"]["kind"] = "gloves"
        if col:
            card["hands"]["color"] = col
        understood.append("guantes")
        ok = True
    if "cinturon" in ws and not ok:
        card["belt"]["on"] = True
        if col:
            card["belt"]["color"] = col
        understood.append("cinturón")
        ok = True
    # equipo
    for w in ws:
        key = w
        if "mascara" in ws and "gas" in ws:
            key = "mascara de gas"
        if key in GEAR_W:
            set_gear(card, GEAR_W[key], color_hex=col if col and GEAR_W[key] not in HELD else None)
            understood.append("con " + key)
            ok = True
            break
    # expresión / cuerpo
    for w in ws:
        if w in EXPR_W:
            card["face"]["expr"] = EXPR_W[w]
            understood.append(w)
            ok = True
        if w in BODY_W and (len(ws) <= 2):
            k, v = BODY_W[w]
            card["body"][k] = v
            understood.append(w)
            ok = True
    if joined in ("otra cara", "cara distinta", "cambiar la cara", "cambia la cara"):
        _new_face(card, np.random.default_rng(abs(hash(joined)) % 2 ** 31))
        understood.append("otra cara")
        ok = True
    return ok


# ------------------------------------------------------------------------------------------------------------------ variantes
def _rotate_hue(hexc: str, deg: float, dC: float = 0.0, dL: float = 0.0, *, min_chroma: float = 0.0) -> str:
    """Gira el matiz. Los grises, negros y blancos no tienen matiz que girar: con `min_chroma` se les da color (así una variante de ropa gris se ve distinta)."""
    lab = color.rgb_to_oklab(np.asarray(color.hex_to_rgb(hexc), np.float32))
    Cc = float(np.hypot(lab[1], lab[2])) + dC
    h0 = math.atan2(lab[2], lab[1])
    if Cc < 0.04 and min_chroma > 0:
        Cc, h0 = min_chroma, math.radians(deg)                    # sin matiz propio: arranca desde el que se pide
    h = h0 + math.radians(deg)
    lab2 = np.array([float(np.clip(lab[0] + dL, 0.05, 0.97)), max(0.0, Cc) * math.cos(h), max(0.0, Cc) * math.sin(h)], np.float32)
    return color.rgb_to_hex(np.clip(color.oklab_to_rgb(lab2), 0, 1))


RECIPES = ["colores", "peinado", "prendas", "equipo", "sombrero", "paleta_fria", "paleta_calida", "invertido"]


def _apart_from_skin(card: dict, min_de: float = 14.0) -> list:
    """Una prenda del color de la piel se ve como si no hubiera prenda (una remera «beige» sobre piel beige = torso desnudo): se corre en claridad hasta que se distinga."""
    fixed = []
    skin = card["skin"]
    for path in ("top.color", "bottom.color", "hat.color", "feet.color", "hands.color"):
        col = C._get(card, path)
        if (path == "hat.color" and card["hat"]["kind"] == "none") or (path == "hands.color" and card["hands"]["kind"] == "bare") or (path == "top.color" and card["top"]["kind"] == "none"):
            continue
        if path == "bottom.color" and card["bottom"]["kind"] == "none":
            continue
        if _delta(col, skin) >= min_de:
            continue
        sign = -1.0 if _lum(skin) > 0.55 else 1.0               # piel clara: la prenda se oscurece; piel oscura: se aclara
        for step in (0.14, 0.22, 0.30, 0.38):
            cand = _shade(col, sign * step)
            if _delta(cand, skin) >= min_de:
                C._set(card, path, cand)
                fixed.append(path)
                break
        else:
            C._set(card, path, _shade(col, sign * 0.45))
            fixed.append(path)
    return fixed


def _recipe(base: dict, rc: str, rng) -> tuple:
    """Una receta de cambio sobre una copia de la ficha. -> (ficha, nombre, [cambios]). La cara, la piel y el cuerpo no se tocan."""
    c = C.copy_card(base)
    ch: list = []
    if rc in ("colores", "paleta_fria", "paleta_calida", "invertido"):
        deg = {"colores": 120.0 + 40 * rng.random(), "paleta_fria": 200.0 + 30 * rng.random(), "paleta_calida": 20.0 + 30 * rng.random(), "invertido": 180.0}[rc]
        cloth = ("top.color", "bottom.color", "hat.color", "feet.color", "belt.color", "hands.color")
        for path in ("top.color", "top.color2", "bottom.color", "bottom.color2", "hat.color", "hat.band", "feet.color", "feet.sole", "belt.color", "top.trim", "hands.color"):
            C._set(c, path, _rotate_hue(C._get(c, path), deg if path in cloth else deg * 0.6, min_chroma=0.085 if path in cloth else 0.04,
                                        dL=(0.0 if rc != "invertido" else float(np.clip(1.0 - 2 * _lum(C._get(c, path)), -0.45, 0.45)))))
        for g in c["gear"]:
            if g["kind"] not in HELD:
                g["color"] = _rotate_hue(g["color"], deg, min_chroma=0.07)
        for path in _apart_from_skin(c):
            ch.append(f"{path} se oscureció/aclaró un poco para no confundirse con la piel")
        ch.append(f"giré el matiz de la ropa {deg:.0f}° (los grises, negros y blancos reciben color)" if rc != "invertido" else "colores opuestos: matiz +180° y claro/oscuro invertidos")
        name = {"colores": "Otros colores", "paleta_fria": "Paleta fría", "paleta_calida": "Paleta cálida", "invertido": "Colores opuestos"}[rc]
    elif rc == "peinado":
        hair_opts = [h for h in ("short", "long", "ponytail", "bob", "wavy_long", "bun", "braid", "curly", "buzz") if h != c["hair"]["style"]]
        c["hair"]["style"] = str(rng.choice(hair_opts))
        hc = str(rng.choice(["#d9b95a", "#5a3a22", "#2e2018", "#a84a24", "#1c1a1c", "#b9b9b9"]))
        c["hair"]["color"], c["hair"]["color2"] = hc, _shade(hc, 0.07)
        ch.append(f"otro peinado ({c['hair']['style']}) y otro color de pelo")
        name = "Otro peinado"
    elif rc == "prendas":
        tops = [t for t in ("tshirt", "shirt", "jacket", "hoodie", "vest", "coat", "tank") if t != c["top"]["kind"]] if c["top"]["kind"] != "dress" else ["jacket"]
        c["top"]["kind"] = str(rng.choice(tops))
        if c["top"]["kind"] == "dress" or c["bottom"]["kind"] == "none":
            c["bottom"]["kind"] = "pants"
        if c["top"]["kind"] in ("jacket", "hoodie", "coat", "shirt"):
            c["top"]["sleeve"] = "long"
        elif c["top"]["kind"] == "tank":
            c["top"]["sleeve"] = "none"
        else:
            c["top"]["sleeve"] = "short"
        c["top"]["hem"] = "knee" if c["top"]["kind"] == "coat" else "hip"
        if c["bottom"]["kind"] in ("pants", "shorts", "cargo", "leggings"):
            c["bottom"]["kind"] = str(rng.choice([k for k in ("pants", "shorts", "cargo", "leggings") if k != c["bottom"]["kind"]]))
        ch.append(f"otra ropa: {c['top']['kind']} y {c['bottom']['kind']}")
        name = "Otra ropa"
    elif rc == "equipo":
        held = [g for g in c["gear"] if g["kind"] in HELD]
        options = [k for k in ("pistol", "revolver", "rifle", "shotgun", "sword", "knife", "staff", "bow", "torch") if not held or k != held[0]["kind"]]
        k = str(rng.choice(options))
        set_gear(c, k)
        if rng.random() < 0.5:
            set_gear(c, str(rng.choice(["backpack", "cape", "scarf", "bandolier", "holster"])))
        ch.append("otro equipo: " + ", ".join(g["kind"] for g in c["gear"][:3]))
        name = "Otro equipo"
    else:  # sombrero
        hats = [h for h in ("cowboy", "cap", "beanie", "helmet", "hood", "beret", "bandana", "headband", "sunhat", "none") if h != c["hat"]["kind"]]
        c["hat"]["kind"] = str(rng.choice(hats))
        hc = _rotate_hue(c["top"]["color"], 30.0)
        c["hat"]["color"], c["hat"]["band"] = hc, _shade(hc, -0.25)
        _apart_from_skin(c)
        ch.append("sombrero: " + c["hat"]["kind"])
        name = "Otro sombrero"
    return c, name, ch


def variants(card: dict, n: int = 4, seed: int = 0) -> list:
    """`n` variantes del MISMO personaje: ropa, colores y equipo distintos; la cara, la piel y el cuerpo no cambian. -> [{name, card, changes:[str]}]."""
    base = C.normalize(card)
    rng = np.random.default_rng(seed)
    recipes = list(RECIPES)
    rng.shuffle(recipes)
    out = []
    for rc in recipes[:max(1, n)]:
        c, name, ch = _recipe(base, rc, rng)
        c["name"] = f"{base['name']} · {name}"[:60]
        out.append({"name": name, "card": C.normalize(c), "changes": ch, "recipe": rc})
    return out


# ------------------------------------------------------------------------------------------------------------------ personaje nuevo
ARCHETYPES = {
    "explorador": {"top": ("jacket", "long", "hip"), "bottom": "cargo", "feet": "boots", "hands": "gloves", "hat": "sunhat", "belt": True,
                   "gear": ["backpack", "knife"], "hair": ["ponytail", "short", "braid"]},
    "mecánico": {"top": ("shirt", "short", "hip"), "bottom": "pants", "feet": "boots", "hands": "gloves", "hat": "cap", "belt": True,
                 "gear": ["bag", "goggles"], "hair": ["buzz", "short", "spiky"]},
    "hechicera": {"top": ("coat", "long", "ankle"), "bottom": "none", "feet": "boots", "hands": "bare", "hat": "hood", "belt": True,
                  "gear": ["staff", "necklace"], "hair": ["wavy_long", "long", "braid"]},
    "piloto": {"top": ("jacket", "long", "hip"), "bottom": "pants", "feet": "boots", "hands": "gloves", "hat": "none", "belt": True,
               "gear": ["goggles", "holster"], "hair": ["short", "bun", "curly"]},
    "médica": {"top": ("shirt", "short", "thigh"), "bottom": "pants", "feet": "sneakers", "hands": "bare", "hat": "none", "belt": False,
               "gear": ["bag", "glasses"], "hair": ["bob", "ponytail", "bun"]},
    "arquero": {"top": ("vest", "none", "hip"), "bottom": "pants", "feet": "boots_tall", "hands": "fingerless", "hat": "hood", "belt": True,
                "gear": ["bow", "bandolier"], "hair": ["short", "braid", "mohawk"]},
    "guardia": {"top": ("armor", "long", "waist"), "bottom": "cargo", "feet": "boots", "hands": "gloves", "hat": "helmet", "belt": True,
                "gear": ["shield", "sword", "shoulder_pads"], "hair": ["buzz", "short"]},
    "viajera": {"top": ("dress", "short", "knee"), "bottom": "none", "feet": "sandals", "hands": "bare", "hat": "sunhat", "belt": False,
                "gear": ["bag", "scarf"], "hair": ["wavy_long", "pigtails", "long"]},
    "bandolero": {"top": ("shirt", "long", "hip"), "bottom": "pants", "feet": "boots", "hands": "bare", "hat": "cowboy", "belt": True,
                  "gear": ["revolver", "holster", "scarf"], "hair": ["short", "medium"]},
    "chef": {"top": ("shirt", "long", "hip"), "bottom": "pants", "feet": "shoes", "hands": "bare", "hat": "beret", "belt": False,
             "gear": ["knife", "bottle"], "hair": ["short", "bob", "curly"]},
}
SKIN_TONES = ["#f4d9c6", "#f0cdb0", "#e6b995", "#c68b5b", "#b27a52", "#8f5f3f", "#6f4a33", "#4d3225"]
HAIR_NATURAL = ["#1c1a1c", "#2e2018", "#5a3a22", "#8a5a30", "#d9b95a", "#a84a24", "#b9b9b9", "#3a4a8a", "#8a3a7a"]
EYE_COLORS = ["#4a6a8a", "#3a7a4a", "#6a4a2a", "#2a2a2e", "#7a8a9a", "#8a5a3a"]


def _new_face(card, rng):
    f = card["face"]
    prev = f.get("eye_color")
    f["eye_color"] = str(rng.choice([e for e in EYE_COLORS if prev is None or _delta(e, prev) > 8.0] or EYE_COLORS))
    f["eye_size"] = float(np.clip(rng.normal(1.0, 0.25), 0.6, 1.6))
    f["eye_sep"] = float(np.clip(rng.normal(1.0, 0.12), 0.8, 1.25))
    f["brow_w"] = float(np.clip(rng.normal(1.0, 0.3), 0.5, 1.8))
    f["brow_tilt"] = float(np.clip(rng.normal(0.0, 0.35), -0.8, 0.8))
    f["nose"] = float(np.clip(rng.normal(1.0, 0.3), 0.6, 1.6))
    f["mouth"] = float(np.clip(rng.normal(1.0, 0.2), 0.7, 1.4))
    f["jaw"] = float(np.clip(rng.normal(1.0, 0.12), 0.8, 1.2))
    f["lashes"] = bool(rng.random() < 0.4)
    card["face"] = f


def palette_stats(palette: list) -> dict:
    """De los colores dominantes de las imágenes: cuánta saturación y brillo usa el estilo (para que lo nuevo no desentone)."""
    if not palette:
        return {"C_med": 0.08, "C_max": 0.16, "L_min": 0.2, "L_max": 0.85, "hues": []}
    labs = [color.rgb_to_oklab(np.asarray(color.hex_to_rgb(h), np.float32)) for h in palette]
    Cs = np.array([float(np.hypot(l[1], l[2])) for l in labs])
    Ls = np.array([float(l[0]) for l in labs])
    hues = [float(math.degrees(math.atan2(l[2], l[1])) % 360) for l, c in zip(labs, Cs) if c > 0.04]
    return {"C_med": float(np.median(Cs)), "C_max": float(Cs.max()), "L_min": float(Ls.min()), "L_max": float(Ls.max()), "hues": hues}


def _from_hsl(h_deg, C_, L_):
    h = math.radians(h_deg)
    return color.rgb_to_hex(np.clip(color.oklab_to_rgb(np.array([L_, C_ * math.cos(h), C_ * math.sin(h)], np.float32)), 0, 1))


def new_character(base_card: dict, palette: list | None = None, seed: int = 1, archetype: str | None = None) -> tuple[dict, list]:
    """Otro personaje en el MISMO estilo, con la guarda de novedad (`is_novel`): si el primer intento se parece demasiado al original, prueba con otra semilla
    (hasta 12 veces) y lo cuenta en las decisiones. -> (ficha, decisiones en castellano)."""
    base = C.normalize(base_card)
    last = None
    for k in range(12):
        c, dec = _new_character_once(base, palette, seed + 101 * k, archetype if k == 0 else None)
        ok, n = is_novel(base, c)
        last = (c, dec, n)
        if ok:
            dec = dec + [f"Guarda de novedad: {n['n_attrs']} prendas/equipo distintos, color medio {n['color_delta_mean']:.0f} de distancia, cara {n['face_delta']:.2f}, cuerpo {n['body_delta']:.2f}"
                         + (f" (a la {k + 1}.ª semilla)" if k else "") + "."]
            return c, dec
    c, dec, n = last
    return c, dec + ["No logré pasar la guarda de novedad en 12 intentos: " + json_short(n)]


def json_short(d: dict) -> str:
    return ", ".join(f"{k}={v}" for k, v in d.items() if k != "attrs_changed")


def _new_character_once(base: dict, palette: list | None, seed: int, archetype: str | None) -> tuple[dict, list]:
    rng = np.random.default_rng(seed)
    st = palette_stats(palette or [])
    names = list(ARCHETYPES)
    arch = archetype if archetype in ARCHETYPES else str(rng.choice(names))
    A = ARCHETYPES[arch]
    c = C.default_card()
    decisions = [f"Elegí un arquetipo distinto del original: {arch}."]
    c["name"] = f"{arch.capitalize()} nueva"[:60]
    # cuerpo: el estilo manda en la proporción de la cabeza (±0.7); el resto es nuevo
    c["body"]["heads"] = float(np.clip(base["body"]["heads"] + rng.uniform(-0.7, 0.7), 3.6, 9.0))
    c["body"]["shoulders"] = float(np.clip(rng.normal(0.23, 0.035), 0.16, 0.30))
    c["body"]["hips"] = float(np.clip(rng.normal(0.19, 0.03), 0.15, 0.26))
    c["body"]["waist"] = float(np.clip(c["body"]["hips"] * rng.uniform(0.72, 0.92), 0.11, 0.22))
    c["body"]["legs"] = float(np.clip(rng.normal(0.52, 0.02), 0.46, 0.57))
    c["body"]["build"] = float(np.clip(rng.normal(1.0, 0.16), 0.75, 1.4))
    c["body"]["bust"] = float(rng.choice([0.0, 0.0, 0.5]))
    decisions.append(f"Cuerpo: {c['body']['heads']:.1f} cabezas de alto (el original tenía {base['body']['heads']:.1f}), hombros {c['body']['shoulders']:.2f}, cintura {c['body']['waist']:.2f}.")
    # piel y cara distintas
    far = [s for s in SKIN_TONES if _delta(s, base["skin"]) > 8.0]
    c["skin"] = str(rng.choice(far or SKIN_TONES))
    _new_face(c, rng)
    decisions.append("Cara y piel nuevas (ojos, cejas, nariz, boca y tono de piel distintos).")
    # pelo
    hair_style = str(rng.choice([h for h in A["hair"] if h != base["hair"]["style"]] or A["hair"]))
    hair_col = str(rng.choice([h for h in HAIR_NATURAL if _delta(h, base["hair"]["color"]) > 12.0] or HAIR_NATURAL))
    c["hair"].update({"style": hair_style, "color": hair_col, "color2": _shade(hair_col, 0.07)})
    # paleta de la ropa: matices distintos a los del original, con el croma y el brillo del estilo
    base_hues = [(math.degrees(math.atan2(*reversed(color.rgb_to_oklab(np.asarray(color.hex_to_rgb(base[p]["color"]), np.float32))[1:])))) % 360 for p in ("top", "bottom")]
    h0 = float(rng.uniform(0, 360))
    for _ in range(12):
        if all(min(abs(h0 - b) % 360, 360 - abs(h0 - b) % 360) > 50 for b in base_hues):
            break
        h0 = float(rng.uniform(0, 360))
    Cc = float(np.clip(st["C_med"] * rng.uniform(0.9, 1.6), 0.03, max(0.06, st["C_max"])))
    Lo, Hi = max(0.18, st["L_min"] + 0.05), min(0.85, st["L_max"] - 0.05)
    mid = (Lo + Hi) / 2
    top_c = _from_hsl(h0, Cc, float(np.clip(mid + rng.uniform(-0.12, 0.12), Lo, Hi)))
    bot_c = _from_hsl(h0 + rng.choice([150, 180, 210, 30, -30]), Cc * 0.55, float(np.clip(mid - 0.2 + rng.uniform(-0.05, 0.08), 0.15, 0.6)))
    acc_c = _from_hsl(h0 + 180.0, Cc * 1.1, float(np.clip(mid + 0.1, 0.3, 0.8)))
    kind, sleeve, hem = A["top"]
    c["top"].update({"kind": kind, "sleeve": sleeve, "hem": hem, "color": top_c, "color2": _shade(top_c, -0.13), "trim": acc_c})
    c["bottom"].update({"kind": A["bottom"], "color": bot_c, "color2": _shade(bot_c, -0.08)})
    feet_c = _from_hsl(h0 + 20, Cc * 0.4, float(np.clip(mid - 0.3, 0.12, 0.4)))
    c["feet"].update({"kind": A["feet"], "color": feet_c, "sole": _shade(feet_c, -0.12)})
    c["hands"].update({"kind": A["hands"], "color": _shade(feet_c, -0.02)})
    hc = _from_hsl(h0 + 20, Cc * 0.8, float(np.clip(mid - 0.05, 0.2, 0.7)))
    c["hat"].update({"kind": A["hat"], "color": hc, "band": _shade(hc, -0.22)})
    c["belt"].update({"on": bool(A["belt"]), "color": _shade(feet_c, 0.02), "buckle": acc_c})
    c["gear"] = []
    for g in A["gear"]:
        set_gear(c, g)
    for g in c["gear"]:
        if g["kind"] not in HELD:
            g["color"] = _shade(acc_c, -0.1)
    c["face"]["expr"] = str(rng.choice(["neutral", "smile", "serious", "smirk"]))
    decisions.append(f"Ropa del arquetipo ({kind}, {A['bottom']}, {A['feet']}), colores con el croma y el brillo de tu estilo pero con otro matiz que el original.")
    decisions.append("Equipo: " + ", ".join(g["kind"] for g in c["gear"]) + ".")
    return C.normalize(c), decisions


def _delta(a: str, b: str) -> float:
    la = color.rgb_to_oklab(np.asarray(color.hex_to_rgb(a), np.float32))
    lb = color.rgb_to_oklab(np.asarray(color.hex_to_rgb(b), np.float32))
    return float(100 * np.linalg.norm(la - lb))


def novelty(a: dict, b: dict) -> dict:
    """Cuánto se diferencian dos fichas: atributos cambiados y distancia de color por rol. Sirve de guarda para «otro personaje» y para las variantes."""
    a, b = C.normalize(a), C.normalize(b)
    attrs = ["top.kind", "top.sleeve", "top.hem", "bottom.kind", "feet.kind", "hat.kind", "hair.style", "hands.kind", "belt.on"]
    changed = [p for p in attrs if C._get(a, p) != C._get(b, p)]
    ga, gb = sorted(g["kind"] for g in a["gear"]), sorted(g["kind"] for g in b["gear"])
    if ga != gb:
        changed.append("gear")
    cols = ["skin", "hair.color", "top.color", "bottom.color", "feet.color", "hat.color", "face.eye_color"]
    d = [_delta(C._get(a, p), C._get(b, p)) for p in cols]
    body = [abs(C._get(a, p) - C._get(b, p)) for p in ("body.heads", "body.shoulders", "body.hips", "body.build")]
    face = [abs(C._get(a, "face." + k) - C._get(b, "face." + k)) for k in ("eye_size", "eye_sep", "nose", "mouth", "jaw")]
    return {"attrs_changed": changed, "n_attrs": len(changed), "color_delta_mean": round(float(np.mean(d)), 1), "color_delta_min": round(float(np.min(d)), 1),
            "body_delta": round(float(np.sum(body)), 3), "face_delta": round(float(np.sum(face)), 3)}


EXPRESSION_KEYS = ("expr", "eyes", "glow", "lashes")


def identity_part(card: dict) -> dict:
    """Lo que hace que una persona sea ELLA: piel, rasgos de la cara (sin la expresión del momento) y cuerpo."""
    c = C.normalize(card)
    face = {k: v for k, v in c["face"].items() if k not in EXPRESSION_KEYS}
    return {"skin": c["skin"], "face": face, "body": c["body"]}


def identity_intact(a: dict, b: dict) -> bool:
    """¿La cara, la piel y el cuerpo son los mismos? (lo que NO debe cambiar en una variante o en otra pose; una sonrisa no es otra cara)."""
    return identity_part(a) == identity_part(b)


def is_novel(base: dict, new: dict) -> tuple[bool, dict]:
    """Guarda de «otro personaje»: ≥ 5 atributos de ropa/equipo distintos, ≥ 12 de distancia de color media (OKLab×100), cara y cuerpo con diferencias medibles
    y ningún rasgo de identidad (piel, ojos) igual. -> (pasa, métricas)."""
    n = novelty(base, new)
    ok = (n["n_attrs"] >= 5 and n["color_delta_mean"] >= 12.0 and n["face_delta"] >= 0.35 and n["body_delta"] >= 0.05
          and _delta(C.normalize(base)["skin"], C.normalize(new)["skin"]) >= 6.0
          and _delta(C.normalize(base)["face"]["eye_color"], C.normalize(new)["face"]["eye_color"]) >= 6.0
          and not identity_intact(base, new))
    return ok, n
