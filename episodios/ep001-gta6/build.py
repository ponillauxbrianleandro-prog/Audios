#!/usr/bin/env python3
"""Render del short #1 (GTA 6: 3 formas de escapar de la cana). Todo por código: fondos pintados + sprites skia + post numpy.
Uso:
  python episodios/ep001-gta6/build.py still <t_seg> [escala] [salida.png]
  python episodios/ep001-gta6/build.py sheet [escala]            # hoja de contacto
  python episodios/ep001-gta6/build.py video [escala] [salida.mp4] # solo video (sin audio)
"""
import os, sys, math, time, copy, subprocess
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path[:0] = [ROOT, HERE]
import numpy as np, cv2, skia
from engine import backdrops as BKM
from engine.util import surface, hex2rgb
from engine.sprites import Look, Person, draw_car, draw_person, paint, lin, rad, P, S
from engine.plane import draw_plane
from engine import ui
import storyboard as SB
from storyboard import K, cue, TIM, FPS, T_END, SHOTS

W, H = 1080, 1920
SC = 1.0          # escala de salida (se fija por CLI)

# ------------------------------------------------------------------ utilidades escalares
def clamp(x, a=0.0, b=1.0): return a if x < a else b if x > b else x
def lerp(a, b, u): return a + (b - a) * u
def sstep(a, b, x):
    u = clamp((x - a) / (b - a)); return u * u * (3 - 2 * u)
def ease(u): return sstep(0, 1, u)
def eout(u): return 1 - (1 - clamp(u)) ** 3
def ein(u): return clamp(u) ** 3
def overshoot(u, k=1.7):
    u = clamp(u); return 1 + (k + 1) * (u - 1) ** 3 + k * (u - 1) ** 2
def kf(t, keys, f=ease):
    if t <= keys[0][0]: return keys[0][1]
    if t >= keys[-1][0]: return keys[-1][1]
    for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
        if t0 <= t <= t1:
            u = f((t - t0) / (t1 - t0))
            return tuple(lerp(a, b, u) for a, b in zip(v0, v1)) if isinstance(v0, tuple) else lerp(v0, v1, u)
def wob(t, seed=0.0):
    return (math.sin(t * 2.3 + seed) + 0.6 * math.sin(t * 5.1 + seed * 2.1) + 0.35 * math.sin(t * 9.7 + seed * 0.7)) / 1.95
def pscale(y): return 0.40 + 0.75 * (y - 960) / 960.0

PINK, TEAL, COP = "#d94a8c", "#2fb5c4", "#e9e6f2"
RED, BLUE = np.array(hex2rgb("#ff2a3a"), np.float32), np.array(hex2rgb("#2a6bff"), np.float32)
LOOKS = dict(
    hook=dict(key="#ffc07a", fill="#6a3fc0", rim="#ff6fb0", amb="#3a2060", side=-1),
    dull=dict(key="#cfd8ee", fill="#51607a", rim="#9fb0d0", amb="#2a3040", side=-1),
    night=dict(key="#ff7ac0", fill="#7a3fd0", rim="#5fe0ff", amb="#1a1040", side=1),
    golden=dict(key="#ffc070", fill="#7a4fc0", rim="#ff7a4a", amb="#3a2060", side=1),
    dusk=dict(key="#ff9a70", fill="#5a3fb0", rim="#ff5fa8", amb="#2a1450", side=-1),
    end=dict(key="#ffb890", fill="#6a3fc0", rim="#ff6fb0", amb="#3a2060", side=1),
)
def mk_look(name): return Look(**LOOKS[name])
def mix_look(a, b, u):
    L = copy.copy(a)
    for n in ("key", "fill", "rim", "amb"): setattr(L, n, getattr(a, n) * (1 - u) + getattr(b, n) * u)
    return L
def siren_look(lk, t, amt=0.8, hz=2.2):
    k = 0.5 + 0.5 * math.sin(2 * math.pi * hz * t); col = RED * (1 - k) + BLUE * k; L = copy.copy(lk)
    L.rim = col * amt + lk.rim * (1 - amt); L.key = lk.key * (1 - 0.4 * amt) + col * 0.4 * amt; return L

JASON = Person(skin="#b97b55", top="#e9e1d2", pants="#2b3a5e", shoes="#f2efe6", hair="#1a1210")

# ------------------------------------------------------------------ pequeños dibujos reutilizables
def driver_fn(duck=0.0, alpha=1.0, pony=False, col=(0.04, 0.02, 0.09)):
    def fn(c, L, h, s):
        hx = 0.06 * L; hy = -0.90 * h + duck * 0.65 * h
        c.drawOval(skia.Rect(hx - 0.05 * L, hy - 0.075 * L, hx + 0.05 * L, hy + 0.075 * L), paint(col, a=alpha))
        c.drawOval(skia.Rect(hx - 0.09 * L, hy + 0.06 * L, hx + 0.09 * L, hy + 0.24 * L), paint(col, a=alpha))
        if pony: c.drawOval(skia.Rect(hx - 0.11 * L, hy - 0.03 * L, hx - 0.04 * L, hy + 0.08 * L), paint(col, a=alpha))
    return fn

def star(c, cx, cy, r, col, a=1.0):
    pts = []
    for i in range(10):
        ang = -math.pi / 2 + i * math.pi / 5; rr = r if i % 2 == 0 else r * 0.45; pts.append((cx + rr * math.cos(ang), cy + rr * math.sin(ang)))
    c.drawPath(P(pts), paint((0.05, 0.0, 0.1), style=skia.Paint.kStroke_Style, width=r * 0.35, a=a * 0.8))
    c.drawPath(P(pts), paint(col, a=a))

def puff(c, x, y, age, size, col=(0.85, 0.78, 0.9), a=0.5):
    if age < 0 or age > 1: return
    r = size * (0.5 + age * 1.8); c.drawCircle(x, y - age * size * 0.9, r, paint(col, a=a * (1 - age) ** 1.5, blur=r * 0.55))

def speed_lines(c, x, y, d, n, length, t, a=0.35, col=(1, 0.9, 0.95), spread=160):
    for i in range(n):
        yy = y + (((i * 0.6180339 + 0.13) % 1) - 0.5) * spread; ln = length * (0.5 + ((i * 0.37) % 1))
        off = ((t * 3 + i * 0.173) % 1) * 60
        c.drawLine(x - d * (off + 20), yy, x - d * (off + 20 + ln), yy, paint(col, style=skia.Paint.kStroke_Style, width=2.4, a=a * (0.4 + 0.6 * ((i * 0.53) % 1))))

def siren_wash(c, t, amt, hz=2.2):
    k = 0.5 + 0.5 * math.sin(2 * math.pi * hz * t)
    for (cx, col, w) in ((0, RED, 1 - k), (W, BLUE, k)):
        c.drawRect(skia.Rect(0, 0, W, H), paint(shader=skia.GradientShader.MakeRadial((cx, H * 0.80), 1050, [C4(col, 0.55 * w * amt), C4(col, 0.0)], [0, 1]), blend=skia.BlendMode.kPlus))

def C4(col, a): return skia.Color4f(float(col[0]), float(col[1]), float(col[2]), float(a))

