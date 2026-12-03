#!/usr/bin/env python3
"""Motor multiplano v5 — misma imagen que `engine.frame`, ~5-8 veces más rápido.

Idea: la vegetación de cada plano se hornea UNA vez en bandas de profundidad (RGBA uint8 premultiplicado, lienzo con margen); en cada
cuadro solo se desplaza/escala cada banda según cómo se movió la cámara (puntos de referencia proyectados con la cámara real) y se le
aplica el viento como un cizallamiento proporcional a la altura sobre la base (separable: curva por columna × altura por fila).
Lo muy cercano (z < ZN), las plantas pegadas a la cámara y los animales se dibujan cada cuadro con el motor de siempre.
Cielo y suelo (lo más caro) se calculan a media resolución y se amplían.

  frame(shot, t, W, H)   →  float32 RGB [0,1] (igual interfaz que engine.frame)
"""
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine as E
import world
import creature
import biomes
from util import lerp

# bandas de profundidad (m): finas cerca (hay más paralaje), anchas lejos
BANDAS = [(4.5, 6.5), (6.5, 9.0), (9.0, 12.5), (12.5, 18.0), (18.0, 26.0), (26.0, 38.0), (38.0, 56.0), (56.0, 85.0), (85.0, 140.0), (140.0, 1e9)]
ZN = 4.5                 # más cerca que esto se dibuja cada cuadro
Z_VIENTO = 95.0          # el viento solo mueve las bandas más cercanas
Z_BRUMA = 45.0           # la bruma de horizonte va entre las bandas lejanas y las medias
_CACHE = {}


# ------------------------------------------------------------------ clima de un plano (variables globales de `world`)
def clima(shot, W):
    B = biomes.BIOMES[shot["biome"]]
    wx = dict(B.get("wx", {}))
    wx.update(shot.get("wx", {}))
    if "dry" in B:
        wx.setdefault("dry", B["dry"])
    L = dict(E.DEF_LIGHT)
    L.update(wx.get("light", {}))
    world.SUN_COL = np.array(L["sun"], np.float32)
    world.SKY_AMB = np.array(L["amb"], np.float32)
    world.FOG_COL = np.array(L["fog"], np.float32)
    ptint = np.array(wx.get("plant_tint", (1, 1, 1)), np.float32)
    return dict(B=B, wx=wx, ptint=ptint, tint1=bool(np.all(ptint == 1)), fogd=wx.get("fog", 1.0), wind=wx.get("wind", 1.0))


# ------------------------------------------------------------------ horneado
def margenes(shot, cam0, tb, dur, W, H):
    """Margen del lienzo: lo que hace falta para cubrir el cuadro durante TODO el plano (cámaras largas que giran mucho necesitan más)."""
    cbz = world.Camera(W, H, cam0.f, cam0.pos, cam0.yaw, cam0.pitch)
    ex = ey = 0.0
    for zr in (6.0, 12.0, 30.0, 120.0):
        for t in np.linspace(0.0, dur, 9):
            s, tx, ty = _afin(cbz, shot["cam"](float(t), W, H), zr, W)
            for xf in (0.0, W):
                xc = (xf - tx) / s
                ex = max(ex, -xc, xc - W)
            for yf in (0.0, H):
                yc = (yf - ty) / s
                ey = max(ey, -yc, yc - H)
    return int(np.clip(ex + 0.08 * W, 0.14 * W, 1.5 * W)), int(np.clip(ey + 0.06 * H, 0.10 * H, 0.7 * H))

