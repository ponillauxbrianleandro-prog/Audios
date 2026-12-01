"""
blender/make_film.py -- Arma la escena 3D completa y renderiza los frames (pasadas EXR: beauty, depth, normal).
Uso:  python blender/make_film.py --still 3.0 [--res 960 540 --spp 24]
      python blender/make_film.py --frames 0 299 [--out DIR]   (rango de frames, 30 fps)
Luego:  python compositor/stylize.py  (repinta cada frame) y  ffmpeg.
"""
import sys, os, math, time, argparse, json
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import bpy
from mathutils import Vector, Euler
from blender.common import *
from blender import city
from blender.hero import Hero, S
from anim import controller as ctl

# guion v2: las paradas coinciden con las vitrinas 3D
ctl.SEG[0] = (0.0, 2.0, 'walk', dict(x1=1010.0))
ctl.SEG[4] = (4.6, 7.6, 'walk', dict(x1=1940.0))
ctl.SEG[8] = (9.7, 10.1, 'walk', dict(x1=2030.0))
X_OFF = -0.285
HERO_Y = 2.35

def hero_world(t):
    hs = ctl.hero_state(t)
    return hs, (hs['x'] - 560.0) * S + X_OFF

# --- cámara 3ª persona con resorte
_cam = {}
def cam_track():
    if _cam: return _cam['t']
    n = 10.2 * 120
    pos = Vector((-3.6, 1.0, 1.7)); tgt = Vector((2.0, 2.4, 1.4)); vp = Vector(); vt = Vector()
    out = []
    for i in range(int(n) + 2):
        t = i / 120.0
        hs, hx = hero_world(t)
        yaw = hs['pose'].get('yaw', 0.0)
        f = max(0.0, min(1.0, yaw / 76.0))
        want_p = Vector((hx - 5.0 + 1.4 * f, HERO_Y - 4.6 - 0.5 * f, 2.2 - 0.3 * f))
        want_t = Vector((hx + 11.0 - 8.6 * f, HERO_Y - 2.0 + 2.6 * f, 2.3 - 0.8 * f))
        wn = 3.0
        for (cur, vel, want) in ((pos, vp, want_p), (tgt, vt, want_t)):
            acc = (want - cur) * wn * wn - vel * 2 * wn
            vel += acc / 120.0; cur += vel / 120.0
        out.append((pos.copy(), tgt.copy()))
    _cam['t'] = out
    return out

def cam_at(t):
    tr = cam_track(); i = min(int(t * 120), len(tr) - 2)
    p, g = tr[i]
    hs, hx = hero_world(t)
    sh = Vector((math.sin(t * 0.9) * 0.012 + math.sin(t * 2.3) * 0.006,
                 math.sin(t * 1.3) * 0.01, math.sin(t * 1.1 + 1) * 0.012 + math.sin(t * 7.4) * 0.012 * min(1, hs['speed'] / ctl.VMAX)))
    return p + sh, g + sh * 0.5

# --- tráfico (metros)
CARS = [
    dict(kind='taxi',  y=-3.0, x0=15.0, vx=lambda t: 1.6 - 1.4 * ctl.ease((t - 4.2) / 1.0) + 1.0 * ctl.ease((t - 6.4) / 1.2), face=1, honk=[(5.35, 5.85), (6.15, 6.45)]),
    dict(kind='suv',   y=-8.3, x0=48.0, vx=lambda t: -5.0, face=-1, honk=[]),
    dict(kind='van',   y=-3.1, x0=28.0, vx=lambda t: 1.0 + 0.8 * ctl.ease((t - 5) / 1.5), face=1, honk=[(3.0, 3.35)]),
    dict(kind='sedan', y=-8.4, x0=30.0, vx=lambda t: -3.4, face=-1, honk=[]),
    dict(kind='taxi',  y=-3.2, x0=-6.0, vx=lambda t: 3.2, face=1, honk=[(7.9, 8.4)]),
]
_car_cache = {}
def car_x(i, t):
    c = CARS[i]
    if i not in _car_cache:
        xs = [c['x0']]; dt = 1 / 120
        for k in range(1, int(10.4 / dt) + 2): xs.append(xs[-1] + c['vx'](k * dt) * dt)
        _car_cache[i] = xs
    xs = _car_cache[i]; f = t * 120; k = min(int(f), len(xs) - 2)
    return xs[k] * (1 - (f - k)) + xs[k + 1] * (f - k)

