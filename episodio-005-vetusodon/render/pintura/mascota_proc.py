"""La mascota (libro gordo con patas) dibujada por código: malla con textura procedural + rasterizador propio (raster3d). Sin Blender ni Cycles ni fotos.

Cuerpo (m): x = hacia donde mira (cabeza = canto corto con los ojos), y = a la izquierda del libro, z = arriba. El lomo queda en −y (a la derecha del libro): al mirar a la izquierda
del cuadro se ven las hojas del lado cercano, como en el boceto. Forma: tapas de cuero levemente combadas (más gruesas al centro) y un BLOQUE DE HOJAS que abulta en el canto
(«muchas hojas llenando el libro»), con las hojas en capas; la tapa se abre como hocico (bisagra en el lomo). La mano de seis dedos va CENTRADA en la tapa.

  m = MascotaProc(px=640)             # misma vista que las secuencias Cycles: cámara según pose["cam"] = (elevación°, giro°, distancia m, focal mm), sensor 36 mm
  rgba_premult, ax, ay = m.capa(pose) # pose = dict de `mascota_mapa.pose3d` (claves de POSE0)
  python mascota_proc.py hoja salida.png [px]      # hoja de contacto de poses base
"""
import math
import sys
from pathlib import Path

import cv2
import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
from pintura import raster3d as R3  # noqa: E402
from pintura import libro_tex as LT  # noqa: E402

# ------------------------------------------------------------------ medidas (m)
HX, HY = 0.40, 0.29                  # medio largo y medio ancho del bloque de hojas
T_BORDE, T_CENTRO = 0.078, 0.146     # medio grosor del bloque en el borde y en el centro (combado de las tapas)
P_ABOMBE = 0.70
BOM = 0.050                          # cuánto abulta el canto de hojas hacia afuera a media altura
BOM_LOMO = 0.060
TAPA = 0.022                         # grosor de tapa
SOBRE = 0.024                        # cuánto sobresale la tapa del bloque
RC = 0.040                           # radio de las esquinas
LEG1, LEG2 = 0.135, 0.135
RADIO_PATA = 0.047
ALTURA_CADERA = 0.415                # suelo → centro del libro en reposo (coincide con mascota_mapa.ALT_CADERA)
HIP_LOCAL = [(+0.255, -0.165), (+0.255, +0.165), (-0.255, -0.165), (-0.255, +0.165)]

POSE0 = dict(pos=(0.0, 0.0, 0.0), rot=(0.0, 0.0, 0.0), squash=(1.0, 1.0, 1.0), boca=0.0, parpadeo=0.0, mirada=(0.0, 0.0), fase=None, paso=0.16, alzada=0.09,
             patas_local=None, cola=0.0, t_cola=0.0, cejas=0.0, cejas_alt=0.0, cam=(24.0, 20.0, 3.2, 70.0), luz=((255, 214, 150), (150, 160, 210), 4.5), ancho=1.0, ojo_esc=1.0)


def esp(x, y):
    """Medio grosor del bloque en (x, y): fino en el borde, combado al centro."""
    u = np.clip(1 - (np.asarray(x) / HX) ** 2, 0, 1)
    v = np.clip(1 - (np.asarray(y) / HY) ** 2, 0, 1)
    return T_BORDE + (T_CENTRO - T_BORDE) * (u * v) ** P_ABOMBE


# ------------------------------------------------------------------ lazo redondeado (perímetro)
def _lazo(a, b, r, n_arc=9, paso=0.012):
    """Perímetro de un rectángulo redondeado empezando por el lado del lomo (−y). Devuelve puntos (x, y, nx, ny) y el número de puntos del tramo recto del lomo."""
    P = []
    def recta(x0, y0, x1, y1, nx, ny):
        L = math.hypot(x1 - x0, y1 - y0)
        n = max(2, int(L / paso))
        for i in range(n):
            t = i / n
            P.append((x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, nx, ny))
    def arco(cx, cy, a0, a1):
        for i in range(n_arc):
            t = a0 + (a1 - a0) * i / n_arc
            P.append((cx + r * math.cos(t), cy + r * math.sin(t), math.cos(t), math.sin(t)))
    recta(-a + r, -b, a - r, -b, 0, -1)
    n_lomo = len(P)
    arco(a - r, -b + r, -math.pi / 2, 0)
    recta(a, -b + r, a, b - r, 1, 0)
    arco(a - r, b - r, 0, math.pi / 2)
    recta(a - r, b, -a + r, b, 0, 1)
    arco(-a + r, b - r, math.pi / 2, math.pi)
    recta(-a, b - r, -a, -b + r, -1, 0)
    arco(-a + r, -b + r, math.pi, 1.5 * math.pi)
    P.append(P[0])                                              # cierra el lazo
    return np.array(P), n_lomo


