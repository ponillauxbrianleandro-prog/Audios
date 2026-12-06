#!/usr/bin/env python3
"""Científicos como bustos 3D humanos (Blender/Cycles por `bpy`, entorno .venv_bpy). Todo generado por código.

Cabeza: campo de distancia (cráneo, frente, pómulos, mandíbula, mentón, nariz con alas y fosas, labios, orejas, cuencas de los ojos) → marching cubes → malla con piel
(subsurface), color por región (labios, rubor, ojeras, barba cerrada), poros y arrugas en relieve. Ojos con esclera, iris, pupila y córnea brillante; párpados que cierran
(parpadeo, entrecerrar); cejas e cabello en hebras (Hair Curves); anteojos con lentes de vidrio; ropa con cuello/capucha/bolsillos; sombrero.
Expresión = parámetros (mandíbula, sonrisa, cejas, párpados, mirada, giro de cabeza). Se pre-renderiza un ATLAS por persona (expresión × boca × parpadeo) y
`cientificos.busto()` elige el sprite según estado (ver `atlas_dir`).

  .venv_bpy/bin/python cientificos_3d.py prueba <persona> <salida.png>     # hoja de expresiones
  .venv_bpy/bin/python cientificos_3d.py atlas [persona ...]               # pre-render completo (assets/cientificos3d/)
Unidades: centímetros (x derecha, y arriba, z hacia el espectador).
"""
import math
import os
import sys
import time
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
ATLAS = AQUI.parent.parent / "assets" / "cientificos3d"


# ============================================================================================ personas (sin parecido calcado: caricaturas realistas)
def C(r, g, b):
    return (r / 255.0, g / 255.0, b / 255.0)


PERSONAS = {
    # ancho, largo, mandíbula, nariz, ceja, mejilla, labio, oreja, edad, mentón
    "Abdala": dict(piel=C(226, 170, 132), pelo=C(70, 44, 30), estilo="ondas_atras", barba=C(92, 64, 48), barba_tipo="corta", bigote=False, anteojos="redondos",
                   marco=C(120, 62, 36), iris=C(92, 62, 34), ropa=C(112, 128, 74), ropa2=C(84, 100, 54), camisa=C(236, 210, 150), prenda="chaleco",
                   w=1.00, L=1.00, jaw=0.96, nariz=1.00, ceja=1.00, mejilla=1.00, labio=1.00, oreja=1.00, edad=0.35, menton=1.0, cejas=C(62, 40, 28)),
    "Gaetano": dict(piel=C(206, 150, 112), pelo=C(52, 30, 22), estilo="rulos", barba=C(58, 34, 26), barba_tipo="llena", bigote=True, anteojos=None,
                    marco=None, iris=C(70, 44, 26), ropa=C(60, 92, 142), ropa2=C(42, 66, 108), camisa=C(236, 214, 160), prenda="capucha",
                    w=0.97, L=0.98, jaw=1.04, nariz=0.95, ceja=1.05, mejilla=1.00, labio=1.10, oreja=0.95, edad=0.15, menton=1.05, cejas=C(48, 28, 20)),
    "Smith": dict(piel=C(214, 150, 108), pelo=C(168, 148, 118), estilo="corto", barba=C(176, 156, 124), barba_tipo="canosa", bigote=True, anteojos=None,
                  marco=None, iris=C(84, 120, 150), ropa=C(190, 150, 80), ropa2=C(150, 112, 54), camisa=C(222, 188, 110), prenda="safari", sombrero="safari",
                  w=1.06, L=1.02, jaw=1.12, nariz=1.10, ceja=1.15, mejilla=1.05, labio=0.9, oreja=1.10, edad=0.75, menton=1.1, cejas=C(150, 126, 96)),
    "Rubidge": dict(piel=C(234, 178, 142), pelo=C(228, 206, 160), estilo="calvo_lados", barba=None, barba_tipo=None, bigote=True, anteojos="rectos",
                    marco=C(74, 52, 62), iris=C(96, 130, 150), ropa=C(124, 56, 62), ropa2=C(92, 38, 48), camisa=C(230, 220, 186), prenda="cardigan",
                    w=1.02, L=1.04, jaw=0.90, nariz=1.08, ceja=0.9, mejilla=0.9, labio=0.85, oreja=1.15, edad=0.90, menton=0.95, cejas=C(214, 190, 146)),
    "Owen": dict(piel=C(232, 186, 150), pelo=C(76, 52, 40), estilo="largo_ondas", barba=None, barba_tipo=None, bigote=False, anteojos=None,
                 marco=None, iris=C(70, 80, 70), ropa=C(60, 42, 54), ropa2=C(42, 28, 38), camisa=C(238, 224, 186), prenda="levita",
                 w=0.98, L=1.12, jaw=0.88, nariz=1.12, ceja=1.10, mejilla=0.85, labio=0.8, oreja=0.95, edad=0.70, menton=0.95, cejas=C(64, 44, 34)),
}

EXPRESIONES = {   # boca (apertura base 0..1), sonrisa (-1..1), ceja_sube, ceja_frunce (+ baja la parte interna; - preocupado), parpado (1 normal, >1 muy abierto, <1 entornado), mirada (x,y), giro, ladeo
    "neutral": dict(sonrisa=0.18, ceja_sube=0.0, ceja_frunce=0.0, parpado=1.0, mirada=(0.0, 0.0), giro=0.20, ladeo=0.0, boca=0.0),
    "sonrisa": dict(sonrisa=0.95, ceja_sube=0.22, ceja_frunce=-0.1, parpado=0.80, mirada=(0.05, 0.0), giro=0.16, ladeo=0.04, boca=0.10),
    "serio": dict(sonrisa=-0.35, ceja_sube=-0.05, ceja_frunce=0.65, parpado=0.92, mirada=(0.0, 0.0), giro=0.24, ladeo=0.0, boca=0.0),
    "concentrado": dict(sonrisa=-0.10, ceja_sube=0.0, ceja_frunce=0.85, parpado=0.68, mirada=(0.15, -0.35), giro=0.30, ladeo=-0.03, boca=0.0),
    "asombro": dict(sonrisa=0.10, ceja_sube=0.95, ceja_frunce=-0.45, parpado=1.28, mirada=(0.0, 0.05), giro=0.14, ladeo=0.0, boca=0.50),
    "burlon": dict(sonrisa=0.60, ceja_sube=0.35, ceja_frunce=0.0, parpado=0.82, mirada=(0.30, 0.10), giro=0.18, ladeo=0.07, boca=0.0, ceja_asim=0.8),
    "indignado": dict(sonrisa=-0.75, ceja_sube=0.0, ceja_frunce=1.0, parpado=0.95, mirada=(0.0, 0.0), giro=0.26, ladeo=-0.02, boca=0.45),
    "duda": dict(sonrisa=-0.12, ceja_sube=0.30, ceja_frunce=0.30, parpado=0.95, mirada=(-0.25, 0.10), giro=0.22, ladeo=0.06, boca=0.0, ceja_asim=0.6),
}
BOCA_NIVELES = (0.0, 0.5, 1.0)
SOLO_PERSONA = {"burlon": {"Owen"}, "indignado": {"Owen"}}          # expresiones que solo usa Owen (guion: «burlon», «indignado»)


# ============================================================================================ campo de distancia
def sd_sph(P, c, r):
    return np.linalg.norm(P - np.asarray(c, np.float32), axis=-1) - r


def sd_ell(P, c, r):
    r = np.asarray(r, np.float32)
    q = (P - np.asarray(c, np.float32)) / r
    k0 = np.linalg.norm(q, axis=-1)
    k1 = np.linalg.norm(q / r, axis=-1)
    return k0 * (k0 - 1.0) / np.maximum(k1, 1e-6)


def sd_cap(P, a, b, r):
    a, b = np.asarray(a, np.float32), np.asarray(b, np.float32)
    pa, ba = P - a, b - a
    h = np.clip((pa @ ba) / float(ba @ ba), 0, 1)
    return np.linalg.norm(pa - ba * h[..., None], axis=-1) - r


def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b * (1 - h) + a * h - k * h * (1 - h)


