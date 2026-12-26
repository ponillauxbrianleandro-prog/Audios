"""kprop: utilería y escenario de la prueba T1 (se ejecuta DENTRO de Blender, headless).

Todo se modela en coordenadas de GODOT (x derecha, y arriba, z hacia la cámara) con `G(x, y, z)`; Blender recibe
(x, -z, y), que es lo que el exportador glTF devuelve a Godot sin cambios. Las piezas pequeñas se acumulan en una
`Soup` (una malla, varios materiales). Nombres de material «<Grupo>_<rol>»: el rol decide el sombreado en Godot.
"""
import math
import random

import bpy
from mathutils import Matrix, Vector

import kb
import kfig
from kfig import Soup

V = Vector


def G(x, y, z):
    """Punto en coordenadas de Godot -> Blender."""
    return V((x, -z, y))


# ----------------------------------------------------------------------------- piezas básicas en una Soup (coordenadas de Godot)
_CUBE_V = [(-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1), (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)]
_CUBE_F = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (1, 2, 6, 5), (3, 0, 4, 7)]


def _rot(yaw=0.0, pitch=0.0, roll=0.0):
    return Matrix.Rotation(math.radians(yaw), 3, "Y") @ Matrix.Rotation(math.radians(pitch), 3, "X") @ Matrix.Rotation(math.radians(roll), 3, "Z")


def put_box(sp, mat, center, size, yaw=0.0, pitch=0.0, roll=0.0, group=None):
    """Caja: size = (x, y, z) locales; giros en grados alrededor de y (yaw), x (pitch) y z (roll), en ese orden de composición."""
    Rg = _rot(yaw, pitch, roll)
    verts = []
    for cx, cy, cz in _CUBE_V:
        p = Rg @ V((cx * size[0] / 2, cy * size[1] / 2, cz * size[2] / 2))
        verts.append(G(center[0] + p.x, center[1] + p.y, center[2] + p.z))
    # el cambio de ejes (x,y,z)->(x,-z,y) invierte la orientación de las caras: se invierte el orden de cada una
    sp.add(verts, [tuple(reversed(f)) for f in _CUBE_F], mat, group=group)


def put_cyl(sp, mat, center, r, h, axis="y", sides=12, r2=None, yaw=0.0, caps=True):
    """Cilindro (cono truncado si r2) con eje y, x o z (de Godot); centrado en `center`."""
    r2 = r if r2 is None else r2
    verts, faces = [], []
    Ry = Matrix.Rotation(math.radians(yaw), 3, "Y")

    def pt(a, y, rad):
        p = V((math.cos(a) * rad, y, math.sin(a) * rad))
        if axis == "x":
            p = V((p.y, p.x, p.z))
        elif axis == "z":
            p = V((p.x, p.z, p.y))
        p = Ry @ p
        return G(center[0] + p.x, center[1] + p.y, center[2] + p.z)

    for i in range(sides):
        a = 2 * math.pi * i / sides
        verts.append(pt(a, -h / 2, r))
        verts.append(pt(a, h / 2, r2))
    for i in range(sides):
        j = (i + 1) % sides
        faces.append((2 * i, 2 * j, 2 * j + 1, 2 * i + 1))
    if caps:
        c0 = len(verts)
        verts.append(pt(0, -h / 2, 0.0))
        verts.append(pt(0, h / 2, 0.0))
        for i in range(sides):
            j = (i + 1) % sides
            faces.append((2 * i, c0, 2 * j))
            faces.append((2 * i + 1, 2 * j + 1, c0 + 1))
    sp.add(verts, faces, mat)


def put_sphere(sp, mat, center, radii, seg=(12, 8), yaw=0.0):
    verts, faces = [], []
    U, W = seg
    Ry = Matrix.Rotation(math.radians(yaw), 3, "Y")
    for j in range(W + 1):
        th = math.pi * j / W
        for i in range(U):
            ph = 2 * math.pi * i / U
            p = Ry @ V((math.sin(th) * math.cos(ph) * radii[0], math.cos(th) * radii[1], math.sin(th) * math.sin(ph) * radii[2]))
            verts.append(G(center[0] + p.x, center[1] + p.y, center[2] + p.z))
    for j in range(W):
        for i in range(U):
            i2 = (i + 1) % U
            faces.append((j * U + i, (j + 1) * U + i, (j + 1) * U + i2, j * U + i2))
    sp.add(verts, faces, mat)