def _orienta(V, N, F):
    a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    fn = np.cross(b - a, c - a)
    s = np.sum(fn * (N[F[:, 0]] + N[F[:, 1]] + N[F[:, 2]]), axis=1)
    F = F.copy()
    mal = s < 0
    F[mal] = F[mal][:, [0, 2, 1]]
    return F


def _pared(pts, zt, zb, bom, nv=16, u0=0.0, u1=1.0, expo=0.7):
    """Pared que cuelga del perímetro: de zt (arriba) a zb (abajo) con abultamiento hacia afuera bom·sin(πs)^expo. Devuelve V, N, UV, F."""
    n = len(pts)
    s = np.linspace(0, 1, nv)
    x, y, nx, ny = pts[:, 0:1], pts[:, 1:2], pts[:, 2:3], pts[:, 3:4]
    zt = np.asarray(zt)[:, None]
    zb = np.asarray(zb)[:, None]
    bs = bom * np.sin(np.pi * s) ** expo
    dbs = bom * expo * np.pi * np.cos(np.pi * s) * np.maximum(np.sin(np.pi * s), 1e-3) ** (expo - 1)
    X = x + nx * bs[None, :]
    Y = y + ny * bs[None, :]
    Z = zt + (zb - zt) * s[None, :]
    V = np.stack([X, Y, Z], -1).reshape(-1, 3)
    dz = (zb - zt) / 1.0                                                           # por unidad de s
    Nx = -dz * nx + 0 * s[None, :]
    Ny = -dz * ny + 0 * s[None, :]
    Nz = np.zeros((n, nv)) + dbs[None, :]
    N = np.stack([np.broadcast_to(Nx, (n, nv)), np.broadcast_to(Ny, (n, nv)), Nz], -1).reshape(-1, 3)
    N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-12
    d = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(pts[:, 0]), np.diff(pts[:, 1])))])
    uu = u0 + (u1 - u0) * (d / max(d[-1], 1e-9))
    UV = np.stack([np.broadcast_to(uu[:, None], (n, nv)), np.broadcast_to(s[None, :], (n, nv))], -1).reshape(-1, 2)
    F = []
    for i in range(n - 1):
        for j in range(nv - 1):
            a = i * nv + j
            b = (i + 1) * nv + j
            c = (i + 1) * nv + j + 1
            dd = i * nv + j + 1
            F.append((a, b, c))
            F.append((a, c, dd))
    F = _orienta(V, N, np.array(F, np.int32))
    return V, N, UV, F