def hornear(shot, W, H, dur):
    E.setup()
    k = W / 1920.0
    cl = clima(shot, W)
    B, wx = cl["B"], cl["wx"]
    S = E.scene(shot["biome"])
    keep = E._keep_mask(shot, S)
    tb = 0.5 * dur
    cam0 = shot["cam"](tb, W, H)
    mx, my = margenes(shot, cam0, tb, dur, W, H)
    Wc, Hc = W + 2 * mx, H + 2 * my
    cb = world.Camera(Wc, Hc, cam0.f, cam0.pos, cam0.yaw, cam0.pitch)
    NC_T, NC_S = B.get("near_clear", (5.0, 1.2))
    T0, TS, TF = B.get("thin", (30.0, 170.0, 0.10))
    u, v, zc = cb.project(np.stack([S["X"], np.zeros_like(S["X"]), S["Z"]], 1))
    kf = np.clip(1.0 - (zc - T0) / TS, TF, 1.0)
    base = keep & (zc > ZN) & (u > -0.25 * Wc) & (u < 1.25 * Wc) & ~(S["tall"] & (zc < NC_T)) & ~(~S["tall"] & (zc < NC_S)) & (S["r"] < kf)
    zmul = 1.0 / np.sqrt(kf)
    zf0, ap = float(shot["focus"](tb)), shot.get("aperture", 0.004)
    grupos = {0: [], 1: [], 2: []}                      # reflejos y sombras: cerca · medio · lejos
    bandas = []
    hw, hh_ = Wc // 2, Hc // 2
    gref = {g: [np.zeros((hh_, hw, 4), np.float32), np.zeros((hh_, hw), np.float32)] for g in grupos}
    for (z0, z1) in BANDAS:
        m = base & (zc >= z0) & (zc < z1)
        if m.sum() < 3:
            continue
        items = E._plant_items(S, m, u, v, zc, zmul, cb, Wc, Hc)
        if not items:
            continue
        items.sort(key=lambda it: -it[0])
        comp = E._Composer(Wc, Hc, k)
        refl, refl_a, ps = E._pass(items, cb, tb, Wc, Hc, k, wx, zf0, ap, cl["ptint"], cl["tint1"], cl["fogd"], 0.0, comp)
        rgb, a = comp.finish()
        rgba = np.concatenate([rgb, a[..., None]], -1)
        rgba = np.clip(rgba * 255.0 + 0.5, 0, 255).astype(np.uint8)
        # viento: amplitud media, altura media y fila de base media de las plantas de la banda
        ths = np.array([it[2][3] for it in items], np.float32)
        amps = np.array([E._sway(it[2][4]) for it in items], np.float32)
        vs = np.array([it[2][1] for it in items], np.float32)
        zref = float(np.sqrt(z0 * min(z1, 260.0)))
        g = 0 if zref < 14 else (1 if zref < 45 else 2)
        ps = cv2.GaussianBlur(ps, (0, 0), 5 * k)
        r4 = np.concatenate([refl, refl_a[..., None]], -1)
        r4h = cv2.resize(r4, (hw, hh_), interpolation=cv2.INTER_AREA)
        psh = cv2.resize(ps, (hw, hh_), interpolation=cv2.INTER_AREA)
        R, P = gref[g]
        R[:] = R * (1 - r4h[..., 3:4]) + r4h                  # reflejo de la banda sobre lo acumulado (cerca delante)
        P[:] = np.maximum(P, psh)
        bandas.append(dict(z0=z0, z1=z1, zref=zref, rgba=rgba, amp=float((amps * ths).sum() / max(ths.sum(), 1e-6)),
                           hpx=float(ths.mean()), yb=float(vs.mean()), viento=zref < Z_VIENTO, n=len(items)))
    return dict(bandas=bandas, gref=gref, mm=(mx, my), cb=cb, tb=tb, zf=zf0, dur=dur, W=W, H=H)


def baked(shot, W, H, dur):
    key = (shot.get("seed", id(shot)), W, H)
    if key not in _CACHE:
        while len(_CACHE) >= 2:
            _CACHE.pop(next(iter(_CACHE)))
        _CACHE[key] = hornear(shot, W, H, dur)
    return _CACHE[key]


# ------------------------------------------------------------------ desplazamiento de una banda
def _afin(cb, cam, zref, W):
    """(s, tx, ty): lienzo de la banda → cuadro, a partir de dos puntos del suelo a la profundidad de la banda."""
    a = 0.4 * W * zref / cb.f
    f_, r_ = np.array([cb.s, 0.0, cb.c]), np.array([cb.c, 0.0, -cb.s])
    PL = cb.pos + f_ * zref - r_ * a
    PR = cb.pos + f_ * zref + r_ * a
    u0L, v0L, _ = cb.project(PL)
    u0R, v0R, _ = cb.project(PR)
    u1L, v1L, z1 = cam.project(PL)
    u1R, v1R, _ = cam.project(PR)
    if z1 < 0.3 or abs(u0R - u0L) < 1e-3:
        return 1.0, 0.0, 0.0
    s = (u1R - u1L) / (u0R - u0L)
    tx = 0.5 * (u1L + u1R) - s * 0.5 * (u0L + u0R)
    ty = 0.5 * (v1L + v1R) - s * 0.5 * (v0L + v0R)
    return float(s), float(tx), float(ty)


_G1D = {}


