"""Acabado 3D: del personaje que construyó el dibujante a una escena de Blender (piel, ojos en capas, pelo hebra por hebra, telas y cuero con relieve).

Todo sale de la construcción y de reglas; no se abre ninguna imagen. Necesita Blender (PC); sin él queda el acabado 2D."""
from __future__ import annotations

import json
import math
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from ..core.errors import UserError
from ..pro3d import anatomia as A
from ..pro3d import blender as BL
from . import detalles as DT
from . import luz as LZ
from . import pelo as P
from .cuerpo import cabeza_derecha, centro_del_ojo, EXPRESIONES, Cuerpo
from .pintor import rgb

GUION = Path(__file__).with_name("render.bpy")
GROSOR = {"campera": 0.035, "faldón": 0.045, "cuello": 0.06, "pañuelo": 0.03, "cinturón": 0.05, "correa": 0.045, "tapa del morral": 0.05, "remera": 0.02, "faja": 0.045,
          "bota izquierda": 0.04, "bota derecha": 0.04}


def _lineal(c: np.ndarray) -> np.ndarray:
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def _mancha(col, V, centro, radios, color, fuerza):
    d = np.sqrt((((V - centro) / radios) ** 2).sum(1))
    a = np.clip(1.4 * (1.0 - d), 0, 1)[:, None] * fuerza
    col += (color - col) * a


def color_de_piel(c: Cuerpo, f: dict) -> np.ndarray:
    """Color por vértice (sRGB): labios, rubor, nariz, cuencas, orejas y nudillos."""
    V, ojo = c.V, c.ojo
    base = rgb(f["piel"]).astype(float)
    col = np.tile(base, (len(V), 1))
    cara = A.puntos_de_la_cara(c.a)
    p = {n: V[i] for n, i in cara.items()}
    rojo = base * np.array([1.02, 0.80, 0.78])
    labio = np.array([0.68, 0.34, 0.33])
    ancho = np.linalg.norm(p["comisura_L"] - p["comisura_R"]) / 2
    medio = (p["labio_sup"] + p["labio_inf"]) / 2
    alto = max(0.07, (p["labio_sup"][1] - p["labio_inf"][1]) / 2)
    _mancha(col, V, medio + (0, 0, -0.08), np.array([ancho * 1.05, alto * 1.45, 0.4]), labio, 1.0)
    _mancha(col, V, medio + (0, 0.005, -0.03), np.array([ancho * 1.0, 0.028, 0.35]), labio * 0.55, 0.9)
    _mancha(col, V, p["nariz"], np.array([0.22, 0.2, 0.22]), rojo, 0.55)
    for s in (-1.0, 1.0):
        _mancha(col, V, ojo + (s * 0.46, -0.46, 0.02), np.array([0.38, 0.30, 0.55]), rojo, 0.55)
        _mancha(col, V, ojo + (s * 0.31, 0.03, 0.12), np.array([0.25, 0.17, 0.3]), base * np.array([0.80, 0.70, 0.70]), 0.55)
        _mancha(col, V, ojo + (s * 0.30, -0.17, 0.25), np.array([0.20, 0.08, 0.3]), base * np.array([0.84, 0.76, 0.78]), 0.45)
        _mancha(col, V, ojo + (s * 0.76, -0.08, -0.85), np.array([0.2, 0.35, 0.35]), rojo, 0.6)
    for lado in "LR":
        for dedo in (2, 3, 4, 5):
            for art in (1, 2):
                h = f"finger{dedo}-{art}.{lado}"
                if h in c.a["index"]:
                    _mancha(col, V, A.punta(c.a, c.M, h), np.array([0.09, 0.09, 0.09]), rojo, 0.6)
    if f.get("humedad"):                                           # piel cansada: párpados y ojeras más cargados, nariz y pómulos encendidos
        for s in (-1.0, 1.0):
            _mancha(col, V, ojo + (s * 0.31, 0.07, 0.15), np.array([0.28, 0.12, 0.3]), base * np.array([0.62, 0.46, 0.45]), 0.6)
            _mancha(col, V, ojo + (s * 0.30, -0.15, 0.2), np.array([0.25, 0.09, 0.3]), base * np.array([0.72, 0.55, 0.58]), 0.6)
            _mancha(col, V, ojo + (s * 0.45, -0.52, 0.0), np.array([0.42, 0.32, 0.55]), base * np.array([0.95, 0.76, 0.72]), 0.3)
        _mancha(col, V, p["nariz"] + (0, 0.03, 0), np.array([0.26, 0.24, 0.3]), base * np.array([0.94, 0.74, 0.70]), 0.45)
    return np.clip(col, 0, 1)


