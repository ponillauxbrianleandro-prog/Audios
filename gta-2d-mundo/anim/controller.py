"""
anim/controller.py -- "Jugador virtual": simula a una persona con un mando de GTA.
Todo es función pura del tiempo -> reproducible. Guion de 10 s:

 0.0–2.0  camina por la acera (acelera suave)
 2.0–2.5  gira hacia la vitrina de zapatillas (de espaldas a cámara)
 2.5–4.1  mira producto: escanea con la cabeza, se lleva la mano al mentón
 4.1–4.6  gira de vuelta
 4.6–7.6  camina; a los 5.5 s mira de reojo a un taxi que toca bocina
 7.6–8.1  gira hacia la vitrina de electrónica
 8.1–9.2  mira los televisores
 9.2–9.7  gira de vuelta y sigue caminando
"""
import math
from engine.core import *

HERO_Y = 846.0          # y de los pies sobre la acera (plano del mundo)
STRIDE = 150.0          # px por paso (fase π) -> sin patinar
VMAX = 235.0

def ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)

def clamp01(x):
    return max(0.0, min(1.0, x))

# (t0, t1, tipo, parámetros)
SEG = [
    (0.0, 2.0, "walk", dict(x1=1010.0)),
    (2.0, 2.5, "turn", dict(to=76.0, frm=0.0)),
    (2.5, 4.1, "look", dict(face=76.0, who=0)),
    (4.1, 4.6, "turn", dict(to=0.0, frm=76.0)),
    (4.6, 7.6, "walk", dict(x1=1745.0)),
    (7.6, 8.1, "turn", dict(to=76.0, frm=0.0)),
    (8.1, 9.2, "look", dict(face=76.0, who=1)),
    (9.2, 9.7, "turn", dict(to=0.0, frm=76.0)),
    (9.7, 10.1, "walk", dict(x1=1860.0)),
]
X_START = 560.0

def _walk_profile(tau, dur, d):
    """Perfil trapezoidal de velocidad: acelera 0.45 s, crucero, frena opcional. Devuelve (dist, v)."""
    acc = min(0.55, dur * 0.3)
    # distancia total d en tiempo dur con trapezoide -> v_cruise
    vc = d / (dur - acc * 0.5 - acc * 0.5)       # acelera acc y frena acc -> area = vc*(dur-acc)
    vc = d / (dur - acc)
    if tau < acc:
        v = vc * ease(tau / acc)
        dist = vc * (acc * 0.5) * (tau / acc) ** 2 if False else _int_ease(tau / acc) * acc * vc
    elif tau > dur - acc:
        u = (dur - tau) / acc
        v = vc * ease(u)
        dist = d - _int_ease(u) * acc * vc
    else:
        v = vc
        dist = vc * acc * 0.5 + vc * (tau - acc)
        dist = _int_ease(1.0) * acc * vc + vc * (tau - acc)
    return dist, v

def _int_ease(u):
    # ∫0^u (3s²-2s³) ds = s³ - s⁴/2
    u = clamp01(u)
    return u ** 3 - u ** 4 / 2

