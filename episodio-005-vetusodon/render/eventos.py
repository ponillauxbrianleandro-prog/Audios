#!/usr/bin/env python3
"""Catálogo de EVENTOS visibles del paisaje (solo fauna y flora del Pérmico tardío: sin flores, pasto, aves ni dinosaurios).

Cada plano trae `evento=[(t, nombre)]` (planos.json): un evento nuevo cada ≤ 2 s. Aquí cada nombre se dibuja con su propia duración
y de forma determinista (semilla del plano + índice). Los eventos se dibujan ya compuestos (antes del `post`), con desenfoque de
profundidad de campo según su distancia.

  preparar(shot)                    crea shot["eventos"] (instancias) y shot["viento"] (multiplicador de ráfaga)
  dibujar(img, cam, t, ctx)         dibuja los eventos activos en el instante t del plano
"""
import hashlib
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine as E
import world
import creature
from cine import actor, p_walk, p_idle, THR, LYS, DII, ANF, dist_at, bank_z

DUR = dict(viento_hojas=2.4, insecto_vuelo=2.0, libelula=2.4, polvo_aire=2.2, hoja_cae=2.6, anfibio_orilla=2.2, insecto_tierra=2.4, cucaracha=2.0,
           ondas_agua=2.4, burbujas=2.2, cinodonte_pequeno=2.4, esporas=2.2, diictodon_asoma=2.6, manada_lejana=3.6, remolino=2.8, ceniza=2.4,
           ramas_quiebran=2.2, rayo_lejano=1.0, humo=3.2, lluvia=2.2, espejismo=2.6)


def _rng(*c):
    h = hashlib.sha256("|".join(map(str, c)).encode()).digest()
    return np.random.default_rng(int.from_bytes(h[:8], "little"))


def _bump(a, d):
    x = np.clip(a / d, 0, 1)
    return float(np.sin(np.pi * x) ** 1.5)


def preparar(shot):
    """Instancias de evento del plano y curva de viento."""
    pl = shot["plano"]
    ev = []
    for i, (t0, nombre) in enumerate(pl.get("evento", [])):
        ev.append(dict(t0=float(t0), nombre=nombre, dur=DUR.get(nombre, 2.0), i=i, seed=_rng("ev", shot["seed"], i, nombre).integers(0, 10 ** 9).item()))
    shot["eventos"] = ev
    ráf = [(e["t0"], e["dur"]) for e in ev if e["nombre"] in ("viento_hojas", "ramas_quiebran", "remolino")]

    def viento(t):
        return 1.0 + sum(2.3 * _bump(t - a, d) for a, d in ráf)
    shot["viento"] = viento


# ------------------------------------------------------------------ utilidades de dibujo
def _sig(cam, z, ctx):
    return float(E._coc(cam, max(z, 0.3), ctx["zf"], ctx["ap"]))


def _tile_put(img, tile, col, x0, y0, gain=1.0):
    col = np.asarray(col, np.float32)
    E._put(img, tile[..., None] * col * gain, tile * gain, x0, y0)


def _disco(img, u, v, r, col, a, blur=0.0):
    pad = int(r * 2 + blur * 3 + 3)
    t = np.zeros((2 * pad, 2 * pad), np.float32)
    cv2.circle(t, (int(pad * 16), int(pad * 16)), int(max(r, 0.4) * 16), 1.0, -1, cv2.LINE_AA, 4)
    if blur > 0.3:
        t = cv2.GaussianBlur(t, (0, 0), blur)
    _tile_put(img, t, col, int(u) - pad, int(v) - pad, a)


def _elipse(img, u, v, rx, ry, ang, col, a, blur=0.0):
    pad = int(max(rx, ry) * 1.6 + blur * 3 + 3)
    t = np.zeros((2 * pad, 2 * pad), np.float32)
    cv2.ellipse(t, (int(pad * 16), int(pad * 16)), (int(max(rx, 0.4) * 16), int(max(ry, 0.4) * 16)), float(np.degrees(ang)), 0, 360, 1.0, -1, cv2.LINE_AA, 4)
    if blur > 0.3:
        t = cv2.GaussianBlur(t, (0, 0), blur)
    _tile_put(img, t, col, int(u) - pad, int(v) - pad, a)


def _linea(img, p0, p1, w, col, a, blur=0.0):
    x0, y0 = min(p0[0], p1[0]) - w * 2 - 4, min(p0[1], p1[1]) - w * 2 - 4
    x1, y1 = max(p0[0], p1[0]) + w * 2 + 4, max(p0[1], p1[1]) + w * 2 + 4
    wd, ht = int(x1 - x0) + 1, int(y1 - y0) + 1
    if wd < 2 or ht < 2 or wd > 2000 or ht > 2000:
        return
    t = np.zeros((ht, wd), np.float32)
    cv2.line(t, (int((p0[0] - x0) * 16), int((p0[1] - y0) * 16)), (int((p1[0] - x0) * 16), int((p1[1] - y0) * 16)), 1.0, max(1, int(round(w))), cv2.LINE_AA, 4)
    if blur > 0.3:
        t = cv2.GaussianBlur(t, (0, 0), blur)
    _tile_put(img, t, col, int(x0), int(y0), a)