def mats_from(prefix, table):
    """table: {rol: (hex, rugosidad, metal, emisión_hex|None, fuerza)} -> {rol: material} con nombres «prefix_rol»."""
    out = {}
    for role, (hx, rough, metal, em, k) in table.items():
        out[role] = kb.mat(f"{prefix}_{role}", kb.hex2rgb(hx), rough=rough, metal=metal, emit=(kb.hex2rgb(em) if em else None), emit_strength=k)
    return out


class Frame:
    """Sistema local (u a lo largo, v arriba, w hacia afuera) de una pared: origen de Godot + giro yaw."""

    def __init__(self, origin, yaw):
        self.o, self.yaw, self.R = V(origin), yaw, Matrix.Rotation(math.radians(yaw), 3, "Y")

    def p(self, u, v, w):
        q = self.R @ V((u, v, w))
        return (self.o.x + q.x, self.o.y + q.y, self.o.z + q.z)

    def box(self, sp, mat, c, size, pitch=0.0, roll=0.0):
        put_box(sp, mat, self.p(*c), size, yaw=self.yaw, pitch=pitch, roll=roll)

    def cyl(self, sp, mat, c, r, h, axis="y", sides=10, r2=None):
        put_cyl(sp, mat, self.p(*c), r, h, axis=axis, sides=sides, r2=r2, yaw=self.yaw)


# ----------------------------------------------------------------------------- fachada con ventanas
def facade(sp, M, fr, width, height, floors=5, cols=7, seed=1, lit=0.42, ac=0.22, depth=0.6, ground_floor=True, door_cols=()):
    """Fachada en el marco `fr` (u: 0..width, v: 0..height, w: hacia afuera). Planta baja alta con puertas/persianas."""
    rng = random.Random(seed)
    fr.box(sp, M["wall"], (width / 2, height / 2, -depth / 2), (width, height, depth))
    gh = 3.4 if ground_floor else 0.0           # planta baja más alta
    fh = (height - gh) / floors
    cw = width / cols
    # franja de zócalo
    if gh:
        fr.box(sp, M["wall2"], (width / 2, gh / 2, 0.02), (width, gh, 0.08))
    for f in range(floors):
        fy = gh + fh * f
        fr.box(sp, M["ledge"], (width / 2, fy, 0.13), (width + 0.3, 0.2, 0.5))
        for c in range(cols):
            wx = cw * (c + 0.5)
            wy = fy + fh * 0.55
            ww, wh = cw * 0.5, fh * 0.46
            r = rng.random()
            role = "win_warm" if r < lit * 0.65 else ("win_cool" if r < lit else "win_dark")
            fr.box(sp, M["frame"], (wx, wy, 0.04), (ww + 0.26, wh + 0.26, 0.14))
            fr.box(sp, M[role], (wx, wy, 0.12), (ww, wh, 0.06))
            fr.box(sp, M["frame"], (wx, wy, 0.17), (0.07, wh, 0.05))
            fr.box(sp, M["frame"], (wx, wy + wh * 0.12, 0.17), (ww, 0.06, 0.05))
            fr.box(sp, M["sill"], (wx, wy - wh / 2 - 0.18, 0.22), (ww + 0.45, 0.13, 0.5))
            if rng.random() < ac:
                fr.box(sp, M["ac"], (wx + rng.uniform(-0.15, 0.15), wy - wh / 2 - 0.62, 0.55), (ww * 0.78, 0.52, 0.6))
                fr.box(sp, M["frame"], (wx, wy - wh / 2 - 0.62, 0.86), (ww * 0.62, 0.36, 0.03))
    fr.box(sp, M["ledge"], (width / 2, gh, 0.13), (width + 0.3, 0.24, 0.55)) if gh else None
    fr.box(sp, M["ledge"], (width / 2, height, 0.18), (width + 0.5, 0.4, 0.8))      # cornisa
    for pu in (0.55, width - 0.55):
        fr.cyl(sp, M["pipe"], (pu, height / 2, 0.32), 0.09, height, sides=8)
        for k in range(1, 6):
            fr.box(sp, M["frame"], (pu, height * k / 6, 0.32), (0.26, 0.1, 0.26))


