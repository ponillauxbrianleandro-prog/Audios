"""
world/scene.py -- Compositor de un frame: fondo con paralaje + plano de calle en perspectiva
+ héroe, peatones, tráfico, FX, polvo; luego revelado (engine/post.py).
"""
import math
from engine.core import *
from engine.post import grade
from world.street import *
from assets.character import draw_character, Rig
from assets.fx import Litter, dust, steam, chimney_smoke, pigeon, pigeon_fly
from assets.props import lamp_post, tree, wires
from assets.vehicles import car
from anim import controller as ctl

class Scene:
    def __init__(self):
        self.world = World()
        self.litter = Litter(n=40, seed=5)
        self.rig = Rig()
        self.npc_rigs = [Rig(n["params"]) for n in ctl.NPCS]

    def draw(self, cv, t):
        w = self.world
        hs = ctl.hero_state(t)
        cam = ctl.camera_x(t)
        shk = ctl.camera_shake(t, hs["speed"])
        w.draw_bg(cv, cam, t)
        cv.save()
        cv.concat(w.matrix(cam, shk))
        w.draw_street_img(cv)
        w.draw_shop_dynamics(cv, cam, t)
        # humo de chimenea / tanque de agua en azoteas
        # peatones de fondo
        for n, rg in zip(ctl.NPCS, self.npc_rigs):
            x, pose = ctl.npc_pose(n, t)
            if cam - 300 < x < cam + DW + 300:
                draw_character(cv, x, n["y"], pose, shadow=True, rig=rg_scale(rg, n["scale"]))
        # palomas
        pigeon(cv, 1320, 790, t, 1)
        pigeon(cv, 1360, 796, t, 2)
        # héroe
        draw_character(cv, hs["x"], hs["y"], hs["pose"], shadow=True, rig=rg_scale(self.rig, 1.08))
        w.draw_curbside_img(cv)
        for lx in LAMPS:
            lamp_post(cv, lx, 866, 560, True, t, 1.15)
        for tx, sd in TREES:
            tree(cv, tx, 866, 760, t, sd, s=1.05)
        steam(cv, 900, 806, t, 1, 1.0)
        steam(cv, 3000, 806, t, 2, 0.9)
        self.litter.draw(cv, t, cam)
        # tráfico: carril lejano primero
        for lane in ("far", "near"):
            for c in ctl.CARS:
                if c["lane"] != lane:
                    continue
                st = ctl.car_state(c, t)
                gy = 1062 if lane == "far" else 1235
                rot = st["x"] * 0.03
                car(cv, st["x"], gy, c["kind"], c["color"], c["scale"] * (1.0 if lane == "far" else 1.0), c["face"], rot,
                    st["brake"], st["honk"], t, seed=hash(c["kind"]) % 99)
        # cables aéreos
        wires(cv, [(0, 120), (900, 168), (1800, 128), (2800, 176), (3700, 130), (4300, 160)], t=t, sag=0.05, w=2.4)
        wires(cv, [(0, 200), (1100, 250), (2200, 214), (3300, 258), (4300, 222)], t=t + 1, sag=0.07, w=2.0)
        cv.restore()
        dust(cv, t, cam)

def rg_scale(rig, k):
    rig.k = k * rig.p["height"] / 420.0
    return rig

def render_frame(scene, t, frame_idx=0, post=True):
    surf, cv = new_surface(DW, DH)
    cv.clear(skia.ColorBLACK)
    scene.draw(cv, t)
    arr = surf_to_np(surf)[..., :3]
    if post:
        arr = grade(arr, frame_idx)
    return arr