def brillo_de_piel(c: Cuerpo, f: dict) -> np.ndarray:
    """Por vértice, 0..1: dónde la piel está húmeda (frente, nariz, labios, mentón, pómulos, cuello)."""
    V, ojo = c.V, c.ojo
    cara = A.puntos_de_la_cara(c.a)
    p = {n: V[i] for n, i in cara.items()}
    w = np.zeros(len(V))
    zonas = [(ojo + (0, 0.55, 0.1), (0.75, 0.40, 0.8), 1.0), (p["nariz"] + (0, 0.14, -0.05), (0.13, 0.45, 0.4), 1.0), ((p["labio_inf"]), (0.28, 0.10, 0.3), 1.0),
             (ojo + (0.48, -0.36, -0.1), (0.25, 0.18, 0.5), 0.8), (ojo + (-0.48, -0.36, -0.1), (0.25, 0.18, 0.5), 0.8), (p["labio_inf"] + (0, -0.35, -0.1), (0.3, 0.18, 0.4), 0.7),
             ((0.0, c.y["cuello"] + 0.25, 0.4), (0.6, 0.8, 0.9), 0.55)]
    for centro, radios, k in zonas:
        d = np.sqrt((((V - np.asarray(centro)) / np.asarray(radios)) ** 2).sum(1))
        w = np.maximum(w, np.clip(1.5 * (1 - d), 0, 1) * k)
    return (w * float(f.get("humedad", 0.0))).astype(np.float32)


# ------------------------------------------------------------------ ojos
def _marco(mira: np.ndarray) -> tuple:
    m = mira / np.linalg.norm(mira)
    u = np.cross([0.0, 1.0, 0.0], m)
    u /= np.linalg.norm(u)
    return u, np.cross(m, u), m


def _casquete_esferico(centro, radio, mira, desde, hasta, anillos, n=72) -> tuple:
    """Zona de una esfera entre dos ángulos desde el eje de la mirada -> (V, F, ángulo por vértice, vuelta por vértice)."""
    u, v, m = _marco(mira)
    ang = np.linspace(desde, hasta, anillos)
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    aa, tt = np.meshgrid(ang, t, indexing="ij")
    V = centro + radio * (np.sin(aa)[..., None] * (np.cos(tt)[..., None] * u + np.sin(tt)[..., None] * v) + np.cos(aa)[..., None] * m)
    F = []
    for j in range(anillos - 1):
        for i in range(n):
            a, b = j * n + i, j * n + (i + 1) % n
            F += [[a, a + n, b], [b, a + n, b + n]]
    return V.reshape(-1, 3), np.asarray(F), aa.ravel(), tt.ravel()


def _por_la_abertura(c: Cuerpo, lado: str, centro: np.ndarray, radio: float, mira: np.ndarray) -> np.ndarray:
    """La mirada de un ojo: hacia donde se pide, pero con el iris a la altura de lo que los párpados dejan ver (apenas tapado por el de arriba)."""
    try:
        sup, inf = abertura(c, lado)
    except ValueError:
        return mira
    medio = len(sup) // 4, len(sup) - len(sup) // 4
    alto_, bajo = float(sup[slice(*medio), 1].mean()), float(inf[slice(*medio), 1].mean())
    y = ((alto_ + bajo) / 2 + 0.34 * (alto_ - bajo) - centro[1]) / radio
    m = mira / np.linalg.norm(mira)
    m = np.array([m[0], float(np.clip(y, -0.45, 0.45)), m[2]])
    return m / np.linalg.norm(m)