def _punto_delante(cam, frac, prof, y):
    """Punto del mundo delante de la cámara: frac (−1..1) del ancho visible a esa profundidad."""
    fwd = np.array([cam.s, 0.0, cam.c])
    der = np.array([cam.c, 0.0, -cam.s])
    half = prof * (cam.W / 2) / cam.f
    return cam.pos + fwd * prof + der * (frac * half) + np.array([0.0, y, 0.0])


def _prof_para_fila(cam, v_frac, lo=1.2, hi=30.0):
    """Profundidad a la que el suelo (y=0) cae en la fila v_frac·H."""
    dv = max(v_frac * cam.H - cam.vh, 8.0)
    return float(np.clip(cam.f * cam.pos[1] / dv, lo, hi))


def _px(cam, P):
    u, v, z = cam.project(P)
    return float(u), float(v), float(z)


# ------------------------------------------------------------------ insectos y fauna menuda
def _insecto(img, cam, ctx, P, dirv, tam, col_cuerpo, col_ala, fase, alas=4):
    """Insecto visto de lado/arriba: cuerpo, cabeza y alas batiendo."""
    u0, v0, z0 = _px(cam, P)
    if z0 < 0.6:
        return
    s = tam * cam.f / z0
    if s < 1.6 or not (-80 < u0 < cam.W + 80 and -80 < v0 < cam.H + 80):
        return
    u1, v1, _ = _px(cam, P + dirv * 0.03)
    d = np.array([u1 - u0, v1 - v0])
    n = np.linalg.norm(d)
    d = d / n if n > 1e-6 else np.array([1.0, 0.0])
    nrm = np.array([-d[1], d[0]])
    sg = 0.4 + _sig(cam, z0, ctx) * 0.7
    cu = np.array([u0, v0])
    beat = 0.45 + 0.55 * abs(np.sin(fase))
    for k, off in enumerate((-0.12, 0.10) if alas == 4 else (0.0,)):
        for sd in (-1, 1):
            wc = cu + d * s * off + nrm * sd * s * 0.45 * beat
            _elipse(img, wc[0], wc[1], s * 0.55, s * 0.14, np.arctan2(nrm[1] * sd, nrm[0] * sd) + 0.25 * sd, col_ala, 0.30, sg + 0.6)
    _linea(img, tuple(cu - d * s * 0.5), tuple(cu + d * s * 0.5), max(1.5, s * 0.14), col_cuerpo, 0.95, sg)
    _disco(img, *(cu + d * s * 0.55), s * 0.10, col_cuerpo, 0.95, sg)


def ev_insecto_vuelo(img, cam, t, a, ctx, e, r, camE):
    fr0, fr1 = r.uniform(-0.9, -0.2), r.uniform(0.1, 0.9)
    prof = r.uniform(2.2, 5.5)
    y0 = r.uniform(0.35, 1.2)
    w = a / e["dur"]
    fr = fr0 + (fr1 - fr0) * w + 0.10 * np.sin(5.2 * a + e["i"]) + 0.05 * np.sin(11 * a)
    y = y0 + 0.25 * np.sin(3.1 * a + 1.0) + 0.1 * np.sin(8 * a)
    P = _punto_delante(camE, fr, prof + 0.4 * np.sin(2.4 * a), y)
    dv = _punto_delante(camE, fr1 - fr0, 0.0, 0.0) - camE.pos
    d3 = np.array([camE.c, 0.1 * np.cos(3.1 * a), -camE.s]) * np.sign(fr1 - fr0)
    env = min(1.0, a / 0.2, (e["dur"] - a) / 0.25)
    _insecto(img, cam, ctx, P, d3, 0.15, (0.05, 0.04, 0.04), (0.95, 0.95, 0.9), a * 150 + e["i"], 4)


def ev_libelula(img, cam, t, a, ctx, e, r, camE):
    sgn = r.choice([-1, 1])
    prof = r.uniform(3.0, 7.0)
    w = a / e["dur"]
    fr = sgn * (-0.9 + 1.8 * w ** 0.9) + 0.08 * np.sin(3 * a)
    hover = np.exp(-((w - 0.5) / 0.12) ** 2)
    fr = fr * (1 - 0.35 * hover) + (sgn * 0.0)
    y = 0.8 + r.uniform(0.0, 0.7) + 0.2 * np.sin(2.2 * a) + 0.12 * hover * np.sin(14 * a)
    P = _punto_delante(camE, fr, prof, y)
    d3 = np.array([camE.c * sgn, 0.0, -camE.s * sgn])
    # cuerpo largo y delgado + 4 alas
    u0, v0, z0 = _px(cam, P)
    if z0 < 0.8:
        return
    s = 0.42 * cam.f / z0
    if s < 3:
        return
    u1, v1, _ = _px(cam, P + d3 * 0.03)
    d = np.array([u1 - u0, v1 - v0])
    d = d / (np.linalg.norm(d) + 1e-6)
    nrm = np.array([-d[1], d[0]])
    sg = 0.5 + _sig(cam, z0, ctx) * 0.7
    c = np.array([u0, v0])
    beat = 0.5 + 0.5 * abs(np.sin(a * 95 + e["i"]))
    for off in (-0.02, 0.14):
        for sd in (-1, 1):
            wc = c + d * s * off + nrm * sd * s * (0.40 * beat + 0.10)
            _elipse(img, wc[0], wc[1], s * 0.55, s * 0.10, np.arctan2(nrm[1] * sd, nrm[0] * sd) + 0.2 * sd, (0.92, 0.95, 0.96), 0.34, sg + 0.5)
    _linea(img, tuple(c - d * s * 0.62), tuple(c + d * s * 0.32), max(1.6, s * 0.075), (0.10, 0.20, 0.22), 0.95, sg)
    _disco(img, *(c + d * s * 0.36), s * 0.075, (0.10, 0.20, 0.22), 0.95, sg)


