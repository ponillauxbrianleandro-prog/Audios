"""Flora del Pérmico tardío generada por código: cada hoja, tallo y frondas son PRIMITIVAS 3D (hojas con perfil, cápsulas cónicas, triángulos)
que se proyectan con la cámara real en cada cuadro. Nada de sprites ni bandas horneadas.

Primitivas (una fila de 28 floats por primitiva; col 0 = tipo):
  0 hoja  : B(1-3) D(4-6) S(7-9) C(10-12) perfil(13) flex_base(14) flex_punta(15) fase(16) K(17) rgb_base(18-20) rgb_punta(21-23) sesgo(24) nervio(25)
  1 tallo : p0(1-3) r0(4) p1(5-7) r1(8) flex0(9) flex1(10) fase(11) rgb(12-14) rgb_punta(15-17) estilo(18)
  2 tri   : v0(1-3) v1(4-6) v2(7-9) rgb(10-12)
Cada variante (especie × variante × nivel de detalle) se guarda en 4 ÓRDENES de pintor (uno por sector de mirada, 90° c/u) para que las partes
de atrás se pinten antes sin ordenar en cada cuadro.
"""
import numpy as np
from numba import njit

from . import raster as R

NP = 28
LODS = (1.0, 0.5, 0.2, 0.07)          # detalle por nivel (número de pinnas/hojas ∝)
ESPECIES = ["horsetail", "calamites", "fern", "seedfern", "treefern", "tree", "conifer", "cordaites", "ginkgo", "lycopsid", "shrub",
            "mossmat", "hongo", "rock", "outcrop", "rock_moss", "stump", "log"]
ALTURA = dict(horsetail=1.0, calamites=4.5, fern=0.9, seedfern=1.1, treefern=2.6, tree=6.5, conifer=9.0, cordaites=6.0, ginkgo=4.0, lycopsid=1.6,
              shrub=1.2, mossmat=0.12, hongo=0.18, rock=0.5, outcrop=1.6, rock_moss=0.6, stump=0.9, log=0.5)
# radio (m, a escala 1) dentro del cual una planta puede tapar la vista a ras de suelo: tronco/follaje bajo (las copas altas no cuentan)
ALCANCE = dict(horsetail=0.30, calamites=0.20, fern=0.55, seedfern=0.60, treefern=0.90, tree=0.22, conifer=0.22, cordaites=0.14, ginkgo=0.20, lycopsid=0.35,
               shrub=0.60, mossmat=0.0, hongo=0.10, rock=0.35, outcrop=0.80, rock_moss=0.40, stump=0.30, log=0.50)
NVAR = 8


# ------------------------------------------------------------------------------------------------ constructor
class _B:
    def __init__(self):
        self.rows = []

    def hoja(self, B, D, S, C, prof, fb, tf, ph, K, cb, ct, bias=1.0, rib=0, tw=0.0):
        r = np.zeros(NP, np.float32)
        r[0] = 0
        r[1:4], r[4:7], r[7:10], r[10:13] = B, D, S, C
        r[13], r[14], r[15], r[16], r[17] = prof, fb, tf, ph, K
        r[18:21], r[21:24], r[24], r[25], r[26] = cb, ct, bias, rib, tw
        self.rows.append(r)

    def tallo(self, p0, r0, p1, r1, f0, f1, ph, rgb, rgb2=None, estilo=0):
        r = np.zeros(NP, np.float32)
        r[0] = 1
        r[1:4], r[4], r[5:8], r[8], r[9], r[10], r[11] = p0, r0, p1, r1, f0, f1, ph
        r[12:15] = rgb
        r[15:18] = rgb if rgb2 is None else rgb2
        r[18] = estilo
        self.rows.append(r)

    def tri(self, a, b, c, rgb, vcols=None):
        """Triángulo de malla. `vcols` = 3 colores (uno por vértice) → sombreado Gouraud; sin él, color plano."""
        r = np.zeros(NP, np.float32)
        r[0] = 2
        r[1:4], r[4:7], r[7:10], r[10:13] = a, b, c, rgb
        if vcols is not None:
            r[13:22] = np.asarray(vcols, np.float32).reshape(9)
            r[22] = 1.0
        self.rows.append(r)

    def cerrar(self):
        """→ 4 matrices (sector 0..3) con el orden de pintor de atrás hacia adelante vista desde ese sector."""
        A = np.array(self.rows, np.float32) if self.rows else np.zeros((0, NP), np.float32)
        out = []
        base = A[:, 1:4].copy() if len(A) else np.zeros((0, 3), np.float32)
        if len(A):
            fin = np.where(A[:, 0:1] == 0, A[:, 1:4] + A[:, 4:7] * 0.5, np.where(A[:, 0:1] == 1, 0.5 * (A[:, 1:4] + A[:, 5:8]), (A[:, 1:4] + A[:, 4:7] + A[:, 7:10]) / 3))
            base = fin
        for s in range(4):
            ang = (s + 0.5) / 4 * 2 * np.pi - np.pi          # dirección DESDE la planta HACIA la cámara (marco local)
            d = np.array([np.cos(ang), 0, np.sin(ang)], np.float32)
            if len(A):
                prof = base @ d                                # más grande = más cerca de la cámara
                alt = base[:, 1]
                orden = np.lexsort((alt * 0.0, prof))           # lejos → cerca
                # el tronco/ramas (tipo 1 de radio grande) primero dentro de su profundidad
                out.append(A[orden])
            else:
                out.append(A)
        return out


def _rot(v, a):
    c, s = np.cos(a), np.sin(a)
    return np.array([v[0] * c - v[2] * s, v[1], v[0] * s + v[2] * c], np.float32)


def _u(rng, lo, hi):
    return float(rng.uniform(lo, hi))


def _verde(rng, base, jit=0.06):
    b = np.array(base, np.float32)
    return np.clip(b * (1 + rng.normal(0, jit, 3)), 0, 1).astype(np.float32)


BARK = np.array([0.30, 0.20, 0.13], np.float32)
BARK2 = np.array([0.42, 0.30, 0.19], np.float32)
V1, V2 = np.array([0.16, 0.34, 0.12], np.float32), np.array([0.46, 0.64, 0.18], np.float32)      # verde sombra → verde luz
OL1, OL2 = np.array([0.20, 0.30, 0.10], np.float32), np.array([0.58, 0.60, 0.20], np.float32)   # oliva → amarillento
TL1, TL2 = np.array([0.10, 0.30, 0.22], np.float32), np.array([0.34, 0.62, 0.34], np.float32)   # verde azulado


# ------------------------------------------------------------------------------------------------ especies
def _arco(base, az, elev, largo, caida, n):
    """Puntos de un arco: sube con ángulo elev (rad) y cae por gravedad."""
    h = np.array([np.cos(az), 0, np.sin(az)], np.float32)
    pts = []
    for i in range(n + 1):
        u = i / n
        p = base + h * (largo * u * np.cos(elev)) + np.array([0, 1, 0], np.float32) * (largo * u * np.sin(elev) - caida * largo * u * u)
        pts.append(p.astype(np.float32))
    return pts