NPCS = [
    dict(x0=9.5, y=3.0, v=-0.5, params=dict(jacket='#2a6f86', jeans='#3a3a44', shirt='#d8d0c0', hair_root='#2a1a14', hair_tip='#2a1a14', skin='#8a5a3a', quiff=0.0, glasses=False, chain_on=False), ph=0.0),
    dict(x0=-6.0, y=3.3, v=0.55, params=dict(jacket='#a83a4a', jeans='#1f2a44', shirt='#e8e0d0', hair_root='#3a2a20', hair_tip='#6a4a30', skin='#f0c8a0', quiff=0.0, glasses=False, chain_on=False), ph=1.2),
    dict(x0=15.0, y=3.4, v=-0.45, params=dict(jacket='#d8a82a', jeans='#4a4a52', shirt='#2a2a30', hair_root='#1a1210', hair_tip='#1a1210', skin='#5a3a28', quiff=0.0, glasses=True, chain_on=False), ph=2.4),
    dict(x0=3.0, y=-0.4, v=0.6, params=dict(jacket='#5a7a4a', jeans='#6a6a74', shirt='#c8c0b0', hair_root='#c8a05a', hair_tip='#c8a05a', skin='#e8b890', quiff=0.0, glasses=False, chain_on=False), ph=3.3),
]