def _banda_en_cuadro(bd, bk, cam, t, W, H, viento):
    s, tx, ty = _afin(bk["cb"], cam, bd["zref"], W)
    rg = bd["rgba"]
    if not bd["viento"] or bd["amp"] <= 0.0:
        M = np.array([[s, 0, tx], [0, s, ty]], np.float32)
        return cv2.warpAffine(rg, M, (W, H), flags=cv2.INTER_LINEAR)
    xf = np.arange(W, dtype=np.float32)
    yf = np.arange(H, dtype=np.float32)
    xs = (xf - tx) / s
    ys = (yf - ty) / s
    # curva de viento por columna (racha que viaja + oscilación) y altura sobre la base por fila: separable
    ph = 0.011 * xs
    gust = 1.0 + 0.9 * np.maximum(0.0, np.sin(0.0042 * xs + 0.0021 * bd["zref"] * 30 * 0.01 - 0.45 * t)) ** 3
    wave = np.sin(1.3 * t + ph) + 0.5 * np.sin(2.9 * t + 1.7 * ph + 1.3)
    shear = (bd["amp"] * viento * gust * wave).astype(np.float32) * (0.9 if bd["zref"] > 30 else 1.0)
    alt = np.clip(bd["yb"] - ys, 0, 2.6 * bd["hpx"]).astype(np.float32)
    mapx = xs[None, :] - alt[:, None] * shear[None, :]
    mapy = np.repeat(ys[:, None], W, axis=1)
    return cv2.remap(rg, mapx.astype(np.float32), mapy.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)


def _compon(img, rgba8):
    f = rgba8.astype(np.float32) * (1.0 / 255.0)
    img *= (1.0 - f[..., 3:4])
    img += f[..., :3]


def _sombras_animal(spr, an, camh, hs, ws, wx):
    """Sombra proyectada y de contacto del animal, a media resolución."""
    P, R = spr["shadow"]
    z_an = spr["zc"]
    tmp = np.zeros((hs, ws), np.float32)
    tmp2 = np.zeros((hs, ws), np.float32)
    G = P - world.SUN * (P[:, 1] / world.SUN[1])[:, None]
    G[:, 1] = 0
    u, v, zc = camh.project(G)
    for i in range(len(P)):
        if zc[i] < 0.3 or not (0 <= u[i] < ws and 0 <= v[i] < hs):
            continue
        rx = R[i] * camh.f / zc[i] * 1.1
        ry = max(0.6, R[i] * camh.f * camh.pos[1] / zc[i] ** 2 * 1.5)
        cv2.ellipse(tmp, (int(u[i] * 16), int(v[i] * 16)), (int(rx * 16) + 1, int(ry * 16) + 1), 0, 0, 360, 1.0, -1, cv2.LINE_AA, 4)
    lowm = (P[:, 1] - R) < 0.10 * an["spec"]["scale"]
    G2 = P[lowm].copy()
    G2[:, 1] = 0
    u2, v2, z2 = camh.project(G2)
    R2 = R[lowm]
    for i in range(len(G2)):
        if z2[i] < 0.3 or not (0 <= u2[i] < ws and 0 <= v2[i] < hs):
            continue
        rx = R2[i] * camh.f / z2[i] * 1.5
        ry = max(0.6, R2[i] * camh.f * camh.pos[1] / z2[i] ** 2 * 2.2)
        cv2.ellipse(tmp2, (int(u2[i] * 16), int(v2[i] * 16)), (int(rx * 16) + 1, int(ry * 16) + 1), 0, 0, 360, 1.0, -1, cv2.LINE_AA, 4)
    sg = max(0.5, 0.015 * an["spec"]["scale"] ** 0.5 * camh.f / max(z_an, 0.3))
    sst = wx.get("shadow", 1.0)
    return cv2.GaussianBlur(tmp, (0, 0), sg) * 0.72 * sst, cv2.GaussianBlur(tmp2, (0, 0), sg * 0.5) * 0.55


