"""Física e interacción del personaje (documento 1, §7): representación visual separada de la de colisión.

- Enchufes: puntos con nombre, posición y dueño (hueso) para manos, espalda, caderas, cabeza y apoyo de los pies.
- Cápsulas de colisión simplificadas por tramo del cuerpo, medidas del modelo (no de cada pliegue dibujado).
- Materiales físicos por clase de pieza y la máquina de estados de las animaciones.
Todo en decímetros (las unidades del modelo); el exportador los pasa a metros."""
from __future__ import annotations

import numpy as np

# tramo -> (huesos que lo forman, hueso dueño, extremos del eje: cabeza del primero y cabeza del último)
TRAMOS = {
    "cabeza": (("head",), "head", ("head", None)),
    "torso": (("spine05", "spine04", "spine03", "spine02", "spine01", "breast.L", "breast.R"), "spine03", ("spine05", "neck01")),
    "brazo_i": (("upperarm01.L", "upperarm02.L"), "upperarm01.L", ("upperarm01.L", "lowerarm01.L")),
    "brazo_d": (("upperarm01.R", "upperarm02.R"), "upperarm01.R", ("upperarm01.R", "lowerarm01.R")),
    "antebrazo_i": (("lowerarm01.L", "lowerarm02.L"), "lowerarm01.L", ("lowerarm01.L", "wrist.L")),
    "antebrazo_d": (("lowerarm01.R", "lowerarm02.R"), "lowerarm01.R", ("lowerarm01.R", "wrist.R")),
    "mano_i": (("wrist.L", "metacarpal", "finger"), "wrist.L", ("wrist.L", "finger3-1.L")),
    "mano_d": (("wrist.R", "metacarpal", "finger"), "wrist.R", ("wrist.R", "finger3-1.R")),
    "muslo_i": (("upperleg01.L", "upperleg02.L"), "upperleg01.L", ("upperleg01.L", "lowerleg01.L")),
    "muslo_d": (("upperleg01.R", "upperleg02.R"), "upperleg01.R", ("upperleg01.R", "lowerleg01.R")),
    "pierna_i": (("lowerleg01.L", "lowerleg02.L"), "lowerleg01.L", ("lowerleg01.L", "foot.L")),
    "pierna_d": (("lowerleg01.R", "lowerleg02.R"), "lowerleg01.R", ("lowerleg01.R", "foot.R")),
    "pie_i": (("foot.L", "toe"), "foot.L", ("foot.L", "toe3-1.L")),
    "pie_d": (("foot.R", "toe"), "foot.R", ("foot.R", "toe3-1.R")),
}
# fracción de la masa del cuerpo por tramo (tablas antropométricas estándar de adulto, redondeadas)
MASA = {"cabeza": 0.081, "torso": 0.497, "brazo_i": 0.028, "brazo_d": 0.028, "antebrazo_i": 0.016, "antebrazo_d": 0.016, "mano_i": 0.006, "mano_d": 0.006,
        "muslo_i": 0.1, "muslo_d": 0.1, "pierna_i": 0.0465, "pierna_d": 0.0465, "pie_i": 0.0145, "pie_d": 0.0145}
# cómo responde al contacto cada clase de pieza (7.5: datos, no una respuesta única para todo)
MATERIALES_FISICOS = {
    "cara": {"clase": "blando", "friccion": 0.6, "rebote": 0.05, "superficie": "piel", "respuesta": "animado"},
    "cuello": {"clase": "blando", "friccion": 0.6, "rebote": 0.05, "superficie": "piel", "respuesta": "animado"},
    "pelo": {"clase": "blando", "friccion": 0.3, "rebote": 0.0, "superficie": "pelo", "respuesta": "secundario"},
    "torso": {"clase": "tela", "friccion": 0.7, "rebote": 0.02, "superficie": "tela", "respuesta": "animado"},
    "vestido": {"clase": "tela", "friccion": 0.55, "rebote": 0.02, "superficie": "tela", "respuesta": "secundario"},
    "capa": {"clase": "tela", "friccion": 0.55, "rebote": 0.02, "superficie": "tela", "respuesta": "secundario"},
    "pierna": {"clase": "tela", "friccion": 0.7, "rebote": 0.02, "superficie": "tela", "respuesta": "animado"},
    "calzado": {"clase": "rígido", "friccion": 0.9, "rebote": 0.1, "superficie": "suela", "respuesta": "contacto"},
    "sombrero": {"clase": "rígido", "friccion": 0.5, "rebote": 0.15, "superficie": "fieltro", "respuesta": "rígido"},
    "utileria": {"clase": "rígido", "friccion": 0.6, "rebote": 0.2, "superficie": "madera", "respuesta": "rígido"},
}
# capas de colisión de Godot (bits): qué es cada una
CAPAS = {"mundo": 1, "personaje": 2, "equipo": 3, "interaccion": 4}
ESTADOS = {"inicial": "respirar", "transiciones": [["respirar", "caminar"], ["caminar", "respirar"], ["respirar", "saludar"], ["saludar", "respirar"]]}


def _indices(nombres: list, huesos: tuple, lado: str | None) -> list:
    out = []
    for i, n in enumerate(nombres):
        for h in huesos:
            if n == h or (h in ("metacarpal", "finger", "toe") and n.startswith(h) and (lado is None or n.endswith(lado))):
                out.append(i)
                break
    return out