class Film:
    def __init__(self, res=(960, 540), spp=24):
        self.sc = reset(res, spp)
        sc = self.sc
        sc.view_settings.exposure = -0.1
        # cielo físico: sol bajo delante-izquierda -> contraluz dorado como la ref. 3d_1
        az, el = math.radians(38), math.radians(9)
        sd = Vector((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)))
        w = sky_world(9, 0, 1.2)
        try:
            for n in w.node_tree.nodes:
                if n.type == 'TEX_SKY':
                    n.sun_rotation = math.atan2(sd.x, sd.y) if False else (math.pi / 2 - az); n.sun_elevation = el
        except Exception as e:
            print('sun', e)
        ld = bpy.data.lights.new('Sun', 'SUN'); ld.energy = 6.0; ld.color = hexc('#ffb878')[:3]; ld.angle = math.radians(1.6)
        sun = bpy.data.objects.new('Sun', ld); sun.rotation_euler = sd.to_track_quat('Z', 'Y').to_euler(); sc.collection.objects.link(sun)
        self.M = city.build_city()
        self.hero = Hero(dict(jacket='#4e2e1a', jacket_rib='#2a2420', jeans='#2a3a56', shirt='#6a3a30', hair_root='#bfa06a', hair_tip='#7a4a30', skin='#c89070', boots='#6a4228'))
        self.npcs = []
        for n in NPCS:
            self.npcs.append((n, Hero(n['params'], tag=f"n{len(self.npcs)}_")))
        self.cars = [city.build_car(c['kind']) for c in CARS]
        cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
        cam.data.lens = 22; cam.data.clip_end = 1500
        cam.data.dof.use_dof = True; cam.data.dof.aperture_fstop = 5.6
        self.cam = cam
        self.fx = self._build_fx()
        self._passes()

    def _build_fx(self):
        import random
        rnd = random.Random(4)
        objs = []
        dm = emission_material('dust', '#fff0cc', 6.0)
        for i in range(70):
            bpy.ops.mesh.primitive_ico_sphere_add(radius=0.012, subdivisions=1); o = bpy.context.object; o.data.materials.append(dm)
            objs.append(('dust', o, rnd.uniform(-4, 14), rnd.uniform(-3, 5), rnd.uniform(0.3, 3.2), rnd.random() * 6.28, rnd.uniform(0.3, 1.0)))
        pm = principled('paper', '#e8e0cc', rough=0.8)
        for i in range(14):
            bpy.ops.mesh.primitive_plane_add(size=0.2); o = bpy.context.object; o.data.materials.append(pm); o.scale = (1, 0.7, 1)
            objs.append(('paper', o, rnd.uniform(-4, 18), rnd.uniform(-1.0, 3.5), 0.03, rnd.random() * 6.28, rnd.uniform(0.5, 1.4)))
        sm = principled('steam', '#e6e6f0', rough=1.0, alpha=0.10)
        for i in range(0):
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.4, segments=12, ring_count=8); o = bpy.context.object; o.data.materials.append(sm)
            objs.append(('steam', o, 11.0, -0.4, 0.0, i / 10.0, 1.0))
        return objs

    def _passes(self):
        sc = self.sc
        vl = sc.view_layers[0]
        vl.use_pass_z = True; vl.use_pass_normal = True; vl.use_pass_mist = True
        sc.world.mist_settings.start = 5; sc.world.mist_settings.depth = 220
        ng = bpy.data.node_groups.new('comp', 'CompositorNodeTree')
        sc.compositing_node_group = ng
        rl = ng.nodes.new('CompositorNodeRLayers')
        fo = ng.nodes.new('CompositorNodeOutputFile')
        self.fo = fo
        fo.format.file_format = 'OPEN_EXR_MULTILAYER'; fo.format.color_depth = '16'
        for nm, typ in (('beauty', 'RGBA'), ('depth', 'FLOAT'), ('normal', 'VECTOR'), ('mist', 'FLOAT')):
            fo.file_output_items.new(typ, nm)
        for nm, outn in (('beauty', 'Image'), ('depth', 'Depth'), ('normal', 'Normal'), ('mist', 'Mist')):
            ng.links.new(rl.outputs[outn], fo.inputs[nm])

    def set_time(self, t):
        hs, hx = hero_world(t)
        self.hero.pose(hs['pose'], hx, HERO_Y)
        for n, h in self.npcs:
            x = n['x0'] + n['v'] * t
            face = 0.0 if n['v'] > 0 else 180.0
            ph = abs(n['v']) * t / 0.52 * math.pi + n['ph']
            h.pose(dict(amp=0.75, phase=ph if n['v'] > 0 else -ph, yaw=face, lean=3.0, shoulder_twist=6), x, n['y'])
        for i, (c, car) in enumerate(zip(CARS, self.cars)):
            x = car_x(i, t)
            bump = 0.0
            for (a, b) in c['honk']:
                if a <= t <= b: bump = 0.015 * math.sin((t - a) * 40)
            city.set_car(car, x, c['y'], c['face'], -x / 0.34)
            car.location.z = bump
        for kind, o, x, y, z, ph, sp in self.fx:
            if kind == 'dust':
                o.location = ((x + t * 0.25 * sp + math.sin(t * 0.7 + ph) * 0.3) % 18 - 4, y + math.sin(t * 0.9 * sp + ph) * 0.3, 0.3 + (z + t * 0.05 * sp) % 3.0)
            elif kind == 'paper':
                from engine.core import wind
                o.location = (x + t * (0.6 + 0.6 * sp) + wind(t, x, ph) * 0.8, y + math.sin(t * 0.8 + ph) * 0.3, 0.05 + max(0, math.sin(t * 1.6 * sp + ph)) ** 2 * 0.5)
                o.rotation_euler = (math.sin(t * 5 * sp + ph) * 1.2, math.sin(t * 3 + ph), t * 2 * sp)
            else:
                u = (t * 0.3 + ph) % 1.0
                o.location = (x + u * 0.8, y, 0.1 + u * 3.2); o.scale = (1 + u * 2.2,) * 3
        p, g = cam_at(t)
        self.cam.location = p
        d = g - p
        self.cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
        # foco en el héroe
        self.cam.data.dof.focus_distance = (Vector((hx, HERO_Y, 1.3)) - p).length

    def render(self, t, outdir, idx):
        self.set_time(t)
        os.makedirs(outdir, exist_ok=True)
        self.fo.directory = outdir
        self.fo.file_name = f"f{idx:04d}_"
        t0 = time.time()
        bpy.ops.render.render(write_still=False)
        return time.time() - t0

if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--still', type=float); ap.add_argument('--frames', nargs=2, type=int)
    ap.add_argument('--res', nargs=2, type=int, default=[960, 540]); ap.add_argument('--spp', type=int, default=24)
    ap.add_argument('--out', default='/tmp/claude-0/frames'); ap.add_argument('--fps', type=float, default=30.0)
    a = ap.parse_args()
    f = Film(tuple(a.res), a.spp)
    if a.still is not None:
        dt = f.render(a.still, a.out, int(a.still * 30)); print('still', a.still, round(dt, 1), 's')
    if a.frames:
        for i in range(a.frames[0], a.frames[1] + 1):
            dt = f.render(i / a.fps, a.out, i); print('frame', i, round(dt, 1), 's', flush=True)
    json.dump(city.CITY_DATA, open(os.path.join(HERE, 'world_catalog_3d.json'), 'w'), indent=1, default=str)
