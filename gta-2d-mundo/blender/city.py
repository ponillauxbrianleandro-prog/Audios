"""
blender/city.py -- Calle comercial 3D de Liberty Quay (cañón urbano con profundidad real).
Coordenadas: +X = calle adelante (marcha del héroe), +Y = fachadas con tiendas (izquierda de cámara), +Z = arriba.
 acera tiendas y∈[-1.2, 4.0] · bordillo y=-1.2 · calzada y∈[-10.8,-1.2] · acera opuesta y∈[-14,-10.8] · fachadas opuestas y=-14
Todo determinista por seed. El catálogo del mundo se exporta en CITY_DATA.
"""
import bpy, bmesh, math, random
from mathutils import Vector, Matrix, Euler
from blender.common import *

WALL_Y = 4.0
CURB_Y = -1.2
OPP_Y = -14.0
X0, X1 = -22.0, 150.0
CITY_DATA = dict(shops=[], buildings_left=[], buildings_right=[], lamps=[], trees=[], props=[])

PALS = {
    'red':    ('#7a4034', '#5a2c24'), 'brown': ('#6e5444', '#4e3a2e'), 'yellow': ('#9a8458', '#76643e'),
    'teal':   ('#4a6460', '#34484a'), 'grey': ('#74787a', '#54585c'), 'mustard': ('#9a7a42', '#785c2c'), 'cream': ('#a89c84', '#887c64'),
}
SHOPS = {
    'deli':        dict(name='24H DELI & GROCERY', neon='#ff9a2e', aw=('#3a6a46', '#d8d0b8'), glow='#ffd9a0'),
    'sneakers':    dict(name='KICKS & CO.', neon='#ff3d8b', aw=('#a8402e', '#d8d0b8'), glow='#ffc8e0'),
    'electronics': dict(name='LIBERTY ELECTRONICS', neon='#2ee6d6', aw=('#2c4f7e', '#d8dde0'), glow='#c8f4ff'),
    'boutique':    dict(name='URBAN THREADS', neon='#ffd23d', aw=('#1a1a22', '#c9a74a'), glow='#ffe8b0'),
    'pawn':        dict(name='GOLD & PAWN', neon='#ffd23d', aw=('#6e2a2a', '#d8cba0'), glow='#ffe0a0'),
    'barber':      dict(name='BROKER BARBERS', neon='#4aa8ff', aw=('#8e2a38', '#dcdcdc'), glow='#d0e4ff'),
}
KINDS = ['deli', 'sneakers', 'electronics', 'boutique', 'pawn', 'barber']

def M_(color, rough=0.7, metal=0.0, **kw):
    return principled(f"m_{color}_{rough}_{metal}_{kw.get('coat',0)}", color, rough=rough, metal=metal, **kw)

def E_(color, s=6.0):
    return emission_material(f"e_{color}_{s}", color, s)

def text_obj(txt, loc, size, mat, rot=(math.pi / 2, 0, 0), extrude=0.03, align='CENTER'):
    cu = bpy.data.curves.new('t', 'FONT'); cu.body = txt; cu.size = size; cu.extrude = extrude; cu.align_x = align; cu.align_y = 'CENTER'
    try:
        cu.font = bpy.data.fonts.load('/usr/share/fonts/opentype/inter/Inter-Black.otf')
    except Exception:
        pass
    ob = bpy.data.objects.new('txt', cu); ob.location = loc; ob.rotation_euler = rot
    ob.data.materials.append(mat); bpy.context.scene.collection.objects.link(ob)
    return ob

def area_light(loc, size, color, energy, rot=(math.pi / 2, 0, 0), shape='RECTANGLE', sx=None):
    ld = bpy.data.lights.new('a', 'AREA'); ld.energy = energy; ld.color = hexc(color)[:3]; ld.shape = shape
    ld.size = size; ld.size_y = sx or size
    ob = bpy.data.objects.new('a', ld); ob.location = loc; ob.rotation_euler = rot
    bpy.context.scene.collection.objects.link(ob)
    return ob

def point_light(loc, color, energy, r=0.2):
    ld = bpy.data.lights.new('p', 'POINT'); ld.energy = energy; ld.color = hexc(color)[:3]; ld.shadow_soft_size = r
    ob = bpy.data.objects.new('p', ld); ob.location = loc; bpy.context.scene.collection.objects.link(ob)
    return ob