def smax(a, b, k):
    return -smin(-a, -b, k)


def poli(P, pts, rs, k=0.5):
    """Cadena de cápsulas suavizadas a lo largo de una polilínea (radio fijo o lista)."""
    d = None
    for i in range(len(pts) - 1):
        r = rs[i] if hasattr(rs, "__len__") else rs
        c = sd_cap(P, pts[i], pts[i + 1], r)
        d = c if d is None else smin(d, c, k)
    return d


def rot_x(P, ang, centro):
    """Rota los puntos P alrededor del eje x que pasa por `centro` (para la mandíbula)."""
    c, s = math.cos(ang), math.sin(ang)
    Q = P - np.asarray(centro, np.float32)
    y = Q[..., 1] * c - Q[..., 2] * s
    z = Q[..., 1] * s + Q[..., 2] * c
    return np.stack([Q[..., 0], y, z], -1) + np.asarray(centro, np.float32)


def rejilla(lo, hi, vox):
    xs = np.arange(lo[0], hi[0], vox, dtype=np.float32)
    ys = np.arange(lo[1], hi[1], vox, dtype=np.float32)
    zs = np.arange(lo[2], hi[2], vox, dtype=np.float32)
    P = np.stack(np.meshgrid(xs, ys, zs, indexing="ij"), -1)
    return P, (xs[0], ys[0], zs[0])


BISAGRA = (0.0, -3.2, -0.2)          # eje de la mandíbula


def sdf_cabeza(P, p, e):
    """Piel de la cabeza y el cuello. Devuelve el campo de distancia. p = persona, e = expresión (sonrisa, abre…)."""
    w, L, jw, nz, br, ck, lp, ea, ag, ch = (p[k] for k in ("w", "L", "jaw", "nariz", "ceja", "mejilla", "labio", "oreja", "edad", "menton"))
    sm_, op = e["sonrisa"], e["abre"]
    Q = P.copy()
    Q[..., 0] = np.abs(P[..., 0])
    # --- parte superior
    d = sd_ell(Q, (0, 2.2, -0.8), (7.5 * w, 9.4 * L, 8.8))                                     # cráneo
    d = smin(d, sd_ell(Q, (0, -1.6, 2.0), (6.7 * w, 8.4 * L, 6.9)), 3.2)                        # cara
    d = smin(d, sd_ell(Q, (0, 5.8, 3.0), (6.0 * w, 4.6, 4.6)), 2.4)                             # frente
    d = smin(d, sd_sph(Q, (5.1 * w, -2.6 + 0.9 * sm_, 5.6), 2.5 * ck), 2.4)                      # pómulos
    d = smin(d, sd_cap(Q, (0.0, 2.7, 7.7), (5.4 * w, 2.9, 6.1), 1.15 * br), 1.3)                 # arco de la ceja
    d = smin(d, sd_cap(Q, (0.0, 2.9, 7.6), (0.0, 1.0, 7.8), 1.35 * br), 0.9)                      # entrecejo
    # nariz: puente, punta, alas
    d = smin(d, poli(Q, [(0, 1.1, 7.7), (0, -0.9, 8.8), (0, -2.5, 9.9 * nz ** 0.3)], [0.95, 1.05 * nz, 1.20 * nz], 0.6), 0.9)
    d = smin(d, sd_sph(Q, (0.0, -3.5, 10.2 * nz ** 0.3), 1.40 * nz), 0.9)
    d = smin(d, sd_sph(Q, (1.55 * nz, -3.5, 9.0), 1.0 * nz), 0.7)
    d = smax(d, -sd_ell(Q, (0.75, -4.3, 9.2), (0.55, 0.38, 0.9)), 0.25)                          # fosas
    # orejas
    d = smin(d, sd_ell(Q, (7.5 * w, -0.2, -0.6), (0.9 * ea, 3.1 * ea, 2.1 * ea)), 0.9)
    # labio superior (esquinas suben con la sonrisa)
    lab_up = poli(Q, [(3.3, -6.9 + 1.3 * sm_, 6.9), (1.6, -6.35, 8.05), (0.0, -6.2, 8.35)], 0.80 * lp, 0.3)
    d = smin(d, lab_up, 0.6)
    # --- mandíbula (rota con la apertura)
    ang = 0.42 * op
    R = rot_x(Q, -ang, BISAGRA)                                                                   # coordenadas del hueso móvil
    dl = sd_ell(R, (0, -7.4, 1.4), (5.7 * jw * w, 4.9, 6.2))
    dl = smin(dl, sd_sph(R, (0, -11.8, 5.2 * ch ** 0.3), 3.0 * ch), 2.4)
    dl = smin(dl, sd_cap(R, (6.0 * jw * w, -4.4, -1.4), (3.7 * jw, -10.6, 3.9), 2.3), 1.6)
    lab_lo = poli(R, [(2.9, -6.95 + 1.0 * sm_, 6.8), (1.4, -7.85, 7.9), (0.0, -8.05, 8.1)], 0.90 * lp, 0.3)
    dl = smin(dl, lab_lo, 0.6)
    d = smin(d, dl, 0.9 if op < 0.05 else 0.35)
    # surco entre los labios (cerrado) y comisuras
    abierto = max(op, 0.0)
    ranura = sd_ell(Q, (0.0, -6.95 + 0.1 * sm_, 8.2), (3.5, 0.10 + 0.2 * abierto, 1.7))
    if abierto < 0.04:
        d = smax(d, -ranura, 0.10)
    d = smax(d, -sd_sph(Q, (3.15, -6.95 + 0.75 * sm_, 7.4), 0.55 * abs(sm_)), 0.35) if abs(sm_) > 0.05 else d
    # pliegues: nasolabial, ojeras (por edad y sonrisa)
    k_fold = 0.18 + 0.30 * ag + 0.22 * max(sm_, 0)
    d = smax(d, -sd_cap(Q, (2.2, -3.6, 9.1), (4.0, -7.2, 7.7), 0.36 * k_fold), 0.5)
    d = smax(d, -sd_cap(Q, (2.0, -1.4, 8.4), (3.9, -3.0, 7.6), 0.30 * (0.2 + 0.8 * ag)), 0.5)
    # cuencas de los ojos (recorte para el globo ocular)
    d = smax(d, -sd_ell(Q, (3.15 * w, 1.05, 8.5), (2.15, 1.65, 1.8)), 0.8)
    # --- cuello
    d = smin(d, sd_cap(P, (0.0, -9.0, -1.6), (0.0, -25.0, -2.2), 4.7 + 0.5 * (jw - 1)), 3.0)
    return d


# ============================================================================================ malla y color
def malla_desde_sdf(d, origen, vox, suave=0.0):
    from skimage import measure
    v, f, n, _ = measure.marching_cubes(d, level=0.0, spacing=(vox, vox, vox))
    v = v + np.asarray(origen, np.float32)
    import trimesh
    m = trimesh.Trimesh(v, f, process=False)
    trimesh.smoothing.filter_taubin(m, lamb=0.5, nu=-0.53, iterations=10)
    return np.asarray(m.vertices, np.float32), np.asarray(m.faces, np.int32), np.asarray(m.vertex_normals, np.float32)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a + 1e-9), 0, 1)
    return t * t * (3 - 2 * t)