def ojos(c: Cuerpo, f: dict, mira: np.ndarray) -> dict:
    """Esclerótica, iris con fibras y anillo, pupila hundida y córnea abombada, por ojo."""
    out = {}
    mira_pedida = mira
    r = np.random.default_rng(f["semilla"] + 31)
    color = rgb(f["ojos"]).astype(float)
    for lado, hueso in (("L", "eye.L"), ("R", "eye.R")):
        centro, radio = centro_del_ojo(c, lado)
        abre = 0.50                                                     # radio angular del iris
        mira = _por_la_abertura(c, lado, centro, radio, mira_pedida)
        V, F, ang, t = _casquete_esferico(centro, radio, mira, abre * 0.96, np.pi * 0.72, 22)
        blanco = np.tile([0.80, 0.76, 0.73], (len(V), 1))
        k = np.clip((ang - 0.7) / 1.1, 0, 1)[:, None]
        blanco += (np.array([0.66, 0.45, 0.42]) - blanco) * k
        blanco *= (1 - 0.35 * np.exp(-((ang - abre) / 0.07) ** 2))[:, None]          # limbo
        venas = (np.sin(11 * t + 9 * np.sin(3 * ang)) > 0.93) & (ang > 0.75)
        blanco[venas] *= np.array([0.96, 0.82, 0.82])
        out.update({f"esclera_{lado}_V": V, f"esclera_{lado}_F": F, f"esclera_{lado}_C": _lineal(blanco)})
        V, F, ang, t = _casquete_esferico(centro, radio * 0.975, mira, 0.001, abre, 26)
        s = ang / abre
        fibras = sum(a * np.sin(k_ * t + r.uniform(0, 6.28) + 3 * s) for k_, a in ((23, 0.10), (41, 0.08), (67, 0.05)))
        ci = color * (1.0 + fibras[:, None]) * (0.75 + 0.75 * np.exp(-((s - 0.62) / 0.25) ** 2))[:, None]
        ci += (np.array([0.62, 0.45, 0.18]) - ci) * (np.exp(-((s - 0.40) / 0.10) ** 2) * 0.65)[:, None]      # collarete ámbar
        ci *= (1 - 0.75 * np.clip((s - 0.82) / 0.18, 0, 1))[:, None]
        ci[s < 0.34] = 0.004
        ci *= (0.72 + 0.28 * np.clip(0.5 - np.sin(t) * 0.7, 0, 1))[:, None]          # la parte de arriba queda en sombra del párpado
        out.update({f"iris_{lado}_V": V, f"iris_{lado}_F": F, f"iris_{lado}_C": _lineal(np.clip(ci, 0, 1))})
        u, v, m = _marco(mira)
        V, F, ang, _ = _casquete_esferico(centro, radio * 1.005, mira, 0.001, 1.1, 24)
        V = V + m * (radio * 0.07 * np.clip(1 - (ang / abre) ** 2, 0, 1))[:, None]
        out.update({f"cornea_{lado}_V": V, f"cornea_{lado}_F": F})
        if f.get("brillo_ojos", 0.5) > 0:                               # el reflejo que le da vida a la mirada, arriba y a un costado del iris
            hacia = m + np.array([-0.22, 0.20, 0.0])
            hacia /= np.linalg.norm(hacia)
            V, F, _, _ = _casquete_esferico(centro + hacia * radio * 1.085, radio * 0.062, hacia, 0.001, np.pi * 0.9, 10)
            out.update({f"reflejo_{lado}_V": V, f"reflejo_{lado}_F": F})
    return out