def capsulas(esc) -> list:
    """[{tramo, hueso, a, b, radio, masa}] medidas en la pose de referencia: el radio es el de la pieza más fina que cubre ese tramo."""
    nombres = list(esc.huesos["nombres"])
    idx = {n: i for i, n in enumerate(nombres)}
    P = np.asarray(esc.huesos["cabeza"], float)
    T = np.asarray(esc.huesos["cola"], float)
    mallas = [m for m in esc.mallas if "bi" in m.extra]
    V = np.concatenate([m.V for m in mallas])
    dom = np.concatenate([m.extra["bi"][np.arange(len(m.V)), m.extra["bw"].argmax(1)] for m in mallas])
    out = []
    for tramo, (huesos, dueno, (a_, b_)) in TRAMOS.items():
        if dueno not in idx:
            continue
        lado = ".L" if tramo.endswith("_i") else (".R" if tramo.endswith("_d") else None)
        ids = _indices(nombres, huesos, lado)
        pts = V[np.isin(dom, ids)]
        a = P[idx[a_]] if a_ in idx else P[idx[dueno]]
        b = P[idx[b_]] if b_ and b_ in idx else T[idx[dueno]]
        if tramo == "cabeza" and len(pts):
            a, b = P[idx["head"]], np.array([P[idx["head"]][0], float(np.percentile(pts[:, 1], 98)), P[idx["head"]][2]])
        d = b - a
        largo = float(np.linalg.norm(d))
        if largo < 1e-6 or not len(pts):
            continue
        t = np.clip((pts - a) @ d / largo ** 2, 0.0, 1.0)
        radio = float(np.percentile(np.linalg.norm(pts - (a + t[:, None] * d), axis=1), 60))
        if tramo == "cabeza":
            radio = float(np.percentile(np.abs(pts[:, 0] - a[0]), 85))
        out.append({"tramo": tramo, "hueso": dueno, "a": a.round(4).tolist(), "b": b.round(4).tolist(), "radio": round(radio, 4), "masa": MASA[tramo]})
    return out


def enchufes(esc, caps: list | None = None) -> list:
    """[{nombre, hueso, posicion, uso}]: nombre estable, dueño (hueso) y posición en la pose de referencia."""
    nombres = list(esc.huesos["nombres"])
    idx = {n: i for i, n in enumerate(nombres)}
    P = np.asarray(esc.huesos["cabeza"], float)
    T = np.asarray(esc.huesos["cola"], float)
    radios = {c["tramo"]: c["radio"] for c in (caps if caps is not None else capsulas(esc))}
    mallas = [m for m in esc.mallas if "bi" in m.extra]
    V = np.concatenate([m.V for m in mallas])
    piso = float(np.percentile(V[:, 1], 0.2))
    out = []
    for lado, s in ((".L", "i"), (".R", "d")):
        if "wrist" + lado in idx and "finger3-1" + lado in idx:
            out.append({"nombre": f"socket_mano_{s}", "hueso": "wrist" + lado, "uso": "agarre",
                        "posicion": ((P[idx["wrist" + lado]] + P[idx["finger3-1" + lado]]) / 2 + [0, 0, radios.get("mano_" + s, 0.2) * 0.5]).round(4).tolist()})
        if "foot" + lado in idx:
            tob = P[idx["foot" + lado]]
            punta = P[idx["toe3-1" + lado]] if "toe3-1" + lado in idx else T[idx["foot" + lado]]
            out.append({"nombre": f"socket_apoyo_{s}", "hueso": "foot" + lado, "uso": "contacto",
                        "posicion": [round(float((tob[0] + punta[0]) / 2), 4), round(piso, 4), round(float((tob[2] + punta[2]) / 2), 4)]})
        if "upperleg01" + lado in idx:
            h = P[idx["upperleg01" + lado]]
            signo = 1.0 if lado == ".L" else -1.0
            out.append({"nombre": f"socket_cadera_{s}", "hueso": "spine05" if "spine05" in idx else "root", "uso": "equipo",
                        "posicion": (h + [signo * radios.get("muslo_" + s, 0.6), 0.3, 0]).round(4).tolist()})
    if "spine01" in idx:
        out.append({"nombre": "socket_espalda", "hueso": "spine01", "uso": "equipo", "posicion": (P[idx["spine01"]] - [0, 0, radios.get("torso", 1.0)]).round(4).tolist()})
    if "head" in idx:
        arriba = float(np.percentile(V[:, 1], 99.8))
        out.append({"nombre": "socket_cabeza", "hueso": "head", "uso": "accesorio", "posicion": [round(float(P[idx["head"]][0]), 4), round(arriba, 4), round(float(P[idx["head"]][2]), 4)]})
    return out


def descripcion(esc) -> dict:
    """Todo lo físico del personaje, listo para guardar junto al GLB."""
    caps = capsulas(esc)
    clases = sorted({m.extra.get("clase", "") for m in esc.mallas if "bi" in m.extra})
    altura = float(max(np.percentile(m.V[:, 1], 99.8) for m in esc.mallas if "bi" in m.extra) - min(np.percentile(m.V[:, 1], 0.2) for m in esc.mallas if "bi" in m.extra))
    return {"unidades": "dm", "altura": round(altura, 3), "capsulas": caps, "enchufes": enchufes(esc, caps),
            "materiales_fisicos": {c: MATERIALES_FISICOS.get(c, MATERIALES_FISICOS["torso"]) for c in clases}, "capas_de_colision": CAPAS, "estados": ESTADOS}
