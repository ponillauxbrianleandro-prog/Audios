"""Criaturas cuadrúpedas propias (caninos y herbívoros infectados): superficie orgánica, pelaje, esqueleto y animaciones, en GLB. Sin imágenes ni recursos ajenos.

Anatomía comparada: los caninos son digitígrados (caminan sobre los dedos, con el «talón» alto) y los ungulados, sobre pezuñas. El cuerpo es una unión suave
de conos redondeados alrededor del esqueleto (campo de distancias) convertida en malla por «surface nets»; el pelo son mechas cortas que nacen de la piel.
Unidades: metros, Y arriba, la criatura mira a +Z."""
from __future__ import annotations

import json
import struct
from pathlib import Path

import numpy as np

from ..character.gltf import _Bin, _quat
from ..pro3d import anatomia as A

HUESOS = ["cadera", "lomo", "pecho", "cuello", "cabeza", "mandibula", "cola_a", "cola_b",
          *[f"{h}_{l}" for l in "LR" for h in ("brazo", "antebrazo", "mano", "muslo", "pierna", "pie")]]
PADRE = {"lomo": "cadera", "pecho": "lomo", "cuello": "pecho", "cabeza": "cuello", "mandibula": "cabeza", "cola_a": "cadera", "cola_b": "cola_a",
         **{f"{n}_{l}": (f"{p}_{l}" if p not in ("pecho", "cadera") else p) for l in "LR"
            for n, p in (("brazo", "pecho"), ("antebrazo", "brazo"), ("mano", "antebrazo"), ("muslo", "cadera"), ("pierna", "muslo"), ("pie", "pierna"))}}
ANIMACIONES = {"reposo": (2.0, 16), "caminar": (1.1, 24), "trotar": (0.7, 20), "galopar": (0.52, 20), "atacar": (0.75, 18), "herido": (0.45, 10), "morir": (1.1, 16)}

# ---------------------------------------------------------------- especies: medidas en metros y colores
ESPECIES = {
    "cimarron": {"nombre": "Perro cimarrón", "alzada": 0.62, "largo": 0.74, "pecho": 0.17, "vientre": 0.115, "cabeza": 0.105, "hocico": 0.15, "cuello": 0.24, "pata": 0.052,
                 "orejas": 0.16, "cola": 0.40, "pelo": "#6b5238", "panza": "#b29a76", "lomo": "#33261b", "largo_pelo": 0.030, "ojos": "#c9a13a", "sarna": 0.0, "heridas": 0.0},
    "parasitado": {"nombre": "Can parasitado", "alzada": 0.64, "largo": 0.76, "pecho": 0.17, "vientre": 0.095, "cabeza": 0.105, "hocico": 0.15, "cuello": 0.25, "pata": 0.048,
                   "orejas": 0.20, "cola": 0.36, "pelo": "#4c4a45", "panza": "#7d746a", "lomo": "#23211f", "largo_pelo": 0.024, "ojos": "#d8e24a", "sarna": 0.35, "heridas": 0.45,
                   "tentaculos": 7},
    "muerto": {"nombre": "Can muerto", "alzada": 0.58, "largo": 0.72, "pecho": 0.15, "vientre": 0.07, "cabeza": 0.10, "hocico": 0.14, "cuello": 0.22, "pata": 0.040,
               "orejas": 0.10, "cola": 0.30, "pelo": "#565a50", "panza": "#6f6a5c", "lomo": "#3a3d35", "largo_pelo": 0.018, "ojos": "#dfe8e4", "sarna": 0.7, "heridas": 0.8,
               "costillas": True},
    "mastin": {"nombre": "Mastín abierto (jefe)", "alzada": 1.15, "largo": 1.35, "pecho": 0.38, "vientre": 0.24, "cabeza": 0.23, "hocico": 0.25, "cuello": 0.42, "pata": 0.12,
               "orejas": 0.22, "cola": 0.55, "pelo": "#2b211d", "panza": "#55403a", "lomo": "#120d0c", "largo_pelo": 0.045, "ojos": "#ff5a2a", "sarna": 0.3, "heridas": 0.7,
               "tentaculos": 14, "boca_abierta": True},
    "ciervo": {"nombre": "Ciervo infectado", "alzada": 1.05, "largo": 1.0, "pecho": 0.22, "vientre": 0.17, "cabeza": 0.095, "hocico": 0.17, "cuello": 0.48, "pata": 0.046,
               "orejas": 0.17, "cola": 0.14, "pelo": "#8a5a32", "panza": "#c7ab84", "lomo": "#5a3a22", "largo_pelo": 0.018, "ojos": "#e8f0c0", "sarna": 0.15, "heridas": 0.3,
               "astas": True, "pezunas": True},
    "jabali": {"nombre": "Jabalí infectado", "alzada": 0.72, "largo": 0.92, "pecho": 0.27, "vientre": 0.22, "cabeza": 0.15, "hocico": 0.21, "cuello": 0.16, "pata": 0.062,
               "orejas": 0.13, "cola": 0.16, "pelo": "#3b322b", "panza": "#5b4f44", "lomo": "#1c1815", "largo_pelo": 0.045, "ojos": "#ffb23a", "sarna": 0.2, "heridas": 0.35,
               "colmillos": True, "pezunas": True, "hocico_ancho": 0.44},
    "vaca": {"nombre": "Vaca infectada", "alzada": 1.30, "largo": 1.40, "pecho": 0.38, "vientre": 0.37, "cabeza": 0.17, "hocico": 0.24, "cuello": 0.40, "pata": 0.085,
             "orejas": 0.20, "cola": 0.65, "pelo": "#d8d2c6", "panza": "#e4ded2", "lomo": "#2a2522", "largo_pelo": 0.012, "ojos": "#f2f2d0", "sarna": 0.1, "heridas": 0.5,
             "cuernos": True, "pezunas": True, "manchas_grandes": True, "tentaculos": 9, "hocico_ancho": 0.62},
}