# ------------------------------------------------------------------ hebras
def _suavizar(p: np.ndarray, n: int) -> np.ndarray:
    """Catmull-Rom: n puntos a lo largo de la guía."""
    q = np.concatenate([2 * p[:1] - p[1:2], p, 2 * p[-1:] - p[-2:-1]])
    t = np.linspace(0, len(p) - 1, n)
    i = np.minimum(t.astype(int), len(p) - 2)
    u = (t - i)[:, None]
    p0, p1, p2, p3 = q[i], q[i + 1], q[i + 2], q[i + 3]
    return 0.5 * (2 * p1 + (p2 - p0) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u ** 2 + (3 * p1 - p0 - 3 * p2 + p3) * u ** 3)


def _juntar(prefijo: str, curvas: list) -> dict:
    return {f"{prefijo}_p": np.concatenate([c[0] for c in curvas]), f"{prefijo}_n": np.array([len(c[0]) for c in curvas]),
            f"{prefijo}_r": np.concatenate([c[1] for c in curvas]), f"{prefijo}_c": _lineal(np.concatenate([c[2] for c in curvas]))}


def cabello(mech: list, f: dict, por_guia: int = 52) -> dict:
    """Cada guía se abre en muchas hebras que se agrupan hacia las puntas (mechones dentro del mechón), con algunas sueltas."""
    r = np.random.default_rng(f["semilla"] + 41)
    revuelto = float(f["pelo"].get("despeinado", 0.0))
    raiz, punta = rgb(f["pelo"]["raiz"]).astype(float), rgb(f["pelo"]["puntas"]).astype(float)
    hasta = f["pelo"].get("raiz_hasta")
    curvas = []
    for m in mech:
        g = _suavizar(m["puntos"], 28)
        s = np.linspace(0, 1, len(g))
        ancho = np.interp(s, np.linspace(0, 1, len(m["ancho"])), m["ancho"])
        tang = np.gradient(g, axis=0)
        tang /= np.maximum(np.linalg.norm(tang, axis=1, keepdims=True), 1e-9)
        lado = np.cross(tang, [0.0, 0.0, 1.0])
        lado /= np.maximum(np.linalg.norm(lado, axis=1, keepdims=True), 1e-9)
        fondo = np.cross(tang, lado)
        hijas = 6 if m["suelto"] else por_guia
        grupos = r.uniform(-0.5, 0.5, (5, 2)) * (1 + 0.8 * revuelto)
        claro = r.uniform(-0.18, 0.18)
        for _ in range(hijas):
            base = r.normal(0, 0.27, 2)
            gr = grupos[r.integers(5)]
            mezcla = (s ** (1.3 - 0.6 * revuelto))[:, None] * r.uniform(0.5 + 0.3 * revuelto, 0.95)
            off = base * (1 - mezcla) + gr * 0.55 * mezcla
            abre = np.maximum(ancho, 0.05)
            p = g + lado * (off[:, 0] * abre * 1.25)[:, None] + fondo * (off[:, 1] * abre * 0.55)[:, None]
            fr = r.uniform(5, 11)
            p = p + (lado * np.sin(fr * s * 3 + r.uniform(0, 6.28))[:, None] + fondo * np.cos(fr * s * 2.3 + r.uniform(0, 6.28))[:, None]) * (0.012 * s)[:, None]
            if r.random() < 0.02 + 0.05 * revuelto:                     # pelo que se escapa
                p = p + r.normal(0, 0.10 + 0.09 * revuelto, 3) * (s ** (2 - revuelto))[:, None]
            fin = r.integers(22 - int(7 * revuelto), 29 - int(2 * revuelto))
            ruido = r.normal(0, 0.05 + 0.08 * revuelto)
            if hasta is None:
                mix = np.clip((s - 0.15 - 0.25 * revuelto - claro - ruido) / (0.72 - 0.20 * revuelto), 0, 1)[:, None]
            else:                                                       # la raíz oscura termina donde se pide y de ahí aclara enseguida
                mix = np.clip((s - float(hasta) - 0.5 * claro - 0.5 * ruido) / 0.28, 0, 1)[:, None]
            col = (raiz + (punta - raiz) * mix ** 1.2) * r.uniform(0.82, 1.18)
            radio = 0.0030 * (1 - 0.85 * s ** 3)
            curvas.append((p[:fin], radio[:fin], np.clip(col[:fin], 0, 1)))
    return curvas