def _fern(rng, d, nf=None, L=None, ancho=1.0, ptipo=4, pad=(26, 36), col=(V1, V2), tallo=0.0, base=None, elevr=(0.35, 1.1), copa=False):
    b = _B()
    nf = nf or int(rng.integers(8, 13))
    L = L or _u(rng, 0.75, 1.15)
    o = np.zeros(3, np.float32) if base is None else base
    npar0 = int(rng.integers(*pad))
    npar = max(3 if d > 0.1 else 2, int(round(npar0 * d * (1.7 if d >= 0.99 else 1.0))))   # primer plano: más pínulas, más finas
    fino = 0.72 if d >= 0.99 else 1.0
    kk = 4 if d >= 0.99 else (2 if d > 0.4 else 1)
    for i in range(nf):
        az = 2 * np.pi * i / nf + rng.normal(0, 0.25)
        el = _u(rng, *elevr)
        l = L * _u(rng, 0.75, 1.1)
        pts = _arco(o + np.array([0, 0.02 + tallo * 0.0, 0], np.float32), az, el, l, _u(rng, 0.25, 0.55), 5)
        ph = _u(rng, 0, 6.28)
        for k in range(5):
            b.tallo(pts[k], 0.011 * (1 - k / 6) * L, pts[k + 1], 0.011 * (1 - (k + 1) / 6) * L, 0.12 + 0.18 * k / 5, 0.12 + 0.18 * (k + 1) / 5, ph,
                    (0.22, 0.30, 0.12), (0.26, 0.38, 0.14), 1)
        hdir = np.array([np.cos(az), 0, np.sin(az)], np.float32)
        side = np.array([-np.sin(az), 0, np.cos(az)], np.float32)
        for j in range(npar):
            u = 0.10 + 0.88 * (j + 0.5) / npar
            pos = _interp(pts, u)
            tang = _interp(pts, min(1.0, u + 0.04)) - pos
            tang = tang / (np.linalg.norm(tang) + 1e-6)
            lp = l * 0.24 * np.sin(np.pi * (0.10 + 0.90 * (1 - u) ** 0.8)) * (0.55 + 0.45 * (1 - u)) * ancho + 0.025 * L
            wp = lp * (0.36 if ptipo == 4 else 0.28) * fino
            for sgn in (-1, 1):
                dirp = side * sgn * 0.88 + tang * 0.48 + np.array([0, 0.10, 0], np.float32)
                dirp = dirp / np.linalg.norm(dirp)
                S = np.cross(dirp, np.array([0, 1, 0], np.float32))
                S = S / (np.linalg.norm(S) + 1e-6) * wp / max(d ** 0.4, 0.25)
                Cc = np.array([0, -0.22 * lp, 0], np.float32) + tang * 0.05 * lp
                cb = _verde(rng, col[0]); ct = _verde(rng, col[1])
                b.hoja(pos, dirp * lp, S, Cc, ptipo, 0.14 + 0.3 * u, 0.22 + 0.25 * u, ph + 0.3 * j, kk, cb, ct, 0.7 + 0.35 * u, 0)
    return b


def _interp(pts, u):
    n = len(pts) - 1
    x = min(max(u, 0), 0.9999) * n
    i = int(x)
    f = x - i
    return pts[i] * (1 - f) + pts[i + 1] * f


def _horsetail(rng, d, alto=(0.45, 1.25), n=None):
    b = _B()
    n = n or max(2, int(round(int(rng.integers(6, 14)) * (0.35 + 0.65 * d))))
    for i in range(n):
        ang = _u(rng, 0, 6.28)
        rad = _u(rng, 0, 0.16) * (0.4 + 0.6 * rng.random())
        o = np.array([np.cos(ang) * rad, 0, np.sin(ang) * rad], np.float32)
        H = _u(rng, *alto) * (0.55 if rng.random() < 0.25 else 1.0)
        lean = np.array([rng.normal(0, 0.05), 0, rng.normal(0, 0.05)], np.float32)
        nn = int(rng.integers(5, 9))
        ph = _u(rng, 0, 6.28)
        prev = o
        for k in range(1, nn + 1):
            u = k / nn
            p = o + lean * (u * u * H) + np.array([0, H * u, 0], np.float32)
            r0, r1 = 0.0065 * (1 - 0.7 * (k - 1) / nn), 0.0065 * (1 - 0.7 * k / nn)
            b.tallo(prev, r0, p, r1 * 0.86, 0.05 + 0.5 * (k - 1) / nn, 0.05 + 0.5 * u, ph, (0.34, 0.46, 0.18), (0.40, 0.55, 0.20), 0)
            b.tallo(p - np.array([0, 0.012, 0], np.float32), r1 * 1.25, p + np.array([0, 0.008, 0], np.float32), r1 * 1.1, 0.05 + 0.5 * u, 0.05 + 0.5 * u, ph,
                    (0.18, 0.26, 0.10), None, 0)
            if k >= 2:
                nw = max(4, int(round(12 * (0.3 + 0.7 * d))))
                lw = H * 0.17 * (1.0 - 0.55 * u) * _u(rng, 0.8, 1.15)
                for w in range(nw):
                    a = 2 * np.pi * (w + rng.random() * 0.5) / nw
                    dirv = np.array([np.cos(a) * 0.9, 0.55 - 0.5 * u, np.sin(a) * 0.9], np.float32)
                    dirv = dirv / np.linalg.norm(dirv)
                    tip = p + dirv * lw + np.array([0, -0.22 * lw, 0], np.float32)
                    b.tallo(p, 0.0034 / max(d ** 0.25, 0.4), tip, 0.0012, 0.2 + 0.5 * u, 0.5 + 0.4 * u, ph + w, _verde(rng, (0.28, 0.44, 0.14)), _verde(rng, (0.56, 0.70, 0.26)), 0)
            prev = p
        if rng.random() < 0.3:                     # estróbilo
            b.tallo(prev, 0.011, prev + np.array([0, 0.045, 0], np.float32), 0.009, 0.5, 0.55, ph, (0.46, 0.34, 0.14), (0.60, 0.46, 0.18), 0)
    return b


def _calamites(rng, d):
    b = _B()
    for i in range(int(rng.integers(1, 3))):
        o = np.array([rng.normal(0, 0.3), 0, rng.normal(0, 0.3)], np.float32)
        H = _u(rng, 3.2, 5.0)
        lean = np.array([rng.normal(0, 0.25), 0, rng.normal(0, 0.25)], np.float32)
        nn = int(10 * (0.5 + 0.5 * d)) + 3
        ph = _u(rng, 0, 6.28)
        prev = o
        for k in range(1, nn + 1):
            u = k / nn
            p = o + lean * u * u * H * 0.35 + np.array([0, H * u, 0], np.float32)
            b.tallo(prev, 0.032 * (1 - 0.6 * (k - 1) / nn), p, 0.032 * (1 - 0.6 * u), 0.04 + 0.35 * (k - 1) / nn, 0.04 + 0.35 * u, ph, (0.30, 0.34, 0.16), (0.36, 0.42, 0.19), 0)
            if u > 0.25:
                nw = max(5, int(round(14 * (0.3 + 0.7 * d))))
                lw = _u(rng, 0.45, 0.75)
                for w in range(nw):
                    a = 2 * np.pi * (w + rng.random() * 0.4) / nw
                    dirv = np.array([np.cos(a) * 0.95, 0.35, np.sin(a) * 0.95], np.float32)
                    dirv = dirv / np.linalg.norm(dirv)
                    S = np.cross(dirv, np.array([0, 1, 0], np.float32))
                    S = S / (np.linalg.norm(S) + 1e-6) * 0.009
                    b.hoja(p, dirv * lw, S, np.array([0, -0.4 * lw, 0], np.float32), 2, 0.35, 0.45, ph + w, 2, _verde(rng, (0.24, 0.38, 0.12)), _verde(rng, (0.50, 0.64, 0.22)), 0.9, 0)
            prev = p
    return b


