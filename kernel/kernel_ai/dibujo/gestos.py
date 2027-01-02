"""La cara en movimiento: 57 músculos con lados independientes, expresiones asimétricas, mirada que arrastra los párpados, parpadeo, microgestos y bocas para hablar.

Todo son pesos 0..1 de las formas de `pro3d/rostro.py` (nombres estilo ARKit, «_L»/«_R» de la persona). Una cara real nunca es un espejo: cada expresión trae su desparejo y
cada persona, el suyo (`propio`)."""
from __future__ import annotations

import re
import unicodedata

import numpy as np

from ..pro3d import rostro as R

LADOS = ("_L", "_R")


def _ambos(n: str, v: float, desparejo: float = 0.0) -> dict:
    """La misma forma en los dos lados; `desparejo` > 0 carga el lado izquierdo de la persona."""
    return {n + "_L": v * (1 + desparejo), n + "_R": v * (1 - desparejo)}


def _sumar(*ds) -> dict:
    out: dict = {}
    for d in ds:
        for k, v in d.items():
            out[k] = out.get(k, 0.0) + v
    return out


# unidades de acción (FACS) -> músculos de la malla. Con «L» o «R» al final se mueve un solo lado (AU12L).
AU = {"AU1": _ambos("browInnerUp", 1.0), "AU2": _ambos("browOuterUp", 1.0), "AU4": _ambos("browDown", 1.0), "AU5": _ambos("eyeWide", 1.0), "AU6": _sumar(_ambos("cheekSquint", 0.9), _ambos("cheekRaiser", 0.5)),
      "AU7": _ambos("eyeSquint", 1.0), "AU9": _ambos("noseSneer", 1.0), "AU10": _ambos("mouthUpperUp", 1.0), "AU12": _ambos("mouthSmile", 1.0), "AU14": _ambos("mouthDimple", 1.0),
      "AU15": _ambos("mouthFrown", 1.0), "AU16": _ambos("mouthLowerDown", 1.0), "AU17": {"mouthShrugLower": 1.0}, "AU18": {"mouthPucker": 1.0}, "AU20": _ambos("mouthStretch", 1.0),
      "AU22": {"mouthFunnel": 1.0}, "AU24": _ambos("mouthPress", 1.0), "AU25": _sumar(_ambos("mouthLowerDown", 0.35), _ambos("mouthUpperUp", 0.15)), "AU26": {"jawOpen": 0.45},
      "AU27": {"jawOpen": 1.0}, "AU28": {"mouthRollLower": 1.0, "mouthRollUpper": 0.7}, "AU29": {"jawForward": 1.0}, "AU34": _ambos("cheekPuff", 1.0), "AU43": _ambos("eyeBlink", 1.0)}
NOMBRES_AU = {"AU1": "levantar el interior de las cejas", "AU2": "levantar el exterior de las cejas", "AU4": "fruncir y bajar las cejas", "AU5": "abrir el párpado",
              "AU6": "subir las mejillas", "AU7": "apretar los párpados", "AU9": "arrugar la nariz", "AU10": "subir el labio de arriba", "AU12": "sonreír", "AU14": "marcar el hoyuelo",
              "AU15": "bajar las comisuras", "AU16": "bajar el labio de abajo", "AU17": "subir el mentón", "AU18": "fruncir los labios", "AU20": "estirar los labios",
              "AU22": "labios en embudo", "AU24": "apretar los labios", "AU25": "separar los labios", "AU26": "abrir un poco la mandíbula", "AU27": "abrir la boca",
              "AU28": "meter los labios", "AU29": "adelantar la mandíbula", "AU34": "inflar las mejillas", "AU43": "cerrar los ojos"}