def nacimiento(c: Cuerpo, f: dict, cuantos: int = 11000) -> list:
    """Pelos cortos que nacen en todo el cuero cabelludo y siguen la caída: tapan el cráneo y la raya."""
    r = np.random.default_rng(f["semilla"] + 43)
    V, F = P.casquete(c)
    raiz, punta = rgb(f["pelo"]["raiz"]).astype(float), rgb(f["pelo"]["puntas"]).astype(float)
    aclara = float(f["pelo"].get("nacimiento", 0.0))                  # cuánto del color de las puntas llega al nacimiento
    centro = V.mean(0)
    a, b, d = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    area = np.linalg.norm(np.cross(b - a, d - a), axis=1)
    idx = r.choice(len(F), cuantos, p=area / area.sum())
    u, v = r.random(cuantos), r.random(cuantos)
    gira = u + v > 1
    u[gira], v[gira] = 1 - u[gira], 1 - v[gira]
    inicio = a[idx] + (b - a)[idx] * u[:, None] + (d - a)[idx] * v[:, None]
    curvas = []
    for p in inicio:
        n = p - centro
        n /= np.linalg.norm(n)
        lado = 1.0 if p[0] > 0.32 + r.normal(0, 0.08) else -1.0
        cae = np.array([lado * 0.8, -0.5, -0.35]) + r.normal(0, 0.12, 3)
        cae -= n * (cae @ n)
        cae /= np.linalg.norm(cae) + 1e-9
        largo = r.uniform(0.25, 0.6)
        s = np.linspace(0, 1, 7)[:, None]
        q = p + cae * s * largo + n * (0.09 * np.sin(s * 2.2) - 0.16 * s ** 2 * largo)
        curvas.append((q, 0.0036 * (1 - 0.8 * s[:, 0]), np.tile((raiz + (punta - raiz) * aclara) * r.uniform(0.85, 1.35), (7, 1))))
    return curvas


def _frente_de(V: np.ndarray, x: float, y: float) -> float:
    """La z de la piel de la cara en (x, y)."""
    d = (V[:, 0] - x) ** 2 + (V[:, 1] - y) ** 2
    cerca = np.argsort(d)[:12]
    return float(V[cerca, 2].max())