def whip_streaks(c, t, a=0.18, n=14):
    for i in range(n):
        y = (i * 0.618 % 1) * H; sp = 900 + (i * 0.37 % 1) * 1400; x = (-((t * sp + i * 311) % (W + 500)) + W + 250); ln = 160 + (i * 0.71 % 1) * 320
        c.drawLine(x, y, x + ln, y, paint((1, 0.85, 0.95), style=skia.Paint.kStroke_Style, width=2.2 + (i % 3), a=a * (0.35 + (i * 0.29 % 1))))

def rot_about(c, px, py, deg):
    c.translate(px, py); c.rotate(deg); c.translate(-px, -py)

def car_center(x, y, s, L=520): return (x, y - 0.14 * L * s)

def wheel_phase(x, s, L=520): return x / (0.115 * L * s * 0.9)

def jason_ring(c, x, frac, col, a):
    ui.ring(c, x + 34, 1175, 46, frac, col=col, a=a, width=12)

def draw_icon_app(c, cx, cy, r, a=1.0):
    c.drawRoundRect(skia.Rect(cx - r, cy - r, cx + r, cy + r), r * 0.36, r * 0.36, paint((0, 0, 0), a=0.45 * a, blur=r * 0.15))
    c.drawRoundRect(skia.Rect(cx - r, cy - r, cx + r, cy + r), r * 0.36, r * 0.36, paint(shader=lin(cx, cy - r, cx, cy + r, [(0, hex2rgb("#6ad0ff")), (1, hex2rgb("#2a4cd0"))]), a=a))
    c.drawRoundRect(skia.Rect(cx - r, cy - r, cx + r, cy - r * 0.1), r * 0.36, r * 0.36, paint((1, 1, 1), a=0.16 * a))
    c.drawRoundRect(skia.Rect(cx - r, cy - r, cx + r, cy + r), r * 0.36, r * 0.36, paint((1, 1, 1), style=skia.Paint.kStroke_Style, width=r * 0.06, a=0.5 * a))
    c.save(); c.translate(cx, cy); c.rotate(-40)
    c.drawRoundRect(skia.Rect(-r * 0.12, -r * 0.35, r * 0.12, r * 0.72), r * 0.1, r * 0.1, paint((1, 1, 1), a=a))
    c.drawArc(skia.Rect(-r * 0.3, -r * 0.78, r * 0.3, -r * 0.18), 305, 290, False, paint((1, 1, 1), style=skia.Paint.kStroke_Style, width=r * 0.2, a=a))
    c.restore()

def draw_stick(c, cx, cy, r, dx, dy, a=1.0):
    c.drawCircle(cx, cy, r * 1.08, paint((0.02, 0.01, 0.06), a=0.9 * a)); c.drawCircle(cx, cy, r, paint(shader=rad(cx - r * 0.3, cy - r * 0.35, r * 1.5, [(0, (0.25, 0.18, 0.38)), (1, (0.06, 0.03, 0.12))]), a=a))
    c.drawCircle(cx, cy, r, paint((1, 1, 1), style=skia.Paint.kStroke_Style, width=2.2, a=0.4 * a))
    kx, ky = cx + dx * r * 0.45, cy + dy * r * 0.45
    c.drawCircle(kx, ky + 4, r * 0.58, paint((0, 0, 0), a=0.5 * a, blur=6)); c.drawCircle(kx, ky, r * 0.58, paint(shader=rad(kx - r * 0.2, ky - r * 0.25, r * 0.9, [(0, (0.55, 0.5, 0.7)), (1, (0.14, 0.1, 0.24))]), a=a))
    if dx or dy:
        ang = math.atan2(dy, dx)
        for k in (0.9, 1.25):
            px, py = cx + math.cos(ang) * r * k * 1.15, cy + math.sin(ang) * r * k * 1.15
            c.drawCircle(px, py, r * 0.07, paint((1, 0.9, 0.5), a=a))

def subtitle(c, lines, y, tl, size=118, a=1.0, rot=-3.0, col=(1, 1, 1), accent="#ff4f9a"):
    k = overshoot(tl / 0.22); sc = 0.55 + 0.45 * k
    c.save(); c.translate(W / 2, y); c.rotate(rot); c.scale(sc, sc); c.translate(-W / 2, -y)
    for i, ln in enumerate(lines):
        sz = size if i == len(lines) - 1 else size * 0.55; yy = y + i * size * 1.02 - (len(lines) - 1) * size * 0.55
        ui.text(c, ln, W / 2, yy, sz, fill=col, stroke=((0.06, 0.0, 0.14), sz * 0.14), shadow=(hex2rgb(accent), sz * 0.07), a=a)
    c.restore()

# ------------------------------------------------------------------ contexto de cuadro
class R: pass

def new_ctx(c, t, tl, cam, look):
    r = R(); r.c, r.t, r.tl, r.cam, r.look = c, t, tl, cam, look; return r

def sun_screen(cam, world_xy):
    cx, cy, z, rot = cam; th = math.radians(rot); x, y = world_xy[0] - cx, world_xy[1] - cy
    return (W / 2 + z * (math.cos(th) * x - math.sin(th) * y), H / 2 + z * (math.sin(th) * x + math.cos(th) * y))

# ================================================================== PLANOS
SHOT = {}
def shot(name, bk, look, cam, world, screen=None, shake=0.0, dof=None, tint=(1, 1, 1), whip=True):
    SHOT[name] = dict(bk=bk, look=look, cam=cam, world=world, screen=screen, shake=shake, dof=dof, tint=tint, whip=whip)

SUN_SKY = (326.0, 900.0)

# ---------------- GANCHO (0 – 6.10): avioneta sobre Vice City; el mundo apagado vira a la paleta Vice City, la avioneta conserva sus colores
def hook_cam(tl): return (kf(tl, [(0, (500, 1010)), (6.1, (640, 940))])[0], kf(tl, [(0, (500, 1010)), (6.1, (640, 940))])[1], kf(tl, [(0, 1.18), (2.4, 1.08), (6.1, 1.30)]), kf(tl, [(0, -2.5), (3.0, 0.5), (6.1, 1.5)]))
def wipe_r(t): return 2300 * ease((t - K["flip_wipe0"]) / (K["flip_wipe1"] - K["flip_wipe0"])) if t > K["flip_wipe0"] else 0.0
def hook_world(r):
    c, t, tl = r.c, r.t, r.tl
    px, py = 560 + 38 * tl, 1110 + 30 * math.sin(1.3 * tl) - 16 * tl; bank = 0.05 * math.sin(1.1 * tl + 0.4) - 0.04; s = 1.55
    scr = sun_screen(r.cam, (px, py)); ss = sun_screen(r.cam, SUN_SKY); dist = math.hypot(scr[0] - ss[0], scr[1] - ss[1])
    u = 1.0 - sstep(wipe_r(t) - 260, wipe_r(t), dist) if t > K["flip_wipe0"] else 0.0
    lk = mix_look(mk_look("dull"), mk_look("hook"), u)
    trail = []
    for k in range(16):
        age = k / 16.0; trail.append((-(0.50 * 330 * s) - k * 30 * s - 6, 10 * s + 6 * math.sin(k * 0.8 + t * 7) * (1 + age), 0.55 * (1 - age) ** 1.3, 9 + k * 4.2))
    draw_plane(c, px, py, s, bank, 1, lk, prop=t * 70, trail=trail)