def _tapa_malla(cara_inferior=False, nu=64, nv=46, subir=0.0, desplazar=0.0):
    """Tapa combada (rectángulo redondeado con borde que cae); cara_inferior = tapa de abajo (espejo en z). Devuelve V, N, UV, F con UV de la portada (0,0 = −x,+y)."""
    A, B = HX + SOBRE, HY + SOBRE
    us = np.linspace(-1, 1, nu)
    vs = np.linspace(-1, 1, nv)
    U, W = np.meshgrid(us, vs, indexing="ij")
    X, Y = U * A, W * B
    # esquinas redondeadas: proyecta los vértices de las esquinas sobre el arco
    cx, cy = A - RC, B - RC
    ax, ay = np.abs(X) - cx, np.abs(Y) - cy
    en = (ax > 0) & (ay > 0)
    d = np.hypot(ax, ay)
    k = np.where(en & (d > RC), RC / np.maximum(d, 1e-9), 1.0)
    X = np.where(en, np.sign(X) * (cx + ax * k), X)
    Y = np.where(en, np.sign(Y) * (cy + ay * k), Y)
    Xc, Yc = np.clip(X, -HX, HX), np.clip(Y, -HY, HY)
    over = (np.abs(X) - HX).clip(0) + (np.abs(Y) - HY).clip(0)
    Z = esp(Xc, Yc) + 0.004 - TAPA * 0.35 * (over / SOBRE).clip(0, 1.6) ** 2 + subir
    if cara_inferior:
        Z = -Z
    V = np.stack([X, Y, Z], -1).reshape(-1, 3)
    UV = np.stack([(X + A) / (2 * A), 1 - (Y + B) / (2 * B)], -1).reshape(-1, 2)
    F = []
    for i in range(nu - 1):
        for j in range(nv - 1):
            a = i * nv + j
            b = (i + 1) * nv + j
            c = (i + 1) * nv + j + 1
            dd = i * nv + j + 1
            F.append((a, b, c))
            F.append((a, c, dd))
    F = np.array(F, np.int32)
    N = R3.normales(V, F)
    sgn = -1.0 if cara_inferior else 1.0
    F = _orienta(V, np.broadcast_to(np.array([0, 0, sgn]), V.shape), F)
    N = R3.normales(V, F)
    return V, N, UV, F


def _rot(rx, ry, rz):
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    Rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return Rz @ Ry @ Rx


def _elip(centro, radios, rot=None, nu=18, nv=12):
    V, N, UV, F = R3.esfera((0, 0, 0), radios, nu, nv)
    F = _orienta(V, N, F)
    if rot is not None:
        V = V @ rot.T
        N = N @ rot.T
    return V + np.array(centro)[None, :], N, UV, F


def _rodilla(cadera, pie, polo):
    d = pie - cadera
    dist = min(max(np.linalg.norm(d), 0.06), LEG1 + LEG2 - 1e-3)
    dirn = d / (np.linalg.norm(d) + 1e-12)
    a = (LEG1 ** 2 - LEG2 ** 2 + dist ** 2) / (2 * dist)
    h = math.sqrt(max(LEG1 ** 2 - a ** 2, 0.0))
    perp = polo - dirn * np.dot(polo, dirn)
    if np.linalg.norm(perp) < 1e-4:
        perp = np.cross([0, 0, 1.0], dirn)
    perp = perp / (np.linalg.norm(perp) + 1e-12)
    return cadera + dirn * a + perp * h, cadera + dirn * dist