# ------------------------------------------------------------------ materiales ciudad
def city_materials():
    m = {}
    for k, (c1, c2) in PALS.items():
        m['brick_' + k] = brick_material('brick_' + k, c1, c2, '#b8a98e', scale=2.0)
    m['concrete'] = noise_material('concrete', '#6e6e70', '#9a9a9c', scale=1.5, rough=0.9, bump=0.2)
    m['sidewalk'] = noise_material('sidewalk', '#6c6c72', '#9a9aa2', scale=1.2, rough=0.9, bump=0.3)
    m['asphalt'] = wet_asphalt()
    m['trim'] = M_('#cfc3a8', 0.8)
    m['trimdark'] = M_('#3a2e2a', 0.8)
    m['iron'] = M_('#1c1b20', 0.6, 0.6)
    m['frame'] = M_('#1a1820', 0.5, 0.4)
    m['glass'] = principled('glass_city', '#9ac0ca', rough=0.02, metal=0.0, spec=1.0, coat=0.6, alpha=0.10)
    m['glass_dark'] = principled('glass_dark', '#22343e', rough=0.04, metal=0.2, spec=1.0, coat=1.0)
    m['win_lit'] = E_('#ffcf80', 3.5)
    m['win_lit2'] = E_('#ffe6b0', 4.5)
    m['win_dark'] = principled('win_dark', '#18242e', rough=0.08, metal=0.3, spec=1.0, coat=1.0)
    m['yellow_line'] = M_('#e8c13a', 0.6)
    m['white'] = M_('#e8e4d8', 0.7)
    m['tree_trunk'] = noise_material('trunk', '#5a4636', '#8a7a66', scale=30, rough=0.9, bump=0.6)
    m['leaf1'] = M_('#2f6a3a', 0.6); m['leaf2'] = M_('#5a9a3a', 0.6); m['leaf3'] = M_('#8ab83a', 0.6)
    m['lamp'] = M_('#1d2024', 0.5, 0.6)
    m['lamp_glow'] = E_('#ffe2a0', 14.0)
    m['hydrant'] = M_('#c8321e', 0.5, 0.2, coat=0.3)
    m['bin'] = M_('#3a4a4a', 0.6, 0.5)
    m['mail'] = M_('#2a62b8', 0.4, 0.2, coat=0.5)
    m['wood'] = M_('#8a5a32', 0.7)
    m['rust'] = noise_material('rust', '#4a2a1a', '#8a5030', scale=6, rough=0.8, bump=0.4)
    m['stone'] = noise_material('stone', '#6a665e', '#a09a8c', scale=3, rough=0.85, bump=0.5)
    m['tower'] = M_('#7f93a6', 0.35, 0.3)
    return m