def hook_screen(r):
    c, t, tl = r.c, r.t, r.tl
    # estelas de velocidad (sensación de vuelo)
    whip_streaks(c, t, a=0.10, n=10)
    if K["flip_wipe0"] < t < K["flip_wipe0"] + 1.4: siren_wash(c, t, 0.45 * (1 - sstep(K["flip_wipe0"] + 0.6, K["flip_wipe0"] + 1.4, t)))
    elif 2.2 < t <= K["flip_wipe0"]: siren_wash(c, t, 0.35)

# ---------------- TRUCO 1 · ESCONDETE (night_neon)
def t1_stage_cam(tl, keys): return kf(tl, keys)
def t1a_cam(tl): return kf(tl, [(0, (620, 1260, 1.08, 2.0)), (1.85, (520, 1290, 1.22, -1.0))])
def t1a_world(r):
    c, t, tl = r.c, r.t, r.tl; lk = r.look
    car(c, 880, 1185, 0.62, PINK, lk, -1, lights=True, headlight=0.0)
    x = lerp(1750, -700, ease(tl / 1.8)); L = siren_look(lk, t)
    speed_lines(c, x + 430, 1430, -1, 9, 260, t); car(c, x, 1440, 1.0, COP, L, -1, cop=True, siren=t, wheel_spin=wheel_phase(x, 1.0))
def t1b_cam(tl): return kf(tl, [(0, (560, 1330, 1.7, -2.0)), (2.55, (590, 1345, 2.05, 1.0))])
def t1b_world(r):
    c, t, tl = r.c, r.t, r.tl; L = siren_look(r.look, t, 0.9)
    duck = ease((tl - 0.15) / 0.45)
    car(c, 540, 1470, 1.0, PINK, L, 1, lights=True, headlight=0.8, driver_fn=driver_fn(duck, pony=True))
def t1b_screen(r): siren_wash(r.c, r.t, 0.8)
def t1c_cam(tl): return kf(tl, [(0, (640, 1260, 1.10, 1.5)), (3.35, (520, 1290, 1.22, -1.5))])
def t1c_world(r):
    c, t, tl = r.c, r.t, r.tl; lk = r.look
    car(c, 880, 1195, 0.58, PINK, lk, -1, lights=True, headlight=0.0, driver_fn=driver_fn(1.0))
    x = lerp(1300, 160, ease(tl / 3.3)); L = siren_look(lk, t)
    car(c, x, 1430, 1.0, COP, L, -1, cop=True, siren=t, wheel_spin=wheel_phase(x, 1.0))
    if t > 12.2:
        k = overshoot((t - 12.2) / 0.3); bob = math.sin((t - 12.2) * 6) * 8
        ui.text(c, "?", x - 30, 1120 + bob, 170 * clamp(k, 0, 1.4), fill=(1, 0.93, 0.5), stroke=((0.05, 0, 0.12), 20), shadow=((1, 0.2, 0.5), 10))
def t1c_screen(r):
    c, t, tl = r.c, r.t, r.tl
    if t > 10.6:
        n = 3 if t < 11.6 else 3
        for i in range(n):
            k = overshoot((t - 10.65 - i * 0.12) / 0.22); flash = 0.5 + 0.5 * math.sin(t * 14 + i)
            star(c, 140 + i * 96, 175, 46 * clamp(k, 0, 1.3), (1, 0.86 + 0.1 * flash, 0.2 + 0.4 * flash), 1.0)
    siren_wash(c, t, 0.45)
def t1d_cam(tl): return kf(tl, [(0, (520, 1290, 1.25, -1.5)), (0.95, (420, 1180, 0.98, 0.5))])
def t1d_world(r):
    c, t, tl = r.c, r.t, r.tl; lk = r.look
    car(c, 380, 1160, 0.52, PINK, lk, -1, lights=True, headlight=0.0, driver_fn=driver_fn(0.3, pony=True))
    x = lerp(1500, 1050, ease(tl / 0.95)); car(c, x, 1380, 0.92, COP, siren_look(lk, t), -1, cop=True, siren=t, wheel_spin=wheel_phase(x, 0.92))
def t1e_cam(tl): return kf(tl, [(0, (500, 1180, 1.0, 0.0)), (2.45, (420, 1190, 1.18, -1.0))])
def t1e_world(r):
    c, t, tl = r.c, r.t, r.tl; lk = r.look
    car(c, 330, 1160, 0.52, PINK, lk, -1, lights=True, headlight=0.0, driver_fn=driver_fn(1.0))
    x = lerp(1350, 620, ease(tl / 2.4)); car(c, x, 1380, 0.95, COP, siren_look(lk, t), -1, cop=True, siren=t, wheel_spin=wheel_phase(x, 0.95))
def hold_ui(c, t, t0, t1, ps, xb, cx, cy, r):
    prog = clamp((t - t0) / (t1 - t0)); press = 1.0 if t0 <= t <= t1 else clamp(1 - (t - t1) / 0.2) * (t > t1)
    k = overshoot((t - (t0 - 0.35)) / 0.3)
    c.save(); c.translate(cx, cy); c.scale(clamp(k, 0, 1.2), clamp(k, 0, 1.2)); c.translate(-cx, -cy)
    ui.button(c, cx, cy, r, ps, xb, press=press, progress=prog if t0 <= t else None); c.restore()
def t1e_screen(r):
    siren_wash(r.c, r.t, 0.5); hold_ui(r.c, r.t, K["press1_0"], 16.95, "circle", "b", W / 2, 1640, 78)
def t1f_cam(tl): return kf(tl, [(0, (480, 1200, 1.18, -1.0)), (1.9, (300, 1200, 1.0, 1.0))])
def t1f_world(r):
    c, t, tl = r.c, r.t, r.tl; lk = r.look
    car(c, 330, 1160, 0.52, PINK, lk, -1, lights=True, headlight=0.0, driver_fn=driver_fn(1 - ease((tl - 0.9) / 0.6)))
    x = lerp(620, -800, ein(tl / 1.55)); L = siren_look(lk, t, 0.8 * (1 - sstep(1.2, 1.9, tl)))
    speed_lines(c, x + 400, 1380, -1, 9, 260, t, a=0.35 * clamp(tl / 0.4)); car(c, x, 1380, 0.95, COP, L, -1, cop=True, siren=t, wheel_spin=wheel_phase(x, 0.95))
def t1f_screen(r):
    hold_ui(r.c, r.t, K["press1_0"], 17.45, "circle", "b", W / 2, 1640, 78)
    siren_wash(r.c, r.t, 0.4 * (1 - sstep(0.2, 1.2, r.tl)))

def car(c, x, y, s, body, look, facing=1, **kw): draw_car(c, x, y, s, body=body, look=look, facing=facing, **kw)

