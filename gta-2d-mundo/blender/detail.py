"""
blender/detail.py -- Capa de detalle "GTA IV": letreros con textura, interiores llenos, árboles reales con hojas,
postes con cables, viaducto elevado oxidado, vallas LED, grafitis, decals de suciedad, matrículas.
"""
import bpy, bmesh, math, random
from mathutils import Vector, Matrix, Euler
from blender.common import *
from blender import textures as T
from blender import city

TEXP = T.make_all()

def uv_quad(name, center, w, h, mat, rot=(math.pi / 2, 0, 0), collection=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([(-w / 2, -h / 2, 0), (w / 2, -h / 2, 0), (w / 2, h / 2, 0), (-w / 2, h / 2, 0)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new(name='UV')
    for i, co in enumerate([(0, 0), (1, 0), (1, 1), (0, 1)]): uv.data[i].uv = co
    ob = bpy.data.objects.new(name, me); ob.location = center; ob.rotation_euler = rot
    ob.data.materials.append(mat); (collection or bpy.context.scene.collection).objects.link(ob)
    return ob

class QB:
    """Lote de quads con UV (hojas, decals): un solo objeto/malla."""
    def __init__(self, name, mat): self.name, self.mat, self.bm = name, mat, bmesh.new(); self.uv = self.bm.loops.layers.uv.new('UV')
    def quad(self, c, right, up, w, h):
        r = right * (w / 2); u = up * (h / 2)
        vs = [self.bm.verts.new(c - r - u), self.bm.verts.new(c + r - u), self.bm.verts.new(c + r + u), self.bm.verts.new(c - r + u)]
        f = self.bm.faces.new(vs)
        for l, co in zip(f.loops, [(0, 0), (1, 0), (1, 1), (0, 1)]): l[self.uv].uv = co
    def finish(self):
        me = bpy.data.meshes.new(self.name); self.bm.to_mesh(me); self.bm.free()
        ob = bpy.data.objects.new(self.name, me); ob.data.materials.append(self.mat); bpy.context.scene.collection.objects.link(ob)
        return ob

def tube_between(mb, mat, p0, p1, r0, r1=None, seg=8):
    p0, p1 = Vector(p0), Vector(p1); d = p1 - p0
    bm = mb._bm(mat)
    M = Matrix.Translation((p0 + p1) / 2) @ d.to_track_quat('Z', 'Y').to_matrix().to_4x4()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r0, radius2=(r0 if r1 is None else r1), depth=d.length, matrix=M, calc_uvs=False)

# ------------------------------------------------------------------ árboles reales
def real_tree(x, y, seed, h=6.4, mats=None):
    rnd = random.Random(seed)
    M = mats
    mb = MB(f'tree{seed}')
    mb.box(M['stone'], (x, y, 0.07), (1.3, 1.3, 0.14))
    tube_between(mb, M['tree_trunk'], (x, y, 0.1), (x + 0.1, y, h * 0.62), 0.24, 0.16, 12)
    tips = []
    for i in range(9):
        a = rnd.uniform(0, math.tau); base_z = h * rnd.uniform(0.5, 0.78); L = rnd.uniform(1.6, 2.8)
        end = (x + math.cos(a) * L, y + math.sin(a) * L, base_z + rnd.uniform(0.8, 1.9))
        tube_between(mb, M['tree_trunk'], (x + 0.08, y, base_z), end, 0.11, 0.035, 6)
        tips.append(end)
        mid = ((x + end[0]) / 2, (y + end[1]) / 2, (base_z + end[2]) / 2 + 0.3)
        # ramitas
        for k in range(3):
            a2 = a + rnd.uniform(-0.9, 0.9); e2 = (end[0] + math.cos(a2) * 0.9, end[1] + math.sin(a2) * 0.9, end[2] + rnd.uniform(0.2, 0.8))
            tube_between(mb, M['tree_trunk'], end, e2, 0.03, 0.012, 5); tips.append(e2)
    # masa interior oscura (evita huecos)
    dark = principled('leaf_dark', '#1f3a1e', rough=0.8)
    for t in tips[::2]:
        mb.sphere(dark, (t[0], t[1], t[2] + 0.2), rnd.uniform(0.7, 1.1), seg=8)
    mb.finish(smooth=True)
    qb = QB(f'leaves{seed}', image_material('leaf', TEXP['leaf'], 0.0, rough=0.55, alpha_cut=True, extension='CLIP'))
    for i in range(520):
        t = rnd.choice(tips); c = Vector((t[0], t[1], t[2])) + Vector((rnd.gauss(0, 0.8), rnd.gauss(0, 0.8), rnd.gauss(0.15, 0.55)))
        a = rnd.uniform(0, math.tau); tilt = rnd.uniform(-0.8, 0.8)
        right = Vector((math.cos(a), math.sin(a), tilt)).normalized(); up = Vector((-math.sin(a) * 0.3, math.cos(a) * 0.3, 1)).normalized()
        s = rnd.uniform(0.35, 0.6); qb.quad(c, right, up, s, s)
    qb.finish()
    city.CITY_DATA['trees'].append((x, y))

# ------------------------------------------------------------------ postes, cables
def utility_poles(M, x_list, y):
    wood = noise_material('wood_pole', '#3a2a1c', '#5a4430', scale=20, rough=0.9, bump=0.6)
    mb = MB('poles'); wires = []
    for x in x_list:
        mb.cyl(wood, (x, y, 4.2), 0.15, 8.4, seg=10, r2=0.11)
        mb.box(wood, (x, y, 7.7), (0.12, 2.2, 0.12)); mb.box(wood, (x, y, 7.0), (0.1, 1.6, 0.1))
        for dy in (-0.9, 0.0, 0.9):
            mb.cyl(M['iron'], (x, y + dy, 7.9), 0.03, 0.15, seg=6)
        mb.cyl(M_g('#6a7078'), (x, y + 0.25, 6.1), 0.28, 0.7, seg=14)        # transformador
        mb.box(M['iron'], (x + 0.12, y, 3.2), (0.04, 0.2, 0.3))
    mb.finish(smooth=False)
    wm = M_g('#101014')
    for a, b in zip(x_list[:-1], x_list[1:]):
        for dy in (-0.9, 0.0, 0.9):
            wire_curve('w', catenary((a, y + dy, 7.95), (b, y + dy, 7.95), 0.6), 0.012, wm)
        wire_curve('w', catenary((a, y, 7.1), (b, y, 7.1), 0.45), 0.01, wm)

def M_g(color, rough=0.6, metal=0.0):
    return principled(f"g_{color}_{rough}_{metal}", color, rough=rough, metal=metal)

# ------------------------------------------------------------------ viaducto elevado
def viaduct(M, x, deck_z=9.5):
    rust = M['rust']
    mb = MB('viaduct')
    y0, y1 = -16.5, 6.5
    mb.box(rust, (x, (y0 + y1) / 2, deck_z), (6.0, y1 - y0, 0.9))                     # tablero
    for gy in range(int(y0), int(y1) + 1, 2):
        mb.box(rust, (x, gy, deck_z - 0.85), (5.6, 0.18, 0.8))                           # vigas inferiores
    for dx in (-2.8, 2.8):
        mb.box(rust, (x + dx, (y0 + y1) / 2, deck_z - 0.1), (0.35, y1 - y0, 1.4))        # alas
    for cy in (-14.6, -0.3, 4.6):
        for dx in (-2.2, 2.2):
            mb.box(rust, (x + dx, cy, deck_z / 2 - 0.2), (0.9, 0.9, deck_z - 0.4))       # columnas
            mb.box(M['concrete'], (x + dx, cy, 0.3), (1.4, 1.4, 0.6))
            for k in range(14):
                mb.cyl(M['iron'], (x + dx + 0.46, cy, 0.8 + k * 0.6), 0.04, 0.06, axis='X', seg=6)   # remaches
    # diagonales de arriostre
    for cy in (-14.6, -0.3, 4.6):
        tube_between(mb, rust, (x - 2.2, cy, 0.8), (x + 2.2, cy, deck_z - 1.0), 0.12, 0.12, 6)
        tube_between(mb, rust, (x + 2.2, cy, 0.8), (x - 2.2, cy, deck_z - 1.0), 0.12, 0.12, 6)
    # parapeto
    for gy in range(int(y0), int(y1) + 1):
        mb.box(M['iron'], (x - 2.9, gy, deck_z + 0.9), (0.06, 0.06, 1.0)); mb.box(M['iron'], (x + 2.9, gy, deck_z + 0.9), (0.06, 0.06, 1.0))
    mb.box(M['iron'], (x - 2.9, (y0 + y1) / 2, deck_z + 1.4), (0.08, y1 - y0, 0.08)); mb.box(M['iron'], (x + 2.9, (y0 + y1) / 2, deck_z + 1.4), (0.08, y1 - y0, 0.08))
    mb.finish(smooth=False)
    # luces bajo el tablero
    for yy in (-12, -6, -1, 3):
        city.point_light((x, yy, deck_z - 1.3), '#ffcf90', 160, 0.15)
    graf = image_material('graf0', TEXP['graf0'], 0.0, rough=0.8, alpha_cut=True)
    uv_quad('graf_col', (x - 2.2 + 0.0, -0.3 - 0.46, 2.0), 1.8, 0.9, graf, rot=(math.pi / 2, 0, 0))

# ------------------------------------------------------------------ vallas LED, grafitis, decals
def billboards(M):
    spots = [(10.0, 15.0), (30.0, 17.0), (62.0, 14.0), (80.0, 16.0), (100.0, 15.0)]
    for i, (x, z) in enumerate(spots):
        mat = image_material(f'led{i % 6}', TEXP[f'led{i % 6}'], 2.2, rough=0.4)
        uv_quad(f'led{i}', (x, -13.35, z), 7.0, 3.5, mat, rot=(math.pi / 2, 0, 0))
        mb = MB('bbframe'); mb.box(M['frame'], (x, -13.28, z), (7.3, 0.2, 3.8)); mb.finish()
        city.area_light((x, -12.2, z), 7.0, '#ffd8a0', 900, rot=(-math.pi / 2, 0, 0), sx=3.5)
    # pantallas tipo Times Square al fondo de la calle (esquinas lejanas)
    for i, (x, y, z) in enumerate([(135.0, 12.0, 20.0), (140.0, -26.0, 24.0)]):
        mat = image_material(f'led{(i + 3) % 6}', TEXP[f'led{(i + 3) % 6}'], 3.0, rough=0.4)
        uv_quad(f'ledf{i}', (x, y, z), 20, 10, mat, rot=(math.pi / 2, 0, -math.pi / 2 if False else math.pi / 2))

def grafiti_and_decals(M, rnd):
    for i in range(14):
        x = rnd.uniform(-10, 110)
        mat = image_material(f'graf{i % 3}', TEXP[f'graf{i % 3}'], 0.0, rough=0.8, alpha_cut=True)
        uv_quad(f'g{i}', (x, -13.45, rnd.uniform(1.0, 2.6)), rnd.uniform(1.8, 3.2), 1.4, mat, rot=(math.pi / 2, 0, 0))
    sd = image_material('streaks', TEXP['streaks'], 0.0, rough=1.0, alpha_cut=True)
    for b in city.CITY_DATA['buildings_left'][::2]:
        uv_quad('str', (b['x0'] + b['w'] / 2, city.WALL_Y - 0.28, 5.6 + (b['h'] - 5.6) / 2), b['w'] * 0.96, b['h'] - 5.6, sd, rot=(math.pi / 2, 0, 0))
    for b in city.CITY_DATA['buildings_right'][::2]:
        uv_quad('str', (b['x0'] + b['w'] / 2, city.OPP_Y + 0.12, 4.6 + (b['h'] - 4.6) / 2), b['w'] * 0.96, b['h'] - 4.6, sd, rot=(-math.pi / 2, 0, 0))

def sign_for(kind, idx):
    return {'deli': 'sign_deli', 'sneakers': 'sign_sneakers', 'electronics': 'sign_electronics', 'boutique': 'sign_boutique', 'pawn': 'sign_pawn', 'barber': 'sign_barber'}[kind]

def add_all(M, rnd):
    # letreros con textura sobre cada tienda
    for sh in city.CITY_DATA['shops']:
        key = sign_for(sh['kind'], 0)
        x0, w = sh['x0'], sh['w']
        alt = None
        if x0 > 6 and rnd.random() < 0.5: alt = rnd.choice(['sign_ru1', 'sign_ru2', 'sign_gen1', 'sign_gen2', 'sign_gen3', 'sign_gen4'])
        mat = image_material(alt or key, TEXP[alt or key], 3.0, rough=0.45)
        uv_quad('sign', (x0 + w / 2, city.WALL_Y - 0.36, 4.75), w - 0.4, (w - 0.4) / 4.0, mat, rot=(math.pi / 2, 0, 0))
        # tira de neón
        city.point_light((x0 + w / 2, city.WALL_Y - 1.0, 4.4), sh.get('neon', '#ffd890') if isinstance(sh.get('neon'), str) else '#ffd890', 90, 0.4)
    xs = list(range(-18, 150, 22))
    utility_poles(M, xs, city.OPP_Y + 3.4)
    viaduct(M, 56.0)
    billboards(M)
    grafiti_and_decals(M, rnd)
    for tx, ty_ in ((9.2, city.CURB_Y + 0.8), (24.5, city.CURB_Y + 0.8), (40.0, city.CURB_Y + 0.8), (-9.0, city.CURB_Y + 0.8), (72.0, city.CURB_Y + 0.8), (88.0, city.CURB_Y + 0.8), (4.8, city.OPP_Y + 1.6), (30.0, city.OPP_Y + 1.6)):
        real_tree(tx, ty_, int(tx * 10) + 3, mats=M)
