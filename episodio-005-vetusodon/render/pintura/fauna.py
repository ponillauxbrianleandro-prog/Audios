"""Fauna por código: el animal es un esqueleto (columna, cuello, cola, 4 patas con cinemática inversa) cubierto por TUBOS con volumen (músculo y grasa
con resortes propios) y por decenas de miles de hebras de pelo con dinámica individual. Sin sprites ni mallas externas.

Marco del animal: +x adelante, +y arriba, +z a la izquierda. Se coloca en el mundo con (x, z, rumbo).
"""
import numpy as np
from numba import njit

from . import raster as R
from . import pelo as PL


# ------------------------------------------------------------------------------------------------ utilidades geométricas
def _norm(v):
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.maximum(n, 1e-9)


def _dir(yaw, pit):
    return np.array([np.cos(pit) * np.cos(yaw), np.sin(pit), np.cos(pit) * np.sin(yaw)])


def _catmull(P, n):
    """Curva Catmull-Rom por los puntos P (m,3) con n muestras. → (n,3), tparam (n,) 0..m-1"""
    P = np.asarray(P, float)
    m = len(P)
    Q = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    out, tp = [], []
    for i in range(n):
        x = i / (n - 1) * (m - 1)
        k = min(int(x), m - 2)
        f = x - k
        p0, p1, p2, p3 = Q[k], Q[k + 1], Q[k + 2], Q[k + 3]
        out.append(0.5 * ((2 * p1) + (-p0 + p2) * f + (2 * p0 - 5 * p1 + 4 * p2 - p3) * f * f + (-p0 + 3 * p1 - 3 * p2 + p3) * f ** 3))
        tp.append(x)
    return np.array(out), np.array(tp)


def _interp1(vals, tp):
    vals = np.asarray(vals, float)
    return np.interp(tp, np.arange(len(vals)), vals)


def tubo(centros, a, b, up=(0, 1, 0)):
    """Estaciones de un tubo: centros (M,3) + radios a (arriba/abajo) y b (lateral). Marco por transporte paralelo. → dict(C,T,U,L,A,B)"""
    C = np.asarray(centros, float)
    M = len(C)
    T = np.zeros((M, 3))
    T[1:-1] = C[2:] - C[:-2]
    T[0] = C[1] - C[0]
    T[-1] = C[-1] - C[-2]
    T = _norm(T)
    U = np.zeros((M, 3))
    u = np.asarray(up, float)
    for i in range(M):
        u = u - T[i] * (u @ T[i])
        if np.linalg.norm(u) < 1e-6:
            u = np.array([0.0, 1.0, 0.0]) if abs(T[i][1]) < 0.9 else np.array([1.0, 0.0, 0.0])
            u = u - T[i] * (u @ T[i])
        u = u / np.linalg.norm(u)
        U[i] = u
    L = np.cross(U, T)
    return dict(C=C, T=T, U=U, L=_norm(L), A=np.asarray(a, float), B=np.asarray(b, float))


def _con_tapas(pts, a, b, ini=False, fin=False):
    """Cierra los extremos de un tubo con un hemisferio de 3 estaciones: sin esto el cuello y la nuca terminan en un disco plano (una banda oscura sin pelo que
    se ve de lado) y el animal parece articulado como un robot. Las estaciones nuevas también llevan pelo."""
    pts, a, b = np.asarray(pts, float), np.asarray(a, float), np.asarray(b, float)
    ph = np.radians([84.0, 62.0, 32.0])                       # del más lejano (radio casi 0) al más cercano al tubo
    if ini:
        t = pts[0] - pts[1]
        t = t / np.linalg.norm(t)
        r = 0.5 * (a[0] + b[0])
        ex = np.array([pts[0] + t * r * np.sin(p) for p in ph])
        pts = np.vstack([ex, pts])
        a = np.concatenate([a[0] * np.cos(ph), a])
        b = np.concatenate([b[0] * np.cos(ph), b])
    if fin:
        t = pts[-1] - pts[-2]
        t = t / np.linalg.norm(t)
        r = 0.5 * (a[-1] + b[-1])
        ex = np.array([pts[-1] + t * r * np.sin(p) for p in ph[::-1]])
        pts = np.vstack([pts, ex])
        a = np.concatenate([a, a[-1] * np.cos(ph[::-1])])
        b = np.concatenate([b, b[-1] * np.cos(ph[::-1])])
    return pts, a, b


def _a32(d):
    return {k: np.ascontiguousarray(v, np.float64) for k, v in d.items()}


# ------------------------------------------------------------------------------------------------ especie
class Especie:
    """Parámetros de un animal cuadrúpedo; los valores por defecto describen al Vetusodon (ver assets/ref/vetusodon-referencia.png)."""

    def __init__(self, nombre="vetusodon", escala=1.0):
        self.nombre = nombre
        e = escala
        self.e = e
        # columna: longitudes de segmentos (pelvis→…→base del cráneo)
        self.seg = np.array([0.125, 0.125, 0.07, 0.07, 0.06]) * e
        self.rump = 0.06 * e
        # radios (a, b) en la cadena rump, pelvis, mid, chest, neck1, neck2, skull
        self.esp_a = np.array([0.022, 0.088, 0.104, 0.102, 0.080, 0.070, 0.064]) * e
        self.esp_b = np.array([0.020, 0.084, 0.098, 0.094, 0.074, 0.064, 0.060]) * e
        self.cola_len = 0.30 * e
        self.cola_a = np.array([0.058, 0.050, 0.040, 0.031, 0.022, 0.014, 0.007]) * e
        self.cola_b = np.array([0.054, 0.046, 0.037, 0.029, 0.021, 0.013, 0.007]) * e
        self.cab_len = 0.200 * e
        self.cab_a = np.array([0.062, 0.067, 0.064, 0.056, 0.047, 0.038, 0.032, 0.020]) * e
        self.cab_b = np.array([0.058, 0.065, 0.063, 0.054, 0.045, 0.037, 0.032, 0.020]) * e
        self.alto_base = 0.150 * e            # altura del centro del tórax sobre el suelo en reposo
        # patas: (montaje x, z), longitudes (superior, inferior), sprawl
        self.pata_x = np.array([0.215, 0.215, 0.010, 0.010]) * e          # delantera izq, der, trasera izq, der
        self.pata_z = np.array([0.075, -0.075, 0.078, -0.078]) * e
        self.pata_l1 = np.array([0.090, 0.090, 0.100, 0.100]) * e
        self.pata_l2 = np.array([0.086, 0.086, 0.094, 0.094]) * e
        self.pata_r = np.array([0.044, 0.044, 0.048, 0.048]) * e
        self.pie_largo = 0.075 * e
        self.sprawl = 0.085 * e                # separación lateral del pie respecto al montaje
        self.paso_largo = 0.17 * e
        # color por región (se pasa por color_script al final)
        self.col = dict(lomo=(0.40, 0.29, 0.19), flanco=(0.55, 0.42, 0.30), vientre=(0.82, 0.72, 0.54), cuello=(0.64, 0.32, 0.17),
                        cara=(0.88, 0.80, 0.66), antifaz=(0.20, 0.14, 0.11), hocico=(0.86, 0.76, 0.62), pata=(0.41, 0.31, 0.23),
                        pata_in=(0.55, 0.44, 0.34), cola=(0.40, 0.29, 0.19), anillo=(0.86, 0.77, 0.58), garra=(0.22, 0.16, 0.12),
                        nariz=(0.14, 0.09, 0.08), ojo=(0.05, 0.04, 0.04), colmillo=(0.93, 0.88, 0.72))
        self.pelo_largo = dict(espina=0.016, cuello=0.030, cabeza=0.007, cola=0.015, pata=0.009, mandibula=0.006)
        self.pelo_dens = 10.0                   # hebras por cm² (≈ 15000 / m²)
        self.pelo_rad = 0.0013 * e