def _copa_correas(b, rng, d, centro, n, largo, ancho, caida, cols, elevr=(0.25, 1.1), prof=2, k=3):
    n = max(3, int(round(n * d)))
    for i in range(n):
        az = 2 * np.pi * (i + rng.random() * 0.6) / n
        el = _u(rng, *elevr)
        dirv = np.array([np.cos(az) * np.cos(el), np.sin(el), np.sin(az) * np.cos(el)], np.float32)
        l = largo * _u(rng, 0.75, 1.2)
        S = np.cross(dirv, np.array([0, 1, 0], np.float32))
        S = S / (np.linalg.norm(S) + 1e-6) * ancho / max(d ** 0.35, 0.3)
        b.hoja(centro, dirv * l, S, np.array([0, -caida * l, 0], np.float32), prof, 0.35, 0.5, _u(rng, 0, 6.28), k if d > 0.4 else (2 if d > 0.15 else 1),
               _verde(rng, cols[0]), _verde(rng, cols[1]), _u(rng, 0.85, 1.05), 1 if (d > 0.4 and ancho > 0.03) else 0, _u(rng, -1.6, 1.6))


def _tronco(b, rng, o, H, r0, r1, curva, nseg=6, col=(BARK, BARK2), ph=0.0):
    pts = []
    for k in range(nseg + 1):
        u = k / nseg
        pts.append(o + np.array([curva[0] * u * u * H, H * u, curva[1] * u * u * H], np.float32))
    jl = 0.80 + 0.40 * rng.random()                              # cada árbol tiene su propia corteza: más clara u oscura, un poco más cálida o fría
    jt = (1.0 + rng.normal(0.0, 0.07, 3)).astype(np.float32)
    c_a = np.asarray(col[0], np.float32) * jl * jt
    c_b = np.asarray(col[1], np.float32) * jl * jt
    for k in range(nseg):
        r_a = r0 + (r1 - r0) * k / nseg
        r_b = r0 + (r1 - r0) * (k + 1) / nseg
        if k == 0:                                                # base ensanchada (raíces) y oscura (oclusión del suelo)
            r_a *= 1.38
            r_b *= 1.10
        ca = c_a * (1 - k / nseg) + c_b * (k / nseg)             # color continuo a lo largo del tronco (sin bandas)
        cb = c_a * (1 - (k + 1) / nseg) + c_b * ((k + 1) / nseg)
        ca = ca * (0.74 + 0.26 * min(1.0, k / 2.0))
        cb = cb * (0.74 + 0.26 * min(1.0, (k + 1) / 2.0))
        b.tallo(pts[k], r_a, pts[k + 1], r_b, 0.05 * k / nseg, 0.05 * (k + 1) / nseg, ph, ca, cb, 2)
    return pts


def _tree(rng, d):
    b = _B()
    H = _u(rng, 5.0, 8.0)
    curva = (rng.normal(0, 0.10), rng.normal(0, 0.10))
    tr = _tronco(b, rng, np.zeros(3, np.float32), H, 0.13, 0.05, curva, 14)
    nb = max(4, int(round(int(rng.integers(8, 12)) * (0.45 + 0.55 * d))))
    for i in range(nb):
        u = 0.42 + 0.55 * (i + rng.random() * 0.6) / nb
        p0 = _interp(tr, u)
        az = i * 2.399 + rng.normal(0, 0.25)
        l = _u(rng, 1.0, 2.2) * (1.15 - 0.6 * u)
        el = _u(rng, 0.3, 0.9)
        pts = _arco(p0, az, el, l, 0.25, 3)
        for k in range(3):
            b.tallo(pts[k], 0.035 * (1 - u * 0.5) * (1 - k / 3), pts[k + 1], 0.035 * (1 - u * 0.5) * (1 - (k + 1) / 3) + 0.004, 0.1 + 0.2 * k / 3, 0.1 + 0.2 * (k + 1) / 3, 0.0, BARK, BARK2, 1)
        for tf in range(max(1, int(round(4 * d ** 0.5)))):
            cpos = _interp(pts, 0.55 + 0.45 * rng.random())
            nl = max(3, int(round(int(rng.integers(15, 26)) * d)))
            for w in range(nl):
                a = _u(rng, 0, 6.28)
                el2 = _u(rng, -0.1, 1.0)
                dirv = np.array([np.cos(a) * np.cos(el2), np.sin(el2), np.sin(a) * np.cos(el2)], np.float32)
                ll = _u(rng, 0.30, 0.46)
                S = np.cross(dirv, np.array([0, 1, 0], np.float32))
                S = S / (np.linalg.norm(S) + 1e-6) * _u(rng, 0.045, 0.07) / max(d ** 0.3, 0.35)
                b.hoja(cpos, dirv * ll, S, np.array([0, -_u(rng, 0.12, 0.3) * ll, 0], np.float32), 1, 0.35 + 0.3 * u, 0.5, _u(rng, 0, 6.28),
                       3 if d > 0.4 else 1, _verde(rng, OL1), _verde(rng, TL2 * 0.9 + OL2 * 0.1), _u(rng, 0.8, 1.05), 1 if d > 0.4 else 0, _u(rng, -0.9, 0.9))
    return b


def _conifer(rng, d):
    b = _B()
    H = _u(rng, 7.5, 11.0)
    tr = _tronco(b, rng, np.zeros(3, np.float32), H, 0.16, 0.03, (rng.normal(0, 0.05), rng.normal(0, 0.05)), 12)
    nw = max(5, int(round(19 * (0.4 + 0.6 * d))))
    for w in range(nw):
        u = 0.26 + 0.72 * w / nw
        p0 = _interp(tr, u)
        nb = 5 if d > 0.3 else 3
        for i in range(nb):
            az = w * 1.1 + 2 * np.pi * i / nb + rng.normal(0, 0.2)
            l = (1.0 - 0.8 * (u - 0.26) / 0.72) * _u(rng, 1.6, 2.7)
            dirv = np.array([np.cos(az) * 0.95, -0.15 + 0.2 * rng.random(), np.sin(az) * 0.95], np.float32)
            dirv /= np.linalg.norm(dirv)
            S = np.cross(dirv, np.array([0, 1, 0], np.float32))
            S = S / (np.linalg.norm(S) + 1e-6) * (0.21 * (0.6 + 0.4 * (1 - u)))
            b.hoja(p0, dirv * l, S, np.array([0, -0.18 * l, 0], np.float32), 0, 0.15, 0.4, _u(rng, 0, 6.28), 3 if d > 0.4 else 1,
                   _verde(rng, (0.07, 0.18, 0.09)), _verde(rng, (0.30, 0.46, 0.20)), 0.95, 0)
    return b