def storefront(sp, M, fr, u0, u1, h=3.0, shutter=True):
    """Local de planta baja: marco, persiana metálica a medio bajar o puerta, cartel apagado encima."""
    w = u1 - u0
    cu = (u0 + u1) / 2
    fr.box(sp, M["frame"], (cu, h / 2, 0.1), (w + 0.4, h + 0.2, 0.2))
    if shutter:
        n = int(h / 0.1)
        for k in range(n):
            fr.box(sp, M["shutter"], (cu, 0.08 + k * 0.1 + (h - 0.2) * 0.0, 0.2), (w, 0.085, 0.07))
        fr.box(sp, M["frame"], (cu, h * 0.97, 0.26), (w + 0.1, 0.18, 0.2))
    else:
        fr.box(sp, M["win_dark"], (cu, h / 2, 0.12), (w - 0.2, h - 0.2, 0.06))


def fire_escape(sp, M, fr, u0, u1, floors, y0, fh, w_depth=1.5):
    """Escalera de incendios: plataformas con barandas, escalones en diagonal y escalera plegable."""
    w = u1 - u0
    cu = (u0 + u1) / 2
    for f in range(floors):
        fy = y0 + fh * f
        fr.box(sp, M["frame"], (cu, fy, w_depth / 2 + 0.15), (w, 0.07, w_depth))
        fr.box(sp, M["frame"], (cu, fy + 0.95, w_depth + 0.15), (w, 0.05, 0.05))
        fr.box(sp, M["frame"], (cu, fy + 0.5, w_depth + 0.15), (w, 0.04, 0.04))
        for k in range(9):
            fr.box(sp, M["frame"], (u0 + w * k / 8, fy + 0.48, w_depth + 0.15), (0.035, 0.95, 0.035))
        for uu in (u0 + 0.02, u1 - 0.02):
            fr.box(sp, M["frame"], (uu, fy + 0.95, w_depth / 2 + 0.15), (0.05, 0.05, w_depth))
            fr.box(sp, M["frame"], (uu, fy + 0.48, w_depth / 2 + 0.15), (0.035, 0.95, 0.035))
        if f < floors - 1:  # tramo de escalones hasta el piso siguiente
            steps = 10
            for k in range(steps):
                t = k / steps
                fr.box(sp, M["frame"], (u0 + 0.35, fy + fh * t + 0.1, 0.35 + (w_depth - 0.2) * t), (0.6, 0.045, 0.26))
            fr.box(sp, M["frame"], (u0 + 0.05, fy + fh / 2 + 0.05, 0.35 + (w_depth - 0.2) / 2), (0.04, 0.05, math.hypot(fh, w_depth) * 1.0), pitch=math.degrees(math.atan2(fh, w_depth - 0.2)))
            fr.box(sp, M["frame"], (u0 + 0.65, fy + fh / 2 + 0.05, 0.35 + (w_depth - 0.2) / 2), (0.04, 0.05, math.hypot(fh, w_depth) * 1.0), pitch=math.degrees(math.atan2(fh, w_depth - 0.2)))


# ----------------------------------------------------------------------------- utilería
def lamp_post(sp, M, x, z, height=5.4, arm=1.5, toward=-1.0):
    """Farola con brazo hacia `toward` (+1 = +x, -1 = -x). Devuelve la posición (Godot) de la lámpara."""
    put_cyl(sp, M["metal"], (x, 0.25, z), 0.2, 0.5, sides=10, r2=0.14)
    put_cyl(sp, M["metal"], (x, height / 2, z), 0.075, height, sides=10, r2=0.055)
    put_cyl(sp, M["metal"], (x, 1.5, z), 0.11, 0.12, sides=10)
    put_box(sp, M["metal"], (x + toward * arm / 2, height - 0.1, z), (arm, 0.09, 0.09))
    lx = x + toward * arm
    put_box(sp, M["metal"], (lx, height - 0.02, z), (0.75, 0.1, 0.34))
    put_box(sp, M["lamp"], (lx, height - 0.1, z), (0.66, 0.06, 0.28))
    put_cyl(sp, M["metal"], (x, height + 0.02, z), 0.09, 0.14, sides=8)
    return (lx, height - 0.14, z)


