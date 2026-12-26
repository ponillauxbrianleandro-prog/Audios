"""T1 · escenario y efectos: calle mojada de noche, fachadas, utilería, horizonte, esquirlas, corona de salpicadura, onda de choque, bala.
Se modela en coordenadas de Godot (kprop.G). Escribe env.glb, skyline.glb, fx.glb y world.json (posiciones clave para luces y colocación).
Uso: engine blender run engine/blender/scripts/t1_world.py OUT_DIR"""
import json
import math
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import bpy
import kb
import kfig
import kprop as kp
from kprop import G, Frame, put_box, put_cyl, put_sphere
from kfig import Soup
from mathutils import Vector as V

OUT = kb.args()[0]
os.makedirs(OUT, exist_ok=True)
kb.reset()
W = {}  # posiciones clave (Godot) para luces y colocación

M = kp.mats_from("Env", {
    "wall": ("#242a40", 0.95, 0.0, None, 0), "wall2": ("#2f2b44", 0.9, 0.0, None, 0), "frame": ("#12141d", 0.8, 0.3, None, 0),
    "sill": ("#363a52", 0.9, 0.0, None, 0), "ledge": ("#2c3049", 0.9, 0.0, None, 0),
    "win_warm": ("#ffd29a", 0.4, 0.0, "#ff9f3a", 1.9), "win_cool": ("#a8e4ff", 0.4, 0.0, "#4fc3ff", 1.5), "shop_glow": ("#ffb070", 0.5, 0.0, "#ff7a28", 1.7), "win_dark": ("#0c101c", 0.08, 0.6, None, 0),
    "ac": ("#5a6280", 0.7, 0.3, None, 0), "pipe": ("#3b3f55", 0.6, 0.5, None, 0), "shutter": ("#434a63", 0.55, 0.6, None, 0),
    "asphalt": ("#161924", 0.5, 0.0, None, 0), "sidewalk": ("#2b3047", 0.75, 0.0, None, 0), "curb": ("#4a5070", 0.8, 0.0, None, 0),
    "paint": ("#e7e2cc", 0.55, 0.0, None, 0), "hazard": ("#ffc928", 0.6, 0.0, None, 0), "puddle": ("#070d1c", 0.02, 0.0, None, 0),
    "metal": ("#4b516b", 0.4, 0.8, None, 0), "lamp": ("#fff1c9", 0.4, 0.0, "#ffd9a0", 6.0),
    "vend": ("#1f6f8b", 0.45, 0.3, None, 0), "glow_panel": ("#e9fbff", 0.4, 0.0, "#9fe7ff", 3.0), "glow_panel2": ("#9bffb0", 0.4, 0.0, "#4dff7d", 4.0),
    "neon_pink": ("#ff4fa0", 0.4, 0.0, "#ff2d95", 9.0), "neon_cyan": ("#4ff0ff", 0.4, 0.0, "#22e0ff", 9.0), "sign_back": ("#150f24", 0.7, 0.2, None, 0),
    "crate": ("#8a5a3a", 0.85, 0.0, None, 0), "crate_dark": ("#4a3022", 0.85, 0.0, None, 0), "barrel": ("#2e7d6b", 0.5, 0.4, None, 0),
    "barrel2": ("#a5482b", 0.5, 0.4, None, 0), "dump": ("#2e5a46", 0.6, 0.3, None, 0), "dump2": ("#1c352a", 0.6, 0.3, None, 0),
    "cone": ("#ff6a2b", 0.55, 0.0, None, 0), "cone_w": ("#f4f1e6", 0.55, 0.0, None, 0), "paper": ("#f2efe4", 0.8, 0.0, None, 0),
    "cloth_red": ("#a62336", 0.9, 0.0, None, 0), "bag": ("#1a1d2a", 0.35, 0.0, None, 0), "tower": ("#10142a", 0.9, 0.0, None, 0),
    "moon": ("#fff6dd", 0.9, 0.0, "#fff1c9", 3.0),
    "wood": ("#3a2a26", 0.85, 0.0, None, 0), "awning": ("#8c2236", 0.9, 0.0, None, 0), "lantern": ("#ff6a4a", 0.5, 0.0, "#ff3d2a", 2.4),
})

