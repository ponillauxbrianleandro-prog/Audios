"""Bloques con palabra clave («mecánica», «vestimenta», «objetos»…) y el modo todo en uno: cada palabra dice a qué parte del juego va lo escrito,
y «recuperá X» queda anotado para poder verlo y corregirlo."""
from __future__ import annotations

import re
import unicodedata

# palabra clave -> (área de requisitos, sección del cuestionario, nombre en español, nombre en inglés, otras formas de escribirla)
PALABRAS = {
    "personaje": ("personaje", "D", "Personaje", "Character", ("personajes", "protagonista", "character", "characters")),
    "vestimenta": ("personaje", "D", "Vestimenta", "Clothing", ("ropa", "vestuario", "traje", "clothing", "outfit")),
    "objetos": ("objeto", "E", "Objetos", "Objects", ("objeto", "items", "equipo", "objects")),
    "mecanica": ("mecanica", "F", "Mecánica", "Mechanics", ("mecanicas", "jugabilidad", "gameplay", "mechanics", "mechanic")),
    "mundo": ("entorno", "C", "Mundo", "World", ("escenario", "entorno", "ambiente", "world")),
    "enemigos": ("personaje", "D", "Enemigos", "Enemies", ("enemigo", "jefes", "enemies")),
    "historia": ("juego", "I", "Historia", "Story", ("trama", "relato", "story")),
    "niveles": ("entorno", "H", "Niveles", "Levels", ("nivel", "levels", "level")),
    "interfaz": ("interfaz", "J", "Interfaz", "Interface", ("menu", "menus", "hud", "interface")),
    "sonido": ("audio", "J", "Sonido", "Sound", ("musica", "audio", "sound", "music")),
    "camara": ("interfaz", "J", "Cámara", "Camera", ("camera",)),
    "luz": ("estilo", "E", "Luz", "Lighting", ("iluminacion", "lighting", "light")),
    "estilo": ("estilo", "B", "Estilo", "Style", ("estetica", "arte", "style")),
    "plataforma": ("plataforma", "K", "Plataforma", "Platform", ("controles", "platform")),
}


def _llano(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn").strip()


_FORMAS = {f: k for k, v in PALABRAS.items() for f in (k, *v[4])}


def palabra(nombre: str) -> str | None:
    return _FORMAS.get(_llano(nombre or ""))


def vista(lang: str = "es") -> list:
    return [{"id": k, "nombre": v[3 if lang == "en" else 2]} for k, v in PALABRAS.items()]


_TITULO = re.compile(r"^[ \t]*(?:#{1,4}[ \t]*|\[[ \t]*)?([^\W\d_]{3,20})[ \t]*(?:\]|:|$)[ \t]*(.*)$")


def repartir(texto: str) -> list:
    """Un texto larguísimo -> [(palabra o None, trozo)]. Un título es una palabra clave al principio de un renglón: «Mundo:», «## Mecánica», «[objetos]»."""
    out: list = []
    actual, lineas = None, []

    def cerrar():
        trozo = "\n".join(lineas).strip()
        if trozo:
            out.append((actual, trozo))
        lineas.clear()

    for linea in (texto or "").splitlines():
        m = _TITULO.match(linea)
        k = palabra(m.group(1)) if m else None
        if k and (m.group(2) == "" or ":" in linea or "]" in linea):
            cerrar()
            actual = k
            if m.group(2).strip():
                lineas.append(m.group(2))
            continue
        lineas.append(linea)
    cerrar()
    return out


_RECUPERAR = re.compile(r"\b(?:recuper\w+|rescat\w+|conserv\w+|manten[eé]\w*|tra[eé]\b|traeme|recover|keep|bring back)\s+(?:de vuelta\s+)?([^.;!?\n]+)", re.I)


def recuperar(texto: str, clave: str | None = None) -> list:
    """«Recuperá la mecánica de planear» -> [{"que", "palabra", "cita"}]. Sin palabra clave del bloque, se deduce de lo nombrado."""
    out = []
    for m in _RECUPERAR.finditer(texto or ""):
        que = m.group(1).strip(" ,")[:300]
        k = clave or next((palabra(w) for w in re.findall(r"[^\W\d_]+", que) if palabra(w)), None)
        out.append({"que": que, "palabra": k, "cita": m.group(0).strip()[:320]})
    return out
