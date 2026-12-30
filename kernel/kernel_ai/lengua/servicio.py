"""Lo que la interfaz le pide a la lengua: saber el estado, buscar en línea las palabras desconocidas y recibir correcciones."""
from __future__ import annotations

from . import aprender as A
from . import clases as C
from .entender import diccionario

MAXIMO = 8                                  # palabras por tanda: la búsqueda es cortés (un pedido por segundo por sitio)


def _palabra(w) -> str:
    w = str(w or "").strip()
    if not 1 < len(w) <= 40 or not all(c.isalpha() or c in "-' " for c in w):
        raise ValueError(f"no es una palabra: {w[:40]!r}")
    return w


def estado() -> dict:
    return diccionario().estado()


def consultar(palabra: str, lang: str | None = None) -> dict:
    w = _palabra(palabra)
    return {"palabra": w, "acepciones": [a.to_dict() for a in diccionario().buscar(w, lang)[:12]]}


def aprender(palabras: list, lang: str = "es", proyecto: str = "", http=None) -> dict:
    lang = lang if lang in ("es", "en") else "es"
    dic = diccionario()
    out = []
    for w in [_palabra(p) for p in list(palabras or [])[:MAXIMO]]:
        if dic.buscar(w, proyecto=proyecto):
            a = dic.elegir(w, proyecto=proyecto)
            out.append({"palabra": w, "encontrada": True, "glosa": a.glosa, "clase": a.clase, "fuente": a.fuente, "motivo": ""})
            continue
        r = A.aprender(w, lang, dic, http=http, proyecto=proyecto)
        out.append({"palabra": w, "encontrada": r.encontrada, "glosa": r.glosa, "clase": r.clase, "fuente": r.fuente, "motivo": r.motivo,
                    "alcance": r.alcance})
    return {"resultados": out}


def corregir(palabra: str, significado: str, lang: str = "es", clase: str = "", proyecto: str = "") -> dict:
    w = _palabra(palabra)
    significado = str(significado or "").strip()
    if not significado:
        raise ValueError("falta qué significa")
    if clase and clase not in C.CLASES:
        raise ValueError(f"clase desconocida: {clase}")
    diccionario().corregir(w, lang if lang in ("es", "en") else "es", significado, clase, proyecto)
    return consultar(w, lang)