# ============================================================================ suelo
street = Soup()
put_box(street, M["asphalt"], (0, -0.15, -30), (90, 0.3, 120))
sw_h = 0.16
put_box(street, M["sidewalk"], (14.25, sw_h / 2, -4.95), (31.5, sw_h, 3.1))               # vereda del fondo
put_box(street, M["curb"], (14.25, sw_h / 2, -3.33), (31.5, sw_h + 0.005, 0.14))
put_box(street, M["sidewalk"], (-5.0, sw_h / 2, -36), (2.4, sw_h, 58))                       # vereda del callejón (izquierda)
put_box(street, M["curb"], (-3.73, sw_h / 2, -36), (0.14, sw_h + 0.005, 58))
for k in range(-3, 14):                                                                        # cebra
    put_box(street, M["paint"], (-6 + k * 0.62, 0.004, 3.4), (0.36, 0.006, 2.3))
for k in range(0, 8):                                                                          # línea discontinua del callejón
    put_box(street, M["paint"], (-2.6, 0.004, -9 - k * 3.2), (0.14, 0.006, 1.6))
put_box(street, M["paint"], (9.5, 0.004, 0.2), (7.5, 0.006, 0.16))                             # línea de frenado
kp_street = street.build("Street", None, smooth=False)

# charcos: discos planos muy lisos (reflejan con SSR)
puddles = [(-0.9, 0.8, 1.1, 0.7), (-3.0, 1.6, 0.8, 0.5), (5.0, -0.6, 1.0, 0.6), (1.6, -1.6, 1.4, 0.6), (-1.5, -2.6, 1.2, 0.6)]
pd = Soup()
for (px, pz, rx, rz) in puddles:
    put_cyl(pd, M["puddle"], (px, 0.006, pz), 1.0, 0.004, sides=28)
    # escalar el disco a elipse: se recorren los últimos vértices añadidos
    n = 28 * 2 + 2
    base = len(pd.verts) - n
    for i in range(base, len(pd.verts)):
        v = pd.verts[i]
        gx, gz = v.x, -v.y
        pd.verts[i] = V((px + (gx - px) * rx, v.y * 0 + (-(pz + (gz - pz) * rz)), v.z))
kp_pd = pd.build("Puddles", None, smooth=False)

# ============================================================================ fachadas
bld = Soup()
back = Frame((-1.5, 0, -6.5), 0)
kp.facade(bld, M, back, 30.0, 17.0, floors=5, cols=12, seed=11, lit=0.5, ac=0.25)
# locales de planta baja: ramen abierto (cálido), persiana, vidriera oscura
back.box(bld, M["frame"], (4.3, 1.6, 0.08), (4.8, 3.2, 0.25))
back.box(bld, M["shop_glow"], (3.4, 1.55, 0.2), (3.2, 2.2, 0.05))
back.box(bld, M["frame"], (3.4, 1.55, 0.26), (0.06, 2.2, 0.05))
back.box(bld, M["frame"], (3.4, 1.0, 0.26), (3.2, 0.05, 0.05))
back.box(bld, M["shop_glow"], (5.6, 1.35, 0.2), (1.0, 2.4, 0.05))
for k in range(5):                                         # noren (cortina de tela roja) en la puerta
    back.box(bld, M["cloth_red"], (5.25 + k * 0.19, 2.15, 0.3), (0.17, 0.75, 0.03))
# bastidores de papel (shoji): columnas y filas sobre la pared luminosa
for k in range(5):
    back.box(bld, M["frame"], (1.8 + k * 0.8, 1.55, 0.25), (0.05, 2.2, 0.04))
