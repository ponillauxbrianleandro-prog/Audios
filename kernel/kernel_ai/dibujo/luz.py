"""Luz, cámara y color: lo que un pedido puede cambiar sin tocar el diseño del personaje. Los nombres son los que usa el recetario técnico."""
from __future__ import annotations

import numpy as np
from PIL import Image

# cada luz: (nombre, dirección en ejes de la cámara: derecha, arriba, hacia quien mira; intensidad; color; ángulo del sol en grados)
_CALIDA, _FRIA = (1.0, 0.90, 0.78), (0.70, 0.80, 1.0)


def _esquema(principal, relleno, contorno, cenital, mundo=(0.20, 0.22, 0.26), fuerza_mundo=0.9, exposicion=0.15):
    luces = [(n, *v) for n, v in (("principal", principal), ("relleno", relleno), ("contorno", contorno), ("cenital", cenital)) if v]
    return {"luces": luces, "mundo": mundo, "fuerza_mundo": fuerza_mundo, "exposicion": exposicion}


ESQUEMAS = {
    "dramática": _esquema(((-0.52, 0.56, 0.64), 5.2, (1.0, 0.86, 0.70), 34), ((0.75, 0.0, 0.66), 0.9, _FRIA, 80), ((0.80, 0.42, -0.60), 1.7, (0.70, 0.80, 1.0), 14),
                          ((-0.85, 0.30, -0.60), 1.0, (1.0, 0.86, 0.68), 14), mundo=(0.10, 0.095, 0.10), fuerza_mundo=0.6, exposicion=0.18),
    "estudio": _esquema(((-0.75, 0.55, 0.55), 4.2, _CALIDA, 12), ((0.8, 0.1, 0.6), 0.75, _FRIA, 60), ((0.55, 0.45, -0.7), 5.0, (0.80, 0.86, 1.0), 6), ((0.0, 1.0, 0.15), 0.9, (1.0, 0.96, 0.9), 30)),
    "contraluz": _esquema(((0.5, 0.45, -0.75), 7.5, (1.0, 0.86, 0.66), 4), ((-0.4, 0.15, 0.9), 0.7, _FRIA, 60), ((-0.7, 0.3, -0.65), 4.0, (0.75, 0.84, 1.0), 6), None, fuerza_mundo=0.55),
    "atardecer": _esquema(((-0.9, 0.12, 0.42), 4.8, (1.0, 0.62, 0.32), 5), ((0.8, 0.5, 0.3), 0.9, (0.48, 0.56, 0.95), 70), ((0.6, 0.25, -0.75), 4.0, (1.0, 0.55, 0.35), 5), None,
                          mundo=(0.30, 0.20, 0.24), fuerza_mundo=0.8),
    "noche": _esquema(((-0.5, 0.75, 0.4), 1.6, (0.55, 0.68, 1.0), 2), ((0.8, -0.1, 0.5), 0.15, (0.35, 0.42, 0.75), 60), ((0.6, 0.35, -0.7), 4.5, (0.55, 0.75, 1.0), 4), None,
                      mundo=(0.03, 0.05, 0.12), fuerza_mundo=1.0, exposicion=0.0),
    "alto contraste": _esquema(((-0.95, 0.35, 0.2), 5.5, _CALIDA, 3), None, ((0.75, 0.2, -0.6), 2.5, _FRIA, 4), None, mundo=(0.04, 0.04, 0.05), fuerza_mundo=0.5),
    "suave": _esquema(((-0.35, 0.45, 0.85), 2.4, (1.0, 0.96, 0.92), 90), ((0.6, 0.2, 0.75), 1.6, (0.92, 0.94, 1.0), 120), None, ((0.0, 1.0, 0.2), 1.0, (1.0, 1.0, 1.0), 90),
                      mundo=(0.55, 0.56, 0.58), fuerza_mundo=1.0, exposicion=0.05),
    "cenital": _esquema(((0.0, 1.0, 0.25), 5.5, (1.0, 0.95, 0.88), 6), ((0.0, -0.3, 0.9), 0.35, _FRIA, 90), ((0.6, 0.4, -0.7), 2.0, _FRIA, 6), None, fuerza_mundo=0.6),
    "lateral": _esquema(((-1.0, 0.15, 0.08), 5.0, _CALIDA, 6), ((0.9, 0.0, 0.45), 0.6, _FRIA, 60), ((0.5, 0.4, -0.75), 3.0, _FRIA, 6), None),
    "desde abajo": _esquema(((-0.15, -0.8, 0.55), 4.0, (1.0, 0.72, 0.45), 8), ((0.7, 0.4, 0.5), 0.4, _FRIA, 60), ((0.55, 0.45, -0.7), 3.0, _FRIA, 6), None, mundo=(0.05, 0.05, 0.08)),
}