def color_piel(v, n, p, e):
    """Albedo por vértice: piel base + rubor + ojeras + labios + barba cerrada."""
    base = np.array(p["piel"], np.float32)
    col = np.tile(base, (len(v), 1))
    x, y, z = np.abs(v[:, 0]), v[:, 1], v[:, 2]
    rub = np.exp(-(((x - 4.6) / 2.6) ** 2 + ((y + 3.4) / 2.4) ** 2 + ((z - 6) / 3) ** 2))
    col = col * (1 - 0.30 * rub[:, None]) + np.array([0.80, 0.30, 0.26], np.float32) * (0.30 * rub[:, None])
    nar = np.exp(-(((y + 3.3) / 1.4) ** 2 + ((z - 10) / 1.6) ** 2 + (x / 1.6) ** 2))                  # punta de la nariz algo rosada
    col = col * (1 - 0.22 * nar[:, None]) + np.array([0.82, 0.38, 0.32], np.float32) * (0.22 * nar[:, None])
    oje = np.exp(-(((x - 3.3) / 2.2) ** 2 + ((y - 0.0) / 1.0) ** 2 + ((z - 8.2) / 1.6) ** 2)) * (0.25 + 0.5 * p["edad"])
    col = col * (1 - 0.35 * oje[:, None]) + np.array([0.46, 0.28, 0.40], np.float32) * (0.35 * oje[:, None])
    lab = smooth(0.30, 1.0, np.exp(-(((y + 7.0 - 0.3 * e["sonrisa"] * (x / 3) ** 2) / 1.25) ** 2 + (x / 3.3) ** 2)) * (z > 6.6))
    rojo_lab = np.array([0.78, 0.32, 0.30], np.float32) * np.array(p["piel"], np.float32) ** 0.4
    col = col * (1 - 0.85 * lab[:, None]) + rojo_lab * (0.85 * lab[:, None])
    # interior de la boca (oscuro)
    if e["abre"] > 0.04:
        dentro = (z < 7.6) & (z > 2.0) & (y > -9.4) & (y < -5.2) & (x < 3.2) & (np.abs(n[:, 1]) > 0.25)
        col[dentro] = np.array([0.30, 0.07, 0.08], np.float32)
    if p.get("barba"):
        bar = np.array(p["barba"], np.float32)
        mask = smooth(-3.6, -5.6, y) * smooth(-1.0, 2.0, z) * (1 - np.exp(-(((y + 6.95) / 1.25) ** 2 + (x / 2.9) ** 2)) * (z > 6.5)) * (x < 7.0)
        k = 0.45 if p.get("barba_tipo") in ("corta",) else 0.85
        col = col * (1 - k * mask[:, None]) + bar * (k * mask[:, None])
    gris = col.mean(1, keepdims=True)
    col = gris + (col - gris) * 1.30                                      # piel más viva (la luz verdosa del estudio la apaga)
    return np.clip(col, 0.01, 1.0).astype(np.float32)


# ============================================================================================ utilidades de mallas
def tubo(pts, radio, seg=8, cerrado=False):
    """Barrido de un círculo a lo largo de una polilínea → (v, f)."""
    pts = np.asarray(pts, np.float32)
    n = len(pts)
    if cerrado:
        pts = np.vstack([pts, pts[:1]])
        n += 1
    T = np.gradient(pts, axis=0)
    T /= np.linalg.norm(T, axis=1, keepdims=True) + 1e-9
    a = np.array([0, 1, 0], np.float32)
    V, F = [], []
    prev = None
    for i in range(n):
        t = T[i]
        u = np.cross(t, a)
        if np.linalg.norm(u) < 1e-3:
            u = np.cross(t, np.array([1, 0, 0], np.float32))
        u /= np.linalg.norm(u)
        w = np.cross(t, u)
        r = radio if np.isscalar(radio) else radio[i]
        ang = np.linspace(0, 2 * np.pi, seg, endpoint=False)
        ring = pts[i] + r * (np.cos(ang)[:, None] * u + np.sin(ang)[:, None] * w)
        V.append(ring)
    V = np.concatenate(V)
    for i in range(n - 1):
        for j in range(seg):
            a0, a1 = i * seg + j, i * seg + (j + 1) % seg
            b0, b1 = (i + 1) * seg + j, (i + 1) * seg + (j + 1) % seg
            F += [(a0, b0, a1), (a1, b0, b1)]
    return V, np.array(F, np.int32)


def esfera_uv(r, nu=48, nv=32):
    import trimesh
    m = trimesh.creation.uv_sphere(radius=r, count=[nu, nv])
    return np.asarray(m.vertices, np.float32), np.asarray(m.faces, np.int32)


def disco(c, r, n=40):
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    v = np.vstack([np.array(c, np.float32)[None], np.stack([c[0] + r * np.cos(a), c[1] + r * np.sin(a), np.full(n, c[2])], 1)]).astype(np.float32)
    f = np.array([(0, 1 + i, 1 + (i + 1) % n) for i in range(n)], np.int32)
    return v, f


def rot_y(v, ang, c=(0.0, 0.0, 0.0)):
    ca, sa = math.cos(ang), math.sin(ang)
    q = v - np.asarray(c, np.float32)
    x = q[..., 0] * ca + q[..., 2] * sa
    z = -q[..., 0] * sa + q[..., 2] * ca
    return np.stack([x, q[..., 1], z], -1) + np.asarray(c, np.float32)


def rot_z(v, ang, c=(0.0, 0.0, 0.0)):
    ca, sa = math.cos(ang), math.sin(ang)
    q = v - np.asarray(c, np.float32)
    x = q[..., 0] * ca - q[..., 1] * sa
    y = q[..., 0] * sa + q[..., 1] * ca
    return np.stack([x, y, q[..., 2]], -1) + np.asarray(c, np.float32)


# ============================================================================================ pelo, cejas
def _cara_muestras(v, f, nrm, mask, n, rng):
    tri = v[f]
    area = 0.5 * np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1)
    mf = mask[f].mean(1)
    pr = area * (mf > 0.5)
    pr /= pr.sum() + 1e-9
    ti = rng.choice(len(f), size=n, p=pr)
    u = rng.random((n, 2))
    fl = u.sum(1) > 1
    u[fl] = 1 - u[fl]
    b = np.stack([1 - u.sum(1), u[:, 0], u[:, 1]], 1)
    p0 = np.einsum("ij,ijk->ik", b, tri[ti])
    n0 = np.einsum("ij,ijk->ik", b, nrm[f[ti]])
    n0 /= np.linalg.norm(n0, axis=1, keepdims=True) + 1e-9
    return p0, n0


def _hebras(p0, n0, largo, dir_fn, K=7, rizo=0.0, onda=0.0, grav=0.0, rng=None):
    """Genera K puntos por hebra: sale con la normal y se acomoda al flujo; rizo = espiral, onda = ondulación, grav = caída."""
    n = len(p0)
    L = largo
    pts = np.zeros((n, K, 3), np.float32)
    pts[:, 0] = p0
    d = n0.copy()
    cur = p0.copy()
    fase = rng.random(n) * 6.28
    flujo = dir_fn(p0, n0)
    for j in range(1, K):
        t = j / (K - 1)
        d = d * (1 - 0.55 * min(1, t * 1.8)) + flujo * 0.55 * min(1, t * 1.8)
        d = d + np.array([0, -1.0, -0.05], np.float32) * grav * t
        d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-9
        paso = (L / (K - 1))[:, None]
        cur = cur + d * paso
        pts[:, j] = cur
        if onda:
            b = np.cross(d, np.array([0, 1, 0], np.float32))
            b /= np.linalg.norm(b, axis=1, keepdims=True) + 1e-9
            pts[:, j] += b * (onda * np.sin(fase + t * 7.0))[:, None]
        if rizo:
            b = np.cross(d, np.array([0, 0, 1], np.float32))
            b /= np.linalg.norm(b, axis=1, keepdims=True) + 1e-9
            c2 = np.cross(d, b)
            ang = fase + t * 11.0
            pts[:, j] += (np.cos(ang)[:, None] * b + np.sin(ang)[:, None] * c2) * (rizo * min(1, t * 2))
    return pts