for k in range(3):
    back.box(bld, M["frame"], (3.4, 0.45 + k * 1.1, 0.25), (3.2, 0.05, 0.04))
# interior abierto tipo «yatai»: mostrador, banquetas, farolitos y toldo recortados contra la pared de papel iluminada
back.box(bld, M["wood"], (3.4, 0.98, 1.0), (3.1, 0.1, 0.6))
back.box(bld, M["wood"], (3.4, 0.5, 1.28), (3.1, 0.98, 0.05))
for k, uu in enumerate((2.3, 3.0, 3.8, 4.5)):
    back.cyl(bld, M["wood"], (uu, 0.42, 1.85), 0.16, 0.06, sides=10)
    back.cyl(bld, M["frame"], (uu, 0.2, 1.85), 0.03, 0.4, sides=6)
for k, (uu, vv) in enumerate(((2.45, 2.35), (3.4, 2.5), (4.35, 2.35))):
    back.box(bld, M["frame"], (uu, vv + 0.3, 0.75), (0.02, 0.4, 0.02))
    put_sphere(bld, M["lantern"], back.p(uu, vv, 0.75), (0.17, 0.23, 0.17), seg=(10, 8))
    back.box(bld, M["frame"], (uu, vv - 0.24, 0.75), (0.16, 0.03, 0.16))
back.box(bld, M["awning"], (3.4, 3.0, 0.8), (4.8, 0.07, 1.7), pitch=-12)
for k in range(9):
    back.box(bld, M["awning"], (1.1 + k * 0.5, 2.78, 1.6), (0.24, 0.3, 0.03))
kp.storefront(bld, M, back, 10.0, 15.0, shutter=True)
kp.storefront(bld, M, back, 17.5, 24.0, shutter=False)
kp.fire_escape(bld, M, back, 26.0, 28.4, 4, 5.0, 2.7, w_depth=1.4)
left = Frame((-6.2, 0, -6.5), 90)
kp.facade(bld, M, left, 62.0, 24.0, floors=8, cols=26, seed=23, lit=0.4, ac=0.2)
right = Frame((16.0, 0, -6.5), -90)                 # pared derecha de la avenida (mira hacia -X)
kp.facade(bld, M, right, 24.0, 16.0, floors=5, cols=10, seed=31, lit=0.45, ac=0.2)
leftn = Frame((-13.0, 0, 16.0), 90)                 # pared izquierda cercana (mira hacia +X)
kp.facade(bld, M, leftn, 24.0, 20.0, floors=7, cols=11, seed=41, lit=0.35, ac=0.2)
kp_bld = bld.build("Buildings", None, smooth=False)

# ============================================================================ utilería sobre la vereda (se levanta sw_h)
props = Soup()
W["lamp_head"] = kp.lamp_post(props, M, 6.4, -3.7, height=5.6, arm=1.7, toward=-1.0)
kp.vending(props, M, 8.9, -6.05)
kp.crate_stack(props, M, -4.9, -8.0, yaw=8, n=3, seed=5)
kp.crate_stack(props, M, -5.2, -9.2, yaw=-14, n=2, seed=9)
kp.barrel(props, M, 11.5, -5.3, "barrel")
kp.barrel(props, M, 12.2, -5.0, "barrel2")
kp.dumpster(props, M, -4.7, -13.0, yaw=90)
for bx in (0.6, 2.9, 5.2, 7.8):
    kp.bollard(props, M, bx, -3.4, 0.85)
# letrero RAMEN: tablero + letras en relieve (texto de Blender convertido a malla) + marco de neón
put_box(props, M["sign_back"], (2.9, 4.55 - sw_h, -6.5 + 0.42), (4.2, 1.15, 0.16))
for (dx, dy, sx, sy) in ((0, 0.6, 4.3, 0.06), (0, -0.6, 4.3, 0.06), (-2.17, 0, 0.06, 1.25), (2.17, 0, 0.06, 1.25)):
    put_box(props, M["neon_cyan"], (2.9 + dx, 4.55 - sw_h + dy, -6.5 + 0.52), (sx, sy, 0.07))
