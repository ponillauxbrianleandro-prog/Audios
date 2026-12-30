"""Entiende pedidos con palabras para un entrenamiento o una imagen nueva («en 3D, brazo izquierdo de metal, transpirado, corriendo»).

Es por reglas y diccionario propio (sin IA externa): tolera tildes y errores de tipeo, entiende «sin…», lados del cuerpo y materiales por
parte. Lo que no entiende se devuelve en `unparsed` para mostrarlo, nunca se inventa."""
from __future__ import annotations

import re
import unicodedata

from ..lengua import entender as E
from .fuzzy import closest

PART_GROUPS = {            # palabra -> piezas (sin lado)
    "brazo": ("upperarm", "forearm"), "antebrazo": ("forearm",), "hombro": ("upperarm",), "mano": ("forearm",), "puno": ("forearm",),
    "codo": ("forearm",), "arm": ("upperarm", "forearm"), "hand": ("forearm",), "pierna": ("thigh", "shin"), "muslo": ("thigh",),
    "rodilla": ("shin",), "pie": ("shin",), "bota": ("shin",), "zapato": ("shin",), "leg": ("thigh", "shin"), "foot": ("shin",),
}
SINGLE_PARTS = {          # palabra -> pieza sin lados (o selector por color)
    "torso": ("torso",), "pecho": ("torso",), "tronco": ("torso",), "chest": ("torso",), "cabeza": ("head",), "cara": ("head",),
    "rostro": ("head",), "head": ("head",), "face": ("head",), "pelo": ("hair",), "cabello": ("hair",), "hair": ("hair",), "piel": ("skin",),
    "skin": ("skin",), "ropa": ("clothes",), "remera": ("clothes",), "camisa": ("clothes",), "vestido": ("clothes",), "tunica": ("clothes",),
    "armadura": ("clothes",), "clothes": ("clothes",), "cuerpo": ("body",), "body": ("body",), "todo": ("all",), "entero": ("all",),
}
PART_LABEL = {"upperarm": "brazo", "forearm": "antebrazo", "thigh": "muslo", "shin": "pantorrilla y pie", "torso": "torso", "head": "cabeza",
              "hair": "pelo", "skin": "piel", "clothes": "ropa", "body": "cuerpo", "all": "todo el personaje"}
