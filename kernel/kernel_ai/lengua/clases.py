"""Qué CLASE de cosa nombra una palabra (ropa, arma, animal…). Se deduce de la definición (el «género próximo»: «Chaqueta de tela…» → chaqueta → prenda → ropa)
en español, y de la cadena de hiperónimos de WordNet en inglés. Sin clase no se inventa una: queda vacía."""
from __future__ import annotations

import re
import unicodedata

CLASES = ("ropa", "calzado", "accesorio", "arma", "herramienta", "aparato", "recipiente", "mueble", "vehiculo", "edificio", "animal", "planta",
          "persona", "cuerpo", "comida", "material", "color", "lugar", "naturaleza")

ANCLAS_ES = {
    "ropa": "prenda vestimenta vestido indumentaria traje ropa uniforme",
    "calzado": "calzado zapato",
    "accesorio": "adorno joya alhaja accesorio complemento",
    "arma": "arma armamento",
    "herramienta": "herramienta utensilio instrumento útil",
    "aparato": "aparato máquina dispositivo artefacto mecanismo",
    "recipiente": "recipiente vasija envase receptáculo contenedor",
    "mueble": "mueble mobiliario",
    "vehiculo": "vehículo embarcación aeronave nave carruaje",
    "edificio": "edificio edificación construcción casa vivienda templo",
    "animal": "animal mamífero ave pez reptil anfibio insecto molusco crustáceo arácnido pájaro",
    "planta": "planta árbol arbusto hierba flor hongo",
    "persona": "persona hombre mujer individuo",
    "cuerpo": "órgano hueso músculo miembro extremidad",
    "comida": "alimento comida fruto fruta bebida manjar guiso dulce infusión",
    "material": "material sustancia metal tejido tela mineral piedra madera",
    "color": "color tono matiz",
    "lugar": "lugar sitio paraje territorio región zona recinto habitación aposento",
    "naturaleza": "fenómeno accidente astro",
}
ANCLAS_EN = {
    "footwear": "calzado", "clothing": "ropa", "garment": "ropa", "jewelry": "accesorio", "adornment": "accesorio", "weapon": "arma",
    "weaponry": "arma", "tool": "herramienta", "implement": "herramienta", "musical_instrument": "herramienta", "container": "recipiente",
    "furniture": "mueble", "vehicle": "vehiculo", "building": "edificio", "animal": "animal", "plant": "planta", "fungus": "planta",
    "person": "persona", "body_part": "cuerpo", "food": "comida", "beverage": "comida", "device": "aparato", "machine": "aparato",
    "fabric": "material", "substance": "material", "material": "material", "color": "color", "geological_formation": "naturaleza",
    "body_of_water": "naturaleza", "natural_phenomenon": "naturaleza", "location": "lugar", "area": "lugar", "room": "lugar", "structure": "edificio",
}
_ES = {p: c for c, ps in ANCLAS_ES.items() for p in ps.split()}

# palabras que encabezan una definición sin ser su género («Especie de sandalia», «Conjunto de prendas», «Cada una de las piezas»)
_VACIAS = frozenset("especie tipo clase modelo conjunto variedad forma nombre cada uno una unos unas el la los las de del que se con para por en o y "
                    "parte pieza término género genérico varios varias distintos distintas diferentes usado usada comúnmente generalmente normalmente gran pequeño pequeña antiguo antigua cierto cierta".split())


def clave(s: str) -> str:
    """Forma de búsqueda: minúsculas y sin acentos, pero la ñ se conserva (año no es ano)."""
    s = unicodedata.normalize("NFC", (s or "").strip().lower()).replace("ñ", "\x00")
    s = "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c))
    return s.replace("\x00", "ñ")


def genero_es(glosa: str) -> str:
    """El género próximo de una definición en español («Prenda de vestir que…» → «prenda»). Vacío si no hay."""
    for w in re.findall(r"[^\W\d_]+", re.sub(r"^\s*\([^)]*\)", "", glosa or "").lower())[:8]:
        if w not in _VACIAS and len(w) > 2:
            return w
    return ""


def clase_es(palabra: str, glosa: str, dominios: list, definicion_de, saltos: int = 4) -> str:
    """Clase de un sustantivo español. `definicion_de(palabra)` devuelve la glosa principal de otra palabra (o "") para subir por la cadena de géneros."""
    visto = {clave(palabra)}
    g = genero_es(glosa)
    for _ in range(saltos):
        if not g:
            break
        for cand in (g, g[:-1] if g.endswith("s") else g, g[:-2] if g.endswith("es") else g):
            if cand in _ES:
                return _ES[cand]
        if clave(g) in visto:
            break
        visto.add(clave(g))
        g = genero_es(definicion_de(g) or (definicion_de(g[:-1]) if g.endswith("s") else ""))
    d = {x.lower() for x in dominios}
    for dom, c in (("vestimenta", "ropa"), ("armas", "arma"), ("herramientas", "herramienta"), ("mamíferos", "animal"), ("aves", "animal"), ("peces", "animal"),
                   ("animales", "animal"), ("insectos", "animal"), ("plantas", "planta"), ("árboles", "planta"), ("frutas", "comida"), ("alimentos", "comida"),
                   ("gastronomía", "comida"), ("colores", "color"), ("vehículos", "vehiculo"), ("muebles", "mueble"), ("anatomía", "cuerpo")):
        if dom in d:
            return c
    return ""