# ------------------------------------------------------------------------------------------------ pose
class Pose:
    """Parámetros de la pose (todo lo que los comportamientos pueden mover)."""

    def __init__(self):
        self.pos = np.zeros(3)          # x, y(extra), z del origen del animal en el mundo
        self.rumbo = 0.0
        self.pitch = 0.0
        self.roll = 0.0
        self.agacha = 0.0               # baja el cuerpo (m)
        self.col_yaw = np.zeros(5)      # giro lateral de cada segmento de columna
        self.col_pit = np.zeros(5)      # cabeceo de cada segmento
        self.cab_yaw = 0.0
        self.cab_pit = 0.0
        self.cab_roll = 0.0
        self.mand = 0.0                 # apertura de la mandíbula (rad)
        self.cola_yaw = np.zeros(6)
        self.cola_pit = np.zeros(6)
        self.erizado = 0.0
        self.sacudida = 0.0
        self.respira = 0.0
        self.patas = None               # (4,3) objetivos de pie en el mundo
        self.pie_yaw = None             # rumbo de cada pie (rad, en el mundo)
        self.pata_alt = np.zeros(4)     # elevación del pie
        self.ojos = 1.0                 # 1 abierto … 0 cerrado
        self.bigotes = 0.0
        self.oreja = np.zeros(2)


# ------------------------------------------------------------------------------------------------ malla de base (subpelo) y accesorios
@njit(cache=True, fastmath=True)
def _vert(C, U, Lf, A, Bw, k, phi):
    cp, sp = np.cos(phi), np.sin(phi)
    return (C[k, 0] + A[k] * cp * U[k, 0] + Bw[k] * sp * Lf[k, 0],
            C[k, 1] + A[k] * cp * U[k, 1] + Bw[k] * sp * Lf[k, 1],
            C[k, 2] + A[k] * cp * U[k, 2] + Bw[k] * sp * Lf[k, 2])