def _rgb(h: str) -> np.ndarray:
    return np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)])


def _lineal(c: np.ndarray) -> np.ndarray:
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


# ---------------------------------------------------------------- esqueleto
def esqueleto(e: dict) -> dict:
    """-> {hueso: (origen, punta)} en la pose de reposo."""
    h, l = e["alzada"], e["largo"]
    cruz = h - e["pecho"] * 0.55                       # altura del eje del pecho
    ancho = e["pecho"] * 0.72
    cad = np.array([0.0, cruz - e["pecho"] * 0.05, -l * 0.42])
    lom = np.array([0.0, cruz - e["pecho"] * 0.02, -l * 0.08])
    pec = np.array([0.0, cruz, l * 0.24])
    cue = pec + [0.0, e["pecho"] * 0.35, e["pecho"] * 0.75]
    cab = cue + np.array([0.0, 0.72, 0.70]) * e["cuello"]
    hoc = cab + [0.0, -e["cabeza"] * 0.28, e["cabeza"] * 0.7 + e["hocico"]]
    abre = 0.55 if e.get("boca_abierta") else 0.22
    man = cab + [0.0, -e["cabeza"] * 0.55, e["cabeza"] * 0.35]
    col = cad + [0.0, e["vientre"] * 0.4, -e["pecho"] * 0.45]
    colm = col + np.array([0.0, -0.20, -0.98]) * e["cola"] * 0.5
    out = {"cadera": (cad, lom), "lomo": (lom, pec), "pecho": (pec, cue), "cuello": (cue, cab), "cabeza": (cab, hoc),
           "mandibula": (man, man + np.array([0.0, -np.sin(abre), np.cos(abre)]) * (e["hocico"] + e["cabeza"] * 0.35)),
           "cola_a": (col, colm), "cola_b": (colm, colm + np.array([0.0, -0.38, -0.92]) * e["cola"] * 0.5)}
    codo = cruz - e["pecho"] * 0.75
    for s, sg in (("L", 1.0), ("R", -1.0)):
        x = sg * ancho
        # mano: hombro atrás del pecho, codo hacia atrás, muñeca y dedos
        hom = np.array([x, cruz - e["pecho"] * 0.15, l * 0.27])
        cod = np.array([x * 1.04, codo, l * 0.19])
        mun = np.array([x * 1.02, codo * 0.24, l * 0.23])
        out[f"brazo_{s}"] = (hom, cod)
        out[f"antebrazo_{s}"] = (cod, mun)
        out[f"mano_{s}"] = (mun, np.array([x * 1.02, e["pata"] * 0.55, l * 0.27]))
        # pata: cadera, rodilla adelante, garrón (talón) alto y atrás: digitígrado
        cade = np.array([x * 0.9, cruz - e["pecho"] * 0.12, -l * 0.40])
        rod = np.array([x * 1.04, codo * 0.88, -l * 0.28])
        gar = np.array([x * 1.02, codo * 0.40, -l * 0.52])
        out[f"muslo_{s}"] = (cade, rod)
        out[f"pierna_{s}"] = (rod, gar)
        out[f"pie_{s}"] = (gar, np.array([x * 1.02, e["pata"] * 0.55, -l * 0.44]))
    return {k: (np.asarray(a, float), np.asarray(b, float)) for k, (a, b) in out.items()}


def _volumenes(e: dict, esq: dict) -> list:
    """-> [(a, b, radio_a, radio_b, hueso)]: los conos redondeados que forman la carne."""
    p, v, c, q = e["pecho"], e["vientre"], e["cabeza"], e["pata"]
    out = []

    def cono(hueso, a, b, ra, rb):
        out.append((np.asarray(a, float), np.asarray(b, float), float(ra), float(rb), hueso))

    cad, lom, pec = esq["cadera"][0], esq["lomo"][0], esq["pecho"][0]
    cono("pecho", pec + [0, -p * 0.12, -p * 0.35], pec + [0, -p * 0.05, p * 0.28], p, p * 0.86)
    cono("lomo", lom, pec + [0, -p * 0.08, -p * 0.4], v, p * 0.92)
    cono("cadera", cad + [0, 0, 0.01], lom, p * 0.74, v)
    cono("cadera", cad + [0, p * 0.04, -p * 0.22], cad + [0, 0, p * 0.2], p * 0.56, p * 0.7)
    cue, cab = esq["cuello"]
    cono("cuello", esq["pecho"][0] + [0, p * 0.12, p * 0.3], cab + (cue - cab) * 0.12, p * 0.66, c * 0.74)
    cono("cabeza", cab + [0, 0, -c * 0.15], cab + [0, 0, c * 0.35], c, c * 0.86)
    hoc = esq["cabeza"][1]
    ancho_hocico = e.get("hocico_ancho", 0.27)
    cono("cabeza", cab + [0, -c * 0.22, c * 0.55], hoc, c * max(0.52, ancho_hocico + 0.15), c * ancho_hocico)
    for sg in (1.0, -1.0):                                 # arco de las cejas y carrillos
        cono("cabeza", cab + [sg * c * 0.5, c * 0.42, c * 0.5], cab + [sg * c * 0.28, c * 0.30, c * 0.82], c * 0.22, c * 0.16)
        cono("cabeza", cab + [sg * c * 0.55, -c * 0.25, c * 0.2], cab + [sg * c * 0.2, -c * 0.3, c * 0.9], c * 0.34, c * 0.18)
    m0, m1 = esq["mandibula"]
    cono("mandibula", m0, m1, c * 0.30, c * 0.15)
    for b, ra, rb in (("cola_a", v * 0.36, v * 0.22), ("cola_b", v * 0.22, v * 0.10)):
        cono(b, *esq[b], ra, rb)
    for s in "LR":
        cono(f"brazo_{s}", *esq[f"brazo_{s}"], q * 2.1, q * 1.15)
        cono(f"antebrazo_{s}", *esq[f"antebrazo_{s}"], q * 1.12, q * 0.72)
        cono(f"mano_{s}", *esq[f"mano_{s}"], q * 0.70, q * 0.66)
        cono(f"muslo_{s}", *esq[f"muslo_{s}"], q * 2.7, q * 1.35)
        cono(f"pierna_{s}", *esq[f"pierna_{s}"], q * 1.35, q * 0.66)
        cono(f"pie_{s}", *esq[f"pie_{s}"], q * 0.68, q * 0.62)
        for nombre in (f"mano_{s}", f"pie_{s}"):
            punta = esq[nombre][1]
            if e.get("pezunas"):
                cono(nombre, punta + [0, q * 0.35, 0], punta + [0, -q * 0.35, q * 0.15], q * 0.72, q * 0.88)
            else:                                           # almohadilla y cuatro dedos
                for k in (-1.5, -0.5, 0.5, 1.5):
                    cono(nombre, punta + [k * q * 0.38, 0, 0], punta + [k * q * 0.5, -q * 0.2, q * (1.15 - 0.2 * abs(k))], q * 0.42, q * 0.30)
    return out