MATERIAL_WORDS = {
    "metal": "metal", "metalico": "metal", "metalica": "metal", "acero": "metal", "hierro": "metal", "robotico": "metal", "robotica": "metal",
    "mecanico": "metal", "mecanica": "metal", "cromado": "metal", "cyborg": "metal", "metallic": "metal", "steel": "metal", "robot": "metal",
    "oro": "oro", "dorado": "oro", "dorada": "oro", "gold": "oro", "golden": "oro", "bronce": "bronce", "cobre": "bronce", "bronze": "bronce",
    "piedra": "piedra", "roca": "piedra", "petreo": "piedra", "stone": "piedra", "madera": "madera", "wooden": "madera", "wood": "madera",
    "plastico": "plastico", "plastic": "plastico", "cristal": "cristal", "vidrio": "cristal", "hielo": "cristal", "glass": "cristal",
}
STATE_WORDS = {
    "mojado": "mojado", "mojada": "mojado", "humedo": "mojado", "humeda": "mojado", "humedad": "mojado", "empapado": "mojado", "empapada": "mojado",
    "wet": "mojado", "transpirado": "transpirado", "transpirada": "transpirado", "transpiracion": "transpirado", "sudado": "transpirado",
    "sudada": "transpirado", "sudor": "transpirado", "sudoroso": "transpirado", "sweaty": "transpirado", "sucio": "sucio", "sucia": "sucio",
    "suciedad": "sucio", "embarrado": "sucio", "embarrada": "sucio", "barro": "sucio", "mugriento": "sucio", "dirty": "sucio", "seco": "seco",
    "seca": "seco", "reseco": "seco", "reseca": "seco", "sequedad": "seco", "dry": "seco",
}
ACTION_WORDS = {
    "caminando": "caminar", "caminar": "caminar", "camina": "caminar", "andando": "caminar", "walking": "caminar", "walk": "caminar",
    "corriendo": "correr", "correr": "correr", "corre": "correr", "trotando": "correr", "running": "correr", "run": "correr",
    "saltando": "saltar", "saltar": "saltar", "salta": "saltar", "salto": "saltar", "brincando": "saltar", "jumping": "saltar", "jump": "saltar",
    "saludando": "saludar", "saludar": "saludar", "saluda": "saludar", "saludo": "saludar", "waving": "saludar", "wave": "saludar",
    "festejando": "festejar", "festejar": "festejar", "festeja": "festejar", "celebrando": "festejar", "celebrar": "festejar", "cheering": "festejar",
    "atacando": "atacar", "atacar": "atacar", "ataca": "atacar", "ataque": "atacar", "golpeando": "atacar", "peleando": "atacar", "attacking": "atacar",
    "attack": "atacar", "bailando": "bailar", "bailar": "bailar", "baila": "bailar", "baile": "bailar", "dancing": "bailar", "dance": "bailar",
}
POSE_WORDS = {
    "parado": "natural", "parada": "natural", "quieto": "natural", "quieta": "natural", "natural": "natural", "idle": "natural",
    "senalando": "señalar", "senalar": "señalar", "pointing": "señalar", "pensando": "pensar", "thinking": "pensar", "agachado": "agacharse",
    "agachada": "agacharse", "agachandose": "agacharse", "cuclillas": "agacharse", "crouching": "agacharse", "defendiendose": "defender",
    "defendiendo": "defender", "guardia": "defender", "defending": "defender", "jarra": "jarra", "cintura": "jarra",
}
PHRASES = (                          # frases de varias palabras, se buscan primero
    ("brazos en jarra", "pose", "jarra"), ("manos en la cintura", "pose", "jarra"), ("cruzado de brazos", "pose", "cruzar"),
    ("cruzada de brazos", "pose", "cruzar"), ("brazos cruzados", "pose", "cruzar"), ("ojos cerrados", "expression", "cerrados"),
    ("bajo la lluvia", "state", "mojado"), ("de frente", "view", "front"), ("de costado", "view", "side"), ("de perfil", "view", "side"),
    ("de espalda", "view", "back"), ("de espaldas", "view", "back"), ("3d + 2d", "type", "3d2d"), ("3d+2d", "type", "3d2d"),
    ("2d sobre 3d", "type", "3d2d"), ("3d con arte 2d", "type", "3d2d"), ("3d y 2d", "type", "3d2d"), ("2d y 3d", "type", "3d2d"),
    ("resident evil", "type", "3d"), ("a fondo", "quality", "exhaustiva"), ("maxima calidad", "quality", "exhaustiva"),
    ("alta calidad", "quality", "exhaustiva"), ("personaje y escenario", "kind", "both"), ("personaje y ambiente", "kind", "both"),
    ("los dos", "side", "both"), ("las dos", "side", "both"),
)
EXPRESSION_WORDS = {
    "feliz": "feliz", "contento": "feliz", "contenta": "feliz", "alegre": "feliz", "sonriendo": "feliz", "sonriente": "feliz", "happy": "feliz",
    "sorprendido": "sorprendido", "sorprendida": "sorprendido", "asombrado": "sorprendido", "surprised": "sorprendido", "enojado": "enojado",
    "enojada": "enojado", "alegria": "feliz", "furioso": "enojado", "furiosa": "enojado", "enfadado": "enojado", "angry": "enojado", "triste": "triste",
    "llorando": "triste", "sad": "triste", "pensativo": "pensativo", "pensativa": "pensativo", "decidido": "decidido", "decidida": "decidido",
    "serio": "decidido", "seria": "decidido", "gritando": "gritando", "grito": "gritando", "neutral": "neutral",
}
TYPE_WORDS = {"3d": "3d", "tresd": "3d", "modelado": "3d", "blender": "3d", "render": "3d", "realista": "3d", "fotorrealista": "3d",
              "2d": "2d", "plano": "2d-debil", "dibujo": "2d-debil", "ilustracion": "2d-debil"}
QUALITY_WORDS = {"rapido": "rapida", "rapida": "rapida", "fast": "rapida", "normal": "normal", "exhaustivo": "exhaustiva",
                 "exhaustiva": "exhaustiva", "perfecto": "exhaustiva", "perfecta": "exhaustiva", "detallado": "exhaustiva"}
KIND_WORDS = {"escenario": "environment", "ambiente": "environment", "paisaje": "environment", "lugar": "environment",
              "personaje": "character", "protagonista": "character", "character": "character", "environment": "environment"}
TIME_WORDS = {"noche": "noche", "nocturno": "noche", "atardecer": "atardecer", "ocaso": "atardecer", "amanecer": "amanecer", "dia": "dia",
              "mediodia": "dia", "tarde": "atardecer", "night": "noche", "sunset": "atardecer", "dawn": "amanecer"}
