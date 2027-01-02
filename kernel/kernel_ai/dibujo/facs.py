"""Expresiones por unidades de acción (FACS): cada unidad mueve la piel alrededor de puntos de la cara, con caída suave, y se combinan con una fuerza 0..1.

Es la descripción que usan la animación y los estudios de expresión (Ekman y Friesen): «AU4 0,6 + AU15 0,3» = ceño algo fruncido y comisuras bajas."""
from __future__ import annotations

import numpy as np

from ..pro3d import anatomia as A

NOMBRES = {"AU1": "levantar el interior de las cejas", "AU2": "levantar el exterior de las cejas", "AU4": "fruncir y bajar las cejas", "AU5": "abrir el párpado",
           "AU6": "subir las mejillas", "AU7": "apretar los párpados", "AU12": "sonreír", "AU15": "bajar las comisuras", "AU17": "subir el mentón",
           "AU24": "apretar los labios", "AU25": "separar los labios", "AU43": "entrecerrar los ojos"}
# unidad: [(punto de la cara, desplazamiento en dm con +x hacia afuera de la cara, radios de caída en dm)]
_UNIDADES = {
    "AU1": [("cejaint", (0.0, 0.075, 0.0), (0.17, 0.11, 0.35))],
    "AU2": [("ceja", (0.01, 0.07, 0.0), (0.17, 0.11, 0.35))],
    "AU4": [("cejaint", (-0.035, -0.07, 0.01), (0.18, 0.11, 0.35)), ("ceja", (0.0, -0.028, 0.0), (0.15, 0.09, 0.3))],
    "AU5": [("parpado_sup", (0.0, 0.035, 0.0), (0.13, 0.055, 0.2))],
    "AU6": [("mejilla", (0.0, 0.07, 0.03), (0.22, 0.17, 0.3)), ("parpado_inf", (0.0, 0.022, 0.0), (0.14, 0.06, 0.2))],
    "AU7": [("parpado_inf", (0.0, 0.035, 0.0), (0.14, 0.06, 0.2)), ("parpado_sup", (0.0, -0.012, 0.0), (0.13, 0.055, 0.2))],
    "AU12": [("comisura", (0.045, 0.075, -0.02), (0.13, 0.11, 0.25))],
    "AU15": [("comisura", (0.005, -0.065, 0.0), (0.12, 0.10, 0.25))],
    "AU17": [("menton_labio", (0.0, 0.055, 0.02), (0.22, 0.12, 0.3)), ("labio_inf", (0.0, 0.025, 0.02), (0.2, 0.08, 0.3))],
    "AU24": [("labio_sup", (0.0, -0.022, -0.015), (0.24, 0.07, 0.3)), ("labio_inf", (0.0, 0.022, -0.015), (0.24, 0.07, 0.3))],
    "AU25": [("labio_inf", (0.0, -0.05, 0.0), (0.22, 0.09, 0.35)), ("labio_sup", (0.0, 0.012, 0.0), (0.2, 0.06, 0.3))],
    "AU43": [("parpado_sup", (0.0, -0.05, 0.005), (0.14, 0.065, 0.2))],
}


def aplicar(a: dict, P: np.ndarray, M: np.ndarray, au: dict) -> np.ndarray:
    au = {k: float(np.clip(v, 0.0, 1.5)) for k, v in au.items() if k in _UNIDADES and v}
    if not au:
        return P
    cara = A.puntos_de_la_cara(a)
    ojo = (A.punta(a, M, "eye.L") + A.punta(a, M, "eye.R")) / 2
    frente = (P[:, 2] > ojo[2] - 0.5)[:, None]
    out = P.copy()
    for lado, sg in (("L", 1.0), ("R", -1.0)):
        p = {n: P[cara[n + "_" + lado]] for n in ("ceja", "parpado_sup", "parpado_inf", "comisura")}
        p["cejaint"] = np.array([ojo[0] + sg * 0.14, p["ceja"][1], p["ceja"][2]])
        p["mejilla"] = p["comisura"] + np.array([sg * 0.18, 0.22, -0.05])
        p["labio_sup"], p["labio_inf"] = P[cara["labio_sup"]], P[cara["labio_inf"]]
        p["menton_labio"] = (P[cara["labio_inf"]] + P[cara["menton"]]) / 2
        for nombre, fuerza in au.items():
            for punto, (dx, dy, dz), radios in _UNIDADES[nombre]:
                if punto in ("labio_sup", "labio_inf", "menton_labio") and lado == "R":
                    continue                                       # los puntos del medio no se suman dos veces
                w = np.exp(-(((P - p[punto]) / np.asarray(radios)) ** 2).sum(1))[:, None] * frente
                out += w * fuerza * np.array([sg * dx, dy, dz])
    return out


__all__ = ["NOMBRES", "aplicar"]
