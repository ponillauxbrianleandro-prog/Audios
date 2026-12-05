#!/usr/bin/env python3
"""Planos de paisaje v5: convierte un plano de `planos.json` (tipo de cámara, bioma, acción, eventos) en un `shot` del motor.

  construir(plano) → shot (dict compatible con capas.frame) con: cam, animals, focus, aperture, wx, fg, keep, seed, dur, eventos
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import world
import biomes
import cine as K
import eventos
from cine import (actor, track, land, finalize, unit, VET, GOR, PRO, DII, ANF, PAR, THR, LYS, p_idle, p_sniff, p_stalk, p_walk, p_eat, p_lie, p_fight,
                  p_alerta, p_drink, p_yawn, sm, dist_at, bank_z, shake, aim,
                  FG_L, FG_R, FG_LR, FG_REED, FG_BRANCH, FG_BRANCH_R, FG_LOW, FG_FRAME_R, FG_FRAME_L, FG_DRY)

_SEMILLA = [1000]
ALTURA_CABEZA = dict(comer=0.28, cavar=0.28, beber=0.26, olfatear=0.36, descansar=0.30)

REGIONES = {
    "ribera": dict(x=(-34, -4), orilla=0.0),
    "seco": dict(x=(-34, -4), orilla=2.3),
    "extincion": dict(x=(-34, -4), orilla=4.6),
    "pantano": dict(caja=(12, 58, 24, 86)),
    "bosque": dict(caja=(-118, -42, 50, 215)),
    "ladera": dict(caja=(60, 122, 100, 320)),
}
FG_POR_BIOMA = {"ribera": [FG_L, FG_LOW, FG_REED, FG_BRANCH], "pantano": [FG_REED, FG_L, FG_LR, FG_BRANCH_R], "bosque": [FG_L, FG_FRAME_R, FG_BRANCH, FG_LR],
                "ladera": [FG_FRAME_L, FG_FRAME_R, FG_LOW, FG_BRANCH_R], "seco": [FG_DRY, FG_LOW, FG_FRAME_L], "extincion": [FG_DRY, FG_FRAME_R]}

LUZ_WX = {"noche": biomes.NIGHT, "atardecer": biomes.DUSK, "mediodía": biomes.NOON, "tormenta": biomes.RAIN, "nublado": dict(cloud=0.95, mist=0.6, shadow=0.35),
          "fuego": biomes.DUSK, "amanecer": dict(mist=0.6, zenith=(0.60, 0.58, 0.70), horizon=(0.98, 0.82, 0.68))}
CLIMA_WX = {"polen": dict(motes=1.5, mote_col=(1.0, 0.95, 0.60)), "polvo": dict(dust=0.9, motes=1.1, mote_col=(0.9, 0.82, 0.66)),
            "ceniza": dict(motes=1.8, mote_col=(0.62, 0.60, 0.60), dust=0.5, plume=1.0, dust_col=(0.55, 0.52, 0.50)), "lluvia": biomes.RAIN,
            "nieve": dict(flurry=0.4, mist=0.5), "calor": dict(dust=0.5, wind=1.4)}


_ENC = None


def encuadre(pl):
    """Ajustes de cámara por plano calculados por afinar_encuadres.py (encuadres.json): lado, h, dist, fg0."""
    global _ENC
    if _ENC is None:
        r = Path(__file__).resolve().parent / "encuadres.json"
        _ENC = json.loads(r.read_text()) if r.exists() else {}
    return _ENC.get("%s_%s" % (pl["esc"], pl["k"]), {})


def _rng(*c):
    h = hashlib.sha256("|".join(map(str, c)).encode()).digest()
    return np.random.default_rng(int.from_bytes(h[:8], "little"))


def _tierra(x, z, dry=0.0, margen=1.2):
    return dist_at(x, z, dry) > margen


def ancla(bioma, rng):
    """Punto de tierra firme (x, z) del bioma donde pasa la acción."""
    R = REGIONES[bioma]
    if "x" in R:
        x = float(rng.uniform(*R["x"]))
        zb = bank_z(x, R["orilla"])
        return x, float(zb - rng.uniform(1.6, 3.4))
    x0, x1, z0, z1 = R["caja"]
    for _ in range(300):
        x, z = float(rng.uniform(x0, x1)), float(rng.uniform(z0, z1))
        if _tierra(x, z, 0.0, 2.0):
            return x, z
    return float((x0 + x1) / 2), float((z0 + z1) / 2)


def wx_de(bioma, clima, luz, extra=None):
    wx = {}
    for d in (LUZ_WX.get(luz.split(">")[0].strip()), CLIMA_WX.get(clima), extra):
        if d:
            wx.update(d)
    return wx


# ------------------------------------------------------------------ acciones del animal
def p_cavar():
    def f(t, d):
        j = max(0.0, np.sin(t * 5.5)) ** 2
        return dict(phase=t * 2.4, walk=0.55, t=t, drop=0.06, head_dy=-0.16 + 0.03 * j, head_pitch=0.55 - 0.15 * j, head_yaw=0.10 * np.sin(t * 1.1), bob=0.8, tail_amp=1.0)
    return f


def p_rascar(lado=1.0):
    def f(t, d):
        j = max(0.0, np.sin(t * 7.0))
        return dict(phase=0.0, walk=0.0, t=t, head_yaw=lado * (0.75 + 0.1 * j), head_pitch=0.30 + 0.12 * j, head_dy=-0.04, tail_amp=1.4, bob=0.6 * j)
    return f


def p_mirar(lado=1.0):
    def f(t, d):
        return dict(phase=0.0, walk=0.0, t=t, head_yaw=lado * (0.55 + 0.08 * np.sin(t * 1.3)), head_pitch=0.0 + 0.04 * np.sin(t * 0.8), head_dy=0.03, tail_amp=0.9)
    return f


def _sm(x):
    x = float(np.clip(x, 0, 1))
    return x * x * (3 - 2 * x)


def p_amasar():
    """Amasar con las manos delanteras (como el gato con la frazada); el cuerpo apoyado, la cabeza gacha, los ojos entornados por el gusto."""
    def f(t, d):
        return dict(phase=0.0, walk=0.0, t=t, knead=1.0, kphase=t * 1.15, crouch=0.40, drop=0.02, head_dy=-0.10, head_pitch=0.34 + 0.04 * np.sin(t * 1.15),
                    head_yaw=0.06 * np.sin(t * 0.6), tail_amp=0.6)
    return f


def p_rastro():
    """Sigue un rastro con el hocico pegado al suelo: avanza despacio, olfatea a golpecitos, zigzaguea."""
    def f(t, d):
        return dict(phase=d / (VET["speed"] * VET["period"]), walk=0.8, t=t, drop=0.07, head_dy=-0.15, head_pitch=0.50 + 0.07 * np.sin(t * 11),
                    head_yaw=0.30 * np.sin(t * 2.0), bob=0.5, tail_amp=0.8)
    return f


def actor_libre(spec, p0, ang, estado, ss=1.6):
    """Actor con rumbo y altura que cambian en el tiempo. estado(t) → dict(pose, dx, dy, dz, dh): desplazamiento (m), altura (m) y giro (rad) respecto del inicio."""
    def pos(t):
        s = estado(t)
        return np.array([p0[0] + s.get("dx", 0.0), s.get("dy", 0.0), p0[1] + s.get("dz", 0.0)])

    def f(t):
        s = estado(t)
        return dict(spec=spec, pos=pos(t), heading=ang + s.get("dh", 0.0), pose=s["pose"], ss=ss)
    f.pos, f.spec, f.ang, f.vel = pos, spec, ang, 0.0
    return f


def actor_girar(spec, p0, ang):
    """Una vuelta completa en el lugar antes de acomodarse (el «girar tres veces» del perro, en versión de un giro)."""
    D = np.array([np.cos(ang), np.sin(ang)])

    def e(t):
        u = _sm((t - 0.35) / 2.3)
        gt = 2 * np.pi * u
        walk = 1.0 if 0.0 < u < 1.0 else 0.0
        return dict(dh=gt, dx=0.10 * np.sin(gt) * D[0], dz=0.10 * np.sin(gt) * D[1], pose=dict(phase=1.3 * t, walk=0.75 * walk, t=t, curl=0.45 * walk, bob=0.5, head_pitch=0.15,
                                                                                         head_yaw=0.25 * np.sin(t * 1.5), tail_amp=1.2))
    return actor_libre(spec, p0, ang, e)


def actor_cavar_girar_echarse(spec, p0, ang):
    """Escarba (0–1,2 s), gira (1,2–2,6 s) y se deja caer con el hocico sobre las patas."""
    cav = p_cavar()

    def e(t):
        g = _sm((t - 1.2) / 1.4)
        lie = _sm((t - 2.6) / 0.9)
        base = cav(t, 0.0)
        pose = dict(base)
        pose["walk"] = base["walk"] * (1 - _sm((t - 1.0) / 0.4)) + 0.7 * (1 if 1.2 < t < 2.6 else 0)
        pose["phase"] = 2.4 * t if t < 1.2 else 1.5 * t
        pose["curl"] = 0.5 * g * (1 - lie)
        pose["crouch"] = 1.0 * lie
        pose["head_dy"] = base["head_dy"] * (1 - lie) + (-0.20) * lie
        pose["head_pitch"] = base["head_pitch"] * (1 - lie) + 0.14 * lie
        return dict(dh=2 * np.pi * g, pose=pose)
    return actor_libre(spec, p0, ang, e)


def actor_jugar(spec, p0, ang):
    """Saltitos tras una pelusa: agacha, salta, a veces no llega y cae sentado; vuelve a intentar."""
    D = np.array([np.cos(ang), np.sin(ang)])

    def e(t):
        ph = (t % 1.25) / 1.25
        n = int(t // 1.25)
        crouch = 0.55 * _sm(ph / 0.22) * (1 - _sm((ph - 0.24) / 0.06))
        u = (ph - 0.26) / 0.34
        air = float(np.sin(np.pi * np.clip(u, 0, 1))) if 0 < u < 1 else 0.0
        fallo = (n == 1)                                                    # el segundo salto no llega: cae sentado
        alt = 0.30 * air * (0.6 if fallo else 1.0)
        sit = _sm((ph - 0.62) / 0.12) * (1 - _sm((ph - 0.92) / 0.08)) if fallo else 0.0
        dist = 0.22 * n + 0.22 * _sm(u)
        pose = dict(phase=0.0, walk=0.0, t=t, crouch=crouch, air=air, drop=-0.12 * sit + 0.03 * air, head_pitch=-0.10 * air - 0.05, head_dy=0.05 * air - 0.10 * crouch + 0.03 * sit,
                    tail_amp=1.8)
        return dict(dx=dist * D[0], dz=dist * D[1], dy=alt, pose=pose)
    return actor_libre(spec, p0, ang, e)


def accion_actor(spec, accion, p0, ang, rng, lado=1.0):
    """Actor del Vetusodon con la acción pedida (nunca solo camina: arranca la acción casi de inmediato)."""
    if accion == "caminar":
        return actor(spec, p0, ang, speed=float(rng.uniform(0.6, 0.95)), ss=1.6)
    if accion == "olfatear":
        return actor(spec, p0, ang, speed=0.7, stop=float(rng.uniform(0.5, 1.0)), go=float(rng.uniform(2.6, 3.4)), ss=1.6)
    if accion == "girar":
        return actor_girar(spec, p0, ang)
    if accion == "cavar_echarse":
        return actor_cavar_girar_echarse(spec, p0, ang)
    if accion == "jugar":
        return actor_jugar(spec, p0, ang)
    if accion == "rastrear":
        return actor(spec, p0, ang, speed=0.40, pose=p_rastro(), ss=1.6)
    pose = dict(comer=p_eat(), alerta=p_alerta(spec, 0.1 * lado), descansar=p_lie(), cavar=p_cavar(), beber=p_drink(t_up=2.4, t_in=0.2), bostezar=p_yawn(0.4),
                mirar_camara=p_mirar(lado), rascarse=p_rascar(lado), amasar=p_amasar())[accion]
    return actor(spec, p0, ang, speed=0.0, pose=pose, ss=1.6)


# ------------------------------------------------------------------ cámaras por tipo de plano
def _grua(bioma, a, dur, f=2000, alto=4.5, lado=3.2, atras=3.0):
    """Cámara que sube mirando al animal."""
    p = a.pos(dur * 0.5)
    D = unit(a.ang)
    S = np.array([D[1], -D[0]])

    def cam(t, W, H):
        e = sm(t / max(dur, 1e-3))
        pos = np.array([p[0] + S[0] * lado - D[0] * atras, 0.5 + alto * e, p[2] + S[1] * lado - D[1] * atras])
        tg = a.pos(t) + np.array([0, 0.25, 0])
        ff = f * W / 1920
        yaw, pitch = aim(W, H, ff, pos, tg, 0.55 - 0.12 * e)
        sy, sp = shake(t, 0.0003)
        return world.Camera(W, H, ff, pos, yaw + sy, pitch + sp)
    return dict(biome=bioma, cam=cam, animals=lambda t: [a(t)], focus=lambda t: float(np.hypot(*(a.pos(t)[[0, 2]] - p[[0, 2]]))) + 3.0, aperture=0.003,
                wx={}, fg_spec=(), through=False, actors=(a,), life_at=p, rot=None)


GA_DIST = (6.0, 8.0)                                                   # distancia de la cámara del gran angular al animal (m)
GA_F = 1300
SIL_CAM = (1.6, -2.8, 0.22, 2600)                                     # cámara del plano «silueta» (lado, adelante, altura, focal)


def construir(pl, extra_actores=(), wx_extra=None):
    """pl: un plano de planos.json. Devuelve el shot listo (con finalize y duración)."""
    rng = _rng("esc", pl["esc"], pl["k"])
    bioma, tipo, accion = pl["bioma"], pl["tipo"], pl["accion"]
    dur = pl["dur"]
    ax, az = ancla(bioma, rng)
    dry = REGIONES[bioma].get("orilla", 0.0)
    lado = float(rng.choice([-1.0, 1.0]))
    ang = float(rng.choice([0.0, np.pi]) + rng.uniform(-0.25, 0.25))
    fg = FG_POR_BIOMA[bioma][int(rng.integers(0, len(FG_POR_BIOMA[bioma])))]
    wx = wx_de(bioma, pl["clima"], pl["luz"], wx_extra)
    ov = encuadre(pl)
    lado = float(ov.get("lado", lado))
    if ov.get("fg0"):
        fg = ()
    if tipo == "silueta":
        wx.update(light=dict(sun=(0.30, 0.26, 0.22), amb=(0.20, 0.22, 0.28), fog=(0.92, 0.90, 0.86)), plant_tint=(0.45, 0.45, 0.48), shadow=0.2)
    sin_animal = tipo in ("inserto_insecto", "inserto_flora")
    a = accion_actor(VET, accion, (ax, az), ang, rng, lado)
    extras = tuple(extra_actores) if extra_actores else ()
    acts = (a,) + extras
    if tipo == "gran_angular":
        mx, mz = (float(v) for v in a.pos(dur * 0.5)[[0, 2]])                # encuadra el punto medio del recorrido (así el animal no se sale ni queda diminuto)
        dist = float(ov.get("dist", rng.uniform(GA_DIST[0], GA_DIST[1])))
        h = float(ov.get("h", 1.05))
        cp = np.array([mx - 2.2 * lado, h, mz - dist])
        yaw0 = float(np.arctan2(mx - cp[0], mz - cp[2]) - 0.05 * lado)
        pit = float(np.arctan((h - 0.35) / dist)) * 0.85 if h > 1.2 else 0.01
        sh = land(bioma, tuple(cp), yaw0, f=GA_F, pitch=pit, move=(0.30 * lado, 0.0, 0.10), dyaw=0.0, zf=float(np.hypot(mx - cp[0], mz - cp[2])), ap=0.0025, wx=wx, fg=fg, actors=acts)
    elif tipo == "picado":
        sh = track(bioma, a, cam=(float(ov.get("dist", 6.0)) * lado, -1.0, float(ov.get("h", 5.5))), f=1700, v=0.55, u=0.5, tgt=(0.0, 0.30), ap=0.003, wx=wx, fg=None, extra=extras,
                   tnom=dur * 0.5, pan=0.5)
    elif tipo == "grua":
        sh = _grua(bioma, a, dur, f=2200, alto=float(rng.uniform(3.5, 5.0)), lado=2.8 * lado, atras=2.5)
        sh["wx"] = wx
        sh["fg_spec"] = fg
        if extras:
            sh["animals"] = lambda t, a=a, ex=extras: [e(t) for e in ex] + [a(t)]
            sh["actors"] = acts
    elif sin_animal:
        y = 0.16 if tipo == "inserto_insecto" else 0.34
        pos = (ax, y, az - float(rng.uniform(2.0, 2.8)))
        seco = bioma in ("seco", "extincion")
        if tipo == "inserto_flora":
            fgl = [("fern", 2, 0.40 + 0.1 * lado, 1.20, 0.85, 1.15), ("horsetail", 3, 0.66 - 0.1 * lado, 1.14, 1.2, 1.05),
                   ("lycopsid", 1, 0.18, 1.12, 0.9, 0.55)] if not seco else [("fern_dry", 2, 0.42, 1.20, 0.85, 1.15), ("horsetail_dry", 3, 0.68, 1.14, 1.2, 1.05)]
        else:
            fgl = FG_DRY if seco else FG_LOW
        sh = land(bioma, pos, 0.05 * lado, f=4600 if tipo == "inserto_insecto" else 3400, pitch=0.01, move=(0.10 * lado, 0.0, 0.04), dyaw=0.01, zf=2.4, ap=0.006,
                  wx=wx, fg=fgl, actors=extras, life_at=np.array([ax, 0.0, az - 0.3]))
    else:
        cfg = dict(medio=dict(cam=(1.9 * lado, -2.4, 0.55), f=3000, tgt=(0.0, 0.34)), travelling=dict(cam=(2.4 * lado, 2.2, 0.50), f=2800, tgt=(0.3, 0.36)),
                   contrapicado=dict(cam=(1.0 * lado, -1.6, 0.12), f=2600, tgt=(0.0, 0.55)), primerisimo=dict(cam=(1.3 * lado, 1.6, 0.42), f=3200, tgt=(0.78, ALTURA_CABEZA.get(accion, 0.46))),
                   silueta=dict(cam=((ov.get("sil") or SIL_CAM)[0] * lado, (ov.get("sil") or SIL_CAM)[1], (ov.get("sil") or SIL_CAM)[2]), f=SIL_CAM[3], tgt=(0.0, 0.50)))[tipo]
        sh = track(bioma, a, cam=cfg["cam"], f=cfg["f"], v=0.58 if tipo != "contrapicado" else 0.40, u=0.5, tgt=cfg["tgt"], ap=0.006, wx=wx, fg=fg, extra=extras, tnom=dur * 0.5,
                   pan=1.0 if tipo != "travelling" else 0.4)
        if tipo == "primerisimo" and accion in ("caminar", "olfatear"):
            pass
    _SEMILLA[0] += 1
    sh["seed"] = int(_rng("seed", pl["esc"], pl["k"]).integers(1, 10 ** 9))
    sh["dur"] = dur
    sh["plano"] = pl
    sh["rng_seed"] = int(rng.integers(0, 10 ** 9))
    finalize(sh, dur)
    eventos.preparar(sh)
    return sh


def fotograma(sh, t, W=1280, H=720):
    """Fotograma del plano de paisaje (motor multiplano + eventos)."""
    import capas
    return capas.frame(sh, t, W, H, dur=sh["dur"], extra=eventos.dibujar)