@njit(cache=True, fastmath=True)
def malla(fb, cam, luz, C, T, U, Lf, A, Bw, col, alfa, tapas, kcap):
    """Subpelo del tubo: triángulos Gouraud de las caras visibles + contorno suave en la silueta. col[M, NR, 3] = color por vértice."""
    M, NR = col.shape[0], col.shape[1]
    # proyecciones y normales de cada vértice
    X = np.empty((M, NR))
    Y = np.empty((M, NR))
    Kc = np.empty((M, NR))
    face = np.zeros((M - 1, NR), np.bool_)
    ok = np.ones((M, NR), np.bool_)
    for k in range(M):
        for j in range(NR):
            phi = 6.283185307 * j / NR
            px, py, pz = _vert(C, U, Lf, A, Bw, k, phi)
            cp, sp = np.cos(phi), np.sin(phi)
            nx = cp / max(A[k], 1e-4) * U[k, 0] + sp / max(Bw[k], 1e-4) * Lf[k, 0]
            ny = cp / max(A[k], 1e-4) * U[k, 1] + sp / max(Bw[k], 1e-4) * Lf[k, 1]
            nz = cp / max(A[k], 1e-4) * U[k, 2] + sp / max(Bw[k], 1e-4) * Lf[k, 2]
            nn = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-9
            nx, ny, nz = nx / nn, ny / nn, nz / nn
            rx, ry, rz = px - cam[0], py - cam[1], pz - cam[2]
            xc = rx * cam[3] - rz * cam[4]
            zc = rx * cam[4] + rz * cam[3]
            if zc < 0.1:
                ok[k, j] = False
                X[k, j] = 0.0
                Y[k, j] = 0.0
                Kc[k, j] = 1.0
                continue
            X[k, j] = cam[6] + cam[5] * xc / zc
            Y[k, j] = cam[7] - cam[5] * ry / zc
            ndl = nx * luz[0] + ny * luz[1] + nz * luz[2]
            dif = ndl if ndl > 0.0 else 0.0
            wrap = (ndl + 0.5) / 1.5
            if wrap < 0.0:
                wrap = 0.0
            ao = 0.55 + 0.45 * (ny * 0.5 + 0.5)
            Kc[k, j] = (luz[7] + luz[6] * (0.6 * dif + 0.4 * wrap)) * ao
    for k in range(M - 1):
        for j in range(NR):
            j2 = (j + 1) % NR
            if not (ok[k, j] and ok[k, j2] and ok[k + 1, j] and ok[k + 1, j2]):
                continue
            # cara visible: orientación en pantalla del cuadrilátero
            ar = (X[k, j2] - X[k, j]) * (Y[k + 1, j] - Y[k, j]) - (Y[k, j2] - Y[k, j]) * (X[k + 1, j] - X[k, j])
            face[k, j] = ar > 0.0
    for k in range(M - 1):
        for j in range(NR):
            if not face[k, j]:
                continue
            j2 = (j + 1) % NR
            c00 = col[k, j]
            c01 = col[k, j2]
            c10 = col[k + 1, j]
            c11 = col[k + 1, j2]
            k00, k01, k10, k11 = Kc[k, j], Kc[k, j2], Kc[k + 1, j], Kc[k + 1, j2]
            R.tri(fb, X[k, j], Y[k, j], X[k, j2], Y[k, j2], X[k + 1, j], Y[k + 1, j],
                  c00[0] * k00, c00[1] * k00, c00[2] * k00, c01[0] * k01, c01[1] * k01, c01[2] * k01, c10[0] * k10, c10[1] * k10, c10[2] * k10, alfa, 0)
            R.tri(fb, X[k, j2], Y[k, j2], X[k + 1, j2], Y[k + 1, j2], X[k + 1, j], Y[k + 1, j],
                  c01[0] * k01, c01[1] * k01, c01[2] * k01, c11[0] * k11, c11[1] * k11, c11[2] * k11, c10[0] * k10, c10[1] * k10, c10[2] * k10, alfa, 0)
    # tapas en los extremos del tubo (solo si miran a la cámara): evitan el «vaso» abierto en cabeza, muñones y puntas
    for end in range(2):
        if (tapas >> end) & 1 == 0:
            continue
        k = 0 if end == 0 else M - 1
        sg = -1.0 if end == 0 else 1.0
        vx, vy, vz = cam[0] - C[k, 0], cam[1] - C[k, 1], cam[2] - C[k, 2]
        if (T[k, 0] * vx + T[k, 1] * vy + T[k, 2] * vz) * sg <= 0.0:
            continue
        rx, ry, rz = -vx, -vy, -vz
        xc = rx * cam[3] - rz * cam[4]
        zc = rx * cam[4] + rz * cam[3]
        if zc < 0.1:
            continue
        cx = cam[6] + cam[5] * xc / zc
        cy = cam[7] - cam[5] * ry / zc
        nd = sg * (T[k, 0] * luz[0] + T[k, 1] * luz[1] + T[k, 2] * luz[2])
        dif = nd if nd > 0.0 else 0.0
        mr = 0.0
        mg = 0.0
        mb = 0.0
        for j in range(NR):                                   # la tapa toma el tono YA iluminado del último anillo del tubo (sin disco pálido ni agujero negro)
            mr += col[k, j, 0] * Kc[k, j]
            mg += col[k, j, 1] * Kc[k, j]
            mb += col[k, j, 2] * Kc[k, j]
        mr, mg, mb = mr / NR * kcap, mg / NR * kcap, mb / NR * kcap
        for j in range(NR):
            j2 = (j + 1) % NR
            if ok[k, j] and ok[k, j2]:
                R.tri(fb, cx, cy, X[k, j], Y[k, j], X[k, j2], Y[k, j2], mr, mg, mb, mr, mg, mb, mr, mg, mb, alfa, 0)
    # silueta: aristas entre cara visible y cara oculta
    for k in range(M - 1):
        for j in range(NR):
            j2 = (j + 1) % NR
            jm = (j - 1) % NR
            if face[k, j] and not face[k, jm]:
                c = col[k, j]
                R.capsula(fb, X[k, j], Y[k, j], 0.55, X[k + 1, j], Y[k + 1, j], 0.55, c[0] * 0.45 * Kc[k, j], c[1] * 0.45 * Kc[k, j], c[2] * 0.45 * Kc[k, j],
                          c[0] * 0.45 * Kc[k + 1, j], c[1] * 0.45 * Kc[k + 1, j], c[2] * 0.45 * Kc[k + 1, j], alfa * 0.9)
            if face[k, j] and not face[k, j2]:
                c = col[k, j2]
                R.capsula(fb, X[k, j2], Y[k, j2], 0.55, X[k + 1, j2], Y[k + 1, j2], 0.55, c[0] * 0.45 * Kc[k, j2], c[1] * 0.45 * Kc[k, j2], c[2] * 0.45 * Kc[k, j2],
                          c[0] * 0.45 * Kc[k + 1, j2], c[1] * 0.45 * Kc[k + 1, j2], c[2] * 0.45 * Kc[k + 1, j2], alfa * 0.9)
            if face[k, j] and (k == 0 or not face[k - 1, j]):
                c = col[k, j]
                R.capsula(fb, X[k, j], Y[k, j], 0.55, X[k, j2], Y[k, j2], 0.55, c[0] * 0.45 * Kc[k, j], c[1] * 0.45 * Kc[k, j], c[2] * 0.45 * Kc[k, j],
                          c[0] * 0.45 * Kc[k, j2], c[1] * 0.45 * Kc[k, j2], c[2] * 0.45 * Kc[k, j2], alfa * 0.8)
            if face[k, j] and (k == M - 2 or not face[k + 1, j]):
                c = col[k + 1, j]
                R.capsula(fb, X[k + 1, j], Y[k + 1, j], 0.55, X[k + 1, j2], Y[k + 1, j2], 0.55, c[0] * 0.45 * Kc[k + 1, j], c[1] * 0.45 * Kc[k + 1, j], c[2] * 0.45 * Kc[k + 1, j],
                          c[0] * 0.45 * Kc[k + 1, j2], c[1] * 0.45 * Kc[k + 1, j2], c[2] * 0.45 * Kc[k + 1, j2], alfa * 0.8)


@njit(cache=True, fastmath=True)
def _proy3(cam, x, y, z):
    rx, ry, rz = x - cam[0], y - cam[1], z - cam[2]
    xc = rx * cam[3] - rz * cam[4]
    zc = rx * cam[4] + rz * cam[3]
    if zc < 0.1:
        return 0.0, 0.0, zc
    return cam[6] + cam[5] * xc / zc, cam[7] - cam[5] * ry / zc, zc


@njit(cache=True, fastmath=True)
def trazo3(fb, cam, luz, x0, y0, z0, r0, x1, y1, z1, r1, c0r, c0g, c0b, c1r, c1g, c1b, brillo, alfa):
    """Cápsula 3D (garras, colmillos, bigotes, dedos). Radios en metros."""
    u0, v0, zc0 = _proy3(cam, x0, y0, z0)
    u1, v1, zc1 = _proy3(cam, x1, y1, z1)
    if zc0 < 0.1 or zc1 < 0.1:
        return
    p0 = r0 * cam[5] / zc0
    p1 = r1 * cam[5] / zc1
    k = (luz[7] + luz[6] * 0.55) * brillo
    R.capsula(fb, u0, v0, p0, u1, v1, p1, min(1.0, c0r * k), min(1.0, c0g * k), min(1.0, c0b * k), min(1.0, c1r * k), min(1.0, c1g * k), min(1.0, c1b * k), alfa)