def ev_insecto_tierra(img, cam, t, a, ctx, e, r, camE, cucaracha=False):
    prof = _prof_para_fila(camE, r.uniform(0.66, 0.82), 1.4, 9.0)
    sgn = r.choice([-1, 1])
    vel = (0.34 if cucaracha else 0.15) * r.uniform(0.9, 1.2)
    x0 = _punto_delante(camE, sgn * r.uniform(0.5, 0.9), prof, 0.0)
    dir3 = np.array([-camE.c * sgn, 0.0, camE.s * sgn])
    P = x0 + dir3 * vel * a
    u0, v0, z0 = _px(cam, P)
    if z0 < 0.6:
        return
    tam = 0.15 if cucaracha else 0.10
    s = tam * cam.f / z0
    if s < 2.5:
        return
    u1, v1, _ = _px(cam, P + dir3 * 0.03)
    d = np.array([u1 - u0, v1 - v0])
    d = d / (np.linalg.norm(d) + 1e-6)
    nrm = np.array([-d[1], d[0]])
    sg = 0.4 + _sig(cam, z0, ctx) * 0.7
    c = np.array([u0, v0])
    # --- bicho del suelo con volumen: sombra, 6 patas de dos tramos (pisada en trípode), cuerpo en tres partes con brillo y antenas ---
    # (los tamaños y la marcha no cambian; en los insertos el bicho llena buena parte del cuadro y el dibujo plano de antes se veía tosco)
    abajo = np.array([0.0, 1.0])
    if d[0] < 0:                                                 # el cuerpo se dibuja siempre con la cabeza en el sentido de la marcha
        pass
    chit = np.array([0.30, 0.15, 0.07]) if cucaracha else np.array([0.12, 0.09, 0.07])
    luz = np.array([0.62, 0.38, 0.16]) if cucaracha else np.array([0.36, 0.28, 0.16])
    pata = (0.07, 0.04, 0.03)
    _elipse(img, c[0], c[1] + s * 0.34, s * 0.72, s * 0.14, 0.0, (0.04, 0.025, 0.02), 0.34, sg + 1.2)                    # sombra en el suelo
    fase = a * (26 if cucaracha else 14)
    for lado, grosor, alfa in ((-1, 0.040, 0.70), (1, 0.052, 0.96)):                                                     # patas lejanas (más tenues) y cercanas
        for k in range(3):
            ph = np.sin(fase + k * 2.1 + (0.0 if lado > 0 else np.pi))
            sep = (1 - k) * 0.20
            cadera = c + d * s * (0.30 - 0.30 * k) + abajo * s * (0.10 + 0.03 * lado)
            rodilla = cadera + d * s * (sep * 1.2 + 0.07 * ph) + abajo * s * (-0.06 - 0.07 * max(ph, 0.0))
            pie = rodilla + d * s * (sep * 0.5 + 0.13 * ph) + abajo * s * (0.40 - 0.09 * max(ph, 0.0))
            _linea(img, tuple(cadera), tuple(rodilla), max(1.0, s * grosor), pata, alfa, sg)
            _linea(img, tuple(rodilla), tuple(pie), max(1.0, s * grosor * 0.8), pata, alfa, sg)
    ang = np.arctan2(d[1], d[0])
    _elipse(img, *(c - d * s * 0.30), s * 0.34, s * 0.25, ang, tuple(chit), 0.98, sg)                                    # abdomen
    _elipse(img, *(c + d * s * 0.04), s * 0.27, s * 0.22, ang, tuple(chit * 0.85), 0.98, sg)                           # tórax
    _elipse(img, *(c + d * s * 0.40), s * 0.15, s * 0.13, ang, tuple(chit * 0.75), 0.98, sg)                            # cabeza
    for ctr, rx, ry in ((c - d * s * 0.30, 0.30, 0.17), (c + d * s * 0.04, 0.22, 0.12)):                                # lomo iluminado
        _elipse(img, *(ctr - abajo * s * 0.07), s * rx, s * ry, ang, tuple(luz), 0.70, sg + 0.6)
    _linea(img, tuple(c - d * s * 0.62 - abajo * s * 0.03), tuple(c + d * s * 0.06 - abajo * s * 0.03), max(1.0, s * 0.020), (0.05, 0.03, 0.02), 0.75, sg)   # línea entre élitros
    _elipse(img, *(c - d * s * 0.34 - abajo * s * 0.13), s * 0.12, s * 0.035, ang, (0.96, 0.86, 0.62), 0.55, sg + 0.4)                                  # brillo
    for sd in (-1, 1):                                                                                                    # antenas (con codo)
        ant0 = c + d * s * 0.50 - abajo * s * 0.04
        ant1 = ant0 + d * s * (0.34 if cucaracha else 0.20) + abajo * s * (-0.20 * sd) + abajo * s * 0.03 * np.sin(a * 9 + sd)
        ant2 = ant1 + d * s * (0.34 if cucaracha else 0.16) + abajo * s * (-0.10 * sd) + abajo * s * 0.05 * np.sin(a * 11 + 2 * sd)
        _linea(img, tuple(ant0), tuple(ant1), max(1.0, s * 0.026), (0.10, 0.06, 0.04), 0.9, sg)
        _linea(img, tuple(ant1), tuple(ant2), max(1.0, s * 0.020), (0.10, 0.06, 0.04), 0.9, sg)
    ojo = c + d * s * 0.46 - abajo * s * 0.05
    _disco(img, ojo[0], ojo[1], max(1.0, s * 0.035), (0.02, 0.02, 0.02), 0.95, 0.0)                                       # ojo negro


