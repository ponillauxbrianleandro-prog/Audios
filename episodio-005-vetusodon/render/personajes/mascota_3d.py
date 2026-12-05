#!/usr/bin/env python3
"""Mascota 3D del canal (v2) — el LIBRO GORDO generado desde cero con Blender (`bpy`), sin recortar ninguna foto.

Forma: el bloque de hojas se ABOMBA hacia el centro («joroba» arriba y abajo, más grueso en el medio que en los bordes), las tapas burdeos
siguen esa curva, los esquineros de latón y el marco fino de la portada quedan planos en las esquinas (donde la curva ya bajó), el lomo es
redondeado y el canto muestra las hojas en capas. En la tapa, la pata de oso en relieve oliva-dorado. Cuatro patas negras de goma con rodilla
(IK), dos ojos negros brillantes en el canto de la cabeza con párpado, una cinta marcapáginas como cola, y las tapas abren como hocico
(ladrido) con bisagra en el lomo. Tamaño de perro mediano (~0,8 m de largo, ~0,5 m de alto).

Ejes (metros): +X = hacia donde mira (cabeza = canto corto con los ojos), +Y = lomo (lado lejano a la cámara), +Z = arriba; suelo en z = 0.
Todo se controla con un dict `pose` (ver POSE0). Dos usos:
  python mascota_3d.py hoja  salida.png [px]      → hoja de contacto de poses base (prueba de forma)
  from mascota_3d import Mascota; m = Mascota(px=640); m.render(pose, "salida.png")      (secuencias RGBA con recorte, Cycles + OIDN)
Hay que correrlo con el entorno `.venv_bpy` (Python 3.13 + bpy 5.3).
"""
import math
import sys
import time
from pathlib import Path

import numpy as np

import bpy
import mathutils as mu

# ------------------------------------------------------------------ medidas (metros)
HX, HY = 0.40, 0.29            # medio largo (x) y medio ancho (y) de las tapas
T_BORDE, T_CENTRO = 0.080, 0.205   # medio grosor del bloque de hojas en el borde y en el centro (el centro abulta)
P_ABOMBE = 0.75                # forma de la joroba (menor = más redonda y ancha)
TAPA = 0.020                   # grosor de tapa
SOBRE = 0.022                  # cuánto sobresale la tapa del bloque
LEG1, LEG2 = 0.128, 0.128      # muslo y pantorrilla
RADIO_PATA = 0.033
ALTURA_CADERA = 0.415          # suelo → eje del libro en reposo

# ------------------------------------------------------------------ colores (sRGB 0-255, el color script de la escena los reinterpreta)
C = dict(burdeos=(122, 28, 44), burdeos_osc=(70, 16, 32), crema=(236, 214, 160), crema_osc=(176, 138, 84),
         laton=(214, 160, 52), oliva=(150, 140, 46), negro=(24, 12, 28), lomo=(96, 22, 40))


def lin(c):
    c = np.array(c, float) / 255.0
    return tuple(float(x) for x in np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)) + (1.0,)


POSE0 = dict(
    pos=(0.0, 0.0, 0.0),            # desplazamiento del libro en el suelo (x, y) y salto z (m)
    rot=(0.0, 0.0, 0.0),            # giro del cuerpo (grados) alrededor de x, y, z
    squash=(1.0, 1.0, 1.0),         # escala del cuerpo (estirar y aplastar)
    boca=0.0,                       # 0..1 apertura de tapas (ladrido)
    parpadeo=0.0,                   # 0 abiertos .. 1 cerrados
    mirada=(0.0, 0.0),              # (lado, arriba) -1..1
    fase=None,                      # fase de marcha 0..1 (None = quieto sobre los pies)
    paso=0.16, alzada=0.09,         # largo de paso y altura del pie al avanzar
    patas_local=None,               # 4 puntos (x, y, z) en el sistema del cuerpo; reemplaza la marcha (caídas, patadas, siestas)
    cola=0.0, t_cola=0.0,           # -1..1 vaivén de la cinta, y su fase 0..1
    cejas=0.0, cejas_alt=0.0,       # inclinación (+ tristes, − enojadas) y altura de las cejas
    cam=(24.0, 20.0, 3.2, 70.0),    # (elevación°, giro°, distancia, focal mm)
    luz=((255, 214, 150), (150, 160, 210), 4.5),   # (color del sol, color del cielo, energía del sol)
    ancho=1.0,                      # factor de ancho (para siluetas de pasillo)
    ojo_esc=1.0,                    # tamaño de los ojos (1 = normal, 1.3 = asustada/contenta)
)
HIP_LOCAL = [(+0.255, -0.165), (+0.255, +0.165), (-0.255, -0.165), (-0.255, +0.165)]   # (x, y): delantera cerca de la cámara/lejos, trasera cerca/lejos