def hero_state(t):
    """Devuelve dict(x, pose, speed, look_target) en tiempo t."""
    x = X_START
    yaw = 0.0
    seg_now = None
    for (t0, t1, kind, p) in SEG:
        if t >= t1:
            if kind == "walk":
                x = p["x1"]
            continue
        seg_now = (t0, t1, kind, p)
        break
    if seg_now is None:
        seg_now = SEG[-1]
        t = SEG[-1][1]
    t0, t1, kind, p = seg_now
    tau = t - t0
    dur = t1 - t0
    pose = dict(amp=0.0, phase=0.0, yaw=0.0, lean=2.0)
    v = 0.0
    # distancia acumulada total para fase de pasos
    dist_total = 0.0
    xx = X_START
    for (a0, a1, k, q) in SEG:
        if k != "walk":
            continue
        if t >= a1:
            dist_total += q["x1"] - xx
            xx = q["x1"]
        else:
            if t > a0:
                d, _ = _walk_profile(t - a0, a1 - a0, q["x1"] - xx)
                dist_total += d
            break
    ph = dist_total / STRIDE * math.pi
    breath = math.sin(t * 2.1) * 1.3
    if kind == "walk":
        d, v = _walk_profile(tau, dur, p["x1"] - x)
        x = x + d
        amp = clamp01(v / VMAX) ** 0.65
        # el giro de la cabeza hacia el peatón/auto ocurre en 5.3–6.3 s
        glance = 0.0
        if 5.3 <= t <= 6.4:
            glance = max(0.0, math.sin((t - 5.3) / 1.1 * math.pi)) ** 0.8
        pose = dict(amp=amp, phase=ph, yaw=0.0, lean=3.0 + 4 * amp, shoulder_twist=8, breath=breath,
                    head_yaw=-34 * glance + 3 * math.sin(t * 1.3), head_pitch=2 * glance,
                    hem_flare=2.5 * math.sin(ph * 2 + 0.6) * amp, sway=0.0)
    elif kind == "turn":
        k_ = ease(tau / dur)
        yaw = p["frm"] + (p["to"] - p["frm"]) * k_
        # cabeza se adelanta al cuerpo (anticipación)
        hk = ease(min(1.0, tau / dur * 1.4))
        hyaw = p["frm"] + (p["to"] - p["frm"]) * hk
        pose = dict(amp=0.0, phase=ph, stance_w=22 * k_, yaw=yaw, head_yaw=hyaw + 6 * math.sin(tau * 8), lean=2.5, breath=breath,
                    shoulder_twist=0, sway=3 * math.sin(k_ * math.pi), hem_flare=0, head_pitch=3)
    else:  # look
        u = tau / dur
        scan = math.sin(u * math.pi * 2.0) * 9
        hand = ease(min(1.0, u * 3.2)) * (1 - ease(max(0.0, (u - 0.8) / 0.2)))
        pose = dict(amp=0.0, phase=ph, stance_w=22, yaw=p["face"] + 3 * math.sin(t * 0.9), head_yaw=p["face"] + scan,
                    head_pitch=4 + 5 * math.sin(u * math.pi * 2 + 0.5), lean=2.0, breath=breath,
                    sway=4 * math.sin(t * 1.1), shoulder_tilt=1.5 * math.sin(t * 1.1),
                    arm_R=(4 - 16 * hand) if p["who"] == 0 else (4 + 52 * hand), elbow_R=(10 + 60 * hand) if p["who"] == 0 else (10 + 96 * hand),
                    abd_R=7 + 5 * hand, arm_L=(4 - 14 * hand) if p["who"] == 0 else 6, elbow_L=(10 + 58 * hand) if p["who"] == 0 else 6, abd_L=7 + 5 * hand)
    pose["bob"] = 0.0
    return dict(x=x, y=HERO_Y, pose=pose, speed=v, seg=kind)

# ----------------------------------------------------------------- cámara
def camera_x(t, dt_step=1 / 30.0):
    """Cámara 3ª persona: sigue con retardo suave (spring crítico) y ligero 'handheld'."""
    # integración numérica determinista desde t=0 (cache)
    return _CAM(t)

_cam_cache = {}
def _build_cam():
    n = int(10.2 * 240) + 2
    xs = []
    pos = X_START - 760.0
    vel = 0.0
    wn = 3.2        # frecuencia natural
    for i in range(n):
        tt = i / 240.0
        hs = hero_state(tt)
        target = hs["x"] - 790.0 + hs["speed"] * 0.28      # mira "hacia adelante"
        acc = wn * wn * (target - pos) - 2 * wn * vel
        vel += acc / 240.0
        pos += vel / 240.0
        xs.append(pos)
    return xs

def _CAM(t):
    if "xs" not in _cam_cache:
        _cam_cache["xs"] = _build_cam()
    xs = _cam_cache["xs"]
    f = max(0.0, t) * 240.0
    i = min(int(f), len(xs) - 2)
    a = f - i
    return xs[i] * (1 - a) + xs[i + 1] * a

def camera_shake(t, speed):
    """Micro balanceo de cámara: respiración + paso."""
    sx = 1.6 * math.sin(t * 0.9) + 0.8 * math.sin(t * 2.3)
    sy = 1.4 * math.sin(t * 1.1 + 1) + (2.2 * math.sin(t * 7.4) * min(1, speed / VMAX))
    return sx, sy

