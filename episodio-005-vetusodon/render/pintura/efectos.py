"""Efectos de ambiente en 3D (todos con la misma cámara y profundidad que el resto): polvo, esporas, ceniza, hojas, insectos, humo, remolino, lluvia, burbujas…
Cada evento del plano (t_inicio, nombre) crea objetos con vida propia; el motor los dibuja por bandas de profundidad (desenfoque y niebla incluidos).
"""
import zlib
import numpy as np
from numba import njit

from . import raster as R
from .fauna import trazo3, esfera, _proy3
from .insectos import cucaracha


@njit(cache=True, fastmath=True)
def _motas(fb, cam, P, rad, col, alfa, n):
    for i in range(n):
        u, v, zc = _proy3(cam, P[i, 0], P[i, 1], P[i, 2])
        if zc < 0.15:
            continue
        r = rad[i] * cam[5] / zc
        if r < 0.35:
            continue
        a = alfa[i] * (1.0 if r > 0.9 else r / 0.9)
        R.disco(fb, u, v, r, r, 0.0, col[i, 0], col[i, 1], col[i, 2], a, 0.35)


@njit(cache=True, fastmath=True)
def _hoja_vuelo(fb, cam, luz, x, y, z, ang, giro, tam, cr, cg, cb):
    """Hoja plana (cuadrilátero con punta) orientada por dos ángulos."""
    ca, sa = np.cos(ang), np.sin(ang)
    cg_, sg_ = np.cos(giro), np.sin(giro)
    # eje largo
    dx, dy, dz = ca * cg_, sg_, sa * cg_
    # eje ancho (perpendicular, horizontal)
    wx, wy, wz = -sa, 0.0, ca
    p0 = (x - dx * tam, y - dy * tam, z - dz * tam)
    p1 = (x + dx * tam, y + dy * tam, z + dz * tam)
    pl = (x + wx * tam * 0.38, y + wy * tam * 0.38, z + wz * tam * 0.38)
    pr = (x - wx * tam * 0.38, y - wy * tam * 0.38, z - wz * tam * 0.38)
    u0, v0, z0 = _proy3(cam, p0[0], p0[1], p0[2])
    u1, v1, z1 = _proy3(cam, p1[0], p1[1], p1[2])
    ul, vl, zl = _proy3(cam, pl[0], pl[1], pl[2])
    ur, vr, zr = _proy3(cam, pr[0], pr[1], pr[2])
    if z0 < 0.15 or z1 < 0.15 or zl < 0.15 or zr < 0.15:
        return
    k = 0.55 + 0.6 * abs(dy * luz[1] + dx * luz[0] * 0.3)
    R.tri(fb, u0, v0, ul, vl, u1, v1, cr * k * 0.8, cg * k * 0.8, cb * k * 0.8, cr * k, cg * k, cb * k, cr * k * 0.9, cg * k * 0.9, cb * k * 0.9, 1.0, 7)
    R.tri(fb, u0, v0, u1, v1, ur, vr, cr * k * 0.8, cg * k * 0.8, cb * k * 0.8, cr * k * 0.9, cg * k * 0.9, cb * k * 0.9, cr * k * 0.95, cg * k * 0.95, cb * k * 0.95, 1.0, 7)


