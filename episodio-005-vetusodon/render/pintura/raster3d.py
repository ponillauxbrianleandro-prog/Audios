"""Rasterizador de mallas con textura y z-buffer (numba), para objetos «duros» dibujados por código: el libro-mascota, el libro de la intro, muebles.

  malla(col, zb, P, N, UV, F, tex, mat, luz, f, cx, cy)
    col  (H, W, 4) float32 PREMULTIPLICADO (r, g, b, a), zb (H, W) float32 con 1/z (0 = vacío)
    P    (n, 3) posiciones en el espacio de la cámara (x derecha, y arriba, z hacia adelante); N (n, 3) normales (cámara); UV (n, 2) en 0..1
    F    (m, 3) índices; tex (th, tw, 3) float32 0..1 (se muestrea bilineal con borde fijo); si no hay textura se pasa una de 2×2 y UV = 0.5
    mat  (12,) = [kd, ks, brillo, emisión, doble_cara(0/1), tinte r, g, b, relieve_borde, k_rim, 0, 0]
    luz  (21,) = [Lx Ly Lz | sol rgb | cielo rgb | suelo rgb | arriba xyz (cámara) | rim rgb | rimdir xyz] (todo en el espacio de la cámara)
Iluminación: Lambert suavizado (envuelto) del sol + hemisférica cielo/suelo + brillo (Blinn) + contraluz de borde (rim). El color se calcula en espacio de pantalla (sRGB) a propósito:
estilo pintado, sin pasar por linealización.
"""
import numpy as np
from numba import njit


@njit(cache=True, fastmath=True, inline="always")
def _muestra(tex, u, v):
    th, tw = tex.shape[0], tex.shape[1]
    x = u * (tw - 1)
    y = v * (th - 1)
    if x < 0.0:
        x = 0.0
    elif x > tw - 1.001:
        x = tw - 1.001
    if y < 0.0:
        y = 0.0
    elif y > th - 1.001:
        y = th - 1.001
    x0 = int(x)
    y0 = int(y)
    fx = x - x0
    fy = y - y0
    a = (1 - fx) * (1 - fy)
    b = fx * (1 - fy)
    c = (1 - fx) * fy
    d = fx * fy
    r = tex[y0, x0, 0] * a + tex[y0, x0 + 1, 0] * b + tex[y0 + 1, x0, 0] * c + tex[y0 + 1, x0 + 1, 0] * d
    g = tex[y0, x0, 1] * a + tex[y0, x0 + 1, 1] * b + tex[y0 + 1, x0, 1] * c + tex[y0 + 1, x0 + 1, 1] * d
    bl = tex[y0, x0, 2] * a + tex[y0, x0 + 1, 2] * b + tex[y0 + 1, x0, 2] * c + tex[y0 + 1, x0 + 1, 2] * d
    return r, g, bl