_B, _S = _ambos, _sumar
# cada expresión: músculos, y a veces cabeza (giro en rad: x baja el mentón, y mira a su izquierda, z inclina) y mirada (grados: izquierda, arriba)
EXPRESIONES = {
    "neutra": {},
    "serena": {"m": _S(_B("mouthSmile", 0.09, 0.15), {"browInnerUp": 0.04}, _B("eyeSquint", 0.05))},
    "sonrisa": {"m": _S(_B("mouthSmile", 0.50, 0.12), _B("cheekSquint", 0.38, 0.1), _B("eyeSquint", 0.18), _B("mouthDimple", 0.15, 0.2), _B("mouthUpperUp", 0.10)), "cabeza": (0.02, 0.0, 0.03)},
    "sonrisa apenas": {"m": _S(_B("mouthSmile", 0.24, 0.35), _B("cheekSquint", 0.12, 0.3), _B("mouthPress", 0.08), {"browInnerUp": 0.03})},
    "sonrisa franca": {"m": _S(_B("mouthSmile", 0.78, 0.06), _B("cheekSquint", 0.62), _B("eyeSquint", 0.32), _B("mouthUpperUp", 0.30, 0.1), _B("mouthLowerDown", 0.18), {"jawOpen": 0.07}),
                       "cabeza": (-0.03, 0.0, 0.04)},
    "sonrisa torcida": {"m": {"mouthSmile_L": 0.52, "mouthSmile_R": 0.08, "cheekSquint_L": 0.30, "mouthDimple_L": 0.35, "eyeSquint_L": 0.22, "browOuterUp_R": 0.22, "mouthLeft": 0.10},
                        "cabeza": (0.02, 0.05, -0.05)},
    "risa": {"m": _S(_B("mouthSmile", 0.88, 0.05), _B("cheekSquint", 0.85), _B("eyeSquint", 0.55), _B("mouthUpperUp", 0.45), _B("mouthLowerDown", 0.35), {"jawOpen": 0.34, "browInnerUp": 0.15},
                     _B("noseSneer", 0.15)), "cabeza": (-0.12, 0.0, 0.05)},
    "burla": {"m": {"mouthSmile_L": 0.30, "mouthUpperUp_L": 0.34, "noseSneer_L": 0.22, "browOuterUp_L": 0.45, "browDown_R": 0.25, "eyeSquint_R": 0.25, "mouthDimple_R": 0.15}, "cabeza": (-0.05, 0.06, 0.05)},
    "desprecio": {"m": {"mouthDimple_R": 0.55, "mouthSmile_R": 0.18, "noseSneer_R": 0.20, "eyeSquint_L": 0.22, "eyeSquint_R": 0.28, "browOuterUp_L": 0.18, "mouthPress_L": 0.2}, "cabeza": (-0.09, -0.06, 0.0)},
    "seria": {"m": _S(_B("browDown", 0.16, 0.2), _B("mouthPress", 0.16), _B("eyeSquint", 0.10))},
    "determinada": {"m": _S(_B("browDown", 0.42, 0.12), _B("eyeSquint", 0.30), _B("mouthPress", 0.34, -0.1), {"mouthShrugLower": 0.14, "jawForward": 0.14}), "cabeza": (0.07, 0.0, 0.0)},
    "enojo contenido": {"m": _S(_B("browDown", 0.58, 0.1), _B("eyeSquint", 0.36, 0.15), _B("mouthPress", 0.50, -0.15), _B("noseSneer", 0.14, 0.4), {"mouthShrugLower": 0.22}), "cabeza": (0.09, 0.0, 0.0)},
    "enojada": {"m": _S(_B("browDown", 0.82, 0.08), _B("eyeSquint", 0.32), _B("noseSneer", 0.34, 0.2), _B("mouthFrown", 0.30), _B("mouthPress", 0.28), _B("eyeWide", 0.12), {"jawForward": 0.18}),
                "cabeza": (0.10, 0.0, 0.0)},
    "furia": {"m": _S(_B("browDown", 1.0), _B("noseSneer", 0.72, 0.12), _B("mouthUpperUp", 0.55, 0.15), _B("mouthLowerDown", 0.52), _B("mouthStretch", 0.30), _B("eyeWide", 0.35), _B("cheekSquint", 0.25),
                      {"jawOpen": 0.30, "jawForward": 0.25}), "cabeza": (0.05, 0.0, 0.0)},
    "triste": {"m": _S({"browInnerUp": 0.72, "mouthShrugLower": 0.30}, _B("browDown", 0.14), _B("mouthFrown", 0.48, 0.12), _B("eyeBlink", 0.20), _B("eyeSquint", 0.10)), "cabeza": (0.12, 0.0, 0.05),
               "mirada": (0.0, -9.0)},
    "pena contenida": {"m": _S({"browInnerUp": 0.52, "mouthRollLower": 0.20, "mouthShrugLower": 0.22}, _B("mouthPress", 0.40, 0.2), _B("mouthFrown", 0.20, 0.25), _B("eyeSquint", 0.20)), "cabeza": (0.05, 0.05, 0.03)},
    "llanto": {"m": _S({"browInnerUp": 0.90, "mouthShrugLower": 0.42, "jawOpen": 0.14}, _B("browDown", 0.38), _B("eyeBlink", 0.48, 0.06), _B("cheekSquint", 0.58), _B("mouthFrown", 0.70, 0.1),
                       _B("mouthStretch", 0.42), _B("mouthLowerDown", 0.25), _B("noseSneer", 0.25)), "cabeza": (0.16, 0.0, 0.06)},
    "miedo": {"m": _S({"browInnerUp": 0.80, "jawOpen": 0.14}, _B("browOuterUp", 0.35), _B("browDown", 0.25), _B("eyeWide", 0.72), _B("mouthStretch", 0.42, 0.12), _B("mouthLowerDown", 0.16)),
              "cabeza": (-0.05, 0.0, 0.0)},
    "terror": {"m": _S({"browInnerUp": 1.0, "jawOpen": 0.46}, _B("browOuterUp", 0.55), _B("eyeWide", 1.0), _B("mouthStretch", 0.62, 0.08), _B("mouthLowerDown", 0.38), _B("noseSneer", 0.15)),
               "cabeza": (-0.10, 0.0, 0.03)},
    "sorprendida": {"m": _S({"browInnerUp": 0.72, "jawOpen": 0.26}, _B("browOuterUp", 0.80, 0.06), _B("eyeWide", 0.62)), "cabeza": (-0.05, 0.0, 0.0)},
    "asombro": {"m": _S({"browInnerUp": 0.48, "jawOpen": 0.12}, _B("browOuterUp", 0.45, 0.1), _B("eyeWide", 0.35), _B("mouthSmile", 0.15, 0.2)), "mirada": (0.0, 5.0)},
    "asco": {"m": _S(_B("noseSneer", 0.78, 0.15), _B("mouthUpperUp", 0.42, 0.22), _B("browDown", 0.45), _B("eyeSquint", 0.40), _B("mouthFrown", 0.28), {"mouthShrugLower": 0.28}), "cabeza": (-0.05, -0.10, 0.03)},
    "dolor": {"m": _S(_B("browDown", 0.78), {"browInnerUp": 0.35, "jawOpen": 0.16}, _B("eyeBlink", 0.55, 0.12), _B("cheekSquint", 0.68, 0.1), _B("noseSneer", 0.38), _B("mouthStretch", 0.52, 0.15),
                      _B("mouthUpperUp", 0.28), _B("mouthLowerDown", 0.25)), "cabeza": (0.06, 0.06, 0.06)},
    "esfuerzo": {"m": _S(_B("browDown", 0.60), _B("eyeSquint", 0.55), _B("cheekSquint", 0.42), _B("mouthPress", 0.62), _B("mouthStretch", 0.30, 0.1), _B("noseSneer", 0.22)), "cabeza": (0.08, 0.0, 0.0)},
    "cansada": {"m": _S(_B("eyeBlink", 0.34, 0.06), {"browInnerUp": 0.16, "jawOpen": 0.045}, _B("mouthFrown", 0.16), _B("browOuterUp", 0.05)), "cabeza": (0.07, 0.0, 0.05), "mirada": (0.0, -7.0)},
    "sueño": {"m": _S(_B("eyeBlink", 0.62, 0.05), {"browInnerUp": 0.25, "jawOpen": 0.07}), "cabeza": (0.14, 0.0, 0.08), "mirada": (0.0, -12.0)},
    "sospecha": {"m": {"eyeSquint_L": 0.62, "eyeSquint_R": 0.40, "browDown_L": 0.46, "browOuterUp_R": 0.38, "mouthPress_L": 0.22, "mouthLeft": 0.14, "mouthFrown_R": 0.12}, "cabeza": (0.03, 0.14, 0.05),
                 "mirada": (-10.0, 0.0)},
    "duda": {"m": {"browOuterUp_L": 0.55, "browInnerUp": 0.28, "browDown_R": 0.24, "mouthRight": 0.24, "mouthPress_R": 0.28, "mouthPucker": 0.14, "eyeSquint_R": 0.15}, "cabeza": (0.0, -0.05, 0.10)},
    "concentrada": {"m": _S(_B("browDown", 0.34, 0.2), _B("eyeSquint", 0.36), {"mouthRollLower": 0.16, "mouthPucker": 0.06}), "cabeza": (0.10, 0.0, 0.0), "mirada": (0.0, -6.0)},
    "alerta": {"m": _S(_B("eyeWide", 0.32), {"browInnerUp": 0.16, "jawOpen": 0.05}, _B("browDown", 0.14), _B("noseSneer", 0.05)), "cabeza": (-0.02, 0.10, 0.0), "mirada": (-6.0, 0.0)},
    "culpa": {"m": _S({"browInnerUp": 0.56, "mouthRollLower": 0.26, "mouthShrugLower": 0.14}, _B("mouthFrown", 0.22, 0.3), _B("eyeBlink", 0.18), _B("mouthPress", 0.16)), "cabeza": (0.15, 0.10, 0.04),
              "mirada": (8.0, -14.0)},
    "alivio": {"m": _S({"browInnerUp": 0.32, "jawOpen": 0.09}, _B("eyeBlink", 0.42), _B("mouthSmile", 0.26, 0.12), _B("cheekSquint", 0.16)), "cabeza": (-0.08, 0.0, 0.03)},
    "ternura": {"m": _S({"browInnerUp": 0.40}, _B("mouthSmile", 0.34, 0.1), _B("cheekSquint", 0.28), _B("eyeSquint", 0.14)), "cabeza": (0.05, 0.0, 0.10)},
    "vergüenza": {"m": _S({"browInnerUp": 0.34, "mouthRollLower": 0.32, "mouthRollUpper": 0.16}, _B("mouthSmile", 0.20, 0.35), _B("cheekSquint", 0.20)), "cabeza": (0.14, 0.14, 0.05), "mirada": (12.0, -12.0)},
    "a punto de hablar": {"m": _S({"jawOpen": 0.10}, _B("mouthUpperUp", 0.10), _B("mouthLowerDown", 0.10), _B("browOuterUp", 0.10, 0.3)), "cabeza": (-0.02, 0.0, 0.0)},
    "grito": {"m": _S({"jawOpen": 0.82, "browInnerUp": 0.25}, _B("browDown", 0.55), _B("mouthLowerDown", 0.55), _B("mouthUpperUp", 0.45), _B("mouthStretch", 0.35), _B("cheekSquint", 0.45), _B("eyeSquint", 0.30)),
              "cabeza": (-0.12, 0.0, 0.0)},
}
ALIAS = {"sonriente": "sonrisa", "sonriendo": "sonrisa", "riendo": "risa", "enojado": "enojada", "furiosa": "furia", "furioso": "furia", "serio": "seria", "sereno": "serena", "calma": "serena",
         "tristeza": "triste", "llorando": "llanto", "asustada": "miedo", "asustado": "miedo", "aterrada": "terror", "aterrado": "terror", "sorprendido": "sorprendida", "sorpresa": "sorprendida",
         "cansado": "cansada", "dormida": "sueño", "dormido": "sueño", "desconfiada": "sospecha", "desconfiado": "sospecha", "dudosa": "duda", "concentrado": "concentrada", "atenta": "alerta",
         "atento": "alerta", "culpable": "culpa", "aliviada": "alivio", "aliviado": "alivio", "tierna": "ternura", "avergonzada": "vergüenza", "avergonzado": "vergüenza", "dolorida": "dolor",
         "dolorido": "dolor", "decidida": "determinada", "decidido": "determinada", "determinado": "determinada", "burlona": "burla", "burlon": "burla", "asqueada": "asco", "asqueado": "asco"}

