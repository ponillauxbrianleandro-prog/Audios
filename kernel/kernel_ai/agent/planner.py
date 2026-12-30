"""Planificador: de un pedido con palabras (o de NINGÚN pedido) y de lo que Kernel vio en las imágenes, decide qué hacer y lo explica.

Sin pedido: el MISMO personaje, en OTRA pose, animado, con variantes (la cara y el cuerpo no cambian). «Otro personaje»: un diseño nuevo en el mismo
estilo. Cambios con palabras («pelo rojo, sin sombrero»): la ficha cambia, la persona no. Lo que no entiende o no sabe hacer lo dice."""
from __future__ import annotations

import re
import unicodedata

from ..semantic import orders

ACTION_CLIP = {"caminar": "walk", "correr": "run", "saltar": "jump", "saludar": "wave", "festejar": "celebrate", "bailar": "dance"}
POSE_CLIP = {"natural": "idle", "señalar": "aim", "agacharse": "crouch", "defender": "ready"}
UNSUPPORTED_POSE = {"pensar": "pensar", "jarra": "brazos en jarra", "cruzar": "brazos cruzados"}
VERBS = {                                            # formas que `orders` no conoce (subjuntivo, imperativo, gerundio, inglés) -> clip
    "walk": "caminar camina camine caminando caminata andar andando walking walk",
    "run": "correr corre corra corran corriendo corrida trotar trota trote trotando running run",
    "jump": "saltar salta salte saltando salto jumping jump",
    "wave": "saludar saluda salude saludando saludo waving wave",
    "celebrate": "festejar festeja festeje festejando celebrar celebra celebre celebrando celebration celebrate",
    "dance": "bailar baila baile bailando danza dance dancing",
    "shoot": "disparar dispara dispare disparando tirar tirando tira shoot shooting",
    "aim": "apuntar apunta apunte apuntando aim aiming",
    "punch": "golpear golpea golpee golpeando pegar pega pelear pelea pelee peleando punch punching",
    "hit": "herido herida golpeado golpeada",
    "sit": "sentarse sentado sentada siente sientese sentate sit sitting sentandose",
    "crouch": "agacharse agachado agachada agachate agache crouch crouching",
    "ready": "alerta listo lista preparado preparada ready",
    "idle": "quieto quieta parado parada estatico estatica",
    "turn": "girar gira gire girando giro vuelta turnaround turntable giratoria 360 turn",
}
EXTRA_CLIPS = {w: clip for clip, words in VERBS.items() for w in words.split()}
ANIMATED = ("walk", "run", "jump", "wave", "celebrate", "dance", "shoot", "punch", "turn")     # clips que se animan en bucle; el resto es una pose quieta
NEW_WORDS = ("otro personaje", "personaje nuevo", "personaje distinto", "personaje diferente", "nuevo personaje", "otro diseno", "diseno nuevo", "inventa un personaje",
             "inventa otro", "crea un personaje", "crea otro personaje", "otro personaje distinto", "un personaje distinto", "otro tipo de personaje",
             "another character", "new character", "different character")
RANGED = ("pistol", "revolver", "rifle", "shotgun", "bow")
MELEE = ("sword", "knife", "staff", "torch", "shield")
KEY_T = {"walk": 0.12, "run": 0.15, "jump": 0.42, "punch": 0.45, "shoot": 0.3, "dance": 0.3, "celebrate": 0.5, "wave": 0.3, "hit": 0.3, "aim": 0.5, "idle": 0.0,
         "ready": 0.5, "crouch": 0.5, "sit": 0.5, "turn": 0.0}


def _norm(t: str) -> str:
    t = unicodedata.normalize("NFD", (t or "").lower())
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9ñ ,+\-]", " ", "".join(ch for ch in t if unicodedata.category(ch) != "Mn"))).strip()


def held_kinds(card: dict) -> list:
    return [g["kind"] for g in card.get("gear", [])]


def long_skirt(card: dict) -> bool:
    """Vestido/falda que baja de la cadera: la tela del maniquí no se dobla con las rodillas, así que agacharse o sentarse la atraviesa."""
    t, b = card.get("top") or {}, card.get("bottom") or {}
    return (t.get("kind") == "dress" and t.get("hem") not in ("waist", "hip")) or b.get("kind") == "skirt"