def ev_hoja_cae(img, cam, t, a, ctx, e, r, camE):
    prof = r.uniform(2.5, 6.0)
    w = a / e["dur"]
    fr = r.uniform(-0.6, 0.6) + 0.35 * np.sin(2.1 * a + 1.0) + 0.25 * w
    y = 3.4 * (1 - w) ** 1.15 + 0.15
    P = _punto_delante(camE, fr, prof, y)
    u0, v0, z0 = _px(cam, P)
    if z0 < 0.6:
        return
    s = 0.17 * cam.f / z0
    if s < 3:
        return
    ang = a * 3.2 + e["i"]
    sg = 0.5 + _sig(cam, z0, ctx) * 0.7
    col = np.array([0.46, 0.36, 0.14]) * (0.8 + 0.4 * r.random())
    _elipse(img, u0, v0, s * 0.5, s * 0.17 * (0.35 + 0.65 * abs(np.sin(a * 4.0 + e["i"]))), ang, col, 0.96, sg)
    _linea(img, (u0 - np.cos(ang) * s * 0.5, v0 - np.sin(ang) * s * 0.5), (u0 + np.cos(ang) * s * 0.5, v0 + np.sin(ang) * s * 0.5), max(1.0, s * 0.03), (0.25, 0.18, 0.08), 0.8, sg)


def ev_viento_hojas(img, cam, t, a, ctx, e, r, camE):
    n = 9
    w = a / e["dur"]
    for i in range(n):
        rr = np.random.default_rng(e["seed"] + i * 17)
        prof = rr.uniform(2.0, 8.0)
        sgn = 1
        fr = -1.3 + 2.8 * np.clip(w * rr.uniform(0.8, 1.3) + rr.uniform(-0.15, 0.1), -0.2, 1.4)
        y = rr.uniform(0.3, 2.6) + 0.35 * np.sin(5 * a + i) - 0.25 * w
        P = _punto_delante(camE, fr, prof, y)
        u0, v0, z0 = _px(cam, P)
        if z0 < 0.6:
            continue
        s = rr.uniform(0.10, 0.2) * cam.f / z0
        if s < 2.5:
            continue
        ang = a * rr.uniform(4, 9) + i
        sg = 0.5 + _sig(cam, z0, ctx) * 0.7
        col = np.array([0.42, 0.40, 0.16]) * rr.uniform(0.8, 1.25)
        _elipse(img, u0, v0, s * 0.5, s * 0.16 * (0.3 + 0.7 * abs(np.sin(a * 6 + i))), ang, col, 0.95, sg)


def ev_polvo_aire(img, cam, t, a, ctx, e, r, camE):
    w = a / e["dur"]
    env = _bump(a, e["dur"])
    sgn = r.choice([-1, 1])
    cx = cam.W * (0.5 + sgn * (-0.55 + 1.1 * w))
    cy = cam.H * r.uniform(0.55, 0.78)
    col = np.array(ctx["wx"].get("dust_col", (0.78, 0.70, 0.60)), np.float32) * 0.74     # polvo ambarino, no un blanco: sobre suelo oscuro 7 manchas al 34 % se apilaban en un resplandor quemado
    for i in range(7):
        rr = np.random.default_rng(e["seed"] + i)
        ox, oy = rr.normal(0, cam.W * 0.09), rr.normal(0, cam.H * 0.035)
        rad = rr.uniform(0.07, 0.16) * cam.W
        _elipse(img, cx + ox, cy + oy - 18 * w * ctx["k"] * 20, rad * 1.3, rad * 0.55, 0, col, 0.17 * env, rad * 0.30)


def ev_esporas(img, cam, t, a, ctx, e, r, camE):
    w = a / e["dur"]
    env = _bump(a, e["dur"])
    ox, oy = cam.W * r.uniform(0.25, 0.75), cam.H * r.uniform(0.62, 0.85)
    col = np.array(ctx["wx"].get("mote_col", (1.0, 0.95, 0.6)), np.float32)
    for i in range(34):
        rr = np.random.default_rng(e["seed"] + i * 3)
        dx = rr.normal(0, cam.W * 0.05) + 40 * ctx["k"] * 6 * w * rr.uniform(0.3, 1.0)
        dy = -rr.uniform(0.05, 0.4) * cam.H * (0.2 + w) + 12 * np.sin(6 * a + i)
        s = rr.uniform(2.6, 6.0) * ctx["k"] * 1.6
        _disco(img, ox + dx, oy + dy, s, col, 0.75 * env, 0.7)
        _disco(img, ox + dx, oy + dy, s * 2.4, col, 0.10 * env, 2.0)