def pelo_persona(p, v, nrm, f, rng):
    """Devuelve lista de (puntos, radio_base, color) con las hebras de cabello."""
    est = p["estilo"]
    x, y, z = np.abs(v[:, 0]), v[:, 1], v[:, 2]
    linea_frente = 5.2 + 0.25 * x
    if est == "calvo_lados":
        mask = ((x > 5.2) & (y < 2.6) & (y > -4.5) & (z < 4.0)) | ((z < -2.5) & (y < 0.5) & (y > -6.5))
    elif est == "largo_ondas":
        mask = ((z > 2.5) & (y > 8.0 + 0.2 * x)) | ((z <= 2.5) & (y > -7.0) & (x > -9)) | ((z <= 5.5) & (x > 6.0) & (y > -4) & (y < 5))
        mask &= (y > 0.5) | (z < 1.5)
    else:
        mask = ((z > 1.5) & (y > linea_frente)) | ((z <= 1.5) & (y > -5.8)) | ((x > 6.0) & (y > -1.0) & (z < 5.0))
    mask = mask & (y > -7.0)
    mask = mask.astype(np.float32)
    n_h = {"ondas_atras": 26000, "rulos": 30000, "corto": 20000, "calvo_lados": 9000, "largo_ondas": 26000}[est]
    p0, n0 = _cara_muestras(v, f, nrm, mask, n_h, rng)
    col = np.array(p["pelo"], np.float32)
    if est == "ondas_atras":
        dir_fn = lambda p_, n_: _unit(np.stack([np.sign(p_[:, 0]) * 0.20, 0.30 + 0 * p_[:, 0], -np.ones(len(p_))], 1))
        L = rng.uniform(4.6, 6.8, n_h) * np.where(p0[:, 2] > 3, 1.0, 0.8)
        pts = _hebras(p0, n0, L, dir_fn, K=8, onda=0.28, grav=0.2, rng=rng)
    elif est == "rulos":
        dir_fn = lambda p_, n_: _unit(n_ * 0.9 + np.array([0, 0.5, -0.1], np.float32))
        L = rng.uniform(4.0, 6.4, n_h)
        pts = _hebras(p0, n0, L, dir_fn, K=9, rizo=0.55, grav=0.25, rng=rng)
    elif est == "corto":
        dir_fn = lambda p_, n_: _unit(np.stack([np.sign(p_[:, 0]) * 0.3, -0.35 + 0 * p_[:, 0], -0.7 * np.ones(len(p_))], 1))
        L = rng.uniform(1.4, 2.4, n_h)
        pts = _hebras(p0, n0, L, dir_fn, K=5, onda=0.05, rng=rng)
    elif est == "calvo_lados":
        dir_fn = lambda p_, n_: _unit(np.stack([np.sign(p_[:, 0]) * 0.1, -0.7 + 0 * p_[:, 0], -0.4 * np.ones(len(p_))], 1))
        L = rng.uniform(1.8, 3.0, n_h)
        pts = _hebras(p0, n0, L, dir_fn, K=5, onda=0.10, grav=0.5, rng=rng)
    else:  # largo_ondas
        dir_fn = lambda p_, n_: _unit(np.stack([np.sign(p_[:, 0]) * 0.25, -0.8 + 0 * p_[:, 0], -0.3 * np.ones(len(p_))], 1))
        L = rng.uniform(8.5, 12.5, n_h)
        pts = _hebras(p0, n0, L, dir_fn, K=9, onda=0.45, grav=1.2, rng=rng)
    cols = np.tile(col, (n_h, 1)) * rng.uniform(0.86, 1.12, (n_h, 1)).astype(np.float32)
    out = [(pts, 0.040 if est != "rulos" else 0.050, np.clip(cols, 0.01, 1))]
    # barba y bigote
    bt = p.get("barba_tipo")
    if p.get("barba"):
        mb = smooth(-3.4, -5.4, y) * smooth(-1.4, 1.6, z) * (x < 7.2)
        boca = np.exp(-(((y + 6.95) / 1.15) ** 2 + (x / 2.8) ** 2)) * (z > 6.4)
        mb = (mb * (1 - boca) > 0.5).astype(np.float32)
        nb = {"corta": 14000, "llena": 26000, "canosa": 26000}[bt]
        q0, m0 = _cara_muestras(v, f, nrm, mb, nb, rng)
        Lb = rng.uniform(0.7, 1.2, nb) if bt == "corta" else (rng.uniform(1.0, 1.9, nb) if bt == "llena" else rng.uniform(1.6, 2.8, nb))
        dfn = lambda p_, n_: _unit(np.stack([0 * p_[:, 0], -1.0 + 0 * p_[:, 0], 0.15 * np.ones(len(p_))], 1))
        pb = _hebras(q0, m0, Lb, dfn, K=5, onda=0.12, grav=0.3, rng=rng)
        cb = np.tile(np.array(p["barba"], np.float32), (nb, 1)) * rng.uniform(0.85, 1.12, (nb, 1)).astype(np.float32)
        out.append((pb, 0.038, np.clip(cb, 0.01, 1)))
    if p.get("bigote"):
        mm = ((y > -6.3) & (y < -4.3) & (x < 3.4) & (z > 7.0)).astype(np.float32)
        nm = 7000
        q0, m0 = _cara_muestras(v, f, nrm, mm, nm, rng)
        dfn = lambda p_, n_: _unit(np.stack([np.sign(p_[:, 0]) * 0.8, -0.7 + 0 * p_[:, 0], 0.2 * np.ones(len(p_))], 1))
        pm = _hebras(q0, m0, rng.uniform(0.9, 1.5, nm), dfn, K=5, onda=0.06, grav=0.3, rng=rng)
        cm = np.tile(np.array(p["barba"] or p["pelo"], np.float32), (nm, 1)) * rng.uniform(0.9, 1.1, (nm, 1)).astype(np.float32)
        out.append((pm, 0.042, np.clip(cm, 0.01, 1)))
    return out


def _unit(a):
    a = np.asarray(a, np.float32)
    return a / (np.linalg.norm(a, axis=1, keepdims=True) + 1e-9)


def cejas(p, e):
    """Hebras de las dos cejas, ya posicionadas según la expresión."""
    rng = np.random.default_rng(7)
    w = p["w"]
    out_pts, out_col = [], []
    asim = e.get("ceja_asim", 0.0)
    for s in (-1, 1):
        sube = e["ceja_sube"] + (asim if s > 0 else 0.0)
        frunce = e["ceja_frunce"] * (0.6 if (asim and s > 0) else 1.0)
        n = 420
        u = rng.random(n) ** 0.8
        grosor = (1.0 - 0.55 * u) * p["ceja"]
        x = (0.55 + 4.7 * u) * w
        yc = 2.7 + 0.2 * (x / 5.4) + 0.55
        zc = 7.7 - 1.6 * (x / 5.4) + 0.62
        yb = yc + (rng.random(n) - 0.5) * 0.9 * grosor * 0.5 + 0.30 * np.sin(np.pi * np.clip(u * 0.95, 0, 1)) + 0.62 * sube - 0.55 * frunce * np.clip(1 - u / 0.45, 0, 1) + 0.22 * frunce * np.clip((u - 0.5) / 0.5, 0, 1)
        zb = zc - 0.25 * (yb - yc) + 0.05
        P0 = np.stack([s * x, yb, zb], 1).astype(np.float32)
        d = np.stack([s * (0.55 + 0.8 * u), 0.55 - 0.9 * u + 0.0 * x, 0.20 + 0 * u], 1)
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        K = 4
        pts = np.zeros((n, K, 3), np.float32)
        L = (0.95 + 0.45 * rng.random(n))[:, None]
        for j in range(K):
            pts[:, j] = P0 + d * (L * j / (K - 1)) * np.array([1, 1, 1], np.float32) + np.array([0, 0, 0.05], np.float32) * j
        out_pts.append(pts)
        out_col.append(np.tile(np.array(p["cejas"], np.float32), (n, 1)) * rng.uniform(0.85, 1.1, (n, 1)).astype(np.float32))
    return np.concatenate(out_pts), np.clip(np.concatenate(out_col), 0.01, 1)


# ============================================================================================ ojos y párpados
OJO_R = 1.32
OJO_Y, OJO_Z = 1.05, 7.35


def ojo_pos(p, s):
    return np.array([s * 3.15 * p["w"], OJO_Y, OJO_Z], np.float32)