# ------------------------------------------------------------------ cuadro
def frame(shot, t, W=1280, H=720, dur=None, extra=None):
    """extra: función opcional (img, cam, t, ctx) que dibuja eventos encima (antes de `post`)."""
    E.setup()
    dur = dur or shot.get("dur", 3.0)
    bk = baked(shot, W, H, dur)
    cl = clima(shot, W)
    wx, ptint, tint1, fogd = cl["wx"], cl["ptint"], cl["tint1"], cl["fogd"]
    k = W / 1920.0
    cam = shot["cam"](t, W, H)
    ws, hs = W // 2, H // 2
    camh = world.Camera(ws, hs, cam.f / 2, cam.pos, cam.yaw, cam.pitch)
    kh = k / 2
    zf = shot["focus"](t)
    ap = shot.get("aperture", 0.004)
    ventolera = float(shot.get("viento", lambda tt: 1.0)(t))

    # --- elementos de cada cuadro: animales, plantas muy cercanas, plantas pegadas a la cámara
    items = []
    shadow_h = np.zeros((hs, ws), np.float32)
    contact_h = np.zeros((hs, ws), np.float32)
    for an in shot["animals"](t):
        spr = creature.render(an["spec"], cam, an["pos"], an["heading"], an["pose"], ss=an.get("ss", 1.6))
        if spr is None:
            continue
        sh_, co_ = _sombras_animal(spr, an, camh, hs, ws, wx)
        shadow_h, contact_h = np.maximum(shadow_h, sh_), np.maximum(contact_h, co_)
        items.append((spr["zc"], "animal", spr))
    S = E.scene(shot["biome"])
    keep = E._keep_mask(shot, S)
    B = cl["B"]
    NC_T, NC_S = B.get("near_clear", (5.0, 1.2))
    T0, TS, TF = B.get("thin", (30.0, 170.0, 0.10))
    d2 = (S["X"] - cam.pos[0]) ** 2 + (S["Z"] - cam.pos[2]) ** 2
    cand = np.nonzero(keep & (d2 < (ZN * 1.7) ** 2))[0]
    if len(cand):
        Pn = np.stack([S["X"][cand], np.zeros(len(cand)), S["Z"][cand]], 1)
        u, v, zc = cam.project(Pn)
        kf = np.clip(1.0 - (zc - T0) / TS, TF, 1.0)
        ok = (zc > 0.35) & (zc <= ZN) & (u > -0.25 * W) & (u < 1.25 * W) & ~(S["tall"][cand] & (zc < NC_T)) & ~(~S["tall"][cand] & (zc < NC_S)) & (S["r"][cand] < kf)
        sub = {kk: (vv[cand] if hasattr(vv, "__len__") and len(vv) == len(S["X"]) else vv) for kk, vv in S.items()}
        items += E._plant_items(sub, ok, u, v, zc, 1.0 / np.sqrt(kf), cam, W, H)
    for fgp in shot.get("fg", ()):
        fu, fv, fz = cam.project(np.array([fgp["x"], fgp.get("y", 0.0), fgp["z"]]))
        if fz < 0.15:
            continue
        lst = E.LIB[fgp["kind"]]
        sp = lst[fgp.get("var", 0) % len(lst)]
        th = sp["a"].shape[0] / sp["ppm"] * fgp.get("sc", 1.0) * cam.f / fz
        items.append((float(fz), "plant", (float(fu), float(fv), sp, th, fgp["kind"], fgp.get("ph", 0.0), fgp.get("flip", False), 99.0)))
    items.sort(key=lambda it: -it[0])

    # --- pila de capas de lejos a cerca: bandas horneadas y segmentos dibujados en este cuadro
    bandas = sorted(bk["bandas"], key=lambda b: -b["zref"])
    pila, pos = [], 0
    refl = np.zeros((H, W, 3), np.float32)
    refl_a = np.zeros((H, W), np.float32)
    pshadow = np.zeros((H, W), np.float32)
    wind_f = cl["wind"] * ventolera

    def segmento(its):
        comp = E._Composer(W, H, k)
        r_, ra_, ps_ = E._pass(its, cam, t, W, H, k, wx, zf, ap, ptint, tint1, fogd, wind_f, comp)
        rgb, a = comp.finish()
        pila.append(("seg", rgb, a))
        return r_, ra_, ps_

    for b in bandas:
        its = []
        while pos < len(items) and items[pos][0] >= b["zref"]:
            its.append(items[pos])
            pos += 1
        if its:
            r_, ra_, ps_ = segmento(its)
            refl = r_ + refl * (1 - ra_)[..., None]
            refl_a = ra_ + refl_a * (1 - ra_)
            pshadow = np.maximum(pshadow, ps_)
        pila.append(("banda", b))
    if pos < len(items):
        r_, ra_, ps_ = segmento(items[pos:])
        refl = r_ + refl * (1 - ra_)[..., None]
        refl_a = ra_ + refl_a * (1 - ra_)
        pshadow = np.maximum(pshadow, ps_)

    # --- cielo y suelo a media resolución (reflejos y sombras incluidos)
    bg = world.sky(camh, t, wx)
    if shot.get("sky_fx"):
        shot["sky_fx"](bg, camh, t)
    cinf = float(E._coc(camh, 1e9, zf, ap))
    if cinf > 0.4:
        bg = cv2.GaussianBlur(bg, (0, 0), cinf)
    pshadow_h = cv2.resize(cv2.GaussianBlur(pshadow, (0, 0), 5 * k), (ws, hs), interpolation=cv2.INTER_AREA)
    refl_h4 = cv2.resize(np.concatenate([refl, refl_a[..., None]], -1), (ws, hs), interpolation=cv2.INTER_AREA)
    mm = bk["mm"]
    for g in (0, 1, 2):                                                    # reflejos y sombras de las bandas horneadas
        zr = {0: 8.0, 1: 24.0, 2: 90.0}[g]
        s, tx, ty = _afin(bk["cb"], cam, zr, W)
        Mh = np.array([[s, 0, 0.5 * tx], [0, s, 0.5 * ty]], np.float32)       # lienzo a media resolución → cuadro a media resolución
        R, P = bk["gref"][g]
        Rw = cv2.warpAffine(R, Mh, (ws, hs), flags=cv2.INTER_LINEAR)
        Pw = cv2.warpAffine(P, Mh, (ws, hs), flags=cv2.INTER_LINEAR)
        ra = refl_h4[..., 3:4]                                                # lo propio del cuadro va delante; la banda horneada rellena por detrás
        refl_h4 = np.concatenate([refl_h4[..., :3] + Rw[..., :3] * (1 - ra), ra + Rw[..., 3:4] * (1 - ra)], -1)
        pshadow_h = np.maximum(pshadow_h, Pw)
    pshadow_h = pshadow_h * wx.get("shadow", 1.0)
    shadow_all = np.clip(np.maximum(shadow_h, pshadow_h * 0.8) + contact_h, 0, 0.92)
    rip = list(shot.get("ripples", lambda t: ())(t))
    img_h, (y0g, tz) = world.ground(camh, t, bg, refl_h4, shadow_all, wx, rip)
    if y0g < hs and tz is not None:
        cg = E._coc(camh, tz[:, 0], zf, ap)
        if cg.max() > 0.5:
            sub = img_h[y0g:]
            b1 = cv2.GaussianBlur(sub, (0, 0), 2.5 * kh)
            b2 = cv2.GaussianBlur(sub, (0, 0), 7.0 * kh)
            w1 = np.clip(cg / (2.5 * kh), 0, 1)[:, None, None]
            w2 = np.clip((cg - 2.5 * kh) / (4.5 * kh), 0, 1)[:, None, None]
            img_h[y0g:] = lerp(lerp(sub, b1, w1), b2, w2)
    img = cv2.resize(img_h, (W, H), interpolation=cv2.INTER_CUBIC)

    # --- composición de lejos a cerca
    ms = wx.get("mist", 0.5)
    bruma_hecha = ms <= 0
    for ent in pila:
        if ent[0] == "banda":
            b = ent[1]
            if not bruma_hecha and b["zref"] < Z_BRUMA:
                _bruma(img, cam, t, W, H, k, ms)
                bruma_hecha = True
            _compon(img, _banda_en_cuadro(b, bk, cam, t, W, H, wind_f))
        else:
            _, rgb, a = ent
            img *= (1 - a[..., None])
            img += rgb
    if not bruma_hecha:
        _bruma(img, cam, t, W, H, k, ms)
    if extra is not None:
        extra(img, cam, t, dict(zf=zf, ap=ap, k=k, wx=wx, shot=shot))
    return E.post(img, t, k, wx.get("grade", {}))


def _bruma(img, cam, t, W, H, k, ms):
    rows = np.arange(H, dtype=np.float32)[:, None]
    band = np.exp(-((rows - cam.vh - 10 * k) / (0.012 * cam.f + 14 * k)) ** 2)
    mxx = (np.arange(W, dtype=np.float32)[None, :] / k * 0.35 + cam.yaw * 900 + t * 6.0) + np.zeros((H, 1), np.float32)
    myy = (rows / k * 0.5 + t * 0.8) + np.zeros((1, W), np.float32)
    n = cv2.remap(E.MIST, mxx.astype(np.float32), myy.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
    a = (band * (0.25 + 0.75 * n) * ms)[..., None]
    img *= (1 - a)
    img += world.FOG_COL * 1.03 * a