# bocas para hablar (los 15 visemas de uso general)
VISEMAS = {"sil": {}, "PP": _S(_B("mouthPress", 0.45), {"mouthRollLower": 0.30, "mouthRollUpper": 0.28}), "FF": _S({"mouthRollLower": 0.58, "jawOpen": 0.05}, _B("mouthUpperUp", 0.26)),
           "TH": _S({"jawOpen": 0.16}, _B("mouthLowerDown", 0.20)), "DD": _S({"jawOpen": 0.14}, _B("mouthLowerDown", 0.24), _B("mouthUpperUp", 0.12)),
           "kk": _S({"jawOpen": 0.20}, _B("mouthStretch", 0.10), _B("mouthLowerDown", 0.14)), "CH": _S({"mouthFunnel": 0.50, "jawOpen": 0.09}, _B("mouthUpperUp", 0.18), _B("mouthLowerDown", 0.22)),
           "SS": _S({"jawOpen": 0.05}, _B("mouthStretch", 0.28), _B("mouthLowerDown", 0.28), _B("mouthUpperUp", 0.14)), "nn": _S({"jawOpen": 0.10}, _B("mouthLowerDown", 0.14)),
           "RR": _S({"jawOpen": 0.16, "mouthFunnel": 0.16}, _B("mouthLowerDown", 0.16)), "aa": _S({"jawOpen": 0.52}, _B("mouthLowerDown", 0.26), _B("mouthUpperUp", 0.16)),
           "E": _S({"jawOpen": 0.26}, _B("mouthStretch", 0.30), _B("mouthSmile", 0.14), _B("mouthLowerDown", 0.24)), "ih": _S({"jawOpen": 0.11}, _B("mouthStretch", 0.40), _B("mouthSmile", 0.20), _B("mouthLowerDown", 0.18)),
           "oh": _S({"jawOpen": 0.32, "mouthFunnel": 0.55, "mouthPucker": 0.20}), "ou": _S({"jawOpen": 0.12, "mouthPucker": 0.68, "mouthFunnel": 0.28})}