class MascotaProc:
    def __init__(self, px=640, ssaa=2, res_tex=1500, semilla=3):
        self.px = px
        self.S = ssaa
        t_top = LT.tapa_superior(res_tex, semilla)
        self.T = dict(
            top=t_top, bot=LT.contraportada(1000, 5), canto=LT.canto_paginas(2048, 384), lomo=LT.lomo(1024, 256), hojas=LT.hojas_arriba(1000), guarda=LT.guarda(1000),
            rim=LT.liso((86, 24, 34)), goma=LT.negro_goma(), ojo=LT.liso((12, 8, 14)), brillo=LT.liso((255, 255, 255)), oliva=LT.liso((150, 140, 46)), laton=LT.liso((214, 160, 52)))
        for k, v in self.T.items():
            self.T[k] = np.ascontiguousarray(v.astype(np.float32))
        self._estatico()

    # ---------------------------------------------------------- mallas del libro (sistema del cuerpo)
    def _estatico(self):
        A, B = HX + SOBRE, HY + SOBRE
        # tapas
        self.m_top = _tapa_malla(False)
        self.m_bot = _tapa_malla(True)
        self.m_guarda = _tapa_malla(False, subir=-TAPA)
        V, N, UV, F = self.m_guarda
        self.m_guarda = (V, -N, UV, F[:, [0, 2, 1]].copy())
        # canto de las tapas (cae hasta el grosor de la tapa)
        pts, n_lomo = _lazo(A, B, RC)
        over = np.full(len(pts), SOBRE)
        zt = esp(np.clip(pts[:, 0], -HX, HX), np.clip(pts[:, 1], -HY, HY)) + 0.004 - TAPA * 0.35 * (np.full(len(pts), 1.0)) ** 2
        # el borde de la tapa se calcula igual que la malla: sobresale SOBRE en x e y (en las esquinas, solo cuenta el exceso real)
        ox = np.abs(pts[:, 0]) - HX
        oy = np.abs(pts[:, 1]) - HY
        ov = np.clip(ox, 0, None) + np.clip(oy, 0, None)
        zt = esp(np.clip(pts[:, 0], -HX, HX), np.clip(pts[:, 1], -HY, HY)) + 0.004 - TAPA * 0.35 * (ov / SOBRE).clip(0, 1.6) ** 2
        self.m_rim_top = _pared(pts, zt, zt - TAPA, 0.0, nv=4)
        self.m_rim_bot = _pared(pts, -zt, -zt + TAPA, 0.0, nv=4)
        V, N, UV, F = self.m_rim_bot
        # bloque de hojas: pared en torno al borde del bloque; el tramo del lomo se dibuja con otra textura
        ptsb, n_lomo_b = _lazo(HX, HY, RC * 0.9)
        zt_b = esp(np.clip(ptsb[:, 0], -HX, HX), np.clip(ptsb[:, 1], -HY, HY)) + 0.002
        self.m_lomo = _pared(ptsb[: n_lomo_b + 1], zt_b[: n_lomo_b + 1], -zt_b[: n_lomo_b + 1], BOM_LOMO, nv=22, expo=0.6)
        self.m_paginas = _pared(ptsb[n_lomo_b:], zt_b[n_lomo_b:], -zt_b[n_lomo_b:], BOM, nv=26, expo=0.6)
        # cara superior del bloque de hojas (se ve al abrir la tapa)
        nu, nv = 40, 30
        us, vs = np.linspace(-1, 1, nu), np.linspace(-1, 1, nv)
        U, W = np.meshgrid(us, vs, indexing="ij")
        X, Y = U * HX, W * HY
        Z = esp(X, Y) - 0.004
        V = np.stack([X, Y, Z], -1).reshape(-1, 3)
        UV = np.stack([(X + HX) / (2 * HX), 1 - (Y + HY) / (2 * HY)], -1).reshape(-1, 2)
        F = []
        for i in range(nu - 1):
            for j in range(nv - 1):
                a, b, c, d = i * nv + j, (i + 1) * nv + j, (i + 1) * nv + j + 1, i * nv + j + 1
                F += [(a, b, c), (a, c, d)]
        F = np.array(F, np.int32)
        N = R3.normales(V, F)
        F = _orienta(V, np.broadcast_to(np.array([0, 0, 1.0]), V.shape), F)
        self.m_hojas_arriba = (V, R3.normales(V, F), UV, F)

    # ---------------------------------------------------------- cámara y luz
    def _camara(self, P):
        el, az, dist, f = P["cam"]
        el, az = math.radians(el), math.radians(az)
        px_, py_, pz_ = P["pos"]
        tgt = np.array([px_, py_, 0.30 + pz_ * 0.5])
        pos = tgt + np.array([dist * math.cos(el) * math.sin(az), -dist * math.cos(el) * math.cos(az), dist * math.sin(el)])
        fw = tgt - pos
        fw /= np.linalg.norm(fw)
        rt = np.cross(fw, [0, 0, 1.0])
        rt /= np.linalg.norm(rt)
        up = np.cross(rt, fw)
        return pos, rt, up, fw, f * self.px * self.S / 36.0

    def _luz(self, P, rt, up, fw):
        sol_c, cielo_c, e = P["luz"]
        k = min(1.15, 0.55 + 0.13 * e)
        Lw = np.array([-0.38, -0.70, 0.61])
        Lw /= np.linalg.norm(Lw)
        cam = lambda v: np.array([np.dot(v, rt), np.dot(v, up), np.dot(v, fw)])
        sol = np.array(sol_c, float) / 255.0 * 0.82 * k
        cielo = np.array(cielo_c, float) / 255.0 * 0.62
        suelo = np.array([0.34, 0.28, 0.22])
        rimw = np.array([0.5, 0.65, 0.47])
        rimw /= np.linalg.norm(rimw)
        z = np.array([0, 0, 1.0])
        return np.concatenate([cam(Lw), sol, cielo, suelo, cam(z), cielo * 1.1, cam(rimw)]).astype(np.float32)

    # ---------------------------------------------------------- dibujo
    def capa(self, pose, con_suelo=False):
        P = dict(POSE0)
        P.update(pose)
        S = self.S
        W = self.px * S
        col = np.zeros((W, W, 4), np.float32)
        zb = np.zeros((W, W), np.float32)
        pos, rt, up, fw, f = self._camara(P)
        luz = self._luz(P, rt, up, fw)
        Mcam = np.stack([rt, up, fw])                                                # filas: mundo → cámara
        cx = cy = W / 2.0
        px_, py_, pz_ = P["pos"]
        rx, ry, rz = [math.radians(a) for a in P["rot"]]
        sx, sy, sz = P["squash"]
        Sc = np.diag([sx, sy * P["ancho"], sz])
        Sinv = np.linalg.inv(Sc)
        R = _rot(rx, ry, rz)
        base_z = ALTURA_CADERA + pz_
        if P["fase"] is not None:
            base_z += 0.012 * abs(math.sin(2 * math.pi * P["fase"] * 2))
        raiz = np.array([px_, py_, base_z])
        M = R @ Sc                                                                   # cuerpo → mundo (lineal)
        Mn = R @ Sinv.T                                                              # normales

        def dibuja(malla, tex, kd=1.0, ks=0.0, brillo=20.0, emis=0.0, dobl=0.0, krim=0.0, tinte=(1, 1, 1), local=None, mundo=False):
            V, N, UV, F = malla
            if local is not None:
                V, N = local(V, N)
            if mundo:
                Vw, Nw = V, N
            else:
                Vw = V @ M.T + raiz
                Nw = N @ Mn.T
                Nw = Nw / (np.linalg.norm(Nw, axis=1, keepdims=True) + 1e-12)
            Vc = (Vw - pos) @ Mcam.T
            Nc = Nw @ Mcam.T
            mat = np.array([kd, ks, brillo, emis, dobl, tinte[0], tinte[1], tinte[2], 0, krim, 0, 0], np.float32)
            R3.malla(col, zb, np.ascontiguousarray(Vc, np.float32), np.ascontiguousarray(Nc, np.float32), np.ascontiguousarray(UV, np.float32),
                     np.ascontiguousarray(F, np.int32), self.T[tex], mat, luz, f, cx, cy)

        # ---- bisagra de la tapa: gira alrededor del lomo (−y), eje x
        th = math.radians(62.0 * P["boca"])
        yh, zh = -(HY + SOBRE) + 0.004, float(esp(0, HY)) * 0.6
        ch, sh = math.cos(th), math.sin(th)
        Rh = np.array([[1, 0, 0], [0, ch, -sh], [0, sh, ch]])

        def tapa_gira(V, N):
            if abs(th) < 1e-6:
                return V, N
            o = np.array([0.0, yh, zh])
            return (V - o) @ Rh.T + o, N @ Rh.T

        dibuja(self.m_top, "top", 1.0, 0.16, 16.0, krim=0.14, local=tapa_gira)
        dibuja(self.m_guarda, "guarda", 0.9, 0.0, local=tapa_gira, dobl=1.0)
        dibuja(self.m_rim_top, "rim", 0.9, 0.06, 12.0, local=tapa_gira, dobl=1.0)
        dibuja(self.m_bot, "bot", 1.0, 0.10, 14.0, krim=0.12)
        dibuja(self.m_rim_bot, "rim", 0.9, 0.06, 12.0, dobl=1.0)
        dibuja(self.m_paginas, "canto", 0.95, 0.03, 10.0, krim=0.10)
        dibuja(self.m_lomo, "lomo", 0.95, 0.14, 12.0, krim=0.12)
        dibuja(self.m_hojas_arriba, "hojas", 0.95, 0.0)

        # ---- ojos, brillos y cejas en el canto de la cabeza (+x)
        mx, mz = P["mirada"]
        oe = P["ojo_esc"]
        cierre = P["parpadeo"]
        for sy_ in (-1, 1):
            c = np.array([HX + BOM * 0.70 + 0.022, sy_ * 0.105 + 0.006 * mx, 0.004 + 0.008 * mz])
            rad = np.array([(0.030 + 0.005 * cierre) * oe, (0.034 + 0.008 * cierre) * oe, 0.040 * oe * (1 - 0.86 * cierre)])
            dibuja(_elip(c, rad, nu=22, nv=16), "ojo", 0.9, 1.0, 70.0, krim=0.9)
            if cierre < 0.7:                                                         # brillo en la córnea (sobre la superficie, hacia la cámara y arriba)
                d = np.array([0.70, -0.30 + 0.15 * mx, 0.62 + 0.1 * mz])
                d /= np.linalg.norm(d)
                cb = c + rad * d * 0.90
                dibuja(_elip(cb, np.array([0.0055, 0.0085, 0.0100]) * oe, nu=10, nv=8), "brillo", 0.0, 0.0, 10.0, emis=0.95)
            ang = P["cejas"] * math.radians(24) * (1 if sy_ > 0 else -1)
            cj = np.array([HX + BOM * 0.5 + 0.030, sy_ * 0.105, 0.064 + 0.016 * max(P["cejas_alt"], -0.5) + 0.008 * (oe - 1)])
            dibuja(_elip(cj, (0.016, 0.034, 0.008), rot=_rot(ang, 0, 0)), "goma", 0.9, 0.4, 24.0)

        # ---- cinta marcapáginas (cola): tira continua que cuelga del canto de atrás (−x) y ondea
        w = P["cola"]
        cen = []
        for i in range(9):
            ond = math.sin(P["t_cola"] * 2 * math.pi - 0.7 * i) * (0.25 + 0.75 * abs(w))
            cen.append([-HX - BOM * 0.5 - 0.02 - 0.036 * i * (1 - 0.05 * i), 0.034 * i * ond * (0.4 + 0.6 * abs(w)) + 0.10 * w * (i / 8.0) ** 2, -0.015 - 0.032 * i * (1 - 0.35 * abs(w))])
        cen = np.array(cen)
        ej = np.tile(np.array([[0.0, 1.0, 0.0]]), (9, 1))
        anc = 0.034 * (1 - 0.12 * np.arange(9) / 8.0)
        Vr = np.concatenate([cen - ej * anc[:, None], cen + ej * anc[:, None]])
        Fr = []
        for i in range(8):
            Fr += [(i, i + 1, 9 + i + 1), (i, 9 + i + 1, 9 + i)]
        Fr = np.array(Fr, np.int32)
        Nr = R3.normales(Vr, Fr)
        Ur = np.stack([np.tile(np.linspace(0, 1, 9), 2), np.repeat([0.0, 1.0], 9)], -1)
        dibuja((Vr, Nr, Ur, Fr), "oliva", 0.9, 0.25, 20.0, dobl=1.0)

        # ---- patas (negras de goma): cadera bajo la tapa inferior, rodilla por IK, pie con zapatilla
        for k in range(4):
            hx, hy = HIP_LOCAL[k]
            zc = -(float(esp(hx, hy)) + 0.004 + TAPA) + 0.012
            cadera = M @ np.array([hx, hy, zc]) + raiz
            if P["patas_local"] is not None:
                pie = M @ np.array(P["patas_local"][k]) + raiz
            elif P["fase"] is not None:
                fase = (P["fase"] + (0.0 if k in (0, 3) else 0.5)) % 1.0
                if fase < 0.55:
                    ex = P["paso"] / 2 - P["paso"] * fase / 0.55
                    lz = 0.0
                else:
                    v = (fase - 0.55) / 0.45
                    ex = -P["paso"] / 2 + P["paso"] * v
                    lz = P["alzada"] * math.sin(math.pi * v)
                cr, sr = math.cos(rz), math.sin(rz)
                pie = np.array([px_ + (hx + ex) * cr - hy * sr, py_ + (hx + ex) * sr + hy * cr, 0.030 + lz])
            else:
                cr, sr = math.cos(rz), math.sin(rz)
                pie = np.array([px_ + hx * cr - hy * sr, py_ + hx * sr + hy * cr, 0.030])
            polo = R @ np.array([1.0, 0, 0] if k < 2 else [-1.0, 0, 0])
            rod, pie2 = _rodilla(cadera, pie, polo)
            for a_, b_, ra, rb in ((cadera, rod, RADIO_PATA * 1.08, RADIO_PATA * 0.92), (rod, pie2, RADIO_PATA * 0.92, RADIO_PATA * 0.80)):
                V, N, UV, F = R3.tubo(a_, b_, ra, rb, n=14)
                dibuja((V, N, UV, F), "goma", 0.9, 0.45, 28.0, krim=0.6, mundo=True)
            dibuja(_elip(rod, (RADIO_PATA * 0.93,) * 3, nu=14, nv=9), "goma", 0.9, 0.45, 28.0, krim=0.6, mundo=True)
            dibuja(_elip(cadera, (RADIO_PATA * 1.08,) * 3, nu=14, nv=9), "goma", 0.9, 0.45, 28.0, krim=0.6, mundo=True)
            V, N, UV, F = _elip(pie2 + np.array([0.012, 0, -0.006]), (RADIO_PATA * 1.5, RADIO_PATA * 1.12, RADIO_PATA * 0.80), rot=_rot(0, 0, rz), nu=18, nv=10)
            dibuja((V, N, UV, F), "goma", 0.9, 0.5, 30.0, krim=0.6, mundo=True)

        # ---- reducción de muestreo y recorte
        pre = cv2.resize(col, (self.px, self.px), interpolation=cv2.INTER_AREA)
        # ancla: punto del suelo bajo el libro
        p = np.array([px_, py_, 0.0])
        c = Mcam @ (p - pos)
        ax = (cx + f * c[0] / c[2]) / S
        ay = (cy - f * c[1] / c[2]) / S
        return np.clip(pre, 0, 1), float(ax), float(ay)


    def libro_solo(self, W, H, R, centro, cam_pos, cam_tgt, f_px, boca=0.0, ssaa=1, luz=None):
        """Solo el libro (sin patas ni ojos) en cualquier orientación, para la intro: R = rotación cuerpo→mundo (3×3), centro en el mundo, cámara mirando a cam_tgt (arriba = +y).
        Devuelve RGBA premultiplicado (H, W, 4)."""
        S = ssaa
        Wd, Hd = W * S, H * S
        col = np.zeros((Hd, Wd, 4), np.float32)
        zb = np.zeros((Hd, Wd), np.float32)
        pos = np.array(cam_pos, float)
        fw = np.array(cam_tgt, float) - pos
        fw /= np.linalg.norm(fw)
        rt = np.cross(fw, [0, 1.0, 0])
        if np.linalg.norm(rt) < 1e-6:
            rt = np.array([1.0, 0, 0])
        rt /= np.linalg.norm(rt)
        up = np.cross(rt, fw)
        Mcam = np.stack([rt, up, fw])
        P = dict(POSE0)
        if luz is not None:
            P["luz"] = luz
        lz = self._luz(P, rt, up, fw)
        # la luz de la intro viene de arriba a la izquierda de la cámara: se reemplaza la dirección del sol
        sol = np.array([-0.45, 0.55, -0.70])
        sol /= np.linalg.norm(sol)
        lz[0:3] = (-sol) @ Mcam.T
        lz[12:15] = np.array([0, 1.0, 0]) @ Mcam.T
        lz[18:21] = np.array([0.5, 0.3, -0.8]) @ Mcam.T
        M = np.asarray(R, float)
        raiz = np.asarray(centro, float)
        cx, cy = Wd / 2.0, Hd / 2.0
        f = f_px * S

        def dibuja(malla, tex, kd=1.0, ks=0.0, brillo=20.0, dobl=0.0, krim=0.0, local=None):
            V, N, UV, F = malla
            if local is not None:
                V, N = local(V, N)
            Vw = V @ M.T + raiz
            Nw = N @ M.T
            Vc = (Vw - pos) @ Mcam.T
            Nc = Nw @ Mcam.T
            mat = np.array([kd, ks, brillo, 0.0, dobl, 1, 1, 1, 0, krim, 0, 0], np.float32)
            R3.malla(col, zb, np.ascontiguousarray(Vc, np.float32), np.ascontiguousarray(Nc, np.float32), np.ascontiguousarray(UV, np.float32),
                     np.ascontiguousarray(F, np.int32), self.T[tex], mat, lz, f, cx, cy)

        th = math.radians(62.0 * boca)
        yh, zh = -(HY + SOBRE) + 0.004, float(esp(0, HY)) * 0.6
        ch, sh = math.cos(th), math.sin(th)
        Rh = np.array([[1, 0, 0], [0, ch, -sh], [0, sh, ch]])

        def gira(V, N):
            if abs(th) < 1e-6:
                return V, N
            o = np.array([0.0, yh, zh])
            return (V - o) @ Rh.T + o, N @ Rh.T

        dibuja(self.m_top, "top", 1.05, 0.22, 16.0, krim=0.14, local=gira)
        dibuja(self.m_guarda, "guarda", 0.9, 0.0, local=gira, dobl=1.0)
        dibuja(self.m_rim_top, "rim", 0.9, 0.06, 12.0, local=gira, dobl=1.0)
        dibuja(self.m_bot, "bot", 1.0, 0.10, 14.0, krim=0.12)
        dibuja(self.m_rim_bot, "rim", 0.9, 0.06, 12.0, dobl=1.0)
        dibuja(self.m_paginas, "canto", 0.95, 0.03, 10.0, krim=0.10)
        dibuja(self.m_lomo, "lomo", 0.95, 0.14, 12.0, krim=0.12)
        dibuja(self.m_hojas_arriba, "hojas", 0.95, 0.0)
        out = cv2.resize(col, (W, H), interpolation=cv2.INTER_AREA) if S > 1 else col
        return np.clip(out, 0, 1)


