#!/usr/bin/env python3
"""Mascota 3D del canal (v3) — el LIBRO GORDO del boceto del autor (assets/ref/mascota-boceto.png), con Blender (bpy) y Cycles.

«Gordo» NO es más grande ni un bloque: el libro conserva su largo y su ancho, pero las hojas lo hinchan por dentro. El bloque de hojas abulta como una panza
(grueso al centro, fino en las esquinas) y se desborda hacia afuera ENTRE las tapas, y las tapas se arquean sobre esa panza intentando contenerla, con el borde
levantado como un labio y un leve alabeo, como en el boceto. El torso engorda; el animal no crece.

Realismo: las tapas llevan la COLOR de las fotos del libro real del autor (portada con la mano «3» y los esquineros de latón, contraportada) enderezadas por
`pintura/libro_fotos.py` (assets/mascota3d/tex/); el cuero, el latón y las hojas tienen relieve y brillo propios en el sombreador. Ojos negros brillantes con
reflejo y cuatro patas negras gruesas, como el boceto.

Ejes (metros): +X = hacia donde mira (cabeza = canto corto con los ojos), −Y = lomo (con yaw 180° se ve el canto de hojas del lado cercano, como en el boceto),
+Z = arriba; suelo en z = 0. La mano de seis dedos tiene los dedos hacia −X.
Todo se controla con un dict `pose` (ver POSE0). Usos:
  python mascota_3d.py hoja     salida.png [px]      → hoja de contacto de poses base
  python mascota_3d.py comparar salida.png [px]      → la mascota con la cámara del boceto, al lado del boceto
  from mascota_3d import Mascota; m = Mascota(px=640); m.render(pose, "salida.png")      (PNG RGBA, Cycles + OIDN)
Entorno: `.venv_bpy` (Python 3.13 + bpy 5.3).
"""
import math
import sys
import time
from pathlib import Path

import numpy as np

import bpy
import mathutils as mu

AQUI = Path(__file__).resolve().parent
TEX = AQUI.parent.parent / "assets" / "mascota3d" / "tex"
BOCETO = AQUI.parents[2] / "assets" / "ref" / "mascota-boceto.png"

# ------------------------------------------------------------------ medidas (metros)
HX, HY = 0.40, 0.29            # medio largo (x) y medio ancho (y) de las tapas: el libro NO crece
# v3 «libro gordo» (foto del autor): bloque LLENO de hojas con tapas que el bloque curva hacia afuera y que se acercan en los bordes. Tamaño de libro normal:
# la huella (HX, HY) no cambia. Medido en la foto: el canto largo es casi tan alto como el centro y el lente fuerte va A LO LARGO (las puntas quedan al
# 45–60 % del grosor central); a lo ancho (corte de cabeza) las tapas solo se pellizcan al ≈ 75 % y los bordes de las tapas se curvan hacia la otra tapa.
T_C = 0.130                    # medio grosor del bloque en el centro
FB = 0.80                      # grosor en el medio del canto y del lomo / grosor central (a lo ancho)
GB = 0.60                      # grosor en el medio de la cabeza y la cola / grosor central (a lo largo)
RIZO = 0.012                   # cuánto se curva hacia la otra tapa el vuelo de la tapa en su borde
BOM = 0.008                    # cuánto abomba el canto de hojas entre los bordes de las tapas (cara lisa, ligeramente convexa)
BOM_LOMO = 0.016               # lomo redondeado
TAPA = 0.015                   # grosor de tapa (fina, como la foto: el bloque de hojas es lo que domina)
SOBRE = 0.016                  # cuánto sobresale la tapa del bloque (en la foto, unos mm)
LABIO = 0.002                  # el borde de la tapa NO se levanta: sigue el arco y se curva hacia la otra tapa
ONDA = 0.0                     # sin alabeo
GAP = 0.002
LINEAS_CANTO = 44              # hojas visibles en el canto (líneas finas paralelas que siguen el arco)
AW = 0.0                       # sin flexión en S (las tapas son arcos convexos lisos)
RC = 0.045                     # radio de las esquinas
LEG1, LEG2 = 0.250, 0.250      # muslo y pantorrilla: alcance 0,50 m, siempre mayor que la distancia cadera-pie
DOBLEZ = 0.0                    # 0 = tubos rectos como en el boceto (telescopan al recoger la pata); 1 = rodilla doblada de verdad
RADIO_PATA = 0.056             # patas gruesas, de punta redonda (boceto)
ALTURA_CADERA = 0.430          # suelo → eje del libro en reposo (coincide con mascota_mapa.ALT_CADERA)
SPLAY = (1.10, 1.16)               # las patas se abren un poco hacia afuera (boceto)
HIP_LOCAL = [(+0.255, -0.165), (+0.255, +0.165), (-0.255, -0.165), (-0.255, +0.165)]   # (x, y)

POSE0 = dict(
    pos=(0.0, 0.0, 0.0),            # desplazamiento del libro en el suelo (x, y) y salto z (m)
    rot=(0.0, 0.0, 0.0),            # giro del cuerpo (grados) alrededor de x, y, z
    squash=(1.0, 1.0, 1.0),         # escala del cuerpo (estirar y aplastar)
    respira=0.0,                    # 0..1 ciclo de respiración: la panza sube y baja
    boca=0.0,                       # 0..1 apertura de la tapa (ladrido), con bisagra en el lomo
    parpadeo=0.0,                   # 0 abiertos .. 1 cerrados
    mirada=(0.0, 0.0),              # (lado, arriba) -1..1
    fase=None,                      # fase de marcha 0..1 (None = quieto sobre los pies)
    paso=0.16, alzada=0.09,         # largo de paso y altura del pie al avanzar
    patas_local=None,               # 4 puntos (x, y, z) en el sistema del cuerpo; reemplaza la marcha (caídas, patadas, siestas)
    cola=0.0, t_cola=0.0,           # -1..1 vaivén de la cinta marcapáginas, y su fase 0..1
    cejas=0.0, cejas_alt=0.0,       # inclinación (+ tristes, − enojadas) y altura de las cejas
    cam=(24.0, 20.0, 3.2, 70.0),    # (elevación°, giro°, distancia, focal mm)
    luz=((255, 214, 150), (150, 160, 210), 4.5),   # (color del sol, color del cielo, energía del sol)
    ancho=1.0,                      # factor de ancho (para siluetas de pasillo)
    tgt=None, shift=(0.0, 0.0),     # punto al que mira la cámara (None = el libro) y desplazamiento del lente (fracción del ancho): para encuadrar sprites
    ojo_esc=1.0,                    # tamaño de los ojos (1 = normal, 1.3 = asustada/contenta)
)

