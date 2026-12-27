"""Formas 2D por campos de distancia con signo (SDF) y compositor de escenas por partes.
Todo en coordenadas unitarias ([0,1] x [0,1], y hacia abajo). Una escena es JSON puro (partes con forma, rol de color, orden z),
así que se puede guardar, editar y volver a renderizar de forma determinista. El render produce albedo, luz, normales, altura,
máscara y mapa de partes: la materia prima que usa el pintor de Kernel para aplicar un estilo."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from scipy import ndimage as ndi

from ..vision import color


# ------------------------------------------------------------------------------------------ primitivas
def grid(w, h=None):
    h = h or w
    ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
    s = float(max(w, h))
    return (xs + 0.5) / s, (ys + 0.5) / s


def _rot(X, Y, c, deg):
    if not deg:
        return X - c[0], Y - c[1]
    a = math.radians(-deg)
    ca, sa = math.cos(a), math.sin(a)
    dx, dy = X - c[0], Y - c[1]
    return dx * ca - dy * sa, dx * sa + dy * ca


def sdf_ellipse(X, Y, c, r, rot=0):
    x, y = _rot(X, Y, c, rot)
    k = np.sqrt((x / r[0]) ** 2 + (y / r[1]) ** 2)
    return ((k - 1) * min(r[0], r[1])).astype(np.float32)


def sdf_rbox(X, Y, c, size, rnd=0.0, rot=0):
    x, y = _rot(X, Y, c, rot)
    hw, hh = size[0] / 2 - rnd, size[1] / 2 - rnd
    qx, qy = np.abs(x) - hw, np.abs(y) - hh
    return (np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - rnd).astype(np.float32)


def sdf_capsule(X, Y, a, b, r0, r1=None):
    r1 = r0 if r1 is None else r1
    ax, ay, bx, by = a[0], a[1], b[0], b[1]
    px, py = X - ax, Y - ay
    dx, dy = bx - ax, by - ay
    t = np.clip((px * dx + py * dy) / (dx * dx + dy * dy + 1e-12), 0, 1)
    r = r0 + (r1 - r0) * t
    return (np.hypot(px - t * dx, py - t * dy) - r).astype(np.float32)


def sdf_poly(X, Y, pts, rnd=0.0):
    P = np.asarray(pts, np.float32)
    n = len(P)
    d = np.full(X.shape, 1e9, np.float32)
    inside = np.zeros(X.shape, bool)
    for i in range(n):
        a, b = P[i], P[(i + 1) % n]
        ex, ey = b[0] - a[0], b[1] - a[1]
        wx, wy = X - a[0], Y - a[1]
        t = np.clip((wx * ex + wy * ey) / (ex * ex + ey * ey + 1e-12), 0, 1)
        d = np.minimum(d, np.hypot(wx - t * ex, wy - t * ey))
        c1 = (Y >= a[1]) != (Y >= b[1])
        cross = ex * wy - ey * wx
        inside ^= c1 & ((cross > 0) == (b[1] > a[1]))
    return (np.where(inside, -d, d) - rnd).astype(np.float32)


def sdf_ribbon(X, Y, pts, widths):
    """Cinta de ancho variable a lo largo de una polilínea (colas, mechones, hojas)."""
    P = np.asarray(pts, np.float32)
    W = np.asarray(widths, np.float32) / 2
    d = np.full(X.shape, 1e9, np.float32)
    for i in range(len(P) - 1):
        a, b = P[i], P[i + 1]
        ex, ey = b[0] - a[0], b[1] - a[1]
        wx, wy = X - a[0], Y - a[1]
        t = np.clip((wx * ex + wy * ey) / (ex * ex + ey * ey + 1e-12), 0, 1)
        r = W[i] + (W[i + 1] - W[i]) * t
        d = np.minimum(d, np.hypot(wx - t * ex, wy - t * ey) - r)
    return d


def smin(a, b, k):
    if k <= 0:
        return np.minimum(a, b)
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b * (1 - h) + a * h - k * h * (1 - h)


def bezier_pts(p, n=16):
    p = np.asarray(p, np.float32)
    t = np.linspace(0, 1, n)[:, None]
    if len(p) == 3:
        return (1 - t) ** 2 * p[0] + 2 * (1 - t) * t * p[1] + t ** 2 * p[2]
    return (1 - t) ** 3 * p[0] + 3 * (1 - t) ** 2 * t * p[1] + 3 * (1 - t) * t ** 2 * p[2] + t ** 3 * p[3]


def shape_sdf(spec, X, Y):
    """Evalúa una forma descrita como dict. Tipos: ellipse, rbox, capsule, poly, ribbon, bezier_ribbon, union, sub, inter, offset."""
    t = spec["type"]
    if t == "ellipse":
        return sdf_ellipse(X, Y, spec["c"], spec["r"], spec.get("rot", 0))
    if t == "circle":
        return sdf_ellipse(X, Y, spec["c"], (spec["r"], spec["r"]))
    if t == "rbox":
        return sdf_rbox(X, Y, spec["c"], spec["size"], spec.get("round", 0), spec.get("rot", 0))
    if t == "capsule":
        return sdf_capsule(X, Y, spec["a"], spec["b"], spec["r0"], spec.get("r1"))
    if t == "poly":
        return sdf_poly(X, Y, spec["pts"], spec.get("round", 0))
    if t == "ribbon":
        return sdf_ribbon(X, Y, spec["pts"], spec["widths"])
    if t == "bezier_ribbon":
        pts = bezier_pts(spec["ctrl"], spec.get("n", 18))
        w = np.interp(np.linspace(0, 1, len(pts)), np.linspace(0, 1, len(spec["widths"])), spec["widths"])
        return sdf_ribbon(X, Y, pts, w)
    if t == "union":
        d = shape_sdf(spec["items"][0], X, Y)
        for it in spec["items"][1:]:
            d = smin(d, shape_sdf(it, X, Y), spec.get("k", 0.0))
        return d
    if t == "sub":
        return np.maximum(shape_sdf(spec["a"], X, Y), -shape_sdf(spec["b"], X, Y))
    if t == "inter":
        return np.maximum(shape_sdf(spec["a"], X, Y), shape_sdf(spec["b"], X, Y))
    if t == "offset":
        return shape_sdf(spec["a"], X, Y) - spec["d"]
    raise ValueError(f"forma desconocida: {t}")


# ------------------------------------------------------------------------------------------ escena
@dataclass
class Part:
    name: str
    shape: dict
    role: str = "accent"           # rol de color (se resuelve con la paleta); o "#rrggbb"
    z: int = 0
    inflate: float = 0.05          # radio de «inflado» (unidades) para el relieve; 0 = plano
    shade: float = 1.0             # cuánto recibe sombreado (0 = plano, p. ej. ojos)
    spec: float = 0.0              # brillo especular
    alpha: float = 1.0
    group: str = ""                # etiqueta semántica (head, torso, arm_l…)

    def to_dict(self):
        return dict(self.__dict__)


@dataclass
class Scene:
    parts: list = field(default_factory=list)
    palette: dict = field(default_factory=dict)       # rol -> "#rrggbb"
    meta: dict = field(default_factory=dict)

    def add(self, *a, **k):
        p = Part(*a, **k)
        self.parts.append(p)
        return p

    def to_dict(self):
        return {"parts": [p.to_dict() for p in self.parts], "palette": self.palette, "meta": self.meta}

    @staticmethod
    def from_dict(d):
        return Scene([Part(**p) for p in d["parts"]], dict(d.get("palette", {})), dict(d.get("meta", {})))


DEFAULT_LIGHT = (-0.45, -0.6, 0.66)     # luz desde arriba a la izquierda (x, y hacia abajo, z hacia el observador)


def _role_color(role, palette):
    if isinstance(role, str) and role.startswith("#"):
        return color.hex_to_rgb(role)
    return color.hex_to_rgb(palette.get(role, palette.get("accent", "#888888")))


def render_scene(scene: Scene, size=512, light=DEFAULT_LIGHT, bg=None, ambient=0.55, diffuse=0.62, aspect=1.0):
    """-> dict: albedo (HxWx3, sin sombrear), light (HxW, 0..1), rgb (sombreado por defecto), mask, part_id, normal, height."""
    W = int(size * aspect) if aspect >= 1 else int(size)
    H = int(size / aspect) if aspect < 1 else int(size)
    X, Y = grid(W, H)
    L = np.asarray(light, np.float32)
    L = L / np.linalg.norm(L)
    albedo = np.zeros((H, W, 3), np.float32)
    lightmap = np.zeros((H, W), np.float32)
    rgb = np.zeros((H, W, 3), np.float32)
    height = np.zeros((H, W), np.float32)
    normal = np.zeros((H, W, 3), np.float32); normal[..., 2] = 1
    part_id = np.full((H, W), -1, np.int32)
    mask = np.zeros((H, W), np.float32)
    s = float(max(W, H))
    for idx, p in sorted(enumerate(scene.parts), key=lambda t: t[1].z):
        d = shape_sdf(p.shape, X, Y)
        a = np.clip(0.5 - d * s, 0, 1) * p.alpha
        if a.max() <= 0:
            continue
        col = _role_color(p.role, scene.palette)
        if p.inflate > 0 and p.shade > 0:
            t = np.clip(-d / p.inflate, 0, 1)
            h = np.sqrt(1 - (1 - t) ** 2) * p.inflate
            gy, gx = np.gradient(h * s)                # pendiente por píxel (unidades de píxel)
            n = np.stack([-gx * 1.6, -gy * 1.6, np.ones_like(h)], -1)
            n /= np.linalg.norm(n, axis=-1, keepdims=True)
            ndl = np.clip(n @ L, 0, 1)
        else:
            h = np.zeros_like(d); n = np.zeros(d.shape + (3,), np.float32); n[..., 2] = 1
            ndl = np.full(d.shape, float(L[2]), np.float32)
        shade = (1 - p.shade) * 1.0 + p.shade * (ambient + diffuse * ndl)
        base = np.broadcast_to(col, (H, W, 3))
        lit = base * shade[..., None]
        if p.spec > 0:
            lit = lit + p.spec * (np.clip(n @ _half(L), 0, 1) ** 28)[..., None]
        aa = a[..., None]
        albedo = albedo * (1 - aa) + base * aa
        rgb = rgb * (1 - aa) + np.clip(lit, 0, 1) * aa
        lightmap = lightmap * (1 - a) + ndl * a
        height = height * (1 - a) + h * a
        normal = normal * (1 - aa) + n * aa
        part_id = np.where(a > 0.5, idx, part_id)
        mask = np.maximum(mask, a)
    normal = normal / np.maximum(np.linalg.norm(normal, axis=-1, keepdims=True), 1e-6)   # la mezcla en bordes anti-aliased acorta los vectores
    if bg is not None:
        b = np.asarray(bg, np.float32)
        rgb = rgb + b * (1 - mask[..., None]) if mask.max() > 0 else rgb
        rgb = np.clip(rgb, 0, 1)
    return {"albedo": albedo, "light": lightmap, "rgb": np.clip(rgb, 0, 1), "mask": mask, "part_id": part_id,
            "normal": normal, "height": height}


def _half(L):
    v = L + np.array([0, 0, 1], np.float32)
    return v / np.linalg.norm(v)


def part_mask(render, scene, name_or_group):
    ids = [i for i, p in enumerate(scene.parts) if p.name == name_or_group or p.group == name_or_group]
    return np.isin(render["part_id"], ids).astype(np.float32)


# ------------------------------------------------------------------------------------------ transformaciones y composición
_SCALE_KEYS = ("r", "r0", "r1", "round", "d", "k")


def transform_shape(spec, s, dx, dy):
    """Escala `s` (respecto del origen) y traslada (dx, dy) cualquier forma. Devuelve una forma nueva."""
    t = spec["type"]
    o = dict(spec)

    def pt(q):
        return (q[0] * s + dx, q[1] * s + dy)
    for k in ("c", "a", "b") if t not in ("sub", "inter", "offset") else ():
        if k in o and isinstance(o[k], (list, tuple)) and len(o[k]) == 2 and not isinstance(o[k][0], dict):
            o[k] = pt(o[k])
    if t in ("poly", "ribbon"):
        o["pts"] = [pt(q) for q in spec["pts"]]
    if t == "bezier_ribbon":
        o["ctrl"] = [pt(q) for q in spec["ctrl"]]
    if "widths" in o:
        o["widths"] = [w * s for w in spec["widths"]]
    if "size" in o:
        o["size"] = (spec["size"][0] * s, spec["size"][1] * s)
    if t == "ellipse":
        o["r"] = (spec["r"][0] * s, spec["r"][1] * s)
    elif t in ("circle", "capsule", "rbox", "poly", "offset", "union"):
        for k in ("r", "r0", "r1", "round", "d", "k"):
            if k in o and o[k] is not None and not isinstance(o[k], (list, tuple, dict)):
                o[k] = o[k] * s
    if t == "union":
        o["items"] = [transform_shape(i, s, dx, dy) for i in spec["items"]]
    if t in ("sub", "inter"):
        o["a"] = transform_shape(spec["a"], s, dx, dy)
        o["b"] = transform_shape(spec["b"], s, dx, dy)
    if t == "offset":
        o["a"] = transform_shape(spec["a"], s, dx, dy)
    return o


def place(scene: Scene, s=1.0, dx=0.0, dy=0.0, z_offset=0, flip=False, pivot=(0.5, 0.5)):
    """Copia de la escena escalada alrededor de `pivot`, trasladada y con z desplazado. flip=True espeja en horizontal."""
    px, py = pivot
    out = Scene(palette=dict(scene.palette), meta=dict(scene.meta))
    for p in scene.parts:
        shp = p.shape
        if flip:
            shp = _mirror_x(shp, px)
        shp = transform_shape(shp, s, dx + px - px * s, dy + py - py * s)
        q = Part(**{**p.to_dict(), "shape": shp, "z": p.z + z_offset, "inflate": p.inflate * s})
        out.parts.append(q)
    return out


def _mirror_x(spec, px):
    t = spec["type"]
    o = dict(spec)

    def m(q):
        return (2 * px - q[0], q[1])
    for k in ("c", "a", "b"):
        if k in o and isinstance(o[k], (list, tuple)) and len(o[k]) == 2 and not isinstance(o[k][0], dict):
            o[k] = m(o[k])
    if "pts" in o:
        o["pts"] = [m(q) for q in spec["pts"]]
    if "ctrl" in o:
        o["ctrl"] = [m(q) for q in spec["ctrl"]]
    if "rot" in o and o["rot"]:
        o["rot"] = -o["rot"]
    if t == "union":
        o["items"] = [_mirror_x(i, px) for i in spec["items"]]
    if t in ("sub", "inter"):
        o["a"] = _mirror_x(spec["a"], px); o["b"] = _mirror_x(spec["b"], px)
    if t == "offset":
        o["a"] = _mirror_x(spec["a"], px)
    return o


def merge(*scenes: Scene, palette=None):
    out = Scene(palette=dict(palette or {}), meta={"merged": True})
    for sc in scenes:
        if not out.palette:
            out.palette = dict(sc.palette)
        out.parts.extend(sc.parts)
    return out