def _distancia(P: np.ndarray, vol: list, k: float) -> tuple:
    """Campo de distancias con unión suave -> (distancia por punto, peso por hueso (n, huesos))."""
    d = np.full(len(P), 1e6)                                # «lejísimos»: la primera unión lo reemplaza
    cerca = np.full((len(P), len(HUESOS)), np.inf)
    for a, b, ra, rb, hueso in vol:
        ba = b - a
        t = np.clip((P - a) @ ba / max(float(ba @ ba), 1e-9), 0, 1)
        di = np.linalg.norm(P - (a + t[:, None] * ba), axis=1) - (ra + (rb - ra) * t)
        i = HUESOS.index(hueso)
        cerca[:, i] = np.minimum(cerca[:, i], di)
        h = np.clip(0.5 + 0.5 * (d - di) / k, 0, 1)
        d = d + (di - d) * h - k * h * (1 - h)
    w = np.exp(-np.maximum(cerca - cerca.min(1, keepdims=True), 0) / (k * 0.6))
    w[~np.isfinite(cerca)] = 0
    return d, w / w.sum(1, keepdims=True)


def _surface_nets(vol: list, paso: float, k: float) -> tuple:
    """-> (V, F) de la superficie donde el campo vale cero."""
    lo = np.min([np.minimum(a - ra, b - rb) for a, b, ra, rb, _ in vol], 0) - 3 * paso
    hi = np.max([np.maximum(a + ra, b + rb) for a, b, ra, rb, _ in vol], 0) + 3 * paso
    n = np.ceil((hi - lo) / paso).astype(int) + 1
    ejes = [lo[i] + np.arange(n[i]) * paso for i in range(3)]
    G = np.stack(np.meshgrid(*ejes, indexing="ij"), -1).reshape(-1, 3)
    D = np.concatenate([_distancia(G[i:i + 200_000], vol, k)[0] for i in range(0, len(G), 200_000)]).reshape(n)
    dentro = D < 0
    celda = np.full(n - 1, -1)
    suma, cuenta = np.zeros((*(n - 1), 3)), np.zeros(n - 1)
    for eje in range(3):                                   # cada arista que cruza la superficie aporta su punto a las cuatro celdas que la tocan
        ini = [slice(None)] * 3
        fin = [slice(None)] * 3
        ini[eje], fin[eje] = slice(0, -1), slice(1, None)
        a, b = D[tuple(ini)], D[tuple(fin)]
        cruza = dentro[tuple(ini)] != dentro[tuple(fin)]
        idx = np.argwhere(cruza)
        t = a[cruza] / (a[cruza] - b[cruza])
        punto = lo + idx * paso
        punto[:, eje] += t * paso
        otros = [i for i in range(3) if i != eje]
        for du in (0, -1):
            for dv in (0, -1):
                c = idx.copy()
                c[:, otros[0]] += du
                c[:, otros[1]] += dv
                ok = ((c >= 0) & (c < n - 1)).all(1)
                np.add.at(suma, tuple(c[ok].T), punto[ok])
                np.add.at(cuenta, tuple(c[ok].T), 1)
    usadas = np.argwhere(cuenta > 0)
    celda[tuple(usadas.T)] = np.arange(len(usadas))
    V = suma[tuple(usadas.T)] / cuenta[tuple(usadas.T)][:, None]
    F = []
    for eje in range(3):
        ini = [slice(None)] * 3
        fin = [slice(None)] * 3
        ini[eje], fin[eje] = slice(0, -1), slice(1, None)
        idx = np.argwhere(dentro[tuple(ini)] != dentro[tuple(fin)])
        u, v = [(1, 2), (2, 0), (0, 1)][eje]
        idx = idx[(idx[:, u] > 0) & (idx[:, v] > 0) & (idx[:, u] < n[u] - 1) & (idx[:, v] < n[v] - 1)]
        cuatro = []
        for du, dv in ((-1, -1), (0, -1), (0, 0), (-1, 0)):
            c = idx.copy()
            c[:, u] += du
            c[:, v] += dv
            cuatro.append(celda[tuple(c.T)])
        q = np.stack(cuatro, 1)
        sale = dentro[tuple(idx.T)]                        # orientación: la normal mira hacia afuera
        q[~sale] = q[~sale][:, ::-1]
        F.append(np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]]))
    return V, np.concatenate(F)


