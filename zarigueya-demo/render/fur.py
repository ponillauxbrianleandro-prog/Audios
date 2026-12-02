"""Motor de pelaje: miles de hebras cónicas sembradas en un 'miembro' (eje A->B + perfil de ancho).

Cada hebra tiene: posición (t a lo largo del eje, s a lo ancho), largo, grosor, valor de luz.
Por frame se reaccionan al viento, a la inercia (lag) y a la luz clave -> volumen y esponjosidad.
"""
import numpy as np
import skia
from common import ramp, pack, vnoise

LIGHT = np.array([-0.42, -0.91])
LIGHT /= np.linalg.norm(LIGHT)


class FurRegion:
    def __init__(self, seed, n, profile, length, width=(1.0, 1.8), stops=None, gk=0.4,
                 curl=0.35, edge=0.28, under=0.40, outward=0.7, rest_down=(0.0, 1.0),
                 rest_axis=None, flex=1.0, ttrange=(0, 1), radial=None):
        rng = np.random.default_rng(seed)
        self.n = n
        self.profile = profile
        self.stops = np.array(stops, dtype=float)
        self.gk, self.outward, self.flex = gk, outward, flex
        self.radial = radial          # None, o t del eje desde el cual el pelo sale en forma radial (caras de frente)
        self.t = rng.uniform(ttrange[0], ttrange[1], n)
        s = rng.uniform(-1, 1, n)
        e = rng.random(n) < edge
        s[e] = rng.choice([-1.0, 1.0], e.sum()) * rng.uniform(0.80, 1.10, e.sum())
        self.s = s
        self.len = rng.uniform(length[0], length[1], n) * (0.75 + 0.5 * rng.random(n))
        self.wid = rng.uniform(width[0], width[1], n)
        self.jit = rng.normal(0, 0.28, n)
        self.curl = rng.normal(curl, 0.25, n)
        self.val = rng.random(n)
        self.guard = rng.random(n) > under          # hebras largas/finas vs subpelo corto/grueso
        self.len = np.where(self.guard, self.len, self.len * 0.55)
        self.wid = np.where(self.guard, self.wid * 0.85, self.wid * 1.5)
        order = np.argsort(self.guard.astype(int) + rng.random(n) * 0.5)
        for k in ('t', 's', 'len', 'wid', 'jit', 'curl', 'val', 'guard'):
            setattr(self, k, getattr(self, k)[order])
        self.rest_down = np.array(rest_down, dtype=float)
        self.sgn = 1.0
        self._rest_axis = rest_axis

    def set_rest(self, A, B):
        ax = np.array(B, float) - np.array(A, float)
        u = ax / np.linalg.norm(ax)
        n = np.array([-u[1], u[0]])
        self.sgn = 1.0 if n @ self.rest_down >= 0 else -1.0

    def geometry(self, A, B, scale):
        A, B = np.array(A, float), np.array(B, float)
        ax = B - A
        L = np.linalg.norm(ax)
        u = ax / L
        nv = np.array([-u[1], u[0]]) * self.sgn
        return A, ax, L, u, nv

    def outline(self, A, B, scale, inflate=0.9, k=26):
        A, ax, L, u, nv = self.geometry(A, B, scale)
        ts = np.linspace(0, 1, k)
        w = self.profile(ts) * scale * inflate
        top = A + np.outer(ts, ax) + np.outer(w, nv)
        bot = A + np.outer(ts, ax) - np.outer(w, nv)
        return np.vstack([top, bot[::-1]]), nv

    def fill(self, canvas, A, B, scale, c_top, c_bot, inflate=0.9):
        pts, nv = self.outline(A, B, scale, inflate)
        path = skia.Path()
        path.moveTo(*pts[0])
        for p in pts[1:]:
            path.lineTo(*p)
        path.close()
        y0, y1 = pts[:, 1].min(), pts[:, 1].max()
        paint = skia.Paint(AntiAlias=True)
        paint.setShader(skia.GradientShader.MakeLinear([(0, y0), (0, y1)], [c_top, c_bot]))
        canvas.drawPath(path, paint)

    def render(self, canvas, A, B, scale, wind=(0, 0), lag=(0, 0), time_phase=0.0,
               tint=None, brightness=1.0, light_boost=0.0):
        A, ax, L, u, nv = self.geometry(A, B, scale)
        t, s = self.t, self.s
        w = self.profile(t) * scale
        base = A + np.outer(t, ax) + np.outer(s * w, nv)
        d = u[None, :] + nv[None, :] * ((0.0 + self.gk * (0.35 + 0.5 * s)) + self.jit * 0.5)[:, None]
        if self.radial is not None:
            rd = base - (A + ax * self.radial)
            rd = rd / np.maximum(np.linalg.norm(rd, axis=1), 1e-6)[:, None]
            d = d * 0.25 + rd * 0.75
            d = d / np.linalg.norm(d, axis=1)[:, None]
        clump = vnoise(base[:, 0] / 13.0, base[:, 1] / 13.0, 3) - 0.5
        clump2 = vnoise(base[:, 0] / 38.0 + 7, base[:, 1] / 38.0, 5) - 0.5
        d = d + nv[None, :] * (clump * 0.9 + clump2 * 0.6)[:, None]
        edge = np.abs(s) > 0.78
        d = d + nv[None, :] * (np.sign(s) * self.outward * edge * (np.abs(s) - 0.7))[:, None]
        d = d / np.linalg.norm(d, axis=1)[:, None]
        ln = self.len * scale
        # viento + inercia: las puntas se mueven más cuanto más largas
        fl = (ln / 18.0)[:, None] * self.flex
        flutter = np.sin(time_phase * 7.0 + t * 25.0 + s * 9.0 + self.val * 6.28)[:, None] * 0.35
        wv = np.array(wind, float)[None, :] * (1 + flutter) + np.array(lag, float)[None, :] * -1.4
        tip = base + d * ln[:, None] + wv * fl * 9.0
        # re-normalizar longitud (la hebra se dobla, no se estira)
        dv = tip - base
        dl = np.linalg.norm(dv, axis=1)
        tip = base + dv / np.maximum(dl, 1e-6)[:, None] * np.minimum(dl, ln * 1.12)[:, None]
        nrm = np.stack([-(tip - base)[:, 1], (tip - base)[:, 0]], 1)
        nrm /= np.maximum(np.linalg.norm(nrm, axis=1), 1e-6)[:, None]
        ctrl = base + (tip - base) * 0.5 + nrm * (self.curl * ln * 0.18)[:, None]

        # --- iluminación: normal aproximada a partir de s, luz clave arriba-izquierda
        nxy = nv[None, :] * (s * 0.9)[:, None]
        nz = np.sqrt(np.clip(1 - np.sum(nxy ** 2, 1), 0, 1))
        lam = nxy @ LIGHT * 0.85 + nz * 0.42
        lam = np.clip(0.52 + lam * 0.55 + light_boost, 0, 1.2)
        rim = np.clip((nxy @ np.array([0.85, -0.5])) - 0.55, 0, 1) * 1.6
        v = lam * 0.74 + (self.val - 0.5) * 0.34 + clump * 0.34 + clump2 * 0.2 + rim * 0.22 + 0.02
        v = np.where(self.guard, v + 0.07, v * 0.72 - 0.06) * brightness
        rgb = ramp(v, self.stops)
        # tintes cálidos de contraluz
        rgb = rgb + rim[:, None] * np.array([34, 20, 2.0])[None, :]
        if tint is not None:
            m, c = tint(base)
            c = np.broadcast_to(np.asarray(c, float), rgb.shape)
            rgb = rgb * (1 - m[:, None]) + c * m[:, None] * (0.75 + 0.5 * self.val[:, None])
        alpha = np.where(self.guard, 235, 255)
        cols = pack(rgb, alpha)
        tcols = pack(np.minimum(rgb * 1.0 + 38 + 22 * (1 - self.val[:, None]) , 255) * np.array([1.0, 0.99, 0.95]), alpha)
        gd = self.guard.tolist()

        wb = self.wid * scale
        paint = skia.Paint(AntiAlias=True)
        b, c, tp, nn = base.tolist(), ctrl.tolist(), tip.tolist(), nrm.tolist()
        for i in range(self.n):
            bx, by = b[i]
            cx, cy = c[i]
            tx, ty = tp[i]
            nx, ny = nn[i]
            hw = wb[i] * 0.5
            hc = hw * 0.55
            p = skia.Path()
            p.moveTo(bx + nx * hw, by + ny * hw)
            p.quadTo(cx + nx * hc, cy + ny * hc, tx, ty)
            p.quadTo(cx - nx * hc, cy - ny * hc, bx - nx * hw, by - ny * hw)
            p.close()
            paint.setColor(cols[i])
            canvas.drawPath(p, paint)
            if gd[i]:
                qx, qy = 0.25 * bx + 0.5 * cx + 0.25 * tx, 0.25 * by + 0.5 * cy + 0.25 * ty
                kx, ky = 0.5 * (cx + tx), 0.5 * (cy + ty)
                h2 = hw * 0.42
                p2 = skia.Path()
                p2.moveTo(qx + nx * h2, qy + ny * h2)
                p2.quadTo(kx + nx * h2 * .5, ky + ny * h2 * .5, tx, ty)
                p2.quadTo(kx - nx * h2 * .5, ky - ny * h2 * .5, qx - nx * h2, qy - ny * h2)
                p2.close()
                paint.setColor(tcols[i])
                canvas.drawPath(p2, paint)
        return base


# ------------------------------------------------------------------ IK
def two_bone(H, F, l1, l2, bend):
    """Rodilla/codo para pata de 2 huesos. bend=+1/-1 elige hacia dónde se dobla (perp. a H->F)."""
    H, F = np.array(H, float), np.array(F, float)
    d = F - H
    dist = np.linalg.norm(d)
    dist = min(max(dist, abs(l1 - l2) + 1e-3), l1 + l2 - 1e-3)
    u = d / max(np.linalg.norm(d), 1e-6)
    a = (l1 * l1 - l2 * l2 + dist * dist) / (2 * dist)
    h = np.sqrt(max(l1 * l1 - a * a, 0))
    perp = np.array([-u[1], u[0]]) * bend
    knee = H + u * a + perp * h
    foot = H + u * dist
    return knee, foot