put_box(props, M["metal"], (0.9, 4.0 - sw_h, -6.5 + 0.25), (0.08, 1.4, 0.3))
put_box(props, M["metal"], (4.9, 4.0 - sw_h, -6.5 + 0.25), (0.08, 1.4, 0.3))
kp_props = props.build("Props", None, smooth=False)
kp_props.location = V((0, 0, sw_h))
bpy.context.view_layer.update()

# texto RAMEN (bfont) extruido, emisivo rosa
curve = bpy.data.curves.new("ramen_txt", "FONT")
curve.body = "RAMEN"
curve.size = 0.78
curve.extrude = 0.045
curve.bevel_depth = 0.012
curve.align_x = "CENTER"
curve.align_y = "CENTER"
txt = bpy.data.objects.new("SignText", curve)
bpy.context.collection.objects.link(txt)
txt.rotation_euler = (math.pi / 2, 0, 0)                  # el texto mira a -Y de Blender = +Z de Godot
txt.location = G(2.9, 4.55, -6.5 + 0.55)
txt.data.materials.append(M["neon_pink"])
bpy.context.view_layer.objects.active = txt
txt.select_set(True)
bpy.ops.object.convert(target="MESH")
W["sign"] = (2.9, 4.55, -6.5 + 0.55)

# ============================================================================ horizonte
sky = Soup()
rng = random.Random(4)
towers = []
x = -85.0
k = 0
while x < 90:
    w_ = rng.uniform(9, 17)
    h_ = rng.uniform(28, 85)
    z_ = rng.uniform(-150, -95)
    towers.append((x + w_ / 2, h_, z_, w_, rng.uniform(9, 14)))
    x += w_ + rng.uniform(1.5, 6)
for i, (tx, th, tz, tw, td) in enumerate(towers):
    ob = kb.box(f"Tower_{i}", (tw, td, th), G(tx, th / 2, tz), material=M["tower"])   # (x, y_blender, z) = (ancho, fondo, alto)
kb.box("Moon", (0.1, 0.1, 0.1), G(-18, 44, -135), material=M["moon"]).data.name = "MoonBox"
moon = bpy.data.objects["Moon"]
bpy.data.objects.remove(moon, do_unlink=True)
m_ob = kb.ellipsoid("Moon", (7.5, 7.5, 7.5), G(-26, 46, -150), material=M["moon"], seg=(24, 14))
W["moon"] = (-26, 46, -150)

# ============================================================================ efectos
for i in range(6):
    hot = i % 3 == 0
    mat = kb.mat("Fx_hot", kb.hex2rgb("#ff9a3c"), rough=0.4, emit=kb.hex2rgb("#ff7a1a"), emit_strength=7.0) if hot else kb.mat("Fx_metal", kb.hex2rgb("#7b86a8"), rough=0.4, metal=0.7)
    v, f = kfig.shard_data(100 + i, size=(0.12 + 0.02 * (i % 3), 0.08 + 0.015 * (i % 2), 0.014), points=9)
    kfig.object_from(f"Shard{i}", v, f, mat, smooth=False)