def piezas_ojo(p, e, s, cerrado):
    """Esclera, iris, pupila, córnea, párpados (superior e inferior) de un ojo. Devuelve dict nombre → (v, f, color|None)."""
    c = ojo_pos(p, s)
    gx, gy = e["mirada"]
    out = {}
    v, f = esfera_uv(OJO_R, 56, 40)
    # eje del globo: +z; rotación de la mirada
    def girar(vv):
        q = vv.copy()
        ay, ax = -gx * 0.33 * s * -1, -gy * 0.28
        ca, sa = math.cos(ay), math.sin(ay)
        x = q[:, 0] * ca + q[:, 2] * sa
        z = -q[:, 0] * sa + q[:, 2] * ca
        q = np.stack([x, q[:, 1], z], 1)
        cb, sb = math.cos(ax), math.sin(ax)
        y = q[:, 1] * cb - q[:, 2] * sb
        z = q[:, 1] * sb + q[:, 2] * cb
        return np.stack([q[:, 0], y, z], 1)
    out["esclera"] = (v + c, f, (0.95, 0.88, 0.72))
    # iris y pupila: casquetes de esfera
    vn = v / np.linalg.norm(v, axis=1, keepdims=True)
    vg = girar(v)
    vng = vg / np.linalg.norm(vg, axis=1, keepdims=True)
    ang = np.arccos(np.clip(vng[:, 2], -1, 1))
    def casquete(th, radio_k, nombre, colf):
        keep = ang < th
        idx = np.nonzero(keep)[0]
        remap = -np.ones(len(v), int)
        remap[idx] = np.arange(len(idx))
        ff = f[keep[f].all(1)]
        vv = vg[idx] * radio_k + c
        out[nombre] = (vv.astype(np.float32), remap[ff].astype(np.int32), colf(ang[idx]))
    iris = np.array(p["iris"], np.float32)
    def col_iris(a):
        t = (a / 0.66)[:, None]
        base = iris[None] * (0.75 + 0.55 * (1 - t))                           # centro más claro
        borde = np.array([0.10, 0.07, 0.05], np.float32)[None]
        return np.clip(base * (1 - smooth(0.78, 1.0, t[:, 0])[:, None]) + borde * smooth(0.78, 1.0, t[:, 0])[:, None], 0.01, 1)
    casquete(0.66, 1.004, "iris", col_iris)
    casquete(0.25, 1.008, "pupila", lambda a: np.tile(np.array([0.01, 0.008, 0.01], np.float32), (len(a), 1)))
    out["cornea"] = (esfera_uv(OJO_R * 1.035, 40, 28)[0] + c, esfera_uv(OJO_R * 1.035, 40, 28)[1], None)
    # párpados: casquetes de una esfera mayor, recortados por latitud
    R = OJO_R * 1.13
    vl, fl = esfera_uv(R, 72, 48)
    n = vl / np.linalg.norm(vl, axis=1, keepdims=True)
    lat = np.arcsin(np.clip(n[:, 1], -1, 1))
    front = n[:, 2] > -0.25
    lat_u = 0.40 + (e["parpado"] - 1.0) * 0.9
    lat_l = -0.52 + max(0.0, 1.0 - e["parpado"]) * 0.45 + 0.1 * max(e["sonrisa"], 0)
    if cerrado:
        lat_u, lat_l = -0.32, -0.40
    lat_u = float(np.clip(lat_u, -0.5, 0.95))
    sup = (lat > lat_u) & front
    inf = (lat < lat_l) & front
    for nombre, sel, borde_lat, signo in (("parpado_sup", sup, lat_u, 1), ("parpado_inf", inf, lat_l, -1)):
        idx = np.nonzero(sel)[0]
        if len(idx) == 0:
            continue
        remap = -np.ones(len(vl), int)
        remap[idx] = np.arange(len(idx))
        ff = fl[sel[fl].all(1)]
        d_borde = np.abs(lat[idx] - borde_lat)
        piel = np.array(p["piel"], np.float32)
        rim = np.exp(-(d_borde / 0.07) ** 2)[:, None]
        pestana = np.exp(-(d_borde / 0.035) ** 2)[:, None]
        col = piel[None] * 0.96 * (1 - 0.25 * rim) + np.array([0.70, 0.35, 0.33], np.float32)[None] * 0.25 * rim
        col = col * (1 - 0.8 * pestana * (1.0 if signo > 0 else 0.35)) + np.array([0.12, 0.07, 0.05], np.float32)[None] * 0.8 * pestana * (1.0 if signo > 0 else 0.35)
        out[nombre] = ((vl[idx] + c).astype(np.float32), remap[ff].astype(np.int32), np.clip(col, 0.01, 1).astype(np.float32))
    return out


# ============================================================================================ anteojos, sombrero, ropa
def anteojos(p):
    """Devuelve dict marco/lentes → (v, f). Marco: tubos; lentes: discos."""
    t = p["anteojos"]
    if not t:
        return {}
    w = p["w"]
    marcos_v, marcos_f, lentes = [], [], []
    def agregar(V, F):
        off = sum(len(x) for x in marcos_v)
        marcos_v.append(V)
        marcos_f.append(F + off)
    zf = 9.25
    for s in (-1, 1):
        cx = s * 3.2 * w
        if t == "redondos":
            a = np.linspace(0, 2 * np.pi, 48, endpoint=False)
            ring = np.stack([cx + 2.35 * np.cos(a), 1.05 + 2.35 * np.sin(a), zf + 0.05 * np.cos(a * 2)], 1)
            agregar(*tubo(ring, 0.13, 8, cerrado=True))
            lentes.append(disco((cx, 1.05, zf), 2.28))
        else:  # rectos
            hw, hh = 2.75, 1.75
            a = np.linspace(0, 1, 12)
            esq = []
            for (x0, y0, x1, y1) in ((-hw, hh, hw, hh), (hw, hh, hw, -hh), (hw, -hh, -hw, -hh), (-hw, -hh, -hw, hh)):
                for q in a[:-1]:
                    esq.append((cx + x0 + (x1 - x0) * q, 1.15 + y0 + (y1 - y0) * q, zf + 0.0))
            agregar(*tubo(np.array(esq, np.float32), 0.15 if t == "rectos" else 0.13, 8, cerrado=True))
            v_, f_ = disco((cx, 1.15, zf), 1.0)
            v_ = v_.copy(); v_[:, 0] = cx + (v_[:, 0] - cx) * 2.75; v_[:, 1] = 1.15 + (v_[:, 1] - 1.15) * 1.75
            lentes.append((v_, f_))
        # patilla: de la bisagra a la oreja
        pat = np.array([(s * (5.7 * w), 1.3, zf - 0.2), (s * (7.1 * w), 1.2, 6.0), (s * (7.9 * w), 0.6, 1.0), (s * (7.8 * w), -1.2, -0.6)], np.float32)
        from scipy.interpolate import splprep, splev
        tck, _ = splprep(pat.T, s=0, k=3)
        agregar(*tubo(np.array(splev(np.linspace(0, 1, 24), tck)).T.astype(np.float32), 0.12, 6))
    puente = np.array([(-0.8, 1.35, zf), (0, 1.55, zf + 0.35), (0.8, 1.35, zf)], np.float32)
    agregar(*tubo(puente, 0.13, 6))
    V = np.concatenate(marcos_v)
    F = np.concatenate(marcos_f)
    LV = np.concatenate([l[0] for l in lentes])
    off = 0
    LF = []
    for l in lentes:
        LF.append(l[1] + off)
        off += len(l[0])
    return dict(marco=(V, F), lentes=(LV, np.concatenate(LF)))


def sombrero_safari():
    """Revolución de un perfil: copa redondeada, banda y ala ancha."""
    perfil = [(0.0, 13.5), (0.0, 13.8)]
    prof = [(13.6, 0.0), (13.2, 0.45), (11.0, 0.55), (9.2, 0.40), (8.9, 0.8), (8.8, 3.2), (8.4, 5.0), (7.2, 6.4), (4.8, 7.2), (2.0, 7.5), (0.0, 7.55)]
    ang = np.linspace(0, 2 * np.pi, 64, endpoint=False)
    V, F = [], []
    for k, (r, h) in enumerate(prof):
        for a in ang:
            V.append((r * math.cos(a), h, r * math.sin(a)))
    n = len(ang)
    for k in range(len(prof) - 1):
        for j in range(n):
            a0, a1 = k * n + j, k * n + (j + 1) % n
            b0, b1 = (k + 1) * n + j, (k + 1) * n + (j + 1) % n
            F += [(a0, a1, b0), (a1, b1, b0)]
    return np.array(V, np.float32), np.array(F, np.int32)