# ----------------------------------------------------------------- tráfico
# (kind, color, lane, x0, v0, [(t, v)...], honk_windows, scale)
CARS = [
    dict(kind="taxi",  color="#f2c21a", lane="near", x0=1500.0, scale=1.12, vx=lambda t: 150.0 - 90.0 * ease((t - 4.2) / 1.0) + 60 * ease((t - 6.2) / 1.2),
         brake=lambda t: 4.4 < t < 6.0, honk=[(5.35, 5.85), (6.15, 6.45)], face=1),
    dict(kind="suv",   color="#3a4250", lane="far",  x0=2400.0, scale=0.64, vx=lambda t: -75.0, brake=lambda t: False, honk=[], face=-1),
    dict(kind="sedan", color="#8aa4b8", lane="near", x0=380.0, scale=1.12, vx=lambda t: 210.0, brake=lambda t: False, honk=[], face=1),
    dict(kind="van",   color="#d8d0c0", lane="far",  x0=700.0, scale=0.64, vx=lambda t: 55.0 - 40 * ease((t - 2.0) / 1.2) + 45 * ease((t - 5) / 1.5),
         brake=lambda t: 2.1 < t < 4.8, honk=[(3.0, 3.35)], face=1),
    dict(kind="taxi",  color="#f2c21a", lane="near", x0=3100.0, scale=1.12, vx=lambda t: -95.0, brake=lambda t: False, honk=[(7.9, 8.4)], face=-1),
]

def car_state(c, t, dt=1 / 60.0):
    """Posición por integración numérica del perfil de velocidad (determinista)."""
    key = id(c)
    cache = _cam_cache.setdefault(("car", key), None)
    if cache is None:
        n = int(10.3 / dt) + 2
        xs = [c["x0"]]
        for i in range(1, n):
            xs.append(xs[-1] + c["vx"](i * dt) * dt)
        _cam_cache[("car", key)] = xs
        cache = xs
    f = t / dt
    i = min(int(f), len(cache) - 2)
    x = cache[i] * (1 - (f - i)) + cache[i + 1] * (f - i)
    honk = 0.0
    for (a, b) in c["honk"]:
        if a <= t <= b:
            u = (t - a) / (b - a)
            honk = max(honk, math.sin(u * math.pi) ** 0.5)
    return dict(x=x, vx=c["vx"](t), brake=c["brake"](t), honk=honk)

# ----------------------------------------------------------------- peatones
NPCS = [
    dict(x0=2100.0, v=-52.0, y=802.0, scale=0.6, params=dict(jacket="#2a6f86", jeans="#3a3a44", shirt="#d8d0c0", shirt2="#b0a898",
         hair_root="#2a1a14", hair_tip="#4a2a1e", skin="#8a5a3a", boots="#2a2a30", quiff=0.0, glasses=False, chain_on=False), ph=0.0),
    dict(x0=1250.0, v=40.0, y=794.0, scale=0.58, params=dict(jacket="#a83a4a", jeans="#1f2a44", shirt="#e8e0d0", shirt2="#cfc4b0",
         hair_root="#3a2a20", hair_tip="#6a4a30", skin="#f0c8a0", boots="#4a3a30", quiff=0.2, glasses=False, chain_on=False), ph=1.2),
    dict(x0=2950.0, v=-44.0, y=798.0, scale=0.6, params=dict(jacket="#d8a82a", jeans="#4a4a52", shirt="#2a2a30", shirt2="#4a4a52",
         hair_root="#1a1210", hair_tip="#1a1210", skin="#5a3a28", boots="#1a1a1e", quiff=0.0, glasses=True, chain_on=False), ph=2.4),
    dict(x0=1650.0, v=28.0, y=790.0, scale=0.56, params=dict(jacket="#5a7a4a", jeans="#6a6a74", shirt="#c8c0b0", shirt2="#a89880",
         hair_root="#c8a05a", hair_tip="#c8a05a", skin="#e8b890", boots="#3a2a22", quiff=0.4, glasses=False, chain_on=False), ph=3.3),
]

def npc_pose(n, t):
    x = n["x0"] + n["v"] * t
    face = 0.0 if n["v"] > 0 else 180.0
    stride = 120.0
    ph = abs(n["v"]) * t / stride * math.pi + n["ph"]
    amp = 0.75
    return x, dict(amp=amp, phase=ph if n["v"] > 0 else -ph, yaw=face, lean=3.0, shoulder_twist=6, breath=math.sin(t * 2 + n["ph"]))