C = dict(burdeos=(122, 28, 44), burdeos_osc=(70, 16, 32), crema=(196, 192, 184), laton=(214, 160, 52), oliva=(150, 140, 46),
         negro=(9, 7, 11), lomo=(66, 52, 50), guarda=(176, 168, 118))


def lin(c):
    c = np.array(c, float) / 255.0
    return tuple(float(x) for x in np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)) + (1.0,)


# ------------------------------------------------------------------ geometría
def _espesor(x, y):
    """Medio grosor del bloque de hojas en (x, y): cúpula con dos arcos independientes, T_C · f(y) · g(x), con f = 1 − (1 − FB)(y/HY)² y g = 1 − (1 − GB)(x/HX)².
    Se evalúa también fuera del bloque (vuelo de la tapa): ahí sigue bajando y el borde de la tapa se curva hacia la otra tapa, como en la foto."""
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    return T_C * (1.0 - (1.0 - FB) * (y / HY) ** 2) * (1.0 - (1.0 - GB) * (x / HX) ** 2)


def _flex(x, y):
    """Sin torsión en S (ronda 3): devuelve 0 con la forma de x e y; se conserva porque ojos, cejas, bisagra y caderas lo usan como desplazamiento."""
    return np.zeros(np.broadcast(np.asarray(x, float), np.asarray(y, float)).shape) * AW


def _alabeo(x, y, signo):
    """Sin alabeo (ronda 3)."""
    return np.zeros(np.broadcast(np.asarray(x, float), np.asarray(y, float)).shape) * ONDA * signo


def _z_tapa(X, Y, arriba=True):
    """Altura de la cara interior de la tapa: el mismo lente que el bloque (+ GAP), sin clip: fuera del bloque el arco sigue y el borde baja."""
    sobre = np.clip(np.abs(X) - HX, 0, None) + np.clip(np.abs(Y) - HY, 0, None)
    t = np.clip(sobre / SOBRE, 0, 1.4)
    labio = LABIO * np.sin(np.clip(t, 0, 1) * math.pi * 0.5) - RIZO * np.clip(t, 0, 1) ** 2
    z = _espesor(X, Y) + GAP + labio
    return z * (1.0 if arriba else -1.0)


