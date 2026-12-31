"""Compuerta anti-primitivas: ninguna capa del arte final puede ser una figura geométrica.

Dos controles independientes:
  · procedencia: si la capa declara que nació de una elipse, círculo, cápsula, cilindro, cono o caja, se rechaza sin mirar nada más;
  · medición: se le busca a la silueta la figura que mejor la explica (elipse, cápsula afinada, rectángulo redondeado, polígono de pocos lados).
    Si alguna coincide casi entera, es una figura geométrica aunque diga otra cosa.
Las piezas diminutas (un iris, un botón) quedan fuera de la medición: un iris es redondo de verdad."""
from __future__ import annotations

import numpy as np
from scipy import ndimage as ndi
from scipy.optimize import minimize

from ..core.errors import UserError

PRIMITIVAS = frozenset({"circle", "ellipse", "capsule", "box", "rbox", "tri", "triangle", "cylinder", "cone", "sphere", "torus"})
UMBRAL = 0.955              # IoU con la figura ajustada a partir de la cual la silueta ES esa figura
AREA_MINIMA = 0.004         # fracción del área de la figura entera por debajo de la cual una pieza no se mide
LADO = 220                  # las siluetas se miden a lo sumo a este tamaño


class ArteGeometrico(UserError):
    """El arte final tiene figuras geométricas."""


def _iou(a: np.ndarray, b: np.ndarray) -> float:
    u = int((a | b).sum())
    return float((a & b).sum()) / u if u else 0.0


def _preparar(mascara: np.ndarray) -> np.ndarray:
    m = np.asarray(mascara, bool)
    ys, xs = np.nonzero(m)
    if not len(ys):
        return m
    m = m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    k = LADO / max(m.shape)
    if k < 1:
        m = ndi.zoom(m.astype(np.float32), k, order=1) > 0.5
    return np.pad(m, 3)


def _rejilla(m: np.ndarray):
    ys, xs = np.mgrid[0:m.shape[0], 0:m.shape[1]].astype(np.float32)
    return xs, ys


def _ejes(m: np.ndarray):
    ys, xs = np.nonzero(m)
    c = np.array([xs.mean(), ys.mean()])
    val, vec = np.linalg.eigh(np.cov(np.stack([xs - c[0], ys - c[1]])) + np.eye(2) * 1e-6)
    return c, val, vec, np.stack([xs - c[0], ys - c[1]], 1)


def _elipse(m: np.ndarray) -> float:
    c, val, vec, _ = _ejes(m)
    X, Y = _rejilla(m)
    u = (X - c[0]) * vec[0, 1] + (Y - c[1]) * vec[1, 1]
    v = (X - c[0]) * vec[0, 0] + (Y - c[1]) * vec[1, 0]
    return _iou(m, (u / (2 * np.sqrt(val[1]))) ** 2 + (v / (2 * np.sqrt(val[0]))) ** 2 <= 1.0)


def _ajustar(m: np.ndarray, dibujar, x0: list) -> float:
    r = minimize(lambda p: -_iou(m, dibujar(p)), np.asarray(x0, float), method="Nelder-Mead",
                 options={"maxiter": 500, "xatol": 0.2, "fatol": 1e-4, "initial_simplex": np.vstack([x0, np.asarray(x0, float) + np.eye(len(x0)) * 5.0])})
    return float(-r.fun)


def _capsula(m: np.ndarray) -> float:
    c, _, vec, pts = _ejes(m)
    eje = vec[:, 1]
    t = pts @ eje
    ancho = np.abs(pts @ vec[:, 0]).max()
    a, b = c + eje * (t.min() + ancho), c + eje * (t.max() - ancho)
    X, Y = _rejilla(m)

    def dibujar(p):
        ax, ay, bx, by, r0, r1 = p
        dx, dy = bx - ax, by - ay
        s = np.clip(((X - ax) * dx + (Y - ay) * dy) / (dx * dx + dy * dy + 1e-9), 0, 1)
        return np.hypot(X - ax - s * dx, Y - ay - s * dy) <= r0 + (r1 - r0) * s

    return _ajustar(m, dibujar, [a[0], a[1], b[0], b[1], ancho, ancho])


