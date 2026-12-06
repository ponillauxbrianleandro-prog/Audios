"""Pelaje por hebras reales: cada hebra nace de una raíz pegada a la piel (tubo con volumen) y tiene su propia longitud, rigidez, amortiguación,
masa y fase. La punta se retrasa respecto del cuerpo con un resorte amortiguado (inercia real) y el viento la sacude; se dibuja como trazo cónico
(raíz oscura → punta clara) con luz, sombra de contacto y brillo de borde.
Los tubos (cuerpo, cuello, cola, patas, cabeza…) se describen por estaciones: centro, marco (T, U, L) y radios (a arriba/abajo, b lateral).
"""
import numpy as np
from numba import njit

from . import raster as R


@njit(cache=True, fastmath=True)
def superficie(C, T, U, Lf, A, Bw, s, phi):
    """Punto y normal sobre un tubo en la coordenada de estación s (float) y ángulo phi. → px,py,pz, nx,ny,nz"""
    M = C.shape[0]
    k = int(s)
    if k < 0:
        k = 0
    if k > M - 2:
        k = M - 2
    f = s - k
    if f < 0.0:
        f = 0.0
    if f > 1.0:
        f = 1.0
    cx = C[k, 0] + (C[k + 1, 0] - C[k, 0]) * f
    cy = C[k, 1] + (C[k + 1, 1] - C[k, 1]) * f
    cz = C[k, 2] + (C[k + 1, 2] - C[k, 2]) * f
    ux = U[k, 0] + (U[k + 1, 0] - U[k, 0]) * f
    uy = U[k, 1] + (U[k + 1, 1] - U[k, 1]) * f
    uz = U[k, 2] + (U[k + 1, 2] - U[k, 2]) * f
    lx = Lf[k, 0] + (Lf[k + 1, 0] - Lf[k, 0]) * f
    ly = Lf[k, 1] + (Lf[k + 1, 1] - Lf[k, 1]) * f
    lz = Lf[k, 2] + (Lf[k + 1, 2] - Lf[k, 2]) * f
    a = A[k] + (A[k + 1] - A[k]) * f
    b = Bw[k] + (Bw[k + 1] - Bw[k]) * f
    cp, sp = np.cos(phi), np.sin(phi)
    px = cx + a * cp * ux + b * sp * lx
    py = cy + a * cp * uy + b * sp * ly
    pz = cz + a * cp * uz + b * sp * lz
    # normal de la elipse
    ca = cp / max(a, 1e-4)
    sb = sp / max(b, 1e-4)
    nx = ca * ux + sb * lx
    ny = ca * uy + sb * ly
    nz = ca * uz + sb * lz
    nn = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-9
    # tangente local (hacia estación siguiente) para el flujo
    return px, py, pz, nx / nn, ny / nn, nz / nn


@njit(cache=True, fastmath=True)
def tangente(C, T, s):
    M = C.shape[0]
    k = int(s)
    if k < 0:
        k = 0
    if k > M - 2:
        k = M - 2
    f = s - k
    tx = T[k, 0] + (T[k + 1, 0] - T[k, 0]) * f
    ty = T[k, 1] + (T[k + 1, 1] - T[k, 1]) * f
    tz = T[k, 2] + (T[k + 1, 2] - T[k, 2]) * f
    n = np.sqrt(tx * tx + ty * ty + tz * tz) + 1e-9
    return tx / n, ty / n, tz / n


@njit(cache=True, fastmath=True)
def raices(C, T, U, Lf, A, Bw, rs, rphi, P, N, Tg):
    """Posición, normal y tangente de cada raíz (para la dinámica y el dibujo)."""
    for i in range(rs.shape[0]):
        px, py, pz, nx, ny, nz = superficie(C, T, U, Lf, A, Bw, rs[i], rphi[i])
        P[i, 0], P[i, 1], P[i, 2] = px, py, pz
        N[i, 0], N[i, 1], N[i, 2] = nx, ny, nz
        tx, ty, tz = tangente(C, T, rs[i])
        Tg[i, 0], Tg[i, 1], Tg[i, 2] = tx, ty, tz