def vending(sp, M, x, z, yaw=0.0, color_cycle=None):
    """Expendedora de bebidas con frente luminoso. (x, z) = centro de la base; el frente mira a +z girado `yaw`."""
    fr = Frame((x, 0, z), yaw)
    fr.box(sp, M["vend"], (0, 0.95, 0), (1.0, 1.9, 0.82))
    fr.box(sp, M["metal"], (0, 0.06, 0.02), (1.04, 0.12, 0.86))
    fr.box(sp, M["glow_panel"], (-0.1, 1.15, 0.425), (0.68, 1.25, 0.04))
    cols = color_cycle or ["#ff4d6d", "#ffd166", "#4cc9f0", "#80ed99", "#c77dff", "#ff9e00"]
    for r in range(5):
        for c in range(4):
            col = cols[(r * 4 + c) % len(cols)]
            m = kb.mat(f"Vend_can{(r * 4 + c) % len(cols)}", kb.hex2rgb(col), rough=0.35, metal=0.5, emit=kb.hex2rgb(col), emit_strength=1.2)
            fr.cyl(sp, m, (-0.3 + c * 0.17, 1.62 - r * 0.24, 0.4), 0.05, 0.16, sides=8)
    fr.box(sp, M["frame"], (0.37, 1.2, 0.425), (0.2, 0.8, 0.05))
    fr.box(sp, M["glow_panel2"], (0.37, 1.45, 0.45), (0.12, 0.08, 0.03))
    fr.box(sp, M["frame"], (0.37, 1.1, 0.45), (0.12, 0.2, 0.03))
    fr.box(sp, M["frame"], (0.0, 0.34, 0.425), (0.9, 0.3, 0.05))
    fr.box(sp, M["neon_pink"], (0.0, 1.83, 0.43), (0.88, 0.06, 0.04))


def crate_stack(sp, M, x, z, yaw=0.0, n=3, seed=3):
    rng = random.Random(seed)
    for i in range(n):
        s = rng.uniform(0.55, 0.75)
        ox, oz = rng.uniform(-0.06, 0.06), rng.uniform(-0.06, 0.06)
        cy = s / 2 + sum(0 for _ in range(i))
        base_h = i * 0.62
        put_box(sp, M["crate"], (x + ox, base_h + s / 2, z + oz), (s, s, s), yaw=yaw + rng.uniform(-12, 12))
        for k in (-1, 1):
            put_box(sp, M["crate_dark"], (x + ox, base_h + s / 2 + k * s * 0.34, z + oz), (s + 0.02, 0.07, s + 0.02), yaw=yaw)


def barrel(sp, M, x, z, color="barrel", tilt=0.0, yaw=0.0, y=0.0):
    put_cyl(sp, M[color], (x, y + 0.45, z), 0.3, 0.9, sides=14)
    for k in (0.2, 0.7):
        put_cyl(sp, M["metal"], (x, y + k, z), 0.31, 0.06, sides=14)
    put_cyl(sp, M["metal"], (x, y + 0.9, z), 0.3, 0.03, sides=14)


def dumpster(sp, M, x, z, yaw=0.0):
    fr = Frame((x, 0, z), yaw)
    fr.box(sp, M["dump"], (0, 0.75, 0), (1.9, 1.1, 0.95))
    fr.box(sp, M["metal"], (0, 0.18, 0), (1.95, 0.12, 1.0))
    fr.box(sp, M["dump2"], (0, 1.34, 0.0), (1.95, 0.1, 1.02))
    for sx in (-0.7, 0.7):
        put_cyl(sp, M["metal"], Frame((x, 0, z), yaw).p(sx, 0.1, 0.55), 0.09, 0.08, axis="z", sides=10, yaw=yaw)
    fr.box(sp, M["paint"], (0, 0.9, 0.485), (1.2, 0.16, 0.02))


def cone(sp, M, x, z):
    put_cyl(sp, M["cone"], (x, 0.33, z), 0.22, 0.66, sides=12, r2=0.045)
    put_cyl(sp, M["cone_w"], (x, 0.34, z), 0.15, 0.12, sides=12, r2=0.125)
    put_box(sp, M["cone"], (x, 0.03, z), (0.5, 0.06, 0.5))


def bollard(sp, M, x, z, h=0.9):
    put_cyl(sp, M["metal"], (x, h / 2, z), 0.1, h, sides=10)
    put_cyl(sp, M["hazard"], (x, h * 0.8, z), 0.105, 0.1, sides=10)


def paper(sp, M, c, yaw, pitch, roll, s=0.22):
    put_box(sp, M["paper"], c, (s, 0.004, s * 1.3), yaw=yaw, pitch=pitch, roll=roll)