def sdf_torso(P, p):
    d = sd_ell(P, (0.0, -34.0, -2.5), (18.0, 16.0, 10.5))
    d = smin(d, sd_sph(np.dstack([np.abs(P[..., 0]), P[..., 1], P[..., 2]]) if False else np.stack([np.abs(P[..., 0]), P[..., 1], P[..., 2]], -1), (16.8, -25.0, -2.0), 7.8), 5.0)
    return d


def ropa_malla(p, vox=0.42):
    """Malla de la ropa (torso con hombros) con color por zonas. Devuelve (v, f, color por vértice)."""
    lo, hi = (-27.0, -58.0, -16.0), (27.0, -14.0, 17.0)
    P, org = rejilla(lo, hi, vox)
    pr = p["prenda"]
    d = sdf_torso(P, p) - 0.45
    x, y, z = P[..., 0], P[..., 1], P[..., 2]
    ax = np.abs(x)
    y_cuello = -17.3 - 0.38 * np.maximum(ax - 5.0, 0.0)
    d = smax(d, y - y_cuello, 0.6)                                                   # corte superior (trapecios)
    # cuello: hueco y cuello alto de la prenda
    rr = np.sqrt(x ** 2 + (z + 1.8) ** 2)
    anillo = poli(np.stack([x, y, z], -1), [(-5.6, -17.1, -1.8), (-4.0, -17.1, 3.2), (0, -17.1, 4.4), (4.0, -17.1, 3.2), (5.6, -17.1, -1.8), (4.0, -17.1, -6.8), (0, -17.1, -8.0), (-4.0, -17.1, -6.8), (-5.6, -17.1, -1.8)], 1.35 if pr not in ("capucha",) else 2.8, 1.0)
    d = smin(d, anillo, 0.9)
    d = smax(d, -(rr - 4.95), 0.5)                                                   # agujero del cuello
    v, f, nr = malla_desde_sdf(d, org, vox)
    cx, cy, cz = v[:, 0], v[:, 1] + 4.3, v[:, 2]                                   # las zonas de color se definieron con el cuello 4,3 cm más arriba
    base = np.array(p["ropa"], np.float32)
    col = np.tile(base, (len(v), 1))
    camisa = np.array(p["camisa"], np.float32)
    ropa2 = np.array(p["ropa2"], np.float32)
    if pr == "chaleco":                                                              # chaleco con V sobre camisa
        v_open = smooth(0.5, -0.5, np.abs(cx) - 3.6 * np.clip((cy + 13.0) / -13.0, 0.05, 1.0) - 0.8) * (cz > 1.0)
        col = col * (1 - v_open[:, None]) + camisa * v_open[:, None]
    elif pr == "capucha":
        col = np.tile(base, (len(v), 1))
        cord = np.exp(-(((np.abs(cx) - 2.0) / 0.3) ** 2)) * (cz > 6) * (cy < -15) * (cy > -26)
        col = col * (1 - cord[:, None]) + camisa * cord[:, None]
    elif pr == "safari":
        v_open = smooth(0.5, -0.5, np.abs(cx) - 2.0 - 0.3 * (cy + 13.0) * -0.2) * (cz > 1.0) * (cy > -22)
        col = col * (1 - v_open[:, None]) + camisa * v_open[:, None] * 0.9
        for sx in (-1, 1):
            bol = smooth(0.3, -0.3, np.maximum(np.abs(cx - sx * 6.6) - 3.6, np.abs(cy + 28.0) - 2.6)) * (cz > 5)
            col = col * (1 - 0.35 * bol[:, None]) + ropa2 * 0.35 * bol[:, None]
    elif pr == "cardigan":
        v_open = smooth(0.5, -0.5, np.abs(cx) - 2.6 - 0.12 * (cy + 13.0) * -1.0) * (cz > 1.0)
        col = col * (1 - v_open[:, None]) + camisa * v_open[:, None]
        corb = smooth(0.4, -0.4, np.abs(cx) - 1.0) * (cz > 5) * (cy < -15.5) * (cy > -42)
        col = col * (1 - corb[:, None]) + np.array([0.20, 0.34, 0.52], np.float32) * corb[:, None]
    elif pr == "levita":
        v_open = smooth(0.5, -0.5, np.abs(cx) - 2.2 - 0.12 * (cy + 13.0) * -1.0) * (cz > 1.0)
        col = col * (1 - v_open[:, None]) + camisa * v_open[:, None] * 0.95
        solapa = np.exp(-(((np.abs(cx) - 4.6 - 0.1 * (cy + 14)) / 1.5) ** 2)) * (cz > 5) * (cy > -34)
        col = col * (1 - 0.4 * solapa[:, None]) + ropa2 * 0.4 * solapa[:, None]
    cue = smooth(-14.8, -12.8, cy)[:, None] * (1 - smooth(1.5, 4.0, cz)[:, None] * 0)
    col = col * (1 - 0.0 * cue)
    return v.astype(np.float32), f, np.clip(col, 0.01, 1).astype(np.float32)