# ---------------- TRUCO 2 · MOTOR ANDANDO (golden_lot)
def idle_shake(t, amp=1.6): return (math.sin(t * 52.0) * amp * 0.6 + math.sin(t * 31.0) * amp * 0.4, math.sin(t * 47.0 + 1) * amp * 0.5)
def t2_car(c, t, x, y, s, lk, exhaust=0.5, driver=True, alpha=1.0, facing=1, extra=0.0, **kw):
    sx, sy = idle_shake(t, 1.2 * s + extra)
    car(c, x + sx, y + sy, s, TEAL, lk, facing, lights=True, headlight=1.0, exhaust=exhaust * (0.7 + 0.3 * math.sin(t * 9)), driver_fn=driver_fn(0, alpha) if driver else None, **kw)
    for i in range(6): puff(c, x - 0.56 * 520 * s * facing - 10, y - 0.14 * 520 * s * 0.6, ((t * 0.8 + i / 6.0) % 1), 22 * s, a=0.35 * exhaust)
def t2a_cam(tl): return kf(tl, [(0, (640, 1320, 1.12, -1.5)), (1.9, (540, 1340, 1.30, 1.0))])
def t2a_world(r): t2_car(r.c, r.t, 540, 1450, 1.12, r.look, exhaust=0.8)
def t2b_cam(tl): return kf(tl, [(0, (600, 1330, 1.35, 1.0)), (1.9, (780, 1340, 1.35, -0.5))])
def t2b_world(r):
    c, t, tl = r.c, r.t, r.tl; lk = r.look
    t2_car(c, t, 470, 1450, 1.12, lk, exhaust=0.8, driver=False)
    p = ease(tl / 1.7); x = lerp(560, 930, p); sw = tl * 7.5
    draw_person(c, JASON, x, 1500, 29, lk, dict(lean=0.07, swing=sw, stride=1.0 if tl > 0.3 else 0.3), facing=1)
def t2c_cam(tl): return kf(tl, [(0, (700, 1340, 1.30, 0.5)), (2.65, (640, 1350, 1.50, -1.0))])
def t2c_world(r):
    c, t, tl = r.c, r.t, r.tl; lk = r.look
    taps = [K["tap1"], K["tap2"]]; ex = 0.7 + 0.8 * max(math.exp(-(t - tp) * 7) if t >= tp else 0 for tp in taps)
    t2_car(c, t, 470, 1450, 1.12, lk, exhaust=ex, driver=False, extra=0.8 * (ex - 0.7))
    draw_person(c, JASON, 930, 1500, 29, lk, dict(lean=-0.02, swing=0.4, stride=0.0, hand_near=(2.2 * 29, -4.2 * 29)), facing=-1)
def t2c_screen(r):
    t = r.t; c = r.c; taps = [K["tap1"], K["tap2"]]
    press = max((1.0 if tp <= t < tp + 0.16 else 0.0) for tp in taps)
    k = overshoot((t - 23.15) / 0.3); ring_a = max((max(0.0, 1 - (t - tp) / 0.4) if t >= tp else 0.0) for tp in taps)
    c.save(); c.translate(W / 2, 1640); c.scale(clamp(k, 0, 1.2), clamp(k, 0, 1.2)); c.translate(-W / 2, -1640)
    ui.button(c, W / 2, 1640, 78, "triangle", "y", press=press);
    if ring_a > 0:
        for dx in (-78 * 1.25, 78 * 1.25): c.drawCircle(W / 2 + dx, 1640, 78 * (1.2 + (1 - ring_a) * 0.9), paint((1, 0.9, 0.5), style=skia.Paint.kStroke_Style, width=6, a=ring_a * 0.8))
    c.restore()
def t2d_cam(tl):
    # tl 0..4.35 ; despegue en launch
    tla = K["launch"] - 25.60
    return kf(tl, [(0, (520, 1380, 1.70, 1.0)), (tla - 0.1, (520, 1390, 2.05, -0.5)), (tla + 0.5, (900, 1400, 1.25, -2.0)), (tla + 1.4, (1100, 1400, 1.0, 0.0)), (4.35, (1100, 1400, 1.0, 0.0))])
def t2d_world(r):
    c, t, tl = r.c, r.t, r.tl; lk = r.look; la = K["launch"]
    x = 540 + (0 if t < la else 1700 * ((t - la) ** 2.1) / 1.0)
    if t < la - 0.3: sh = 0.5
    else: sh = 1.0
    driver = t > 28.05
    if t < la - 0.05: t2_car(c, t, x, 1450, 1.12, lk, exhaust=1.0 if t > la - 0.7 else 0.7, driver=driver, extra=2.0 * sstep(la - 1.0, la - 0.05, t))
    else:
        for i in range(10): puff(c, x - 300 - i * 42, 1435 - (i % 3) * 14, clamp((t - la - 0.02 * i) / 0.9), 46, (0.9, 0.7, 0.78), a=0.7 * (1 if x < 2000 else 0))
        speed_lines(c, x + 520, 1420, -1, 10, 320, t, a=0.4)
        car(c, x, 1450, 1.12, TEAL, lk, 1, lights=True, headlight=1.0, exhaust=1.0, driver_fn=driver_fn(0), wheel_spin=t * 40, lean=-0.03)

# ---------------- TRUCO 3 · VOLCASTE (dusk_hwy)
def t3a_cam(tl): return kf(tl, [(0, (260, 1180, 1.10, 3.0)), (0.5, (400, 1220, 1.15, 0.0)), (1.0, (580, 1300, 1.28, -2.0)), (2.3, (600, 1340, 1.40, 1.0))])
def flip_car(c, x, y, s, lk, ang_deg, **kw):
    px, py = car_center(x, y, s); c.save(); rot_about(c, px, py, ang_deg); car(c, x, y, s, TEAL, lk, 1, shadow=False, **kw); c.restore()
def t3a_world(r):
    c, t, tl = r.c, r.t, r.tl; lk = r.look; la = K["flip_land"] - 29.95   # 1.0 s
    u = clamp(tl / la)
    if tl < la:
        x = lerp(120, 600, u); y = 1450 - 330 * math.sin(math.pi * u) ** 1.0 + 0; ang = -540 * ease(u)   # tres medios giros -> termina boca abajo
        flip_car(c, x, y, 1.1, lk, ang, driver_fn=driver_fn(0.0))
        speed_lines(c, x - 100, y - 90, 1, 6, 220, t, a=0.3)
    else:
        age = (tl - la); c.drawOval(skia.Rect(250, 1455, 960, 1515), paint((0, 0, 0), a=0.5, blur=18))
        sh = 6 * math.exp(-age * 5) * math.sin(age * 40); flip_car(c, 600, 1450 + sh * 0.6, 1.1, lk, 180 + sh * 0.5, lights=True, headlight=0.4, wheel_spin=age * 6 * math.exp(-age * 1.2))
        for i in range(8): puff(c, 600 + (i - 4) * 70, 1470, clamp((age - 0.02 * i) / 1.0), 40, (0.85, 0.68, 0.74), a=0.6)
        for i in range(14):
            a2 = ((i * 2.399) % 6.28); sp = 220 + (i * 53 % 160); u2 = age
            if u2 < 0.5: c.drawCircle(560 + 190 * math.cos(a2) * 0.0 + math.cos(a2) * sp * u2, 1400 - abs(math.sin(a2)) * sp * u2 + 450 * u2 * u2, 4, paint((1, 0.85, 0.4), a=1 - u2 * 2))