@njit(cache=True, fastmath=True)
def esfera(fb, cam, luz, x, y, z, r, cr, cg, cb, brillo, alfa, rr, gg, bb2):
    """Bola sombreada con un brillo especular (ojos, nariz): disco oscuro + reflejo."""
    u, v, zc = _proy3(cam, x, y, z)
    if zc < 0.1:
        return
    p = r * cam[5] / zc
    k = (luz[7] + luz[6] * 0.4)
    R.disco(fb, u, v, p, p, 0.0, min(1.0, cr * k), min(1.0, cg * k), min(1.0, cb * k), alfa, 1.0)
    if brillo > 0.0 and p > 0.9:
        R.disco(fb, u - p * 0.30, v - p * 0.34, p * 0.26, p * 0.22, 0.0, rr, gg, bb2, alfa * brillo, 1.0)


# ------------------------------------------------------------------------------------------------ colores por región
def _suav(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def color_region(esp, nombre, sn, phi, rng=None):
    """Color base (r,g,b) en la coordenada de tubo sn (0..1 a lo largo) y ángulo phi (0 = arriba, π = abajo; sin>0 = izquierda)."""
    c = esp.col
    sn = np.asarray(sn, float)
    phi = np.asarray(phi, float)
    up = np.cos(phi)[..., None]
    lat = np.abs(np.sin(phi))[..., None]
    C = lambda k: np.array(c[k], float)
    if nombre == "espina":
        dors = _suav(up[..., 0], -0.05, 0.50)[..., None]
        belly = _suav(-up[..., 0], 0.28, 0.62)[..., None]
        base = C("flanco") * (1 - dors) + C("lomo") * dors
        base = base * (1 - belly) + C("vientre") * belly
        cuello = (_suav(sn, 0.55, 0.72) * (1 - belly[..., 0]))[..., None]
        base = base * (1 - cuello * 0.85) + C("cuello") * cuello * 0.85
        return base
    if nombre == "cabeza":
        base = C("cara") * np.ones_like(up)
        top = _suav(up[..., 0], 0.55, 0.95)[..., None]
        base = base * (1 - top * 0.65) + C("lomo") * top * 0.65
        mask = (_suav(lat[..., 0], 0.55, 0.85) * (1 - _suav(np.abs(up[..., 0] - 0.1), 0.35, 0.7)) * _suav(sn, 0.22, 0.34) * (1 - _suav(sn, 0.62, 0.78)))[..., None]
        base = base * (1 - mask) + C("antifaz") * mask
        hoc = _suav(sn, 0.80, 0.92)[..., None]
        base = base * (1 - hoc) + C("hocico") * hoc
        return base
    if nombre == "mandibula":
        return C("cara") * np.ones_like(up)
    if nombre == "cola":
        ring = (np.floor(sn * 9.0).astype(int) % 2 == 1) & (sn > 0.28) & (sn < 0.97)
        ring = ring[..., None].astype(float)
        base = C("cola") * (1 - ring) + C("anillo") * ring
        belly = _suav(-up[..., 0], 0.2, 0.7)[..., None]
        return base * (1 - 0.35 * belly) + C("vientre") * 0.35 * belly
    if nombre.startswith("pata"):
        ins = _suav(-lat[..., 0] * np.sign(np.sin(phi)) * (1 if nombre.endswith("i") else -1), 0.1, 0.9)[..., None] * 0.5
        return C("pata") * (1 - ins) + C("pata_in") * ins
    return C("lomo") * np.ones_like(up)


# ------------------------------------------------------------------------------------------------ animal
KCAP_PIE = 0.55      # brillo de la tapa de la punta de las zarpas
TAPA_INICIO = True   # tapas también en el arranque de cada tubo (sin ellas, el tubo abierto deja ver lo de atrás: «huevos» claros en las caderas)
HALO = 0.34          # opacidad del borde oscuro entre partes del animal (0 = apagado)


class Parte:
    pass


class Animal:
    NR = 14

    def __init__(self, esp=None, seed=1, densidad=None):
        self.esp = esp or Especie()
        self.rng = np.random.default_rng(seed)
        self.dens = densidad if densidad is not None else self.esp.pelo_dens
        self.pose = Pose()
        self.partes = {}
        self.t_ult = None
        self._construir_pelo()
        self.jig = {}

    # -------------------------------------------------- esqueleto → tubos (en el mundo)
    def _mw(self, pose):
        cy, sy = np.cos(pose.rumbo), np.sin(pose.rumbo)
        Ry = np.array([[cy, 0, -sy], [0, 1, 0], [sy, 0, cy]])
        cp, sp = np.cos(pose.pitch), np.sin(pose.pitch)
        Rz = np.array([[cp, -sp, 0], [sp, cp, 0], [0, 0, 1]])
        cr, sr = np.cos(pose.roll), np.sin(pose.roll)
        Rx = np.array([[1, 0, 0], [0, cr, -sr], [0, sr, cr]])
        return Ry @ Rz @ Rx

    def _tubos(self, pose, Mw, o):
        e = self.esp
        T = {}
        y0 = e.alto_base - pose.agacha
        # --- columna
        yaw = np.cumsum(pose.col_yaw)
        pit = np.cumsum(pose.col_pit)
        J = [np.array([0.0, y0, 0.0])]
        dirs = []
        for i in range(5):
            d = _dir(yaw[i], pit[i])
            dirs.append(d)
            J.append(J[-1] + d * e.seg[i])
        rump = J[0] - dirs[0] * e.rump
        pts, tp = _catmull([rump] + J, 26)
        ra = _interp1(e.esp_a * (1 + 0.020 * pose.respira), tp)
        rb = _interp1(e.esp_b * (1 + 0.030 * pose.respira), tp)
        T["espina"] = (pts, ra, rb, (0, 1, 0))
        # --- cabeza
        hy = yaw[4] + pose.cab_yaw
        hp = pit[4] + pose.cab_pit
        dh = _dir(hy, hp)
        upv = np.array([0.0, 1.0, 0.0]) - dh * dh[1]
        upv = upv / np.linalg.norm(upv)
        latv = np.cross(upv, dh)
        cr_, sr_ = np.cos(pose.cab_roll), np.sin(pose.cab_roll)
        upv, latv = upv * cr_ + latv * sr_, latv * cr_ - upv * sr_
        base = J[5]
        hp_pts = []
        for i in range(8):
            s = i / 7
            hp_pts.append(base + dh * e.cab_len * s - upv * (0.016 * e.e * s * s))
        T["cabeza"] = (np.array(hp_pts), e.cab_a, e.cab_b, tuple(upv))
        T["_head"] = (base, dh, upv, latv)
        # --- mandíbula
        hinge = base + dh * 0.035 * e.e - upv * 0.030 * e.e
        dj = dh * np.cos(pose.mand) - upv * np.sin(pose.mand)
        uj = upv * np.cos(pose.mand) + dh * np.sin(pose.mand)
        jl = 0.138 * e.e
        jp = np.array([hinge + dj * jl * (i / 5) for i in range(6)])
        T["mandibula"] = (jp, np.array([0.016, 0.019, 0.017, 0.014, 0.011, 0.008]) * e.e, np.array([0.020, 0.026, 0.023, 0.018, 0.013, 0.009]) * e.e, tuple(uj))
        T["_jaw"] = (hinge, dj, uj)
        # --- cola
        ty = np.pi + np.cumsum(pose.cola_yaw)
        tpp = np.cumsum(pose.cola_pit) - 0.12
        cp_ = [J[0] - dirs[0] * e.rump * 0.4 + np.array([0, 0.012 * e.e, 0])]
        for i in range(6):
            cp_.append(cp_[-1] + _dir(ty[i], tpp[i]) * (e.cola_len / 6))
        cpts, ct = _catmull(cp_, 14)
        T["cola"] = (cpts, _interp1(e.cola_a, ct), _interp1(e.cola_b, ct), (0, 1, 0))
        T["_J"] = (np.array(J), dirs)
        # --- patas (IK) – se rellenan en _patas()
        out = {}
        for k, v in T.items():
            if k.startswith("_"):
                out[k] = v
                continue
            pts_, a_, b_, up_ = v
            if k in ("espina", "cabeza"):
                pts_, a_, b_ = _con_tapas(pts_, a_, b_, ini=(k == "cabeza"), fin=(k == "espina"))
            out[k] = tubo(pts_, a_, b_, up_)
        # patas
        sp_ = out["espina"]
        patas = []
        for i in range(4):
            lado = 1.0 if e.pata_z[i] > 0 else -1.0
            xk = e.pata_x[i]
            # estación del tubo de la columna cuya x (en el marco del animal) es la más cercana
            k = int(np.argmin(np.abs(sp_["C"][:, 0] - xk)))
            Hip = sp_["C"][k] + sp_["L"][k] * lado * sp_["B"][k] * 0.80 - sp_["U"][k] * sp_["A"][k] * 0.38
            patas.append((Hip, lado, k))
        out["_patas"] = patas
        return self._a_mundo(out, Mw, o)

    def _a_mundo(self, d, Mw, o):
        r = {}
        for k, v in d.items():
            if k in ("_patas",):
                r[k] = [(Mw @ h + o, lado, kk) for (h, lado, kk) in v]
            elif k == "_head":
                b, dh, up, lat = v
                r[k] = (Mw @ b + o, Mw @ dh, Mw @ up, Mw @ lat)
            elif k == "_jaw":
                h, dj, uj = v
                r[k] = (Mw @ h + o, Mw @ dj, Mw @ uj)
            elif k == "_J":
                J, dirs = v
                r[k] = (J @ Mw.T + o, [Mw @ d_ for d_ in dirs])
            else:
                r[k] = dict(C=v["C"] @ Mw.T + o, T=v["T"] @ Mw.T, U=v["U"] @ Mw.T, L=v["L"] @ Mw.T, A=v["A"], B=v["B"])
        return r

    # -------------------------------------------------- patas con cinemática inversa
    def _pata(self, Hip, F, l1, l2, polo, r, foot_yaw, e, elev=0.0):
        """Rodilla por IK de 2 huesos. → tubo de la pata (hip→rodilla→tobillo) y pie (tobillo→dedos)."""
        v = F - Hip
        d = np.linalg.norm(v)
        dmax = l1 + l2 - 1e-3
        dmin = abs(l1 - l2) + 1e-3
        if d > dmax:
            F = Hip + v / d * dmax
            v = F - Hip
            d = dmax
        dirv = v / max(d, 1e-9)
        a = (l1 * l1 - l2 * l2 + d * d) / (2 * d)
        h = np.sqrt(max(l1 * l1 - a * a, 0.0))
        perp = polo - dirv * (polo @ dirv)
        perp = perp / max(np.linalg.norm(perp), 1e-9)
        K = Hip + dirv * a + perp * h
        pts, tp = _catmull([Hip, K, F], 10)
        rad = _interp1([r, r * 0.80, r * 0.56], tp)
        tb = tubo(pts, rad, rad * 1.04, (0, 1, 0))
        # pie: del tobillo hacia adelante (en la dirección del pie)
        fd = np.array([np.cos(foot_yaw), 0.0, np.sin(foot_yaw)])
        tip = F + fd * e.pie_largo + np.array([0, -0.004 * e.e, 0])
        fpts = np.array([F + np.array([0, 0.012 * e.e, 0]) - fd * 0.008 * e.e, F + fd * e.pie_largo * 0.45, tip])
        pie = tubo(fpts, np.array([0.014, 0.0105, 0.0065]) * e.e, np.array([0.016, 0.022, 0.020]) * e.e, (0, 1, 0))
        return tb, pie, K, fd

    def tubos_mundo(self, pose):
        e = self.esp
        Mw = self._mw(pose)
        o = np.array([pose.pos[0], pose.pos[1], pose.pos[2]])
        d = self._tubos(pose, Mw, o)
        # patas
        names = ("pata_di", "pata_dd", "pata_ti", "pata_td")
        pie_tubos = []
        for i in range(4):
            Hip, lado, k = d["_patas"][i]
            F = np.array(pose.patas[i] if pose.patas is not None else self._pie_reposo(i, Mw, o), float)
            F = F + np.array([0, pose.pata_alt[i], 0])
            polo = Mw @ np.array([-0.45, 0.35, lado * 1.0])
            tb, pie, K, fd = self._pata(Hip, F, e.pata_l1[i], e.pata_l2[i], polo, e.pata_r[i], (pose.pie_yaw[i] if pose.pie_yaw is not None else pose.rumbo - lado * 0.35), e)
            d[names[i]] = tb
            d["_pie%d" % i] = (pie, F, fd)
            pie_tubos.append(pie)
        for i in range(4):
            d["pie%d" % i] = d["_pie%d" % i][0]
        return d

    def _pie_reposo(self, i, Mw, o):
        e = self.esp
        lado = 1.0 if e.pata_z[i] > 0 else -1.0
        x = e.pata_x[i] + (0.020 * e.e if i < 2 else -0.002 * e.e)
        z = lado * (abs(e.pata_z[i]) + e.sprawl * 0.80)
        return Mw @ np.array([x, 0.0, z]) + o

    # -------------------------------------------------- pelo
    _PARTES_PELO = (("espina", -1, "espina", 1.0), ("cabeza", -1, "cabeza", 1.35), ("mandibula", 1, "mandibula", 1.0), ("cola", 1, "cola", 0.9),
                    ("pata_di", 1, "pata", 0.9), ("pata_dd", 1, "pata", 0.9), ("pata_ti", 1, "pata", 0.9), ("pata_td", 1, "pata", 0.9),
                    ("pie0", 1, "pata", 0.7), ("pie1", 1, "pata", 0.7), ("pie2", 1, "pata", 0.7), ("pie3", 1, "pata", 0.7))

    def _largo_pelo(self, nombre, base, sn):
        sn = np.asarray(sn)
        if nombre == "espina":
            ruff = _suav(sn, 0.55, 0.80) * 1.0
            return base * (1 + 0.55 * ruff) * (1 - 0.2 * _suav(sn, 0.0, 0.1))
        if nombre == "cabeza":
            return base * (1 - 0.65 * _suav(sn, 0.62, 0.97)) * (1 + 0.5 * (1 - _suav(sn, 0.0, 0.35)))
        if nombre == "cola":
            return base * (1 + 0.5 * _suav(sn, 0.1, 0.9))
        return base * np.ones_like(sn)

    def _construir_pelo(self):
        e = self.esp
        d = self.tubos_mundo(self._pose_reposo())
        NR = self.NR
        rng = self.rng
        self.partes = {}
        total = 0
        for nombre, flujo, tipo, mult in self._PARTES_PELO:
            tb = d[nombre]
            C, A, B = tb["C"], tb["A"], tb["B"]
            M = len(C)
            per = 2 * np.pi * np.sqrt((A ** 2 + B ** 2) / 2)
            ds = np.linalg.norm(np.diff(C, axis=0), axis=1)
            w = 0.5 * (per[:-1] + per[1:]) * ds
            area_cm2 = w.sum() * 1e4
            n = int(area_cm2 * self.dens * mult)
            if n < 20:
                n = 20
            cdf = np.cumsum(w) / w.sum()
            seg = np.searchsorted(cdf, rng.random(n))
            s = np.minimum(seg + rng.random(n), M - 1 - 1e-3)
            phi = rng.random(n) * 2 * np.pi
            sn = s / (M - 1)
            P = Parte()
            P.nombre, P.n, P.flujo = nombre, n, flujo
            P.rs, P.rphi = s.astype(np.float64), phi.astype(np.float64)
            base_len = e.pelo_largo.get(tipo if tipo in e.pelo_largo else "pata", 0.01)
            L = self._largo_pelo(tipo if tipo != "pata" else "pata", base_len, sn) * (0.72 + 0.56 * rng.random(n))
            guard = rng.random(n) < 0.06
            L = np.where(guard, L * 1.25, L)
            P.par = np.zeros((n, 5))
            kk = 160 + 380 * rng.random(n)
            zeta = 0.10 + 0.18 * rng.random(n)
            P.par[:, 0], P.par[:, 1] = kk, 2 * zeta * np.sqrt(kk)
            P.par[:, 2] = 0.45 + 0.50 * rng.random(n)
            P.par[:, 3] = rng.random(n)
            P.par[:, 4] = L
            nombre_col = "pata_i" if nombre.startswith("pata_") and nombre.endswith("i") else ("pata_d" if nombre.startswith("pata_") else tipo)
            if nombre.startswith("pie"):
                nombre_col = "pata"
            col = color_region(e, nombre_col, sn, phi)
            fpie = 0.70 if nombre.startswith("pie") else 1.0                   # las zarpas más oscuras que la pata (como en el dibujo de referencia); si no, se leían como «huevos» claros
            col = col * fpie
            jit = 0.86 + 0.28 * rng.random((n, 1))
            col = col * jit
            col = np.where(guard[:, None], col * 0.78, col)
            P.rcol = np.clip(col, 0, 1).astype(np.float64)
            P.rrad = (e.pelo_rad * (0.70 + 0.60 * rng.random(n)) * (0.75 if tipo in ("cabeza", "pata", "mandibula") else 1.0)).astype(np.float64)
            P.dloc = np.zeros((n, 3))
            P.dloc[:, 0] = flujo * (0.88 + 0.12 * rng.standard_normal(n))
            P.dloc[:, 1] = 0.44 + 0.10 * rng.standard_normal(n)
            P.dloc[:, 2] = 0.16 * rng.standard_normal(n)
            P.P = np.zeros((n, 3)); P.N = np.zeros((n, 3)); P.Tg = np.zeros((n, 3))
            P.P1 = np.zeros((n, 3)); P.P2 = np.zeros((n, 3)); P.O = np.zeros((n, 3)); P.V = np.zeros((n, 3))
            # color de subpelo (malla): mismo mapa, más oscuro
            sj = np.linspace(0, 1, M)[:, None] * np.ones((1, NR))
            pj = np.ones((M, 1)) * (2 * np.pi * np.arange(NR) / NR)[None, :]
            P.colvert = np.ascontiguousarray(np.clip(color_region(e, nombre_col, sj, pj) * (0.88 if tipo == "pata" else 0.66) * fpie, 0, 1), np.float64)         # piel de patas más clara: con poco pelo a la vista se leía como un «agujero negro»
            P.colhalo = np.ascontiguousarray(P.colvert * 0.30, np.float64)          # contorno oscuro suave de la parte (oclusión entre partes)
            P.area_cm2 = area_cm2
            self.partes[nombre] = P
            total += n
        self.n_pelos = total
        self.primero = True

    def _pose_reposo(self):
        p = Pose()
        p.patas = None
        return p

    # -------------------------------------------------- actualización por cuadro
    def actualizar(self, pose, dt, viento, t):
        self.pose = pose
        d = self.tubos_mundo(pose)
        self.d = d
        reset = self.primero or dt <= 0 or dt > 0.25
        for nombre, P in self.partes.items():
            tb = d[nombre]
            PL.raices(np.ascontiguousarray(tb["C"]), np.ascontiguousarray(tb["T"]), np.ascontiguousarray(tb["U"]), np.ascontiguousarray(tb["L"]),
                      np.ascontiguousarray(tb["A"]), np.ascontiguousarray(tb["B"]), P.rs, P.rphi, P.P, P.N, P.Tg)
            if reset:
                P.P1[:] = P.P
                P.P2[:] = P.P
                P.O[:] = 0
                P.V[:] = 0
            else:
                PL.dinamica(P.P, P.P1, P.P2, P.O, P.V, P.par, dt, viento, t, pose.sacudida, 3)
                P.P2[:] = P.P1
                P.P1[:] = P.P
        self.primero = False
        self.t_ult = t

    def sombras(self):
        """Puntos y radios del cuerpo para la sombra proyectada y el contacto con el suelo."""
        d = self.d
        pts, rad = [], []
        for nombre, paso in (("espina", 3), ("cola", 3), ("cabeza", 3), ("pata_di", 4), ("pata_dd", 4), ("pata_ti", 4), ("pata_td", 4)):
            tb = d[nombre]
            for k in range(0, len(tb["C"]), paso):
                pts.append(tb["C"][k])
                rad.append(float(max(tb["A"][k], tb["B"][k])) * (1.0 if nombre in ("espina", "cola", "cabeza") else 0.8))
        for i in range(4):
            F = d["_pie%d" % i][1]
            pts.append(F)
            rad.append(0.028 * self.esp.e)
        P = np.array(pts)
        R_ = np.array(rad)
        bajo = (P[:, 1] - R_) < 0.10 * self.esp.e
        return P, R_, bajo

    # -------------------------------------------------- dibujo
    def z_cam(self, camv):
        C = self.d["espina"]["C"].mean(0)
        rx, rz = C[0] - camv[0], C[2] - camv[2]
        return float(rx * camv[4] + rz * camv[3])

    def _cuerpo(self, nombre):
        tb = self.d[nombre]
        return [np.ascontiguousarray(tb[k], np.float64) for k in ("C", "T", "U", "L", "A", "B")]

    def dibujar(self, fb, camv, luz, viento, t):
        e = self.esp
        d = self.d
        # orden de pintor de las partes por distancia a la cámara; cada pie va justo después de su pata (si no, a veces queda debajo de ella)
        def zc(nombre):
            C = d[nombre]["C"].mean(0)
            return (C[0] - camv[0]) * camv[4] + (C[2] - camv[2]) * camv[3]
        zcen = zc("espina")
        pata_de = {"pie0": "pata_di", "pie1": "pata_dd", "pie2": "pata_ti", "pie3": "pata_td"}
        clave = {n: (zc(pata_de[n]) - 1e-3 if n in pata_de else zc(n)) for n in self.partes}
        orden = sorted(self.partes.keys(), key=lambda n: -clave[n])
        # tono por profundidad: las patas del lado lejano van más oscuras (en sombra) y las cercanas un poco más claras → se distinguen del cuerpo
        un = 0.07 * e.e
        tono = {}
        for n in self.partes:
            if n.startswith("pata_") or n.startswith("pie"):
                rel = (clave[n] - zcen) / un
                tono[n] = 1.0 - 0.24 * float(np.clip(rel, 0.0, 1.0)) + 0.12 * float(np.clip(-rel, 0.0, 1.0))
            else:
                tono[n] = 1.0
        # distancia → densidad de hebras mostradas
        zA = max(0.25, self.z_cam(camv))
        pxcm = 0.01 * camv[5] / zA                    # px por cm en el animal
        dens_px = self.dens / max(pxcm * pxcm, 1e-6)  # hebras por px²
        paso = int(np.clip(np.floor(dens_px / 1.4), 1, 16))
        copias = 1
        if dens_px < 0.09:
            copias = 3
        elif dens_px < 0.25:
            copias = 2
        esc_r = float(np.clip(np.sqrt(paso) * (1.0 if copias == 1 else 1.0), 1.0, 3.2))
        erect = float(self.pose.erizado)
        pintada_cabeza = False
        for nombre in orden:
            P = self.partes[nombre]
            C, T, U, L, A, B = self._cuerpo(nombre)
            kt = tono[nombre]
            tp = 3 if (nombre == "espina" or TAPA_INICIO) else 2
            if HALO > 0.0:                                     # borde oscuro suave alrededor de la parte: separa patas, cabeza y cuerpo cuando se superponen
                ah = HALO * (0.55 if nombre == "espina" else 1.0)
                malla(fb, camv, luz, C, T, U, L, A * 1.10 + 0.004 * e.e, B * 1.10 + 0.004 * e.e, P.colhalo * kt, ah, 0, 0.55)
            malla(fb, camv, luz, C, T, U, L, A, B, P.colvert if kt == 1.0 else np.ascontiguousarray(P.colvert * kt), 1.0, tp, (0.62 if nombre in ("espina", "cola", "cabeza", "mandibula") else (KCAP_PIE if nombre.startswith("pie") else 0.80)))
            PL.dibujar_pelos(fb, camv, luz, P.P, P.N, P.Tg, P.O, P.par[:, 4], P.rcol if kt == 1.0 else np.ascontiguousarray(P.rcol * kt), P.rrad, P.par, P.dloc, erect, paso, esc_r, 0.92, copias)
            if nombre == "cabeza":
                self._cara(fb, camv, luz, t, viento)
            if nombre.startswith("pie"):
                self._garras(fb, camv, luz, int(nombre[-1]))
        self._bigotes(fb, camv, luz, t, viento)

    def _cara(self, fb, camv, luz, t, viento):
        e = self.esp
        b, dh, up, lat = self.d["_head"]
        k = e.e
        def Hp(x, y, z):
            return b + dh * (x * k) + up * (y * k) + lat * (z * k)
        pose = self.pose
        for lado in (1.0, -1.0):
            # ojo: anillo oscuro + globo + brillo
            c = Hp(0.108, 0.022, 0.0345 * lado)
            esfera(fb, camv, luz, c[0], c[1], c[2], 0.0098 * k, 0.16, 0.11, 0.09, 0.0, 0.95, 0, 0, 0)
            esfera(fb, camv, luz, c[0], c[1], c[2], 0.0072 * k, 0.03, 0.025, 0.025, 1.0, 1.0, 0.95, 0.93, 0.86)
            if pose.ojos < 0.9:
                cc = e.col["cara"]
                esfera(fb, camv, luz, c[0], c[1] + 0.0016 * k * (1 - pose.ojos), c[2], 0.0078 * k * (1 - 0.15 * pose.ojos), cc[0] * 0.8, cc[1] * 0.78, cc[2] * 0.7, 0.0, 1.0, 0, 0, 0)
            # oreja pequeña
            e0 = Hp(0.060, 0.040, 0.040 * lado)
            e1 = Hp(0.056 + 0.0 * pose.oreja[0 if lado > 0 else 1], 0.062 + 0.006 * pose.oreja[0 if lado > 0 else 1], 0.052 * lado)
            cc = e.col["lomo"]
            trazo3(fb, camv, luz, e0[0], e0[1], e0[2], 0.0150 * k, e1[0], e1[1], e1[2], 0.0080 * k, cc[0] * 0.80, cc[1] * 0.76, cc[2] * 0.72, cc[0] * 0.95, cc[1] * 0.90, cc[2] * 0.84, 0.7, 1.0)
            ci = e.col["cara"]
            trazo3(fb, camv, luz, e0[0] + up[0] * 0.002 * k, e0[1] + up[1] * 0.002 * k, e0[2] + up[2] * 0.002 * k, 0.0062 * k, e1[0], e1[1], e1[2], 0.0030 * k, ci[0] * 0.36, ci[1] * 0.28, ci[2] * 0.24, ci[0] * 0.46, ci[1] * 0.34, ci[2] * 0.28, 0.4, 0.85)
            # colmillo
            t0_ = Hp(0.150, -0.020, 0.021 * lado)
            t1_ = Hp(0.153, -0.043 - 0.02 * pose.mand, 0.022 * lado)
            ce = e.col["colmillo"]
            trazo3(fb, camv, luz, t0_[0], t0_[1], t0_[2], 0.0034 * k, t1_[0], t1_[1], t1_[2], 0.0008 * k, ce[0], ce[1], ce[2], ce[0], ce[1], ce[2], 1.05, 1.0)
        # nariz
        n = Hp(0.186, -0.002, 0.0)
        cn = e.col["nariz"]
        esfera(fb, camv, luz, n[0], n[1], n[2], 0.0125 * k, cn[0], cn[1], cn[2], 0.8, 1.0, 0.9, 0.88, 0.80)
        # línea de la boca
        m0 = Hp(0.050, -0.022, 0.034)
        m1 = Hp(0.178, -0.013 - 0.006 * pose.mand, 0.014)
        m0b = Hp(0.050, -0.022, -0.034)
        m1b = Hp(0.178, -0.013 - 0.006 * pose.mand, -0.014)
        trazo3(fb, camv, luz, m0[0], m0[1], m0[2], 0.0011 * k, m1[0], m1[1], m1[2], 0.0009 * k, 0.18, 0.11, 0.09, 0.18, 0.11, 0.09, 1.0, 0.85)
        trazo3(fb, camv, luz, m0b[0], m0b[1], m0b[2], 0.0011 * k, m1b[0], m1b[1], m1b[2], 0.0009 * k, 0.18, 0.11, 0.09, 0.18, 0.11, 0.09, 1.0, 0.85)

    def _bigotes(self, fb, camv, luz, t, viento):
        e = self.esp
        b, dh, up, lat = self.d["_head"]
        k = e.e
        rng = np.random.default_rng(5)
        for lado in (1.0, -1.0):
            for i in range(6):
                ya = (0.30 + 0.16 * i) * lado
                pa = (-0.15 + 0.07 * (i % 3))
                L0 = (0.065 + 0.03 * rng.random()) * k
                base = b + dh * (0.158 * k) + up * (-0.008 * k + 0.004 * k * (i % 3)) + lat * (0.020 * k * lado)
                dirv = dh * np.cos(ya) * np.cos(pa) + lat * np.sin(ya) * lado * np.cos(pa) * (1 if lado > 0 else 1) + up * np.sin(pa)
                dirv = dirv / np.linalg.norm(dirv)
                ph = rng.random()
                sway = 0.010 * k * np.sin(6.2832 * (1.6 * t + ph)) + 0.006 * k * self.pose.bigotes * np.sin(6.2832 * (7.0 * t + ph))
                p1 = base + dirv * L0 * 0.5 + up * (-0.006 * k)
                p2 = base + dirv * L0 + up * (-0.016 * k + sway) + lat * (sway * 0.6)
                trazo3(fb, camv, luz, base[0], base[1], base[2], 0.00040 * k, p1[0], p1[1], p1[2], 0.00032 * k, 0.88, 0.82, 0.68, 0.88, 0.82, 0.68, 1.1, 0.9)
                trazo3(fb, camv, luz, p1[0], p1[1], p1[2], 0.00032 * k, p2[0], p2[1], p2[2], 0.00018 * k, 0.88, 0.82, 0.68, 0.95, 0.90, 0.78, 1.1, 0.85)

    def _garras(self, fb, camv, luz, i):
        e = self.esp
        pie, F, fd = self.d["_pie%d" % i]
        k = e.e
        side = np.cross(np.array([0.0, 1.0, 0.0]), fd)
        tip = pie["C"][-1]
        cp = tuple(0.74 * c for c in e.col["pata"])                # dedos más oscuros que la pata (con el color nuevo de la pata se veían como «píldoras» claras en los primeros planos)
        cg = e.col["garra"]
        for j in range(5):
            off = (j - 2) * 0.0125 * k
            ang = (j - 2) * 0.16
            dirj = fd * np.cos(ang) + side * np.sin(ang)
            base = pie["C"][1] + side * off * 0.5
            punta = base + dirj * (0.034 * k) + np.array([0, -0.001, 0]) + side * off * 0.45
            trazo3(fb, camv, luz, base[0], base[1], base[2], 0.0066 * k, punta[0], punta[1], punta[2], 0.0050 * k, cp[0], cp[1], cp[2], cp[0], cp[1], cp[2], 1.0, 1.0)
            uña = punta + dirj * (0.013 * k) + np.array([0, -0.0032 * k, 0])
            trazo3(fb, camv, luz, punta[0], punta[1], punta[2], 0.0034 * k, uña[0], uña[1], uña[2], 0.0006 * k, cg[0], cg[1], cg[2], cg[0] * 1.2, cg[1] * 1.2, cg[2] * 1.2, 1.0, 1.0)