WEATHER_WORDS = {"lluvia": "lluvia", "lloviendo": "lluvia", "nieve": "nieve", "nevando": "nieve", "nevado": "nieve", "niebla": "niebla",
                 "neblina": "niebla", "tormenta": "tormenta", "viento": "viento", "ventoso": "viento", "rain": "lluvia", "snow": "nieve",
                 "fog": "niebla", "storm": "tormenta", "wind": "viento"}
SIDE_WORDS = {"izquierdo": "L", "izquierda": "L", "izq": "L", "zurdo": "L", "left": "L", "derecho": "R", "derecha": "R", "der": "R",
              "right": "R", "ambos": "both", "ambas": "both"}
NEGATIONS = {"sin", "no", "nada", "quitar", "quita", "saca", "without"}
STOPWORDS = set("""a al algo como con de del el ella en es esta este estar hace hacer hacerlo haz ahora la las lo los me mi muy para pero por
que quiero quisiera se su sus un una unos unas y o e u tipo estilo version the of and with in on to please favor porfa dale mismo misma imagen
imagenes foto fotos entrenar entrena entrenalo entrenamiento pose accion animacion nueva nuevo otro otra tambien ademas toda hacelo haceme hazlo
hazme podes puedes pone ponelo ponle usa usando tenga tiene esa eso ese aqui aca alli bien mas menos humano humana requiem demasiado gusta
ojala seria pueda debe deberia cuando donde queda quede quedar sea asi igual exactamente referencia referencias modelo modelar pintar pinta""".split())