@njit(cache=True, fastmath=True)
def malla(col, zb, P, N, UV, F, tex, mat, luz, f, cx, cy):
    H, W = col.shape[0], col.shape[1]
    kd, ks, brillo, emis, dobl = mat[0], mat[1], mat[2], mat[3], mat[4]
    tr, tg, tb = mat[5], mat[6], mat[7]
    krim = mat[9]
    Lx, Ly, Lz = luz[0], luz[1], luz[2]
    sr, sg, sb = luz[3], luz[4], luz[5]
    cr, cg, cb = luz[6], luz[7], luz[8]
    gr, gg, gb = luz[9], luz[10], luz[11]
    ux, uy, uz = luz[12], luz[13], luz[14]
    rr, rg, rb = luz[15], luz[16], luz[17]
    Rx, Ry, Rz = luz[18], luz[19], luz[20]
    for t in range(F.shape[0]):
        i0, i1, i2 = F[t, 0], F[t, 1], F[t, 2]
        z0, z1, z2 = P[i0, 2], P[i1, 2], P[i2, 2]
        if z0 < 0.05 or z1 < 0.05 or z2 < 0.05:
            continue
        iz0, iz1, iz2 = 1.0 / z0, 1.0 / z1, 1.0 / z2
        x0 = cx + f * P[i0, 0] * iz0
        y0 = cy - f * P[i0, 1] * iz0
        x1 = cx + f * P[i1, 0] * iz1
        y1 = cy - f * P[i1, 1] * iz1
        x2 = cx + f * P[i2, 0] * iz2
        y2 = cy - f * P[i2, 1] * iz2
        area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        if abs(area) < 1e-9:
            continue
        if area > 0.0 and dobl < 0.5:                      # cara trasera (en pantalla y crece hacia abajo: área > 0 = horario = dorso)
            continue
        xa = int(max(0.0, np.floor(min(x0, min(x1, x2)))))
        xb = int(min(W - 1.0, np.ceil(max(x0, max(x1, x2)))))
        ya = int(max(0.0, np.floor(min(y0, min(y1, y2)))))
        yb = int(min(H - 1.0, np.ceil(max(y0, max(y1, y2)))))
        if xa > xb or ya > yb:
            continue
        inv_area = 1.0 / area
        for y in range(ya, yb + 1):
            py = y + 0.5
            for x in range(xa, xb + 1):
                px = x + 0.5
                w0 = ((x1 - px) * (y2 - py) - (x2 - px) * (y1 - py)) * inv_area
                w1 = ((x2 - px) * (y0 - py) - (x0 - px) * (y2 - py)) * inv_area
                w2 = 1.0 - w0 - w1
                if w0 < -1e-5 or w1 < -1e-5 or w2 < -1e-5:
                    continue
                iz = w0 * iz0 + w1 * iz1 + w2 * iz2
                if iz <= zb[y, x]:
                    continue
                zb[y, x] = iz
                q0 = w0 * iz0 / iz
                q1 = w1 * iz1 / iz
                q2 = w2 * iz2 / iz
                u = q0 * UV[i0, 0] + q1 * UV[i1, 0] + q2 * UV[i2, 0]
                v = q0 * UV[i0, 1] + q1 * UV[i1, 1] + q2 * UV[i2, 1]
                nx = q0 * N[i0, 0] + q1 * N[i1, 0] + q2 * N[i2, 0]
                ny = q0 * N[i0, 1] + q1 * N[i1, 1] + q2 * N[i2, 1]
                nz = q0 * N[i0, 2] + q1 * N[i1, 2] + q2 * N[i2, 2]
                nn = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-9
                nx /= nn
                ny /= nn
                nz /= nn
                # posición en la cámara (para la dirección de vista)
                zz = 1.0 / iz
                vx = -((px - cx) / f) * zz
                vy = ((py - cy) / f) * zz
                vz = -zz
                vn = np.sqrt(vx * vx + vy * vy + vz * vz) + 1e-9
                vx /= vn
                vy /= vn
                vz /= vn
                ndv = nx * vx + ny * vy + nz * vz
                if ndv < 0.0:                               # doble cara: se da vuelta la normal hacia la cámara
                    nx, ny, nz = -nx, -ny, -nz
                    ndv = -ndv
                r, g, b = _muestra(tex, u, v)
                r *= tr
                g *= tg
                b *= tb
                ndl = nx * Lx + ny * Ly + nz * Lz
                dif = (ndl + 0.30) / 1.30
                if dif < 0.0:
                    dif = 0.0
                hem = 0.5 + 0.5 * (nx * ux + ny * uy + nz * uz)
                ar = gr + (cr - gr) * hem
                ag = gg + (cg - gg) * hem
                ab = gb + (cb - gb) * hem
                lr = ar + sr * dif * kd
                lg = ag + sg * dif * kd
                lb = ab + sb * dif * kd
                R_ = r * lr
                G_ = g * lg
                B_ = b * lb
                if ks > 0.0:
                    hx = Lx + vx
                    hy = Ly + vy
                    hz = Lz + vz
                    hn = np.sqrt(hx * hx + hy * hy + hz * hz) + 1e-9
                    nh = (nx * hx + ny * hy + nz * hz) / hn
                    if nh > 0.0 and ndl > -0.1:
                        sp = ks * nh ** brillo
                        R_ += sr * sp
                        G_ += sg * sp
                        B_ += sb * sp
                if krim > 0.0:
                    rd = nx * Rx + ny * Ry + nz * Rz
                    if rd > 0.0:
                        e = (1.0 - ndv)
                        e = e * e * rd * krim
                        R_ += rr * e
                        G_ += rg * e
                        B_ += rb * e
                if emis > 0.0:
                    R_ += r * emis
                    G_ += g * emis
                    B_ += b * emis
                if R_ > 1.0:
                    R_ = 1.0
                if G_ > 1.0:
                    G_ = 1.0
                if B_ > 1.0:
                    B_ = 1.0
                col[y, x, 0] = R_
                col[y, x, 1] = G_
                col[y, x, 2] = B_
                col[y, x, 3] = 1.0


