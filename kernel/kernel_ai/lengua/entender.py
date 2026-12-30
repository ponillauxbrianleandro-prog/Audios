"""El puente entre los analizadores de pedidos y el diccionario.

Los analizadores reconocen su propio vocabulario (lo que el motor sabe hacer). Para todo lo demás preguntan acá, y cada palabra cae en una de tres:
  · equivalente: el diccionario la lleva a algo que el motor sabe hacer («pollera» → skirt) y se aplica;
  · entendida: se sabe qué es (con su definición) pero el motor todavía no la aplica: se muestra y queda como requisito del pedido;
  · desconocida: no está; se conserva tal cual, para buscarla o preguntarla. Ninguna se tira ni se cambia."""
from __future__ import annotations

from . import clases as C
from .diccionario import Diccionario

_OBJETOS = ("ropa", "calzado", "accesorio", "arma", "herramienta", "aparato", "recipiente", "mueble", "vehiculo", "edificio", "animal", "planta",
            "persona", "naturaleza", "lugar", "comida")
_cache: dict = {}


def diccionario() -> Diccionario:
    d = Diccionario()
    k = (str(d.base), str(d.propio))
    return _cache.setdefault(k, d)


def existe(palabra: str) -> bool:
    return diccionario().existe(palabra)


def equivalente(palabra: str, vocabulario, contexto: str = "") -> str | None:
    """La palabra del vocabulario del motor que nombra lo mismo (su lema o su traducción), solo para cosas concretas. None si no hay."""
    dic = diccionario()
    a = dic.elegir(palabra, contexto)
    if a is None or a.pos != "noun" or a.clase not in _OBJETOS:
        return None
    for cand in [a.palabra, *dic.lemas(palabra, a.lang), *[t.strip() for t in a.trad.split(",")]]:
        k = cand.lower()
        if k and k != palabra.lower() and (k in vocabulario or C.clave(k) in vocabulario):
            return k
    return None


def explicar(palabras: list, contexto: str = "", proyecto: str = "") -> tuple[list, list]:
    """-> (entendidas [{palabra, clase, glosa, fuente, origen}], desconocidas). No toca la red."""
    dic = diccionario()
    entendidas, desconocidas = [], []
    for p in palabras:
        a = dic.elegir(p, contexto, proyecto=proyecto)
        if a is None:
            if not dic.existe(p, proyecto):
                desconocidas.append(p)
            else:                                                       # forma conocida (conjugación) sin definición propia
                entendidas.append({"palabra": p, "clase": "", "glosa": "forma de " + ", ".join(dic.lemas(p, "es")[:2]), "fuente": "base", "origen": "base"})
            continue
        entendidas.append({"palabra": p, "clase": a.clase, "glosa": a.glosa[:200], "fuente": a.fuente, "origen": a.origen})
    return entendidas, desconocidas
