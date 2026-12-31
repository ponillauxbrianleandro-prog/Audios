"""El mundo original de Kernel, «el mar de los faros»: un archipiélago hundido al anochecer. Héroe, criaturas, objetos, cielo, paisaje, suelo y música propios,
pintados con los mismos pinceles que el resto de la app. Se usa cuando el pedido habla del mar, de faros o de la noche, o cuando no pide ningún escenario."""
from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np

from ..core import synth
from ..core.rng import rng
from ..game import art as A
from ..render import sdf
from ..render.sdf import Scene

ID = "faro"
NOMBRE = ("El mar de los faros", "The lighthouse sea")
_PIDE = r"faro|mar\b|océano|oceano|costa|isla|muelle|puerto|noche|marinero|barco|lighthouse|sea\b|ocean|coast|island|harbou?r|night|sailor|ship"
_OTRO = r"bosque|selva|desierto|nieve|hielo|espacio|planeta|ciudad|castillo|volcán|volcan|pradera|granja|forest|jungle|desert|snow|space|planet|city|castle|volcano|farm"


def elegir(textos: list[str]) -> str:
    """"faro" si el pedido lo pide o no dice dónde pasa; "" si pide otro escenario (ahí va el arte general, sin imponer el mar)."""
    t = " ".join(textos).lower()
    if re.search(rf"(?<!\w)(?:{_PIDE})", t):
        return ID
    return "" if re.search(rf"(?<!\w)(?:{_OTRO})", t) else ID


# colores del mundo
NOCHE, AZUL, HORIZONTE, CORAL, LUNA = "#10142e", "#27346b", "#8a5a8c", "#f08a6a", "#fff1cf"
MAR, MAR_OSCURO, ESPUMA = "#173a5e", "#0b1f38", "#7fd0d8"
PIEDRA, PIEDRA_OSC, MUSGO, MUSGO_CLARO = "#4c5575", "#2b3150", "#2f8f83", "#63c9a8"
MADERA, MADERA_OSC = "#8a5a48", "#55343a"
AMARILLO, AMARILLO_OSC, ROJO, PIEL, PELO, TINTA, BLANCO = "#ffc93f", "#d9922b", "#e8555a", "#f2c3a0", "#43283a", "#161327", "#fbf6ec"
LUZ, VIDRIO, HIERRO = "#ffe58a", "#6ff0e0", "#9fb0cc"

PALETA = [NOCHE, AZUL, HORIZONTE, CORAL, LUNA, MAR, MAR_OSCURO, ESPUMA, PIEDRA, PIEDRA_OSC, MUSGO, MUSGO_CLARO, MADERA, MADERA_OSC, AMARILLO, AMARILLO_OSC, ROJO, PIEL,
          PELO, TINTA, BLANCO, LUZ, VIDRIO, HIERRO]
ROLES = {"grass": MUSGO, "earth": PIEDRA_OSC, "leaf": MUSGO, "leaf_dark": "#1d5a63", "stone": PIEDRA, "wood": MADERA, "metal": HIERRO, "accent": ROJO, "gold": AMARILLO,
         "gem": VIDRIO, "sky": AZUL, "water": MAR, "dark": TINTA, "white": BLANCO}


def capsula(mode: str = "cel"):
    return A.default_capsule(PALETA, mode=mode, name=NOMBRE[0])


def _p(nombre, forma, color, z, vol=0.05, **k):
    return (nombre, forma, color, z, vol, k)


def _escena(partes) -> Scene:
    sc = Scene(palette=A._pal(ROLES))
    for nm, forma, color, z, vol, k in partes:
        sc.add(nm, forma, color, z=z, inflate=vol, group=k.get("group", nm), shade=k.get("shade", 1.0), alpha=k.get("alpha", 1.0), spec=k.get("spec", 0.0))
    return sc


