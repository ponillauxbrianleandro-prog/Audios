"""Del proyecto al juego: qué mecánicas pide, en qué orden se aprenden y cómo se arman los niveles. Determinista: el mismo pedido da el mismo juego."""
from __future__ import annotations

import hashlib
import re

from ..core.rng import rng
from . import faro, recetas
from .componer import nivel
from .tramos import MECANICAS, PISTAS

NOMBRES = {"doble_salto": ("Los escalones altos", "The high steps"), "impulso": ("El paso bajo", "The low pass"), "planear": ("La cornisa del viento", "The windy ledge"),
           "trepar": ("El pozo de enredaderas", "The vine well"), "llave": ("Las puertas cerradas", "The locked doors"), "palanca": ("Los puentes dormidos", "The sleeping bridges"),
           "nadar": ("La marea", "The tide"), "farol": ("La cueva del farol", "The lantern cave"), "final": ("El último faro", "The last lighthouse"),
           "trampolin": ("Los saltos imposibles", "The impossible leaps"), "viento": ("El paso de los vientos", "The pass of winds"), "gravedad": ("La orilla sin peso", "The weightless shore"),
           "turbo": ("La carrera del muelle", "The pier sprint"), "portal": ("Las puertas de luz", "The doors of light"), "plataforma": ("La balsa", "The raft")}
_NIEGA = r"(?:sin|no quiero|no hay|nada de|no puede|without|no)\s+(?:\w+\s+){0,2}"
_RELLENO = ("walker", "gap", "chain", "spikes", "flyer")


def mecanicas_pedidas(textos: list[str]) -> dict:
    """-> {"pedidas": {id: texto que la pidió}, "negadas": [ids]}."""
    pedidas, negadas = {}, set()
    for texto in textos:
        t = texto.lower()
        for mid, (_, _, patron, _) in MECANICAS.items():
            if re.search(rf"\b{_NIEGA}(?:{patron})(?!\w)", t):
                negadas.add(mid)
            elif re.search(rf"(?<!\w)(?:{patron})(?!\w)", t):
                pedidas.setdefault(mid, texto)
    return {"pedidas": {k: v for k, v in pedidas.items() if k not in negadas}, "negadas": sorted(negadas)}


def disenar(textos: list[str], *, semilla: int | None = None, lang: str = "es", minimo: int = 5, rechazadas=(), imposibles=()) -> dict:
    """El diseño: cada nivel presenta una mecánica, la combina con las ya aprendidas y el último las junta todas. Lo que no se pidió y hace falta para que
    el juego sea completo queda marcado como propuesto por Kernel (la persona puede sacarlo)."""
    m = mecanicas_pedidas(textos)
    m["negadas"] = sorted(set(m["negadas"]) | {x for x in rechazadas if x not in m["pedidas"]})
    m["pedidas"] = {k: v for k, v in m["pedidas"].items() if k not in imposibles}       # pedidas pero que no se pudieron aprender
    m["negadas"] = sorted(set(m["negadas"]) | set(imposibles))
    semilla = semilla if semilla is not None else int(hashlib.sha256("\n".join(textos).encode()).hexdigest()[:8], 16) % 100000
    r = rng(semilla, "diseno")
    orden = [k for k in MECANICAS if k in m["pedidas"]]
    libres = [str(k) for k in r.permutation([k for k in MECANICAS if k not in m["pedidas"] and k not in m["negadas"] and k not in recetas.EFECTOS])]
    propuestas = libres[:max(0, minimo - len(orden))]
    orden += propuestas
    if not orden:
        raise ValueError("el pedido niega todas las mecánicas disponibles: no queda juego que armar")
    i_lang = 1 if lang == "en" else 0
    plan = []
    for i, mid in enumerate(orden):
        sabidas = orden[:i]
        segs = [_RELLENO[int(r.integers(0, min(len(_RELLENO), 2 + i)))], mid]
        segs += [_RELLENO[int(r.integers(0, min(len(_RELLENO), 2 + i)))]]
        segs += [str(x) for x in r.permutation(sabidas)[:2]] + [mid]
        plan.append({"nombre": NOMBRES[mid][i_lang], "presenta": mid, "segmentos": segs})
    final = [str(x) for x in r.permutation(orden)]
    for k in range(len(final), 0, -2):
        final.insert(k, _RELLENO[int(r.integers(0, len(_RELLENO)))])
    plan.append({"nombre": NOMBRES["final"][i_lang], "presenta": "", "segmentos": final})
    return {"semilla": semilla, "mundo": faro.elegir(textos), "pedidas": m["pedidas"], "propuestas": propuestas, "negadas": m["negadas"], "mecanicas": orden, "niveles": plan}


def niveles(diseno: dict) -> list[dict]:
    """`variante` de un nivel: se rehace (otras medidas y enemigos, mismos segmentos) cuando el robot no lo pudo terminar."""
    out = []
    for i, p in enumerate(diseno["niveles"]):
        lv = nivel(diseno["semilla"] + 1009 * p.get("variante", 0), i, p["segmentos"], nombre=p["nombre"])
        if p["presenta"]:
            lv["pista"] = dict(zip(("es", "en"), PISTAS[p["presenta"]]))
        out.append(lv)
    return out