def _caja(m: np.ndarray) -> float:
    c, _, vec, pts = _ejes(m)
    X, Y = _rejilla(m)
    u, v = pts @ vec[:, 1], pts @ vec[:, 0]
    ang = float(np.arctan2(vec[1, 1], vec[0, 1]))

    def dibujar(p):
        cx, cy, hw, hh, r, g = p
        ca, sa = np.cos(ang + g / 57.3), np.sin(ang + g / 57.3)
        dx, dy = X - cx, Y - cy
        r = float(np.clip(r, 0, max(0.0, min(hw, hh))))
        qx, qy = np.abs(dx * ca + dy * sa) - hw + r, np.abs(-dx * sa + dy * ca) - hh + r
        return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) <= r

    return _ajustar(m, dibujar, [c[0], c[1], (u.max() - u.min()) / 2, (v.max() - v.min()) / 2, 2.0, 0.0])


def _poligono(m: np.ndarray, lados: int = 7) -> float:
    """El polígono de a lo sumo `lados` lados que sale de simplificar el contorno."""
    import cv2
    cont, _ = cv2.findContours(m.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    c = max(cont, key=cv2.contourArea)
    peri = cv2.arcLength(c, True)
    for k in np.linspace(0.004, 0.08, 40):
        p = cv2.approxPolyDP(c, k * peri, True)
        if len(p) <= lados:
            lienzo = np.zeros(m.shape, np.uint8)
            cv2.fillPoly(lienzo, [p], 1)
            return _iou(m, lienzo > 0)
    return 0.0


FIGURAS = {"elipse": _elipse, "cápsula": _capsula, "caja": _caja, "polígono": _poligono}


def figura_que_la_explica(mascara: np.ndarray) -> tuple:
    """-> (nombre de la figura que mejor coincide, IoU)."""
    m = _preparar(mascara)
    if not m.any():
        return "", 0.0
    mejor = ("", 0.0)
    for nombre, f in FIGURAS.items():
        v = f(m)
        if v > mejor[1]:
            mejor = (nombre, v)
        if mejor[1] >= UMBRAL:
            break
    return mejor


def revisar(capas: list, *, umbral: float = UMBRAL) -> dict:
    """`capas`: [{"nombre", "mascara" (bool, la silueta entera de la pieza, sin recortes por tapado), "origen"?: texto o lista}].
    -> {"pasa", "rechazadas": [{nombre, motivo}], "medidas": {nombre: [figura, iou]}}."""
    total = None
    for c in capas:
        m = np.asarray(c["mascara"], bool)
        total = m.copy() if total is None else total | m
    area = max(int(total.sum()) if total is not None else 0, 1)
    rechazadas, medidas = [], {}
    for c in capas:
        origen = c.get("origen") or []
        malas = sorted(PRIMITIVAS & set([origen] if isinstance(origen, str) else origen))
        if malas:
            rechazadas.append({"nombre": c["nombre"], "motivo": f"nació de {', '.join(malas)}"})
            continue
        if int(np.asarray(c["mascara"], bool).sum()) < AREA_MINIMA * area:
            continue
        figura, v = figura_que_la_explica(c["mascara"])
        medidas[c["nombre"]] = [figura, round(v, 3)]
        if v >= umbral:
            rechazadas.append({"nombre": c["nombre"], "motivo": f"su silueta es una figura geométrica ({figura}, coincide {v:.1%})"})
    return {"pasa": bool(capas) and not rechazadas, "rechazadas": rechazadas, "medidas": medidas}


def exigir(capas: list) -> dict:
    r = revisar(capas)
    if not r["pasa"]:
        que = "; ".join(f"{x['nombre']}: {x['motivo']}" for x in r["rechazadas"][:6]) or "no hay ninguna capa"
        raise ArteGeometrico(f"El arte no pasa la compuerta de siluetas ({que}). Las figuras geométricas no pueden ser arte final.")
    return r


def _origenes(forma: dict) -> set:
    tipos = {str(forma.get("type", ""))}
    for k in ("a", "b", "of"):
        sub = forma.get(k)
        for s in sub if isinstance(sub, list) else [sub]:
            if isinstance(s, dict):
                tipos |= _origenes(s)
    return tipos


def capas_de_escena(escena, lado: int = 256) -> list:
    """Las piezas de una escena de `render.sdf`, cada una entera, con su procedencia."""
    import dataclasses

    from ..render import sdf
    capas = []
    for i, parte in enumerate(escena.parts):
        sola = dataclasses.replace(escena, parts=[parte])
        capas.append({"nombre": f"{parte.name}#{i}", "mascara": sdf.render_scene(sola, lado)["mask"] > 0.5, "origen": sorted(_origenes(parte.shape))})
    return capas