def _malla(nombre, verts, caras, uvs=None, suave=True, angulo=40.0):
    me = bpy.data.meshes.new(nombre)
    me.from_pydata([tuple(float(c) for c in v) for v in verts], [], [tuple(int(i) for i in f) for f in caras])
    me.update()
    if uvs is not None:
        uv = me.uv_layers.new(name="UV")
        for lp in me.loops:
            uv.data[lp.index].uv = (float(uvs[lp.vertex_index][0]), float(uvs[lp.vertex_index][1]))
    if suave:
        me.shade_smooth()
        me.set_sharp_from_angle(angle=math.radians(angulo))
    ob = bpy.data.objects.new(nombre, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def _caras_rejilla(nu, nv):
    return [(i * nv + j, (i + 1) * nv + j, (i + 1) * nv + j + 1, i * nv + j + 1) for i in range(nu - 1) for j in range(nv - 1)]


def _redondea_esquinas(X, Y, a, b, r):
    """Redondea las cuatro esquinas de una rejilla rectangular (semiejes a, b) con arcos de radio r.
    Cada esquina es un cuadrado r×r que se lleva a un cuarto de disco con el mapeo cuadrado→disco (x' = x·√(1 − y²/2r²), y' = y·√(1 − x²/2r²)):
    es biyectivo (ningún vértice cae sobre otro, no hay caras degeneradas que el Solidify convierta en pliegues) y el borde queda sobre el arco."""
    cx, cy = a - r, b - r
    ax = np.clip(np.abs(X) - cx, 0.0, r)
    ay = np.clip(np.abs(Y) - cy, 0.0, r)
    xp = ax * np.sqrt(np.clip(1.0 - ay ** 2 / (2 * r * r), 0.0, 1.0))
    yp = ay * np.sqrt(np.clip(1.0 - ax ** 2 / (2 * r * r), 0.0, 1.0))
    Xn = np.where(np.abs(X) > cx, np.sign(X) * (cx + xp), X)
    Yn = np.where(np.abs(Y) > cy, np.sign(Y) * (cy + yp), Y)
    return Xn, Yn


def tapa(arriba=True, nu=110, nv=80):
    """Tapa arqueada (cáscara con grosor) con UV de la foto: portada arriba (lomo −y, dedos −x), contraportada abajo."""
    A, B = HX + SOBRE, HY + SOBRE
    us, vs = np.linspace(-1, 1, nu), np.linspace(-1, 1, nv)
    U, W = np.meshgrid(us, vs, indexing="ij")
    X, Y = _redondea_esquinas(U * A, W * B, A, B, RC)
    Z = _z_tapa(X, Y, arriba)
    V = np.stack([X, Y, Z], -1).reshape(-1, 3)
    v_ph = (X + A) / (2 * A)                                  # 0 = dedos / arriba del libro (−x), 1 = abajo (+x)
    if arriba:
        UVs = np.stack([(Y + B) / (2 * B), 1 - v_ph], -1)
    else:
        UVs = np.stack([1 - (Y + B) / (2 * B), 1 - v_ph], -1)  # la contraportada se ve desde abajo: lomo a la derecha de la foto
    UVs = UVs.reshape(-1, 2)
    F = _caras_rejilla(nu, nv)
    if not arriba:
        F = [tuple(reversed(f)) for f in F]
    ob = _malla("tapa_" + ("sup" if arriba else "inf"), V, F, UVs, True, 70.0)
    sol = ob.modifiers.new("grosor", "SOLIDIFY")
    sol.thickness = TAPA
    sol.offset = 1
    sol.material_offset = 1
    sol.material_offset_rim = 2
    bev = ob.modifiers.new("bisel", "BEVEL")
    bev.width = 0.006
    bev.segments = 4
    bev.limit_method = "ANGLE"
    bev.angle_limit = math.radians(70.0)             # solo el borde real de la tapa (~90°); evita pliegues retorcidos donde empieza el arco de la esquina
    return ob


def _lazo(a, b, r, paso=0.011, n_arc=12):
    """Perímetro de un rectángulo redondeado: lista de (x, y, nx, ny), sin repetir el primer punto."""
    P = []

    def recta(x0, y0, x1, y1, nx, ny):
        n = max(2, int(math.hypot(x1 - x0, y1 - y0) / paso))
        for i in range(n):
            t = i / n
            P.append((x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, nx, ny))

    def arco(cx, cy, a0, a1):
        for i in range(n_arc):
            t = a0 + (a1 - a0) * i / n_arc
            P.append((cx + r * math.cos(t), cy + r * math.sin(t), math.cos(t), math.sin(t)))
    recta(-a + r, -b, a - r, -b, 0, -1)
    arco(a - r, -b + r, -math.pi / 2, 0)
    recta(a, -b + r, a, b - r, 1, 0)
    arco(a - r, b - r, 0, math.pi / 2)
    recta(a - r, b, -a + r, b, 0, 1)
    arco(-a + r, b - r, math.pi / 2, math.pi)
    recta(-a, b - r, -a, -b + r, -1, 0)
    arco(-a + r, -b + r, math.pi, 1.5 * math.pi)
    return np.array(P)


def _pared(pts, bom_i, nv=34, nombre="pared", expo=0.7):
    """Pared de la panza: del borde de la tapa de arriba al de abajo, abultando hacia afuera. UV: u = recorrido del perímetro, v = altura."""
    n = len(pts)
    s = np.linspace(0, 1, nv)
    x, y, nx, ny = pts[:, 0:1], pts[:, 1:2], pts[:, 2:3], pts[:, 3:4]
    zt = _espesor(np.clip(x, -HX, HX), np.clip(y, -HY, HY))
    bs = bom_i[:, None] * np.sin(np.pi * s[None, :]) ** expo
    X = x + nx * bs
    Y = y + ny * bs
    Z = zt * (1 - 2 * s[None, :]) + _flex(x, y)
    V = np.stack([X, Y, Z], -1).reshape(-1, 3)
    d = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(pts[:, 0]), np.diff(pts[:, 1])))])
    UV = np.stack([np.broadcast_to((d / 1.0)[:, None], (n, nv)), np.broadcast_to(1 - s[None, :], (n, nv))], -1).reshape(-1, 2)
    F = [(i * nv + j, (i + 1) * nv + j, (i + 1) * nv + j + 1, i * nv + j + 1) for i in range(n - 1) for j in range(nv - 1)]
    return _malla(nombre, V, F, UV, True, 70.0)


def panza():
    """Devuelve (paginas, lomos, cara_superior): el bloque LLENO de hojas. El canto es UNA cara lisa y ligeramente convexa que va del borde de la tapa de arriba
    al de abajo siguiendo el lente (sin hojas sueltas ni desborde); el lomo es una pared redondeada; la cara superior se ve al abrir la tapa."""
    pts = _lazo(HX, HY, RC)
    pts = np.vstack([pts, pts[:1]])                               # el lazo se cierra: se repite el primer punto
    en_lomo = pts[:, 3] < -0.45
    bom_i = np.where(en_lomo, BOM_LOMO, BOM)
    i0 = int(np.argmax(~en_lomo))
    i1 = len(en_lomo) - int(np.argmax(~en_lomo[::-1]))
    lomo = _pared(pts[: i0 + 1], bom_i[: i0 + 1], 34, "lomo_a", 0.8)
    paginas = _pared(pts[i0: i1 + 1], bom_i[i0: i1 + 1], 56, "paginas", 0.8)
    lomo_b = _pared(pts[i1 - 1:], bom_i[i1 - 1:], 34, "lomo_b", 0.8)
    nu, nv = 70, 50
    us, vs = np.linspace(-1, 1, nu), np.linspace(-1, 1, nv)
    U, W = np.meshgrid(us, vs, indexing="ij")
    X, Y = _redondea_esquinas(U * HX, W * HY, HX, HY, RC)
    Z = _espesor(X, Y) - 0.003
    V = np.stack([X, Y, Z], -1).reshape(-1, 3)
    UV = np.stack([(Y + HY) / (2 * HY), 1 - (X + HX) / (2 * HX)], -1).reshape(-1, 2)
    sup = _malla("hojas_arriba", V, _caras_rejilla(nu, nv), UV, True, 70.0)
    return paginas, [lomo, lomo_b], sup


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


# ------------------------------------------------------------------ materiales
def _img(nombre, ruta, color=True):
    if nombre in bpy.data.images:
        return bpy.data.images[nombre]
    im = bpy.data.images.load(str(ruta))
    im.name = nombre
    im.colorspace_settings.name = "sRGB" if color else "Non-Color"
    return im


def _nodo(nt, tipo, **kw):
    n = nt.nodes.new(tipo)
    for k, v in kw.items():
        setattr(n, k, v)
    return n


def _bsdf(nt):
    return nt.nodes["Principled BSDF"]


def _poner(b, clave, valor):
    if clave in b.inputs:
        b.inputs[clave].default_value = valor