def _normales(V, F):
    n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    N = np.zeros_like(V)
    for i in range(3):
        np.add.at(N, F[:, i], n)
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)


def _ruido(P: np.ndarray, escala: float, semilla: int) -> np.ndarray:
    """Ruido de valor en 3D, 0..1."""
    q = P / escala
    i = np.floor(q).astype(np.int64)
    f = q - i
    f = f * f * (3 - 2 * f)
    out = 0.0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                h = ((i[:, 0] + dx) * 73856093) ^ ((i[:, 1] + dy) * 19349663) ^ ((i[:, 2] + dz) * 83492791) ^ (semilla * 2654435761)
                v = ((h * 2246822519) & 0xFFFFFF) / float(0xFFFFFF)
                w = (f[:, 0] if dx else 1 - f[:, 0]) * (f[:, 1] if dy else 1 - f[:, 1]) * (f[:, 2] if dz else 1 - f[:, 2])
                out = out + v * w
    return out


def _colorear(e: dict, esq: dict, V, N, semilla: int) -> tuple:
    """Color por vértice (sRGB) y cuánto pelo tiene cada punto (0 en sarna y heridas)."""
    h = e["alzada"]
    col = np.tile(_rgb(e["pelo"]), (len(V), 1))
    arriba = np.clip((N[:, 1] - 0.25) * 1.6, 0, 1) * np.clip((V[:, 1] - h * 0.55) / (h * 0.3), 0, 1)
    abajo = np.clip((-N[:, 1] - 0.1) * 1.5, 0, 1) + np.clip((h * 0.35 - V[:, 1]) / (h * 0.25), 0, 1) * 0.6
    col += (_rgb(e["lomo"]) - col) * arriba[:, None]
    col += (_rgb(e["panza"]) - col) * np.clip(abajo, 0, 1)[:, None]
    if e.get("manchas_grandes"):
        col[_ruido(V, 0.28, semilla + 5) > 0.56] = _rgb(e["lomo"])
    col *= (0.82 + 0.36 * _ruido(V, 0.07, semilla + 1))[:, None]
    col *= (0.90 + 0.20 * _ruido(V, 0.018, semilla + 2))[:, None]
    pelo = np.ones(len(V))
    if e.get("sarna"):
        s = np.clip((_ruido(V, 0.09, semilla + 7) * 0.7 + _ruido(V, 0.03, semilla + 8) * 0.3 - (0.78 - 0.34 * e["sarna"])) * 9, 0, 1)
        piel = np.array([0.46, 0.33, 0.31]) * (0.8 + 0.4 * _ruido(V, 0.012, semilla + 9))[:, None]
        col += (piel - col) * s[:, None]
        pelo *= 1 - s
    if e.get("heridas"):
        r = _ruido(V, 0.11, semilla + 11) * 0.75 + _ruido(V, 0.035, semilla + 12) * 0.25
        borde = np.clip((r - (0.76 - 0.22 * e["heridas"])) * 12, 0, 1)
        carne = np.array([0.36, 0.04, 0.035]) * (0.5 + 1.0 * _ruido(V, 0.015, semilla + 13))[:, None]
        col += (carne - col) * borde[:, None]
        pelo *= 1 - borde
    if e.get("costillas"):
        cad, pec = esq["lomo"][0], esq["pecho"][0]
        zona = (V[:, 2] > cad[2]) & (V[:, 2] < pec[2]) & (np.abs(N[:, 0]) > 0.6)
        hueso = zona & (np.sin((V[:, 2] - cad[2]) * 95) > 0.55) & (_ruido(V, 0.12, semilla + 15) > 0.38)
        col[hueso] = np.array([0.66, 0.60, 0.47]) * 0.85
        col[zona & ~hueso & (np.sin((V[:, 2] - cad[2]) * 95) <= 0.55)] *= 0.45
        pelo[zona] *= 0.15
    # trufa, labios y ojeras
    hoc = esq["cabeza"][1]
    trufa = np.linalg.norm(V - hoc, axis=1) < e["cabeza"] * 0.30
    col[trufa] = (0.05, 0.035, 0.035)
    pelo[trufa] = 0
    return np.clip(col, 0, 1), pelo


def _mechas(e: dict, V, N, F, col, largo_por_vertice, W, semilla: int, cuantas: int) -> tuple:
    """Pelaje: cintas triangulares cortas que nacen en la piel y caen hacia atrás."""
    r = np.random.default_rng(semilla + 21)
    a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1)
    idx = r.choice(len(F), cuantas, p=area / area.sum())
    u, v = r.random(cuantas), r.random(cuantas)
    gira = u + v > 1
    u[gira], v[gira] = 1 - u[gira], 1 - v[gira]
    bar = np.stack([1 - u - v, u, v], 1)[..., None]
    tri = F[idx]
    base = (V[tri] * bar).sum(1)
    n = (N[tri] * bar).sum(1)
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    color = (col[tri] * bar).sum(1)
    peso = (W[tri] * bar).sum(1)
    largo = (largo_por_vertice[tri] * bar[..., 0]).sum(1) * e["largo_pelo"] * r.uniform(0.6, 1.5, cuantas)
    vivos = largo > 0.004
    base, n, color, peso, largo = base[vivos], n[vivos], color[vivos], peso[vivos], largo[vivos]
    m = len(base)
    cae = np.array([0.0, -0.45, -1.0]) + r.normal(0, 0.25, (m, 3))
    cae -= n * (cae * n).sum(1, keepdims=True)
    cae /= np.maximum(np.linalg.norm(cae, axis=1, keepdims=True), 1e-9)
    lado = np.cross(cae, n)
    ancho = (largo * 0.16)[:, None]
    punta = base + (cae * 0.92 + n * 0.40) * largo[:, None]
    P = np.stack([base - lado * ancho, base + lado * ancho, punta], 1).reshape(-1, 3)
    C = np.stack([color * 0.85, color * 0.85, np.clip(color * 1.35, 0, 1)], 1).reshape(-1, 3)
    NN = np.repeat(n, 3, axis=0)
    PW = np.repeat(peso, 3, axis=0)
    return P, np.arange(3 * m).reshape(-1, 3), NN, C, PW