def _cordaites(rng, d):
    b = _B()
    H = _u(rng, 4.2, 6.5)
    tr = _tronco(b, rng, np.zeros(3, np.float32), H, 0.09, 0.045, (rng.normal(0, 0.08), rng.normal(0, 0.08)), 10)
    _copa_correas(b, rng, d, tr[-1], 34, 1.25, 0.034, 0.55, (OL1 * 1.1, OL2 * 0.9), (0.3, 1.2), 2, 4)
    for i in range(max(1, int(round(3 * d)))):
        p = _interp(tr, _u(rng, 0.55, 0.85))
        _copa_correas(b, rng, d, p, 12, 0.9, 0.03, 0.6, (OL1, OL2 * 0.85), (0.1, 0.8), 2, 3)
    return b


def _treefern(rng, d):
    b = _B()
    H = _u(rng, 1.4, 2.9)
    tr = _tronco(b, rng, np.zeros(3, np.float32), H, 0.075, 0.06, (rng.normal(0, 0.08), rng.normal(0, 0.08)), 5, col=(BARK * 0.9, BARK * 1.25))
    f = _fern(rng, d, nf=int(rng.integers(10, 15)), L=_u(rng, 1.1, 1.6), pad=(14, 20), col=(TL1, TL2), base=tr[-1], elevr=(0.5, 1.2))
    b.rows += f.rows
    return b


def _ginkgo(rng, d):
    b = _B()
    H = _u(rng, 3.2, 4.5)
    tr = _tronco(b, rng, np.zeros(3, np.float32), H, 0.10, 0.04, (rng.normal(0, 0.1), rng.normal(0, 0.1)), 5)
    nb = max(5, int(round(9 * (0.4 + 0.6 * d))))
    for i in range(nb):
        u = 0.35 + 0.6 * (i + rng.random() * 0.5) / nb
        p0 = _interp(tr, u)
        pts = _arco(p0, i * 2.399, _u(rng, 0.4, 1.0), _u(rng, 0.7, 1.5), 0.15, 2)
        for k in range(2):
            b.tallo(pts[k], 0.026 * (1 - k / 2), pts[k + 1], 0.026 * (1 - (k + 1) / 2) + 0.003, 0.1, 0.25, 0.0, BARK, BARK2, 1)
        nl = max(4, int(round(18 * d)))
        for w in range(nl):
            pos = _interp(pts, 0.35 + 0.65 * rng.random())
            a = _u(rng, 0, 6.28)
            dirv = np.array([np.cos(a) * 0.8, _u(rng, 0.1, 0.8), np.sin(a) * 0.8], np.float32)
            dirv /= np.linalg.norm(dirv)
            S = np.cross(dirv, np.array([0, 1, 0], np.float32))
            S = S / (np.linalg.norm(S) + 1e-6) * 0.085
            b.hoja(pos, dirv * 0.15, S, np.array([0, -0.03, 0], np.float32), 3, 0.4, 0.7, _u(rng, 0, 6.28), 2 if d > 0.3 else 1,
                   _verde(rng, (0.30, 0.45, 0.10)), _verde(rng, (0.62, 0.68, 0.18)), 1.0, 0)
    return b


def _lycopsid(rng, d):
    b = _B()
    H = _u(rng, 0.9, 2.2)
    lean = np.array([rng.normal(0, 0.12), rng.normal(0, 0.12)], np.float32)
    tr = _tronco(b, rng, np.zeros(3, np.float32), H, 0.034, 0.024, lean, 4, col=(np.array([0.30, 0.34, 0.15], np.float32), np.array([0.44, 0.50, 0.22], np.float32)))
    nl = max(6, int(round(40 * d)))
    for w in range(nl):
        u = 0.25 + 0.75 * rng.random() ** 0.7
        p = _interp(tr, u)
        a = w * 2.399
        dirv = np.array([np.cos(a) * 0.8, 0.30 + 0.5 * u, np.sin(a) * 0.8], np.float32)
        dirv /= np.linalg.norm(dirv)
        ll = _u(rng, 0.28, 0.55) * (0.6 + 0.6 * u)
        S = np.cross(dirv, np.array([0, 1, 0], np.float32))
        S = S / (np.linalg.norm(S) + 1e-6) * 0.011
        b.hoja(p, dirv * ll, S, np.array([0, -0.4 * ll, 0], np.float32), 2, 0.3, 0.5, _u(rng, 0, 6.28), 2 if d > 0.3 else 1,
               _verde(rng, (0.22, 0.36, 0.12)), _verde(rng, (0.52, 0.62, 0.22)), 0.95, 0, _u(rng, -1.5, 1.5))
    return b


def _shrub(rng, d):
    b = _B()
    nb = max(3, int(round(7 * (0.4 + 0.6 * d))))
    for i in range(nb):
        pts = _arco(np.zeros(3, np.float32), i * 2.399, _u(rng, 0.6, 1.2), _u(rng, 0.7, 1.4), 0.2, 3)
        for k in range(3):
            b.tallo(pts[k], 0.012 * (1 - k / 3), pts[k + 1], 0.012 * (1 - (k + 1) / 3) + 0.002, 0.05, 0.2, 0.0, BARK, BARK2, 1)
        nl = max(3, int(round(14 * d)))
        for w in range(nl):
            pos = _interp(pts, 0.3 + 0.7 * rng.random())
            a = _u(rng, 0, 6.28)
            dirv = np.array([np.cos(a) * 0.9, _u(rng, -0.1, 0.7), np.sin(a) * 0.9], np.float32)
            dirv /= np.linalg.norm(dirv)
            S = np.cross(dirv, np.array([0, 1, 0], np.float32))
            S = S / (np.linalg.norm(S) + 1e-6) * 0.035 / max(d ** 0.3, 0.35)
            b.hoja(pos, dirv * 0.16, S, np.array([0, -0.05, 0], np.float32), 4, 0.3, 0.5, _u(rng, 0, 6.28), 2 if d > 0.3 else 1,
                   _verde(rng, (0.15, 0.30, 0.12)), _verde(rng, (0.46, 0.60, 0.20)), 1.0, 0)
    return b


def _mossmat(rng, d):
    b = _B()
    n = max(16, int(round(120 * d)))
    for i in range(n):
        r = 0.50 * np.sqrt(rng.random())
        a = _u(rng, 0, 6.28)
        o = np.array([np.cos(a) * r, 0, np.sin(a) * r], np.float32)
        dirv = np.array([rng.normal(0, 0.4), 1.0, rng.normal(0, 0.4)], np.float32)
        dirv /= np.linalg.norm(dirv)
        ll = _u(rng, 0.018, 0.045)
        S = np.cross(dirv, np.array([1, 0, 0.3], np.float32))
        S = S / (np.linalg.norm(S) + 1e-6) * 0.0055
        b.hoja(o, dirv * ll, S, np.array([0, -0.01, 0], np.float32), 2, 0.1, 0.4, _u(rng, 0, 6.28), 1, _verde(rng, (0.14, 0.30, 0.10)), _verde(rng, (0.50, 0.66, 0.22)), 1.0, 0)
    return b


def _hongo(rng, d):
    b = _B()
    for i in range(int(rng.integers(1, 4))):
        o = np.array([rng.normal(0, 0.06), 0, rng.normal(0, 0.06)], np.float32)
        h = _u(rng, 0.05, 0.13)
        r = _u(rng, 0.03, 0.065)
        b.tallo(o, 0.011, o + np.array([0, h, 0], np.float32), 0.009, 0, 0, 0, (0.62, 0.52, 0.38), None, 0)
        b.tallo(o + np.array([0, h, 0], np.float32), r, o + np.array([0, h + 0.012, 0], np.float32), r * 0.92, 0, 0, 0, (0.56, 0.22, 0.10), (0.78, 0.40, 0.14), 0)
    return b


