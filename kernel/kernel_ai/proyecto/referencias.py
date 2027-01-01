"""«Imagen 6: solo el frasco»: qué imagen, qué se toma, qué se deja afuera y para qué. Reglas sobre el texto; lo que no está dicho queda vacío (y se pregunta)."""
from __future__ import annotations

import re

_NUM = r"(?:la\s+|the\s+)?(?:imagen|imagem|image|img|foto|photo|referencia|reference)\s*(?:n[º°o]?\.?\s*)?#?\s*(\d+)"
_ASPECTOS = (("silueta", r"silueta|silhouette|forma(?!\s+de\s+(?:jugar|caminar))|shape"), ("colores", r"colores|paleta|colou?rs?|palette"),
             ("ropa", r"ropa|vestimenta|cloth(?:es|ing)|outfit"), ("estilo", r"estilo|style"), ("pose", r"\bpose\b|postura"), ("material", r"materiales?|textura|materials?|texture"),
             ("arquitectura", r"arquitectura|architecture|edificios?"), ("iluminacion", r"iluminaci[oó]n|luz|lighting"), ("disposicion", r"disposici[oó]n|plano|layout|mapa"),
             ("camara", r"c[aá]mara|encuadre|camera"), ("proporciones", r"proporciones|proportions"))
_SOLO = re.compile(r"\b(?:s[oó]lo|solamente|[uú]nicamente|nada m[aá]s que|only|just)\s+(?:para\s+)?(?:los?\s+|las?\s+|el\s+|the\s+|for\s+(?:the\s+)?)?([^.,;:]+)", re.I)
_SIN = re.compile(r"\b(?:sin|no\s+(?:copies|uses|tomes|quiero|incluyas)|menos|except|without|not)\s+(?:a\s+|al\s+|el\s+|la\s+|los\s+|las\s+|the\s+)?([^.,;:]+)", re.I)
_USO = re.compile(r"\b(?:como|para\s+usar(?:lo|la)?\s+(?:como|en)|lo\s+vas\s+a\s+usar\s+(?:como|en)|us[aá]l[oa]\s+(?:como|en)|as|use\s+it\s+(?:as|for))\s+([^.;]+)", re.I)
_TOMAR = re.compile(r"\b(?:recuper\w+|tom[aá]\w*|copi[aá]\w*|us[aá]|quiero|take|keep)\s+(?:a\s+)?(?:los?\s+|las?\s+|el\s+|the\s+)?([^.,;:]+?)\s+(?:de|of|from)\s+(?:la\s+|the\s+)?(?:imagen|foto|image|referencia|photo)", re.I)
_SIGUE = re.compile(r"^\s*(?:lo|la|los|las|ese|esa|eso|it|that)\b", re.I)


def _primero(patron, texto: str) -> str:
    m = patron.search(texto)
    return m.group(1).strip() if m else ""


def interpretar(texto: str) -> list[dict]:
    """-> [{numero, tomar, excluir, uso, aspectos, cita}] en orden de aparición. Una oración que empieza con «lo/la…» sigue hablando de la imagen anterior."""
    out: dict = {}
    ultimo = None
    for oracion in re.split(r"(?<=[.;!?])\s+|\n", texto or ""):
        numeros = [int(n) for n in re.findall(_NUM, oracion, re.I)]
        if numeros:
            partes = re.split(f"(?={_NUM})", oracion, flags=re.I)
            trozos = [p for p in partes if p and re.match(_NUM, p, re.I)] if len(set(numeros)) > 1 else [oracion]
            for trozo in trozos:
                m = re.search(_NUM, trozo, re.I)
                if not m:
                    continue
                ultimo = int(m.group(1))
                r = out.setdefault(ultimo, {"numero": ultimo, "tomar": "", "excluir": "", "uso": "", "aspectos": [], "cita": ""})
                _sumar(r, trozo.strip(" ,"))
        elif ultimo is not None and _SIGUE.match(oracion):
            _sumar(out[ultimo], oracion.strip())
        else:
            ultimo = None
    return list(out.values())


def _sumar(r: dict, oracion: str) -> None:
    resto = re.sub(_NUM, " ", oracion, flags=re.I)
    r["cita"] = f"{r['cita']} {oracion}".strip()
    r["tomar"] = r["tomar"] or _primero(_TOMAR, oracion)
    excluir = _primero(_SIN, resto)
    sin_exclusion = _SIN.sub(" ", resto)
    solo = _primero(_SOLO, sin_exclusion)
    uso = _primero(_USO, sin_exclusion)
    if solo:
        solo = re.split(r"\s+(?:como|as)\s+", solo)[0].strip()
    if not solo:                                                    # «imagen 3: el sombrero», «imagen 2 para la ropa»
        m = re.match(r"\s*(?::|-|,)?\s*(?:es\s+)?(?:para|es|is|for)?\s*(?:los?\s+|las?\s+|el\s+|la\s+|the\s+)?([^.,;:]+)", sin_exclusion, re.I)
        solo = m.group(1).strip() if m and re.match(r"\s*(?::|para\b|for\b)", sin_exclusion, re.I) else ""
    r["tomar"] = r["tomar"] or solo
    r["excluir"] = r["excluir"] or excluir
    r["uso"] = r["uso"] or uso
    for nombre, patron in _ASPECTOS:
        if re.search(patron, sin_exclusion, re.I) and nombre not in r["aspectos"]:
            r["aspectos"].append(nombre)
