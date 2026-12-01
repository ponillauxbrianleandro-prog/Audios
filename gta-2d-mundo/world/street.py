"""
world/street.py -- "Calle comercial de Liberty Quay": mundo 2.5D persistente.
Capas estáticas pre-renderizadas (cache) + objetos dinámicos por frame.
El mundo es DATA: BUILDINGS / LAYOUT. Cambia o amplía la lista y se regenera idéntico.
"""
import math, random
import numpy as np
from engine.core import *
from assets.buildings import *
from assets.shops import shopfront, GROUND_H
from assets.props import *
from assets.vehicles import car

WORLD_W = 4300
WORLD_H = 1340
PS = 1.3              # supersampling de la capa de calle (la perspectiva amplía el lado cercano)
PERSP_K = 0.20
HORIZON_Y = 400
BASE_Y = 742           # línea de suelo de las fachadas
SIDE_Y0, SIDE_Y1 = 742, 868
CURB_Y = 868
ROAD_Y0 = 892

# ------------------------------------------------------------- datos del mundo
LAYOUT = [  # x, w, h, palette, shop kind, seed, extras
    dict(x=0,    w=560, h=760, pal="red_brick",    shop="deli",        seed=11, tank=False),
    dict(x=800,  w=660, h=840, pal="brownstone",   shop="sneakers",    seed=12, tank=True),
    dict(x=1500, w=700, h=720,  pal="yellow_brick", shop="electronics", seed=13, tank=False),
    dict(x=2520, w=620, h=880, pal="teal_brick",   shop="boutique",    seed=14, tank=True),
    dict(x=3180, w=660, h=700,  pal="mustard",      shop="pawn",        seed=15, tank=False),
    dict(x=3960, w=420, h=800, pal="grey_stone",   shop="barber",      seed=16, tank=False),
]
LAMPS = [420, 1500, 2640, 3700]
TREES = [(300, 8), (2060, 9), (2480, 10), (3420, 11)]
HYDRANTS = [660, 2200, 3560]
TRASH = [(690, 3), (2480, 5)]
MAILBOX = [1880]
NEWS = [300, 3060]
BOLLARDS = [1330, 1370, 2750, 2790]
BENCH = [2960]

SUN = (470, 330)