def t3b_cam(tl): return kf(tl, [(0, (580, 1340, 1.3, 1.0)), (2.3, (600, 1320, 1.1, -1.0))])
def t3b_world(r):
    c, t, tl = r.c, r.t, r.tl; lk = r.look; age = tl + 1.3
    c.drawOval(skia.Rect(250, 1455, 960, 1515), paint((0, 0, 0), a=0.5, blur=18)); flip_car(c, 600, 1450, 1.1, lk, 180, lights=True, headlight=0.4, wheel_spin=t * 0.4)
    tm = t - K["magia"]
    for i in range(26):
        a2 = (i * 2.399) % 6.28; v = 90 + (i * 41 % 140); u2 = tm - 0.0
        if u2 > 0:
            sx = 600 + math.cos(a2) * v * u2 * 1.3; sy = 1280 - abs(math.sin(a2)) * v * u2 * 1.1 - 40 * u2; a = clamp(1 - u2 / 1.5)
            r_ = 14 * (1 - u2 / 1.8) + 3; c.drawCircle(sx, sy, r_ * 2.2, paint((1, 0.85, 0.5), a=0.25 * a, blur=r_))
            c.drawPath(P([(sx, sy - r_ * 1.8), (sx + r_ * 0.5, sy - r_ * 0.5), (sx + r_ * 1.8, sy), (sx + r_ * 0.5, sy + r_ * 0.5), (sx, sy + r_ * 1.8), (sx - r_ * 0.5, sy + r_ * 0.5), (sx - r_ * 1.8, sy), (sx - r_ * 0.5, sy - r_ * 0.5)]), paint((1, 0.95, 0.75), a=a))
def t3b_screen(r):
    if r.t >= K["magia"] + 0.05: subtitle(r.c, ["GTA 5 TENÍA", "MAGIA"], 820, r.t - K["magia"] - 0.05, size=150, rot=-4.0)
def t3c_cam(tl): return kf(tl, [(0, (420, 1330, 1.15, 1.5)), (2.1, (500, 1340, 1.45, -1.5))])
def t3c_world(r):
    c, t, tl = r.c, r.t, r.tl; lk = r.look
    c.drawOval(skia.Rect(250, 1455, 960, 1515), paint((0, 0, 0), a=0.5, blur=18)); flip_car(c, 640, 1450, 1.1, lk, 180, lights=True, headlight=0.4)
    p = ease(tl / 1.2); x = lerp(-160, 250, p); run = tl < 1.2
    pose = dict(lean=0.24, swing=tl * 13, stride=1.5, bob=0.0) if run else dict(lean=0.5, stride=0.0, foot_l=(0.2 * 30, -0.12 * 30), foot_r=(1.5 * 30, -0.12 * 30), hand_near=(3.0 * 30, -4.0 * 30), hand_far=(2.8 * 30, -4.3 * 30))
    draw_person(c, JASON, x, 1495, 30, lk, pose, facing=1)
    if not run: jason_ring(c, x, 1.0, (0.45, 1, 0.62), clamp((t - 35.9) / 0.2))
def t3d_cam(tl): return kf(tl, [(0, (440, 1340, 1.45, -1.0)), (3.6, (560, 1360, 1.25, 1.0))])
def flip_angle(t):
    t0, t1 = 38.0, K["vuelta"] + 0.3
    if t < t0: return 180 + 4 * math.sin(t * 14) * ease((t - 36.9) / 0.6) * (1 if t > 36.9 else 0)
    u = ease((t - t0) / (t1 - t0)); return 180 + 180 * overshoot((t - t0) / (t1 - t0), 1.1) if t < t1 + 0.4 else 360
def t3d_world(r):
    c, t, tl = r.c, r.t, r.tl; lk = r.look; ang = flip_angle(t); x0 = 640
    c.drawOval(skia.Rect(250, 1455, 960, 1515), paint((0, 0, 0), a=0.5, blur=18))
    px, py = x0 + 230, 1470   # pivote del vuelco: arista lateral cercana
    c.save();
    y = 1450 - 60 * math.sin(math.pi * clamp((ang - 180) / 180))
    flip_car(c, x0, y, 1.1, lk, ang, lights=True, headlight=0.4)
    c.restore()
    land = K["vuelta"] + 0.3
    if t > land - 0.05:
        age = t - land
        for i in range(9): puff(c, x0 + (i - 4) * 70, 1465, clamp((age - 0.02 * i) / 1.0), 44, (0.85, 0.68, 0.74), a=0.65)
    lean = 0.52 + 0.06 * math.sin(t * 9) * (1 if t < 38.0 else 0.3)
    pose = dict(lean=lean, stride=0.0, foot_l=(0.2 * 30, -0.12 * 30), foot_r=(1.5 * 30, -0.12 * 30), hand_near=(3.0 * 30, -4.0 * 30), hand_far=(2.8 * 30, -4.3 * 30))
    draw_person(c, JASON, 250 + 8 * (ang - 180) / 180, 1495, 30, lk, pose, facing=1)
    jason_ring(c, 250, 1.0, (0.45, 1, 0.62), 1.0)
def t3d_screen(r):
    c, t = r.c, r.t
    k = overshoot((t - 36.7) / 0.3); kk = clamp(k, 0, 1.2)
    c.save(); c.translate(250, 1650); c.scale(kk, kk); c.translate(-250, -1650)
    draw_stick(c, 250, 1650, 92, 0.0 if t < 36.9 else 1.0, 0.0)
    c.restore()
    press = 1.0 if K["cuadrado"] + 0.1 <= t <= K["cuadrado"] + 0.45 or K["vuelta"] - 0.3 <= t <= K["vuelta"] + 0.15 else 0.0
    k2 = overshoot((t - (K["cuadrado"] - 0.2)) / 0.3); k2 = clamp(k2, 0, 1.2)
    c.save(); c.translate(780, 1650); c.scale(k2, k2); c.translate(-780, -1650); ui.button(c, 780, 1650, 70, "square", "x", press=press); c.restore()
def t3e_cam(tl): return kf(tl, [(0, (420, 1330, 1.35, -1.0)), (3.7, (440, 1330, 1.85, 1.5))])
def t3e_world(r):
    c, t, tl = r.c, r.t, r.tl; lk = r.look
    c.drawOval(skia.Rect(250, 1455, 960, 1515), paint((0, 0, 0), a=0.5, blur=18))
    strain = sstep(K["aire0"], K["aire1"] + 0.2, t); wob_a = 3.5 * math.sin(t * 17) * strain * math.exp(-max(0, t - K["aire1"] - 0.3) * 4)
    flip_car(c, 640, 1450, 1.1, lk, 180 + wob_a, lights=True, headlight=0.4)
    pose = dict(lean=0.52 + 0.06 * math.sin(t * 20) * strain, stride=0.0, foot_l=(0.2 * 30, -0.12 * 30), foot_r=(1.5 * 30, -0.12 * 30), hand_near=(3.0 * 30, -4.0 * 30), hand_far=(2.8 * 30, -4.3 * 30))
    draw_person(c, JASON, 250 + 3 * math.sin(t * 17) * strain, 1495, 30, lk, pose, facing=1)
    frac = 1.0 - sstep(K['aire0'] - 0.2, K['aire1'], t) if t >= K['aire0'] - 0.2 else 1.0
    col = (0.45, 1, 0.62) if frac > 0.35 else (1, 0.28 + 0.3 * (0.5 + 0.5 * math.sin(t * 20)), 0.3)
    jason_ring(c, 250 + 3 * math.sin(t * 17) * strain, max(frac, 0.03), col, 1.0)