def _subdividir(V, F):
    V = [tuple(v) for v in V]
    cache = {}
    out = []

    def mid(i, j):
        k = (min(i, j), max(i, j))
        if k not in cache:
            m = np.array(V[i], np.float32) + np.array(V[j], np.float32)
            m /= np.linalg.norm(m)
            V.append(tuple(m))
            cache[k] = len(V) - 1
        return cache[k]
    for (a, b, c) in F:
        ab, bc, ca = mid(a, b), mid(b, c), mid(c, a)
        out += [(a, ab, ca), (b, bc, ab), (c, ca, bc), (ab, bc, ca)]
    return np.array(V, np.float32), out


def _roca(rng, d, escala=(0.5, 0.3, 0.4), n=14, col=(0.40, 0.34, 0.26), musgo=False):
    """Roca = icosfera subdividida 2 veces (320 caras) con relieve de 3 octavas, base aplanada, estratos y musgo arriba. Sombreado plano por cara pequeña → se lee suave."""
    b = _B()
    phi = (1 + 5 ** 0.5) / 2
    V = np.array([(-1, phi, 0), (1, phi, 0), (-1, -phi, 0), (1, -phi, 0), (0, -1, phi), (0, 1, phi), (0, -1, -phi), (0, 1, -phi), (phi, 0, -1), (phi, 0, 1), (-phi, 0, -1), (-phi, 0, 1)], np.float32)
    V /= np.linalg.norm(V, axis=1, keepdims=True)
    F = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9),
         (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    V, F = _subdividir(V, F)
    V, F = _subdividir(V, F)
    if escala[0] >= 0.5 or d >= 0.5:                       # rocas grandes o cercanas a la cámara: una subdivisión más → sin facetas
        V, F = _subdividir(V, F)
    rad = np.ones(len(V), np.float32)
    for amp, frec in ((0.20, 1.6), (0.10, 3.4), (0.045, 7.5)):
        for _ in range(4):
            dirv = rng.normal(0, 1, 3).astype(np.float32)
            dirv /= np.linalg.norm(dirv)
            rad += amp / 4.0 * np.sin(frec * (V @ dirv) * 2.2 + rng.uniform(0, 6.28))
    V = V * rad[:, None] * np.array(escala, np.float32)
    V[:, 1] = np.maximum(V[:, 1], -0.15 * escala[1]) + escala[1] * 0.75
    L = np.array([-0.5, 0.7, -0.4], np.float32)
    L /= np.linalg.norm(L)
    cen = np.array([0, escala[1] * 0.6, 0], np.float32)
    fase = rng.uniform(0, 6.28)
    # normales por vértice (promedio de las caras vecinas, ponderado por área): el sombreado sale del vértice y se interpola → sin facetas
    Fa = np.array(F, np.int64)
    fn = np.cross(V[Fa[:, 1]] - V[Fa[:, 0]], V[Fa[:, 2]] - V[Fa[:, 0]])
    ctr_f = (V[Fa[:, 0]] + V[Fa[:, 1]] + V[Fa[:, 2]]) / 3
    flip = (np.sum(fn * (ctr_f - cen), axis=1) < 0)
    fn[flip] *= -1
    vn = np.zeros_like(V)
    for k in range(3):
        np.add.at(vn, Fa[:, k], fn)
    vn /= np.linalg.norm(vn, axis=1, keepdims=True) + 1e-9
    sv = 0.50 + 0.62 * np.maximum(0.0, vn @ L)
    sv *= 0.94 + 0.06 * np.sin(V[:, 1] / max(escala[1], 0.05) * 9.0 + fase)                  # estratos
    ph3 = rng.uniform(0, 6.28, 3)
    grano = 0.5 * np.sin(V[:, 0] * 23.0 / max(escala[0], 0.1) + ph3[0]) * np.sin(V[:, 2] * 19.0 / max(escala[2], 0.1) + ph3[1]) + 0.5 * np.sin(V[:, 1] * 31.0 + ph3[2])
    sv *= 1.0 + 0.09 * grano                                                                  # mota de roca: variación suave de tono
    vcol = np.clip(np.array(col, np.float32)[None, :] * sv[:, None], 0, 1)
    if musgo:
        k = np.clip((vn[:, 1] - 0.40) / 0.25, 0.0, 1.0)[:, None]
        mus = np.clip(np.array([0.20, 0.38, 0.14], np.float32)[None, :] * (0.7 + 0.5 * sv[:, None]), 0, 1)
        vcol = vcol * (1 - k) + mus * k
    for f in F:
        cc = (vcol[f[0]] + vcol[f[1]] + vcol[f[2]]) / 3.0
        b.tri(V[f[0]], V[f[1]], V[f[2]], np.clip(cc, 0, 1), np.clip(vcol[list(f)], 0, 1))
    return b


def _tronco_caido(rng, d, largo=1.8, r=0.1):
    b = _B()
    a = np.array([-largo / 2, r, 0], np.float32)
    c = np.array([largo / 2, r * 0.8, rng.normal(0, 0.1)], np.float32)
    b.tallo(a, r, c, r * 0.85, 0, 0, 0, BARK, BARK2, 2)
    return b


def _construir(esp, rng, d):
    if esp == "horsetail":
        return _horsetail(rng, d)
    if esp == "calamites":
        return _calamites(rng, d)
    if esp == "fern":
        return _fern(rng, d)
    if esp == "seedfern":
        return _fern(rng, d, nf=int(rng.integers(5, 9)), L=_u(rng, 0.9, 1.4), ancho=1.5, pad=(8, 13), col=(OL1 * 1.2, OL2), elevr=(0.5, 1.2))
    if esp == "treefern":
        return _treefern(rng, d)
    if esp == "tree":
        return _tree(rng, d)
    if esp == "conifer":
        return _conifer(rng, d)
    if esp == "cordaites":
        return _cordaites(rng, d)
    if esp == "ginkgo":
        return _ginkgo(rng, d)
    if esp == "lycopsid":
        return _lycopsid(rng, d)
    if esp == "shrub":
        return _shrub(rng, d)
    if esp == "mossmat":
        return _mossmat(rng, d)
    if esp == "hongo":
        return _hongo(rng, d)
    if esp == "rock":
        return _roca(rng, d, (0.45, 0.26, 0.35))
    if esp == "rock_moss":
        return _roca(rng, d, (0.55, 0.35, 0.45), musgo=True)
    if esp == "outcrop":
        return _roca(rng, d, (1.1, 0.9, 0.8), col=(0.44, 0.34, 0.26))
    if esp == "stump":
        b = _tronco(_B(), rng, np.zeros(3, np.float32), 0.8, 0.17, 0.12, (0, 0), 2)
        bb = _B()
        _tronco(bb, rng, np.zeros(3, np.float32), 0.8, 0.17, 0.12, (0, 0), 2)
        return bb
    if esp == "log":
        return _tronco_caido(rng, d)
    raise KeyError(esp)


# ------------------------------------------------------------------------------------------------ banco de variantes
class Banco:
    """Todas las variantes empaquetadas: PR (N×28) y tabla tab[esp, var, lod, sector] = (inicio, n)."""

    def __init__(self, seed=7, nvar=NVAR):
        self.nvar = nvar
        filas = []
        self.tab = np.zeros((len(ESPECIES), nvar, len(LODS), 4, 2), np.int32)
        pos = 0
        for ie, esp in enumerate(ESPECIES):
            for v in range(nvar):
                for il, d in enumerate(LODS):
                    rng = np.random.default_rng(seed * 100003 + ie * 1009 + v * 31)           # misma planta en todos los LOD (misma semilla)
                    b = _construir(esp, rng, d)
                    sect = b.cerrar()
                    for s in range(4):
                        self.tab[ie, v, il, s] = (pos, len(sect[s]))
                        filas.append(sect[s])
                        pos += len(sect[s])
        self.PR = np.ascontiguousarray(np.concatenate(filas, 0), np.float32)
        self.idx = {e: i for i, e in enumerate(ESPECIES)}


# ------------------------------------------------------------------------------------------------ dibujo
@njit(cache=True, fastmath=True)
def _desp(viento, push, npush, t, x, y, z, flex, fase, esc):
    """Desplazamiento (dx, dy, dz) por viento (ráfagas + temblor propio de cada hoja) y por contacto con el animal."""
    amp, frec = viento[2], viento[3]
    w = amp * flex * (0.62 * np.sin(6.2832 * (frec * t + 0.11 * x + 0.07 * z + fase * 0.3)) + 0.38 * np.sin(6.2832 * (2.3 * frec * t + fase * 1.7)) + 0.55)
    dx = viento[0] * w * esc
    dz = viento[1] * w * esc
    dy = -0.22 * abs(w) * esc
    for p in range(npush):
        px, pz, pr, ps = push[p, 0], push[p, 1], push[p, 2], push[p, 3]
        ex, ez = x - px, z - pz
        d2 = ex * ex + ez * ez
        if d2 < pr * pr:
            d = np.sqrt(d2) + 1e-4
            k = (1.0 - d / pr)
            k = k * k * ps * flex * esc
            dx += ex / d * k
            dz += ez / d * k
            dy -= 0.45 * k
    return dx, dy, dz


@njit(cache=True, fastmath=True)
def _prof(tipo, u):
    if tipo == 0:                                   # lanceolada ancha
        return 4.0 * u * (1.0 - u) ** 0.9 * 1.15
    if tipo == 1:                                   # lengua (Glossopteris): sube rápido, ancha, punta redondeada
        a = min(1.0, u * 5.0)
        return a * (1.0 - u ** 5.0) ** 0.7
    if tipo == 2:                                   # lineal
        return (1.0 - 0.35 * u) * (1.0 - u ** 9.0) ** 0.6
    if tipo == 3:                                   # abanico
        return min(1.0, 0.18 + u * 1.1) * (1.0 - u ** 12.0) ** 0.5
    return np.sin(np.pi * min(max(u, 0.0), 1.0)) ** 0.75   # ovada (pínula)


@njit(cache=True, fastmath=True)
def _p(cam, X, Y, Z):
    rx, ry, rz = X - cam[0], Y - cam[1], Z - cam[2]
    xc = rx * cam[3] - rz * cam[4]
    zc = rx * cam[4] + rz * cam[3]
    if zc < 0.12:
        return 0.0, 0.0, zc
    return cam[6] + cam[5] * xc / zc, cam[7] - cam[5] * ry / zc, zc


@njit(cache=True, fastmath=True)
def dibujar(fb, cam, luz, viento, push, npush, inst, tab, PR, t, tint_g):
    """inst[i] = (x, z, yaw, escala, fase, esp, var, lod, tr, tg, tb, alfa, y). Las instancias YA vienen ordenadas de lejos a cerca."""
    H, W = fb.shape[0], fb.shape[1]
    for ii in range(inst.shape[0]):
        x0, z0, yaw, sc, ph0 = inst[ii, 0], inst[ii, 1], inst[ii, 2], inst[ii, 3], inst[ii, 4]
        ie, iv, il = int(inst[ii, 5]), int(inst[ii, 6]), int(inst[ii, 7])
        tr, tg, tb, al, y0 = inst[ii, 8], inst[ii, 9], inst[ii, 10], inst[ii, 11], inst[ii, 12]
        nohoja = inst[ii, 13] > 0.5
        rsh = inst[ii, 14]
        if rsh > 0.0:                                     # sombra de contacto suave bajo la planta
            us0, vs0, zs0 = _p(cam, x0, y0, z0)
            if zs0 > 0.2:
                rxp = rsh * sc * cam[5] / zs0
                ryp = max(0.5, rxp * min(0.55, max(0.10, cam[1] / zs0 * 1.4)))
                R.disco(fb, us0, vs0, rxp, ryp, 0.0, 0.03, 0.06, 0.03, 0.38 * al, 0.15)
        cy, sy = np.cos(yaw), np.sin(yaw)
        # sector de mirada: ángulo (marco local) de la dirección planta→cámara
        ax = cam[0] - x0
        az = cam[2] - z0
        lx = ax * cy + az * sy
        lz = -ax * sy + az * cy
        ang = np.arctan2(lz, lx)
        sec = int(np.floor((ang + np.pi) / (0.5 * np.pi))) % 4
        ini, n = tab[ie, iv, il, sec, 0], tab[ie, iv, il, sec, 1]
        for q in range(ini, ini + n):
            tipo = int(PR[q, 0])
            if tipo == 0:
                if nohoja:
                    continue
                # ---------------- hoja
                bx, by, bz = PR[q, 1], PR[q, 2], PR[q, 3]
                K = int(PR[q, 17])
                fb0, ft0, fas = PR[q, 14], PR[q, 15], PR[q, 16] + ph0
                prof = int(PR[q, 13])
                # vectores locales → mundo (rotación por yaw, escala)
                Dx, Dy, Dz = PR[q, 4], PR[q, 5], PR[q, 6]
                Sx, Sy, Sz = PR[q, 7], PR[q, 8], PR[q, 9]
                Cx, Cy, Cz = PR[q, 10], PR[q, 11], PR[q, 12]
                wx0 = x0 + sc * (bx * cy - bz * sy)
                wz0 = z0 + sc * (bx * sy + bz * cy)
                wy0 = y0 + sc * by
                Dwx, Dwz = sc * (Dx * cy - Dz * sy), sc * (Dx * sy + Dz * cy)
                Swx, Swz = sc * (Sx * cy - Sz * sy), sc * (Sx * sy + Sz * cy)
                Cwx, Cwz = sc * (Cx * cy - Cz * sy), sc * (Cx * sy + Cz * cy)
                Dwy, Swy, Cwy = sc * Dy, sc * Sy, sc * Cy
                # normal (para luz) = D × S
                nx = Dwy * Swz - Dwz * Swy
                ny = Dwz * Swx - Dwx * Swz
                nz = Dwx * Swy - Dwy * Swx
                # descarte temprano: hoja entera fuera del cuadro (copas de árboles sobre el borde superior, plantas laterales)
                _ub, _vb, _zb = _p(cam, wx0, wy0, wz0)
                _L = np.sqrt(Dwx * Dwx + Dwy * Dwy + Dwz * Dwz) + np.sqrt(Cwx * Cwx + Cwy * Cwy + Cwz * Cwz) + 2.0 * np.sqrt(Swx * Swx + Swy * Swy + Swz * Swz)
                if _zb - _L > 0.15:
                    _ex = (_L + 0.06 * sc) * cam[5] / (_zb - _L)
                    if _ub + _ex < 0.0 or _ub - _ex > W or _vb + _ex < 0.0 or _vb - _ex > H:
                        continue
                nn = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-9
                nx, ny, nz = nx / nn, ny / nn, nz / nn
                ndl = nx * luz[0] + ny * luz[1] + nz * luz[2]
                vx, vy, vz = cam[0] - wx0, cam[1] - wy0, cam[2] - wz0
                vn = np.sqrt(vx * vx + vy * vy + vz * vz) + 1e-9
                ndv = (nx * vx + ny * vy + nz * vz) / vn
                dif = abs(ndl)
                trans = 0.0
                if ndl * ndv < 0.0:
                    trans = 0.26 * (1.0 - dif)               # la luz atraviesa la hoja: se enciende verde-amarillo (con tope)
                sh = (luz[7] + luz[6] * dif) * PR[q, 24]
                tw = PR[q, 26]
                dnn = np.sqrt(Dwx * Dwx + Dwy * Dwy + Dwz * Dwz) + 1e-9
                Dnx_x, Dnx_y, Dnx_z = Dwx / dnn, Dwy / dnn, Dwz / dnn
                prev_lx = prev_ly = prev_rx = prev_ry = 0.0
                prev_cr = prev_cg = prev_cb = 0.0
                ok_prev = False
                for k in range(K + 1):
                    u = k / K
                    cxw = wx0 + Dwx * u + Cwx * u * u
                    cyw = wy0 + Dwy * u + Cwy * u * u
                    czw = wz0 + Dwz * u + Cwz * u * u
                    wd = _prof(prof, u)
                    fl = fb0 + ft0 * u ** 1.5
                    dx, dy, dz = _desp(viento, push, npush, t, cxw, cyw, czw, fl, fas + 0.18 * u, sc)
                    cxw += dx
                    cyw += dy
                    czw += dz
                    sxu, syu, szu = Swx, Swy, Swz
                    if tw != 0.0:
                        th = tw * u
                        cth, sth = np.cos(th), np.sin(th)
                        sxu = Swx * cth + (Dnx_y * Swz - Dnx_z * Swy) * sth
                        syu = Swy * cth + (Dnx_z * Swx - Dnx_x * Swz) * sth
                        szu = Swz * cth + (Dnx_x * Swy - Dnx_y * Swx) * sth
                    lxw, lyw, lzw = cxw + sxu * wd, cyw + syu * wd, czw + szu * wd
                    rxw, ryw, rzw = cxw - sxu * wd, cyw - syu * wd, czw - szu * wd
                    ul, vl, zl = _p(cam, lxw, lyw, lzw)
                    ur, vr, zr = _p(cam, rxw, ryw, rzw)
                    if zl < 0.12 or zr < 0.12:
                        ok_prev = False
                        continue
                    cr = (PR[q, 18] + (PR[q, 21] - PR[q, 18]) * u)
                    cg = (PR[q, 19] + (PR[q, 22] - PR[q, 19]) * u)
                    cbb = (PR[q, 20] + (PR[q, 23] - PR[q, 20]) * u)
                    k2 = (0.80 + 0.20 * u) * sh
                    cr = min(1.0, (cr * k2 + trans * 0.40) * tr)
                    cg = min(1.0, (cg * k2 + trans * 0.46) * tg)
                    cbb = min(1.0, (cbb * k2 + trans * 0.08) * tb)
                    if ok_prev:
                        f0 = 1 if k == 1 else 0
                        R.tri(fb, prev_lx, prev_ly, prev_rx, prev_ry, ul, vl, prev_cr, prev_cg, prev_cb, prev_cr, prev_cg, prev_cb, cr, cg, cbb, al, f0 | 4)
                        f1 = 1 | (2 if k == K else 0)
                        R.tri(fb, prev_rx, prev_ry, ur, vr, ul, vl, prev_cr, prev_cg, prev_cb, cr, cg, cbb, cr, cg, cbb, al, f1)
                    prev_lx, prev_ly, prev_rx, prev_ry = ul, vl, ur, vr
                    prev_cr, prev_cg, prev_cb = cr, cg, cbb
                    ok_prev = True
            elif tipo == 1:
                # ---------------- tallo / rama / hebra gruesa
                ex = [PR[q, 1], PR[q, 5]]
                ey = [PR[q, 2], PR[q, 6]]
                ez = [PR[q, 3], PR[q, 7]]
                fl2 = [PR[q, 9], PR[q, 10]]
                us = [0.0, 0.0]
                vs = [0.0, 0.0]
                zs = [0.0, 0.0]
                for e in range(2):
                    wx = x0 + sc * (ex[e] * cy - ez[e] * sy)
                    wz = z0 + sc * (ex[e] * sy + ez[e] * cy)
                    wy = y0 + sc * ey[e]
                    dx, dy, dz = _desp(viento, push, npush, t, wx, wy, wz, fl2[e], PR[q, 11] + ph0, sc)
                    us[e], vs[e], zs[e] = _p(cam, wx + dx, wy + dy, wz + dz)
                if zs[0] < 0.12 or zs[1] < 0.12:
                    continue
                f = cam[5]
                r0 = PR[q, 4] * sc * f / zs[0]
                r1 = PR[q, 8] * sc * f / zs[1]
                sty = int(PR[q, 18])
                c0r, c0g, c0b = PR[q, 12] * tr, PR[q, 13] * tg, PR[q, 14] * tb
                c1r, c1g, c1b = PR[q, 15] * tr, PR[q, 16] * tg, PR[q, 17] * tb
                kl = luz[7] + 0.55 * luz[6]
                if max(r0, r1) > 1.7 and sty >= 1:                       # cilindro: cinta con degradé lateral (sin «píldoras» en las uniones)
                    dxs, dys = us[1] - us[0], vs[1] - vs[0]
                    ln = np.sqrt(dxs * dxs + dys * dys) + 1e-6
                    nxs, nys = -dys / ln, dxs / ln
                    sgn = 1.0 if (nxs * luz[3] + nys * luz[4]) > 0 else -1.0       # lado de la luz en pantalla
                    # 4 posiciones a lo ancho: sombra (-1) · penumbra (-0.35) · luz (+0.45) · borde (+1)
                    ps = (-1.0, -0.35, 0.45, 1.0)
                    ks = (0.50, 0.92, 1.28, 0.84)
                    for j in range(3):
                        a0, a1 = ps[j] * sgn, ps[j + 1] * sgn
                        k0_, k1_ = ks[j], ks[j + 1]
                        if sgn < 0:                      # invertir el degradé si la luz viene del otro lado
                            k0_, k1_ = ks[3 - j], ks[2 - j]
                            a0, a1 = -ps[3 - j] * -1.0, -ps[2 - j] * -1.0
                            a0, a1 = ps[j] * 1.0, ps[j + 1] * 1.0
                            k0_, k1_ = ks[3 - j], ks[2 - j]
                        ax0, ay0 = us[0] + nxs * r0 * a0, vs[0] + nys * r0 * a0
                        bx0, by0 = us[0] + nxs * r0 * a1, vs[0] + nys * r0 * a1
                        ax1, ay1 = us[1] + nxs * r1 * a0, vs[1] + nys * r1 * a0
                        bx1, by1 = us[1] + nxs * r1 * a1, vs[1] + nys * r1 * a1
                        outer0 = 4 if j == 0 else 0
                        outer1 = 1 if j == 2 else 0
                        R.tri(fb, ax0, ay0, bx0, by0, ax1, ay1, c0r * kl * k0_, c0g * kl * k0_, c0b * kl * k0_, c0r * kl * k1_, c0g * kl * k1_, c0b * kl * k1_,
                              c1r * kl * k0_, c1g * kl * k0_, c1b * kl * k0_, al, 0)
                        R.tri(fb, bx0, by0, bx1, by1, ax1, ay1, c0r * kl * k1_, c0g * kl * k1_, c0b * kl * k1_, c1r * kl * k1_, c1g * kl * k1_, c1b * kl * k1_,
                              c1r * kl * k0_, c1g * kl * k0_, c1b * kl * k0_, al, 0)
                    # contorno suave (silueta) y unión redondeada
                    R.capsula(fb, us[0] + nxs * r0, vs[0] + nys * r0, 0.6, us[1] + nxs * r1, vs[1] + nys * r1, 0.6, c0r * kl * 0.8, c0g * kl * 0.8, c0b * kl * 0.8, c1r * kl * 0.8, c1g * kl * 0.8, c1b * kl * 0.8, al * 0.8)
                    R.capsula(fb, us[0] - nxs * r0, vs[0] - nys * r0, 0.6, us[1] - nxs * r1, vs[1] - nys * r1, 0.6, c0r * kl * 0.5, c0g * kl * 0.5, c0b * kl * 0.5, c1r * kl * 0.5, c1g * kl * 0.5, c1b * kl * 0.5, al * 0.9)
                    # corteza: surcos oscuros y crestas claras (más con más ancho en pantalla), tramos de largo variable
                    h0 = (q * 2654435761) % 1000 / 1000.0
                    h1 = (q * 40503 + 17) % 1000 / 1000.0
                    nv = int(min(16.0, 3.0 + max(r0, r1) / 4.0))
                    for vv in range(nv):
                        hh = ((h0 * 977.0 + vv * 0.6180339 * 1000.0 + h1 * 311.0) % 1000.0) / 1000.0
                        hl = ((h1 * 733.0 + vv * 0.7548776 * 1000.0) % 1000.0) / 1000.0
                        o0 = hh * 1.7 - 0.85
                        npz = 2 + int(hl * 2.0)                   # 2..3 tramos cortos y descentrados (corteza agrietada, no rayas de lado a lado)
                        crest = (vv % 3 == 2)
                        for pz in range(npz):
                            h2 = ((hh * 911.0 + pz * 381.9 + hl * 173.0) % 1000.0) / 1000.0
                            ua = (pz + 0.10 + 0.30 * h2) / npz
                            ub = min(1.0, (pz + 0.50 + 0.40 * h2) / npz)
                            oa = o0 + (h2 - 0.5) * 0.14
                            ob = oa + (hl - 0.5) * 0.10
                            if oa > 0.95 or oa < -0.95 or ob > 0.95 or ob < -0.95:
                                continue
                            xa0, ya0 = us[0] + (us[1] - us[0]) * ua + nxs * (r0 + (r1 - r0) * ua) * oa, vs[0] + (vs[1] - vs[0]) * ua + nys * (r0 + (r1 - r0) * ua) * oa
                            xa1, ya1 = us[0] + (us[1] - us[0]) * ub + nxs * (r0 + (r1 - r0) * ub) * ob, vs[0] + (vs[1] - vs[0]) * ub + nys * (r0 + (r1 - r0) * ub) * ob
                            if crest:
                                kk = 1.10
                                ar = 0.20
                            else:
                                kk = 0.76 - 0.10 * hl
                                ar = 0.30
                            wpx = 0.5 + 0.22 * hh * min(3.0, max(r0, r1) / 10.0)
                            R.capsula(fb, xa0, ya0, wpx, xa1, ya1, wpx * 0.7, c0r * kl * kk, c0g * kl * kk, c0b * kl * kk, c1r * kl * kk, c1g * kl * kk, c1b * kl * kk, ar * al)
                elif sty >= 1 and max(r0, r1) > 0.8:
                    # tronco fino: dos tonos (lado en sombra + hebra clara del lado de la luz) para que no sea una raya plana
                    dxs, dys = us[1] - us[0], vs[1] - vs[0]
                    ln = np.sqrt(dxs * dxs + dys * dys) + 1e-6
                    nxs, nys = -dys / ln, dxs / ln
                    sgn = 1.0 if (nxs * luz[3] + nys * luz[4]) > 0 else -1.0
                    R.capsula(fb, us[0], vs[0], r0, us[1], vs[1], r1, c0r * kl * 0.78, c0g * kl * 0.78, c0b * kl * 0.78, c1r * kl * 0.78, c1g * kl * 0.78, c1b * kl * 0.78, al)
                    R.capsula(fb, us[0] + nxs * sgn * r0 * 0.40, vs[0] + nys * sgn * r0 * 0.40, r0 * 0.58, us[1] + nxs * sgn * r1 * 0.40, vs[1] + nys * sgn * r1 * 0.40, r1 * 0.58,
                              c0r * kl * 1.24, c0g * kl * 1.24, c0b * kl * 1.24, c1r * kl * 1.24, c1g * kl * 1.24, c1b * kl * 1.24, al * 0.92)
                else:
                    R.capsula(fb, us[0], vs[0], r0, us[1], vs[1], r1, c0r * kl, c0g * kl, c0b * kl, c1r * kl, c1g * kl, c1b * kl, al)
            else:
                # ---------------- triángulo de malla (rocas)
                uu = [0.0, 0.0, 0.0]
                vv = [0.0, 0.0, 0.0]
                bad = False
                for e in range(3):
                    lx_, ly_, lz_ = PR[q, 1 + 3 * e], PR[q, 2 + 3 * e], PR[q, 3 + 3 * e]
                    wx = x0 + sc * (lx_ * cy - lz_ * sy)
                    wz = z0 + sc * (lx_ * sy + lz_ * cy)
                    wy = y0 + sc * ly_
                    uu[e], vv[e], zz = _p(cam, wx, wy, wz)
                    if zz < 0.12:
                        bad = True
                if bad:
                    continue
                kk = (luz[7] + 0.5 * luz[6])
                if PR[q, 22] > 0.5:                                   # color por vértice (rocas suaves)
                    R.tri(fb, uu[0], vv[0], uu[1], vv[1], uu[2], vv[2], PR[q, 13] * kk * tr, PR[q, 14] * kk * tg, PR[q, 15] * kk * tb,
                          PR[q, 16] * kk * tr, PR[q, 17] * kk * tg, PR[q, 18] * kk * tb, PR[q, 19] * kk * tr, PR[q, 20] * kk * tg, PR[q, 21] * kk * tb, al, 0)
                else:
                    R.tri(fb, uu[0], vv[0], uu[1], vv[1], uu[2], vv[2], PR[q, 10] * kk * tr, PR[q, 11] * kk * tg, PR[q, 12] * kk * tb,
                          PR[q, 10] * kk * tr, PR[q, 11] * kk * tg, PR[q, 12] * kk * tb, PR[q, 10] * kk * tr, PR[q, 11] * kk * tg, PR[q, 12] * kk * tb, al, 0)
