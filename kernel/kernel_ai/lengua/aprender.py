"""Buscar de verdad una palabra que no está en el diccionario: Wikcionario en el idioma del pedido y, si no la tiene, Wikipedia.

Lo hallado se guarda con su fuente y una confianza. Si no hay red, el servicio pide esperar o no aparece nada, NO se inventa un significado: se devuelve
«pregunta» y la palabra sigue en el pedido tal como se escribió."""
from __future__ import annotations

import re
import urllib.parse
from dataclasses import dataclass, field

from ..research.http import FetchError, Polite
from . import clases as C
from .diccionario import Diccionario

_HOSTS = {"wiktionary": "{lang}.wiktionary.org", "wikipedia": "{lang}.wikipedia.org"}
_SECCION = {"es": "Español", "en": "English"}
_CONFIANZA = {"wiktionary": 0.75, "wikipedia": 0.55}


@dataclass
class Resultado:
    palabra: str
    encontrada: bool
    glosa: str = ""
    clase: str = ""
    fuente: str = ""
    confianza: float = 0.0
    alcance: str = ""                       # general (sirve para próximos juegos) | proyecto (solo este)
    motivo: str = ""                        # por qué no se encontró: sin_red | limite | no_figura
    consultado: list = field(default_factory=list)


def _extracto(http: Polite, host: str, titulo: str, solo_intro: bool) -> str:
    q = {"action": "query", "prop": "extracts", "explaintext": "1", "format": "json", "redirects": "1", "titles": titulo}
    if solo_intro:
        q["exintro"] = "1"
    r = http.get(f"https://{host}/w/api.php?{urllib.parse.urlencode(q)}", accept=("application/json",))
    paginas = (r.json().get("query") or {}).get("pages") or {}
    return next((p.get("extract") or "" for p in paginas.values()), "")


def definicion_wiktionary(extracto: str, lang: str) -> str:
    """La primera definición de la sección del idioma pedido. El texto plano de Wikcionario trae encabezados «== Español ==», «=== … ===» y debajo las
    definiciones (en español, un número y el área en una línea y la definición en la siguiente)."""
    m = re.search(rf"^== *{_SECCION.get(lang, lang)} *==$(.*?)(?=^== [^=]|\Z)", extracto, re.M | re.S)
    if not m:
        return ""
    lineas = [l.strip() for l in m.group(1).split("\n")]
    en_categoria = False
    for i, l in enumerate(lineas):
        if l.startswith("="):
            en_categoria = bool(re.search(r"sustantivo|adjetivo|verbo|adverbio|locución|noun|adjective|verb|adverb|phrase", l, re.I))
            continue
        if not en_categoria or not l:
            continue
        if lang == "es":
            if re.match(r"^\d+(\s|$)", l):                                  # «1 Indumentaria»: la definición es la línea que sigue
                return next((x for x in lineas[i + 1:] if x and not x.startswith("=")), "")
            continue
        if i and lineas[i - 1] and not lineas[i - 1].startswith("="):       # en inglés, tras la línea del lema vienen las definiciones
            return l
    return ""


def buscar_en_linea(palabra: str, lang: str = "es", http: Polite | None = None) -> Resultado:
    http = http or Polite()
    res = Resultado(palabra, False, motivo="no_figura")
    for fuente, host in _HOSTS.items():
        host = host.format(lang=lang)
        titulos = [palabra.lower()] if fuente == "wiktionary" else [palabra]
        for t in titulos:
            res.consultado.append(f"{host}: {t}")
            try:
                texto = _extracto(http, host, t, fuente == "wikipedia")
            except FetchError as e:
                res.motivo = "limite" if e.kind in ("rate_limited", "forbidden") else "sin_red"
                break
            except ValueError:                                              # respuesta que no es JSON (p. ej. un aviso de límite)
                res.motivo = "limite"
                break
            glosa = definicion_wiktionary(texto, lang) if fuente == "wiktionary" else re.split(r"(?<=\.)\s", texto.strip())[0]
            if glosa and not re.search(r"puede referirse a|may refer to", glosa):
                res.encontrada, res.motivo, res.glosa = True, "", glosa[:600]
                res.fuente, res.confianza = f"https://{host}/wiki/{urllib.parse.quote(t)}", _CONFIANZA[fuente]
                return res
    return res


def clasificar(palabra: str, glosa: str, lang: str, dic: Diccionario) -> str:
    def definicion(w):
        return next((a.glosa for a in dic.buscar(w, lang) if a.pos == "noun"), "")

    if lang == "es":
        return C.clase_es(palabra, glosa, [], definicion)
    for w in re.findall(r"[a-z]{3,}", glosa.lower())[:10]:
        clase = next((a.clase for a in dic.buscar(w, "en") if a.pos == "noun" and a.clase), "")
        if clase:
            return clase
    return ""


def aprender(palabra: str, lang: str, dic: Diccionario, *, http: Polite | None = None, proyecto: str = "") -> Resultado:
    """Busca, entiende y guarda. Lo que tiene clase conocida (un objeto, una prenda, un animal…) y está en el Wikcionario sirve para próximos juegos;
    lo demás queda en el proyecto que lo pidió."""
    res = buscar_en_linea(palabra, lang, http)
    if not res.encontrada:
        return res
    res.clase = clasificar(palabra, res.glosa, lang, dic)
    res.alcance = "general" if res.clase and res.confianza >= 0.7 else "proyecto"
    dic.guardar(palabra, lang, res.glosa, clase=res.clase, fuente=res.fuente, confianza=res.confianza,
                proyecto=proyecto if res.alcance == "proyecto" else "")
    return res