def t3e_screen(r):
    c, t = r.c, r.t
    if t > K["aire1"] + 0.15: subtitle(c, ["NI SE MUEVE"], 1580, t - K["aire1"] - 0.15, size=140, rot=3.5, accent="#35e6ff")
def t3f_cam(tl): return kf(tl, [(0, (560, 1330, 1.05, 0.0)), (3.6, (560, 1300, 1.0, 0.0))])
def t3f_world(r):
    c, t, tl = r.c, r.t, r.tl; lk = r.look
    c.drawOval(skia.Rect(250, 1455, 960, 1515), paint((0, 0, 0), a=0.5, blur=18)); flip_car(c, 640, 1450, 1.1, lk, 180, lights=True, headlight=0.4)
    draw_person(c, JASON, 250, 1495, 30, lk, dict(lean=0.1, swing=0.0, stride=0.0, hand_near=(0.8 * 30, -3.0 * 30), hand_far=(0.6 * 30, -3.1 * 30)), facing=1)
    # patrulla lejana que se acerca
    u = clamp((t - 44.1) / 3.3); x = lerp(1180, 700, ease(u)); s = lerp(0.18, 0.42, ease(u)); y = lerp(985, 1070, ease(u))
    car(c, x, y, s, COP, siren_look(lk, t), -1, cop=True, siren=t, wheel_spin=t * 10)
def t3f_screen(r):
    c, t = r.c, r.t; siren_wash(c, t, 0.35 + 0.35 * sstep(44.1, 47.0, t))
    if t > K["app"]:
        k = overshoot((t - K["app"]) / 0.3); kk = clamp(k, 0, 1.25); jit = 0.0
        if t > K["noanda"]: jit = math.sin((t - K["noanda"]) * 60) * 10 * math.exp(-(t - K["noanda"]) * 7)
        c.save(); c.translate(W / 2 + jit, 1560); c.scale(kk, kk); c.translate(-W / 2, -1560)
        draw_icon_app(c, W / 2, 1560, 130, a=1.0 if t < K["noanda"] else 0.55)
        if t > K["noanda"]:
            kl = overshoot((t - K["noanda"]) / 0.22); ui.lock_icon(c, W / 2 + 90, 1630, 90 * clamp(kl, 0, 1.3), col=(1, 0.28, 0.4))
        c.restore()

# ---------------- CIERRE (skyline_end): guardá el video
def out_cam(tl): return kf(tl, [(0, (560, 1010, 1.05, 0.0)), (T_END - 47.6, (600, 960, 1.22, 0.0))])
def out_world(r):
    c, t, tl = r.c, r.t, r.tl; lk = r.look
    px = lerp(1100, -300, ease(tl / (T_END - 47.6))); py = 600 + 26 * math.sin(tl * 1.6)
    trail = [(-(0.5 * 330 * 1.0) - k * 28 - 6, 8 + 5 * math.sin(k * 0.8 + t * 7), 0.5 * (1 - k / 16) ** 1.3, 8 + k * 3.8) for k in range(16)]
    draw_plane(c, px, py, 1.0, -0.03, -1, lk, prop=t * 70, trail=None)
def bookmark(c, cx, cy, w, h, fill, a=1.0):
    p = P([(cx - w / 2, cy - h / 2), (cx + w / 2, cy - h / 2), (cx + w / 2, cy + h / 2), (cx, cy + h * 0.22), (cx - w / 2, cy + h / 2)])
    c.drawPath(p, paint((0.05, 0, 0.12), style=skia.Paint.kStroke_Style, width=22, a=a)); c.drawPath(p, paint(shader=lin(cx, cy - h / 2, cx, cy + h / 2, [(0, hex2rgb("#ff8ad0")), (1, hex2rgb("#ff2d95"))]), a=a * fill))
    c.drawPath(p, paint((1, 1, 1), style=skia.Paint.kStroke_Style, width=10, a=a))
    c.save(); c.clipPath(p); c.drawRect(skia.Rect(cx - w / 2, cy - h / 2, cx - w * 0.12, cy + h / 2), paint((1, 1, 1), a=0.22 * a * fill)); c.drawRect(skia.Rect(cx - w / 2, cy - h / 2, cx + w / 2, cy - h * 0.38), paint((1, 1, 1), a=0.18 * a)); c.restore()
def out_screen(r):
    c, t, tl = r.c, r.t, r.tl; g = K["guardar"]
    if t > g - 0.1:
        k = overshoot((t - (g - 0.1)) / 0.3); kk = clamp(k, 0, 1.25); fill = sstep(g + 0.4, g + 0.6, t)
        c.save(); c.translate(W / 2, 960); c.scale(kk, kk); c.translate(-W / 2, -960); bookmark(c, W / 2, 960, 260, 360, fill); c.restore()
        if t > g + 0.45:
            u = (t - g - 0.45)
            for i in range(14):
                a2 = i * 0.449; rr = 220 + u * 520; c.drawCircle(W / 2 + math.cos(a2) * rr, 960 + math.sin(a2) * rr, 9 * (1 - clamp(u / 0.8)) + 1, paint((1, 0.9, 0.6), a=clamp(1 - u / 0.8)))
        subtitle(c, ["GUARDÁ EL VIDEO"], 1330, t - g, size=92, rot=-3.0, accent="#ff4f9a")
    fade = sstep(T_END - 0.30, T_END, t)
    if fade > 0: c.drawRect(skia.Rect(0, 0, W, H), paint((0.02, 0, 0.06), a=fade))

