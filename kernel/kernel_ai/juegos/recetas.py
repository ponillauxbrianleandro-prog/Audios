"""Mecánicas que Kernel APRENDE: reconoce qué efecto pide la palabra, prueba fuerzas distintas en Godot (el robot pasa el tramo con la mecánica y no sin ella),
se queda con la más suave que funciona (más un margen probado) y la guarda en los datos de la persona. Lo aprendido sirve para los juegos siguientes."""
from __future__ import annotations

import re
import tempfile
from pathlib import Path

from ..core import jsonio, paths

# efecto -> (nombre es, nombre en, cómo se la puede pedir, valores a ensayar del más suave al más fuerte, qué es el valor, pista es, pista en)
EFECTOS = {
    "trampolin": ("Trampolines", "Trampolines", r"trampol\w*|resortes?|rebot\w*|catapultas?|springs?|bounc\w*", (900.0, 1100.0, 1300.0, 1500.0), "velocidad de rebote",
                  "El trampolín te lanza hacia arriba.", "The trampoline launches you up."),
    "viento": ("Corrientes de viento", "Wind currents", r"viento|corrientes? de aire|ventiladores?|g[eé]is[eé]r\w*|wind|updrafts?|fans?|geysers?", (1500.0, 1900.0, 2300.0, 2800.0, 3300.0), "empuje",
               "El viento te sostiene: saltá adentro.", "The wind holds you: jump into it."),
    "gravedad": ("Gravedad baja", "Low gravity", r"gravedad|ingr[aá]vid\w*|antigravedad|gravity|zero[ -]?g", (0.8, 0.65, 0.5, 0.4, 0.3), "parte de la gravedad normal",
                 "Acá pesás menos: el salto llega lejos.", "You weigh less here: jumps go far."),
    "turbo": ("Turbo", "Speed boost", r"turbos?|aceler\w*|super ?velocidad|veloci\w+ extra|speed boost|boosters?", (1.4, 1.7, 2.0, 2.3, 2.7), "veces la velocidad normal",
              "Corré por las flechas y saltá en el borde.", "Run over the arrows and jump at the edge."),
    "portal": ("Portales", "Portals", r"portal(?:es)?|teletransport\w*|teleport\w*", (1.0,), "sin fuerza que ajustar",
               "Entrá al portal para salir arriba.", "Step into the portal to come out above."),
    "plataforma": ("Plataformas móviles", "Moving platforms", r"plataformas? (?:m[oó]vil\w*|que se mueven?)|balsas?|ascensores?|elevadores?|moving platforms?|rafts?|elevators?", (120.0, 170.0, 230.0), "velocidad",
                   "Esperá la plataforma y subite.", "Wait for the platform and hop on."),
}
# margen: se usa el valor siguiente al primero que funcionó (así una diferencia de cuadros no lo rompe), salvo donde más fuerte no es más fácil
CON_MARGEN = ("trampolin", "viento", "gravedad", "turbo")


class NoAprendida(ValueError):
    """Ningún valor probado cumple: se informa, no se inventa."""


def carpeta() -> Path:
    d = paths.home() / "mecanicas"
    d.mkdir(parents=True, exist_ok=True)
    return d


def sabida(efecto: str) -> dict | None:
    f = carpeta() / f"{efecto}.json"
    return jsonio.read_json(f) if f.is_file() else None


def reconocer(texto: str) -> list[str]:
    t = texto.lower()
    return [e for e, v in EFECTOS.items() if re.search(rf"(?<!\w)(?:{v[2]})(?!\w)", t)]


def aprender(efecto: str, *, progress=None, probar=None, palabra: str = "") -> dict:
    """Ensaya los valores en Godot y guarda el que funciona. `probar(carpeta)` se puede reemplazar en las pruebas."""
    from . import probar as P
    from .componer import escribir, nivel
    from ..game.spec import GameSpec

    valores = EFECTOS[efecto][3]
    (progress or (lambda f, m: None))(0.0, f"Aprendiendo «{EFECTOS[efecto][0]}»: ensayando {len(valores)} fuerzas en Godot…")
    with tempfile.TemporaryDirectory(prefix="kernel-receta-") as tmp:
        out = Path(tmp) / "g"
        niveles = [nivel(7, i, [efecto], nombre=f"{efecto}@{v}", prueba=efecto, valores={efecto: v}) for i, v in enumerate(valores)]
        escribir(GameSpec(name="Ensayo", platform="godot-pc", seed=7), niveles, out, quick=True)
        r = (probar or P.probar)(out)
    if not r.get("probado"):
        raise NoAprendida(f"no pude ensayar «{EFECTOS[efecto][0]}»: {r.get('motivo', 'sin Godot')}")
    ensayos = [{"valor": v, "con": x["con"]["won"], "sin": x["sin"]["won"]} for v, x in zip(valores, r["ensayos"])]
    buenos = [i for i, e in enumerate(ensayos) if e["con"] and not e["sin"]]
    if not buenos:
        raise NoAprendida(f"no encontré una fuerza para «{EFECTOS[efecto][0]}» con la que el tramo se pase solo gracias a ella: {ensayos}")
    i = buenos[0]
    if efecto in CON_MARGEN and i + 1 in buenos:
        i += 1
    ficha = {"efecto": efecto, "valor": valores[i], "que_es": EFECTOS[efecto][4], "palabra": palabra, "ensayos": ensayos}
    jsonio.write_json(carpeta() / f"{efecto}.json", ficha)
    return ficha