class Efectos:
    """Genera los 'extras' (z, dibujar) de un plano a partir de sus eventos."""

    def __init__(self, eventos, cam_fn, seed, sitio, biome, dur, macro=False):
        self.ev = [(float(t), n) for t, n in eventos]
        self.cam_fn = cam_fn
        self.seed = seed
        self.sitio = np.array(sitio, float)          # (x, z) alrededor del cual aparecen cosas
        self.biome = biome
        self.dur = dur
        self.macro = macro
        self.rng = np.random.default_rng(seed)
        self.pers = {}                               # polvo continuo por plano (3 profundidades)
        self.obj = []
        for k, (t0, n) in enumerate(self.ev):
            self.obj.append(self._crear(k, t0, n))

    # ---------------------------------------------------------------- creación (deterministas por semilla)
    def _crear(self, k, t0, nombre):
        r = np.random.default_rng(self.seed * 131 + k * 17 + 5)
        c = self.cam_fn(0.0)
        cx, cy, cz, yaw = c
        fwd = np.array([np.sin(yaw), np.cos(yaw)])
        lat = np.array([np.cos(yaw), -np.sin(yaw)])
        zd = float(np.clip(self.sitio_dist(), 0.18, 14.0))
        o = dict(nombre=nombre, t0=t0, r=r, cam=(cx, cy, cz), fwd=fwd, lat=lat, zd=zd)
        base = np.array([cx, cz]) + fwd * r.uniform(0.7, 1.0) * zd
        if self.macro:
            base = self.sitio.copy()
        o["base"] = base
        return o

    def sitio_dist(self):
        c = self.cam_fn(0.0)
        return float(np.hypot(c[0] - self.sitio[0], c[2] - self.sitio[1]))

    # ---------------------------------------------------------------- extras por cuadro
    def extras(self, t):
        out = []
        # polvo/esporas ambiente continuo (3 profundidades): da escala y paralaje
        for kind, col, n, rr, al in self._continuos():
            out += self._motas_ambiente(t, kind, col, n, rr, al)
        for o in self.obj:
            u = t - o["t0"]
            if u < -0.05 or u > 3.5:
                continue
            e = self._dibujo(o, u, t)
            if e:
                out += e
        return out

    def _continuos(self):
        evs = {n for _, n in self.ev}
        if "esporas" in evs:
            yield "esp", (0.92, 0.95, 0.55), 70, 0.0065, 0.55
        elif "ceniza" in evs:
            yield "cen", (0.85, 0.50, 0.25), 90, 0.007, 0.65
        else:
            yield "pol", (0.98, 0.93, 0.74), 45, 0.0055, 0.45

    def _motas_ambiente(self, t, kind, col, n, rr, al):
        c0 = self.cam_fn(t)
        cx, cy, cz, yaw = c0
        fwd = np.array([np.sin(yaw), np.cos(yaw)])
        lat = np.array([np.cos(yaw), -np.sin(yaw)])
        res = []
        for gi, (z0, z1) in enumerate(((0.6, 2.2), (2.2, 6.5), (6.5, 16.0))):
            r = np.random.default_rng(self.seed * 7 + gi * 101 + zlib.crc32(kind.encode()) % 997)
            m = n // 3 + 2
            d = r.uniform(z0, z1, m)
            a = r.uniform(-0.55, 0.55, m) * d
            h = r.uniform(0.02, 1.6, m)
            ph = r.uniform(0, 6.28, m)
            sp = r.uniform(0.02, 0.07, m)
            cai = 0.03 if kind == "cen" else 0.0
            P = np.zeros((m, 3))
            P[:, 0] = cx + fwd[0] * d + lat[0] * a + 0.20 * np.sin(0.7 * t + ph) + 0.05 * t * 0.8
            P[:, 2] = cz + fwd[1] * d + lat[1] * a + 0.18 * np.cos(0.6 * t + ph * 1.3)
            P[:, 1] = (h + 0.08 * np.sin(1.1 * t + ph * 2) - cai * t * 6) % 1.8 + 0.02
            rad = r.uniform(0.6, 1.4, m) * rr * (0.7 + 0.5 * gi)
            colr = np.tile(np.array(col), (m, 1))
            alf = r.uniform(0.35, 1.0, m) * al
            zm = 0.5 * (z0 + z1)
            P_ = np.ascontiguousarray(P)

            def dib(fb, camv, luz, viento, tt, P_=P_, rad=rad, colr=colr, alf=alf, m=m):
                _motas(fb, camv, P_, rad, colr, alf, m)
            res.append(dict(z=zm, dibujar=dib))
        return res

    def _pos_tierra(self, o, u):
        """Posición (x, z) y rumbo del insecto terrestre en el instante u (s desde su nacimiento)."""
        base, lat, fwd, zd = o["base"], o["lat"], o["fwd"], o["zd"]
        n = o["nombre"]
        v = 0.12 if n == "insecto_tierra" else 0.22
        if zd < 1.0:             # macro: cruza el centro del encuadre ≈ 1,4 s después de nacer, a velocidad real de cucaracha (~9 cm/s)
            d_ = 0.09 * (u - 1.4)
            x_ = base[0] + lat[0] * d_
            z_ = base[1] + lat[1] * d_ + 0.0035 * np.sin(5 * u)
        else:
            L = min(1.0, zd / 1.5)
            x_ = base[0] + lat[0] * L * (-0.4 + v * u * 3)
            z_ = base[1] + lat[1] * L * (-0.4 + v * u * 3) + 0.03 * L * np.sin(6 * u)
        return x_, z_, float(np.arctan2(lat[1], lat[0]))

    def macro_pos(self, t):
        """Posición 3D del primer insecto terrestre (para que la cámara macro lo siga), o None."""
        for o in self.obj:
            if o["nombre"] in ("insecto_tierra", "cucaracha") and -0.05 <= t - o["t0"] <= 3.5:
                x_, z_, _ = self._pos_tierra(o, t - o["t0"])
                return np.array([x_, 0.012, z_])
        return None

    def _dibujo(self, o, u, t):
        n = o["nombre"]
        r, base, fwd, lat, cam = o["r"], o["base"], o["fwd"], o["lat"], o["cam"]
        if n in ("viento_hojas", "hoja_cae"):
            nh = 7 if n == "viento_hojas" else 1
            res = []
            for i in range(nh):
                rr = np.random.default_rng(self.seed * 53 + i * 7 + int(o["t0"] * 100))
                d = rr.uniform(0.9, 1.0 + o["zd"] * 0.7)
                a0 = rr.uniform(-0.7, 0.7) * d
                if n == "viento_hojas":
                    v = rr.uniform(2.0, 3.6)
                    x = cam[0] + fwd[0] * d + lat[0] * (a0 - 2.0 + v * u) + 0.0
                    z = cam[2] + fwd[1] * d + lat[1] * (a0 - 2.0 + v * u)
                    y = 0.35 + rr.uniform(0.0, 0.9) + 0.18 * np.sin(5 * u + i) - 0.12 * u
                    ang, gir = 6.0 * u + i, 5.0 * u
                else:
                    x = base[0] + 0.35 * np.sin(2.2 * u + i) - 0.0
                    z = base[1] + 0.25 * np.cos(1.7 * u)
                    y = 1.6 - 0.45 * u + 0.05 * np.sin(6 * u)
                    ang, gir = 1.5 * u, 0.6 * np.sin(4 * u)
                tam = 0.045 if n == "viento_hojas" else 0.06
                col = (0.36 + 0.2 * rr.random(), 0.52 + 0.1 * rr.random(), 0.14)

                def dib(fb, camv, luz, viento, tt, x=x, y=y, z=z, ang=ang, gir=gir, tam=tam, col=col):
                    _hoja_vuelo(fb, camv, luz, x, max(0.02, y), z, ang, gir, tam, col[0], col[1], col[2])
                res.append(dict(z=max(0.4, (z - cam[2]) * fwd[1] + (x - cam[0]) * fwd[0]), dibujar=dib))
            return res
        if n in ("insecto_vuelo", "libelula"):
            v = 1.8 if n == "libelula" else 1.2
            L = min(1.0, o["zd"] / 1.5)
            x = cam[0] + fwd[0] * o["zd"] * 0.7 + lat[0] * L * (-1.8 + v * u * 1.2) + 0.1 * L * np.sin(9 * u)
            z = cam[2] + fwd[1] * o["zd"] * 0.7 + lat[1] * L * (-1.8 + v * u * 1.2) + 0.1 * L * np.cos(7 * u)
            y = 0.45 + 0.25 * np.sin(2.6 * u + o["t0"])
            tam = 0.045 if n == "libelula" else 0.012
            dirx, dirz = lat[0], lat[1]

            def dib(fb, camv, luz, viento, tt, x=x, y=y, z=z, tam=tam, dirx=dirx, dirz=dirz, libe=(n == "libelula")):
                x1, z1 = x + dirx * tam, z + dirz * tam
                trazo3(fb, camv, luz, x, y, z, tam * 0.07, x1, y, z1, tam * 0.045, 0.16, 0.30, 0.34, 0.20, 0.36, 0.40, 1.0, 1.0)
                fl = 0.5 + 0.5 * np.sin(2 * np.pi * 38 * tt)
                for s in (-1.0, 1.0):
                    ux, uy, uz = _proy3(camv, x + dirx * tam * 0.35, y + 0.002, z + dirz * tam * 0.35 + s * tam * 0.9 * (0.4 + 0.6 * fl))
                    if uz > 0.15:
                        rr = tam * 0.55 * camv[5] / uz
                        R.disco(fb, ux, uy, rr, rr * 0.35, 0.3, 0.92, 0.95, 0.9, 0.35, 0.3)
            return [dict(z=max(0.12, o["zd"] * 0.7), dibujar=dib)]
        if n in ("insecto_tierra", "cucaracha"):
            x_, z_, rum = self._pos_tierra(o, u)
            tam = 0.020 if n == "cucaracha" else 0.011
            pal = 0 if n == "cucaracha" else (1 + int(o["r"].integers(0, 2)))
            seed_fase = float(o["r"].uniform(0, 6.28))

            def dib(fb, camv, luz, viento, tt, x_=x_, z_=z_, rum=rum, tam=tam, pal=pal, fs=seed_fase, uu=u):
                cucaracha(fb, camv, luz, x_, z_, rum, uu, tam, pal, fs)
            return [dict(z=max(0.12, (z_ - cam[2]) * fwd[1] + (x_ - cam[0]) * fwd[0]), dibujar=dib)]
        if n in ("humo", "ramas_quiebran", "burbujas", "remolino", "lluvia", "rayo_lejano", "ondas_agua", "espejismo", "ceniza"):
            return self._otros(o, u, n)
        return []

    def _otros(self, o, u, n):
        r, base, fwd, lat, cam = o["r"], o["base"], o["fwd"], o["lat"], o["cam"]
        res = []
        if n == "humo":
            m = 26
            P = np.zeros((m, 3))
            for i in range(m):
                a = i / m
                P[i] = (base[0] + 0.25 * np.sin(2 * a * 6 + u), 0.2 + (u * 0.45 + a * 2.2) % 2.8, base[1] + 0.2 * np.cos(2 * a * 5))
            rad = 0.10 + 0.22 * np.arange(m) / m
            col = np.tile(np.array([0.34, 0.24, 0.20]), (m, 1))
            alf = 0.20 * np.ones(m)
            P_ = np.ascontiguousarray(P)

            def dib(fb, camv, luz, viento, tt):
                _motas(fb, camv, P_, rad, col, alf, m)
            res.append(dict(z=o["zd"] * 0.9, dibujar=dib))
        elif n == "remolino":
            m = 80
            P = np.zeros((m, 3))
            for i in range(m):
                a = i / m
                ang = 14 * a + 4 * u
                rr = 0.08 + 0.35 * a
                P[i] = (base[0] + rr * np.cos(ang) + 0.6 * u, 0.05 + 1.6 * a, base[1] + rr * np.sin(ang))
            rad = np.full(m, 0.010)
            col = np.tile(np.array([0.90, 0.78, 0.55]), (m, 1))
            alf = np.full(m, 0.7)
            P_ = np.ascontiguousarray(P)

            def dib(fb, camv, luz, viento, tt):
                _motas(fb, camv, P_, rad, col, alf, m)
            res.append(dict(z=o["zd"], dibujar=dib))
        elif n == "burbujas":
            m = 10
            P = np.zeros((m, 3))
            for i in range(m):
                P[i] = (base[0] + 0.15 * np.sin(i * 2.1), 0.02 + ((u * 0.25 + i * 0.1) % 0.5), base[1] + 0.12 * np.cos(i * 1.7))
            rad = np.full(m, 0.012)
            col = np.tile(np.array([0.85, 0.95, 0.90]), (m, 1))
            alf = np.full(m, 0.6)
            P_ = np.ascontiguousarray(P)

            def dib(fb, camv, luz, viento, tt):
                _motas(fb, camv, P_, rad, col, alf, m)
            res.append(dict(z=o["zd"] * 0.9, dibujar=dib))
        elif n == "ramas_quiebran":
            x0, z0 = base[0], base[1]

            def dib(fb, camv, luz, viento, tt, x0=x0, z0=z0, u=u):
                ang = min(1.3, 0.2 + 2.4 * u * u)
                trazo3(fb, camv, luz, x0, 1.4, z0, 0.012, x0 + 0.5 * np.sin(ang), 1.4 - 0.5 * np.cos(ang) - 0.4 * u * u, z0, 0.008, 0.30, 0.20, 0.13, 0.36, 0.25, 0.16, 1.0, 1.0)
            res.append(dict(z=o["zd"], dibujar=dib))
        elif n == "lluvia":
            def dib(fb, camv, luz, viento, tt, u=u):
                rr = np.random.default_rng(3)
                for i in range(160):
                    x = camv[0] + rr.uniform(-4, 4)
                    z = camv[2] + rr.uniform(0.8, 9)
                    y = (rr.uniform(0, 3) - 9 * u * rr.uniform(0.8, 1.2)) % 3.0
                    trazo3(fb, camv, luz, x, y, z, 0.0016, x - 0.02, y + 0.16, z, 0.0008, 0.86, 0.92, 0.95, 0.9, 0.95, 0.98, 1.2, 0.5)
            res.append(dict(z=4.0, dibujar=dib))
        return res