@njit(cache=True, fastmath=True)
def dinamica(P, P1, P2, O, V, par, dt, viento, t, sacudida, nsub):
    """Retraso de la punta de cada hebra: o'' = -k o - c o' - m a_raiz + viento. P, P1, P2 = raíz ahora / cuadro anterior / dos cuadros atrás.
    par[i] = (k, c, m, fase, largo)."""
    for i in range(P.shape[0]):
        ax = (P[i, 0] - 2.0 * P1[i, 0] + P2[i, 0]) / (dt * dt)
        ay = (P[i, 1] - 2.0 * P1[i, 1] + P2[i, 1]) / (dt * dt)
        az = (P[i, 2] - 2.0 * P1[i, 2] + P2[i, 2]) / (dt * dt)
        an = np.sqrt(ax * ax + ay * ay + az * az)
        if an > 60.0:                      # recorta golpes (cambios bruscos de pose)
            f = 60.0 / an
            ax, ay, az = ax * f, ay * f, az * f
        k, c, m, ph, L = par[i, 0], par[i, 1], par[i, 2], par[i, 3], par[i, 4]
        w = viento[2] * (0.6 * np.sin(6.2832 * (viento[3] * t + 0.9 * P[i, 0] + 0.7 * P[i, 2] + ph)) + 0.4 * np.sin(6.2832 * (2.7 * viento[3] * t + ph * 1.9)) + 0.5)
        fx = viento[0] * w * 55.0
        fz = viento[1] * w * 55.0
        fy = -9.8 * 0.35 + 0.0
        sx = sacudida * np.sin(40.0 * t + ph * 3.0) * 90.0
        h = dt / nsub
        for s in range(nsub):
            accx = -k * O[i, 0] - c * V[i, 0] - m * ax + fx + sx
            accy = -k * O[i, 1] - c * V[i, 1] - m * ay + fy * 0.2
            accz = -k * O[i, 2] - c * V[i, 2] - m * az + fz
            V[i, 0] += accx * h
            V[i, 1] += accy * h
            V[i, 2] += accz * h
            O[i, 0] += V[i, 0] * h
            O[i, 1] += V[i, 1] * h
            O[i, 2] += V[i, 2] * h
        # tope: la punta no se aleja más de 0,7 de su largo
        on = np.sqrt(O[i, 0] ** 2 + O[i, 1] ** 2 + O[i, 2] ** 2)
        lim = 0.7 * L
        if on > lim:
            f = lim / on
            O[i, 0] *= f
            O[i, 1] *= f
            O[i, 2] *= f
            V[i, 0] *= 0.5
            V[i, 1] *= 0.5
            V[i, 2] *= 0.5