def abertura(c: Cuerpo, lado: str, columnas: int = 60) -> tuple:
    """El borde real de los párpados, MEDIDO: de frente, qué parte del globo no queda tapada por piel -> (línea de arriba, línea de abajo), de comisura a comisura."""
    centro, radio = centro_del_ojo(c, lado)
    xs = np.linspace(centro[0] - radio * 1.15, centro[0] + radio * 1.15, columnas)
    ys = np.linspace(centro[1] - radio, centro[1] + radio, 120)
    X, Y = np.meshgrid(xs, ys)
    d2 = (X - centro[0]) ** 2 + (Y - centro[1]) ** 2
    globo = centro[2] + np.sqrt(np.maximum(radio ** 2 - d2, 0))
    piel = np.full(X.shape, -np.inf)
    tri = c.V[c.F]
    cerca = tri[(np.abs(tri[..., 0] - centro[0]).min(1) < radio * 1.4) & (np.abs(tri[..., 1] - centro[1]).min(1) < radio * 1.4) & (tri[..., 2].max(1) > centro[2])]
    for a, b, d in cerca:                                            # profundidad de la piel por píxel (la más cercana a la cámara)
        den = (b[1] - d[1]) * (a[0] - d[0]) + (d[0] - b[0]) * (a[1] - d[1])
        if abs(den) < 1e-12:
            continue
        u = ((b[1] - d[1]) * (X - d[0]) + (d[0] - b[0]) * (Y - d[1])) / den
        v = ((d[1] - a[1]) * (X - d[0]) + (a[0] - d[0]) * (Y - d[1])) / den
        dentro = (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6)
        piel = np.where(dentro, np.maximum(piel, u * a[2] + v * b[2] + (1 - u - v) * d[2]), piel)
    visible = (d2 < radio ** 2) & (piel < globo - 0.004)
    cols = np.flatnonzero(visible.sum(0) >= 2)
    if len(cols) < 6:
        raise ValueError(f"no se encontró la abertura del ojo {lado}")
    arriba = ys[len(ys) - 1 - visible[::-1].argmax(0)][cols]
    abajo = ys[visible.argmax(0)][cols]
    def linea(y):
        q = y.copy()
        for _ in range(4):
            q[1:-1] = (q[:-2] + 2 * q[1:-1] + q[2:]) / 4
        z = centro[2] + np.sqrt(np.maximum(radio ** 2 - (xs[cols] - centro[0]) ** 2 - (q - centro[1]) ** 2, 0)) + radio * 0.09
        return np.stack([xs[cols], q, z], 1)
    return linea(arriba), linea(abajo)


def cejas_y_pestanas(c: Cuerpo, f: dict) -> dict:
    r = np.random.default_rng(f["semilla"] + 51)
    ojo = c.ojo
    cab = c.V[np.unique(c.F[(c.grupo[c.F] == "cabeza").all(1)])]
    cab = cab[cab[:, 2] > ojo[2] - 0.4]
    color = rgb(f["cejas_color"]) if f.get("cejas_color") else rgb(f["pelo"]["raiz"]).astype(float) * 0.8 + np.array([0.035, 0.03, 0.03])
    cejas = []
    for s in (-1.0, 1.0):
        for _ in range(int(420 * f.get("cejas", 1.0))):
            t = r.beta(1.2, 1.5)
            x = s * (0.12 + 0.42 * t)
            gesto = EXPRESIONES.get(f.get("expresion", "serena"), EXPRESIONES["serena"])
            y = ojo[1] + gesto[2] * (1 - t) + gesto[3] * t + 0.195 + 0.055 * math.sin(math.pi * min(1.0, t * 0.8)) - 0.075 * t ** 3 + r.normal(0, 0.017 * (1 - 0.6 * t))
            p0 = np.array([x, y, _frente_de(cab, x, y) + 0.004])
            ang = 1.25 - 1.6 * t + r.normal(0, 0.18)                       # junto al entrecejo suben, hacia la cola se acuestan
            d = np.array([s * math.cos(ang), math.sin(ang), 0.0]) * r.uniform(0.045, 0.085)
            p2 = p0 + d
            p2[2] = _frente_de(cab, p2[0], p2[1]) + 0.012
            p1 = (p0 + p2) / 2 + (0, 0, 0.012)
            cejas.append((np.stack([p0, p1, p2]), np.array([0.0017, 0.0013, 0.0003]), np.tile(color * r.uniform(0.85, 1.15), (3, 1))))
    pest = []
    for lado in "LR":
        sup, inf = abertura(c, lado)
        afuera_x = 1.0 if lado == "L" else -1.0
        for linea, n, largo, curva, grosor, trazo in ((sup, 150, 0.075, 0.032, 0.0017, 0.0075), (inf, 50, 0.028, -0.010, 0.0008, 0.0026)):
            if afuera_x < 0:
                linea = linea[::-1]                                     # siempre del lagrimal hacia la cola
            m = len(linea) - 1
            for _ in range(n):
                t = r.beta(1.5, 1.2) * 0.94 + 0.04
                i = min(int(t * m), m - 1)
                p0 = linea[i] + (linea[i + 1] - linea[i]) * (t * m - i)
                ll = largo * (0.45 + 0.75 * t * math.sin(math.pi * min(0.95, t * 0.85 + 0.1)) + 0.1) * r.uniform(0.8, 1.15)
                frente = np.array([afuera_x * 0.55 * (t - 0.35), 0.15 if curva > 0 else -0.35, 1.0])
                frente /= np.linalg.norm(frente)
                p1 = p0 + frente * ll * 0.6 + r.normal(0, 0.002, 3)
                p2 = p0 + frente * ll + (0, curva * r.uniform(0.7, 1.2), -0.006)
                pest.append((np.stack([p0, p1, p2]), np.array([grosor, grosor * 0.7, 0.0003]), np.tile([0.045, 0.03, 0.026], (3, 1))))
            s_ = np.linspace(0, 1, len(linea))
            pest.append((linea - (0, 0, 0.006), trazo * (0.35 + 0.65 * np.sin(math.pi * np.clip(s_ * 0.85 + 0.08, 0, 1))), np.tile([0.13, 0.07, 0.055], (len(linea), 1))))
    return {**_juntar("cejas", cejas), **_juntar("pestanas", pest)}


