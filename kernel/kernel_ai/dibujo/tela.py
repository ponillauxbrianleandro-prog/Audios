"""La tela de verdad: una malla con largo propio, peso, resistencia a doblarse y roce, que cae sobre el cuerpo y las prendas de abajo hasta que se acomoda.

Dinámica por posiciones (XPBD) en NumPy: corre igual en la PC y en el teléfono. El molde se mide con el cuerpo en reposo; al doblar un brazo sobra tela del lado de adentro
y ahí aparecen los pliegues solos, como en una prenda real. El resultado se guarda: la misma prenda sobre el mismo cuerpo no se vuelve a calcular."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix, csr_matrix, identity
from scipy.sparse import vstack as apilar
from scipy.spatial import cKDTree

from ..academia.tresde.raster import normales_de_vertice

# cómo se comporta cada material: cuánto cuesta doblarlo, cuánto cede, cuánto pesa, roce y grosor (dm)
TELAS = {"punto": {"dobla": 0.015, "cede": 0.10, "peso": 0.9, "roce": 0.55, "grosor": 0.018}, "algodón": {"dobla": 0.03, "cede": 0.02, "peso": 0.9, "roce": 0.5, "grosor": 0.014},
         "lino": {"dobla": 0.05, "cede": 0.01, "peso": 0.9, "roce": 0.5, "grosor": 0.015}, "sarga": {"dobla": 0.07, "cede": 0.01, "peso": 1.0, "roce": 0.55, "grosor": 0.022},
         "denim": {"dobla": 0.10, "cede": 0.005, "peso": 1.0, "roce": 0.6, "grosor": 0.026}, "lona": {"dobla": 0.13, "cede": 0.005, "peso": 1.1, "roce": 0.6, "grosor": 0.030},
         "lana": {"dobla": 0.09, "cede": 0.05, "peso": 1.1, "roce": 0.6, "grosor": 0.045}, "cuero": {"dobla": 0.26, "cede": 0.0, "peso": 1.2, "roce": 0.6, "grosor": 0.035},
         "seda": {"dobla": 0.008, "cede": 0.01, "peso": 0.8, "roce": 0.25, "grosor": 0.008}, "gasa": {"dobla": 0.012, "cede": 0.03, "peso": 0.5, "roce": 0.6, "grosor": 0.012}}


# ------------------------------------------------------------------ cortar y afinar la malla (como matrices: sirven para el reposo y para la pose)
def cortar(F: np.ndarray, s: np.ndarray, n: int) -> tuple:
    """La parte de la malla donde `s` > 0, cortando los triángulos justo por el borde -> (F nueva, W) con V_nueva = W @ V."""
    s = np.asarray(s, float)
    d = s[F] > 0
    enteras = F[d.all(1)]
    parcial = F[d.any(1) & ~d.all(1)]
    nuevos: dict = {}
    filas = []
    out = []

    def corte(i, j):
        k = (i, j) if i < j else (j, i)
        if k not in nuevos:
            nuevos[k] = n + len(filas)
            filas.append((k[0], k[1], s[k[0]] / (s[k[0]] - s[k[1]])))
        return nuevos[k]

    for f in parcial.tolist():
        pol = []
        for a in range(3):
            i, j = f[a], f[(a + 1) % 3]
            if s[i] > 0:
                pol.append(i)
            if (s[i] > 0) != (s[j] > 0):
                pol.append(corte(i, j))
        out += [[pol[0], pol[b], pol[b + 1]] for b in range(1, len(pol) - 1)]
    F2 = np.concatenate([enteras, np.array(out, int).reshape(-1, 3)])
    W = identity(n, format="csr")
    if filas:
        q = np.array(filas)
        k = np.arange(len(q))
        W = apilar([W, csr_matrix((np.r_[1 - q[:, 2], q[:, 2]], (np.r_[k, k], np.r_[q[:, 0], q[:, 1]].astype(int))), shape=(len(q), n))]).tocsr()
    if not len(F2):
        return F2, W[:0]
    usados, F2 = np.unique(F2, return_inverse=True)
    return F2.reshape(-1, 3), W[usados]


def aristas(F: np.ndarray) -> np.ndarray:
    return np.unique(np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1), axis=0)


def partir(F: np.ndarray, n: int) -> tuple:
    """Cada triángulo en cuatro -> (F nueva, W)."""
    E = aristas(F)
    clave = E[:, 0].astype(np.int64) * n + E[:, 1]

    def medio(a, b):
        q = np.sort(np.stack([F[:, a], F[:, b]], 1), axis=1)
        return n + np.searchsorted(clave, q[:, 0].astype(np.int64) * n + q[:, 1])

    ab, bc, ca = medio(0, 1), medio(1, 2), medio(2, 0)
    a, b, c = F.T
    F2 = np.concatenate([np.stack(t, 1) for t in ((a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca))])
    k = np.arange(len(E))
    W = apilar([identity(n, format="csr"), csr_matrix((np.full(2 * len(E), 0.5), (np.r_[k, k], np.r_[E[:, 0], E[:, 1]])), shape=(len(E), n))]).tocsr()
    return F2, W


def orillas(F: np.ndarray) -> list:
    """Los bordes abiertos, como listas ordenadas de vértices (cerradas si vuelven al principio)."""
    E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    n = int(F.max()) + 1
    clave = E[:, 0].astype(np.int64) * n + E[:, 1]
    libres = E[~np.isin(clave, E[:, 1].astype(np.int64) * n + E[:, 0])]
    sig = {}
    for a, b in libres.tolist():
        sig.setdefault(a, []).append(b)
    out = []
    while sig:
        a = next(iter(sig))
        camino = [a]
        while camino[-1] in sig:
            u = camino[-1]
            v = sig[u].pop()
            if not sig[u]:
                del sig[u]
            camino.append(v)
        out.append(np.array(camino))
    return out


def _vecinas(F: np.ndarray, n: int):
    E = aristas(F)
    A = coo_matrix((np.ones(2 * len(E)), (np.r_[E[:, 0], E[:, 1]], np.r_[E[:, 1], E[:, 0]])), shape=(n, n)).tocsr()
    grado = np.maximum(np.asarray(A.sum(1)).ravel(), 1)
    return csr_matrix((1 / grado, (np.arange(n), np.arange(n))), shape=(n, n)) @ A


def alisar(V: np.ndarray, F: np.ndarray, vueltas: int, peso=1.0, solo_afuera: np.ndarray | None = None) -> np.ndarray:
    """Alisa la malla; con `solo_afuera` (normales) salta los huecos en vez de hundirse en ellos."""
    L = _vecinas(F, len(V))
    usados = np.zeros(len(V), bool)
    usados[np.unique(F)] = True
    peso = np.broadcast_to(np.asarray(peso, float), (len(V),))[:, None] * usados[:, None]
    for _ in range(vueltas):
        d = L @ V - V
        if solo_afuera is not None:
            d = solo_afuera * np.maximum((d * solo_afuera).sum(1), 0)[:, None]
        V = V + d * peso
    return V


# ------------------------------------------------------------------ simulación
def _colores(E: np.ndarray, n: int) -> list:
    """Reparte las uniones en tandas que no comparten vértices: cada tanda se resuelve de una sola vez."""
    usado = [0] * n
    tanda = np.zeros(len(E), np.int32)
    for k, (a, b) in enumerate(E.tolist()):
        m = usado[a] | usado[b]
        c = (~m & (m + 1)).bit_length() - 1
        tanda[k] = c
        usado[a] |= 1 << c
        usado[b] |= 1 << c
    return [np.flatnonzero(tanda == c) for c in range(int(tanda.max()) + 1)] if len(E) else []


def _dobleces(F: np.ndarray, n: int) -> np.ndarray:
    """Por cada arista compartida, los dos vértices enfrentados: acercarlos es doblar la tela."""
    E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    op = np.concatenate([F[:, 2], F[:, 0], F[:, 1]])
    s = np.sort(E, 1)
    clave = s[:, 0].astype(np.int64) * n + s[:, 1]
    o = np.argsort(clave, kind="stable")
    clave, op = clave[o], op[o]
    par = np.flatnonzero(clave[1:] == clave[:-1])
    return np.stack([op[par], op[par + 1]], 1)


class Estorbo:
    """Lo que la tela no atraviesa: puntos con su normal (cuerpo y prendas ya puestas)."""

    def __init__(self, mallas: list, grosor: list | None = None):
        P, N, G = [], [], []
        for k, (V, F) in enumerate(mallas):
            n = normales_de_vertice(V, F)
            us = np.unique(F)
            c = V[F].mean(1)
            nc = n[F].mean(1)
            nc /= np.maximum(np.linalg.norm(nc, axis=1, keepdims=True), 1e-9)
            P += [V[us], c]
            N += [n[us], nc]
            G += [np.full(len(us) + len(c), 0.0 if grosor is None else grosor[k])]
        self.P, self.N, self.G = np.concatenate(P), np.concatenate(N), np.concatenate(G)
        self.arbol = cKDTree(self.P)

    def cerca(self, p):
        return self.arbol.query(p, workers=-1)[1]


def _hilos() -> int:
    return -1


def asentar(V: np.ndarray, F: np.ndarray, reposo: np.ndarray, estorbo: Estorbo, *, tela: str = "algodón", fijos: np.ndarray | None = None, pasos: int = 140, aire: np.ndarray | float = 0.0,
            ceñir: list | None = None, gravedad: float = 1.0, vueltas: int = 4) -> np.ndarray:
    """Deja caer la tela hasta que se acomoda.

    `reposo`: posiciones del molde (de ahí salen los largos). `fijos`: 0..1 por vértice, cuánto está cosido a su lugar. `aire`: separación mínima del cuerpo además del grosor.
    `ceñir`: [(máscara, separación)] donde un cinturón o un puño aprietan contra lo de abajo."""
    m = TELAS[tela]
    nivel = os.environ.get("KERNEL_TELA", "")
    if nivel == "rapida":
        pasos, vueltas = max(6, pasos // 14), 2
    n = len(V)
    E = aristas(F)
    D = _dobleces(F, n)
    L0 = np.linalg.norm(reposo[E[:, 0]] - reposo[E[:, 1]], axis=1)
    B0 = np.linalg.norm(reposo[D[:, 0]] - reposo[D[:, 1]], axis=1)
    libre = np.ones(n) if fijos is None else 1.0 - np.clip(fijos, 0, 1)
    clave = hashlib.sha256()
    for q in (np.round(V, 3), F, np.round(L0, 3), np.round(estorbo.P[::7], 2), np.round(libre, 2), np.round(np.asarray(aire, float), 3)):
        clave.update(np.ascontiguousarray(q).tobytes())
    clave.update(repr((tela, m, pasos, vueltas, gravedad, [(int(np.asarray(a).sum()), b) for a, b in (ceñir or [])])).encode())
    guardado = _carpeta() / (clave.hexdigest()[:24] + ".npy")
    if guardado.is_file():
        try:
            return np.load(guardado, allow_pickle=False).astype(np.float64)
        except (OSError, ValueError):
            guardado.unlink(missing_ok=True)
    tandas = [(E[t], L0[t][:, None], True) for t in _colores(E, n)] + [(D[t], B0[t][:, None], False) for t in _colores(D, n)]
    datos = []
    for par, largo, estira in tandas:
        a, b = par[:, 0], par[:, 1]
        wa, wb = libre[a][:, None], libre[b][:, None]
        datos.append((a, b, largo, wa / np.maximum(wa + wb, 1e-6), wb / np.maximum(wa + wb, 1e-6), estira))
    grosor = m["grosor"] + np.broadcast_to(np.asarray(aire, float), (n,))
    dt = 1 / 30
    g = np.array([0.0, -98.0 * 0.32 * m["peso"] * gravedad * dt * dt, 0.0])
    x = V.astype(np.float64).copy()
    vel = np.zeros_like(x)
    ancla = x.copy()
    lib = libre[:, None]
    kd = m["dobla"] ** 0.5
    for paso in range(pasos):
        frena = 0.94 if paso < pasos * 0.7 else 0.80
        p = x + (vel * frena + g) * lib
        for _ in range(vueltas):
            for a, b, largo, ka, kb, estira in datos:
                d = p[b] - p[a]
                l_ = np.sqrt((d * d).sum(1, keepdims=True)) + 1e-9
                c = (l_ - largo) / l_
                if estira:
                    c = np.where(c > 0, np.maximum(c - m["cede"] * 0.5, 0) * 1.0, c * 0.55)      # casi no cede al estirarla; al comprimirla, se arruga
                else:
                    c = np.where(c < 0, c * kd, c * kd * 0.35)
                d *= c
                p[a] += d * ka
                p[b] -= d * kb
        if paso % 2 == 0 or paso > pasos - 4:
            j = estorbo.cerca(p)
        Pj, Nj = estorbo.P[j], estorbo.N[j]
        sep = ((p - Pj) * Nj).sum(1) - grosor - estorbo.G[j]
        for mascara, cuanto in ceñir or ():
            sobra = np.where(mascara, np.maximum(sep - cuanto, 0), 0)
            p -= Nj * (sobra * 0.35 * libre)[:, None]
        toca = sep < 0
        p[toca] -= (Nj * sep[:, None])[toca]
        mov = p - x                                                            # roce: lo que apoya se desliza menos
        tang = mov - Nj * (mov * Nj).sum(1, keepdims=True)
        p -= tang * (m["roce"] * (sep < 0.01))[:, None] * lib
        p = ancla + (p - ancla) * np.where(lib > 0, np.minimum(lib * 1.0 + (lib > 0.02), 1.0), 0.0)
        vel = np.clip(p - x, -0.16, 0.16)
        x = p
    if fijos is not None:
        x = np.where(lib <= 0.0, ancla, x)
    guardado.parent.mkdir(parents=True, exist_ok=True)
    try:
        np.save(guardado, x.astype(np.float32))
    except OSError:                                                            # disco lleno: la prenda igual sale, solo que la próxima se recalcula
        guardado.unlink(missing_ok=True)
    return x


def _carpeta() -> Path:
    return Path(os.environ.get("KERNEL_HOME") or Path.home() / ".kernel") / "cache" / "tela"


__all__ = ["Estorbo", "TELAS", "alisar", "aristas", "asentar", "cortar", "orillas", "partir"]