@njit(cache=True, fastmath=True)
def dibujar_pelos(fb, cam, luz, P, N, Tg, O, rl, rcol, rrad, par, dloc, erect, paso, escala_r, alfa, copias):
    """Dibuja las hebras visibles (cara hacia la cámara o de borde). dloc[i] = dirección inicial en el marco (t, n, b)."""
    xs = np.empty(4)
    ys = np.empty(4)
    for ii in range(0, P.shape[0] * copias, paso):
        cc = ii // P.shape[0]
        i = ii - cc * P.shape[0]
        nx, ny, nz = N[i, 0], N[i, 1], N[i, 2]
        vx, vy, vz = cam[0] - P[i, 0], cam[1] - P[i, 1], cam[2] - P[i, 2]
        vn = np.sqrt(vx * vx + vy * vy + vz * vz) + 1e-9
        ndv = (nx * vx + ny * vy + nz * vz) / vn
        if ndv < -0.28:
            continue
        L = par[i, 4]
        # dirección: mezcla de normal y tangente según dloc, con erizado
        tx, ty, tz = Tg[i, 0], Tg[i, 1], Tg[i, 2]
        # b = n × t  (tercer eje)
        bx = ny * tz - nz * ty
        by = nz * tx - nx * tz
        bz = nx * ty - ny * tx
        if cc > 0:                              # copias para acercamientos: otra raíz vecina y otra inclinación (determinista por hebra)
            hh = ((i * 2654435761 + cc * 40503) % 4096) / 4096.0
            hg = ((i * 97 + cc * 7919) % 4096) / 4096.0
            sx = (hh - 0.5) * 0.010
            sz = (hg - 0.5) * 0.010
            cdx = (hh - 0.5) * 0.7
            cdz = (hg - 0.5) * 0.7
        else:
            sx = sz = cdx = cdz = 0.0
        dx = (dloc[i, 0] + cdx) * tx + dloc[i, 1] * nx + (dloc[i, 2] + cdz) * bx + erect * nx
        dy = (dloc[i, 0] + cdx) * ty + dloc[i, 1] * ny + (dloc[i, 2] + cdz) * by + erect * ny
        dz = (dloc[i, 0] + cdx) * tz + dloc[i, 1] * nz + (dloc[i, 2] + cdz) * bz + erect * nz
        dn = np.sqrt(dx * dx + dy * dy + dz * dz) + 1e-9
        dx, dy, dz = dx / dn, dy / dn, dz / dn
        ox, oy, oz = O[i, 0], O[i, 1], O[i, 2]
        x0, y0, z0 = P[i, 0] + tx * sx + bx * sz, P[i, 1] + ty * sx + by * sz, P[i, 2] + tz * sx + bz * sz
        # 3 segmentos con curvatura creciente (gravedad + retraso)
        p1x = x0 + dx * L * 0.34 + ox * 0.10
        p1y = y0 + dy * L * 0.34 + oy * 0.10 - 0.02 * L
        p1z = z0 + dz * L * 0.34 + oz * 0.10
        p2x = x0 + dx * L * 0.68 + ox * 0.42
        p2y = y0 + dy * L * 0.68 + oy * 0.42 - 0.10 * L
        p2z = z0 + dz * L * 0.68 + oz * 0.42
        p3x = x0 + dx * L + ox
        p3y = y0 + dy * L + oy - 0.22 * L
        p3z = z0 + dz * L + oz
        # proyección
        rx, ry, rz = x0 - cam[0], y0 - cam[1], z0 - cam[2]
        zc0 = rx * cam[4] + rz * cam[3]
        if zc0 < 0.12:
            continue
        ok = True
        for j in range(4):
            if j == 0:
                qx, qy, qz = x0, y0, z0
            elif j == 1:
                qx, qy, qz = p1x, p1y, p1z
            elif j == 2:
                qx, qy, qz = p2x, p2y, p2z
            else:
                qx, qy, qz = p3x, p3y, p3z
            rx, ry, rz = qx - cam[0], qy - cam[1], qz - cam[2]
            xc = rx * cam[3] - rz * cam[4]
            zc = rx * cam[4] + rz * cam[3]
            if zc < 0.1:
                ok = False
                break
            xs[j] = cam[6] + cam[5] * xc / zc
            ys[j] = cam[7] - cam[5] * ry / zc
        if not ok:
            continue
        # luz
        ndl = nx * luz[0] + ny * luz[1] + nz * luz[2]
        dif = ndl if ndl > 0.0 else 0.0
        wrap = (ndl + 0.5) / 1.5
        if wrap < 0.0:
            wrap = 0.0
        rim = 1.0 - (ndv if ndv > 0.0 else 0.0)
        ao = 0.55 + 0.45 * (ny * 0.5 + 0.5)                 # vientre / interior de patas más oscuro
        kl = (luz[7] + luz[6] * (0.6 * dif + 0.4 * wrap)) * ao + 0.18 * rim * rim * luz[6]
        r0w = rrad[i] * escala_r
        rp0 = r0w * cam[5] / zc0
        rp1 = rp0 * 0.30
        cr, cg, cb = rcol[i, 0], rcol[i, 1], rcol[i, 2]
        for j in range(3):
            a0 = j / 3.0
            a1 = (j + 1) / 3.0
            rr0 = rp0 + (rp1 - rp0) * a0
            rr1 = rp0 + (rp1 - rp0) * a1
            k0 = (0.50 + 0.50 * a0) * kl
            k1 = (0.50 + 0.50 * a1) * kl
            tip0 = 1.0 + 0.16 * a0
            tip1 = 1.0 + 0.16 * a1
            R.capsula(fb, xs[j], ys[j], rr0, xs[j + 1], ys[j + 1], rr1,
                      min(1.0, cr * k0 * tip0), min(1.0, cg * k0 * tip0), min(1.0, cb * k0 * tip0),
                      min(1.0, cr * k1 * tip1), min(1.0, cg * k1 * tip1), min(1.0, cb * k1 * tip1), alfa)