# ------------------------------------------------------------------ la tela
def bordes(V: np.ndarray, F: np.ndarray, minimo: float = 0.8) -> list:
    """Los cantos abiertos de una malla, como líneas (para los dobladillos)."""
    E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    _, inv, n = np.unique(np.sort(E, 1), axis=0, return_inverse=True, return_counts=True)
    libres = E[n[inv] == 1]
    sig: dict = {}
    for a, b in libres:
        sig.setdefault(int(a), []).append(int(b))
    lazos = []
    while sig:
        a = next(iter(sig))
        camino = [a]
        while camino[-1] in sig:
            u = camino[-1]
            v = sig[u].pop()
            if not sig[u]:
                del sig[u]
            camino.append(v)
        if len(camino) > 3:
            p = V[camino]
            q = p.copy()
            for _ in range(3):
                q[1:-1] = (q[:-2] + 2 * q[1:-1] + q[2:]) / 4
            if np.linalg.norm(np.diff(q, axis=0), axis=1).sum() > minimo:
                lazos.append(q)
    return lazos


def escena(c: Cuerpo, f: dict, piezas: list, mech: list, giro_mirada: float = 0.0) -> tuple:
    """-> (arreglos para Blender, descripción de las piezas)."""
    datos: dict = {}
    desc = []
    nuevas, hilos = DT.de_campera(c, f, piezas)
    puntadas = []
    for i, p in enumerate([q for q in piezas if q.nombre != "ojos"] + nuevas):
        datos[f"V{i}"], datos[f"F{i}"] = p.V, p.F
        vivo = "#{:02x}{:02x}{:02x}".format(*(int(x * 0.72 * 255) for x in rgb(p.color)))
        desc.append({"nombre": p.nombre, "color": p.color, "material": p.material, "grosor": GROSOR.get(p.nombre, 0.0), "vivo": vivo,
                     "radio_vivo": 0.022 if p.material == "cuero" else 0.028})
        if "metal_desde" in p.extra:
            datos[f"metal{i}"] = (np.arange(len(p.F)) >= p.extra["metal_desde"]).astype(np.int32)
        if p.extra.get("metal"):
            datos[f"metal{i}"] = np.ones(len(p.F), np.int32)
            desc[-1]["grosor"] = 0.0
            continue
        if "suela" in p.extra:
            desc[-1]["suela"] = float(p.extra["suela"])
        if p.extra.get("puntada"):
            centro = p.V.mean(0)
            puntadas += DT._puntadas([centro + (q - centro) * 0.9 + (0, 0, 0.03) for q in bordes(p.V, p.F, 0.3)])
            desc[-1]["grosor"] = 0.03
        elif p.material != "piel" and p.nombre not in ("cinturón", "correa"):
            lz = bordes(p.V, p.F)
            if lz:
                datos[f"borde{i}_p"] = np.concatenate(lz)
                datos[f"borde{i}_n"] = np.array([len(x) for x in lz])
    datos["col_piel"] = _lineal(color_de_piel(c, f))
    datos["brillo_piel"] = brillo_de_piel(c, f)
    c0, R, t = cabeza_derecha(c, f)
    gira = lambda p: p @ R.T + t                                             # lo armado sobre la cabeza derecha acompaña a la posada
    V, F = P.casquete(c0)
    datos["casco_V"], datos["casco_F"] = gira(V - (V - V.mean(0)) * 0.03), F
    cam = f.get("encuadre_retrato")
    if cam:                                                                  # un retrato ajustado mira a su cámara
        giro_mirada = math.radians(cam.get("giro", 0.0))
    mira = np.array([math.sin(giro_mirada), float(f.get("mirada_alta", 0.0)) + math.sin(math.radians((cam or {}).get("elevacion", 0.0))), math.cos(giro_mirada)])
    mira /= np.linalg.norm(mira)
    datos.update(ojos(c, f, mira))
    nace = [(gira(p), radio, color) for p, radio, color in nacimiento(c0, f)]          # las mechas ya vienen giradas de `hoja.armar`
    datos.update(_juntar("pelo", cabello(mech, f) + nace))
    datos.update(cejas_y_pestanas(c0, f))
    for k in ("cejas_p", "pestanas_p"):
        datos[k] = gira(datos[k])
    if puntadas:
        datos.update(_juntar("puntadas", [(q, np.full(len(q), 0.007), np.tile(hilos[0], (len(q), 1))) for q in puntadas]))
    return datos, desc