def esquema(f: dict) -> dict:
    """El esquema de luz pedido, con los retoques de la ficha (`luz_ajuste`): exposición (pasos), relleno y fondo (factores), y la principal girada
    (`giro` y `altura`, en radianes, sobre su dirección)."""
    e = ESQUEMAS.get(f.get("luz"), ESQUEMAS["estudio"])
    a = f.get("luz_ajuste")
    if not a:
        return e
    luces = []
    for n, d, k, color, ang in e["luces"]:
        if n == "principal":
            x, y, z = np.asarray(d, float) / np.linalg.norm(d)
            g, h = np.arctan2(x, z) + a.get("giro", 0.0), np.arcsin(y) + a.get("altura", 0.0)
            d = (float(np.sin(g) * np.cos(h)), float(np.sin(h)), float(np.cos(g) * np.cos(h)))
            k = k * a.get("principal", 1.0)
        elif n == "relleno":
            k = k * a.get("relleno", 1.0)
        else:
            k = k * a.get("contorno", 1.0)
        luces.append((n, d, k, color, ang))
    return {**e, "luces": luces, "exposicion": e["exposicion"] + a.get("exposicion", 0.0), "fuerza_mundo": e["fuerza_mundo"] * a.get("ambiente", 1.0)}


def direccion(f: dict) -> np.ndarray:
    """La luz principal como vector unitario (para el pintor 2D)."""
    if f.get("luz") in (None, "estudio"):
        d = np.array([-0.42, 0.55, 0.72])
    else:
        d = np.array(esquema(f)["luces"][0][1], float)
        d[2] = max(d[2], 0.15)                                   # una vista pintada no puede quedar entera a oscuras
    return d / np.linalg.norm(d)


# encuadres del retrato: (cuánto baja el centro desde los ojos, píxeles por decímetro, ancho, alto)
ENCUADRES = {"primer plano": (0.35, 390.0, 900, 1100), "busto": (0.75, 230.0, 900, 1100), "plano medio": (2.4, 130.0, 900, 1100), "plano americano": (4.3, 85.0, 900, 1100),
             "plano entero": (7.4, 57.0, 900, 1200)}


def retrato(f: dict, ojo_y: float) -> dict:
    """El pedido de cámara del retrato: encuadre, giro, picado/contrapicado (grados) y distancia focal (0 = sin perspectiva)."""
    c = f.get("camara", {})
    baja, k, ancho, alto = ENCUADRES.get(c.get("encuadre"), ENCUADRES["busto"])
    return {"giro": float(c.get("giro", 12.0)), "cx": 0.0, "cy": ojo_y - baja, "k": k, "size": [ancho, alto], "elevacion": float(c.get("elevacion", 0.0)), "focal": float(c.get("focal", 0.0))}


def etalonar(im: Image.Image, nombre: str | None) -> Image.Image:
    """Etalonaje final de la imagen entregada."""
    if not nombre:
        return im
    a = np.asarray(im.convert("RGB"), np.float32) / 255.0
    gris = (a @ np.array([0.2126, 0.7152, 0.0722], np.float32))[..., None]
    if nombre == "blanco y negro":
        a = np.repeat(np.clip((gris - 0.5) * 1.15 + 0.5, 0, 1), 3, 2)
    elif nombre == "sepia":
        a = gris * np.array([1.10, 0.90, 0.68], np.float32)
    elif nombre == "desaturado":
        a = gris + (a - gris) * 0.45
    elif nombre == "saturado":
        a = gris + (a - gris) * 1.35
    elif nombre == "cálido":
        a = a * np.array([1.08, 1.0, 0.88], np.float32)
    elif nombre == "frío":
        a = a * np.array([0.90, 0.99, 1.11], np.float32)
    elif nombre == "teal and orange":
        k = np.clip((gris - 0.45) * 2.2, -1, 1)
        a = a + np.where(k > 0, k, 0) * np.array([0.08, 0.01, -0.07], np.float32) - np.where(k < 0, k, 0) * np.array([-0.06, 0.03, 0.05], np.float32)
    elif nombre == "pastel":
        a = 1 - (1 - (gris + (a - gris) * 0.75)) * 0.72
    return Image.fromarray((np.clip(a, 0, 1) * 255).round().astype(np.uint8))