# ------------------------------------------------------------------ geometría
def _espesor(x, y, extra=0.0):
    """Medio grosor del bloque en (x, y): bordes finos y joroba al centro."""
    u = np.clip(1 - (x / HX) ** 2, 0, 1)
    v = np.clip(1 - (y / HY) ** 2, 0, 1)
    return T_BORDE + (T_CENTRO - T_BORDE) * (u * v) ** P_ABOMBE + extra


def _malla(nombre, verts, caras, suave=True, angulo=40.0):
    me = bpy.data.meshes.new(nombre)
    me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in caras])
    me.update()
    if suave:
        me.shade_smooth()
        me.set_sharp_from_angle(angle=math.radians(angulo))
    ob = bpy.data.objects.new(nombre, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def _rejilla(f, nx, ny, x0, x1, y0, y1):
    xs = np.linspace(x0, x1, nx)
    ys = np.linspace(y0, y1, ny)
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    Z = f(X, Y)
    v = np.stack([X, Y, Z], -1).reshape(-1, 3)
    caras = [(i * ny + j, (i + 1) * ny + j, (i + 1) * ny + j + 1, i * ny + j + 1) for i in range(nx - 1) for j in range(ny - 1)]
    return v, caras


def bloque_hojas():
    """Cuerpo de hojas: superficie superior, inferior y cuatro cantos con ligero abombado hacia afuera (hojas en capas)."""
    nx, ny, nz = 56, 40, 14
    vt, ft = _rejilla(lambda X, Y: _espesor(X, Y), nx, ny, -HX, HX, -HY, HY)
    vb, fb = _rejilla(lambda X, Y: -_espesor(X, Y), nx, ny, -HX, HX, -HY, HY)
    fb = [tuple(reversed(f)) for f in fb]
    verts = list(vt) + list(vb)
    caras = list(ft) + [tuple(i + nx * ny for i in f) for f in fb]
    # perímetro → paredes (de arriba hacia abajo) con abombado hacia afuera
    per = [(i, 0) for i in range(nx)] + [(nx - 1, j) for j in range(1, ny)] + [(i, ny - 1) for i in range(nx - 2, -1, -1)] + [(0, j) for j in range(ny - 2, 0, -1)]
    aro = []
    for (i, j) in per:
        x, y = vt[i * ny + j][0], vt[i * ny + j][1]
        n = np.array([x / HX, y / HY]); n = n / (np.linalg.norm(n) + 1e-9)
        # normal del borde: en un lado recto es el eje; en la esquina, la diagonal
        nx_, ny_ = (1 if abs(x) > HX - 1e-6 else 0) * np.sign(x), (1 if abs(y) > HY - 1e-6 else 0) * np.sign(y)
        nv = np.array([nx_, ny_], float); nv = nv / (np.linalg.norm(nv) + 1e-9)
        t = _espesor(x, y)
        col = []
        for k in range(nz + 1):
            s = k / nz
            z = t - 2 * t * s
            bomba = 0.042 * math.sin(math.pi * s) ** 0.8      # el canto se curva hacia afuera
            col.append((x + nv[0] * bomba, y + nv[1] * bomba, z))
        aro.append(col)
    base = len(verts)
    for col in aro:
        verts.extend(col)
    P = len(per)
    for a in range(P):
        b = (a + 1) % P
        for k in range(nz):
            caras.append((base + a * (nz + 1) + k, base + b * (nz + 1) + k, base + b * (nz + 1) + k + 1, base + a * (nz + 1) + k + 1))
    ob = _malla("bloque", verts, caras, True, 55.0)
    ob.data.materials.append(M_PAGINAS)
    return ob


def tapa(arriba=True):
    """Tapa curva (cáscara con grosor) que sigue la joroba, con borde que sobresale."""
    ox, oy = HX + SOBRE, HY + SOBRE

    def zf(X, Y):
        t = _espesor(np.clip(X, -HX, HX), np.clip(Y, -HY, HY))
        return (t + 0.004) * (1 if arriba else -1)
    v, caras = _rejilla(zf, 64, 46, -ox, ox, -oy, oy)
    if not arriba:
        caras = [tuple(reversed(f)) for f in caras]
    ob = _malla("tapa_" + ("sup" if arriba else "inf"), v, caras, True, 60.0)
    ob.data.materials.append(M_CUERO)
    sol = ob.modifiers.new("grosor", "SOLIDIFY"); sol.thickness = TAPA; sol.offset = 1 if arriba else -1
    bev = ob.modifiers.new("bisel", "BEVEL"); bev.width = 0.007; bev.segments = 3; bev.limit_method = "ANGLE"
    return ob


def z_tapa(x, y, arriba=True):
    return (float(_espesor(np.clip(x, -HX, HX), np.clip(y, -HY, HY))) + 0.004 + TAPA) * (1 if arriba else -1)


def lomo():
    """Lomo redondeado en el lado +Y: tira curva con tres nervios de latón."""
    nz, nx = 22, 40
    xs = np.linspace(-HX - SOBRE, HX + SOBRE, nx)
    v, caras = [], []
    for i, x in enumerate(xs):
        t = float(_espesor(np.clip(x, -HX, HX), HY)) + 0.004 + TAPA
        for k in range(nz + 1):
            a = math.pi * (0.5 - k / nz)          # de arriba (π/2) a abajo (−π/2)
            r = t + 0.004
            v.append((x, HY + SOBRE - 0.004 + 0.045 * math.cos(a) * (1.0 - 0.15 * (x / HX) ** 2), r * math.sin(a)))
    for i in range(nx - 1):
        for k in range(nz):
            caras.append((i * (nz + 1) + k, (i + 1) * (nz + 1) + k, (i + 1) * (nz + 1) + k + 1, i * (nz + 1) + k + 1))
    ob = _malla("lomo", v, caras, True, 70.0)
    ob.data.materials.append(M_LOMO)
    return ob


def tira_en_superficie(nombre, puntos_xy, ancho, alto, arriba=True, mat=None):
    """Cinta fina que se apoya sobre la tapa siguiendo una polilínea (marco de la portada)."""
    pts = np.array(puntos_xy, float)
    d = np.gradient(pts, axis=0); d /= (np.linalg.norm(d, axis=1, keepdims=True) + 1e-9)
    nrm = np.stack([-d[:, 1], d[:, 0]], 1)
    v, caras = [], []
    for p, n in zip(pts, nrm):
        for s in (-1, 1):
            q = p + n * s * ancho / 2
            for h in (0.0, alto):
                v.append((q[0], q[1], z_tapa(q[0], q[1], arriba) + h * (1 if arriba else -1)))
    for i in range(len(pts) - 1):
        a = i * 4
        b = a + 4
        caras += [(a + 1, b + 1, b + 3, a + 3), (a + 0, a + 2, b + 2, b + 0), (a + 2, a + 3, b + 3, b + 2), (a + 0, b + 0, b + 1, a + 1)]
    ob = _malla(nombre, v, caras, True, 30.0)
    ob.data.materials.append(mat or M_LATON)
    return ob


def rect_redondeado(inset, r, n=10):
    ax, ay = HX - inset, HY - inset
    pts = []
    for (cx, cy, a0) in [(ax - r, ay - r, 0), (-ax + r, ay - r, 90), (-ax + r, -ay + r, 180), (ax - r, -ay + r, 270)]:
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    pts.append(pts[0])
    return pts


def esquinero(sx, sy, largo=0.115, arriba=True):
    """Esquinero de latón: chapa triangular plana con borde redondeado, apoyada en la esquina (ahí la tapa ya casi no tiene curva)."""
    ex, ey = sx * (HX + SOBRE), sy * (HY + SOBRE)
    n = 9
    pts = []
    # contorno: esquina, a lo largo de x, arco hacia adentro, a lo largo de y
    pts.append((ex, ey))
    for k in range(n + 1):
        pts.append((ex - sx * largo * k / n, ey))
    for k in range(1, n):
        a = k / n
        pts.append((ex - sx * largo * (1 - a) ** 1.6 * 0.82 - sx * 0.0, ey - sy * largo * (a ** 1.0) * 0.82 * (1 - a) ** 0.0))
    for k in range(n, -1, -1):
        pts.append((ex, ey - sy * largo * k / n))
    # triangulación en abanico desde la esquina sobre la tapa
    v, caras = [], []
    cen = (ex - sx * largo * 0.30, ey - sy * largo * 0.30)
    v.append((cen[0], cen[1], z_tapa(cen[0], cen[1], arriba) + 0.006 * (1 if arriba else -1)))
    for p in pts:
        v.append((p[0], p[1], z_tapa(p[0], p[1], arriba) + 0.006 * (1 if arriba else -1)))
    for i in range(1, len(pts)):
        caras.append((0, i, i + 1) if sx * sy > 0 else (0, i + 1, i))
    ob = _malla("esquinero", v, caras, True, 30.0)
    ob.data.materials.append(M_LATON)
    sol = ob.modifiers.new("g", "SOLIDIFY"); sol.thickness = 0.007; sol.offset = 1 if arriba else -1
    bev = ob.modifiers.new("b", "BEVEL"); bev.width = 0.0025; bev.segments = 2
    return ob


def elipsoide(nombre, centro, radios, rot=(0, 0, 0), mat=None, seg=24):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=seg // 2, radius=1.0, location=centro)
    ob = bpy.context.object
    ob.name = nombre
    ob.scale = radios
    ob.rotation_euler = [math.radians(a) for a in rot]
    bpy.ops.object.shade_smooth()
    if mat:
        ob.data.materials.append(mat)
    return ob


def pata_de_oso(cx=-0.01, cy=0.0, esc=1.0, giro=0.0):
    """Pata de oso en relieve sobre la tapa: almohadilla en tres lóbulos + cinco dedos redondos en arco apretado + garras curvas."""
    piezas = []
    cg, sg = math.cos(math.radians(giro)), math.sin(math.radians(giro))

    def sitio(px, py):
        return cx + (px * cg - py * sg) * esc, cy + (px * sg + py * cg) * esc

    def poner(nombre, px, py, rx, ry, rz, rot_z=0.0, alza=0.0, mat=None):
        x, y = sitio(px, py)
        return elipsoide(nombre, (x, y, z_tapa(x, y, True) + alza), (rx * esc, ry * esc, rz * esc),
                         (0, 0, math.degrees(math.radians(giro) + rot_z)), mat or M_OLIVA, 24)
    # almohadilla: lóbulo central grande + dos laterales (forma de trébol achatado)
    piezas.append(poner("alm_c", -0.040, 0.0, 0.072, 0.092, 0.030, 0.0, 0.002))
    piezas.append(poner("alm_i", -0.082, -0.060, 0.052, 0.050, 0.026, 0.0, 0.002))
    piezas.append(poner("alm_d", -0.082, +0.060, 0.052, 0.050, 0.026, 0.0, 0.002))
    # cinco dedos: arco corto, óvalos casi redondos
    for i, ang in enumerate((-50, -25, 0, 25, 50)):
        a = math.radians(ang)
        r = 0.158 if i not in (0, 4) else 0.140
        px, py = 0.028 + r * math.cos(a), r * math.sin(a) * 1.05
        piezas.append(poner("dedo%d" % i, px, py, 0.044, 0.032, 0.024, a * 0.9, 0.002))
        gx, gy = px + math.cos(a) * 0.058, py + math.sin(a) * 0.058
        x, y = sitio(gx, gy)
        piezas.append(elipsoide("garra%d" % i, (x, y, z_tapa(x, y, True) + 0.014), (0.030 * esc, 0.0085 * esc, 0.0085 * esc),
                                (0, 12, math.degrees(math.radians(giro) + a * 0.9)), M_LATON, 12))
    return piezas


# ------------------------------------------------------------------ materiales
def _mat(nombre, color, rug=0.5, metal=0.0, coat=0.0, spec=0.5, bump=0.0, escala_bump=120.0):
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = lin(color)
    b.inputs["Roughness"].default_value = rug
    b.inputs["Metallic"].default_value = metal
    for k, val in (("Coat Weight", coat), ("Specular IOR Level", spec)):
        if k in b.inputs:
            b.inputs[k].default_value = val
    if bump:
        ruido = nt.nodes.new("ShaderNodeTexNoise"); ruido.inputs["Scale"].default_value = escala_bump; ruido.inputs["Detail"].default_value = 6
        bm = nt.nodes.new("ShaderNodeBump"); bm.inputs["Strength"].default_value = bump
        nt.links.new(ruido.outputs["Fac"], bm.inputs["Height"])
        nt.links.new(bm.outputs["Normal"], b.inputs["Normal"])
    return m


def hacer_materiales():
    global M_CUERO, M_LOMO, M_LATON, M_OLIVA, M_NEGRO, M_PAGINAS, M_OJO
    M_CUERO = _mat("cuero", C["burdeos"], rug=0.42, coat=0.25, bump=0.18, escala_bump=140)
    M_LOMO = _mat("lomo", C["lomo"], rug=0.40, coat=0.3, bump=0.12, escala_bump=140)
    M_LATON = _mat("laton", C["laton"], rug=0.28, metal=1.0)
    M_OLIVA = _mat("oliva", C["oliva"], rug=0.34, metal=0.55, coat=0.2)
    M_NEGRO = _mat("goma", C["negro"], rug=0.22, coat=0.6)
    M_OJO = _mat("ojo", (10, 6, 14), rug=0.04, coat=1.0, spec=1.0)
    # hojas: bandas finas (capas de papel) a lo largo de z con variación
    m = bpy.data.materials.new("paginas"); m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.7
    coord = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(coord.outputs["Object"], sep.inputs[0])
    mul = nt.nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; mul.inputs[1].default_value = 260.0
    nt.links.new(sep.outputs["Z"], mul.inputs[0])
    ruido = nt.nodes.new("ShaderNodeTexNoise"); ruido.inputs["Scale"].default_value = 6.0
    nt.links.new(coord.outputs["Object"], ruido.inputs["Vector"])
    add = nt.nodes.new("ShaderNodeMath"); add.operation = "ADD"
    nt.links.new(mul.outputs[0], add.inputs[0]); nt.links.new(ruido.outputs["Fac"], add.inputs[1])
    sen = nt.nodes.new("ShaderNodeMath"); sen.operation = "SINE"; nt.links.new(add.outputs[0], sen.inputs[0])
    rampa = nt.nodes.new("ShaderNodeValToRGB")
    rampa.color_ramp.elements[0].color = lin(C["crema_osc"]); rampa.color_ramp.elements[1].color = lin(C["crema"])
    rampa.color_ramp.elements[0].position = 0.35; rampa.color_ramp.elements[1].position = 0.80
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    sepn = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(geo.outputs["Normal"], sepn.inputs[0])
    absz = nt.nodes.new("ShaderNodeMath"); absz.operation = "ABSOLUTE"; nt.links.new(sepn.outputs["Z"], absz.inputs[0])
    mez = nt.nodes.new("ShaderNodeMix"); mez.data_type = "FLOAT"
    nt.links.new(absz.outputs[0], mez.inputs[0]); nt.links.new(sen.outputs[0], mez.inputs[2]); mez.inputs[3].default_value = 0.78
    nt.links.new(mez.outputs[0], rampa.inputs[0]); nt.links.new(rampa.outputs["Color"], b.inputs["Base Color"])
    bm = nt.nodes.new("ShaderNodeBump"); bm.inputs["Strength"].default_value = 0.6
    nt.links.new(mez.outputs[0], bm.inputs["Height"]); nt.links.new(bm.outputs["Normal"], b.inputs["Normal"])
    M_PAGINAS = m


# ------------------------------------------------------------------ patas (IK de dos huesos)
def rodilla(cadera, pie, polo):
    cadera, pie, polo = mu.Vector(cadera), mu.Vector(pie), mu.Vector(polo)
    d = pie - cadera
    dist = min(max(d.length, 0.06), LEG1 + LEG2 - 1e-3)
    dirn = d.normalized()
    a = (LEG1 ** 2 - LEG2 ** 2 + dist ** 2) / (2 * dist)
    h = math.sqrt(max(LEG1 ** 2 - a ** 2, 0.0))
    perp = (polo - dirn * polo.dot(dirn))
    if perp.length < 1e-4:
        perp = mu.Vector((0, 0, 1)).cross(dirn)
    perp.normalize()
    return cadera + dirn * a + perp * h, cadera + dirn * dist


# ------------------------------------------------------------------ la mascota
class Mascota:
    def __init__(self, px=640, muestras=24, hebras=False, sombra=True):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        self.px = px
        sc = bpy.context.scene
        self.sc = sc
        sc.render.engine = "CYCLES"
        cy = sc.cycles
        cy.device = "CPU"; cy.samples = muestras; cy.use_denoising = True; cy.denoiser = "OPENIMAGEDENOISE"
        cy.max_bounces = 5; cy.diffuse_bounces = 3; cy.glossy_bounces = 4; cy.transmission_bounces = 2
        cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.02
        sc.render.threads_mode = "FIXED"; sc.render.threads = 4
        sc.render.resolution_x = sc.render.resolution_y = px
        sc.render.resolution_percentage = 100
        sc.render.film_transparent = True
        sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGBA"; sc.render.image_settings.color_depth = "8"
        sc.view_settings.view_transform = "Standard"
        hacer_materiales()
        # --- cuerpo (raíz → tapas, bloque, lomo, adornos)
        self.raiz = bpy.data.objects.new("raiz", None); sc.collection.objects.link(self.raiz)
        self.cuerpo = bpy.data.objects.new("cuerpo", None); sc.collection.objects.link(self.cuerpo); self.cuerpo.parent = self.raiz
        self.bloque = bloque_hojas()
        self.lomo = lomo()
        self.tapa_inf = tapa(False)
        # la tapa superior y todo lo que lleva encima cuelgan de la bisagra (en el lomo, +Y, arriba)
        self.bisagra = bpy.data.objects.new("bisagra", None); sc.collection.objects.link(self.bisagra)
        self.bisagra.parent = self.cuerpo
        self.bisagra.location = (0.0, HY + SOBRE - 0.004, float(_espesor(0, HY)) + 0.004 + TAPA * 0.6)
        self.tapa_sup = tapa(True)
        adornos = [self.tapa_sup]
        adornos.append(tira_en_superficie("marco_ext", rect_redondeado(0.034, 0.030), 0.011, 0.004, True))
        adornos.append(tira_en_superficie("marco_int", rect_redondeado(0.062, 0.020), 0.006, 0.003, True))
        for sx in (-1, 1):
            for sy in (-1, 1):
                adornos.append(esquinero(sx, sy, 0.12, True))
        adornos += pata_de_oso(cx=-0.03, cy=-0.01, esc=1.12, giro=-6)
        for ob in adornos:
            ob.parent = self.bisagra
            ob.matrix_parent_inverse = self.bisagra.matrix_world.inverted()
        for ob in (self.bloque, self.lomo, self.tapa_inf):
            ob.parent = self.cuerpo
        for sx in (-1, 1):
            for sy in (-1, 1):
                e = esquinero(sx, sy, 0.12, False); e.parent = self.cuerpo
        # --- ojos con párpado y cejas en el canto de la cabeza (+x)
        self.ojos, self.parpados, self.cejas = [], [], []
        for sy in (-1, 1):
            cx = HX + 0.036
            ojo = elipsoide("ojo", (cx, sy * 0.125, 0.012), (0.040, 0.046, 0.054), mat=M_OJO, seg=40)
            ojo.parent = self.cuerpo
            lid = elipsoide("parpado", (cx - 0.004, sy * 0.125, 0.012), (0.043, 0.049, 0.057), mat=M_CUERO, seg=28)
            lid.parent = self.cuerpo
            ceja = elipsoide("ceja", (cx - 0.002, sy * 0.125, 0.085), (0.020, 0.044, 0.010), mat=M_NEGRO, seg=14)
            ceja.parent = self.cuerpo
            self.ojos.append(ojo); self.parpados.append(lid); self.cejas.append(ceja)
        # --- cinta marcapáginas (cola): cadena de 8 tramos que cuelga del canto de atrás (-x)
        self.cola = []
        for i in range(8):
            t = elipsoide("cinta%d" % i, (-HX - 0.03 - 0.03 * i, 0, -0.02 - 0.01 * i), (0.040, 0.024, 0.007), mat=M_OLIVA if i % 2 == 0 else M_LATON, seg=14)
            t.parent = self.cuerpo
            self.cola.append(t)
        # --- patas: curva con bisel (tubo negro) + zapato
        self.patas = []
        for k in range(4):
            cu = bpy.data.curves.new("pata%d" % k, "CURVE")
            cu.dimensions = "3D"; cu.bevel_depth = RADIO_PATA; cu.bevel_resolution = 5; cu.use_fill_caps = True; cu.resolution_u = 10
            sp = cu.splines.new("BEZIER"); sp.bezier_points.add(2)
            for p in sp.bezier_points:
                p.handle_left_type = p.handle_right_type = "AUTO"
            ob = bpy.data.objects.new("pata%d" % k, cu); cu.materials.append(M_NEGRO); sc.collection.objects.link(ob)
            zap = elipsoide("zapato%d" % k, (0, 0, 0), (0.062, 0.043, 0.032), mat=M_NEGRO, seg=24)
            self.patas.append((ob, zap))
        # --- suelo que solo recibe sombra
        bpy.ops.mesh.primitive_plane_add(size=14, location=(0, 0, 0))
        suelo = bpy.context.object
        suelo.is_shadow_catcher = True
        suelo.hide_render = not sombra            # en las secuencias del gag/cameos la sombra la pone el compositor (queda en el suelo real aunque el cuerpo vuele)
        # --- cámara y luces
        self.cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(self.cam); sc.camera = self.cam
        self.cam.data.sensor_width = 36
        self.sol = bpy.data.objects.new("sol", bpy.data.lights.new("sol", "SUN")); sc.collection.objects.link(self.sol)
        self.sol.data.angle = math.radians(6)
        self.rim = bpy.data.objects.new("rim", bpy.data.lights.new("rim", "AREA")); sc.collection.objects.link(self.rim)
        self.rim.data.size = 2.0
        self.mundo = bpy.data.worlds.new("mundo"); self.mundo.use_nodes = True; sc.world = self.mundo
        self.t_render = []

    # -------------------------------------------------------------- poner una pose
    def poner(self, pose):
        P = dict(POSE0); P.update(pose)
        sc = self.sc
        px_, py_, pz_ = P["pos"]
        rx, ry, rz = [math.radians(a) for a in P["rot"]]
        sx, sy, sz = P["squash"]
        self.cuerpo.scale = (sx, sy * P["ancho"], sz)
        base_z = ALTURA_CADERA + pz_
        if P["fase"] is not None:
            base_z += 0.012 * abs(math.sin(2 * math.pi * P["fase"] * 2))
        self.raiz.location = (px_, py_, base_z)
        self.raiz.rotation_euler = (rx, ry, rz)
        # boca: la tapa gira alrededor de la bisagra (eje x) hacia arriba/afuera
        self.bisagra.rotation_euler = (math.radians(-62 * P["boca"]), 0, 0)
        # ojos, párpados y cejas
        mx, mz = P["mirada"]
        for ojo, lid, ceja, sy_ in zip(self.ojos, self.parpados, self.cejas, (-1, 1)):
            ojo.location = (HX + 0.036, sy_ * 0.125 + 0.007 * mx, 0.012 + 0.010 * mz)
            cierre = P["parpadeo"]
            oe = P["ojo_esc"]
            ojo.scale = ((0.040 + 0.006 * cierre) * oe, (0.046 + 0.010 * cierre) * oe, 0.054 * oe * (1 - 0.86 * cierre))
            lid.hide_render = True
            ang = P["cejas"] * 24 * (1 if sy_ > 0 else -1)          # + = tristes (inclinadas hacia adentro-arriba), − = enojadas
            ceja.location = (HX + 0.036, sy_ * 0.125, 0.085 + 0.020 * max(P["cejas_alt"], -0.5))
            ceja.rotation_euler = (math.radians(ang), 0, 0)
        # cinta (cola): cadena que cuelga y ondea
        w = P["cola"]
        for i, t in enumerate(self.cola):
            ond = math.sin(P["t_cola"] * 2 * math.pi - 0.7 * i) * (0.25 + 0.75 * abs(w))
            t.location = (-HX - 0.03 - 0.034 * i * (1 - 0.06 * i), 0.032 * i * ond * (0.4 + 0.6 * abs(w)) + 0.10 * w * (i / 7.0) ** 2,
                          -0.02 - 0.030 * i * (1 - 0.35 * abs(w)) + 0.0)
            t.rotation_euler = (0, math.radians(30 + 4 * i), 0.4 * ond)
        # patas
        sc.frame_set(1)
        bpy.context.view_layer.update()
        M = self.cuerpo.matrix_world
        for k, (ob, zap) in enumerate(self.patas):
            hx, hy = HIP_LOCAL[k]
            cadera = M @ mu.Vector((hx, hy, -(float(_espesor(hx, hy)) + 0.004 + TAPA) + 0.012))
            if P["patas_local"] is not None:
                pie = M @ mu.Vector(P["patas_local"][k])
            elif P["fase"] is not None:
                fase = (P["fase"] + (0.0 if k in (0, 3) else 0.5)) % 1.0
                if fase < 0.55:
                    ex = P["paso"] / 2 - P["paso"] * fase / 0.55; lz = 0.0
                else:
                    v = (fase - 0.55) / 0.45
                    ex = -P["paso"] / 2 + P["paso"] * v; lz = P["alzada"] * math.sin(math.pi * v)
                cr, sr = math.cos(rz), math.sin(rz)
                wx = px_ + (hx + ex) * cr - hy * sr
                wy = py_ + (hx + ex) * sr + hy * cr
                pie = mu.Vector((wx, wy, 0.030 + lz))
            else:
                cr, sr = math.cos(rz), math.sin(rz)
                pie = mu.Vector((px_ + hx * cr - hy * sr, py_ + hx * sr + hy * cr, 0.030))
            polo = mu.Vector((1, 0, 0)) if k < 2 else mu.Vector((-1, 0, 0))
            polo = M.to_3x3() @ polo
            rod, pie2 = rodilla(cadera, pie, polo)
            bp = ob.data.splines[0].bezier_points
            for p, c in zip(bp, (cadera, rod, pie2)):
                p.co = c
            for p in bp:
                p.handle_left_type = p.handle_right_type = "AUTO"
            zap.location = pie2 + mu.Vector((0.016, 0, -0.002))
            zap.rotation_euler = (0, 0, rz)
        # luz y mundo
        sol_c, cielo_c, e = P["luz"]
        self.sol.data.color = lin(sol_c)[:3]; self.sol.data.energy = e
        self.sol.rotation_euler = (math.radians(52), math.radians(8), math.radians(-35))
        self.rim.data.color = lin(cielo_c)[:3]; self.rim.data.energy = 120
        self.rim.location = (1.4, 1.8, 1.3); self.rim.rotation_euler = (math.radians(55), 0, math.radians(150))
        bg = self.mundo.node_tree.nodes["Background"]
        bg.inputs[0].default_value = lin(cielo_c); bg.inputs[1].default_value = 0.55
        # cámara
        el, az, dist, f = P["cam"]
        el, az = math.radians(el), math.radians(az)
        tgt = mu.Vector((px_, py_, 0.30 + pz_ * 0.5))
        pos = tgt + mu.Vector((dist * math.sin(az) * math.cos(el) * 0 + dist * math.cos(el) * math.sin(az), -dist * math.cos(el) * math.cos(az), dist * math.sin(el)))
        self.cam.location = pos
        d = tgt - pos
        self.cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        self.cam.data.lens = f

    def render(self, pose, ruta, recortar=True):
        self.poner(pose)
        self.sc.render.filepath = str(ruta)
        t = time.time()
        bpy.ops.render.render(write_still=True)
        self.t_render.append(time.time() - t)
        return self.t_render[-1]


    def ancla(self, pose):
        """Pixel (x, y desde arriba) donde cae el punto del suelo bajo el libro, para colocar el sprite en el cuadro."""
        from bpy_extras.object_utils import world_to_camera_view
        P = dict(POSE0); P.update(pose)
        bpy.context.view_layer.update()
        v = world_to_camera_view(self.sc, self.cam, mu.Vector((P["pos"][0], P["pos"][1], 0.0)))
        return float(v.x * self.px), float((1.0 - v.y) * self.px)


def render_serie(m, poses, carpeta, prefijo, log=True):
    """Renderiza una lista de poses a PNG RGBA (reanudable) y devuelve [{png, ax, ay}] con el punto de apoyo en píxeles."""
    carpeta = Path(carpeta); carpeta.mkdir(parents=True, exist_ok=True)
    out = []
    t0 = time.time()
    for i, pose in enumerate(poses):
        f = carpeta / ("%s_%04d.png" % (prefijo, i))
        if pose.get("vis", True) is False:
            out.append(dict(png=None, ax=0.0, ay=0.0)); continue
        if not f.exists():
            m.render(pose, f)
        else:
            m.poner(pose)
        ax, ay = m.ancla(pose)
        out.append(dict(png=f.name, ax=round(ax, 2), ay=round(ay, 2)))
        if log and i % 25 == 0:
            print("%s %d/%d  %.0fs" % (prefijo, i, len(poses), time.time() - t0), flush=True)
    return out


# ------------------------------------------------------------------ hoja de contacto de poses base
POSES_BASE = {
    "reposo_3_4": dict(cam=(22, 38, 3.3, 70)),
    "perfil": dict(cam=(10, 0, 3.4, 70)),
    "arriba": dict(cam=(62, 15, 3.4, 70)),
    "andar_a": dict(fase=0.12, pos=(0.0, 0, 0), cam=(14, 12, 3.4, 70), cola=0.7),
    "andar_b": dict(fase=0.62, cam=(14, 12, 3.4, 70), cola=-0.7),
    "ladrido": dict(boca=1.0, squash=(1.05, 1.0, 0.95), cam=(16, 28, 3.3, 70)),
    "parpadeo": dict(parpadeo=1.0, cam=(14, 62, 2.8, 70), mirada=(0.5, 0.3), cejas=-0.6),
    "salto": dict(pos=(0, 0, 0.30), squash=(0.92, 0.92, 1.18), patas_local=[(0.22, -0.2, -0.28), (0.24, 0.15, -0.30), (-0.20, -0.18, -0.22), (-0.22, 0.2, -0.24)], cam=(12, 20, 3.8, 70)),
    "cayendo": dict(rot=(180, 0, 12), pos=(0, 0, 0.08), patas_local=[(0.34, -0.25, -0.30), (0.28, 0.28, -0.34), (-0.30, -0.22, -0.28), (-0.34, 0.26, -0.33)], cam=(18, 20, 3.6, 70)),
}


def hoja(ruta, px=360):
    import cv2
    m = Mascota(px=px, muestras=16)
    imgs = []
    for nombre, pose in POSES_BASE.items():
        tmp = Path(ruta).with_suffix(".%s.png" % nombre)
        dt = m.render(pose, tmp)
        im = cv2.imread(str(tmp), cv2.IMREAD_UNCHANGED)
        fondo = np.zeros_like(im[..., :3]); fondo[:] = (150, 190, 130)             # verde de prueba (BGR)
        a = im[..., 3:4].astype(np.float32) / 255
        comp = (im[..., :3] * a + fondo * (1 - a)).astype(np.uint8)
        cv2.putText(comp, "%s  %.1fs" % (nombre, dt), (8, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (30, 30, 30), 1, cv2.LINE_AA)
        imgs.append(comp)
        tmp.unlink()
    filas = [np.hstack(imgs[i:i + 3]) for i in range(0, len(imgs), 3)]
    cv2.imwrite(str(ruta), np.vstack(filas))
    print("hoja:", ruta, "tiempo medio %.1fs/cuadro" % np.mean(m.t_render))


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "hoja":
        hoja(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 360)