# ============================================================================================ escena de Blender
class Estudio:
    """Escena de Blender para un busto. Se reutiliza: `render(persona, expresion, boca, parpadeo, ruta)`."""

    def __init__(self, px=(768, 900), muestras=20):
        import bpy
        self.bpy = bpy
        bpy.ops.wm.read_factory_settings(use_empty=True)
        sc = bpy.context.scene
        self.sc = sc
        sc.render.engine = "CYCLES"
        cy = sc.cycles
        cy.device = "CPU"; cy.samples = muestras; cy.use_denoising = True; cy.denoiser = "OPENIMAGEDENOISE"
        cy.max_bounces = 6; cy.diffuse_bounces = 3; cy.glossy_bounces = 4; cy.transmission_bounces = 4; cy.transparent_max_bounces = 6
        cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.02
        sc.cycles_curves.shape = "RIBBONS"; sc.cycles_curves.subdivisions = 1
        sc.render.threads_mode = "FIXED"; sc.render.threads = 4
        sc.render.film_transparent = True
        sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = px[0], px[1], 100
        sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGBA"; sc.render.image_settings.color_depth = "8"
        sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "None"; sc.view_settings.exposure = 0.55
        sc.display_settings.display_device = "sRGB"
        self.px = px
        self.objs = []
        self._cam()
        self._luces()

    def _cam(self):
        bpy = self.bpy
        cd = bpy.data.cameras.new("cam")
        cd.sensor_fit = "VERTICAL"; cd.sensor_height = 36.0; cd.lens = 62.0; cd.clip_start = 5; cd.clip_end = 1000
        self.cam = bpy.data.objects.new("cam", cd)
        self.sc.collection.objects.link(self.cam)
        self.sc.camera = self.cam
        self.cam.location = (0.0, -9.0, 118.0 * -1)       # se recoloca en render() (Blender: Y adelante, Z arriba)
        # Blender: X=x, Y=-z (profundidad), Z=y.  El espectador está en +z del modelo → Y negativo en Blender.
        self.cam.location = (0.0, -118.0, -9.0)
        self.cam.rotation_euler = (math.radians(90), 0, 0)

    def _luz(self, nombre, loc, color, w, tam):
        bpy = self.bpy
        ld = bpy.data.lights.new(nombre, "AREA")
        ld.shape = "DISK"; ld.size = tam; ld.energy = w; ld.color = color
        ob = bpy.data.objects.new(nombre, ld)
        self.sc.collection.objects.link(ob)
        ob.location = loc
        d = (np.array([0.0, 0.0, 2.0]) - np.array(loc))
        import mathutils as mu
        ob.rotation_euler = mu.Vector(d).to_track_quat("-Z", "Y").to_euler()
        return ob

    def _luces(self):
        # Blender (x, -z, y): clave arriba-izquierda cálida, relleno derecha verdosa suave, contra amarillenta
        self._luz("clave", (-95.0, -95.0, 55.0), (1.0, 0.88, 0.72), 30000.0, 60.0)
        self._luz("relleno", (100.0, -70.0, 5.0), (0.85, 0.95, 1.0), 2600.0, 90.0)
        self._luz("contra", (10.0, 95.0, 55.0), (1.0, 0.82, 0.45), 14000.0, 50.0)
        w = self.bpy.data.worlds.new("mundo"); w.use_nodes = True
        bg = w.node_tree.nodes["Background"]
        bg.inputs[0].default_value = (0.42, 0.50, 0.36, 1.0); bg.inputs[1].default_value = 0.22
        self.sc.world = w

    # ------------------------------------------------------------ materiales
    def _mat(self, nombre, tipo, **kw):
        bpy = self.bpy
        m = bpy.data.materials.new(nombre); m.use_nodes = True
        N, L = m.node_tree.nodes, m.node_tree.links
        pb = N["Principled BSDF"]
        if tipo == "piel":
            at = N.new("ShaderNodeAttribute"); at.attribute_name = "alb"; at.attribute_type = "GEOMETRY"
            L.new(at.outputs["Color"], pb.inputs["Base Color"])
            pb.inputs["Roughness"].default_value = kw.get("rug", 0.52)
            pb.inputs["Subsurface Weight"].default_value = 0.18
            pb.inputs["Subsurface Radius"].default_value = (1.0, 0.38, 0.22)
            pb.inputs["Subsurface Scale"].default_value = 0.35
            pb.inputs["Specular IOR Level"].default_value = 0.45
            nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 3.2; nz.inputs["Detail"].default_value = 6.0; nz.inputs["Roughness"].default_value = 0.65
            bm = N.new("ShaderNodeBump"); bm.inputs["Strength"].default_value = kw.get("bump", 0.25); bm.inputs["Distance"].default_value = 0.05
            L.new(nz.outputs["Fac"], bm.inputs["Height"]); L.new(bm.outputs["Normal"], pb.inputs["Normal"])
        elif tipo == "tela":
            at = N.new("ShaderNodeAttribute"); at.attribute_name = "alb"; at.attribute_type = "GEOMETRY"
            L.new(at.outputs["Color"], pb.inputs["Base Color"])
            pb.inputs["Roughness"].default_value = 0.88
            pb.inputs["Sheen Weight"].default_value = 0.5
            nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 5.0; nz.inputs["Detail"].default_value = 3.0
            bm = N.new("ShaderNodeBump"); bm.inputs["Strength"].default_value = 0.35; bm.inputs["Distance"].default_value = 0.05
            L.new(nz.outputs["Fac"], bm.inputs["Height"]); L.new(bm.outputs["Normal"], pb.inputs["Normal"])
        elif tipo == "color":
            at = N.new("ShaderNodeAttribute"); at.attribute_name = "alb"; at.attribute_type = "GEOMETRY"
            L.new(at.outputs["Color"], pb.inputs["Base Color"])
            pb.inputs["Roughness"].default_value = kw.get("rug", 0.6)
        elif tipo == "ojo":
            pb.inputs["Base Color"].default_value = (0.95, 0.88, 0.72, 1)
            pb.inputs["Roughness"].default_value = 0.30
        elif tipo == "vidrio":
            pb.inputs["Base Color"].default_value = (0.92, 1.0, 0.95, 1)
            pb.inputs["Roughness"].default_value = 0.02
            pb.inputs["Alpha"].default_value = 0.10 if kw.get("ior", 1.45) > 1.4 else 0.0
            pb.inputs["Specular IOR Level"].default_value = 1.0
            pb.inputs["IOR"].default_value = kw.get("ior", 1.45)
            pb.inputs["Coat Weight"].default_value = 0.6
        elif tipo == "metal":
            pb.inputs["Base Color"].default_value = (*kw["color"], 1)
            pb.inputs["Roughness"].default_value = 0.28
            pb.inputs["Metallic"].default_value = 0.0
            pb.inputs["Coat Weight"].default_value = 0.4
        elif tipo == "pelo":
            for q in list(N):
                if q.type != "OUTPUT_MATERIAL":
                    N.remove(q)
            out = [q for q in N if q.type == "OUTPUT_MATERIAL"][0]
            hb = N.new("ShaderNodeBsdfHairPrincipled"); hb.parametrization = "COLOR"
            hb.inputs["Roughness"].default_value = 0.38; hb.inputs["Radial Roughness"].default_value = 0.35; hb.inputs["Coat"].default_value = 0.05
            at = N.new("ShaderNodeAttribute"); at.attribute_name = "col"; at.attribute_type = "GEOMETRY"
            hi = N.new("ShaderNodeHairInfo")
            mx = N.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"; mx.inputs[0].default_value = 1.0
            ma = N.new("ShaderNodeMath"); ma.operation = "MULTIPLY_ADD"; ma.inputs[1].default_value = -0.22; ma.inputs[2].default_value = 1.0
            L.new(hi.outputs["Intercept"], ma.inputs[0])
            cb = N.new("ShaderNodeCombineColor")
            for k in ("Red", "Green", "Blue"):
                L.new(ma.outputs["Value"], cb.inputs[k])
            L.new(at.outputs["Color"], mx.inputs[6]); L.new(cb.outputs["Color"], mx.inputs[7])
            L.new(mx.outputs[2], hb.inputs["Color"]); L.new(hb.outputs["BSDF"], out.inputs["Surface"])
        return m

    # ------------------------------------------------------------ objetos
    def _malla(self, nombre, V, F, mat, color=None, suave=True):
        bpy = self.bpy
        # modelo (x, y arriba, z espectador) → Blender (x, -z, y): (x, y, z) → (x, -z, y)
        B = np.stack([V[:, 0], -V[:, 2], V[:, 1]], 1).astype(np.float32)
        F2 = F[:, ::-1]                                              # la permutación es impar: se invierte el orden de las caras
        me = bpy.data.meshes.new(nombre)
        me.vertices.add(len(B)); me.loops.add(len(F2) * 3); me.polygons.add(len(F2))
        me.vertices.foreach_set("co", B.ravel())
        me.polygons.foreach_set("loop_start", np.arange(0, len(F2) * 3, 3, dtype=np.int32))
        me.polygons.foreach_set("loop_total", np.full(len(F2), 3, np.int32))
        me.loops.foreach_set("vertex_index", F2.astype(np.int32).ravel())
        me.polygons.foreach_set("use_smooth", np.full(len(F2), suave))
        me.update(); me.validate()
        me.materials.append(mat)
        if color is not None:
            a = me.color_attributes.new("alb", "FLOAT_COLOR", "POINT")
            a.data.foreach_set("color", np.concatenate([color, np.ones((len(color), 1), np.float32)], 1).ravel())
        ob = bpy.data.objects.new(nombre, me)
        self.sc.collection.objects.link(ob)
        self.objs.append(ob)
        return ob

    def _pelo(self, nombre, pts, rad_base, col, mat):
        bpy = self.bpy
        n, K, _ = pts.shape
        cv = bpy.data.hair_curves.new(nombre)
        cv.add_curves([K] * n)
        B = np.stack([pts[..., 0], -pts[..., 2], pts[..., 1]], -1).astype(np.float32)
        cv.attributes["position"].data.foreach_set("vector", B.reshape(-1, 3).ravel())
        rad = (rad_base * np.linspace(1.0, 0.35, K)[None, :] * np.ones((n, 1))).astype(np.float32)
        try:
            cv.attributes["radius"].data.foreach_set("value", rad.ravel())
        except Exception:                                                  # noqa: BLE001
            a = cv.attributes.new("radius", "FLOAT", "POINT"); a.data.foreach_set("value", rad.ravel())
        c = cv.attributes.new("col", "FLOAT_COLOR", "CURVE")
        c.data.foreach_set("color", np.concatenate([col, np.ones((n, 1), np.float32)], 1).ravel())
        cv.materials.append(mat)
        ob = bpy.data.objects.new(nombre, cv)
        self.sc.collection.objects.link(ob)
        self.objs.append(ob)
        return ob

    def limpiar(self):
        bpy = self.bpy
        for ob in self.objs:
            d = ob.data
            bpy.data.objects.remove(ob, do_unlink=True)
            try:
                if hasattr(d, "users") and d.users == 0:
                    (bpy.data.meshes if isinstance(d, bpy.types.Mesh) else bpy.data.hair_curves).remove(d)
            except Exception:                                              # noqa: BLE001
                pass
        self.objs = []

    # ------------------------------------------------------------ cuadro
    def construir(self, persona, expr, boca=0.0, parpadeo=False, giro=None, ladeo=None, seed=3):
        p = PERSONAS[persona]
        e = dict(EXPRESIONES[expr])
        e["abre"] = float(min(1.0, e["boca"] + 0.62 * boca))
        if boca > 0:
            e["sonrisa"] = e["sonrisa"] * (1 - 0.35 * boca)
        giro = e["giro"] if giro is None else giro
        ladeo = e["ladeo"] if ladeo is None else ladeo
        cache = getattr(self, "_c", {})
        # --- cabeza
        vox = 0.20
        P, org = rejilla((-10.5, -20.0, -11.5), (10.5, 14.5, 14.5), vox)
        d = sdf_cabeza(P, p, e)
        v, f, nr = malla_desde_sdf(d, org, vox)
        alb = color_piel(v, nr, p, e)
        mats = getattr(self, "_m", None)
        if mats is None:
            mats = self._m = dict(piel=self._mat("piel", "piel"), ojo=self._mat("ojo", "ojo"), vidrio=self._mat("vidrio", "vidrio"), pelo=self._mat("pelo", "pelo"),
                                  tela=self._mat("tela", "tela"), color=self._mat("color", "color"), cornea=self._mat("cornea", "vidrio", ior=1.38))
        piv = np.array([0.0, -12.0, -1.5], np.float32)

        def mover(V):
            Vv = rot_z(V, ladeo, piv)
            return rot_y(Vv, giro, piv).astype(np.float32)
        self._malla("cabeza", mover(v), f, mats["piel"], color=alb)
        # --- ojos
        for s in (-1, 1):
            for nombre, (vv, ff, col) in piezas_ojo(p, e, s, parpadeo).items():
                if nombre == "cornea":
                    self._malla("cornea", mover(vv), ff, mats["cornea"])
                elif nombre in ("parpado_sup", "parpado_inf"):
                    self._malla(nombre, mover(vv), ff, mats["piel"], color=col)
                else:
                    self._malla(nombre, mover(vv), ff, mats["color"], color=col if not isinstance(col, tuple) else np.tile(np.array(col, np.float32), (len(vv), 1)))
        # --- dientes y boca abierta
        if e["abre"] > 0.04:
            ang = 0.42 * e["abre"]
            vt, ft = [], []
            for i, xx in enumerate(np.linspace(-2.4, 2.4, 7)):
                for arriba in (True, False):
                    sv, sf = esfera_uv(0.62, 10, 8)
                    sv = sv * np.array([0.62, 0.95, 0.45], np.float32)
                    cen = np.array([xx, -6.55 - 0.25 * abs(xx) * 0.1, 7.25 - 0.18 * (xx / 2.4) ** 2 * 1.0], np.float32)
                    if not arriba:
                        cen = np.array([xx * 0.92, -7.45, 7.0 - 0.18 * (xx / 2.4) ** 2], np.float32)
                        sv2 = rot_x(sv + cen, -ang, BISAGRA)
                        vt.append(sv2); ft.append(sf + sum(len(a) for a in vt[:-1]))
                    else:
                        vt.append(sv + cen); ft.append(sf + sum(len(a) for a in vt[:-1]))
            Vd, Fd = np.concatenate(vt), np.concatenate(ft)
            self._malla("dientes", mover(Vd), Fd, mats["color"], color=np.tile(np.array([0.95, 0.86, 0.66], np.float32), (len(Vd), 1)))
        # --- cejas y pelo
        pc, cc = cejas(p, e)
        self._pelo("cejas", mover(pc.reshape(-1, 3)).reshape(pc.shape), 0.105, cc, mats["pelo"])
        rng = np.random.default_rng(seed)
        for k, (pts, rad, col) in enumerate(pelo_persona(p, v, nr, f, rng)):
            self._pelo("pelo%d" % k, mover(pts.reshape(-1, 3)).reshape(pts.shape), rad, col, mats["pelo"])
        # --- anteojos
        gl = anteojos(p)
        if gl:
            mm = self._mat("marco", "metal", color=p["marco"] or (0.2, 0.1, 0.1))
            self._malla("marco", mover(gl["marco"][0]), gl["marco"][1], mm)
            self._malla("lentes", mover(gl["lentes"][0]), gl["lentes"][1], mats["vidrio"], suave=False)
        # --- sombrero
        if p.get("sombrero"):
            sv, sf = sombrero_safari()
            sv = rot_z(sv * 1.0 + np.array([0, 3.6, -0.8], np.float32), 0.08, piv)
            col = np.tile(np.array([0.78, 0.60, 0.34], np.float32), (len(sv), 1))
            banda = (sv[:, 1] > 6.0) & (sv[:, 1] < 7.7) & (np.linalg.norm(sv[:, [0, 2]] - np.array([0, -0.8]), axis=1) > 7.6)
            col[banda] = np.array([0.44, 0.24, 0.14], np.float32)
            self._malla("sombrero", mover(sv), sf, mats["tela"], color=col)
        # --- cuello/ropa (no giran con la cabeza)
        rv, rf, rc = ropa_malla(p)
        self._malla("ropa", rv, rf, mats["tela"], color=rc)

    def render(self, persona, expr, ruta, boca=0.0, parpadeo=False, **kw):
        t0 = time.time()
        self.limpiar()
        self.construir(persona, expr, boca, parpadeo, **kw)
        self.sc.render.filepath = str(ruta)
        self.bpy.ops.render.render(write_still=True)
        return time.time() - t0


