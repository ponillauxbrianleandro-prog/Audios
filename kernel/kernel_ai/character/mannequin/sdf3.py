"""Primitivas implícitas 3D y un rasterizador ortográfico con z-buffer (sphere tracing por primitiva).

Es el «modelo» que el maniquí pinta: cuerpo, ropa y objetos son formas lisas (elipsoides, conos redondeados, cajas redondeadas, troncos
elípticos, anillos) que se mezclan en «blobs»; una cámara ortográfica las dibuja y guarda profundidad, normal, parte y rol por píxel.
Solo NumPy (sin torch ni OpenCV: corre igual en el teléfono). Nada de este módulo lee imágenes de nadie."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from scipy import ndimage as ndi

F = np.float32


def _len(v):
    return np.sqrt((v * v).sum(-1))


def smin(a, b, k):
    """Unión suave (polinomio cúbico): une dos distancias sin dejar arista."""
    h = np.maximum(k - np.abs(a - b), 0.0) / k
    return np.minimum(a, b) - h * h * h * k * (1.0 / 6.0)


# ------------------------------------------------------------------------------------------------------------ primitivas
class Prim:
    role = "skin"
    part = "body"
    gloss = 0.0

    def tag(self, role=None, part=None, gloss=None):
        if role is not None:
            self.role = role
        if part is not None:
            self.part = part
        if gloss is not None:
            self.gloss = gloss
        return self

    def dist(self, P):                   # pragma: no cover
        raise NotImplementedError

    def bbox(self):                      # pragma: no cover
        raise NotImplementedError


class Ellipsoid(Prim):
    def __init__(self, c, radii, R=None):
        self.c = np.asarray(c, F)
        self.r = np.maximum(np.asarray(radii, F), 1e-4)
        self.R = np.eye(3, dtype=F) if R is None else np.asarray(R, F)

    def dist(self, P):
        q = (P - self.c) @ self.R
        k0 = _len(q / self.r)
        k1 = _len(q / (self.r * self.r))
        return np.where(k1 > 1e-9, k0 * (k0 - 1.0) / np.maximum(k1, 1e-9), -float(self.r.min()))

    def bbox(self):
        half = np.abs(self.R) @ self.r
        return self.c - half, self.c + half


def Sphere(c, r):
    return Ellipsoid(c, (r, r, r))


class RoundCone(Prim):
    """Cono redondeado entre los puntos a y b con radios ra y rb (cápsula si son iguales)."""

    def __init__(self, a, b, ra, rb=None):
        self.a, self.b = np.asarray(a, F), np.asarray(b, F)
        self.ra = float(ra)
        self.rb = float(ra if rb is None else rb)
        ba = self.b - self.a
        self.l2 = float(ba @ ba)
        rr = self.ra - self.rb
        self.degenerate = self.l2 < 1e-10 or (self.l2 - rr * rr) <= 1e-9

    def dist(self, P):
        a, b, r1, r2 = self.a, self.b, self.ra, self.rb
        if self.degenerate:
            return np.minimum(_len(P - a) - r1, _len(P - b) - r2)
        ba = b - a
        l2 = self.l2
        rr = r1 - r2
        a2 = l2 - rr * rr
        il2 = 1.0 / l2
        pa = P - a
        y = pa @ ba
        z = y - l2
        t = pa * l2 - ba * y[:, None]
        x2 = (t * t).sum(-1)
        y2 = y * y * l2
        z2 = z * z * l2
        k = math.copysign(1.0, rr) * rr * rr * x2
        top = np.sqrt(x2 + z2) * il2 - r2
        bot = np.sqrt(x2 + y2) * il2 - r1
        mid = (np.sqrt(x2 * a2 * il2) + y * rr) * il2 - r1
        return np.where(np.sign(z) * a2 * z2 > k, top, np.where(np.sign(y) * a2 * y2 < k, bot, mid))

    def bbox(self):
        r = max(self.ra, self.rb)
        return np.minimum(self.a, self.b) - r, np.maximum(self.a, self.b) + r


class RBox(Prim):
    def __init__(self, c, half, R=None, r=0.0):
        self.c = np.asarray(c, F)
        self.h = np.asarray(half, F)
        self.R = np.eye(3, dtype=F) if R is None else np.asarray(R, F)
        self.r = float(min(r, float(self.h.min())))

    def dist(self, P):
        q = np.abs((P - self.c) @ self.R) - (self.h - self.r)
        return _len(np.maximum(q, 0.0)) + np.minimum(q.max(-1), 0.0) - self.r

    def bbox(self):
        half = np.abs(self.R) @ self.h
        return self.c - half, self.c + half


class Frustum(Prim):
    """Tronco de sección elíptica a lo largo del eje local y: semiejes (ax0, az0) abajo y (ax1, az1) arriba; `r` redondea los bordes."""

    def __init__(self, c, half_h, bottom, top, R=None, r=0.0):
        self.c = np.asarray(c, F)
        self.hh = float(half_h)
        self.b0 = (float(bottom[0]), float(bottom[1]))
        self.b1 = (float(top[0]), float(top[1]))
        self.R = np.eye(3, dtype=F) if R is None else np.asarray(R, F)
        self.r = float(max(0.0, min(r, half_h * 0.95, min(self.b0 + self.b1) * 0.95)))

    def dist(self, P):
        q = (P - self.c) @ self.R
        t = np.clip((q[:, 1] / max(self.hh, 1e-6) + 1.0) * 0.5, 0.0, 1.0)
        ax = (self.b0[0] + (self.b1[0] - self.b0[0]) * t) - self.r
        az = (self.b0[1] + (self.b1[1] - self.b0[1]) * t) - self.r
        k = np.sqrt((q[:, 0] / ax) ** 2 + (q[:, 2] / az) ** 2)
        dxz = (k - 1.0) * np.minimum(ax, az) * 0.9
        dy = np.abs(q[:, 1]) - (self.hh - self.r)
        return np.sqrt(np.maximum(dxz, 0.0) ** 2 + np.maximum(dy, 0.0) ** 2) + np.minimum(np.maximum(dxz, dy), 0.0) - self.r

    def bbox(self):
        m = max(self.b0 + self.b1)
        half = np.abs(self.R) @ np.array([m, self.hh, m], F)
        return self.c - half, self.c + half


class Ring(Prim):
    """Anillo elíptico (cinturón, cuello de camisa, banda del sombrero): plano local xz, grosor del tubo `t`."""

    def __init__(self, c, rx, rz, t, R=None):
        self.c = np.asarray(c, F)
        self.rx, self.rz, self.t = float(rx), float(rz), float(t)
        self.R = np.eye(3, dtype=F) if R is None else np.asarray(R, F)

    def dist(self, P):
        q = (P - self.c) @ self.R
        rr = min(self.rx, self.rz)
        s = np.sqrt((q[:, 0] / self.rx) ** 2 + (q[:, 2] / self.rz) ** 2) * rr
        return np.sqrt((s - rr) ** 2 + q[:, 1] ** 2) - self.t

    def bbox(self):
        half = np.abs(self.R) @ np.array([self.rx + self.t, self.t, self.rz + self.t], F)
        return self.c - half, self.c + half


class Blob(Prim):
    """Unión suave de varias primitivas (un torso, un brazo con su codo): sin aristas entre las piezas."""

    def __init__(self, parts, k=0.02):
        self.parts = list(parts)
        self.k = float(k)

    def dist(self, P):
        d = self.parts[0].dist(P)
        for p in self.parts[1:]:
            d = smin(d, p.dist(P), self.k)
        return d

    def bbox(self):
        bb = [p.bbox() for p in self.parts]
        lo = np.min([b[0] for b in bb], 0) - self.k * 0.25
        hi = np.max([b[1] for b in bb], 0) + self.k * 0.25
        return lo, hi


def rot_from_axis(axis, up_hint=(0.0, 0.0, 1.0)):
    """Matriz 3×3 cuyas columnas son (x, y=axis, z): sirve para orientar troncos y elipsoides a lo largo de un hueso."""
    y = np.asarray(axis, F)
    y = y / max(float(np.linalg.norm(y)), 1e-9)
    up = np.asarray(up_hint, F)
    x = np.cross(y, up)
    if np.linalg.norm(x) < 1e-4:
        x = np.cross(y, np.array([1.0, 0.0, 0.0], F))
    x = x / np.linalg.norm(x)
    z = np.cross(x, y)
    return np.stack([x, y, z], 1).astype(F)


# ------------------------------------------------------------------------------------------------------------ escena y cámara
@dataclass
class Scene3:
    prims: list = field(default_factory=list)
    roles: list = field(default_factory=list)          # nombres en orden de aparición
    parts: list = field(default_factory=list)

    def add(self, prim: Prim, role=None, part=None, gloss=None):
        prim.tag(role, part, gloss)
        for lst, v in ((self.roles, prim.role), (self.parts, prim.part)):
            if v not in lst:
                lst.append(v)
        self.prims.append(prim)
        return prim

    def role_id(self, r):
        return self.roles.index(r)

    def part_id(self, p):
        return self.parts.index(p)


@dataclass
class Camera:
    W: int
    H: int
    ppu: float                    # píxeles por unidad de mundo
    cx: float = 0.0               # punto del mundo que cae en el centro de la imagen
    cy: float = 0.5

    def to_pixels(self, x, y):
        return (np.asarray(x) - self.cx) * self.ppu + self.W / 2.0, self.H / 2.0 - (np.asarray(y) - self.cy) * self.ppu


@dataclass
class Buffers:
    depth: np.ndarray             # HxW float32; -inf = nada
    normal: np.ndarray            # HxWx3
    prim: np.ndarray              # HxW int32; -1 = nada
    role: np.ndarray              # HxW int16
    part: np.ndarray              # HxW int16
    cam: Camera
    roles: list
    parts: list
    seconds: float = 0.0
    marched: int = 0


def rasterize(scene: Scene3, cam: Camera, max_steps: int = 36, eps_px: float = 0.35) -> Buffers:
    """Dibuja todas las primitivas (de adelante hacia atrás) con sphere tracing ortográfico; la cámara mira hacia -z."""
    import time
    t0 = time.time()
    W, H, ppu = cam.W, cam.H, cam.ppu
    zbuf = np.full((H, W), -np.inf, F)
    nrm = np.zeros((H, W, 3), F)
    pid = np.full((H, W), -1, np.int32)
    eps = eps_px / ppu
    boxes = [p.bbox() for p in scene.prims]
    order = sorted(range(len(scene.prims)), key=lambda i: -float(boxes[i][1][2]))
    marched = 0
    for i in order:
        prim = scene.prims[i]
        lo, hi = boxes[i]
        x0 = int(max(0, math.floor((lo[0] - cam.cx) * ppu + W / 2.0 - 1)))
        x1 = int(min(W, math.ceil((hi[0] - cam.cx) * ppu + W / 2.0 + 1)))
        y0 = int(max(0, math.floor(H / 2.0 - (hi[1] - cam.cy) * ppu - 1)))
        y1 = int(min(H, math.ceil(H / 2.0 - (lo[1] - cam.cy) * ppu + 1)))
        if x1 <= x0 or y1 <= y0:
            continue
        xs = (np.arange(x0, x1, dtype=F) + 0.5 - W / 2.0) / ppu + cam.cx
        ys = (H / 2.0 - (np.arange(y0, y1, dtype=F) + 0.5)) / ppu + cam.cy
        X, Y = np.meshgrid(xs, ys)
        zmax, zmin = float(hi[2]) + 1e-3, float(lo[2]) - 1e-3
        zlow = np.maximum(zbuf[y0:y1, x0:x1], zmin).ravel()
        X, Y = X.ravel(), Y.ravel()
        act = np.nonzero(zlow < zmax)[0]
        if not len(act):
            continue
        t = np.zeros(len(X), F)
        hit_idx, hit_t = [], []
        for _ in range(max_steps):
            if not len(act):
                break
            z = zmax - t[act]
            P = np.stack([X[act], Y[act], z], -1)
            d = prim.dist(P)
            marched += len(act)
            hit = d < eps
            if hit.any():
                hit_idx.append(act[hit])
                hit_t.append(t[act[hit]])
            step = np.maximum(d, eps * 0.5)
            t[act] += step
            keep = ~hit & (zmax - t[act] > zlow[act])
            act = act[keep]
        if not hit_idx:
            continue
        hi_ = np.concatenate(hit_idx)
        zh = zmax - np.concatenate(hit_t)
        P = np.stack([X[hi_], Y[hi_], zh], -1)
        h = 0.6 / ppu
        gx = prim.dist(P + np.array([h, 0, 0], F)) - prim.dist(P - np.array([h, 0, 0], F))
        gy = prim.dist(P + np.array([0, h, 0], F)) - prim.dist(P - np.array([0, h, 0], F))
        gz = prim.dist(P + np.array([0, 0, h], F)) - prim.dist(P - np.array([0, 0, h], F))
        n = np.stack([gx, gy, gz], -1)
        n /= np.maximum(_len(n), 1e-9)[:, None]
        yy, xx = np.divmod(hi_, x1 - x0)
        yy, xx = yy + y0, xx + x0
        better = zh > zbuf[yy, xx]
        yy, xx, zh, n = yy[better], xx[better], zh[better], n[better]
        zbuf[yy, xx] = zh
        nrm[yy, xx] = n
        pid[yy, xx] = i
    role_of = np.array([scene.role_id(p.role) for p in scene.prims] + [-1], np.int16)
    part_of = np.array([scene.part_id(p.part) for p in scene.prims] + [-1], np.int16)
    return Buffers(zbuf, nrm, pid, role_of[pid], part_of[pid], cam, list(scene.roles), list(scene.parts), time.time() - t0, marched)


# ------------------------------------------------------------------------------------------------------------ luz
def _unit(v):
    v = np.asarray(v, F)
    return v / max(float(np.linalg.norm(v)), 1e-9)


DEFAULT_LIGHT = dict(key=(-0.55, 0.60, 0.58), fill=(0.65, 0.05, 0.75), rim=(0.25, 0.35, -0.9), ambient=0.36, key_k=0.82, fill_k=0.20, rim_k=0.20,
                     wrap=0.30, ao=0.9, ao_sigma=0.018)


EMISSIVE = ("flash",)


def shade(buf: Buffers, color_of_role: dict, gloss_of_role: dict | None = None, light: dict | None = None) -> dict:
    """Buffers → albedo (color de cada rol, sin luz), luz (0..~1.3), rgb compuesto y máscara. Todo a la resolución de los buffers."""
    L = {**DEFAULT_LIGHT, **(light or {})}
    m = buf.prim >= 0
    n = buf.normal
    key, fill, rim = _unit(L["key"]), _unit(L["fill"]), _unit(L["rim"])
    ndl = (n * key).sum(-1)
    diff = np.clip((ndl + L["wrap"]) / (1.0 + L["wrap"]), 0.0, 1.0)
    dfill = np.clip((n * fill).sum(-1), 0.0, 1.0)
    drim = np.clip((n * rim).sum(-1), 0.0, 1.0) ** 2
    # oclusión ambiental barata: el fondo cuenta como lejano; un punto «más atrás» que su vecindario está en un rincón
    fgmin = float(buf.depth[m].min()) if m.any() else 0.0
    dz = np.where(m, buf.depth, fgmin - 0.2).astype(F)
    sigma = max(1.0, L["ao_sigma"] * buf.cam.ppu)
    occ = np.clip((ndi.gaussian_filter(dz, sigma) - dz) * buf.cam.ppu / (sigma * 5.0), 0.0, 1.0)
    ao = 1.0 - L["ao"] * occ
    light = L["ambient"] * ao + L["key_k"] * diff * (0.55 + 0.45 * ao) + L["fill_k"] * dfill * ao + L["rim_k"] * drim
    light = np.where(m, light, 0.0).astype(F)
    for i, r in enumerate(buf.roles):                       # lo que emite luz propia (el fogonazo del arma) no recibe sombra
        if r in EMISSIVE:
            light = np.where(m & (buf.role == i), 1.12, light).astype(F)
    albedo = np.zeros(m.shape + (3,), F)
    lut = np.zeros((len(buf.roles) + 1, 3), F)
    glut = np.zeros(len(buf.roles) + 1, F)
    for i, r in enumerate(buf.roles):
        lut[i] = np.asarray(color_of_role.get(r, (0.5, 0.5, 0.5)), F)
        glut[i] = float((gloss_of_role or {}).get(r, 0.0))
    ridx = np.where(m, buf.role, len(buf.roles))
    albedo[:] = lut[ridx]
    gl = glut[ridx]
    half = _unit(key + np.array([0, 0, 1], F))
    spec = np.clip((n * half).sum(-1), 0.0, 1.0) ** 28 * gl * diff
    rgb = np.clip(albedo * light[..., None] + spec[..., None] * 0.85, 0.0, 1.0)
    return {"albedo": albedo, "light": light, "rgb": rgb.astype(F), "mask": m.astype(F), "spec": spec.astype(F)}