# ------------------------------------------------------------------ edificios
def facade_windows(mb, M, x0, w, y_face, z0, z1, rnd, dirn=+1, lit_ratio=0.22, fire=True):
    """Rejilla de ventanas con marcos, dintel/alféizar, cortinas y algunas encendidas. dirn=+1 mira a -Y (fachada izquierda)."""
    fh = 3.3
    nfl = max(1, int((z1 - z0) // fh))
    ncol = max(2, int(w // 2.1))
    cw = w / ncol
    for f in range(nfl):
        zc = z0 + f * fh + fh * 0.5
        for c in range(ncol):
            xc = x0 + (c + 0.5) * cw
            ww, wh = cw * 0.52, fh * 0.5
            yy = y_face - dirn * 0.02
            lit = rnd.random() < lit_ratio
            gm = M['win_lit'] if lit else (M['win_dark'] if rnd.random() < 0.5 else M['glass_dark'])
            mb.box(gm, (xc, yy - dirn * 0.04, zc), (ww, 0.06, wh))
            mb.box(M['frame'], (xc, yy - dirn * 0.08, zc), (ww + 0.12, 0.08, 0.07))             # travesaño
            mb.box(M['frame'], (xc, yy - dirn * 0.08, zc + wh / 2), (ww + 0.14, 0.09, 0.07))
            mb.box(M['frame'], (xc, yy - dirn * 0.08, zc - wh / 2), (ww + 0.14, 0.09, 0.07))
            mb.box(M['frame'], (xc - ww / 2, yy - dirn * 0.08, zc), (0.07, 0.09, wh))
            mb.box(M['frame'], (xc + ww / 2, yy - dirn * 0.08, zc), (0.07, 0.09, wh))
            mb.box(M['frame'], (xc, yy - dirn * 0.08, zc), (0.05, 0.09, wh))
            mb.box(M['trim'], (xc, yy - dirn * 0.13, zc + wh / 2 + 0.16), (ww + 0.5, 0.2, 0.16))   # dintel
            mb.box(M['trim'], (xc, yy - dirn * 0.17, zc - wh / 2 - 0.1), (ww + 0.45, 0.3, 0.1))    # alféizar
            if rnd.random() < 0.28 and not lit:
                mb.box(M['concrete'], (xc + ww * 0.1, yy - dirn * 0.3, zc - wh / 2 + 0.2), (0.6, 0.45, 0.4))   # aire acond.
    return nfl

def fire_escape(mb, M, xc, y_face, z0, floors, dirn=+1, w=2.6):
    fh = 3.3
    for f in range(floors):
        z = z0 + f * fh + 1.0
        mb.box(M['iron'], (xc, y_face - dirn * 0.6, z), (w, 1.1, 0.06))
        mb.box(M['iron'], (xc, y_face - dirn * 1.15, z + 0.45), (w, 0.04, 0.9))
        for i in range(8):
            mb.box(M['iron'], (xc - w / 2 + i * w / 7, y_face - dirn * 1.15, z + 0.45), (0.025, 0.03, 0.9))
        # escalera diagonal
        for i in range(9):
            t = i / 8
            mb.box(M['iron'], (xc + (-w / 2 + 0.3 + t * (w - 0.6)) * (1 if f % 2 else -1), y_face - dirn * 0.6, z - t * (fh - 0.1)), (0.5, 0.9, 0.04))

def water_tank(mb, M, x, y, z):
    for dx in (-0.8, 0.8):
        for dy in (-0.8, 0.8):
            mb.box(M['iron'], (x + dx, y + dy, z + 1.0), (0.1, 0.1, 2.0))
    mb.cyl(M['wood'], (x, y, z + 3.0), 1.5, 2.4, seg=24)
    mb.cyl(M['iron'], (x, y, z + 2.4), 1.55, 0.08, seg=24); mb.cyl(M['iron'], (x, y, z + 3.4), 1.55, 0.08, seg=24)
    mb.cyl(M['rust'], (x, y, z + 4.7), 1.6, 0.9, seg=24, r2=0.05)

def product(mb, M, kind, x, y, z, rnd):
    if kind == 'sneakers':
        c = rnd.choice(['#e8412e', '#2a8de0', '#f2f2f2', '#1c1c20', '#6fb83a', '#ff3d8b'])
        mb.box(M_(c, 0.5), (x, y, z + 0.06), (0.30, 0.11, 0.10)); mb.box(M['white'], (x, y, z + 0.01), (0.32, 0.12, 0.03))
    elif kind == 'electronics':
        c = rnd.choice(['#2ee6d6', '#ff3d8b', '#ffd23d', '#4aa8ff', '#9a5aff'])
        mb.box(M['frame'], (x, y, z + 0.28), (0.8, 0.06, 0.5)); mb.box(E_(c, 3.0), (x, y - 0.035, z + 0.28), (0.74, 0.02, 0.44))
    elif kind == 'boutique':
        c = rnd.choice(['#c43a3a', '#2a7a8a', '#d8a43a', '#4a3a8a'])
        mb.box(M_(c, 0.8), (x, y, z + 1.2), (0.45, 0.22, 0.6)); mb.box(M_('#1c2a4a', 0.8), (x, y, z + 0.5), (0.3, 0.2, 0.8)); mb.sphere(M_('#d8d2c8', 0.6), (x, y, z + 1.72), 0.1)
    elif kind == 'deli':
        c = rnd.choice(['#d63a2a', '#f2a22a', '#6fb83a', '#e8d03a'])
        mb.sphere(M_(c, 0.5), (x, y, z + 0.1), 0.08)
        mb.cyl(M_(rnd.choice(['#2f8a4a', '#d8902a', '#4a2a2a']), 0.2), (x + 0.2, y, z + 0.55), 0.05, 0.3)
    elif kind == 'pawn':
        mb.box(M['gold'] if 'gold' in M else M_('#f2c94c', 0.2, 1.0), (x, y, z + 0.1), (0.2, 0.08, 0.2))
    else:
        mb.box(M_('#b82a3a', 0.5), (x, y, z + 0.5), (0.5, 0.3, 0.9))

def shopfront(mb, M, x0, w, kind, seed):
    """Planta baja 4.2 m: marco, vitrina con interior emisivo y productos, toldo, letrero neón, puerta."""
    rnd = random.Random(seed)
    sp = SHOPS[kind]
    H = 4.4
    y = WALL_Y
    # marco/zócalo
    mb.box(M['trimdark'], (x0 + 0.17, y - 0.15, H / 2), (0.34, 0.3, H)); mb.box(M['trimdark'], (x0 + w - 0.17, y - 0.15, H / 2), (0.34, 0.3, H))
    mb.box(M['trimdark'], (x0 + w / 2, y - 0.15, 3.7), (w, 0.3, 1.4))
    mb.box(M['brick_' + 'grey'], (x0 + w / 2, y + 2.0, 2.2), (w, 0.2, 4.4))            # fondo del local
    mb.box(M['brick_' + 'grey'], (x0 + 0.02, y + 1.0, 2.2), (0.12, 2.0, 4.4)); mb.box(M['brick_' + 'grey'], (x0 + w - 0.02, y + 1.0, 2.2), (0.12, 2.0, 4.4))
    mb.box(M_('#2a221c', 0.9), (x0 + w / 2, y + 1.0, 0.03), (w, 2.0, 0.06)); mb.box(M_('#1a1612', 0.9), (x0 + w / 2, y + 1.0, 4.37), (w, 2.0, 0.06))
    # vitrina
    ww = w - 1.5
    wx = x0 + 0.35 + ww / 2
    wz0, wz1 = 0.6, 3.0
    mb.box(M['stone'], (wx, y - 0.2, 0.3), (ww + 0.3, 0.4, 0.6))                                   # zócalo
    mb.box(M['glass'], (wx, y - 0.32, (wz0 + wz1) / 2), (ww, 0.04, wz1 - wz0))
    # interior emisivo cálido + estantes
    mb.box(E_('#fff0cc', 14.0), (wx, y - 0.1, wz1 - 0.1), (ww - 0.4, 0.1, 0.05))
    for sz in (1.0, 1.7, 2.4):
        mb.box(M['frame'], (wx, y - 0.1, sz), (ww - 0.3, 0.3, 0.04))
        n = int((ww - 0.6) / 0.42)
        for i in range(n):
            product(mb, M, kind, wx - (ww - 0.6) / 2 + i * 0.42 + 0.2, y - 0.1, sz + 0.02, rnd)
    # marco de vitrina
    for fx in (wx - ww / 2, wx + ww / 2):
        mb.box(M['frame'], (fx, y - 0.34, (wz0 + wz1) / 2), (0.08, 0.1, wz1 - wz0))
    mb.box(M['frame'], (wx, y - 0.34, wz1), (ww + 0.08, 0.1, 0.08)); mb.box(M['frame'], (wx, y - 0.34, wz0), (ww + 0.08, 0.1, 0.08))
    # puerta
    dx = x0 + w - 0.65
    mb.box(M['frame'], (dx, y - 0.3, 1.5), (0.95, 0.12, 3.0))
    mb.box(M['glass'], (dx, y - 0.34, 1.5), (0.8, 0.04, 2.85))
    mb.box(E_(sp['glow'], 1.2), (dx, y + 0.6, 1.5), (0.75, 0.05, 2.8))
    mb.box(M_('#c8c8d0', 0.3, 1.0), (dx + 0.35, y - 0.4, 1.3), (0.03, 0.04, 0.4))
    mb.box(E_('#ff3a3a', 6.0), (dx, y - 0.4, 2.35), (0.35, 0.02, 0.14))                            # OPEN
    # toldo (rayas)
    nstr = int(w / 0.5)
    for i in range(nstr):
        c = sp['aw'][i % 2]
        mb.box(M_(c, 0.8), (x0 + (i + 0.5) * w / nstr, y - 0.75, 3.55), (w / nstr, 1.5, 0.05), rot=(0.42, 0, 0))
        mb.box(M_(c, 0.8), (x0 + (i + 0.5) * w / nstr, y - 1.38, 3.2), (w / nstr, 0.04, 0.25))
    # cartel neón
    sign = M_('#14121a', 0.6)
    mb.box(sign, (x0 + w / 2, y - 0.2, 4.75), (w - 0.3, 0.2, 0.85))
    area_light((x0 + w / 2, y - 0.7, 4.7), w * 0.8, sp['neon'], 40, rot=(math.pi / 2 + 0.1, 0, 0), sx=0.5)
    interior(mb, M, kind, x0, w, wx, ww, rnd, y)
    point_light((wx, y + 0.9, 2.7), sp['glow'], 260, 0.3)
    CITY_DATA['shops'].append(dict(kind=kind, name=sp['name'], x0=x0, w=w, window=[wx - ww / 2, wx + ww / 2], seed=seed, neon=sp['neon']))
    return dict(window=(wx - ww / 2, wx + ww / 2), center=wx)


def interior(mb, M, kind, x0, w, wx, ww, rnd, y):
    """Interior lleno de cosas: fondo con carteles, luces colgantes, mostrador y decoración propia de cada comercio."""
    from blender import detail as D
    ceil_z = 3.0
    for i in range(3):
        px = wx - ww / 2 + (i + 0.5) * ww / 3
        mb.cyl(E_('#fff0cc', 18.0), (px, y + 0.5, ceil_z - 0.25), 0.18, 0.06, seg=12)
        mb.cyl(M['frame'], (px, y + 0.5, ceil_z - 0.12), 0.01, 0.24, seg=6)
    mb.box(M_('#2a2420', 0.8), (wx, y + 1.1, 0.45), (ww - 0.2, 0.5, 0.9))                          # mostrador
    mb.box(M_('#6a5a48', 0.5), (wx, y + 1.1, 0.92), (ww - 0.15, 0.55, 0.06))
    mb.box(M_('#4a3c30', 0.9), (wx, y + 1.85, 1.9), (ww - 0.1, 0.06, 2.6))                           # pared de fondo
    n = max(2, int(ww / 1.1))
    for i in range(n):                                                                              # carteles/pósters
        led = D.image_material(f'led{rnd.randrange(6)}', D.TEXP[f'led{rnd.randrange(6)}'], 1.2, rough=0.5)
        D.uv_quad('poster', (wx - ww / 2 + (i + 0.5) * ww / n, y + 1.8, 2.0 + rnd.uniform(-0.1, 0.25)), 0.7, 0.9, led, rot=(math.pi / 2, 0, 0))
    if kind == 'electronics':
        for i in range(4):
            tv = D.image_material(f'tv{i % 4}', D.TEXP[f'tv{i % 4}'], 3.5, rough=0.3)
            D.uv_quad('tv', (wx - ww / 2 + (i + 0.5) * ww / 4, y + 0.9, 1.65 if i % 2 else 2.2), 0.62, 0.35, tv, rot=(math.pi / 2, 0, 0))
        mb.box(M['frame'], (wx - ww / 2 + 0.3, y + 0.2, 0.7), (0.4, 0.4, 0.9)); mb.box(M['frame'], (wx + ww / 2 - 0.3, y + 0.2, 0.7), (0.4, 0.4, 0.9))
    elif kind == 'boutique':
        for i in range(max(2, int(ww / 0.9))):
            mx = wx - ww / 2 + (i + 0.5) * ww / max(2, int(ww / 0.9))
            col = rnd.choice(['#7a3a32', '#2a5a64', '#a88a3a', '#3a3a5a', '#5a5a52'])
            mb.cyl(M_(col, 0.8), (mx, y + 0.05, 1.25), 0.2, 0.8, seg=12, r2=0.15); mb.sphere(M_('#cfc8bc', 0.5), (mx, y + 0.05, 1.8), 0.1)
            mb.cyl(M_('#2a2c34', 0.8), (mx, y + 0.05, 0.5), 0.14, 0.7, seg=10); mb.cyl(M['frame'], (mx, y + 0.05, 0.02), 0.2, 0.04, seg=12)
    elif kind == 'deli':
        for i in range(max(2, int(ww / 0.8))):
            fx = wx - ww / 2 + (i + 0.5) * ww / max(2, int(ww / 0.8))
            mb.box(M['wood'], (fx, y - 0.25, 0.3), (0.6, 0.45, 0.28))
            for k in range(6): mb.sphere(M_(rnd.choice(['#a83a2a', '#c88a2a', '#5a8a34', '#c8b034']), 0.5), (fx + rnd.uniform(-0.22, 0.22), y - 0.25 + rnd.uniform(-0.15, 0.15), 0.5), 0.085)
        for i in range(10): mb.cyl(M_('#7a3a30', 0.6), (wx - ww / 2 + 0.2 + i * (ww - 0.4) / 9, y + 0.1, 2.5), 0.045, 0.4, seg=8)
    elif kind == 'pawn':
        for i in range(3):
            gx = wx - ww / 2 + (i + 0.5) * ww / 3
            mb.box(M_('#6a3a1a', 0.35, 0.0, coat=0.8), (gx, y + 0.5, 1.5), (0.35, 0.05, 0.6)); mb.cyl(M_('#6a3a1a', 0.35), (gx, y + 0.5, 1.95), 0.025, 0.5, seg=8)
        for i in range(5): mb.cyl(M['gold'], (wx - ww / 2 + 0.3 + i * 0.5, y + 0.1, 2.2), 0.012, 0.5, seg=6)
    elif kind == 'barber':
        for i in range(2):
            bx = wx - ww / 2 + (i + 0.5) * ww / 2
            mb.cyl(M_('#1a1a1e', 0.4), (bx, y + 0.15, 0.5), 0.3, 0.12, seg=14); mb.box(M_('#7a2a2a', 0.45, 0.0, coat=0.5), (bx, y + 0.15, 0.85), (0.5, 0.5, 0.18)); mb.box(M_('#7a2a2a', 0.45), (bx, y + 0.4, 1.25), (0.5, 0.12, 0.7))
            mb.box(M_('#c8d4dc', 0.05, 0.9), (bx, y + 0.85, 1.7), (0.7, 0.04, 0.9))
    else:  # sneakers
        for i in range(max(2, int(ww / 0.7))):
            mb.box(M_('#d8d4c8', 0.6), (wx - ww / 2 + (i + 0.5) * ww / max(2, int(ww / 0.7)), y + 0.1, 0.55), (0.28, 0.28, 0.22))

def building_left(mb, M, x0, w, h, pal, kind, seed, tank=False):
    rnd = random.Random(seed)
    top = h
    mb.box(M['brick_' + pal], (x0 + w / 2, WALL_Y + 0.5, (top + 4.4) / 2), (w, 1.0, top - 4.4))
    shopfront(mb, M, x0, w, kind, seed)
    # separación y cornisas
    mb.box(M['trim'], (x0 + w / 2, WALL_Y - 0.25, 4.4), (w + 0.2, 0.5, 0.25))
    mb.box(M['trim'], (x0 + w / 2, WALL_Y - 0.35, top), (w + 0.5, 0.8, 0.5))
    for i in range(int(w / 0.5)):
        mb.box(M['trim'], (x0 + 0.25 + i * 0.5, WALL_Y - 0.45, top - 0.35), (0.3, 0.15, 0.3))
    mb.box(M['trim'], (x0 + 0.15, WALL_Y - 0.12, top / 2), (0.3, 0.24, top)); mb.box(M['trim'], (x0 + w - 0.15, WALL_Y - 0.12, top / 2), (0.3, 0.24, top))
    nfl = facade_windows(mb, M, x0 + 0.5, w - 1.0, WALL_Y, 5.6, top - 1.0, rnd, +1)
    if w > 5.2 and nfl >= 2 and rnd.random() < 0.8:
        fire_escape(mb, M, x0 + w * rnd.uniform(0.35, 0.65), WALL_Y, 5.6, min(nfl, 4), +1)
    if tank:
        water_tank(mb, M, x0 + w * 0.5, WALL_Y + 3.0, top)
    CITY_DATA['buildings_left'].append(dict(x0=x0, w=w, h=h, pal=pal, kind=kind, seed=seed))

def building_right(mb, M, x0, w, h, pal, seed):
    rnd = random.Random(seed)
    y = OPP_Y
    mb.box(M['brick_' + pal], (x0 + w / 2, y - 0.5, h / 2), (w, 1.0, h))
    mb.box(M['trim'], (x0 + w / 2, y + 0.35, h), (w + 0.5, 0.8, 0.5))
    mb.box(M['trim'], (x0 + w / 2, y + 0.25, 4.2), (w + 0.2, 0.5, 0.25))
    # planta baja con persiana/escaparate oscuro
    ncol = max(2, int(w // 3))
    for c in range(ncol):
        xc = x0 + (c + 0.5) * w / ncol
        mb.box(M['frame'], (xc, y + 0.05, 1.8), (w / ncol * 0.8, 0.1, 2.8))
        mb.box(E_('#ffcf80', 2.0) if rnd.random() < 0.4 else M['win_dark'], (xc, y + 0.1, 1.8), (w / ncol * 0.72, 0.04, 2.6))
    nfl = facade_windows(mb, M, x0 + 0.4, w - 0.8, y, 4.8, h - 1.0, rnd, -1, lit_ratio=0.3)
    if w > 5 and nfl >= 2 and rnd.random() < 0.6:
        fire_escape(mb, M, x0 + w * 0.5, y, 4.8, min(nfl, 4), -1)
    CITY_DATA['buildings_right'].append(dict(x0=x0, w=w, h=h, pal=pal, seed=seed))

# ------------------------------------------------------------------ mobiliario
def lamp(mb, M, x, y, seed=0, h=5.2):
    mb.cyl(M['lamp'], (x, y, 0.35), 0.2, 0.7, seg=12); mb.cyl(M['lamp'], (x, y, 0.9), 0.14, 0.3, seg=12)
    mb.cyl(M['lamp'], (x, y, h / 2), 0.065, h, seg=12)
    mb.cyl(M['lamp'], (x, y, h + 0.1), 0.12, 0.25, seg=12)
    mb.sphere(M['lamp_glow'], (x, y, h + 0.55), 0.26, seg=16, sz=1.15)
    mb.cyl(M['lamp'], (x, y, h + 0.95), 0.34, 0.06, seg=16, r2=0.05)
    mb.sphere(M['lamp'], (x, y, h + 1.05), 0.06)
    point_light((x, y, h + 0.5), '#ffd890', 900, 0.25)
    CITY_DATA['lamps'].append((x, y))

def hydrant(mb, M, x, y):
    mb.cyl(M['hydrant'], (x, y, 0.3), 0.14, 0.6, seg=12); mb.sphere(M['hydrant'], (x, y, 0.65), 0.14)
    mb.cyl(M['hydrant'], (x + 0.0, y, 0.45), 0.09, 0.45, axis='Y', seg=10); mb.cyl(M['frame'], (x, y, 0.05), 0.17, 0.1, seg=12)

def trash_bin(mb, M, x, y, rnd):
    mb.cyl(M['bin'], (x, y, 0.45), 0.28, 0.9, seg=16, r2=0.25)
    mb.cyl(M_('#59696a', 0.5, 0.5), (x, y, 0.93), 0.31, 0.06, seg=16)
    for i in range(5):
        mb.sphere(M_(rnd.choice(['#e8e0cc', '#2a2a30', '#d8c07a', '#6a9aa8']), 0.8), (x + rnd.uniform(-0.15, 0.15), y + rnd.uniform(-0.15, 0.15), 1.0 + rnd.random() * 0.12), 0.1)

def mailbox(mb, M, x, y):
    mb.box(M['iron'], (x, y, 0.45), (0.1, 0.1, 0.9)); mb.box(M['mail'], (x, y, 1.15), (0.55, 0.5, 0.6)); mb.cyl(M['mail'], (x, y, 1.45), 0.26, 0.5, axis='Y', seg=16)

def bollard(mb, M, x, y):
    mb.cyl(M['lamp'], (x, y, 0.4), 0.1, 0.8, seg=12); mb.cyl(M['yellow_line'], (x, y, 0.55), 0.102, 0.08, seg=12)

def tree(mb, M, x, y, seed, h=6.2):
    rnd = random.Random(seed)
    mb.box(M['stone'], (x, y, 0.07), (1.2, 1.2, 0.14))
    mb.cyl(M['tree_trunk'], (x, y, h * 0.4), 0.2, h * 0.8, seg=10, r2=0.13)
    for ang, ln in ((-0.8, 1.9), (0.7, 2.0), (0.0, 1.5), (2.4, 1.6), (-2.3, 1.8)):
        mb.cyl(M['tree_trunk'], (x + math.cos(ang) * ln * 0.4, y + math.sin(ang) * ln * 0.4, h * 0.85 + ln * 0.2), 0.08, ln, axis='X' if abs(math.cos(ang)) > 0.5 else 'Y', seg=6)
    for i in range(46):
        a = rnd.random() * math.tau; r = (rnd.random() ** 0.6) * 2.4
        zz = h * 0.88 + rnd.uniform(-0.6, 1.8) * (1 - r / 3.0)
        mat = M['leaf1'] if zz < h * 0.95 else (M['leaf2'] if rnd.random() < 0.6 else M['leaf3'])
        mb.sphere(mat, (x + math.cos(a) * r, y + math.sin(a) * r * 0.9, zz), rnd.uniform(0.45, 0.85), seg=8)
    CITY_DATA['trees'].append((x, y))

def traffic_light(mb, M, x, y, red=True):
    mb.cyl(M['iron'], (x, y, 2.2), 0.06, 4.4, seg=8); mb.box(M['iron'], (x + 1.4, y, 4.3), (2.8, 0.1, 0.1))
    mb.box(M['frame'], (x + 2.5, y, 4.0), (0.35, 0.3, 1.0))
    mb.sphere(E_('#ff2a2a', 30.0) if red else M['frame'], (x + 2.5, y - 0.17, 4.3), 0.1)
    mb.sphere(M['frame'], (x + 2.5, y - 0.17, 4.0), 0.1); mb.sphere(E_('#2aff6a', 30.0) if not red else M['frame'], (x + 2.5, y - 0.17, 3.7), 0.1)
    point_light((x + 2.5, y - 0.4, 4.3), '#ff3a3a' if red else '#3aff6a', 200, 0.1)

# ------------------------------------------------------------------ vehículos
CAR_SPECS = {
    'taxi':  dict(L=4.7, W=1.85, H=1.45, color='#f2c21a', cab=(0.1, 0.55)),
    'sedan': dict(L=4.6, W=1.8, H=1.42, color='#7a94a8', cab=(0.1, 0.55)),
    'suv':   dict(L=4.9, W=2.0, H=1.8, color='#2a2f38', cab=(0.0, 0.75)),
    'van':   dict(L=5.4, W=2.0, H=2.2, color='#d8d0c0', cab=(0.25, 0.4)),
}
def build_car(kind, color=None):
    sp = CAR_SPECS[kind]
    L, W, H = sp['L'], sp['W'], sp['H']
    color = color or sp['color']
    root = bpy.data.objects.new(f'car_{kind}', None); bpy.context.scene.collection.objects.link(root)
    body_m = principled(f'car_{color}', color, rough=0.28, metal=0.5, coat=1.0, spec=0.6)
    gl = principled('car_glass', '#16222c', rough=0.03, metal=0.3, spec=1.0, coat=1.0)
    mb = MB('car')
    mb.box(body_m, (0, 0, 0.62), (L, W, 0.62))
    cab_len = L * sp['cab'][1]
    mb.box(body_m, (-L * 0.05 + sp['cab'][0], 0, 0.62 + (H - 0.62) / 2 + 0.2), (cab_len, W * 0.88, H - 0.72))
    mb.box(gl, (-L * 0.05 + sp['cab'][0], 0, 0.62 + (H - 0.62) / 2 + 0.25), (cab_len + 0.02, W * 0.9, H - 0.95))
    mb.box(M_('#0c0a12', 0.5), (0, 0, 0.35), (L * 0.98, W * 0.98, 0.25))
    mb.box(E_('#fff1c8', 14.0), (L / 2 - 0.02, W * 0.33, 0.78), (0.05, 0.3, 0.14)); mb.box(E_('#fff1c8', 14.0), (L / 2 - 0.02, -W * 0.33, 0.78), (0.05, 0.3, 0.14))
    tl = E_('#ff2a2a', 6.0)
    mb.box(tl, (-L / 2 + 0.02, W * 0.35, 0.82), (0.05, 0.3, 0.14)); mb.box(tl, (-L / 2 + 0.02, -W * 0.35, 0.82), (0.05, 0.3, 0.14))
    mb.box(M_('#e8e6d8', 0.5), (-L / 2 - 0.01, 0, 0.55), (0.02, 0.5, 0.12))
    if kind == 'taxi':
        mb.box(E_('#f2e6a8', 4.0), (0, 0, H + 0.2), (0.65, 0.22, 0.18))
        for i in range(10):
            mb.box(M_('#14121a', 0.8), (-L * 0.4 + i * L * 0.08, W / 2 + 0.005, 0.72 + (i % 2) * 0.11), (L * 0.04, 0.01, 0.11))
    objs = mb.finish(smooth=False)
    for o in objs:
        bm_ = o.modifiers.new('bev', 'BEVEL'); bm_.width = 0.07; bm_.segments = 2
        o.parent = root
    wheels = []
    wm = M_('#121216', 0.8); rm = M_('#aab0bc', 0.25, 1.0)
    for sx in (-L * 0.33, L * 0.33):
        for sy in (-W / 2 + 0.05, W / 2 - 0.05):
            wb = MB('wheel'); wb.cyl(wm, (0, 0, 0), 0.34, 0.24, axis='Y', seg=24); wb.cyl(rm, (0, sy / abs(sy) * 0.0, 0), 0.2, 0.26, axis='Y', seg=12)
            wo = wb.finish(smooth=True)
            w0 = bpy.data.objects.new('wheel', None); bpy.context.scene.collection.objects.link(w0)
            for o in wo: o.parent = w0
            w0.parent = root; w0.location = (sx, sy, 0.34); wheels.append(w0)
    root['wheels'] = [w.name for w in wheels]
    root['L'] = L
    return root

def set_car(root, x, y, face=1, wheel_rot=0.0):
    root.location = (x, y, 0.0)
    root.rotation_euler = (0, 0, 0 if face > 0 else math.pi)
    for n in root['wheels']:
        bpy.data.objects[n].rotation_euler = (0, wheel_rot, 0)

# ------------------------------------------------------------------ mundo completo
def build_city(seed=7):
    M = city_materials()
    M['gold'] = principled('gold', '#f2c94c', rough=0.2, metal=1.0)
    rnd = random.Random(seed)
    sc = bpy.context.scene
    # suelo
    mbg = MB('ground')
    mbg.box(M['sidewalk'], ((X0 + X1) / 2, (WALL_Y + CURB_Y) / 2, -0.08), (X1 - X0, WALL_Y - CURB_Y, 0.16))
    mbg.box(M['stone'], ((X0 + X1) / 2, CURB_Y - 0.1, -0.02), (X1 - X0, 0.22, 0.2))
    mbg.box(M['asphalt'], ((X0 + X1) / 2, (CURB_Y + OPP_Y + 3.2) / 2, -0.12), (X1 - X0, -CURB_Y + OPP_Y + 3.2 + 0.0 if False else (CURB_Y - (OPP_Y + 3.2)), 0.2))
    mbg.box(M['sidewalk'], ((X0 + X1) / 2, OPP_Y + 1.6, -0.08), (X1 - X0, 3.2, 0.16))
    # líneas de calzada
    for yy in (-5.65, -5.45):
        mbg.box(M['yellow_line'], ((X0 + X1) / 2, yy, -0.015), (X1 - X0, 0.09, 0.01))
    for i in range(int((X1 - X0) / 4)):
        mbg.box(M['white'], (X0 + i * 4 + 1, -3.4, -0.015), (2.0, 0.12, 0.01)); mbg.box(M['white'], (X0 + i * 4 + 1, -8.0, -0.015), (2.0, 0.12, 0.01))
    for i in range(12):                                               # paso peatonal
        mbg.box(M['white'], (31.0, -1.8 - i * 0.78, -0.01), (3.4, 0.4, 0.012))
    mbg.finish()
    # fachadas izquierda (tiendas)
    mbl = MB('left'); mbr = MB('right')
    pals = list(PALS.keys())
    x = 0.0
    i = 0
    while x < X1:
        w = 4.0 if i < 3 else rnd.choice([4.0, 4.6, 5.2, 6.0])
        kind = ['sneakers', 'electronics', 'boutique'][i] if i < 3 else KINDS[(i + 2) % len(KINDS)]
        h = rnd.choice([16, 19, 22, 26, 30])
        building_left(mbl, M, x, w, h, pals[(i * 3) % len(pals)], kind, 100 + i, tank=(rnd.random() < 0.25))
        x += w
        i += 1
    x = 0.0
    j = 0
    while x > X0 - 5:
        w = rnd.choice([4.0, 4.6, 5.2])
        x -= w
        building_left(mbl, M, x, w, rnd.choice([16, 20, 24]), pals[(j * 5 + 2) % len(pals)], ['deli', 'pawn', 'barber'][j % 3] if j < 3 else KINDS[(j + 3) % len(KINDS)], 300 + j)
        j += 1
    for o in mbl.finish() if False else []:
        pass
    # fachadas opuestas
    x = X0 - 5; k = 0
    while x < X1:
        w = rnd.choice([6.0, 7.5, 9.0, 11.0])
        building_right(mbr, M, x, w, rnd.choice([18, 22, 28, 34, 40]), pals[(k * 2 + 1) % len(pals)], 500 + k)
        x += w; k += 1
    mbl.finish(); mbr.finish()
    # mobiliario
    mp = MB('props')
    for lx in range(-18, 150, 14):
        lamp(mp, M, lx + 3.0, CURB_Y + 0.5, lx)
    for lx in range(-14, 150, 14):
        lamp(mp, M, lx, OPP_Y + 3.0, lx + 1)
    for hx_ in (-3.0, 12.5, 33.0):
        hydrant(mp, M, hx_, CURB_Y + 0.55)
    for tx, sd in ((-0.9, 1), (11.0, 2), (27.0, 3)):
        trash_bin(mp, M, tx, 3.2, random.Random(sd))
    mailbox(mp, M, 14.5, CURB_Y + 0.7)
    for bx in (6.8, 7.4, 20.0, 20.6):
        bollard(mp, M, bx, CURB_Y + 0.4)
    traffic_light(mp, M, 29.0, CURB_Y + 0.4, True)
    mp.finish(smooth=False)
    from blender import detail
    detail.add_all(M, rnd)
    # rascacielos de fondo con bruma
    mt = MB('towers')
    rr = random.Random(11)
    for i in range(90):
        tx = X1 + 20 + rr.uniform(0, 260); ty_ = rr.uniform(-110, 70)
        if abs(ty_ + 4) < 20: ty_ += 40 * (1 if ty_ >= -4 else -1)
        tw, td, th = rr.uniform(14, 34), rr.uniform(14, 30), rr.uniform(60, 200)
        mt.box(M['tower'], (tx, ty_, th / 2), (tw, td, th))
        for fl in range(int(th // 4)):
            if rr.random() < 0.7:
                mt.box(E_(rr.choice(['#ffd890', '#ffe8b8', '#ffcf7a']), 2.0), (tx - tw / 2 - 0.02, ty_, fl * 4 + 2), (0.05, td * 0.8, 1.2))
    mt.finish()
    # puente tipo Brooklyn sobre la avenida lejana
    mbg2 = MB('bridge')
    bx = 118.0
    for ty_ in (-17.0, 7.0):
        mbg2.box(M['stone'], (bx, ty_, 22), (7.0, 6.0, 44))
        for ay in (-1.6, 1.6):
            mbg2.box(M['win_dark'], (bx - 3.6, ty_ + ay, 14), (0.3, 1.8, 10))
    mbg2.box(M['rust'], (bx, -5.0, 31), (6.0, 36.0, 1.6))                    # tablero elevado
    for i in range(60):
        yy = -22 + i * 0.7
        mbg2.box(M['iron'], (bx, yy, 31 - 4), (0.12, 0.1, 6))
    for dy in (-17.0 + 3.5, 7.0 - 3.5):
        for k in range(40):
            t = k / 39
            mbg2.box(M['iron'], (bx, dy + (-5.0 - dy) * t * 0.0 - (k - 20) * 0.9 * (1 if dy < 0 else 1), 44 - 14 * (1 - (2 * t - 1) ** 2) * 0 - 8 * (1 - abs(2 * t - 1)) ), (0.15, 0.15, 0.15))
    mbg2.finish()
    return M