def _mat_simple(nombre, color, rug=0.5, metal=0.0, coat=0.0, spec=0.5):
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    b = _bsdf(m.node_tree)
    b.inputs["Base Color"].default_value = lin(color)
    b.inputs["Roughness"].default_value = rug
    b.inputs["Metallic"].default_value = metal
    _poner(b, "Coat Weight", coat)
    _poner(b, "Specular IOR Level", spec)
    return m


def _mat_tapa(nombre, color_img, alto_img, metal_img=None, rug_cuero=0.62):
    """Cuero con la foto como color; si hay máscara de latón, esas zonas son metálicas y brillantes."""
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    nt = m.node_tree
    b = _bsdf(nt)
    uv = _nodo(nt, "ShaderNodeTexCoord")
    tc = _nodo(nt, "ShaderNodeTexImage", image=color_img, interpolation="Cubic", extension="EXTEND")
    nt.links.new(uv.outputs["UV"], tc.inputs["Vector"])
    nt.links.new(tc.outputs["Color"], b.inputs["Base Color"])
    ta = _nodo(nt, "ShaderNodeTexImage", image=alto_img, interpolation="Cubic", extension="EXTEND")
    nt.links.new(uv.outputs["UV"], ta.inputs["Vector"])
    gr = _nodo(nt, "ShaderNodeTexNoise")
    gr.inputs["Scale"].default_value = 650.0
    gr.inputs["Detail"].default_value = 8.0
    gr.inputs["Roughness"].default_value = 0.65
    nt.links.new(uv.outputs["UV"], gr.inputs["Vector"])
    b1 = _nodo(nt, "ShaderNodeBump")
    b1.inputs["Strength"].default_value = 0.55
    b1.inputs["Distance"].default_value = 0.004
    nt.links.new(ta.outputs["Color"], b1.inputs["Height"])
    b2 = _nodo(nt, "ShaderNodeBump")
    b2.inputs["Strength"].default_value = 0.20
    b2.inputs["Distance"].default_value = 0.0015
    nt.links.new(gr.outputs["Fac"], b2.inputs["Height"])
    nt.links.new(b1.outputs["Normal"], b2.inputs["Normal"])
    nt.links.new(b2.outputs["Normal"], b.inputs["Normal"])
    if metal_img is not None:
        tm = _nodo(nt, "ShaderNodeTexImage", image=metal_img, interpolation="Linear", extension="EXTEND")
        nt.links.new(uv.outputs["UV"], tm.inputs["Vector"])
        # metálico 0.88 en el latón; rugosidad del cuero (0,52) en el resto y 0,34 en el latón (bruñido, con grano)
        met = _nodo(nt, "ShaderNodeMath", operation="MULTIPLY")
        met.inputs[1].default_value = 0.14
        nt.links.new(tm.outputs["Color"], met.inputs[0])
        nt.links.new(met.outputs[0], b.inputs["Metallic"])
        rg = _nodo(nt, "ShaderNodeMapRange")
        rg.inputs["To Min"].default_value = rug_cuero
        rg.inputs["To Max"].default_value = 0.46
        nt.links.new(tm.outputs["Color"], rg.inputs["Value"])
        nt.links.new(rg.outputs["Result"], b.inputs["Roughness"])
    else:
        b.inputs["Roughness"].default_value = rug_cuero
    _poner(b, "Coat Weight", 0.03)
    _poner(b, "Coat Roughness", 0.50)
    _poner(b, "Specular IOR Level", 0.22)
    return m