def renderizar(c: Cuerpo, f: dict, piezas: list, mech: list, vistas: list, *, muestras: int = 64, progress=None, exe: str | None = None, timeout: float = 3600) -> None:
    """`vistas`: [{"giro" grados, "cx", "cy" (dm, en ejes de la cámara), "k" px/dm, "size" (ancho, alto), "salida" png}]."""
    exe = exe or BL.find()
    if not exe:
        raise UserError("El acabado 3D necesita Blender. Instalalo (o definí KERNEL_BLENDER) o usá el acabado 2D.")
    datos, desc = escena(c, f, piezas, mech)
    with tempfile.TemporaryDirectory(prefix="kernel-dibujo-") as tmp:
        tmp = Path(tmp)
        np.savez(tmp / "datos.npz", **datos)
        (tmp / "escena.json").write_text(json.dumps({"piezas": desc, "vistas": vistas, "muestras": muestras, "raiz": f["pelo"]["raiz"], "pecas": f.get("pecas", 0.0), "desgaste": f.get("desgaste", 0.0), "manchas": f.get("manchas", 0.0), "humedad": f.get("humedad", 0.0), "brillo_ojos": f.get("brillo_ojos", 0.5), "cuello_y": float(c.y["cuello"]), "luz": LZ.esquema(f)}), encoding="utf-8")
        (tmp / "render.py").write_text(GUION.read_text(encoding="utf-8"), encoding="utf-8")
        log = tmp / "blender.log"
        with log.open("w") as out:
            r = subprocess.run([exe, "-b", "--factory-startup", "--python-exit-code", "1", "-P", str(tmp / "render.py"), "--", str(tmp / "datos.npz"), str(tmp / "escena.json")],
                               stdout=out, stderr=subprocess.STDOUT, timeout=timeout)
        faltan = [v["salida"] for v in vistas if not Path(v["salida"]).is_file()]
        if r.returncode or faltan:
            raise UserError("Blender no pudo renderizar el personaje:\n" + log.read_text(errors="replace")[-1500:])