# ------------------------------------------------------------------ construcción de mallas (numpy)
def normales(V, F):
    n = np.zeros_like(V)
    a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    fn = np.cross(b - a, c - a)
    for k in range(3):
        np.add.at(n, F[:, k], fn)
    return n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-12)


def rejilla(fx, nu, nv, cerrado_u=False):
    """Malla paramétrica: fx(u, v) → (x, y, z) con u, v en 0..1 (arrays). Devuelve V, UV, F (triángulos antihorarios mirando hacia afuera si u×v apunta afuera)."""
    us = np.linspace(0, 1, nu)
    vs = np.linspace(0, 1, nv)
    U, Vv = np.meshgrid(us, vs, indexing="ij")
    X, Y, Z = fx(U, Vv)
    V = np.stack([X, Y, Z], -1).reshape(-1, 3).astype(np.float64)
    UV = np.stack([U, Vv], -1).reshape(-1, 2).astype(np.float64)
    F = []
    for i in range(nu - 1):
        for j in range(nv - 1):
            a = i * nv + j
            b = (i + 1) * nv + j
            c = (i + 1) * nv + j + 1
            d = i * nv + j + 1
            F.append((a, b, c))
            F.append((a, c, d))
    return V, UV, np.array(F, dtype=np.int32)


def esfera(centro, radios, nu=18, nv=12):
    """Elipsoide (radios por eje) → V, N, UV, F."""
    def fx(U, W):
        th = U * 2 * np.pi
        ph = W * np.pi
        return np.sin(ph) * np.cos(th), np.sin(ph) * np.sin(th), np.cos(ph)
    V, UV, F = rejilla(fx, nu, nv)
    Nn = V.copy()
    Nn = Nn / np.array(radios)[None, :]
    Nn /= np.linalg.norm(Nn, axis=1, keepdims=True) + 1e-12
    V = V * np.array(radios)[None, :] + np.array(centro)[None, :]
    return V, Nn, UV, F


def tubo(a, b, ra, rb, n=12, tapas=True):
    """Tronco de cono entre a y b (radios ra, rb) con tapas redondeadas opcionales → V, N, UV, F."""
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    d = b - a
    L = np.linalg.norm(d) + 1e-12
    d = d / L
    ref = np.array([0.0, 0.0, 1.0]) if abs(d[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    e1 = np.cross(d, ref)
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(d, e1)
    th = np.linspace(0, 2 * np.pi, n + 1)
    cir = np.cos(th)[:, None] * e1[None, :] + np.sin(th)[:, None] * e2[None, :]
    V = np.concatenate([a[None, :] + cir * ra, b[None, :] + cir * rb])
    slope = (ra - rb) / L
    Nn = cir + d[None, :] * slope
    Nn = np.concatenate([Nn, Nn])
    Nn /= np.linalg.norm(Nn, axis=1, keepdims=True) + 1e-12
    UV = np.full((len(V), 2), 0.5)
    F = []
    for i in range(n):
        F.append((i, i + 1, n + 1 + i + 1))
        F.append((i, n + 1 + i + 1, n + 1 + i))
    F = np.array(F, np.int32)
    # el sentido de los triángulos debe dar la normal hacia afuera: se verifica y se corrige
    nf = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    if np.mean(np.sum(nf * Nn[F[:, 0]], axis=1)) < 0:
        F = F[:, ::-1].copy()
    return V, Nn, UV, F


def unir(mallas):
    Vs, Ns, Us, Fs, off = [], [], [], [], 0
    for V, N, UV, F in mallas:
        Vs.append(V)
        Ns.append(N)
        Us.append(UV)
        Fs.append(F + off)
        off += len(V)
    return np.concatenate(Vs), np.concatenate(Ns), np.concatenate(Us), np.concatenate(Fs).astype(np.int32)