def _mat_paginas(perfil, lineas=LINEAS_CANTO):
    """Canto de hojas (ronda 3, foto del autor): papel crema-gris liso con LÍNEAS FINAS PARALELAS, una por hoja, que siguen el arco del canto
    (la coordenada v de la pared va de la tapa de arriba a la de abajo). Cada hoja tiene un tono apenas distinto (±3 %) y una rendija fina más oscura;
    el degradado vertical sale del perfil medido en la foto del boceto. Sin ruido que parezca hojas sueltas."""
    m = bpy.data.materials.new("paginas")
    m.use_nodes = True
    nt = m.node_tree
    b = _bsdf(nt)
    b.inputs["Roughness"].default_value = 0.80
    _poner(b, "Specular IOR Level", 0.25)
    _poner(b, "Subsurface Weight", 0.06)
    _poner(b, "Subsurface Radius", (0.8, 0.6, 0.4))
    uv = _nodo(nt, "ShaderNodeTexCoord")
    sep = _nodo(nt, "ShaderNodeSeparateXYZ")
    nt.links.new(uv.outputs["UV"], sep.inputs[0])
    # degradado vertical (perfil de la foto, normalizado a crema de papel)
    p = np.array(perfil, float)
    p = p / p.mean() * 188.0 * np.array([1.0, 0.985, 0.945])
    p = np.clip(p, 0, 250)
    ramp = _nodo(nt, "ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.elements[0].position = 0.0
    cr.elements[0].color = lin(p[-1])
    cr.elements[1].position = 1.0
    cr.elements[1].color = lin(p[0])
    nt.links.new(sep.outputs["Y"], ramp.inputs["Fac"])
    # una banda por hoja: v * N → parte entera = número de hoja, parte fraccionaria = posición dentro de la hoja
    por = _nodo(nt, "ShaderNodeMath", operation="MULTIPLY")
    por.inputs[1].default_value = float(lineas)
    nt.links.new(sep.outputs["Y"], por.inputs[0])
    fr = _nodo(nt, "ShaderNodeMath", operation="FRACT")
    nt.links.new(por.outputs[0], fr.inputs[0])
    fl = _nodo(nt, "ShaderNodeMath", operation="FLOOR")
    nt.links.new(por.outputs[0], fl.inputs[0])
    # rendija fina al comienzo de cada hoja
    rend = _nodo(nt, "ShaderNodeValToRGB")
    rend.color_ramp.elements[0].position = 0.0
    rend.color_ramp.elements[0].color = (0.56, 0.54, 0.52, 1)
    rend.color_ramp.elements[1].position = 0.30
    rend.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1)
    nt.links.new(fr.outputs[0], rend.inputs["Fac"])
    # tono propio de cada hoja: 0,97 … 1,03
    rn = _nodo(nt, "ShaderNodeTexWhiteNoise", noise_dimensions="1D")
    nt.links.new(fl.outputs[0], rn.inputs["W"])
    ton = _nodo(nt, "ShaderNodeMath", operation="MULTIPLY_ADD")
    ton.inputs[1].default_value = 0.08
    ton.inputs[2].default_value = 0.96
    nt.links.new(rn.outputs["Value"], ton.inputs[0])
    tonc = _nodo(nt, "ShaderNodeCombineXYZ")
    for k in range(3):
        nt.links.new(ton.outputs[0], tonc.inputs[k])
    m1 = _nodo(nt, "ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
    m1.inputs["Factor"].default_value = 1.0
    nt.links.new(ramp.outputs["Color"], m1.inputs["A"])
    nt.links.new(rend.outputs["Color"], m1.inputs["B"])
    m2 = _nodo(nt, "ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
    m2.inputs["Factor"].default_value = 1.0
    nt.links.new(m1.outputs["Result"], m2.inputs["A"])
    nt.links.new(tonc.outputs[0], m2.inputs["B"])
    nt.links.new(m2.outputs["Result"], b.inputs["Base Color"])
    bm = _nodo(nt, "ShaderNodeBump")
    bm.inputs["Strength"].default_value = 0.30
    bm.inputs["Distance"].default_value = 0.0008
    nt.links.new(rend.outputs["Color"], bm.inputs["Height"])
    nt.links.new(bm.outputs["Normal"], b.inputs["Normal"])
    return m


def hacer_materiales():
    global M_CINTA, M_PORTADA, M_CONTRA, M_PAGINAS, M_LOMO, M_GUARDA, M_CANTO_TAPA, M_PAPEL, M_LATON, M_OLIVA, M_NEGRO, M_OJO, M_BRILLO
    import json
    perfil = json.loads((TEX / "canto_perfil.json").read_text())
    M_PORTADA = _mat_tapa("portada", _img("p_col", TEX / "portada_color.jpg"), _img("p_alt", TEX / "portada_alto.png", False), _img("p_met", TEX / "portada_metal.png", False))
    M_CONTRA = _mat_tapa("contra", _img("c_col", TEX / "contra_color.jpg"), _img("c_alt", TEX / "contra_alto.png", False), None, 0.58)
    M_PAGINAS = _mat_paginas(perfil)
    M_LOMO = _mat_simple("lomo", C["lomo"], rug=0.62, coat=0.08)
    b = _bsdf(M_LOMO.node_tree)
    gr = _nodo(M_LOMO.node_tree, "ShaderNodeTexNoise")
    gr.inputs["Scale"].default_value = 420.0
    gr.inputs["Detail"].default_value = 6.0
    bm = _nodo(M_LOMO.node_tree, "ShaderNodeBump")
    bm.inputs["Strength"].default_value = 0.35
    bm.inputs["Distance"].default_value = 0.002
    M_LOMO.node_tree.links.new(gr.outputs["Fac"], bm.inputs["Height"])
    M_LOMO.node_tree.links.new(bm.outputs["Normal"], b.inputs["Normal"])
    M_GUARDA = _mat_simple("guarda", C["guarda"], rug=0.8)
    M_CANTO_TAPA = _mat_simple("canto_tapa", C["burdeos_osc"], rug=0.55, coat=0.1)
    M_PAPEL = _mat_simple("papel", C["crema"], rug=0.85)
    M_CINTA = _mat_simple("cinta", (150, 26, 40), rug=0.5, coat=0.15)
    M_LATON = _mat_simple("laton", C["laton"], rug=0.30, metal=1.0)
    M_OLIVA = _mat_simple("oliva", C["oliva"], rug=0.34, metal=0.55, coat=0.2)
    M_NEGRO = _mat_simple("goma", C["negro"], rug=0.55, coat=0.0, spec=0.18)
    M_OJO = _mat_simple("ojo", (6, 4, 8), rug=0.025, coat=1.0, spec=1.0)
    _poner(_bsdf(M_OJO.node_tree), "Coat Roughness", 0.0)
    M_BRILLO = bpy.data.materials.new("brillo")
    M_BRILLO.use_nodes = True
    nt = M_BRILLO.node_tree
    em = _nodo(nt, "ShaderNodeEmission")
    em.inputs["Strength"].default_value = 14.0
    nt.links.new(em.outputs[0], nt.nodes["Material Output"].inputs["Surface"])


# ------------------------------------------------------------------ patas (IK de dos huesos)
def rodilla(cadera, pie, polo):
    cadera, pie, polo = mu.Vector(cadera), mu.Vector(pie), mu.Vector(polo)
    d = pie - cadera
    dist = min(max(d.length, 0.06), LEG1 + LEG2 - 1e-3)
    dirn = d.normalized()
    a = (LEG1 ** 2 - LEG2 ** 2 + dist ** 2) / (2 * dist)
    h = math.sqrt(max(LEG1 ** 2 - a ** 2, 0.0))
    h *= DOBLEZ
    perp = (polo - dirn * polo.dot(dirn))
    if perp.length < 1e-4:
        perp = mu.Vector((0, 0, 1)).cross(dirn)
    perp.normalize()
    return cadera + dirn * a + perp * h, cadera + dirn * dist


# ------------------------------------------------------------------ la mascota
class Mascota:
    def __init__(self, px=640, muestras=48, sombra=True, hilos=4, ortho_ancho=None, res=None):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        self.px = px
        self.res = tuple(res) if res else (px, px)
        sc = bpy.context.scene
        self.sc = sc
        sc.render.engine = "CYCLES"
        cy = sc.cycles
        cy.device = "CPU"
        cy.samples = muestras
        cy.use_denoising = True
        cy.denoiser = "OPENIMAGEDENOISE"
        cy.max_bounces = 6
        cy.diffuse_bounces = 3
        cy.glossy_bounces = 4
        cy.transmission_bounces = 2
        cy.use_adaptive_sampling = True
        cy.adaptive_threshold = 0.015
        sc.render.threads_mode = "FIXED"
        sc.render.threads = hilos
        sc.render.resolution_x, sc.render.resolution_y = self.res
        sc.render.resolution_percentage = 100
        sc.render.film_transparent = True
        sc.render.image_settings.file_format = "PNG"
        sc.render.image_settings.color_mode = "RGBA"
        sc.render.image_settings.color_depth = "8"
        sc.view_settings.view_transform = "Standard"
        hacer_materiales()
        self.raiz = bpy.data.objects.new("raiz", None)
        sc.collection.objects.link(self.raiz)
        self.cuerpo = bpy.data.objects.new("cuerpo", None)
        sc.collection.objects.link(self.cuerpo)
        self.cuerpo.parent = self.raiz
        # --- bloque de hojas (panza) y lomo
        paginas, lomos, sup = panza()
        paginas.data.materials.append(M_PAGINAS)
        for l in lomos:
            l.data.materials.append(M_LOMO)
            l.parent = self.cuerpo
        sup.data.materials.append(M_PAPEL)
        paginas.parent = self.cuerpo
        sup.parent = self.cuerpo
        self.bloque = paginas
        # --- tapa de abajo (contraportada) y de arriba (portada, cuelga de la bisagra del lomo)
        self.tapa_inf = tapa(False)
        for mt in (M_CONTRA, M_CONTRA, M_CANTO_TAPA):   # la contraportada se ve por encima, asomando bajo las hojas, como en el boceto
            self.tapa_inf.data.materials.append(mt)
        self.tapa_inf.parent = self.cuerpo
        self.bisagra = bpy.data.objects.new("bisagra", None)
        sc.collection.objects.link(self.bisagra)
        self.bisagra.parent = self.cuerpo
        self.bisagra.location = (0.0, -(HY + SOBRE - 0.004), float(_espesor(0, HY)) + GAP + TAPA * 0.6 + float(_flex(0, -HY)))
        self.tapa_sup = tapa(True)
        for mt in (M_PORTADA, M_GUARDA, M_CANTO_TAPA):
            self.tapa_sup.data.materials.append(mt)
        self.tapa_sup.parent = self.bisagra
        self.tapa_sup.matrix_parent_inverse = mu.Matrix.Translation(-mu.Vector(self.bisagra.location))
        # --- ojos (esferas negras brillantes con dos reflejos), cejas en el canto de la cabeza (+x)
        self.ojos, self.brillos, self.cejas = [], [], []
        cx = HX + BOM + 0.012
        for sy in (-1, 1):
            ojo = elipsoide("ojo", (cx, sy * 0.125, 0.012 + float(_flex(HX, sy * 0.125))), (0.046, 0.050, 0.058), mat=M_OJO, seg=48)
            ojo.parent = self.cuerpo
            br = [elipsoide("brillo%d" % k, (cx, sy * 0.125, 0.012), (0.008, 0.012, 0.016) if k == 0 else (0.0045, 0.0055, 0.0055), mat=M_BRILLO, seg=12) for k in (0, 1)]
            for o in br:
                o.parent = self.cuerpo
            ceja = elipsoide("ceja", (cx, sy * 0.125, 0.085), (0.020, 0.046, 0.010), mat=M_NEGRO, seg=14)
            ceja.parent = self.cuerpo
            self.ojos.append(ojo)
            self.brillos.append(br)
            self.cejas.append(ceja)
        # --- cinta marcapáginas (cola): cadena de 8 tramos que cuelga del canto de atrás (-x)
        self.cola = []
        for i in range(8):
            t = elipsoide("cinta%d" % i, (-HX - BOM - 0.03 * i, 0, -0.02 - 0.01 * i), (0.008, 0.030, 0.024), mat=M_CINTA, seg=14)
            t.parent = self.cuerpo
            self.cola.append(t)
        # --- patas: tubo negro grueso con punta redonda (boceto)
        self.patas = []
        for k in range(4):
            cu = bpy.data.curves.new("pata%d" % k, "CURVE")
            cu.dimensions = "3D"
            cu.bevel_depth = RADIO_PATA
            cu.bevel_resolution = 8
            cu.use_fill_caps = True
            cu.resolution_u = 12
            sp = cu.splines.new("POLY")
            sp.points.add(2)
            ob = bpy.data.objects.new("pata%d" % k, cu)
            cu.materials.append(M_NEGRO)
            sc.collection.objects.link(ob)
            pie = elipsoide("pie%d" % k, (0, 0, 0), (RADIO_PATA * 0.998,) * 3, mat=M_NEGRO, seg=24)
            rod = elipsoide("rodilla%d" % k, (0, 0, 0), (RADIO_PATA * 0.998,) * 3, mat=M_NEGRO, seg=24)
            self.patas.append((ob, pie, rod))
        # --- suelo que solo recibe sombra
        bpy.ops.mesh.primitive_plane_add(size=14, location=(0, 0, 0))
        suelo = bpy.context.object
        suelo.is_shadow_catcher = True
        suelo.hide_render = not sombra
        # --- cámara y luces
        self.cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
        sc.collection.objects.link(self.cam)
        sc.camera = self.cam
        self.cam.data.sensor_width = 36
        self.ortho = ortho_ancho
        if ortho_ancho:
            self.cam.data.type = "ORTHO"
            self.cam.data.ortho_scale = ortho_ancho
        self.sol = bpy.data.objects.new("sol", bpy.data.lights.new("sol", "SUN"))
        sc.collection.objects.link(self.sol)
        self.sol.data.angle = math.radians(7)
        self.rim = bpy.data.objects.new("rim", bpy.data.lights.new("rim", "AREA"))
        sc.collection.objects.link(self.rim)
        self.rim.data.size = 2.0
        self.mundo = bpy.data.worlds.new("mundo")
        self.mundo.use_nodes = True
        sc.world = self.mundo
        self.t_render = []

    # -------------------------------------------------------------- poner una pose
    def poner(self, pose):
        P = dict(POSE0)
        P.update(pose)
        sc = self.sc
        px_, py_, pz_ = P["pos"]
        rx, ry, rz = [math.radians(a) for a in P["rot"]]
        sx, sy, sz = P["squash"]
        r = P["respira"]
        # respirar: la panza sube un poco y se achata un poco a los lados (volumen casi constante)
        self.cuerpo.scale = (sx * (1 - 0.012 * r), sy * P["ancho"] * (1 - 0.012 * r), sz * (1 + 0.035 * r))
        base_z = ALTURA_CADERA + pz_
        if P["fase"] is not None:
            base_z += 0.012 * abs(math.sin(2 * math.pi * P["fase"] * 2))
        self.raiz.location = (px_, py_, base_z)
        self.raiz.rotation_euler = (rx, ry, rz)
        # boca: la tapa gira alrededor de la bisagra del lomo (−y, eje x) y levanta su borde libre (+y)
        self.bisagra.rotation_euler = (math.radians(27 * P["boca"]), 0, 0)
        # ojos, reflejos y cejas
        mx, mz = P["mirada"]
        cierre, oe = P["parpadeo"], P["ojo_esc"]
        cx = HX + BOM + 0.012
        for ojo, br, ceja, sy_ in zip(self.ojos, self.brillos, self.cejas, (-1, 1)):
            c = mu.Vector((cx, sy_ * 0.125 + 0.007 * mx, 0.012 + float(_flex(HX, sy_ * 0.125)) + 0.010 * mz))
            rad = mu.Vector(((0.046 + 0.006 * cierre) * oe, (0.050 + 0.010 * cierre) * oe, 0.058 * oe * (1 - 0.86 * cierre)))
            ojo.location = c
            ojo.scale = rad
            # reflejo grande arriba-adelante-cerca de la cámara y reflejo chico opuesto (como en el boceto)
            for o, d, vis in ((br[0], mu.Vector((0.52, 0.34, 0.78)), cierre < 0.6), (br[1], mu.Vector((0.62, 0.52, -0.52)), cierre < 0.4)):
                d = d.normalized()
                o.location = c + mu.Vector((rad.x * d.x, rad.y * d.y, rad.z * d.z)) * 0.93
                o.scale = o.scale  # tamaño fijo
                o.hide_render = not vis
            ang = P["cejas"] * 24 * (1 if sy_ > 0 else -1)
            ceja.location = (cx - 0.002, sy_ * 0.125, 0.092 + float(_flex(HX, sy_ * 0.125)) + 0.020 * max(P["cejas_alt"], -0.5))
            ceja.rotation_euler = (math.radians(ang), 0, 0)
            ceja.hide_render = abs(P["cejas"]) < 0.05
        # cinta (cola): cadena que cuelga y ondea
        w = P["cola"]
        for i, t in enumerate(self.cola):
            ond = math.sin(P["t_cola"] * 2 * math.pi - 0.7 * i) * (0.25 + 0.75 * abs(w))
            t.location = (-HX - BOM - 0.010 - 0.012 * i + 0.020 * w * i / 7.0, 0.020 * i * ond * (0.4 + 0.6 * abs(w)) + 0.06 * w * (i / 7.0) ** 2,
                          -0.01 - 0.027 * i * (1 - 0.30 * abs(w)))
            t.rotation_euler = (0, math.radians(10 + 2 * i), 0.5 * ond)
        # patas
        sc.frame_set(1)
        bpy.context.view_layer.update()
        M = self.cuerpo.matrix_world
        for k, (ob, pie_o, rod_o) in enumerate(self.patas):
            hx, hy = HIP_LOCAL[k]
            cadera = M @ mu.Vector((hx, hy, -(float(_espesor(hx, hy)) + GAP + TAPA) + 0.012 + float(_flex(hx, hy))))
            if P["patas_local"] is not None:
                pie = M @ mu.Vector(P["patas_local"][k])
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
                fx, fy = hx * SPLAY[0] + ex, hy * SPLAY[1]
                pie = mu.Vector((px_ + fx * cr - fy * sr, py_ + fx * sr + fy * cr, RADIO_PATA + lz))
            else:
                cr, sr = math.cos(rz), math.sin(rz)
                fx, fy = hx * SPLAY[0], hy * SPLAY[1]
                pie = mu.Vector((px_ + fx * cr - fy * sr, py_ + fx * sr + fy * cr, RADIO_PATA))
            polo = mu.Vector((1, 0, 0)) if k < 2 else mu.Vector((-1, 0, 0))
            polo = M.to_3x3() @ polo
            rod, pie2 = rodilla(cadera, pie, polo)
            for p, c in zip(ob.data.splines[0].points, (cadera, rod, pie2)):
                p.co = (c.x, c.y, c.z, 1.0)
            pie_o.location = pie2
            rod_o.location = rod
        # luz y mundo
        sol_c, cielo_c, e = P["luz"]
        self.sol.data.color = lin(sol_c)[:3]
        self.sol.data.energy = e
        self.sol.rotation_euler = (math.radians(52), math.radians(8), math.radians(-35))
        self.rim.data.color = lin(cielo_c)[:3]
        self.rim.data.energy = 90
        self.rim.location = (-0.6, 2.3, 0.9)          # luz de contra de costado y atrás: no cae en espejo hacia la cámara (antes dejaba un brillo lechoso en la tapa)
        self.rim.rotation_euler = (math.radians(70), 0, math.radians(165))
        bg = self.mundo.node_tree.nodes["Background"]
        bg.inputs[0].default_value = lin(cielo_c)
        bg.inputs[1].default_value = 0.38
        # cámara
        el, az, dist, f = P["cam"]
        el, az = math.radians(el), math.radians(az)
        tgt = mu.Vector(P["tgt"]) if P["tgt"] is not None else mu.Vector((px_, py_, 0.31 + pz_ * 0.5))
        self.cam.data.shift_x, self.cam.data.shift_y = P["shift"]
        pos = tgt + mu.Vector((dist * math.cos(el) * math.sin(az), -dist * math.cos(el) * math.cos(az), dist * math.sin(el)))
        self.cam.location = pos
        self.cam.rotation_euler = (tgt - pos).to_track_quat("-Z", "Y").to_euler()
        self.cam.data.lens = f

    def render(self, pose, ruta):
        self.poner(pose)
        self.sc.render.filepath = str(ruta)
        t = time.time()
        bpy.ops.render.render(write_still=True)
        self.t_render.append(time.time() - t)
        return self.t_render[-1]

    def ancla(self, pose):
        """Pixel (x, y desde arriba) donde cae el punto del suelo bajo el libro, para colocar el sprite en el cuadro."""
        from bpy_extras.object_utils import world_to_camera_view
        P = dict(POSE0)
        P.update(pose)
        bpy.context.view_layer.update()
        v = world_to_camera_view(self.sc, self.cam, mu.Vector((P["pos"][0], P["pos"][1], 0.0)))
        return float(v.x * self.res[0]), float((1.0 - v.y) * self.res[1])


def render_serie(m, poses, carpeta, prefijo, log=True):
    """Renderiza una lista de poses a PNG RGBA (reanudable) y devuelve [{png, ax, ay}] con el punto de apoyo en píxeles."""
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    out = []
    t0 = time.time()
    for i, pose in enumerate(poses):
        f = carpeta / ("%s_%04d.png" % (prefijo, i))
        if pose.get("vis", True) is False:
            out.append(dict(png=None, ax=0.0, ay=0.0))
            continue
        if not f.exists():
            m.render(pose, f)
        else:
            m.poner(pose)
        ax, ay = m.ancla(pose)
        out.append(dict(png=f.name, ax=round(ax, 2), ay=round(ay, 2)))
        if log and i % 25 == 0:
            print("%s %d/%d  %.0fs" % (prefijo, i, len(poses), time.time() - t0), flush=True)
    return out


# ------------------------------------------------------------------ poses base y comparación con el boceto
# yaw 180°: mira a la izquierda del cuadro y muestra el canto de hojas del lado cercano, como el boceto
MIRA_IZQ = dict(rot=(0, 0, 180))
POSES_BASE = {
    "boceto": dict(MIRA_IZQ, cam=(37, -40, 2.5, 70), luz=((255, 246, 232), (190, 202, 228), 3.3)),
    "reposo_3_4": dict(MIRA_IZQ, cam=(18, -40, 3.3, 70)),
    "perfil": dict(MIRA_IZQ, cam=(8, 0, 3.4, 70)),
    "arriba": dict(MIRA_IZQ, cam=(62, -20, 3.4, 70)),
    "andar": dict(MIRA_IZQ, fase=0.12, cam=(14, -22, 3.4, 70), cola=0.7),
    "ladrido": dict(MIRA_IZQ, boca=1.0, squash=(1.05, 1.0, 0.95), cam=(16, -34, 3.3, 70)),
    "parpadeo": dict(MIRA_IZQ, parpadeo=1.0, cam=(14, -58, 2.8, 70), mirada=(0.5, 0.3), cejas=-0.6),
    "frente": dict(MIRA_IZQ, cam=(12, -88, 3.0, 70)),
    "cayendo": dict(rot=(180, 0, 192), pos=(0, 0, 0.08), patas_local=[(0.34, -0.25, -0.30), (0.28, 0.28, -0.34), (-0.30, -0.22, -0.28), (-0.34, 0.26, -0.33)],
                    cam=(18, -20, 3.6, 70)),
}


def hoja(ruta, px=360, muestras=24, nombres=None):
    import cv2
    m = Mascota(px=px, muestras=muestras)
    imgs = []
    for nombre, pose in POSES_BASE.items():
        if nombres and nombre not in nombres:
            continue
        tmp = Path(ruta).with_suffix(".%s.png" % nombre)
        dt = m.render(pose, tmp)
        im = cv2.imread(str(tmp), cv2.IMREAD_UNCHANGED)
        fondo = np.zeros_like(im[..., :3])
        fondo[:] = (150, 190, 130)
        a = im[..., 3:4].astype(np.float32) / 255
        comp = (im[..., :3] * a + fondo * (1 - a)).astype(np.uint8)
        cv2.putText(comp, "%s  %.1fs" % (nombre, dt), (8, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (30, 30, 30), 1, cv2.LINE_AA)
        imgs.append(comp)
        tmp.unlink()
    while len(imgs) % 3:
        imgs.append(np.zeros_like(imgs[0]))
    filas = [np.hstack(imgs[i:i + 3]) for i in range(0, len(imgs), 3)]
    cv2.imwrite(str(ruta), np.vstack(filas))
    print("hoja:", ruta, "tiempo medio %.1fs/cuadro" % np.mean(m.t_render))


def comparar(ruta, px=640, muestras=48):
    """La mascota con la cámara del boceto, al lado del boceto (recortado alrededor del libro)."""
    import cv2
    m = Mascota(px=px, muestras=muestras)
    tmp = Path(ruta).with_suffix(".m.png")
    m.render(POSES_BASE["boceto"], tmp)
    im = cv2.imread(str(tmp), cv2.IMREAD_UNCHANGED)
    fondo = np.full_like(im[..., :3], 255)
    a = im[..., 3:4].astype(np.float32) / 255
    mia = (im[..., :3] * a + fondo * (1 - a)).astype(np.uint8)
    tmp.unlink()
    bo = cv2.imread(str(BOCETO))
    h, w = bo.shape[:2]
    bo = bo[int(h * 0.20):int(h * 0.88), :]                              # recorte alrededor del libro y las patas
    bo = cv2.resize(bo, (int(bo.shape[1] * px / bo.shape[0]), px), interpolation=cv2.INTER_AREA)
    cv2.imwrite(str(ruta), np.hstack([bo, mia]))
    print("comparación:", ruta, "%.1fs" % m.t_render[-1])


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "hoja":
        hoja(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 360)
    elif len(sys.argv) >= 3 and sys.argv[1] == "comparar":
        comparar(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 640)