def ev_ceniza(img, cam, t, a, ctx, e, r, camE):
    env = min(1.0, a / 0.3, (e["dur"] - a) / 0.5)
    n = 70
    for i in range(n):
        rr = np.random.default_rng(e["seed"] + i * 5)
        x = (rr.uniform(0, cam.W) + 60 * ctx["k"] * a * rr.uniform(0.4, 1.4) + 14 * np.sin(2 * a + i)) % cam.W
        y = (rr.uniform(-0.2, 1.0) * cam.H + 150 * ctx["k"] * a * rr.uniform(0.5, 1.5)) % cam.H
        s = rr.uniform(1.2, 4.6) * ctx["k"] * 1.5
        g = rr.uniform(0.30, 0.62)
        _elipse(img, x, y, s, s * rr.uniform(0.4, 1.0), a * rr.uniform(1, 4), (g, g * 0.97, g * 0.95), 0.80 * env, 0.6 + (s > 4.0) * 0.7)


def ev_lluvia(img, cam, t, a, ctx, e, r, camE):
    env = _bump(a, e["dur"])
    rr = np.random.default_rng(int(t * 24) + 7 + e["seed"] % 1000)
    lay = np.zeros((cam.H, cam.W), np.float32)
    k = ctx["k"]
    for _ in range(int(1300 * k * k * env) + 20):
        x, y = rr.uniform(0, cam.W), rr.uniform(0, cam.H)
        ln = rr.uniform(16, 52) * k
        cv2.line(lay, (int(x), int(y)), (int(x - ln * 0.16), int(y + ln)), float(rr.uniform(0.3, 0.9)), 1, cv2.LINE_AA)
    lay = cv2.GaussianBlur(lay, (0, 0), 0.7)
    img += lay[..., None] * 0.24 * np.array([0.9, 0.95, 1.0], np.float32)
    img *= (1 - 0.12 * env)


def ev_ramas_quiebran(img, cam, t, a, ctx, e, r, camE):
    w = a / e["dur"]
    prof = r.uniform(3.0, 6.0)
    fr = r.uniform(-0.5, 0.5)
    y0 = r.uniform(2.6, 3.6)
    fall = np.clip((a - 0.45) / 1.2, 0, 1) ** 2
    P = _punto_delante(camE, fr + 0.1 * fall, prof, y0 - 2.5 * fall)
    u0, v0, z0 = _px(cam, P)
    if z0 < 0.8:
        return
    L = 1.1 * cam.f / z0
    ang = -0.15 + 1.3 * fall * (1 if fr > 0 else -1)
    p0 = np.array([u0, v0])
    d = np.array([np.cos(ang), np.sin(ang)])
    sg = 0.5 + _sig(cam, z0, ctx) * 0.6
    _linea(img, tuple(p0 - d * L * 0.5), tuple(p0 + d * L * 0.5), max(2.0, L * 0.045), (0.20, 0.13, 0.08), 0.97, sg)
    _linea(img, tuple(p0 + d * L * 0.1), tuple(p0 + d * L * 0.38 + np.array([-d[1], d[0]]) * L * 0.18), max(1.2, L * 0.025), (0.18, 0.12, 0.07), 0.95, sg)
    if a > 0.45:
        col = np.array(ctx["wx"].get("dust_col", (0.7, 0.62, 0.52)), np.float32)
        age = a - 0.45
        for i in range(5):
            rr = np.random.default_rng(e["seed"] + i)
            _elipse(img, u0 + rr.normal(0, L * 0.12), v0 + rr.normal(0, L * 0.05) + 6 * age * ctx["k"] * 8, L * 0.1 + 20 * age, L * 0.07 + 12 * age, 0, col, 0.35 * (1 - age / 1.8), L * 0.05)
        for i in range(8):                                       # hojas sueltas
            rr = np.random.default_rng(e["seed"] + 50 + i)
            ageh = np.clip(age * rr.uniform(0.6, 1.1), 0, 2)
            _elipse(img, u0 + rr.normal(0, L * 0.3) + 20 * ageh * ctx["k"] * 5, v0 + 40 * ageh * ctx["k"] * 12 * rr.uniform(0.5, 1.2), L * 0.05, L * 0.02, ageh * 4 + i, (0.30, 0.34, 0.12), 0.95, 0.6)


def ev_rayo_lejano(img, cam, t, a, ctx, e, r, camE):
    fr = r.uniform(-0.6, 0.6)
    flash = max(np.exp(-((a - 0.15) / 0.07) ** 2), 0.7 * np.exp(-((a - 0.42) / 0.09) ** 2))
    img += flash * 0.20 * np.array([0.85, 0.9, 1.0], np.float32)
    if a < 0.62:
        x = cam.W * (0.5 + 0.5 * fr)
        y = cam.vh - 8 * ctx["k"]
        pts = [(x, 0.0)]
        rr = np.random.default_rng(e["seed"])
        for k_ in range(1, 9):
            pts.append((pts[-1][0] + rr.normal(0, 22 * ctx["k"]), y * k_ / 8))
        for p0, p1 in zip(pts[:-1], pts[1:]):
            _linea(img, p0, p1, max(1.5, 3 * ctx["k"]), (1.0, 1.0, 1.0), 0.9 * flash, 1.2)
            _linea(img, p0, p1, max(3.0, 9 * ctx["k"]), (0.8, 0.85, 1.0), 0.35 * flash, 5.0)