# ============================================================================================ prueba y atlas
def _hoja(personas, ruta, muestras=14):
    import cv2
    est = Estudio(muestras=muestras)
    filas = []
    for q in personas:
        fila = []
        for ex, boca, parp in (("neutral", 0.0, False), ("sonrisa", 0.0, False), ("serio", 0.0, False), ("asombro", 0.5, False), ("neutral", 0.0, True)):
            tmp = "/tmp/_c3d_%s.png" % os.getpid()
            dt = est.render(q, ex, tmp, boca, parp)
            im = cv2.imread(tmp, cv2.IMREAD_UNCHANGED)
            a = im[..., 3:4].astype(np.float32) / 255
            fondo = np.array([120, 140, 100], np.float32)
            fila.append((im[..., :3] * a + fondo * (1 - a)).astype(np.uint8)[::2, ::2])
            print(q, ex, "%.1fs" % dt, flush=True)
        filas.append(np.hstack(fila))
    cv2.imwrite(str(ruta), np.vstack(filas))


def nombre_sprite(persona, expr, nivel_boca, parp):
    return "%s_%s_%d_%d.png" % (persona, expr, nivel_boca, int(parp))


def atlas(personas, muestras=22):
    ATLAS.mkdir(parents=True, exist_ok=True)
    est = Estudio(muestras=muestras)
    t0 = time.time()
    n = 0
    for q in personas:
        for ex in EXPRESIONES:
            if ex in SOLO_PERSONA and q not in SOLO_PERSONA[ex]:
                continue
            for nb, boca in enumerate(BOCA_NIVELES):
                for parp in (False, True):
                    if parp and nb > 0:
                        continue                                  # el parpadeo solo con la boca quieta (en otro caso se ve el cuadro abierto)
                    f = ATLAS / nombre_sprite(q, ex, nb, parp)
                    if f.exists():
                        continue
                    est.render(q, ex, f, boca, parp)
                    n += 1
                    if n % 10 == 0:
                        print("%d sprites · %.0f min" % (n, (time.time() - t0) / 60), flush=True)
    print("ATLAS COMPLETO", flush=True)


if __name__ == "__main__":
    if len(sys.argv) >= 4 and sys.argv[1] == "prueba":
        _hoja(sys.argv[2].split(","), sys.argv[3])
    elif len(sys.argv) >= 2 and sys.argv[1] == "atlas":
        atlas(sys.argv[2:] or list(PERSONAS))