# ---------------- registro de planos
shot("hook", "skyline", "hook", hook_cam, hook_world, hook_screen, shake=3.0, whip=False)
shot("t1a", "night_neon", "night", t1a_cam, t1a_world, None, shake=4.0, tint=(1.0, 0.97, 1.03))
shot("t1b", "night_neon", "night", t1b_cam, t1b_world, t1b_screen, shake=3.0, dof=lambda tl: 2.2)
shot("t1c", "night_neon", "night", t1c_cam, t1c_world, t1c_screen, shake=2.5)
shot("t1d", "night_neon", "night", t1d_cam, t1d_world, None, shake=3.0)
shot("t1e", "night_neon", "night", t1e_cam, t1e_world, t1e_screen, shake=2.0)
shot("t1f", "night_neon", "night", t1f_cam, t1f_world, t1f_screen, shake=4.0)
shot("t2a", "golden_lot", "golden", t2a_cam, t2a_world, None, shake=2.0)
shot("t2b", "golden_lot", "golden", t2b_cam, t2b_world, None, shake=2.5, dof=lambda tl: 1.2)
shot("t2c", "golden_lot", "golden", t2c_cam, t2c_world, t2c_screen, shake=2.0, dof=lambda tl: 1.2)
shot("t2d", "golden_lot", "golden", t2d_cam, t2d_world, None, shake=3.5, dof=lambda tl: 1.8)
shot("t3a", "dusk_hwy", "dusk", t3a_cam, t3a_world, None, shake=5.0)
shot("t3b", "dusk_hwy", "dusk", t3b_cam, t3b_world, t3b_screen, shake=2.0)
shot("t3c", "dusk_hwy", "dusk", t3c_cam, t3c_world, None, shake=2.5)
shot("t3d", "dusk_hwy", "dusk", t3d_cam, t3d_world, t3d_screen, shake=3.5)
shot("t3e", "dusk_hwy", "dusk", t3e_cam, t3e_world, t3e_screen, shake=3.0, dof=lambda tl: 1.5)
shot("t3f", "dusk_hwy", "dusk", t3f_cam, t3f_world, t3f_screen, shake=2.0)
shot("out", "skyline_end", "end", out_cam, out_world, out_screen, shake=2.0, whip=True)

# ------------------------------------------------------------------ overlays globales (pantalla)
CARDS = [(6.10, 1, "ESCONDETE"), (19.15, 2, "MOTOR ON"), (29.95, 3, "SI VOLCÁS")]
def hook_overlay(c, t):
    # título "GTA 6" con golpe de entrada y salida
    if t < 2.85:
        k = overshoot(t / 0.22) if t > 0 else 0.0; sc = lerp(2.4, 1.0, clamp(k, 0, 1.0)) if t < 0.3 else 1.0
        out = sstep(2.35, 2.85, t); yy = 520 - 520 * out
        a = 1 - out * 0.5
        c.save(); c.translate(W / 2, yy); c.scale(sc, sc); c.rotate(-2.5); c.translate(-W / 2, -yy)
        ui.text(c, "GTA 6", W / 2, yy, 330, fill=(1, 0.93, 0.8), stroke=((0.07, 0.0, 0.16), 34), shadow=(hex2rgb("#ff2d95"), 18), a=a)
        ui.text(c, "ESCAPAR DE LA CANA", W / 2, yy + 140, 86, fill=hex2rgb("#35e6ff"), stroke=((0.07, 0.0, 0.16), 14), shadow=((1, 0.2, 0.6), 7), a=a)
        c.restore()
    # chips 1 2 3
    labels = ["ESCONDERTE", "MOTOR ON", "VOLCASTE"]; times = [2.78, 3.18, 3.58]
    for i, (lb, tt) in enumerate(zip(labels, times)):
        if t < tt or t > 5.95: continue
        k = overshoot((t - tt) / 0.25); kk = clamp(k, 0, 1.3); x = 200 + i * 340; y = 1560; out = 1 - sstep(5.6, 5.95, t)
        c.save(); c.translate(x, y); c.scale(kk, kk); c.rotate((i - 1) * 3); c.translate(-x, -y)
        c.drawRoundRect(skia.Rect(x - 150, y - 150, x + 150, y + 150), 44, 44, paint((0.05, 0, 0.12), a=0.55 * out, blur=14))
        c.drawRoundRect(skia.Rect(x - 150, y - 150, x + 150, y + 150), 44, 44, paint(shader=lin(x, y - 150, x, y + 150, [(0, hex2rgb("#ff5fb0")), (1, hex2rgb("#7a2cff"))]), a=0.95 * out))
        c.drawRoundRect(skia.Rect(x - 150, y - 150, x + 150, y + 150), 44, 44, paint((1, 1, 1), style=skia.Paint.kStroke_Style, width=5, a=0.7 * out))
        ui.text(c, str(i + 1), x, y + 36, 190, fill=(1, 1, 1), stroke=((0.07, 0, 0.16), 12), a=out)
        ui.text(c, lb, x, y + 112, 38, fill=(1, 1, 1), stroke=((0.07, 0, 0.16), 6), a=out)
        c.restore()
    if 3.9 < t < 5.7: subtitle(c, ["EL JUEGO", "NO TE LO EXPLICA"], 1300, t - 3.9, size=96, rot=-3.0, accent="#35e6ff")

def overlays(c, t):
    if t < 6.10: hook_overlay(c, t)
    for (t0, n, w) in CARDS:
        tl = t - t0
        if 0 <= tl <= 2.1:
            a = 1 - sstep(1.75, 2.1, tl); ui.card(c, n, w, W, H, tl, a=a, y=0.27)

# ================================================================== RENDER
_BK = {}
def bk_img(name):
    if name not in _BK: _BK[name] = np.load(os.path.join(BKM.CACHE, name + ".npy"), mmap_mode="r")
    return _BK[name]

def cam_affine(cam, shake_xy):
    cx, cy, z, rot = cam; th = math.radians(rot + shake_xy[2]); cx, cy = cx + shake_xy[0], cy + shake_xy[1]
    a, b = z * math.cos(th), z * math.sin(th)
    A = np.array([[a, -b, W / 2 - (a * cx - b * cy)], [b, a, H / 2 - (b * cx + a * cy)], [0, 0, 1]], np.float64)
    return A

def warp_bk(name, A, out_wh):
    B = np.array([[1 / BKM.BS, 0, -BKM.M * W], [0, 1 / BKM.BS, -BKM.M * H], [0, 0, 1]], np.float64)     # px fondo -> mundo
    S_ = np.array([[SC, 0, 0], [0, SC, 0], [0, 0, 1]], np.float64)
    Mx = S_ @ A @ B
    return cv2.warpAffine(np.asarray(bk_img(name)), Mx[:2], out_wh, flags=cv2.INTER_AREA if SC < 0.7 else cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)