def ev_humo(img, cam, t, a, ctx, e, r, camE):
    w = a / e["dur"]
    env = min(1.0, a / 0.5, (e["dur"] - a) / 0.8)
    u0 = cam.W * r.uniform(0.2, 0.8)
    v0 = cam.vh + r.uniform(6, 30) * ctx["k"]
    col = np.array(ctx["wx"].get("dust_col", (0.46, 0.43, 0.42)), np.float32) * 0.7
    for i in range(14):
        age = np.clip(a - i * 0.12, 0, 3)
        if age <= 0:
            continue
        rad = (10 + 26 * age) * ctx["k"] * 1.6
        _elipse(img, u0 + 22 * age * ctx["k"] * 3 * np.sin(1.2 * age + i), v0 - 90 * age * ctx["k"] * 1.8, rad, rad * 0.8, 0, col, 0.42 * env * (1 - age / 3.4), rad * 0.40)


def ev_remolino(img, cam, t, a, ctx, e, r, camE):
    env = _bump(a, e["dur"])
    prof = r.uniform(10, 22)
    P = _punto_delante(camE, r.uniform(-0.6, 0.6) + 0.25 * a / e["dur"], prof, 0.0)
    u0, v0, z0 = _px(cam, P)
    if z0 < 2:
        return
    col = np.array(ctx["wx"].get("dust_col", (0.78, 0.70, 0.60)), np.float32)
    h = 4.0 * cam.f / z0
    for i in range(90):
        q = i / 90.0
        ang = a * 9 + q * 22
        rad = (0.25 + 1.5 * q) * cam.f / z0
        x = u0 + np.cos(ang) * rad + 4 * q * np.sin(a * 2) * cam.f / z0
        y = v0 - q * h
        _elipse(img, x, y, 3 + 9 * q * ctx["k"] * 2, 2 + 5 * q * ctx["k"] * 2, 0, col, 0.55 * env * (0.4 + 0.6 * abs(np.sin(ang))), 2.0 + 2.5 * q)