def candidate_poses(card: dict) -> list:
    """Poses razonables para la FOTO FIJA de ESTE personaje. Con un arma de fuego se lo dibuja listo para usarla (ni «quieto» con el arma colgando ni agachado: ahí la
    mano y el arma se esconden); con vestido o falda larga no se agacha ni se sienta (la tela del maniquí no se dobla y la rodilla la atraviesa)."""
    g = held_kinds(card)
    if any(k in RANGED for k in g):
        return ["aim", "ready", "shoot"]
    skirt = long_skirt(card)
    if any(k in MELEE for k in g):
        return ["ready", "punch", "walk", "run", "jump", "idle"] + ([] if skirt else ["crouch"])
    return ["wave", "celebrate", "dance", "walk", "run", "jump", "idle"] + ([] if skirt else ["crouch", "sit", "punch"])


def plan(text: str, card: dict, *, n_images: int = 1, style_kind: str = "pixel") -> dict:
    """-> {mode: «mismo» | «otro» | «cambios», clip (pose pedida o None), action (animación pedida o None), edits (texto), wants_variants, notes, understood, unparsed, decisions}.
    Siempre explica qué decidió y por qué en `decisions` (en castellano)."""
    text = (text or "").strip()
    nt = _norm(text)
    o = orders.parse(text) if text else {"understood": [], "unparsed": [], "action": None, "pose": None}
    understood = list(o.get("understood") or [])
    unparsed = list(o.get("unparsed") or [])
    notes: list = []
    decisions: list = []
    clip = action = None
    # 1) pose / acción pedidas
    consumed = set()
    for w in nt.replace(",", " ").split():
        if w in EXTRA_CLIPS:
            consumed.add(w)
            if EXTRA_CLIPS[w] in ANIMATED and action is None:
                action = EXTRA_CLIPS[w]
                understood.append(f"animación «{action}»")
            elif EXTRA_CLIPS[w] not in ANIMATED and clip is None:
                clip = EXTRA_CLIPS[w]
                understood.append(f"pose «{clip}»")
    unparsed = [u for u in unparsed if _norm(u) not in consumed]
    if o.get("action") in ACTION_CLIP and action is None:
        action = ACTION_CLIP[o["action"]]
    elif o.get("action") == "atacar" and action is None:
        action = "shoot" if any(k in RANGED for k in held_kinds(card)) else "punch"
    if action and clip is None and o.get("pose") not in POSE_CLIP:
        clip = action                                       # «que corra»: la imagen quieta también es de una persona corriendo
    if o.get("pose") in POSE_CLIP and clip is None:
        clip = POSE_CLIP[o["pose"]]
    elif o.get("pose") in UNSUPPORTED_POSE:
        notes.append(f"«{UNSUPPORTED_POSE[o['pose']]}» todavía está aprendiéndose: por ahora usé la pose natural y quedó anotado como próxima mejora.")
        clip = clip or "idle"
    # 2) ¿personaje nuevo? ¿cambios en la ficha?
    wants_new = any(p in nt for p in NEW_WORDS)
    mode = "otro" if wants_new else "mismo"
    edits = None
    if text and not wants_new:
        from ..character.mannequin import invent

        _, ok, bad = invent.apply_request(card, text)
        if ok:
            mode = "cambios"
            edits = text
            understood += [f"cambio de ficha: {x}" for x in ok]
        unparsed = [u for u in unparsed if u in bad or not ok]
    if wants_new:
        decisions.append("Pediste otro personaje: invento un diseño nuevo en el mismo estilo (no toco ni recorto el dibujo original).")
    elif mode == "cambios":
        decisions.append("Pediste cambios puntuales: los aplico a la ficha del personaje; la cara, la piel y el cuerpo no cambian porque no los pediste.")
    else:
        decisions.append("No pediste nada en particular: hago lo que haría una persona con esa imagen: el MISMO personaje en OTRA pose, animado y con variantes de ropa y color.")
    if clip:
        decisions.append(f"Pose pedida: «{clip}».")
    if action:
        decisions.append(f"Animación pedida: «{action}».")
    if style_kind == "pixel":
        decisions.append("El dibujo es pixel art: respeto el tamaño del píxel y la cantidad de colores que medí, con contorno y rampas de 3 tonos.")
    else:
        decisions.append("El dibujo es pintado/realista: pinto por capas con pinceles (boceto, colores base, volumen, detalles); donde todavía no iguala la referencia pinto en más pasadas, con trazos más finos, hasta igualar (se mide y se sigue mejorando).")
    if n_images > 1:
        decisions.append(f"Hay {n_images} imágenes: aprendo el estilo de todas, rehago cada personaje desde cero y recién después creo lo pedido.")
    return {"mode": mode, "clip": clip, "action": action, "edits": edits, "variants": 5 if mode != "otro" else 3, "notes": notes, "understood": understood,
            "unparsed": unparsed, "entendidas": [e for e in o.get("entendidas") or [] if e["palabra"] not in unparsed], "decisions": decisions, "text": text}