_LETRA = {"a": "aa", "e": "E", "i": "ih", "y": "ih", "o": "oh", "u": "ou", "w": "ou", "p": "PP", "b": "PP", "m": "PP", "f": "FF", "v": "PP", "t": "DD", "d": "DD", "l": "nn", "n": "nn", "ñ": "nn", "r": "RR",
          "s": "SS", "z": "SS", "c": "kk", "k": "kk", "q": "kk", "g": "kk", "j": "kk", "x": "SS", "h": None}


def nombre_de(texto: str) -> str | None:
    """La expresión que nombra una palabra (con sus sinónimos), o None."""
    t = (texto or "").strip().lower()
    if t in EXPRESIONES:
        return t
    return ALIAS.get(t) or ALIAS.get("".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn"))


def de_au(au: dict) -> dict:
    """{"AU12": 0,5, "AU4L": 0,3…} -> músculos. Una unidad sin lado mueve los dos."""
    out: dict = {}
    for k, v in (au or {}).items():
        lado = k[-1] if k[-1:] in ("L", "R") and k[:-1] in AU else None
        for m, w in AU.get(k[:-1] if lado else k, {}).items():
            if lado is None or not m.endswith(LADOS) or m.endswith("_" + lado):
                out[m] = out.get(m, 0.0) + w * float(v)
    return out


def propio(semilla: int) -> dict:
    """El desparejo de cada persona: un lado gesticula un poco más que el otro, siempre igual."""
    r = np.random.default_rng(int(semilla) * 31 + 5)
    grupos = ("brow", "eye", "cheek", "mouth", "nose")
    return {g: float(np.clip(r.normal(0, 0.10), -0.2, 0.2)) for g in grupos}


def acomodar(pesos: dict, semilla: int | None = None) -> dict:
    """Aplica el desparejo de la persona y evita sumas que rompen la cara (párpado cerrado y apretado a la vez, cejas arriba y abajo a fondo)."""
    p = {}
    for k, v in pesos.items():
        if abs(v) > 1e-4:
            for n in ((k + "_L", k + "_R") if k in ("browInnerUp", "cheekPuff", "cheekRaiser") else (k,)):          # dichos sin lado: los dos
                p[n] = p.get(n, 0.0) + float(v)
    if semilla is not None:
        d = propio(semilla)
        for k in p:
            if k.endswith(LADOS) and not k.startswith("eyeLook"):
                g = next((x for x in d if k.startswith(x)), None)
                if g:
                    p[k] *= 1 + d[g] * (1 if k.endswith("_L") else -1)
    for s in LADOS:
        cierra = p.get("eyeBlink" + s, 0.0)
        if cierra > 0:
            for otro in ("eyeSquint", "eyeWide"):
                if otro + s in p:
                    p[otro + s] *= max(0.0, 1 - cierra)
        baja = p.get("browDown" + s, 0.0)
        if baja > 0 and "browOuterUp" + s in p:
            p["browOuterUp" + s] *= max(0.15, 1 - 0.8 * baja)
    junta = p.get("mouthClose", 0.0)
    if junta > p.get("jawOpen", 0.0):
        p["mouthClose"] = p.get("jawOpen", 0.0)
    return {k: float(np.clip(v, 0.0, 1.25)) for k, v in p.items()}


def mirar(izquierda: float, arriba: float) -> dict:
    """Hacia dónde miran los ojos (grados; izquierda y arriba DE LA PERSONA) -> músculos de los párpados que acompañan. El giro del globo lo pone `ojo.py`."""
    h, v = float(izquierda) / 32.0, float(arriba) / 26.0
    out = {}
    for s, sg in (("_L", 1.0), ("_R", -1.0)):
        if h * sg > 0:
            out["eyeLookOut" + s] = min(1.0, abs(h))
        elif h:
            out["eyeLookIn" + s] = min(1.0, abs(h))
        if v > 0:
            out["eyeLookUp" + s] = min(1.0, v)
        elif v < 0:
            out["eyeLookDown" + s] = min(1.0, -v)
    return out


def de_ficha(f: dict) -> dict:
    """-> {"m": músculos finales, "cabeza": (x, y, z) rad, "mirada": (izquierda, arriba) en grados} de una ficha.

    `expresion` puede ser un nombre o una mezcla {"culpa": 0.6, "cansada": 0.4}; encima se suman `au`, `musculos` y `mirada`."""
    e = f.get("expresion", "serena")
    mezcla = e if isinstance(e, dict) else {e: 1.0}
    m: dict = {}
    cab, mir = np.zeros(3), np.zeros(2)
    for n, w in mezcla.items():
        d = EXPRESIONES.get(nombre_de(n) or "serena", {})
        for k, v in d.get("m", {}).items():
            m[k] = m.get(k, 0.0) + v * float(w)
        cab += np.asarray(d.get("cabeza", (0, 0, 0)), float) * float(w)
        mir += np.asarray(d.get("mirada", (0, 0)), float) * float(w)
    m = _sumar(m, de_au(f.get("au")), {k: float(v) for k, v in (f.get("musculos") or {}).items()})
    if f.get("mirada") is not None:
        mir = mir + np.asarray(f["mirada"], float)
    mir[1] += np.degrees(float(f.get("mirada_alta", 0.0)))
    return {"m": acomodar(_sumar(m, mirar(*mir)), f.get("semilla")), "cabeza": cab, "mirada": mir}


def parpadeo(t: float, duracion: float = 0.28) -> float:
    """Cuánto está cerrado el párpado a los `t` segundos de empezar: baja rápido y sube más lento."""
    u = t / duracion
    if u <= 0 or u >= 1:
        return 0.0
    return float(np.sin(np.pi / 2 * u / 0.35) if u < 0.35 else np.cos(np.pi / 2 * (u - 0.35) / 0.65) ** 1.4)


def vida(t: float, semilla: int = 7) -> dict:
    """Lo que una cara hace sin querer en el instante `t`: parpadea cada 2 a 6 segundos (a veces dos veces), los ojos saltan de un punto a otro y tiembla apenas un músculo.
    -> {"m", "mirada", "cabeza"}"""
    r = np.random.default_rng(int(semilla) * 101 + 17)
    parp, cuando = 0.0, float(r.uniform(0.6, 2.5))
    while cuando < t + 1:
        parp = max(parp, parpadeo(t - cuando))
        if r.random() < 0.18:
            parp = max(parp, parpadeo(t - cuando - 0.34))
        cuando += float(r.uniform(2.0, 6.0))
    q = np.random.default_rng(int(semilla) * 103 + 29)
    a, b, desde, pasa = np.zeros(2), np.zeros(2), 0.0, 0.0
    while pasa <= t:                                                         # sacadas: el ojo salta en 40 ms y se queda quieto
        desde, a = pasa, b
        b = q.normal(0, (3.2, 1.7))
        pasa += float(q.uniform(0.35, 1.9))
    k = float(np.clip((t - desde) / 0.045, 0, 1))
    mir = a + (b - a) * k * k * (3 - 2 * k)
    w = lambda f, fase: float(np.sin(2 * np.pi * f * t + fase))                                 # noqa: E731
    m = {"browInnerUp": max(0.0, 0.035 * w(0.13, 1.0)), "mouthPress_L": max(0.0, 0.05 * w(0.09, 2.0)), "mouthPress_R": max(0.0, 0.04 * w(0.11, 4.0)),
         "eyeSquint_L": max(0.0, 0.05 * w(0.17, 0.5)), "eyeSquint_R": max(0.0, 0.05 * w(0.15, 0.9)), "jawOpen": max(0.0, 0.012 * w(0.25, 0.0)),
         "eyeBlink_L": parp, "eyeBlink_R": parp * 0.97}
    cab = (0.010 * w(0.21, 0.3) + 0.006 * w(0.37, 1.1), 0.014 * w(0.11, 2.2) + 0.006 * w(0.29, 0.2), 0.008 * w(0.16, 4.1))
    return {"m": {k_: v for k_, v in m.items() if v > 0}, "mirada": (float(mir[0]), float(mir[1])), "cabeza": cab}


def hablar(texto: str, por_segundo: float = 13.0) -> list:
    """Del texto (castellano) a la pista de bocas: [(segundo, visema, fuerza)]. Sirve para mover la cara aunque no haya audio."""
    t = unicodedata.normalize("NFC", texto.lower())
    t = "".join(c if c == "ñ" else unicodedata.normalize("NFD", c)[0] for c in t)
    t = t.replace("qu", "k").replace("ch", "4").replace("ll", "4").replace("rr", "r")
    t = re.sub(r"g(?=[ei])", "j", t)
    t = re.sub(r"c(?=[ei])", "s", t)
    pista, s = [(0.0, "sil", 1.0)], 0.12
    paso = 1.0 / por_segundo
    for c in t:
        if c == "4":
            v = "CH"
        elif c in _LETRA:
            v = _LETRA[c]
            if v is None:
                continue
        else:
            s += {" ": 0.25, ",": 2.2, ".": 4.0, ";": 3.0, ":": 3.0, "?": 4.0, "!": 4.0, "…": 5.0}.get(c, 0.0) * paso
            if c in ",.;:?!…":
                pista.append((s, "sil", 1.0))
            continue
        pista.append((s, v, 1.0 if v in ("aa", "E", "ih", "oh", "ou") else 0.85))
        s += paso * (1.25 if v in ("aa", "E", "ih", "oh", "ou") else 0.75)
    pista.append((s + 0.05, "sil", 1.0))
    return pista


def boca_en(pista: list, t: float) -> dict:
    """Los músculos de la boca en el instante `t`, con las bocas vecinas fundidas (nadie articula letra por letra)."""
    out: dict = {}
    total = 0.0
    for s, v, w in pista:
        k = np.exp(-((t - s) / 0.055) ** 2) * w
        if k > 0.02:
            total += k
            for m, x in VISEMAS[v].items():
                out[m] = out.get(m, 0.0) + x * k
    return {m: float(x / max(total, 0.35)) for m, x in out.items()}


def todos() -> tuple:
    """Todos los músculos disponibles en la malla."""
    return tuple(R.cargar()["gestos"])


__all__ = ["ALIAS", "AU", "EXPRESIONES", "NOMBRES_AU", "VISEMAS", "acomodar", "boca_en", "de_au", "de_ficha", "hablar", "mirar", "nombre_de", "parpadeo", "propio", "todos", "vida"]