def ev_espejismo(img, cam, t, a, ctx, e, r, camE):
    env = _bump(a, e["dur"])
    H, W = img.shape[:2]
    y0, y1 = int(max(0, cam.vh - 50 * ctx["k"] * 1.5)), int(min(H, cam.vh + 120 * ctx["k"] * 1.5))
    if y1 - y0 < 8:
        return
    rows = np.arange(y0, y1, dtype=np.float32)
    amp = 6.0 * ctx["k"] * 1.5 * env * np.exp(-((rows - cam.vh) / (60 * ctx["k"] * 1.5)) ** 2)
    off = amp * np.sin(0.09 * rows / ctx["k"] + a * 7.0)
    mapx = np.arange(W, dtype=np.float32)[None, :] + off[:, None]
    mapy = np.repeat(rows[:, None], W, axis=1)
    img[y0:y1] = cv2.remap(img[y0:y1].copy(), mapx.astype(np.float32), (mapy - y0).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


# ------------------------------------------------------------------ eventos del agua
def _agua_punto(cam, r, shot):
    """Punto de la orilla/agua donde dibujar ondas, burbujas y anfibios (cerca del eje de la cámara)."""
    pl = shot["plano"]
    dry = {"seco": 2.3, "extincion": 4.6}.get(pl["bioma"], 0.0)
    prof = _prof_para_fila(cam, r.uniform(0.60, 0.72), 2.0, 20.0)
    P = _punto_delante(cam, r.uniform(-0.5, 0.5), prof, 0.0)
    return P


def ev_ondas_agua(img, cam, t, a, ctx, e, r, camE):
    P = _agua_punto(camE, r, ctx["shot"])
    u0, v0, z0 = _px(cam, P)
    if z0 < 1.0:
        return
    for k_ in range(3):
        age = a - 0.35 * k_
        if age <= 0:
            continue
        rad = 0.10 + 0.34 * age
        rx = rad * cam.f / z0
        ry = max(1.0, rx * cam.pos[1] / z0 * 1.6)
        al = 0.55 * np.exp(-age * 0.7) * min(1.0, age / 0.1)
        _elipse(img, u0, v0, rx, ry, 0, (0.96, 0.98, 1.0), al * 0.9, 0.8)
        _elipse(img, u0, v0, max(rx - 2 * ctx["k"] * 1.5, 0.5), max(ry - 1, 0.5), 0, (0.2, 0.28, 0.30), al * 0.35, 0.8)
    if a < 0.5:                                                   # gotita que cae
        _disco(img, u0, v0 - (0.5 - a) * 0.8 * cam.f / z0, 2.0 * ctx["k"] * 1.5, (0.95, 0.98, 1.0), 0.8, 0.5)


def ev_burbujas(img, cam, t, a, ctx, e, r, camE):
    P = _agua_punto(camE, r, ctx["shot"])
    for i in range(6):
        rr = np.random.default_rng(e["seed"] + i)
        t0 = rr.uniform(0.0, 1.2)
        age = a - t0
        if not (0 < age < 0.9):
            continue
        Q = P + np.array([rr.normal(0, 0.10), 0.0, rr.normal(0, 0.08)])
        u0, v0, z0 = _px(cam, Q)
        if z0 < 0.8:
            continue
        rad = (0.04 + 0.03 * rr.random()) * cam.f / z0 * 1.4
        yy = v0 - age * 0.12 * cam.f / z0
        _disco(img, u0 + 3 * np.sin(age * 9 + i), yy, rad, (0.9, 0.97, 1.0), 0.35, 0.6)
        _disco(img, u0 + 3 * np.sin(age * 9 + i) - rad * 0.3, yy - rad * 0.3, max(rad * 0.28, 0.6), (1, 1, 1), 0.85, 0.3)
        if age > 0.8:
            _elipse(img, u0, v0, rad * 2.2, rad * 0.8, 0, (0.95, 0.98, 1.0), 0.4, 0.8)


def ev_anfibio_orilla(img, cam, t, a, ctx, e, r, camE):
    P = _agua_punto(camE, r, ctx["shot"])
    sgn = r.choice([-1, 1])
    salto = np.clip((a - 0.7) / 0.55, 0, 1)
    dirw = np.array([camE.c * sgn, 0.0, -camE.s * sgn])
    Q = P + dirw * 0.55 * salto + np.array([0.0, 0.22 * np.sin(np.pi * salto), 0.0])
    u0, v0, z0 = _px(cam, Q)
    if z0 < 0.8:
        return
    s = 0.34 * cam.f / z0
    sg = 0.4 + _sig(cam, z0, ctx) * 0.7
    if a > 1.25:                                                  # ya se zambulló: solo ondas y salpicadura
        age = a - 1.25
        uw, vw, _ = _px(cam, P + dirw * 0.55)
        for k_ in range(2):
            ag = age - 0.3 * k_
            if ag > 0:
                rx = (0.1 + 0.3 * ag) * cam.f / z0
                _elipse(img, uw, vw, rx, max(1.0, rx * 0.25), 0, (0.96, 0.98, 1.0), 0.45 * np.exp(-ag * 0.9), 0.8)
        for i in range(7):
            rr = np.random.default_rng(e["seed"] + i)
            hh = (rr.uniform(0.1, 0.35) * (age * 3.0 - 4.5 * age * age)) * cam.f / z0
            if hh > 0:
                _disco(img, uw + rr.normal(0, 8) * ctx["k"] * 1.5 * age * 3, vw - hh, 1.6 * ctx["k"] * 1.5, (0.95, 0.98, 1.0), 0.8, 0.5)
        return
    col = (0.12, 0.17, 0.10)
    ang = 0.15 * sgn
    _elipse(img, u0, v0, s * 0.5, s * 0.28, ang, col, 0.98, sg)
    _elipse(img, u0 + sgn * s * 0.5, v0 - s * 0.05, s * 0.2, s * 0.17, 0, col, 0.98, sg)
    for sd in (-1, 1):                                            # patas traseras
        _linea(img, (u0 - sgn * s * 0.35, v0 + s * 0.1), (u0 - sgn * s * (0.75 + 0.2 * salto), v0 + s * (0.25 - 0.2 * salto)), max(1.2, s * 0.08), col, 0.95, sg)
    _elipse(img, u0 + sgn * s * 0.55, v0 - s * 0.10, s * 0.04, s * 0.04, 0, (0.9, 0.85, 0.5), 0.9, 0.3)        # ojo
    _elipse(img, u0, v0 - s * 0.12, s * 0.35, s * 0.08, ang, (0.5, 0.55, 0.4), 0.28, sg)


# ------------------------------------------------------------------ eventos con animales (sprites del motor)
def _sprite_animal(img, cam, ctx, spec, pos, heading, pose, ss=1.3, clip=None):
    spr = creature.render(spec, cam, pos, heading, pose, ss=ss)
    if spr is None:
        return None
    rgb, al = spr["rgb"], spr["a"]
    x0, y0 = int(round(spr["x0"])), int(round(spr["y0"]))
    if clip is not None:                                          # recorta lo que queda por debajo de la fila `clip` (madriguera)
        rows = np.arange(y0, y0 + al.shape[0])
        m = (rows < clip).astype(np.float32)[:, None]
        rgb, al = rgb * m[..., None], al * m
    z = spr["zc"]
    rf = E._fog(rgb, al, z, ctx["wx"].get("fog", 1.0))
    sg = _sig(cam, z, ctx)
    if sg > 0.4:
        p = int(sg * 2.5) + 1
        rf = cv2.copyMakeBorder(rf, p, p, p, p, cv2.BORDER_CONSTANT, value=0)
        al = cv2.copyMakeBorder(al, p, p, p, p, cv2.BORDER_CONSTANT, value=0)
        rf, al = cv2.GaussianBlur(rf, (0, 0), sg), cv2.GaussianBlur(al, (0, 0), sg)
        x0, y0 = x0 - p, y0 - p
    E._put(img, rf, al, x0, y0)
    return spr


def ev_cinodonte_pequeno(img, cam, t, a, ctx, e, r, camE):
    prof = _prof_para_fila(camE, r.uniform(0.64, 0.78), 2.5, 9.0)
    sgn = r.choice([-1, 1])
    P0 = _punto_delante(camE, -sgn * 0.85, prof, 0.0)
    dirw = np.array([camE.c * sgn, 0.0, -camE.s * sgn])
    vel = 1.15
    pos = P0 + dirw * vel * a
    head = float(np.arctan2(dirw[2], dirw[0]))
    d = vel * a
    pose = dict(phase=d / (THR["speed"] * THR["period"]), walk=1.0, t=t, head_yaw=0.1 * np.sin(a * 6), head_pitch=0.05, bob=1.4, tail_amp=1.2)
    _sprite_animal(img, cam, ctx, THR, pos, head, pose, ss=1.4)


def ev_diictodon_asoma(img, cam, t, a, ctx, e, r, camE):
    prof = _prof_para_fila(camE, r.uniform(0.62, 0.74), 3.0, 10.0)
    P = _punto_delante(camE, r.uniform(-0.45, 0.45), prof, 0.0)
    u0, v0, z0 = _px(cam, P)
    if z0 < 1.0:
        return
    sc = DII["scale"]
    up = np.clip(a / 0.8, 0, 1) * (1 - np.clip((a - 1.9) / 0.6, 0, 1))              # sube, se queda, vuelve a entrar
    # montículo y agujero
    rad = 0.30 * cam.f / z0
    _elipse(img, u0, v0 + rad * 0.05, rad, rad * 0.30, 0, (0.30, 0.24, 0.17), 0.85, 1.2)
    _elipse(img, u0, v0, rad * 0.55, rad * 0.16, 0, (0.04, 0.03, 0.03), 0.95, 1.0)
    if up > 0.02:
        head_to_cam = float(np.arctan2(camE.pos[2] - P[2], camE.pos[0] - P[0]))
        pose = dict(phase=0.0, walk=0.0, t=t, head_yaw=0.35 * np.sin(a * 2.2), head_pitch=0.0, head_dy=0.02, tail_amp=0.5)
        pos = P + np.array([0.0, -0.20 * sc * (1 - up), 0.0])
        _sprite_animal(img, cam, ctx, DII, pos, head_to_cam + 0.3, pose, ss=1.5, clip=v0 + 2)
    for i in range(5):                                            # tierra que salta al asomar
        if 0.3 < a < 1.2:
            rr = np.random.default_rng(e["seed"] + i)
            age = a - 0.3
            _disco(img, u0 + rr.normal(0, rad * 0.5) * age, v0 - age * rr.uniform(0.2, 0.7) * rad + 3.0 * age ** 2 * rad, max(1.5, rad * 0.04), (0.35, 0.28, 0.19), 0.8, 0.5)


def ev_manada_lejana(img, cam, t, a, ctx, e, r, camE):
    prof = r.uniform(55, 85)
    sgn = r.choice([-1, 1])
    Pm = _punto_delante(camE, -sgn * 1.0, prof, 0.0)
    dirw = np.array([camE.c * sgn, 0.0, -camE.s * sgn])
    head = float(np.arctan2(dirw[2], dirw[0]))
    for i in range(5):
        rr = np.random.default_rng(e["seed"] + i)
        off = np.array([camE.s, 0, camE.c]) * rr.uniform(-4, 4)
        pos = Pm + dirw * (LYS["speed"] * (a + 0.5 * i) * 1.0 + 2.2 * i) + off
        d = LYS["speed"] * a
        pose = dict(phase=d / (LYS["speed"] * LYS["period"]) + i * 0.37, walk=1.0, t=t, head_yaw=0.0, head_pitch=0.08, bob=0.8)
        _sprite_animal(img, cam, ctx, LYS, pos, head, pose, ss=1.0)


EVENTO = dict(insecto_vuelo=ev_insecto_vuelo, libelula=ev_libelula, insecto_tierra=ev_insecto_tierra, cucaracha=lambda *a_, **k_: ev_insecto_tierra(*a_, cucaracha=True),
              hoja_cae=ev_hoja_cae, viento_hojas=ev_viento_hojas, polvo_aire=ev_polvo_aire, esporas=ev_esporas, ceniza=ev_ceniza, lluvia=ev_lluvia,
              ramas_quiebran=ev_ramas_quiebran, rayo_lejano=ev_rayo_lejano, humo=ev_humo, remolino=ev_remolino, espejismo=ev_espejismo,
              ondas_agua=ev_ondas_agua, burbujas=ev_burbujas, anfibio_orilla=ev_anfibio_orilla, cinodonte_pequeno=ev_cinodonte_pequeno,
              diictodon_asoma=ev_diictodon_asoma, manada_lejana=ev_manada_lejana)


def dibujar(img, cam, t, ctx):
    shot = ctx["shot"]
    W, H = cam.W, cam.H
    for e in shot.get("eventos", ()):
        a = t - e["t0"]
        if not (0.0 <= a <= e["dur"]):
            continue
        fn = EVENTO.get(e["nombre"])
        if fn is None:
            continue
        r = np.random.default_rng(e["seed"])
        camE = shot["cam"](e["t0"] + e["dur"] * 0.5, W, H)
        fn(img, cam, t, a, ctx, e, r, camE)