class World:
    def __init__(self):
        self.shops = []
        self.build()

    # --------------------------------------------------------- capas
    def build_sky(self):
        s, c = new_surface(DW, DH)
        g = lin((0, 0), (0, 760), [hx("#5f8ea0"), hx("#9ec3c4"), hx("#efd9a8"), hx("#ffc98a")], [0, 0.38, 0.78, 1.0])
        c.drawRect(skia.Rect.MakeWH(DW, DH), fill((0, 0, 0), shader=g))
        # nubes simplex (mancha alargada)
        rnd = random.Random(3)
        for i in range(26):
            cx = rnd.random() * DW * 1.1
            cy = 60 + rnd.random() * 380
            w = rnd.uniform(220, 560)
            h = rnd.uniform(26, 70)
            warm = cy / 460
            col_ = mix(hx("#e8f0ee"), hx("#ffd9a0"), warm)
            c.drawOval(skia.Rect.MakeXYWH(cx - w / 2, cy, w, h), fill(col_, rnd.uniform(0.25, 0.55), blur=h * 0.45))
        # sol bajo con halo
        glow(c, SUN[0], SUN[1], 760, hx("#ffd890"), 0.6, core=0.9)
        glow(c, SUN[0], SUN[1], 300, hx("#fff2c8"), 0.6)
        # rayos
        for a in range(-34, 70, 9):
            c.save(); c.translate(*SUN); c.rotate(a)
            p = poly([(0, 0), (-18, 1400), (18, 1400)])
            sh = skia.GradientShader.MakeLinear([skia.Point(0, 0), skia.Point(0, 1100)], [col(hx("#ffe6b0"), 0.12), col(hx("#ffe6b0"), 0)])
            pp = skia.Paint(AntiAlias=True); pp.setShader(sh); pp.setBlendMode(skia.BlendMode.kPlus)
            pp.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, 14))
            c.drawPath(p, pp)
            c.restore()
        self.sky = s.makeImageSnapshot()

    def build_far(self):
        W = int(DW + 4300 * 0.10 + 400)
        s, c = new_surface(W, DH)
        rnd = random.Random(21)
        x = -40
        while x < W:
            w = rnd.uniform(120, 230)
            h = rnd.uniform(380, 900)
            tower(c, x, 780, w, h, seed=int(x) + 1, tint=mix(hx("#8aa0b4"), hx("#c9b2a0"), rnd.random() * 0.5), lit=0.30)
            x += w * rnd.uniform(0.7, 1.05)
        fog_overlay(c, W, DH, hx("#c8d0c8"), 0.55)
        glow(c, SUN[0] + 100, SUN[1] + 20, 620, hx("#ffd89a"), 0.35)
        self.far = s.makeImageSnapshot()

    def build_mid(self):
        W = int(DW + 4300 * 0.28 + 400)
        s, c = new_surface(W, DH)
        rnd = random.Random(22)
        # puerto / grúas
        crane(c, 500, 780, 380)
        crane(c, 1760, 780, 440)
        bridge(c, 780, 360, 1500, 420, seed=3)
        x = -40
        while x < W:
            w = rnd.uniform(150, 280)
            h = rnd.uniform(240, 560)
            tower(c, x, 790, w, h, seed=int(x) + 7, tint=mix(hx("#6a7d8e"), hx("#9a8a82"), rnd.random() * 0.6), lit=0.38)
            x += w * rnd.uniform(0.85, 1.2)
        fog_overlay(c, W, DH, hx("#aab8b8"), 0.34)
        self.mid = s.makeImageSnapshot()

    def build_street(self):
        s, c = new_surface(WORLD_W, WORLD_H, scale=S * PS)
        for L in LAYOUT:
            ground = BASE_Y
            # fachada superior + planta baja
            brick_building(c, L["x"], ground, L["w"], L["h"], L["pal"], L["seed"], ground_h=GROUND_H, roof_tank=L["tank"])
            info = shopfront(c, L["x"], ground, L["w"], L["shop"], L["seed"] + 100, L["pal"])
            self.shops.append(info)
        # postes de cables y farolas traseras
        sidewalk(c, 0, WORLD_W, SIDE_Y0, SIDE_Y1, seed=5)
        curb(c, 0, WORLD_W, CURB_Y)
        road(c, 0, WORLD_W, ROAD_Y0, WORLD_H, seed=9)
        # sombra fría general sobre acera y calzada + parches de sol que entran por las calles transversales
        c.drawRect(skia.Rect.MakeLTRB(0, SIDE_Y0, WORLD_W, WORLD_H), fill(hx("#2a3a6a"), 0.20))
        for gx0, gx1 in ((560, 800), (2200, 2520), (3840, 3960), (1460, 1500), (3140, 3180)):
            sh_ = 330
            c.drawPath(poly([(gx0 + 30, SIDE_Y0), (gx1 + 30, SIDE_Y0), (gx1 + sh_, WORLD_H), (gx0 + sh_, WORLD_H)]),
                       fill(hx("#ffd890"), 0.34, blur=16, blend=skia.BlendMode.kPlus))
            c.drawPath(poly([(gx0 + 30, SIDE_Y0), (gx1 + 30, SIDE_Y0), (gx1 + sh_, WORLD_H), (gx0 + sh_, WORLD_H)]),
                       fill(hx("#ffb860"), 0.10, blur=30, blend=skia.BlendMode.kPlus))
        # gaps: calles transversales -> cruce peatonal
        for gx in (560, 2200, 3840):
            for i in range(0, 8):
                cv_x = gx + 20 + i * 30
        # manholes, grietas
        for mx in (900, 1900, 3000):
            manhole(c, mx, 805, 90)
        self.street = s.makeImageSnapshot()
        # guardar geometría para los demás módulos
        self.crosswalks = []

    def build(self):
        self.build_sky()
        self.build_far()
        self.build_mid()
        self.build_street()
        self.build_curbside()

    def build_curbside(self):
        """Mobiliario del bordillo (estático) en una capa transparente aparte."""
        s, c = new_surface(WORLD_W, WORLD_H, scale=S * PS)
        for x in HYDRANTS:
            hydrant(c, x, 862, 1.1)
        for x, sd in TRASH:
            trash_can(c, x, 862, 1.15, sd)
        for x in MAILBOX:
            mailbox(c, x, 862, 1.15)
        for x in NEWS:
            newspaper_box(c, x, 862, 1.1)
        for x in BOLLARDS:
            bollard(c, x, 866, 1.1)
        for x in BENCH:
            bench(c, x, 835, 1.0)
        traffic_light(c, 2270, 864, 450, phase=0)
        parking_meter(c, 1760, 866, 1.1)
        street_sign(c, 2290, 864, 400, "QUAY AV")
        self.curbside = s.makeImageSnapshot()

    # --------------------------------------------------------- perspectiva
    def matrix(self, cam_x, shake=(0.0, 0.0)):
        """Homografía: el plano de la calle fluye bajo una cámara oblicua (VP a la derecha)."""
        uc = cam_x + DW / 2
        k = PERSP_K / 1000.0
        T1 = np.array([[1, 0, -uc], [0, 1, -HORIZON_Y], [0, 0, 1.0]])
        Pm = np.array([[1, 0, 0], [0, 1, 0], [k, 0, 1.0]])
        T2 = np.array([[1, 0, DW / 2 + shake[0]], [0, 1, HORIZON_Y + shake[1]], [0, 0, 1.0]])
        M = T2 @ Pm @ T1
        M = M / M[2, 2]
        return skia.Matrix.MakeAll(M[0, 0], M[0, 1], M[0, 2], M[1, 0], M[1, 1], M[1, 2], M[2, 0], M[2, 1], M[2, 2])

    def draw_bg(self, cv, cam_x, t):
        cv.drawImage(self.sky, 0, 0)
        cv.drawImage(self.far, -cam_x * 0.10 - 40, 0)
        cv.drawImage(self.mid, -cam_x * 0.28 - 40, 0)
        hz = skia.Paint()
        hz.setShader(lin((0, 380), (0, 760), [(1, 0.92, 0.8, 0.0), (1, 0.88, 0.7, 0.38)]))
        cv.drawRect(skia.Rect.MakeLTRB(0, 380, DW, 760), hz)

    def draw_street_img(self, cv):
        src = skia.Rect.MakeWH(self.street.width(), self.street.height())
        dst = skia.Rect.MakeWH(WORLD_W, WORLD_H)
        cv.drawImageRect(self.street, src, dst, skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear), None)

    def draw_curbside_img(self, cv):
        src = skia.Rect.MakeWH(self.curbside.width(), self.curbside.height())
        dst = skia.Rect.MakeWH(WORLD_W, WORLD_H)
        cv.drawImageRect(self.curbside, src, dst, skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear), None)

    def draw_shop_dynamics(self, cv, cam_x, t):
        """Reflejos del vidrio que se desplazan con la cámara + parpadeo de neón (coords mundo)."""
        for sh in self.shops:
            wx, wy, ww, wh = sh["window"]
            if wx - cam_x > DW + 200 or wx + ww - cam_x < -200:
                continue
            cv.save()
            cv.clipRect(skia.Rect.MakeXYWH(wx, wy, ww, wh))
            off = (cam_x * 0.6) % 520 - 260
            for k in range(-1, 4):
                bx = wx + off + k * 260 + 130
                cv.drawPath(poly([(bx, wy), (bx + 44, wy), (bx - 60 + 44, wy + wh), (bx - 60, wy + wh)]), fill(hx("#e6f8ff"), 0.11, blend=skia.BlendMode.kPlus))
            cv.drawRect(skia.Rect.MakeXYWH(wx, wy, ww, wh * 0.22), fill(hx("#ffe0a0"), 0.10, blend=skia.BlendMode.kPlus))
            cv.restore()
            fl = 0.65 + 0.35 * (1 if (math.sin(t * 7 + sh["x"]) > -0.94) else 0.2)
            glow(cv, sh["x"] + sh["w"] / 2, BASE_Y - GROUND_H + 40, 380, hx(sh["neon"]), 0.22 * fl)
            cv.drawPath(poly([(wx - 20, BASE_Y + 4), (wx + ww + 20, BASE_Y + 4), (wx + ww + 110, SIDE_Y1 - 4), (wx - 110, SIDE_Y1 - 4)]),
                        fill(hx("#ffcf8a"), 0.14 * fl, blur=10, blend=skia.BlendMode.kPlus))