def a_png(pre, ruta):
    a = pre[..., 3:4]
    rgb = np.where(a > 1e-4, pre[..., :3] / np.maximum(a, 1e-4), 0.0)
    im = np.concatenate([rgb, a], -1)
    im = (np.clip(im, 0, 1) * 255 + 0.5).astype(np.uint8)
    cv2.imwrite(str(ruta), cv2.cvtColor(im, cv2.COLOR_RGBA2BGRA))


POSES_BASE = {
    "reposo_3_4": dict(cam=(22, 38, 3.3, 70)),
    "perfil": dict(cam=(10, 0, 3.4, 70)),
    "arriba": dict(cam=(62, 15, 3.4, 70)),
    "andar_a": dict(fase=0.12, cam=(14, 12, 3.4, 70), cola=0.7),
    "andar_b": dict(fase=0.62, cam=(14, 12, 3.4, 70), cola=-0.7),
    "ladrido": dict(boca=1.0, squash=(1.05, 1.0, 0.95), cam=(16, 28, 3.3, 70)),
    "parpadeo": dict(parpadeo=1.0, cam=(14, 62, 2.8, 70), mirada=(0.5, 0.3), cejas=-0.6),
    "salto": dict(pos=(0, 0, 0.30), squash=(0.92, 0.92, 1.18), patas_local=[(0.22, -0.2, -0.28), (0.24, 0.15, -0.30), (-0.20, -0.18, -0.22), (-0.22, 0.2, -0.24)], cam=(12, 20, 3.8, 70)),
    "cayendo": dict(rot=(180, 0, 12), pos=(0, 0, 0.08), patas_local=[(0.34, -0.25, -0.30), (0.28, 0.28, -0.34), (-0.30, -0.22, -0.28), (-0.34, 0.26, -0.33)], cam=(18, 20, 3.6, 70)),
}


def hoja(ruta, px=360):
    m = MascotaProc(px=px)
    ims = []
    for nombre, p in POSES_BASE.items():
        pre, ax, ay = m.capa(p)
        fondo = np.full((px, px, 3), (0.62, 0.70, 0.55), np.float32)
        im = fondo * (1 - pre[..., 3:4]) + pre[..., :3]
        ims.append(np.clip(im, 0, 1))
    filas = [np.hstack(ims[i: i + 3]) for i in range(0, 9, 3)]
    out = (np.vstack(filas) * 255).astype(np.uint8)
    cv2.imwrite(str(ruta), cv2.cvtColor(out, cv2.COLOR_RGB2BGR))


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "hoja":
        hoja(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 360)