def pintar(sc: Scene, lado: int, *, seed: int = 0, tinta: bool = True) -> np.ndarray:
    """El pincel de este mundo: tres tonos (luz cálida, medio, sombra violeta), tinta entre las partes, luz de luna en el borde y grano de pincelada."""
    n = lado * 2
    R = sdf.render_scene(sc, n)
    albedo, luz, a = R["albedo"], R["light"], R["mask"]
    planos = np.array([p.shade < 0.4 for p in sc.parts] + [True])[R["part_id"]]
    calida = albedo + (_rgb(LUZ) - albedo) * 0.22
    sombra = albedo * np.array([0.64, 0.56, 0.80], np.float32)
    tono = lambda borde: np.clip((luz - borde) / 0.05 + 0.5, 0, 1)[..., None]          # noqa: E731  escalón suave entre tonos
    img = sombra + (albedo - sombra) * tono(0.46)
    img = img + (calida - img) * tono(0.80)
    img = np.where(planos[..., None], albedo, img)
    img = np.clip(img + (R["rgb"] - albedo * np.clip(0.55 + 0.62 * luz, 0, 1)[..., None]).clip(0, 1), 0, 1)          # brillos especulares
    dentro = a > 0.5
    k = max(2, n // 150)
    corrido = np.roll(dentro, (0, k), (0, 1))                      # borde izquierdo de la silueta: reflejo frío de la noche
    img = np.where((dentro & ~corrido)[..., None], img + (_rgb("#8fb4ff") - img) * 0.55, img)
    if tinta:
        nombres = {g: i for i, g in enumerate(sorted({p.group for p in sc.parts}))}
        grupo = np.array([nombres[p.group] for p in sc.parts] + [-1])[R["part_id"]]
        raya = np.zeros_like(dentro)
        for eje in (0, 1):
            for paso in (max(1, n // 260), -max(1, n // 260)):
                raya |= (grupo != np.roll(grupo, paso, eje)) & dentro & np.roll(dentro, paso, eje)
        img = np.where(raya[..., None], img * 0.42 + _rgb(TINTA) * 0.2, img)
    r = rng(seed, "grano", lado)                                  # grano: pinceladas cortas e inclinadas que suben o bajan apenas el valor
    g = r.standard_normal((n // 3 + 1, n // 3 + 1)).astype(np.float32)
    g = np.kron(g, np.ones((3, 3), np.float32))[:n, :n]
    g = sum(np.roll(g, (i, i), (0, 1)) for i in range(9)) / 9.0
    img = np.clip(img * (1.0 + 0.09 * g / (g.std() + 1e-6) * 0.5)[..., None], 0, 1)
    rgba = np.dstack([img * a[..., None], a]).astype(np.float32)
    chico = rgba.reshape(lado, 2, lado, 2, 4).mean((1, 3))           # promedio con alfa premultiplicado: bordes limpios
    chico[..., :3] = chico[..., :3] / np.maximum(chico[..., 3:4], 1e-6)
    return np.clip(chico, 0, 1)


def _cap(a, b, r0, r1=None):
    return {"type": "capsule", "a": a, "b": b, "r0": r0, "r1": r0 if r1 is None else r1}


def _el(c, r, rot=0.0):
    return {"type": "ellipse", "c": c, "r": r, "rot": rot}


def _ci(c, r):
    return {"type": "circle", "c": c, "r": r}


def _po(pts, redondo=0.012):
    return {"type": "poly", "pts": pts, "round": redondo}


def _rb(c, size, redondo=0.02):
    return {"type": "rbox", "c": c, "size": size, "round": redondo}


# ------------------------------------------------------------------------------------------ Luma, la guardafaros
def _luma(pies_adel, pies_atras, sube: float = 0.0, brazo: float = 0.0, festeja: bool = False) -> Scene:
    """De perfil, mirando a la derecha. `pies_*`: (x, y) de cada bota; `sube`: rebote del cuerpo; `brazo`: balanceo."""
    y = -sube
    cadera = (0.47, 0.70 + y)
    P = []

    def pierna(nombre, pie, z, col):
        rodilla = ((cadera[0] + pie[0]) / 2 + 0.045, (cadera[1] + pie[1]) / 2)
        P.append(_p(nombre + "1", _cap(cadera, rodilla, 0.05, 0.043), col, z, 0.05, group=nombre))
        P.append(_p(nombre + "2", _cap(rodilla, (pie[0], pie[1] - 0.04), 0.043, 0.036), col, z, 0.04, group=nombre))
        P.append(_p(nombre + "bota", _po([(pie[0] - 0.045, pie[1] - 0.075), (pie[0] + 0.03, pie[1] - 0.075), (pie[0] + 0.085, pie[1] - 0.02), (pie[0] + 0.075, pie[1] + 0.012), (pie[0] - 0.048, pie[1] + 0.012)], 0.02),
                    MADERA_OSC, z + 1, 0.05, group=nombre + "bota"))

    pierna("atras", pies_atras, 1, "#2c3a66")
    pierna("adel", pies_adel, 8, "#3a4c85")
    # bufanda que vuela hacia atrás
    vuelo = 0.03 + 0.5 * sube + 0.03 * brazo
    P.append(_p("bufanda_cola", _po([(0.43, 0.43 + y), (0.24, 0.40 + y - vuelo), (0.13, 0.46 + y - vuelo), (0.25, 0.47 + y - vuelo * 0.5), (0.42, 0.49 + y)], 0.02), ROJO, 2, 0.04, group="bufanda"))
    # impermeable
    P.append(_p("abrigo", _po([(0.40, 0.45 + y), (0.56, 0.45 + y), (0.66, 0.73 + y), (0.58, 0.755 + y), (0.36, 0.75 + y), (0.33, 0.70 + y)], 0.045), AMARILLO, 5, 0.13, group="abrigo"))
    P.append(_p("solapa", _po([(0.53, 0.47 + y), (0.585, 0.47 + y), (0.63, 0.73 + y), (0.59, 0.74 + y)], 0.008), AMARILLO_OSC, 6, 0.02, group="abrigo"))
    for i in range(3):
        P.append(_p(f"boton{i}", _ci((0.556 + 0.012 * i, 0.53 + 0.065 * i + y), 0.012), TINTA, 7, 0.012, group="boton"))
    P.append(_p("cinto", _cap((0.37, 0.655 + y), (0.62, 0.66 + y), 0.014), MADERA_OSC, 7, 0.01, group="cinto"))
    # cabeza con capucha
    cx, cy = 0.50, 0.29 + y
    P.append(_p("capucha", _el((cx - 0.02, cy - 0.005), (0.185, 0.18), -8), AMARILLO, 9, 0.17, group="capucha"))
    P.append(_p("punta", _po([(cx - 0.17, cy - 0.04), (cx - 0.29, cy + 0.075), (cx - 0.13, cy + 0.085)], 0.035), AMARILLO, 8, 0.08, group="capucha"))
    P.append(_p("vuelta", _el((cx + 0.065, cy + 0.022), (0.152, 0.162)), AMARILLO_OSC, 10, 0.05, group="vuelta"))
    P.append(_p("cara", _el((cx + 0.085, cy + 0.035), (0.132, 0.14)), PIEL, 11, 0.09, group="cara"))
    P.append(_p("flequillo", _po([(cx - 0.03, cy - 0.04), (cx + 0.05, cy - 0.105), (cx + 0.18, cy - 0.055), (cx + 0.185, cy - 0.005), (cx + 0.11, cy - 0.04), (cx + 0.08, cy + 0.01), (cx + 0.03, cy - 0.03), (cx - 0.02, cy + 0.06)], 0.012), PELO, 12, 0.045, group="pelo"))
    if festeja:
        P.append(_p("ojo", {"type": "bezier_ribbon", "ctrl": [(cx + 0.095, cy + 0.035), (cx + 0.115, cy + 0.005), (cx + 0.135, cy + 0.01), (cx + 0.15, cy + 0.035)], "widths": [0.007, 0.012, 0.012, 0.007]}, TINTA, 13, 0.0, group="ojo", shade=0.0))
    else:
        P.append(_p("ojo", _el((cx + 0.125, cy + 0.025), (0.02, 0.032)), TINTA, 13, 0.0, group="ojo", shade=0.0))
        P.append(_p("brillo", _ci((cx + 0.132, cy + 0.014), 0.008), BLANCO, 14, 0.0, group="brillo", shade=0.0))
    P.append(_p("mejilla", _el((cx + 0.1, cy + 0.082), (0.026, 0.015)), "#f2908a", 13, 0.0, group="mejilla", alpha=0.85))
    P.append(_p("bufanda", _cap((0.42, 0.455 + y), (0.585, 0.445 + y), 0.04), ROJO, 15, 0.04, group="bufanda"))
    # brazo y farol
    hombro = (0.47, 0.50 + y)
    mano = (0.74 + 0.04 * brazo, 0.585 + y - 0.03 * brazo) if not festeja else (0.77, 0.22 + y)
    codo = ((hombro[0] + mano[0]) / 2 - 0.02, (hombro[1] + mano[1]) / 2 + (0.055 if not festeja else 0.03))
    P.append(_p("brazo1", _cap(hombro, codo, 0.048, 0.042), AMARILLO, 16, 0.05, group="brazo"))
    P.append(_p("brazo2", _cap(codo, mano, 0.042, 0.033), AMARILLO, 16, 0.04, group="brazo"))
    P.append(_p("mano", _ci((mano[0] + 0.015, mano[1]), 0.032), PIEL, 17, 0.03, group="mano"))
    fx, fy = mano[0] + 0.035, mano[1] + 0.12
    P.append(_p("aro", {"type": "sub", "a": _ci((fx, mano[1] + 0.028), 0.032), "b": _ci((fx, mano[1] + 0.028), 0.019)}, HIERRO, 16, 0.01, group="farol"))
    P.append(_p("tapa", _po([(fx - 0.072, fy - 0.056), (fx + 0.072, fy - 0.056), (fx + 0.026, fy - 0.092), (fx - 0.026, fy - 0.092)], 0.008), HIERRO, 18, 0.03, group="farol", spec=0.6))
    P.append(_p("vidrio", _el((fx, fy), (0.062, 0.068)), LUZ, 18, 0.05, group="vidrio", shade=0.15, spec=0.8))
    P.append(_p("llama", _el((fx, fy + 0.006), (0.018, 0.028)), BLANCO, 19, 0.01, group="llama", shade=0.0))
    P.append(_p("reja", _cap((fx, fy - 0.056), (fx, fy + 0.066), 0.005), HIERRO, 20, 0.0, group="farol"))
    P.append(_p("fondo_farol", _rb((fx, fy + 0.076), (0.125, 0.026), 0.008), HIERRO, 20, 0.02, group="farol", spec=0.5))
    return _escena(P)


def heroe():
    quieta = _luma((0.545, 0.925), (0.40, 0.925))
    frames = [("idle", quieta, False),
              ("walk", _luma((0.68, 0.905), (0.27, 0.89), 0.0, 1.0), False),
              ("run", _luma((0.49, 0.93), (0.33, 0.80), 0.035, 0.0), False),
              ("walk_m", _luma((0.30, 0.89), (0.66, 0.905), 0.0, -1.0), False),
              ("run_m", _luma((0.36, 0.80), (0.50, 0.93), 0.035, 0.0), False),
              ("jump", _luma((0.63, 0.83), (0.30, 0.845), 0.04, 1.0), False),
              ("cheer", _luma((0.56, 0.925), (0.38, 0.925), 0.03, 0.0, festeja=True), False)]
    return frames


# ------------------------------------------------------------------------------------------ criaturas y objetos
def cangrejo() -> Scene:
    P = []
    for s in (-1, 1):
        for i, (dx, dy) in enumerate(((0.27, 0.90), (0.34, 0.83), (0.38, 0.74))):
            P.append(_p(f"pata{s}{i}", _cap((0.5 + s * 0.16, 0.66), (0.5 + s * dx, 0.70 - 0.02 * i), 0.035, 0.028), "#b8404f", 1, 0.03, group=f"pata{s}{i}"))
            P.append(_p(f"una{s}{i}", _cap((0.5 + s * dx, 0.70 - 0.02 * i), (0.5 + s * (dx + 0.04), dy), 0.028, 0.012), "#b8404f", 1, 0.02, group=f"pata{s}{i}"))
        bx = 0.5 + s * 0.33
        P.append(_p(f"brazo{s}", _cap((0.5 + s * 0.2, 0.55), (bx, 0.42), 0.04), "#b8404f", 2, 0.04, group=f"brazo{s}"))
        P.append(_p(f"pinza{s}", {"type": "sub", "a": _el((bx + s * 0.02, 0.34), (0.11, 0.125), s * 25), "b": _po([(bx + s * 0.02, 0.33), (bx + s * 0.02, 0.17), (bx + s * 0.13, 0.20)])}, ROJO, 3, 0.09, group=f"pinza{s}"))
        P.append(_p(f"tallo{s}", _cap((0.5 + s * 0.09, 0.50), (0.5 + s * 0.11, 0.36), 0.022), ROJO, 4, 0.02, group=f"tallo{s}"))
        P.append(_p(f"ojo{s}", _ci((0.5 + s * 0.11, 0.33), 0.055), BLANCO, 8, 0.05, group=f"ojo{s}"))
        P.append(_p(f"pupila{s}", _ci((0.5 + s * 0.11 + 0.012, 0.335), 0.026), TINTA, 9, 0.0, group=f"pupila{s}", shade=0.0))
    P.append(_p("caparazon", _el((0.5, 0.64), (0.27, 0.19)), ROJO, 6, 0.17, group="cuerpo", spec=0.4))
    P.append(_p("panza", _el((0.5, 0.72), (0.18, 0.085)), CORAL, 7, 0.05, group="panza"))
    P.append(_p("boca", {"type": "bezier_ribbon", "ctrl": [(0.44, 0.67), (0.47, 0.645), (0.53, 0.645), (0.56, 0.67)], "widths": [0.008, 0.014, 0.014, 0.008]}, TINTA, 10, 0.0, group="boca", shade=0.0))
    for i, (x, y) in enumerate(((0.38, 0.54), (0.6, 0.52), (0.5, 0.5))):
        P.append(_p(f"mancha{i}", _ci((x, y), 0.022), CORAL, 7, 0.01, group="mancha"))
    return _escena(P)


def medusa() -> Scene:
    P = []
    for i, x in enumerate((0.30, 0.40, 0.50, 0.60, 0.70)):
        d = 0.05 if i % 2 else -0.05
        P.append(_p(f"hilo{i}", {"type": "bezier_ribbon", "ctrl": [(x, 0.50), (x + d, 0.66), (x - d, 0.76), (x + d * 0.6, 0.93 - 0.05 * (i % 2))], "widths": [0.028, 0.022, 0.015, 0.006]},
                    "#c58be0" if i % 2 else VIDRIO, 1, 0.02, group=f"hilo{i}", alpha=0.92))
    P.append(_p("campana", {"type": "sub", "a": _el((0.5, 0.43), (0.29, 0.27)), "b": _rb((0.5, 0.67), (0.7, 0.24), 0.0)}, "#9b6fd6", 3, 0.2, group="campana", spec=0.7, alpha=0.95))
    for i, x in enumerate((0.27, 0.385, 0.5, 0.615, 0.73)):
        P.append(_p(f"faldon{i}", _ci((x, 0.545), 0.055), "#c58be0", 4, 0.04, group="faldon"))
    for s in (-1, 1):
        P.append(_p(f"ojo{s}", _el((0.5 + s * 0.085, 0.43), (0.032, 0.046)), TINTA, 6, 0.0, group=f"ojo{s}", shade=0.0))
        P.append(_p(f"brillo{s}", _ci((0.5 + s * 0.085 + 0.01, 0.414), 0.012), BLANCO, 7, 0.0, group="brillo", shade=0.0))
    P.append(_p("luz", _el((0.42, 0.27), (0.085, 0.045), -25), BLANCO, 5, 0.01, group="luz", alpha=0.7, shade=0.0))
    return _escena(P)


def perla() -> Scene:
    return _escena([_p("halo", _ci((0.5, 0.5), 0.40), AMARILLO, 0, 0.40, spec=0.8), _p("nucleo", _ci((0.5, 0.5), 0.27), LUZ, 1, 0.27, spec=0.9, shade=0.4),
                    _p("brillo", _ci((0.40, 0.39), 0.085), BLANCO, 2, 0.08, shade=0.0)])


def lente() -> Scene:
    """El premio escondido: una lente de faro con su marco de bronce."""
    P = [_p("marco", _po([(0.5, 0.05), (0.88, 0.30), (0.88, 0.70), (0.5, 0.95), (0.12, 0.70), (0.12, 0.30)], 0.04), AMARILLO_OSC, 0, 0.1, spec=0.6),
         _p("cristal", _po([(0.5, 0.15), (0.79, 0.34), (0.79, 0.66), (0.5, 0.85), (0.21, 0.66), (0.21, 0.34)], 0.02), VIDRIO, 1, 0.3, spec=0.9, shade=0.7)]
    for i, y in enumerate((0.34, 0.5, 0.66)):
        P.append(_p(f"anillo{i}", _rb((0.5, y), (0.5, 0.028), 0.014), BLANCO, 2, 0.01, alpha=0.75, shade=0.2))
    P.append(_p("destello", _po([(0.34, 0.2), (0.38, 0.32), (0.5, 0.36), (0.38, 0.40), (0.34, 0.52), (0.30, 0.40), (0.18, 0.36), (0.30, 0.32)], 0.006), BLANCO, 3, 0.0, shade=0.0))
    return _escena(P)


def poste(encendido: bool) -> Scene:
    """Punto de control: un farol de muelle apagado que se enciende al pasar."""
    P = [_p("pie", _el((0.5, 0.955), (0.2, 0.04)), PIEDRA, 0, 0.03), _p("poste", _rb((0.5, 0.6), (0.075, 0.72), 0.02), MADERA_OSC, 1, 0.04),
         _p("brazo", _cap((0.5, 0.27), (0.68, 0.22), 0.018), HIERRO, 2, 0.02), _p("cadena", _cap((0.68, 0.22), (0.68, 0.3), 0.008), HIERRO, 2, 0.01),
         _p("tapa", _po([(0.58, 0.34), (0.78, 0.34), (0.72, 0.28), (0.64, 0.28)], 0.008), HIERRO, 4, 0.04, spec=0.5),
         _p("vidrio", _rb((0.68, 0.43), (0.15, 0.18), 0.05), LUZ if encendido else "#3b4266", 3, 0.08, shade=0.2 if encendido else 0.8, spec=0.8),
         _p("base", _rb((0.68, 0.535), (0.18, 0.035), 0.012), HIERRO, 4, 0.03)]
    if encendido:
        P.append(_p("llama", _el((0.68, 0.43), (0.028, 0.05)), BLANCO, 5, 0.01, shade=0.0))
    return _escena(P)


def faro_meta() -> Scene:
    """La llegada: un faro chico con la luz encendida."""
    P = [_p("roca", _el((0.5, 0.95), (0.33, 0.07)), PIEDRA_OSC, 0, 0.07),
         _p("torre", _po([(0.34, 0.93), (0.66, 0.93), (0.59, 0.30), (0.41, 0.30)], 0.015), BLANCO, 1, 0.14)]
    for i, (y0, y1) in enumerate(((0.42, 0.54), (0.68, 0.80))):
        w = lambda y: 0.09 + (y - 0.30) / 0.63 * 0.07          # noqa: E731
        P.append(_p(f"franja{i}", _po([(0.5 - w(y0), y0), (0.5 + w(y0), y0), (0.5 + w(y1), y1), (0.5 - w(y1), y1)], 0.006), ROJO, 2, 0.11, group="franja"))
    P += [_p("balcon", _rb((0.5, 0.29), (0.30, 0.045), 0.012), PIEDRA, 3, 0.04), _p("linterna", _rb((0.5, 0.20), (0.17, 0.14), 0.02), LUZ, 4, 0.08, shade=0.15, spec=0.9),
          _p("reja_a", _cap((0.455, 0.13), (0.455, 0.27), 0.007), HIERRO, 5, 0.0), _p("reja_b", _cap((0.545, 0.13), (0.545, 0.27), 0.007), HIERRO, 5, 0.0),
          _p("techo", _po([(0.37, 0.135), (0.63, 0.135), (0.5, 0.03)], 0.012), ROJO, 6, 0.09), _p("punta", _ci((0.5, 0.028), 0.022), AMARILLO, 7, 0.02, spec=0.7),
          _p("puerta", _po([(0.45, 0.93), (0.55, 0.93), (0.55, 0.85), (0.5, 0.82), (0.45, 0.85)], 0.012), MADERA_OSC, 8, 0.02),
          _p("ventana", _ci((0.5, 0.61), 0.03), LUZ, 8, 0.02, shade=0.1)]
    return _escena(P)


def adorno(tipo: str) -> Scene:
    """Reemplaza árbol, arbusto, roca y flor por cosas de muelle."""
    if tipo == "tree":                 # mástil roto con jarcias y un farolito
        P = [_p("mastil", _po([(0.45, 0.97), (0.55, 0.97), (0.53, 0.08), (0.48, 0.05)], 0.012), MADERA_OSC, 2, 0.06),
             _p("verga", _cap((0.2, 0.27), (0.8, 0.22), 0.022), MADERA, 3, 0.03),
             _p("vela", _po([(0.25, 0.29), (0.49, 0.28), (0.47, 0.52), (0.39, 0.47), (0.34, 0.60), (0.28, 0.44)], 0.012), "#b9aecb", 1, 0.04),
             _p("soga1", _cap((0.51, 0.08), (0.2, 0.93), 0.006), HIERRO, 0, 0.0), _p("soga2", _cap((0.51, 0.08), (0.83, 0.93), 0.006), HIERRO, 0, 0.0),
             _p("farol", _ci((0.76, 0.31), 0.035), LUZ, 4, 0.03, shade=0.1), _p("colgante", _cap((0.76, 0.22), (0.76, 0.28), 0.005), HIERRO, 4, 0.0),
             _p("base", _el((0.5, 0.96), (0.19, 0.035)), PIEDRA_OSC, 5, 0.03)]
    elif tipo == "bush":               # barril y soga enrollada
        P = [_p("barril", _po([(0.2, 0.95), (0.54, 0.95), (0.6, 0.66), (0.52, 0.38), (0.22, 0.38), (0.14, 0.66)], 0.03), MADERA, 1, 0.17)]
        for i, y in enumerate((0.48, 0.82)):
            P.append(_p(f"aro{i}", _rb((0.37, y), (0.43, 0.05), 0.02), HIERRO, 2, 0.03, spec=0.4))
        for i in range(3):
            P.append(_p(f"soga{i}", {"type": "sub", "a": _el((0.73, 0.9 - 0.07 * i), (0.19 - 0.02 * i, 0.07)), "b": _el((0.73, 0.885 - 0.07 * i), (0.09 - 0.01 * i, 0.028))}, "#c9a36b", 3 + i, 0.045))
    elif tipo == "rock":               # roca con percebes
        P = [_p("roca", {"type": "union", "k": 0.05, "items": [_el((0.42, 0.76), (0.3, 0.22)), _el((0.66, 0.82), (0.22, 0.15))]}, PIEDRA, 1, 0.18),
             _p("musgo", _el((0.38, 0.58), (0.17, 0.06), -12), MUSGO, 2, 0.04)]
        for i, (x, y) in enumerate(((0.55, 0.72), (0.62, 0.78), (0.3, 0.82), (0.48, 0.86))):
            P.append(_p(f"percebe{i}", _ci((x, y), 0.028), "#c9d0e8", 3, 0.025, group="percebe"))
    else:                              # corales que brillan
        P = []
        for i, (x, h, col) in enumerate(((0.32, 0.42, CORAL), (0.5, 0.62, "#c58be0"), (0.7, 0.34, VIDRIO))):
            P.append(_p(f"tallo{i}", _cap((x, 0.95), (x + 0.02, 0.95 - h), 0.045, 0.028), col, i, 0.045, group=f"coral{i}"))
            P.append(_p(f"rama{i}", _cap((x, 0.95 - h * 0.45), (x - 0.11, 0.95 - h * 0.78), 0.032, 0.022), col, i, 0.03, group=f"coral{i}"))
            P.append(_p(f"rama2{i}", _cap((x + 0.01, 0.95 - h * 0.6), (x + 0.12, 0.95 - h * 0.82), 0.028, 0.02), col, i, 0.03, group=f"coral{i}"))
    return _escena(P)


# ------------------------------------------------------------------------------------------ paisaje
def _rgb(h):
    return np.asarray([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)], np.float32)


def cielo(seed: int, w: int, h: int) -> np.ndarray:
    """Anochecer: del azul profundo al coral del horizonte, con estrellas, la luna y franjas de nube."""
    r = rng(seed, "faro", "cielo")
    y = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    paradas = ((0.0, NOCHE), (0.34, AZUL), (0.62, HORIZONTE), (0.80, CORAL), (1.0, "#f7b98a"))
    img = np.zeros((h, w, 3), np.float32)
    for c in range(3):
        img[..., c] = np.interp(y, [p for p, _ in paradas], [_rgb(col)[c] for _, col in paradas])
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    ondas = r.random(6) * 6.28
    for k, (cy, grosor, fuerza) in enumerate(((0.50, 0.022, 0.30), (0.62, 0.015, 0.38), (0.71, 0.026, 0.34))):
        centro = cy * h + 0.018 * h * np.sin(xx / w * 6.28 * 2 + ondas[k]) + 0.008 * h * np.sin(xx / w * 6.28 * 5 + ondas[k + 3])
        largo = np.clip(np.sin(xx / w * 6.28 * (1 + k) + ondas[k]) + 0.55, 0, 1)
        m = np.exp(-(((yy - centro) / (grosor * h)) ** 2)) * largo * fuerza
        img += m[..., None] * (_rgb("#ffb3a0") - img)
    for _ in range(int(w * h / 1500)):
        sx, sy, brillo = int(r.integers(1, w - 1)), int(abs(r.normal(0, 0.19)) * h), float(r.random())
        if sy < h * 0.55:
            f = (0.35 + 0.65 * brillo) * (1 - sy / (h * 0.6))
            img[sy, sx] += f * (1 - img[sy, sx])
            if brillo > 0.93 and 1 < sy:
                for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    img[sy + dy, sx + dx] += f * 0.45 * (1 - img[sy + dy, sx + dx])
    mx, my, rad = 0.78 * w, 0.2 * h, 0.075 * h
    d = np.hypot(xx - mx, yy - my)
    img += (np.exp(-((d / (rad * 3.2)) ** 2)) * 0.28)[..., None] * (_rgb(LUNA) - img)
    disco = np.clip(rad - d + 0.5, 0, 1)
    img += disco[..., None] * (_rgb(LUNA) - img)
    for cx, cy, cr in ((-0.3, -0.2, 0.22), (0.25, 0.3, 0.16), (-0.1, 0.42, 0.1)):
        crater = np.clip(cr * rad - np.hypot(xx - (mx + cx * rad), yy - (my + cy * rad)) + 0.5, 0, 1) * disco
        img += (crater * 0.35)[..., None] * (_rgb("#d9b98c") - img)
    return np.dstack([np.clip(img, 0, 1), np.ones((h, w), np.float32)])


def capa(tipo: str, seed: int, w: int, h: int) -> np.ndarray:
    """Capa periódica en x, con mar abajo. far: islas y faros con sus haces · mid: muelles rotos, casas inundadas y mástiles · cloud: nubes bajas."""
    r = rng(seed, "faro", tipo)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    img = np.zeros((h, w, 4), np.float32)

    def poner(mascara, color, alfa=1.0):
        a = np.clip(mascara, 0, 1) * alfa
        fuera = a + img[..., 3] * (1 - a)
        img[..., :3] = (img[..., :3] * (img[..., 3] * (1 - a))[..., None] + _rgb(color)[None, None, :] * a[..., None]) / np.maximum(fuera, 1e-6)[..., None]
        img[..., 3] = fuera

    def dx_(cx):                      # distancia horizontal que da la vuelta: la capa se repite sin costura
        return (xx - cx + w / 2) % w - w / 2

    def poli(cx, base, pts):
        x, y = dx_(cx), base - yy
        dentro = np.zeros((h, w), bool)
        for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
            cruza = (y0 > y) != (y1 > y)
            dentro ^= cruza & (x < (x1 - x0) * (y - y0) / np.where(y1 == y0, 1e-6, y1 - y0) + x0)
        return dentro.astype(np.float32)

    def disco(cx, cy, rx, ry=None):
        d = np.sqrt((dx_(cx) / rx) ** 2 + ((yy - cy) / (ry or rx)) ** 2)
        return np.clip((1 - d) * min(rx, ry or rx) + 0.5, 0, 1)

    if tipo == "cloud":
        for i in range(5):
            cx, cy = (i + float(r.random())) * w / 5, h * (0.35 + 0.3 * float(r.random()))
            for j in range(6):
                poner(disco(cx + float(r.uniform(-90, 90)), cy + float(r.uniform(-8, 10)), float(r.uniform(40, 95)), float(r.uniform(12, 24))), "#6a5590", 0.55)
        return img
    nivel = h - (150 if tipo == "far" else 92)          # línea del agua
    if tipo == "far":
        for i in range(4):
            cx = (i + 0.3 + 0.4 * float(r.random())) * w / 4
            ancho, alto = float(r.uniform(80, 170)), float(r.uniform(28, 75))
            poner(poli(cx, nivel + 6, [(-ancho, 0), (-ancho * 0.55, alto * 0.75), (-ancho * 0.1, alto), (ancho * 0.45, alto * 0.6), (ancho, 0)]), "#4a3f73")
            if i % 2 == 0:
                tx, th = cx + float(r.uniform(-20, 20)), float(r.uniform(105, 160))
                cumbre = nivel + 6 - alto * 0.85
                luz = cumbre - th - 10
                for s in (-1, 1):                        # el haz del faro
                    d = dx_(tx) * s
                    cono = np.clip((d > 6) * (1 - d / 330), 0, 1) * np.clip(1 - np.abs(yy - (luz + d * 0.06 * s)) / (6 + d * 0.11), 0, 1)
                    poner(cono, LUZ, 0.34)
                poner(poli(tx, cumbre + 6, [(-13, 0), (13, 0), (8, th), (-8, th)]), "#6d5f96")
                poner(poli(tx, cumbre - th + 2, [(-15, 0), (15, 0), (15, 6), (-15, 6)]), "#4a3f73")
                poner(disco(tx, luz + 4, 9, 9), LUZ)
                poner(disco(tx, luz + 4, 28, 28), LUZ, 0.22)
                poner(poli(tx, luz - 3, [(-12, 0), (12, 0), (0, 16)]), "#4a3f73")
        agua, brillo = "#34406f", "#f7a98a"
    else:
        for i in range(3):
            cx = (i + 0.2 + 0.5 * float(r.random())) * w / 3
            # muelle: pilotes y tablas
            largo = float(r.uniform(110, 190))
            alto = float(r.uniform(34, 58))
            for j in range(5):
                px_ = cx - largo / 2 + j * largo / 4
                poner(poli(px_, nivel + 40, [(-5, 0), (5, 0), (4, 40 + alto + float(r.uniform(-4, 14))), (-4, 40 + alto)]), "#232c52")
            poner(poli(cx, nivel - alto + 9, [(-largo / 2 - 10, 0), (largo / 2 + 4, 0), (largo / 2 + 4, 9), (-largo / 2 - 10, 9)]), "#232c52")
            if i != 1:                                   # casa inundada con la luz prendida
                hx, hw, hh = cx + float(r.uniform(-30, 30)), float(r.uniform(34, 52)), float(r.uniform(58, 86))
                base = nivel - alto + 2
                poner(poli(hx, base, [(-hw, 0), (hw, 0), (hw, hh), (-hw, hh)]), "#2b3560")
                poner(poli(hx, base - hh + 2, [(-hw - 12, 0), (hw + 12, 0), (0, hw * 0.85)]), "#1c2244")
                for vx in (-hw * 0.45, hw * 0.3):
                    poner(poli(hx + vx, base - hh * 0.38, [(-7, 0), (7, 0), (7, 17), (-7, 17)]), LUZ, 0.92)
                    poner(disco(hx + vx, base - hh * 0.38 - 8, 24, 24), LUZ, 0.16)
            else:                                        # mástil hundido
                poner(poli(cx + 20, nivel + 8, [(-4, 0), (4, 0), (19, 190), (14, 192)]), "#1c2244")
                poner(poli(cx + 33, nivel - 130, [(-48, 0), (44, 12), (44, 17), (-48, 5)]), "#1c2244")
                poner(poli(cx + 30, nivel - 62, [(-34, 0), (2, 4), (8, 62), (-6, 44), (-18, 56)]), "#4a4677", 0.92)
        agua, brillo = "#182a50", "#6fc4d4"
    ola = 3.5 * np.sin(xx / w * 6.28 * 14) + 2 * np.sin(xx / w * 6.28 * 33 + 1.7)
    poner(np.clip(yy - (nivel + ola) + 0.5, 0, 1), agua)
    for _ in range(70):
        sx, sy = float(r.random()) * w, nivel + 8 + float(r.random()) ** 1.5 * (h - nivel - 16)
        poner(disco(sx, sy, float(r.uniform(5, 24)), 1.3), brillo, float(r.uniform(0.25, 0.7)))
    return img


# ------------------------------------------------------------------------------------------ suelo
def _tile(tipo: str, seed: int) -> list:
    r = rng(seed, "faro", "tile", tipo)
    el = []

    def envuelto(nombre, forma_de, color, z, vol, ejes="x", **k):
        for dx in (-1, 0, 1):
            for dy in ((-1, 0, 1) if ejes == "xy" else (0,)):
                el.append(_p(f"{nombre}_{dx}_{dy}", forma_de(dx, dy), color, z, vol, **k))

    if tipo == "earth":                # sillares mojados
        el.append(_p("fondo", _rb((0.5, 0.5), (1.02, 1.02), 0.0), "#1b2040", -5, 0.0, shade=0.0))
        for fila in range(4):
            corrido = 0.25 * (fila % 2)
            for i in range(2):
                x, y = 0.5 * i + 0.25 + corrido, 0.125 + 0.25 * fila
                col = (PIEDRA_OSC, "#343b60", "#262c4a")[int(r.integers(0, 3))]
                envuelto(f"s{fila}{i}", lambda dx, dy, x=x, y=y: _rb((x + dx, y + dy), (0.47, 0.22), 0.05), col, 1, 0.07, "xy")
        for i in range(5):
            x, y = float(r.random()), float(r.random())
            envuelto(f"m{i}", lambda dx, dy, x=x, y=y: _el((x + dx, y + dy), (0.045, 0.022)), "#1d5a63", 3, 0.02, "xy", alpha=0.9)
    elif tipo == "grass":              # borde del muelle: tablas con musgo que chorrea
        el.append(_p("base", _rb((0.5, 0.74), (1.02, 0.52), 0.0), PIEDRA_OSC, -5, 0.0))
        for i in range(3):
            envuelto(f"tabla{i}", lambda dx, dy, i=i: _rb((i / 3 + 1 / 6 + dx, 0.35), (0.315, 0.24), 0.035), MADERA if i != 1 else "#9b6a50", 2, 0.06)
            envuelto(f"clavo{i}", lambda dx, dy, i=i: _ci((i / 3 + 0.05 + dx, 0.31), 0.016), HIERRO, 4, 0.015)
        envuelto("musgo", lambda dx, dy: _rb((0.5 + dx, 0.22), (1.0, 0.075), 0.03), MUSGO, 5, 0.04)
        for i in range(7):
            x, largo = (i + 0.5) / 7 + float(r.uniform(-0.03, 0.03)), float(r.uniform(0.07, 0.22))
            envuelto(f"gota{i}", lambda dx, dy, x=x, largo=largo: _cap((x + dx, 0.23), (x + dx, 0.23 + largo), 0.034, 0.016), MUSGO if i % 2 else MUSGO_CLARO, 6, 0.03)
        for i in range(9):
            x = float(r.random())
            envuelto(f"brizna{i}", lambda dx, dy, x=x: _po([(x + dx - 0.025, 0.21), (x + dx + 0.025, 0.21), (x + dx + 0.01, 0.125)], 0.006), MUSGO_CLARO, 7, 0.02)
        for i in range(3):
            x, y = float(r.random()), float(r.uniform(0.66, 0.9))
            envuelto(f"piedra{i}", lambda dx, dy, x=x, y=y: _rb((x + dx, y), (0.28, 0.16), 0.05), "#343b60", 1, 0.06)
    else:                              # plataforma: tablones con soga
        envuelto("tablon", lambda dx, dy: _rb((0.5 + dx, 0.48), (0.985, 0.3), 0.05), MADERA, 1, 0.09)
        envuelto("canto", lambda dx, dy: _rb((0.5 + dx, 0.355), (0.97, 0.055), 0.025), "#c99a6c", 2, 0.03)
        envuelto("veta", lambda dx, dy: _rb((0.45 + dx, 0.53), (0.6, 0.018), 0.009), MADERA_OSC, 3, 0.0, alpha=0.8)
        for x in (0.12, 0.88):
            envuelto(f"soga{int(x * 100)}", lambda dx, dy, x=x: _rb((x + dx, 0.5), (0.06, 0.36), 0.025), "#d6b37a", 4, 0.035)
    return el


def tile(tipo: str, seed: int, px: int) -> np.ndarray:
    base = _escena(_tile(tipo, seed))
    sc = Scene(palette=base.palette)
    filas = range(3) if tipo == "earth" else (1,)
    for i in range(3):
        for j in filas:
            sc.parts.extend(sdf.place(base, s=1 / 3, dx=(i - 1) / 3, dy=(j - 1) / 3, z_offset=0).parts)
    out = pintar(sc, px * 3, seed=seed)[px:2 * px, px:2 * px]
    t = px
    franja = {"grass": (0.12, 1.0), "plank": (0.30, 0.70)}.get(tipo)
    return out[int(franja[0] * t):int(franja[1] * t)] if franja else out


# ------------------------------------------------------------------------------------------ música
def musica(seed: int = 0, bpm: int = 76) -> np.ndarray:
    """Vals lento de puerto: colchón de acordes, campanas que dibujan la melodía y el mar de fondo. 16 compases que vuelven a empezar sin salto."""
    r = rng(seed, "faro", "musica")
    negra = 60.0 / bpm
    compas = 3 * negra
    n = int(round(16 * compas * synth.SR))
    y = np.zeros(n)

    def poner(sig, t0, g=1.0):                       # lo que se pasa del final vuelve al principio: el bucle no tiene costura
        i = int(round(t0 * synth.SR)) % n
        idx = (i + np.arange(len(sig))) % n
        np.add.at(y, idx, sig * g)

    acordes = [(57, 60, 64), (53, 57, 60), (48, 55, 64), (55, 59, 62), (57, 60, 64), (50, 53, 57), (52, 56, 59), (57, 60, 64)] * 2
    escala = [69, 71, 72, 74, 76, 77, 79, 81]
    nota = 4
    for c, ac in enumerate(acordes):
        t0 = c * compas
        for m in ac:
            dur = compas * 1.25
            t = synth._t(dur)
            sube = np.clip(t / 0.5, 0, 1) * np.clip((dur - t) / 0.7, 0, 1)
            poner((np.sin(2 * np.pi * synth.hz(m) * t) + 0.35 * np.sin(2 * np.pi * synth.hz(m) * 1.004 * t)) * sube, t0, 0.11)
        poner(synth._tone(synth.hz(ac[0] - 12), negra * 1.6, "tri", decay=2.4), t0, 0.34)
        for k in (1, 2):
            poner(synth._tone(synth.hz(ac[k] + 12), negra * 0.8, "sine", decay=7.0), t0 + k * negra, 0.10)
        for k, largo in ((0, 2), (2, 1)) if c % 4 != 3 else ((0, 3),):
            nota = int(np.clip(nota + r.integers(-2, 3), 0, len(escala) - 1))
            m = escala[nota]
            if k == 0 and m % 12 not in {a % 12 for a in ac}:
                m = min((a + 12 for a in ac), key=lambda a: abs(a - m))
            campana = synth._tone(synth.hz(m), largo * negra * 1.7, "sine", decay=2.6) + 0.28 * synth._tone(synth.hz(m) * 2.76, largo * negra * 1.7, "sine", decay=6.0)
            poner(campana, t0 + k * negra, 0.26)
    ruido = r.standard_normal(n)
    esp = np.fft.rfft(ruido)
    f = np.fft.rfftfreq(n, 1 / synth.SR)
    mar = np.fft.irfft(esp * np.exp(-((f - 300) / 420.0) ** 2), n)
    t = np.arange(n) / synth.SR
    vaiven = 0.5 - 0.5 * np.cos(2 * np.pi * 4 * t / (n / synth.SR))
    y += mar / (np.abs(mar).max() + 1e-9) * (0.04 + 0.11 * vaiven)
    return (synth._fit(y, 0.72)).astype(np.float32)


# ------------------------------------------------------------------------------------------ vestir el proyecto
def vestir(carpeta, *, seed: int = 7, quick: bool = False, progress=None) -> dict:
    """Reemplaza en un proyecto ya escrito el arte, la paleta y la música por los del mar de los faros."""
    out = Path(carpeta)
    art = out / "art"
    kit = json.loads((out / "data" / "art.json").read_text(encoding="utf-8"))
    cap = capsula()
    q = 0.55 if quick else 1.0
    P = progress or (lambda f, m: None)
    PS = A.PS

    def sprite(nombre, frames, alto, lado, *, ajustar=True):
        escenas = [f[1] for f in frames]
        if ajustar:
            escenas = A._fit_group(escenas)
        imgs = A._crop_group([pintar(sc, int(lado * q), seed=seed) for sc in escenas])
        borde = max(2, imgs[0].shape[0] // 60)
        imgs = [A.add_rim(im, TINTA, borde) for im in imgs]
        if imgs[0].shape[0] > 2.2 * alto:
            imgs = [A._resize_rgba(im, 2.0 * alto / imgs[0].shape[0]) for im in imgs]
        info = {"frames": {}, "world_h": alto, "scale": A._scale_for(cap, imgs[0].shape[0], alto)}
        for (nm, _, _), im in zip(frames, imgs):
            A._save(im, art / f"{nombre}_{nm}.png")
            info["frames"][nm] = f"art/{nombre}_{nm}.png"
        info["w"], info["h"] = int(imgs[0].shape[1]), int(imgs[0].shape[0])
        kit["sprites"][nombre] = info

    P(0.1, "Pintando a Luma…")
    sprite("hero", heroe(), 118, 384)
    P(0.3, "Pintando las criaturas y los objetos…")
    sprite("walker", [("a", cangrejo(), False)], 60, 224)
    sprite("flyer", [("a", medusa(), False)], 66, 224)
    sprite("coin", [("a", perla(), False)], 30, 96)
    sprite("gem", [("a", lente(), False)], 48, 160)
    sprite("flag", [("off", poste(False), False), ("on", poste(True), False)], 150, 256, ajustar=False)
    sprite("goal", [("a", faro_meta(), False)], 215, 384, ajustar=False)
    for k, alto, lado in (("tree", 230, 320), ("bush", 70, 160), ("rock", 56, 160), ("flower", 48, 128)):
        sprite(k, [("a", adorno(k), False)], alto, lado)
    P(0.6, "Pintando el muelle…")
    for tipo in ("earth", "grass", "plank"):
        img = tile(tipo, seed + 20, int(128 * q))
        w, h = A._save(img, art / f"tile_{tipo}.png")
        kit["tiles"][tipo] = {"file": f"art/tile_{tipo}.png", "w": w, "h": h, "scale": A._scale_for(cap, w, A.TILE * 2), "period": A.TILE * 2,
                              "surface": 0 if tipo == "earth" else int(np.argmax(img[..., 3].mean(1) >= 0.6))}
    P(0.8, "Pintando el mar y el cielo…")
    w, h = A._save(cielo(seed, 640, 360), art / "bg_sky.png")
    kit["layers"]["sky"] = {"file": "art/bg_sky.png", "w": w, "h": h, "scale": 2.0}
    for tipo, ancho, alto, bruma in (("cloud", 1500, 150, 0.0), ("far", 1400, 470, 0.0), ("mid", 1200, 360, 0.0)):
        img = capa(tipo, seed, ancho, alto)
        w, h = A._save(img, art / f"bg_{tipo}.png")
        kit["layers"][tipo] = {"file": f"art/bg_{tipo}.png", "w": w, "h": h, "scale": 1.0, "period": ancho, "mist": bruma}
        if tipo != "cloud":
            kit["layers"][tipo]["fill"] = A._hex(img[-2:, :, :3].reshape(-1, 3).mean(0))
    kit["palette"].update(ROLES)
    kit["style"] = NOMBRE[0]
    kit["mundo"] = ID
    kit["pixel"] = False
    (out / "data" / "art.json").write_text(json.dumps(kit, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    from PIL import Image
    icono = Image.new("RGBA", (512, 512), tuple(int(c * 255) for c in _rgb(AZUL)) + (255,))
    hero = Image.open(art / "hero_idle.png").convert("RGBA")
    k = min(420 / hero.width, 450 / hero.height)
    hero = hero.resize((int(hero.width * k), int(hero.height * k)), Image.LANCZOS)
    icono.alpha_composite(hero, ((512 - hero.width) // 2, 512 - hero.height - 30))
    icono.save(art / "icon.png", "PNG", optimize=True)
    icono.save(out / "icon.png", "PNG", optimize=True)
    P(0.92, "Componiendo la música…")
    synth.write_wav(out / "audio" / "music.wav", musica(seed))
    return {"mundo": ID, "palette": sorted(set(PALETA)), "px": PS}