def _cono_malla(a, b, ra, rb, lados=9, cortes=6, curva=(0, 0, 0)):
    """Tubo cerrado de a hasta b (cuernos, colmillos, tentáculos, orejas)."""
    a, b, curva = (np.asarray(x, float) for x in (a, b, curva))
    t = np.linspace(0, 1, cortes)[:, None]
    camino = a + (b - a) * t + curva * np.sin(np.pi * t)
    radios = ra + (rb - ra) * t[:, 0]
    tang = np.gradient(camino, axis=0)
    tang /= np.maximum(np.linalg.norm(tang, axis=1, keepdims=True), 1e-9)
    ref = np.array([0.0, 0.0, 1.0]) if abs(tang[0][2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    u = np.cross(tang, ref)
    u /= np.maximum(np.linalg.norm(u, axis=1, keepdims=True), 1e-9)
    v = np.cross(tang, u)
    ang = np.linspace(0, 2 * np.pi, lados, endpoint=False)
    V = (camino[:, None] + radios[:, None, None] * (np.cos(ang)[None, :, None] * u[:, None] + np.sin(ang)[None, :, None] * v[:, None])).reshape(-1, 3)
    F = []
    for i in range(cortes - 1):
        for j in range(lados):
            p, q = i * lados + j, i * lados + (j + 1) % lados
            F += [(p, q, p + lados), (q, q + lados, p + lados)]
    V = np.vstack([V, camino[0], camino[-1]])
    for j in range(lados):
        F += [(len(V) - 2, (j + 1) % lados, j), (len(V) - 1, (cortes - 1) * lados + j, (cortes - 1) * lados + (j + 1) % lados)]
    return V, np.asarray(F)


def _adornos(e: dict, esq: dict, semilla: int) -> list:
    """-> [(nombre, V, F, color sRGB, rugosidad, emisión, hueso)] de lo que no es carne ni pelo."""
    r = np.random.default_rng(semilla + 31)
    c = e["cabeza"]
    cab, hoc = esq["cabeza"]
    m0, m1 = esq["mandibula"]
    out = []

    def pieza(nombre, hueso, color, rugoso, trozos, emision=0.0):
        V, F, n = [], [], 0
        for v, f in trozos:
            V.append(v)
            F.append(f + n)
            n += len(v)
        out.append((nombre, np.concatenate(V), np.concatenate(F), color, rugoso, emision, hueso))

    ojos, parpados, orejas, dientes, dientes_bajos = [], [], [], [], []
    for sg in (1.0, -1.0):
        o = cab + np.array([sg * c * 0.46, c * 0.20, c * 0.82])
        ojos.append(_cono_malla(o + [0, 0, -c * 0.09], o + [sg * c * 0.02, 0, c * 0.07], c * 0.13, c * 0.07, 10, 4))
        parpados.append(_cono_malla(o + [-sg * c * 0.18, c * 0.12, 0], o + [sg * c * 0.14, c * 0.17, -c * 0.03], c * 0.07, c * 0.05, 7, 5, curva=(0, c * 0.05, c * 0.05)))
        base = cab + np.array([sg * c * 0.55, c * 0.68, -c * 0.05])
        punta = base + np.array([sg * 0.35, 0.93, -0.12]) * e["orejas"]
        v, f = _cono_malla(base, punta, e["orejas"] * 0.46, e["orejas"] * 0.05, 10, 6, curva=(0, 0, -e["orejas"] * 0.12))
        v[:, 2] = base[2] + (v[:, 2] - base[2]) * 0.4 + (v[:, 1] - base[1]) * -0.1     # la oreja es una lámina, no un cono
        orejas.append((v, f))
        for k in range(5):
            t = 0.35 + 0.15 * k
            p = cab + (hoc - cab) * t + [sg * c * (0.30 - 0.14 * t), -c * (0.42 - 0.08 * t), 0]
            largo = c * (0.30 if k == 3 else 0.14)
            dientes.append(_cono_malla(p, p + [0, -largo, 0], c * 0.045, 0.002, 6, 3))
            q = m0 + (m1 - m0) * t + [sg * c * (0.22 - 0.1 * t), c * 0.18, 0]
            dientes_bajos.append(_cono_malla(q, q + [0, largo * 0.8, 0], c * 0.04, 0.002, 6, 3))
    pieza("ojos", "cabeza", e["ojos"], 0.08, ojos, emision=1.6)
    pieza("parpados", "cabeza", e["lomo"], 0.9, parpados)
    pieza("orejas", "cabeza", e["pelo"], 0.9, orejas)
    pieza("dientes", "cabeza", "#cfc3a0", 0.35, dientes)
    pieza("dientes_bajos", "mandibula", "#c5b894", 0.35, dientes_bajos)
    pieza("lengua", "mandibula", "#7a2a2e", 0.25, [_cono_malla(m0 + [0, c * 0.14, c * 0.2], m0 + (m1 - m0) * 0.88 + [0, c * 0.14, 0], c * 0.16, c * 0.05, 8, 7)])
    if not e.get("pezunas"):
        unas = {}
        for s in "LR":
            for hueso in (f"mano_{s}", f"pie_{s}"):
                punta, q = esq[hueso][1], e["pata"]
                unas[hueso] = [_cono_malla(punta + [k * q * 0.5, -q * 0.15, q * (1.35 - 0.2 * abs(k))], punta + [k * q * 0.54, -q * 0.5, q * (1.75 - 0.2 * abs(k))], q * 0.13, 0.002, 6, 3)
                               for k in (-1.5, -0.5, 0.5, 1.5)]
                pieza(f"unas_{hueso}", hueso, "#1c1712", 0.35, unas[hueso])
    else:
        for s in "LR":
            for hueso in (f"mano_{s}", f"pie_{s}"):
                punta, q = esq[hueso][1], e["pata"]
                pieza(f"pezuna_{hueso}", hueso, "#1a1511", 0.4, [_cono_malla(punta + [0, q * 0.25, q * 0.1], punta + [0, -q * 0.55, q * 0.25], q * 0.78, q * 0.98, 12, 3)])
    if e.get("astas"):
        ramas = []
        for sg in (1.0, -1.0):
            b0 = cab + np.array([sg * c * 0.35, c * 0.75, 0])
            b1 = b0 + np.array([sg * 0.22, 0.34, -0.12])
            ramas.append(_cono_malla(b0, b1, 0.022, 0.013, 8, 8, curva=(sg * 0.06, 0, -0.05)))
            ramas.append(_cono_malla(b1, b1 + np.array([sg * 0.07, 0.24, 0.07]), 0.013, 0.002, 7, 6, curva=(0, 0, 0.04)))
            for t, d in ((0.35, (0.02, 0.17, 0.13)), (0.68, (0.15, 0.15, 0.02))):
                p = b0 + (b1 - b0) * t
                ramas.append(_cono_malla(p, p + np.array([sg * d[0], d[1], d[2]]), 0.012, 0.002, 7, 5))
        pieza("astas", "cabeza", "#8d7a5c", 0.65, ramas)
    if e.get("cuernos"):
        pieza("cuernos", "cabeza", "#b7a784", 0.45, [_cono_malla(cab + [sg * c * 0.55, c * 0.65, 0], cab + [sg * c * 1.55, c * 1.25, c * 0.25], c * 0.16, 0.004, 9, 8,
                                                             curva=(0, -c * 0.18, -c * 0.1)) for sg in (1.0, -1.0)])
    if e.get("colmillos"):
        pieza("colmillos", "mandibula", "#d8cda8", 0.35, [_cono_malla(m0 + (m1 - m0) * 0.7 + [sg * c * 0.18, 0, 0], m0 + (m1 - m0) * 0.7 + [sg * c * 0.48, c * 0.62, -c * 0.15],
                                                                  c * 0.085, 0.003, 8, 7, curva=(sg * c * 0.12, 0, c * 0.14)) for sg in (1.0, -1.0)])
    if e.get("tentaculos"):
        por_hueso: dict = {}
        for _ in range(e["tentaculos"]):
            hueso = ("lomo", "pecho", "cuello", "cadera")[int(r.integers(4))]
            a, b = esq[hueso]
            t = r.random()
            grosor = e["pecho"] * r.uniform(0.10, 0.17)
            base = a + (b - a) * t + np.array([r.uniform(-0.5, 0.5), 0.55, 0]) * e["pecho"]
            punta = base + np.array([r.uniform(-1.4, 1.4), r.uniform(0.6, 1.9), r.uniform(-1.1, 0.6)]) * e["pecho"]
            por_hueso.setdefault(hueso, []).append(_cono_malla(base, punta, grosor, grosor * 0.08, 9, 14, curva=tuple(r.normal(0, e["pecho"] * 0.45, 3))))
        for hueso, trozos in por_hueso.items():
            pieza(f"tentaculos_{hueso}", hueso, "#6e1f25", 0.22, trozos, emision=0.08)
    return out


def construir(especie: str, *, semilla: int = 7, detalle: float = 1.0) -> dict:
    """-> {"esqueleto", "partes": [(nombre, V, F, N, color, rugosidad, emisión, pesos, doble)]}."""
    if especie not in ESPECIES:
        raise KeyError(f"especie desconocida: {especie}")
    e = ESPECIES[especie]
    esq = esqueleto(e)
    vol = _volumenes(e, esq)
    paso = max(0.010, e["alzada"] / (58 * detalle))
    k = e["pata"] * 0.85
    V, F = _surface_nets(vol, paso, k)
    N = _normales(V, F)
    _, W = _distancia(V, vol, k)
    col, pelo = _colorear(e, esq, V, N, semilla)
    relieve = (_ruido(V, paso * 2.4, semilla + 3) - 0.5) * paso * 0.9 + (_ruido(V, paso * 7, semilla + 4) - 0.5) * paso * 1.6      # músculo y arruga
    V2 = V + N * relieve[:, None]
    partes = [("cuerpo", V2, F, _normales(V2, F), col, 0.86, 0.0, W, False)]
    cab = esq["cabeza"][0]
    largo = pelo * np.where(np.linalg.norm(V - cab, axis=1) < e["cabeza"] * 1.5, 0.45, 1.0) * np.where(V[:, 1] < e["alzada"] * 0.3, 0.4, 1.0)
    if e["largo_pelo"] > 0:
        P, Fm, Nm, Cm, Wm = _mechas(e, V2, N, F, col, largo, W, semilla, int(11000 * detalle))
        partes.append(("pelaje", P, Fm, Nm, Cm, 0.75, 0.0, Wm, True))
    for nombre, Va, Fa, color, rugoso, emision, hueso in _adornos(e, esq, semilla):
        w = np.zeros((len(Va), len(HUESOS)))
        w[:, HUESOS.index(hueso)] = 1
        c = np.clip(np.tile(_rgb(color), (len(Va), 1)) * (0.85 + 0.3 * _ruido(Va, 0.02, semilla + 41))[:, None], 0, 1)
        partes.append((nombre, Va, Fa, _normales(Va, Fa), c, rugoso, emision, w, nombre == "orejas"))
    return {"esqueleto": esq, "partes": partes, "especie": e}


# ---------------------------------------------------------------- animaciones (x negativa lleva la pata adelante)
def _pose(nombre: str, t: float, alzada: float) -> tuple:
    """t en [0,1] -> ({hueso: (x, y, z)}, desplazamiento de la cadera)."""
    s, c = np.sin(2 * np.pi * t), np.cos(2 * np.pi * t)
    g: dict = {}
    mueve = np.zeros(3)

    def pata(hueso, fase, paso, flex):
        a = 2 * np.pi * (t + fase)
        adelante, alza = np.sin(a), max(0.0, np.cos(a))
        if hueso == "brazo":
            return {"brazo": -paso * adelante, "antebrazo": -flex * alza * 0.5, "mano": flex * alza}
        return {"muslo": -paso * adelante, "pierna": flex * alza * 0.7, "pie": -flex * alza}

    if nombre == "reposo":
        g = {"pecho": (0.015 * s, 0, 0), "cuello": (0.04 * s, 0.10 * np.sin(2 * np.pi * t * 0.5), 0), "cola_a": (0, 0.12 * s, 0), "mandibula": (0.06 + 0.05 * s, 0, 0)}
        mueve[1] = 0.004 * s
    elif nombre in ("caminar", "trotar", "galopar"):
        paso, flex, sube = {"caminar": (0.34, 0.75, 0.010), "trotar": (0.52, 1.05, 0.028), "galopar": (0.80, 1.35, 0.070)}[nombre]
        # orden de apoyo: paso lateral al caminar, diagonales al trotar, manos y patas en pareja al galopar
        fases = {"caminar": {"brazo_L": 0.25, "brazo_R": 0.75, "muslo_L": 0.0, "muslo_R": 0.5}, "trotar": {"brazo_L": 0.0, "brazo_R": 0.5, "muslo_L": 0.5, "muslo_R": 0.0},
                 "galopar": {"brazo_L": 0.0, "brazo_R": 0.08, "muslo_L": 0.5, "muslo_R": 0.58}}[nombre]
        for lado in "LR":
            for raiz, tipo in (("brazo", "brazo"), ("muslo", "muslo")):
                for h, v in pata(tipo, fases[f"{raiz}_{lado}"], paso, flex).items():
                    g[f"{h}_{lado}"] = (v, 0, 0)
        galope = nombre == "galopar"
        g["lomo"] = ((0.16 if galope else 0.02) * c, 0.05 * s * (not galope), 0)
        g["pecho"] = (-(0.10 if galope else 0.0) * c, 0, 0)
        g["cuello"] = (0.22 * galope + 0.06 * np.sin(4 * np.pi * t), 0, 0)
        g["cola_a"] = (-0.5 * galope + 0.1 * s, 0.2 * s, 0)
        g["mandibula"] = (0.10 + 0.14 * galope, 0, 0)
        mueve[1] = sube * np.sin(4 * np.pi * t if not galope else 2 * np.pi * t)
    elif nombre == "atacar":
        carga = np.clip(t / 0.3, 0, 1) * (1 - np.clip((t - 0.3) / 0.15, 0, 1))
        salto = np.clip((t - 0.3) / 0.2, 0, 1) * (1 - np.clip((t - 0.65) / 0.35, 0, 1))
        muerde = np.clip((t - 0.45) / 0.12, 0, 1)
        g = {"cuello": (0.35 * carga - 0.45 * salto, 0, 0), "cabeza": (0.15 * carga - 0.25 * salto + 0.30 * muerde * salto, 0, 0),
             "mandibula": (0.75 * salto * (1 - muerde) + 0.05, 0, 0), "lomo": (0.18 * carga - 0.22 * salto, 0, 0)}
        for lado in "LR":
            g[f"brazo_{lado}"] = (0.35 * carga - 1.0 * salto, 0, 0)
            g[f"antebrazo_{lado}"] = (-0.5 * carga - 0.25 * salto, 0, 0)
            g[f"muslo_{lado}"] = (-0.45 * carga + 0.65 * salto, 0, 0)
            g[f"pierna_{lado}"] = (0.70 * carga - 0.2 * salto, 0, 0)
        mueve[:] = (0, (-0.12 * carga + 0.28 * salto) * alzada, 0.35 * salto * alzada)
    elif nombre == "herido":
        k = np.sin(np.pi * t)
        g = {"cuello": (-0.3 * k, 0.35 * k, 0), "pecho": (0, 0.2 * k, 0.12 * k), "mandibula": (0.5 * k, 0, 0), "cola_a": (0.5 * k, 0, 0)}
        mueve[:] = (0, -0.04 * k * alzada, -0.12 * k * alzada)
    elif nombre == "morir":
        k = np.clip(t / 0.75, 0, 1) ** 1.6
        g = {"cadera": (0, 0, 1.50 * k), "cuello": (0.45 * k, 0, 0.2 * k), "cabeza": (0.2 * k, 0, 0), "mandibula": (0.4 * k, 0, 0),
             "brazo_L": (-0.5 * k, 0, 0), "brazo_R": (0.25 * k, 0, -0.25 * k), "muslo_L": (0.45 * k, 0, 0), "muslo_R": (-0.3 * k, 0, -0.25 * k), "cola_a": (0.4 * k, 0, 0)}
        mueve[:] = (0, -alzada * 0.58 * k, 0)
    return g, mueve


def exportar(especie: str, ruta, *, semilla: int = 7, detalle: float = 1.0) -> dict:
    """Escribe el GLB de la criatura con sus animaciones. -> {"bytes", "triangulos", "huesos", "animaciones", "nombre", "largo_m", "alto_m"}."""
    m = construir(especie, semilla=semilla, detalle=detalle)
    esq, e = m["esqueleto"], m["especie"]
    juntas = {h: esq[h][0] for h in HUESOS}
    b = _Bin()
    materiales, prims, tris = [], [], 0
    for nombre, V, F, N, col, rugoso, emision, W, doble in m["partes"]:
        orden = np.argsort(-W, axis=1)[:, :4]
        pw = np.take_along_axis(W, orden, 1)
        pw = (pw / pw.sum(1, keepdims=True)).astype(np.float32)
        orden = np.where(pw > 0, orden, 0)
        mat = {"name": nombre, "doubleSided": bool(doble), "pbrMetallicRoughness": {"baseColorFactor": [1, 1, 1, 1], "metallicFactor": 0.0, "roughnessFactor": rugoso}}
        if emision:
            mat["emissiveFactor"] = [float(min(1.0, x * emision)) for x in _lineal(col.mean(0))]
        materiales.append(mat)
        prims.append({"attributes": {"POSITION": b.accessor(V.astype(np.float32), "VEC3", 34962, minmax=True), "NORMAL": b.accessor(N.astype(np.float32), "VEC3", 34962),
                                     "COLOR_0": b.accessor(_lineal(col).astype(np.float32), "VEC3", 34962),
                                     "JOINTS_0": b.accessor(orden.astype(np.uint16), "VEC4", 34962), "WEIGHTS_0": b.accessor(pw, "VEC4", 34962)},
                      "indices": b.accessor(F.astype(np.uint32).reshape(-1), "SCALAR", 34963), "material": len(materiales) - 1})
        tris += len(F)
    nodos = [{"name": e["nombre"], "mesh": 0, "skin": 0}]
    idx = {h: i + 1 for i, h in enumerate(HUESOS)}
    for h in HUESOS:
        base = juntas[PADRE[h]] if h in PADRE else np.zeros(3)
        nodo = {"name": h, "translation": [float(v) for v in juntas[h] - base]}
        hijos = [idx[x] for x in HUESOS if PADRE.get(x) == h]
        if hijos:
            nodo["children"] = hijos
        nodos.append(nodo)
    inversas = np.tile(np.eye(4, dtype=np.float32), (len(HUESOS), 1, 1))
    for i, h in enumerate(HUESOS):
        inversas[i, 3, :3] = -juntas[h]
    piel = {"joints": [idx[h] for h in HUESOS], "skeleton": idx["cadera"], "inverseBindMatrices": b.accessor(inversas, "MAT4")}
    animaciones = []
    for nombre, (dura, n) in ANIMACIONES.items():
        t_acc = b.accessor(np.linspace(0, dura, n + 1, dtype=np.float32), "SCALAR", minmax=True)
        ciclo = nombre in ("reposo", "caminar", "trotar", "galopar")
        cuadros = [_pose(nombre, (i / n) % 1.0 if ciclo else i / n, e["alzada"]) for i in range(n + 1)]
        canales, muestras = [], []
        for h in HUESOS:
            q = np.array([_quat(A.rotacion(g.get(h, (0.0, 0.0, 0.0)))) for g, _ in cuadros], np.float32)
            muestras.append({"input": t_acc, "output": b.accessor(q, "VEC4"), "interpolation": "LINEAR"})
            canales.append({"sampler": len(muestras) - 1, "target": {"node": idx[h], "path": "rotation"}})
        y = np.array([juntas["cadera"] + d for _, d in cuadros], np.float32)
        muestras.append({"input": t_acc, "output": b.accessor(y, "VEC3"), "interpolation": "LINEAR"})
        canales.append({"sampler": len(muestras) - 1, "target": {"node": idx["cadera"], "path": "translation"}})
        animaciones.append({"name": nombre, "channels": canales, "samplers": muestras})
    while len(b.data) % 4:
        b.data.append(0)
    doc = {"asset": {"version": "2.0", "generator": "Kernel"}, "scene": 0, "scenes": [{"nodes": [0, idx["cadera"]]}], "nodes": nodos, "skins": [piel],
           "meshes": [{"name": "criatura", "primitives": prims}], "materials": materiales, "accessors": b.accessors, "bufferViews": b.views,
           "buffers": [{"byteLength": len(b.data)}], "animations": animaciones}
    js = json.dumps(doc, separators=(",", ":")).encode("utf-8")
    js += b" " * (-len(js) % 4)
    total = 28 + len(js) + len(b.data)
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_bytes(struct.pack("<4sII", b"glTF", 2, total) + struct.pack("<I4s", len(js), b"JSON") + js + struct.pack("<I4s", len(b.data), b"BIN\x00") + bytes(b.data))
    V = m["partes"][0][1]
    return {"bytes": total, "triangulos": tris, "huesos": len(HUESOS), "animaciones": list(ANIMACIONES), "nombre": e["nombre"],
            "largo_m": round(float(np.ptp(V[:, 2])), 3), "alto_m": round(float(V[:, 1].max()), 3), "piso_m": round(float(V[:, 1].min()), 3)}


__all__ = ["ANIMACIONES", "ESPECIES", "HUESOS", "construir", "esqueleto", "exportar"]