# corona de salpicadura
cr = Soup()
wm = kb.mat("Fx_water", kb.hex2rgb("#bfe9ff"), rough=0.08, emit=kb.hex2rgb("#7fd0ff"), emit_strength=0.8)
rng = random.Random(8)
for i in range(14):
    a = 2 * math.pi * i / 14 + rng.uniform(-0.12, 0.12)
    r0, r1 = 0.14, 0.3 + rng.uniform(0.05, 0.22)
    hh = 0.28 + rng.uniform(0, 0.4)
    pts = [V((math.cos(a) * r0, math.sin(a) * r0, 0.0)), V((math.cos(a) * (r0 + r1) * 0.6, math.sin(a) * (r0 + r1) * 0.6, hh * 0.75)), V((math.cos(a) * r1 * 1.5, math.sin(a) * r1 * 1.5, hh))]
    v, f = kfig.tube_data(kfig.spline(pts, 4), [0.026, 0.02, 0.012, 0.0], sides=6, hint=(0, 0, 1))
    cr.add(v, f, 0)
    # gota suelta en la punta
    put = V((math.cos(a) * r1 * 1.7, math.sin(a) * r1 * 1.7, hh + 0.06))
    sv, sf = [], []
    for j in range(5):
        th = math.pi * j / 4
        for q in range(6):
            ph = 2 * math.pi * q / 6
            sv.append(put + V((math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph), math.cos(th))) * 0.028)
    for j in range(4):
        for q in range(6):
            q2 = (q + 1) % 6
            sf.append((j * 6 + q, (j + 1) * 6 + q, (j + 1) * 6 + q2, j * 6 + q2))
    cr.add(sv, sf, 0)
v, f = kfig.tube_data([V((0, 0, 0)), V((0, 0, 0.35)), V((0, 0, 0.7))], [0.07, 0.04, 0.0], sides=8)
cr.add(v, f, 0)
cr.build("Splash", [wm], smooth=True)
# onda de choque: banda cónica abierta (eje z de Blender = arriba)
ring = kb.cylinder("Ring", 1.0, 0.8, 0.28, (0, 0, 0), material=kb.mat("Fx_ring", kb.hex2rgb("#ffd9a0"), rough=0.5, emit=kb.hex2rgb("#ffb066"), emit_strength=3.0), segments=48, smooth=True, caps=False)
ring2 = kb.cylinder("Ring2", 1.0, 0.93, 0.06, (0, 0, 0), material=kb.mat("Fx_ring", kb.hex2rgb("#ffd9a0"), rough=0.5, emit=kb.hex2rgb("#ffb066"), emit_strength=3.0), segments=48, smooth=True, caps=False)
# bala de energía (eje -Y de Blender = +Z de Godot) y su estela
bolt_m = kb.mat("Fx_bolt", kb.hex2rgb("#ffd5c0"), rough=0.3, emit=kb.hex2rgb("#ff5a3c"), emit_strength=9.0)
v, f = kfig.tube_data([V((0, 0.4, 0)), V((0, 0.0, 0)), V((0, -0.4, 0)), V((0, -0.52, 0))], [0.0, 0.07, 0.07, 0.0], sides=10, hint=(0, 0, 1))
kfig.object_from("Bolt", v, f, bolt_m, smooth=True)
v, f = kfig.tube_data([V((0, 0.4, 0)), V((0, 1.6, 0)), V((0, 3.4, 0))], [0.05, 0.09, 0.0], sides=10, hint=(0, 0, 1))
kfig.object_from("BoltTrail", v, f, kb.mat("Fx_trail", kb.hex2rgb("#ff7a50"), rough=0.5, emit=kb.hex2rgb("#ff5a3c"), emit_strength=3.0), smooth=True)

# ----------------------------------------------------------------------------- exportar por grupos
def export(names, fname):
    bpy.ops.object.select_all(action="DESELECT")
    for ob in bpy.data.objects:
        if any(ob.name == n or ob.name.startswith(n) for n in names):
            ob.select_set(True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, fname), export_format="GLB", use_selection=True, export_animations=False, export_yup=True, export_materials="EXPORT")


bpy.context.view_layer.update()
export(["Street", "Puddles", "Buildings", "Props", "SignText"], "env.glb")
export(["Tower_", "Moon"], "skyline.glb")
export(["Shard", "Splash", "Ring", "Bolt"], "fx.glb")
kb.save_blend(os.path.join(OUT, "world.blend"))
json.dump(W, open(os.path.join(OUT, "world.json"), "w"), indent=1)
print("WORLD_OK", {k: tuple(round(c, 2) for c in v) for k, v in W.items()})