def _norm(text: str) -> str:
    t = unicodedata.normalize("NFD", text.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return t.replace("ñ", "n")


_TABLES = (("part", PART_GROUPS), ("single", SINGLE_PARTS), ("material", MATERIAL_WORDS), ("state", STATE_WORDS), ("action", ACTION_WORDS),
           ("pose", POSE_WORDS), ("expression", EXPRESSION_WORDS), ("type", TYPE_WORDS), ("quality", QUALITY_WORDS), ("kind", KIND_WORDS),
           ("time", TIME_WORDS), ("weather", WEATHER_WORDS), ("side", SIDE_WORDS))


_VOCAB = frozenset(key for _c, table in _TABLES for key in table)


def _lookup(word: str):
    """-> (categoría, valor, palabra corregida) o None. Prueba plural, singular y errores de tipeo."""
    forms = [word]
    if word.endswith("es") and len(word) > 4:
        forms.append(word[:-2])
    if word.endswith("s") and len(word) > 3:
        forms.append(word[:-1])
    for f in forms:
        for cat, table in _TABLES:
            if f in table:
                return cat, table[f], f
    if word in STOPWORDS or E.existe(word):                 # una palabra de verdad no se convierte en otra parecida
        return None
    key = closest(word, _VOCAB, long_len=9, same_initial=False)
    if key is None:
        return None
    return next((cat, table[key], key) for cat, table in _TABLES if key in table)


def parse(text: str) -> dict:
    """-> {type, pose, action, expression, materials, states, quality, kind, time, weather, view, blender, understood, unparsed, raw}."""
    out = {"type": None, "pose": None, "action": None, "expression": None, "materials": {}, "states": [], "quality": None, "kind": None,
           "time": None, "weather": None, "view": None, "blender": False, "understood": [], "unparsed": [], "entendidas": [], "raw": (text or "").strip()[:500]}
    if not out["raw"]:
        return out
    t = _norm(out["raw"])
    used = []
    for phrase, cat, value in PHRASES:
        p = _norm(phrase)
        if p in t:
            used.append((cat, value, phrase))
            t = t.replace(p, f" §{len(used) - 1} ")
    tokens = re.findall(r"§\d+|3d|2d|[a-z]+", t)
    seen: list = []                      # (categoría, valor, palabra, negada, índice)
    negated_until = -1                   # «sin…» alcanza a lo que se nombra enseguida, no a toda la frase
    for i, tok in enumerate(tokens):
        negate = i <= negated_until
        if tok.startswith("§"):
            cat, value, word = used[int(tok[1:])]
            seen.append((cat, value, word, negate, i, word))
            continue
        if tok in NEGATIONS:
            negated_until = i + 3
            continue
        found = _lookup(tok)
        if found:
            cat, value, fixed = found
            seen.append((cat, value, fixed, negate, i, tok))
            if cat not in ("part", "single", "side"):
                negated_until = -1            # «sin barro» niega una sola cosa
        elif tok not in STOPWORDS and len(tok) > 2:
            out["unparsed"].append(tok)

    understood = out["understood"]
    for cat, value, word, neg, _i, _raw in seen:
        if neg and cat in ("state", "action", "pose", "expression"):
            understood.append(f"sin «{word}»")
            continue
        if cat == "state" and value not in out["states"]:
            out["states"].append(value)
            understood.append(f"estado: {value}")
        elif cat == "weather":
            out["weather"] = value
            understood.append(f"clima: {value}")
        elif cat == "time":
            out["time"] = value
            understood.append(f"momento: {value}")
        elif cat == "action" and out["action"] is None:
            out["action"] = value
            understood.append(f"acción: {value}")
        elif cat == "pose" and out["pose"] is None:
            out["pose"] = value
            understood.append(f"pose: {value}")
        elif cat == "expression" and out["expression"] is None:
            out["expression"] = value
            understood.append(f"cara: {value}")
        elif cat == "quality":
            out["quality"] = value
            understood.append(f"calidad {value}")
        elif cat == "kind":
            out["kind"] = "both" if out["kind"] not in (None, value) else value
        elif cat == "view":
            out["view"] = value
    # «2d» y «3d» juntos = 3D+2D; «dibujo» solo cuenta si no se dijo otra cosa
    types = {v for c, v, _w, neg, _i, _r in seen if c == "type" and not neg}
    if "3d2d" in types or {"2d", "3d"} <= types:
        out["type"] = "3d2d"
    elif "3d" in types or "2d" in types:
        out["type"] = "3d" if "3d" in types else "2d"
    elif "2d-debil" in types:
        out["type"] = "2d"
    if out["type"]:
        understood.insert(0, {"2d": "en 2D", "3d": "en 3D", "3d2d": "en 3D con tu arte 2D encima"}[out["type"]])
    if any(c == "type" and w in ("blender", "render") and not neg for c, _v, w, neg, _i, _r in seen):
        out["blender"] = True
        understood.append("con render de Blender (en la computadora)")
    _materials(seen, out)
    if out["kind"]:
        understood.append({"environment": "es un escenario", "character": "es un personaje", "both": "personaje y escenario"}[out["kind"]])
    escritas = {_norm(w): w for w in re.findall(r"[^\W\d_]+", out["raw"].lower())}     # «guadana» vuelve a ser «guadaña»: se informa como se escribió
    out["entendidas"], out["unparsed"] = E.explicar([escritas.get(w, w) for w in out["unparsed"]], out["raw"])
    return out


def _materials(seen: list, out: dict):
    """Une cada material con la parte nombrada más cerca (antes o después): «brazo izquierdo de metal», «metal en la pierna derecha»."""
    parts = []                           # (índice, nombres, lado, negada)
    for cat, value, word, neg, i, raw in seen:
        if cat in ("part", "single"):
            parts.append([i, value, None, word, neg, cat == "part", raw != word and raw.endswith("s")])
    sides = [(i, v) for c, v, _w, _n, i, _r in seen if c == "side"]
    for i, side in sides:
        near = min(parts, key=lambda p: abs(p[0] - i), default=None)
        if near and abs(near[0] - i) <= 2 and near[2] is None:
            near[2] = side
    mats = [(i, v, w) for c, v, w, neg, i, _r in seen if c == "material" and not neg]
    taken = set()
    for i, material, word in mats:
        free = [p for p in parts if id(p) not in taken]
        near = min(free, key=lambda p: (abs(p[0] - i), 0 if p[0] < i else 1), default=None)
        if near is None or abs(near[0] - i) > 6:
            target = [("all",)]
            near = None
        if near is not None:
            taken.add(id(near))
            _idx, names, side, pword, _neg, sided, plural = near
            if sided:
                if side is None:
                    side = "both" if plural else "L"              # «brazo de metal» = uno solo: el izquierdo del personaje
                sides_ = ("L", "R") if side == "both" else ("R",) if side == "L" else ("L",)              # su izquierda = derecha de la imagen
                pieces = [f"{n}_{s}" for n in names for s in sides_]
                female = pword in ("pierna", "mano", "rodilla", "bota", "cabeza", "cara")
                word_side = {"L": "izquierda" if female else "izquierdo", "R": "derecha" if female else "derecho",
                             "both": "(las dos)" if female else "(los dos)"}[side]
                who = f"{pword} {word_side}"
            else:
                pieces = list(names)
                who = PART_LABEL.get(names[0], pword)
            for piece in pieces:
                out["materials"][piece] = material
            out["understood"].append(f"{who} de {material}" + (" (su izquierda: a la derecha de la imagen)" if sided and side == "L" else
                                                             " (su derecha: a la izquierda de la imagen)" if sided and side == "R" else ""))
        else:
            out["materials"]["all"] = material
            out["understood"].append(f"todo el personaje de {material}")