_VIG = {}
def vignette(w, h):
    if (w, h) not in _VIG:
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32); r = np.sqrt(((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2)
        u = np.clip((r - 0.55) / 0.85, 0, 1); _VIG[(w, h)] = (1 - 0.42 * u * u * (3 - 2 * u))[..., None].astype(np.float32)
    return _VIG[(w, h)]

def post(fr, t, opts):
    h, w = fr.shape[:2]; f = fr.astype(np.float32) / 255.0
    sm = cv2.resize(f, (max(w // 4, 8), max(h // 4, 8)), interpolation=cv2.INTER_AREA)
    br = np.clip(sm - 0.60, 0, None)
    b = cv2.GaussianBlur(br, (0, 0), 3) * 0.45 + cv2.GaussianBlur(br, (0, 0), 9) * 0.7 + cv2.GaussianBlur(br, (0, 0), 26) * 0.9
    f += cv2.resize(b, (w, h), interpolation=cv2.INTER_LINEAR) * np.array([1.0, 0.80, 0.95], np.float32) * 0.40
    tint = np.array(opts.get("tint", (1, 1, 1)), np.float32); f = f * tint
    f = f + (1 - f) * np.array([0.10, 0.04, 0.16], np.float32) * 0.10 * (1 - f)          # velo de sombras violeta
    f = np.clip(f, 0, 1); f = f * 0.78 + (f * f * (3 - 2 * f)) * 0.22                 # curva S suave
    sh = max(int(round(1.6 * SC)), 1)
    if sh: f[..., 0] = np.roll(f[..., 0], sh, axis=1); f[..., 2] = np.roll(f[..., 2], -sh, axis=1)   # aberración cromática
    f *= vignette(w, h)
    rng = np.random.default_rng(int(t * FPS) + 7); n = rng.standard_normal((max(h // 2, 4), max(w // 2, 4))).astype(np.float32)
    f += cv2.resize(n, (w, h), interpolation=cv2.INTER_LINEAR)[..., None] * 0.020 * (0.4 + 0.6 * (1 - f))
    return (np.clip(f, 0, 1) * 255 + 0.5).astype(np.uint8)

def render_frame(i):
    t = i / FPS; sid = None
    for (n, t0, t1) in SHOTS:
        if t0 <= t < t1 or (n == SHOTS[-1][0] and t >= t0): sid, T0, T1 = n, t0, t1; break
    S_ = SHOT[sid]; tl = t - T0
    sh = (S_["shake"] * wob(t * 1.0, 1.3) * 1.0, S_["shake"] * wob(t * 1.0, 4.1) * 0.8, S_["shake"] * 0.12 * wob(t, 7.7))
    cam = S_["cam"](tl); A = cam_affine(cam, sh); w, h = int(W * SC), int(H * SC)
    if sid == "hook":
        vice = warp_bk("skyline", A, (w, h))
        if t < K["flip_wipe0"]: fr = warp_bk("skyline_dull", A, (w, h))
        else:
            dull = warp_bk("skyline_dull", A, (w, h)); rr = wipe_r(t) * SC; ss = sun_screen(cam, SUN_SKY)
            if rr >= 2300 * SC - 1: fr = vice
            else:
                yy, xx = np.mgrid[0:h, 0:w].astype(np.float32); d = np.sqrt((xx - ss[0] * SC) ** 2 + (yy - ss[1] * SC) ** 2)
                m = 1 - np.clip((d - (rr - 260 * SC)) / (260 * SC), 0, 1); m = (m * m * (3 - 2 * m))[..., None]
                ring = np.exp(-((d - rr) / (46 * SC)) ** 2)[..., None] * (rr > 0)
                fr = np.clip(dull.astype(np.float32) * (1 - m) + vice.astype(np.float32) * m + ring * np.array([255, 215, 235], np.float32) * 0.65, 0, 255).astype(np.uint8)
    else:
        fr = warp_bk(S_["bk"], A, (w, h))
    if S_["dof"]:
        sg = S_["dof"](tl) * SC
        if sg > 0.4: fr = cv2.GaussianBlur(fr, (0, 0), sg)
    rgba = cv2.cvtColor(fr, cv2.COLOR_RGB2RGBA)
    surf = surface(w, h); c = surf.getCanvas()
    c.drawImage(skia.Image.fromarray(rgba, colorType=skia.kRGBA_8888_ColorType, alphaType=skia.kOpaque_AlphaType), 0, 0)
    look = mk_look(S_["look"]); ctx = new_ctx(c, t, tl, cam, look)
    c.save(); c.scale(SC, SC)
    # mundo con cámara
    c.save(); c.translate(W / 2, H / 2); c.rotate(cam[3] + sh[2]); c.scale(cam[2], cam[2]); c.translate(-(cam[0] + sh[0]), -(cam[1] + sh[1]))
    S_["world"](ctx); c.restore()
    if S_["screen"]: S_["screen"](ctx)
    overlays(c, t) if True else None
    c.restore()
    out = np.ascontiguousarray(np.asarray(surf.makeImageSnapshot().toarray())[..., :3])
    # entrada con "whip": desenfoque horizontal que decae + destello
    if S_["whip"] and tl < 0.16:
        k = int(1 + 44 * SC * (1 - tl / 0.16) ** 2) | 1
        out = cv2.blur(out, (k, 1)); fl = 0.55 * (1 - tl / 0.10) if tl < 0.10 else 0.0
        if fl > 0: out = np.clip(out.astype(np.float32) + fl * 255 * np.array([1, 0.85, 0.95], np.float32), 0, 255).astype(np.uint8)
    out = post(out, t, S_)
    return out

def _init(sc):
    global SC; SC = sc
    cv2.setNumThreads(1)

def main():
    global SC
    a = sys.argv[1:]
    if not a: print(__doc__); return
    cmd = a[0]
    if cmd == "still":
        t = float(a[1]); SC = float(a[2]) if len(a) > 2 else 0.5; out = a[3] if len(a) > 3 else os.path.join(ROOT, "tmp", f"still_{t:05.2f}.png")
        t0 = time.time(); fr = render_frame(int(round(t * FPS))); cv2.imwrite(out, cv2.cvtColor(fr, cv2.COLOR_RGB2BGR)); print(f"{out} {fr.shape} {time.time()-t0:.2f}s")
    elif cmd == "sheet":
        SC = float(a[1]) if len(a) > 1 else 0.25
        ts = [float(x) for x in a[2].split(",")] if len(a) > 2 else [0.3, 1.5, 2.9, 4.4, 6.9, 8.8, 11.5, 13.9, 15.8, 18.0, 20.0, 21.8, 24.0, 27.0, 28.9, 30.4, 33.2, 35.8, 38.4, 41.8, 43.0, 45.0, 46.8, 49.0]
        ims = []
        for t in ts: fr = render_frame(int(round(t * FPS))); cv2.putText(fr, f"{t:.1f}", (6, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2); ims.append(fr)
        cols = 8; rows = []
        for i in range(0, len(ims), cols):
            row = ims[i:i + cols]
            while len(row) < cols: row.append(np.zeros_like(ims[0]))
            rows.append(np.concatenate(row, 1))
        out = os.path.join(ROOT, "tmp", "sheet.png"); cv2.imwrite(out, cv2.cvtColor(np.concatenate(rows, 0), cv2.COLOR_RGB2BGR)); print(out)
    elif cmd == "video":
        import multiprocessing as mp
        SC = float(a[1]) if len(a) > 1 else 1.0; out = a[2] if len(a) > 2 else os.path.join(HERE, "video_mudo.mp4")
        n = int(round(T_END * FPS)); w, h = int(W * SC), int(H * SC); t0 = time.time()
        ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p",
                               "-movflags", "+faststart", out], stdin=subprocess.PIPE)
        for nm in ("skyline", "skyline_dull", "night_neon", "golden_lot", "dusk_hwy", "skyline_end"): BKM.bake(nm)
        ctx = mp.get_context("fork")
        with ctx.Pool(4, initializer=_init, initargs=(SC,)) as pool:
            for k, fr in enumerate(pool.imap(render_frame, range(n), chunksize=2)):
                ff.stdin.write(fr.tobytes())
                if k % 60 == 0: print(f"{k}/{n} {time.time()-t0:.0f}s", flush=True)
        ff.stdin.close(); ff.wait(); print(f"video: {out} ({n} cuadros, {time.time()-t0:.0f}s)")

if __name__ == "__main__":
    main()
