#!/usr/bin/env python3
"""Gag de suscripción v5 (19 s) SUPERPUESTO al documental (escena 24).

Coreografía (tiempos locales, s):
  0.0  aparecen el botón SUSCRIBIRSE (rojo) y la campanita, a su IZQUIERDA, y una piedra
  0.9  la mascota entra por la esquina inferior derecha dando saltitos
  5.5  tropieza con la piedra · 6.1 vuela hacia el botón girando boca abajo
  6.95 CAE SOBRE el botón con contacto real (el botón se comprime ~45 %, la mascota se apoya en su tapa; el botón pasa de rojo a gris)
  7.3  el botón rebota y la lanza a la IZQUIERDA del botón, donde queda boca abajo pataleando
  9.3  se le suelta una HOJA del libro (proporción real 15×23 cm) que cae sobre la campanita y la hace sonar (10.4 → 12.2)
  11.0 se da vuelta, se sacude, se gira hacia el botón y le ladra tres veces con las tapas como hocico (13.5, 14.1, 14.7: ≥ 1,3 s tras la campana)
  15.3 se ofende, se da media vuelta y se va caminando con la nariz en alto
  17.4 «deslizado»: todo lo superpuesto (botón, campana, mascota) se va barriendo hacia la izquierda sobre el documental

  superponer(img, t, pipeline)    img float32 RGB (1080, 1920) → img con el gag dibujado (t = segundos desde el inicio del gag)
  estado(t)                       dict con todas las posiciones (para validar contacto, campana y ladrido)
  EVENTOS_SFX                     [(t, nombre)] para la mezcla
"""
import math
import sys
from pathlib import Path

import numpy as np
import skia

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
sys.path.insert(0, str(AQUI / "personajes"))
import mascota_v5 as MV  # noqa: E402
import sprites3d as S3D  # noqa: E402

PX_POR_M = 437.0                             # escala del sprite 3D: el libro de 0,8 m mide ~350 px

W, H = 1920, 1080
DUR = 19.0
GY = 905.0                                   # línea de suelo (pies)
FOOT = 48.0                                  # el sprite apoya ~48 px por debajo de su pivote (suelo en perspectiva)
PX = 320                                     # px por unidad del libro (≈ 350 px de largo)
FUENTE = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

BX, BW = 1060.0, 460.0                       # botón: centro x y ancho
BASE_H, CAP_H0 = 34.0, 86.0
CAMP_X = 330.0                               # campanita (a la izquierda del botón)
CAMP_W, CAMP_H = 150.0, 170.0
PIEDRA_X = 1470.0
X_ENTRA, N_SALTOS, PASO, HOP = 2200.0, 4, 139.0, 0.85
X_TROPIEZO = X_ENTRA - N_SALTOS * PASO       # 1644 (la nariz queda justo contra la piedra, cuerpo entero dentro del cuadro)
X_REBOTE = 590.0                             # donde queda boca abajo (izquierda del botón, a la derecha de la campana)

T_POP = 0.0
T_ENTRA = 0.9
T_TROPIEZA = 5.45
T_VUELO = 6.10
T_CONTACTO = 6.95
T_CLIC = 7.05
T_REBOTE = 7.30
T_SUELO = 8.05
T_HOJA0, T_HOJA1 = 9.3, 10.4                 # la hoja se suelta y cae sobre la campana
T_CAMPANA, DUR_CAMPANA = 10.4, 1.8
T_VUELTA0, T_VUELTA1 = 11.0, 12.2
T_GIRO = 12.9
LADRIDOS = (13.5, 14.1, 14.7)
T_OFENDE, T_VA = 15.3, 16.1
T_SLIDE0, T_SLIDE1 = 17.4, 18.8
X_SALIDA = 120.0

EVENTOS_SFX = [(0.05, "pop"), (T_TROPIEZA + 0.30, "piedra"), (T_CONTACTO, "boton"), (T_SUELO, "golpe"), (T_SUELO + 0.45, "golpe_chico"),
               (T_HOJA1, "papel"), (T_CAMPANA, "campana"), (T_VUELTA1, "golpe"), (LADRIDOS[0], "ladrido"), (LADRIDOS[1], "ladrido"), (LADRIDOS[2], "ladrido")]


def T_INICIO_ESC(esc):
    """Inicio del gag en tiempo de escena: justo antes de la línea «Seguimos» (24_3)."""
    return esc["lineas"][3]["t"] - DUR


def ease(u):
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


def seg(t, a, b):
    return min(1.0, max(0.0, (t - a) / (b - a)))


def lerp(a, b, u):
    return a + (b - a) * u


# ------------------------------------------------------------------ estado de todos los elementos
def _caminar(t, ciclo=0.70, paso=0.09, alza=0.07):
    ph = 2 * math.pi * t / ciclo
    # marcha en diagonal: patas 0 y 3 vs 1 y 2
    def pata(f):
        return [(paso * math.sin(ph + f), alza * max(0.0, math.cos(ph + f)), 0.06 * math.sin(ph + f))]
    return [pata(0.0), pata(math.pi), pata(math.pi), pata(0.0)]


def _pose_en_aire(v):
    return [[(-0.10, 0.10, 0.10)], [(0.10, 0.08, -0.10)], [(-0.08, 0.10, 0.08)], [(0.09, 0.06, -0.10)]]


def _patalear(t):
    ph = 2 * math.pi * t / 0.46
    return [[(0.10 * math.sin(ph), 0.0, 0.18 * math.sin(ph + 1))], [(0.10 * math.sin(ph + 2.0), 0.0, 0.18 * math.sin(ph + 3))],
            [(0.10 * math.sin(ph + 4.0), 0.0, 0.18 * math.sin(ph + 5))], [(0.10 * math.sin(ph + 1.0), 0.0, 0.18 * math.sin(ph + 2))]]


def cap_comp(t):
    """Compresión del botón (0 = libre, 0.45 = tope) con rebote elástico."""
    if t < T_CONTACTO:
        return 0.0
    if t < T_CONTACTO + 0.20:
        return 0.45 * ease((t - T_CONTACTO) / 0.20)
    tau = t - (T_CONTACTO + 0.20)
    if tau < 0.50:
        return 0.45 * math.cos(min(tau / 0.16, 1.0) * math.pi / 2) - 0.10 * math.sin(math.pi * seg(tau, 0.10, 0.50))
    return 0.0


def estado(t):
    S = {}
    # --- aparición del botón, campana y piedra (con rebote de entrada)
    pop = ease(seg(t, T_POP, T_POP + 0.5))
    S["pop"] = pop * (1 + 0.12 * math.sin(math.pi * seg(t, T_POP + 0.35, T_POP + 0.85))) if t < T_POP + 0.85 else 1.0
    comp = cap_comp(t)
    S["comp"] = comp
    cap_top = GY - BASE_H - CAP_H0 * (1 - comp)
    S["cap_top"] = cap_top
    S["gris"] = ease(seg(t, T_CLIC, T_CLIC + 0.18))
    # --- mascota
    P = dict(x=X_ENTRA + 400, yv=GY, pose={}, vis=False)
    pose = dict(ojos="abiertos", espejo=False)
    x, yp = X_ENTRA, GY
    piedra_dx = 0.0
    if t >= T_ENTRA:
        P["vis"] = True
    if T_ENTRA <= t < T_TROPIEZA - 0.35:                                   # --- saltitos de entrada
        tt = t - T_ENTRA
        k = min(int(tt // HOP), N_SALTOS - 1)
        u = (tt - k * HOP) / HOP
        if tt >= N_SALTOS * HOP:
            k, u = N_SALTOS - 1, 1.0
        v = seg(u, 0.25, 0.70)
        x = X_ENTRA - PASO * (k + v)
        alt = 0.34 * 4 * v * (1 - v) if 0.25 <= u < 0.70 else 0.0
        if u < 0.25:
            s = 1 - u / 0.25
            sq = (1 + 0.10 * s, 1 - 0.16 * s)
        elif u >= 0.70:
            s = (1 - (u - 0.70) / 0.30) ** 2
            sq = (1 + 0.12 * s, 1 - 0.18 * s)
        else:
            sq = (0.95, 1.07)
        pose.update(altura=alt, squash=sq, rot=(0, 0, -8 + 16 * v if 0.25 <= u < 0.70 else 0.0),
                    patas=_pose_en_aire(v) if 0.25 <= u < 0.70 else None, gait="aire" if 0.25 <= u < 0.70 else None, boil=int(t * 12) % 7 + 1)
        pose["mirada"] = (-0.5, 0.0)
    elif T_TROPIEZA - 0.35 <= t < T_TROPIEZA:                              # --- se acerca mirando para otro lado
        x = X_TROPIEZO
        pose.update(boil=int(t * 12) % 7 + 1, mirada=(0.0, -0.4), parpadeo=0.9 if (t * 5) % 1 < 0.15 else 0.0)
    elif T_TROPIEZA <= t < T_VUELO:                                         # --- tropieza: patas delanteras clavadas, el cuerpo se va para adelante
        v = ease(seg(t, T_TROPIEZA, T_VUELO))
        x = X_TROPIEZO - 38 * v
        pose.update(rot=(0, 0, 38 * v), altura=0.0, squash=(1 - 0.05 * v, 1 + 0.04 * v), ojos="grandes", boil=int(t * 12) % 7 + 1,
                    patas=[[(-0.06 + 0.10 * v, 0.0, 0.10)], [(0.16 * v, 0.14 * v, -0.10)], [(-0.06 + 0.10 * v, 0.0, 0.10)], [(0.16 * v, 0.16 * v, -0.10)]], gait="asustada" if v > 0.35 else None)
        piedra_dx = -26 * ease(seg(t, T_TROPIEZA + 0.30, T_VUELO + 0.2))
    elif T_VUELO <= t < T_CONTACTO:                                         # --- vuelo hacia el botón, girando boca abajo
        v = seg(t, T_VUELO, T_CONTACTO)
        x = lerp(X_TROPIEZO - 38, BX + 6, ease(v))
        base = GY * (1 - 0) - (GY - (GY - BASE_H - CAP_H0)) * ease(v)      # el punto de apoyo sube hasta la tapa del botón
        yp = base - 250 * 4 * v * (1 - v)
        rx = 180 * ease(seg(v, 0.05, 0.92))
        pose.update(rot=(rx, 0, lerp(38, -12, ease(v)) * (1 - ease(seg(v, 0.5, 1.0))) + 14 * math.sin(math.pi * v)), y=-0.40 * ease(rx / 180.0), altura=0.0,
                    ojos="grandes", patas=_patalear(t) if v > 0.3 else None, gait="patalear" if v > 0.3 else None, boil=int(t * 12) % 7 + 1)
        piedra_dx = -26
    elif T_CONTACTO <= t < T_REBOTE:                                        # --- sobre la tapa del botón (contacto real)
        x = BX + 6
        yp = cap_top
        sq = (1.0 + 0.10 * comp / 0.45, 1.0 - 0.14 * comp / 0.45)
        pose.update(rot=(180, 0, 0), y=-0.40, squash=sq, ojos="mareados", patas=_patalear(t), gait="patalear", boil=int(t * 12) % 7 + 1)
        piedra_dx = -26
    elif T_REBOTE <= t < T_SUELO:                                           # --- rebote: lo lanza a la izquierda
        v = seg(t, T_REBOTE, T_SUELO)
        x = lerp(BX + 6, X_REBOTE, ease(v) * 0.4 + 0.6 * v)
        h0 = GY - cap_top                                                  # altura inicial sobre el suelo
        yp = GY - (h0 * (1 - v) + 210 * 4 * v * (1 - v))
        pose.update(rot=(180, 0, 22 * math.sin(2 * math.pi * v)), y=-0.40, ojos="mareados", patas=_patalear(t), gait="patalear", boil=int(t * 12) % 7 + 1)
        piedra_dx = -26
    elif T_SUELO <= t < T_VUELTA0:                                          # --- boca abajo, pataleando
        tt = t - T_SUELO
        rebote = 0.10 * 4 * seg(tt, 0.0, 0.45) * (1 - seg(tt, 0.0, 0.45)) if tt < 0.45 else 0.0
        s = max(0.0, 1 - tt / 0.25) ** 2
        x = X_REBOTE + 22 * seg(tt, 0.0, 0.45)
        pose.update(rot=(180, 0, 9 * math.sin(2 * math.pi * tt / 0.95)), y=-0.40, altura=rebote, squash=(1 + 0.16 * s, 1 - 0.22 * s), ojos="tristes",
                    patas=_patalear(t), gait="patalear", boil=int(t * 12) % 7 + 1)
        piedra_dx = -26
    elif T_VUELTA0 <= t < T_VUELTA1:                                        # --- se da vuelta de un salto
        v = seg(t, T_VUELTA0, T_VUELTA1)
        x = X_REBOTE + 22 + 10 * v
        rx = 180 + 180 * ease(seg(v, 0.15, 0.85))
        pose.update(rot=(rx, 0, 0), y=-0.40 * (1 - ease(seg(v, 0.15, 0.7))), altura=0.30 * 4 * seg(v, 0.2, 0.8) * (1 - seg(v, 0.2, 0.8)),
                    ojos="mareados", patas=_patalear(t) if v < 0.8 else None, gait="patalear" if v < 0.8 else None, boil=int(t * 12) % 7 + 1)
        if v > 0.85:
            s = (1 - (v - 0.85) / 0.15)
            pose.update(squash=(1 + 0.16 * s, 1 - 0.20 * s))
        piedra_dx = -26
    elif T_VUELTA1 <= t < T_GIRO:                                           # --- se sacude, enojada
        tt = t - T_VUELTA1
        x = X_REBOTE + 32
        pose.update(rot=(0, 0, 0), ojos="enojados", squash=(1 + 0.05 * math.sin(2 * math.pi * tt * 5) * (1 - tt / 0.7), 1), boil=int(t * 12) % 7 + 1)
        piedra_dx = -26
    elif T_GIRO <= t < T_OFENDE:                                            # --- gira hacia el botón y ladra
        x = X_REBOTE + 32
        gi = seg(t, T_GIRO, T_GIRO + 0.4)
        sqx = abs(math.cos(gi * math.pi)) if gi < 1 else 1.0               # media vuelta aplastándose
        pose.update(espejo=(gi > 0.5), yaw=180.0 + 180.0 * gi, squash=(max(sqx, 0.25), 1.0), ojos="enojados", boil=int(t * 12) % 7 + 1)
        boca, rz, sx = 0.0, 0.0, 1.0
        for tb in LADRIDOS:
            tt = t - tb
            if -0.05 <= tt < 0.55:
                boca = max(boca, ease(seg(tt, -0.05, 0.10)) * (1 - ease(seg(tt, 0.28, 0.50))))
                rz = min(rz, -9 * math.sin(math.pi * seg(tt, -0.05, 0.50)))
                sx = 1 + 0.07 * math.sin(math.pi * seg(tt, -0.05, 0.35))
        if t >= T_GIRO + 0.4:
            pose.update(boca=boca, rot=(0, 0, rz), squash=(sx, 1.0))
        piedra_dx = -26
    elif T_OFENDE <= t < T_VA:                                              # --- se ofende: media vuelta, nariz en alto
        v = seg(t, T_OFENDE, T_OFENDE + 0.45)
        x = X_REBOTE + 32
        sqx = abs(math.cos(v * math.pi)) if v < 1 else 1.0
        pose.update(espejo=(v < 0.5), yaw=360.0 - 180.0 * v, squash=(max(sqx, 0.25), 1.0), rot=(0, 0, -14 * ease(seg(t, T_OFENDE + 0.3, T_VA))), ojos="entornados", boil=int(t * 12) % 7 + 1)
        piedra_dx = -26
    else:                                                                   # --- se va caminando, ofendida (la misma marcha de siempre)
        v = seg(t, T_VA, T_SLIDE1)
        x = lerp(X_REBOTE + 32, X_SALIDA, v)
        tt = t - T_VA
        pose.update(patas=_caminar(tt), gait="caminar", rot=(0, 0, -12 + 2 * math.sin(2 * math.pi * tt / 0.70)), altura=0.025 * abs(math.sin(2 * math.pi * tt / 0.70)), ojos="entornados",
                    boil=int(t * 12) % 7 + 1)
        piedra_dx = -26
    P.update(x=x, yv=yp, pose=pose, vis=P["vis"] or t >= T_ENTRA)
    S["masc"] = P
    S["piedra_dx"] = piedra_dx
    # --- campana: se activa cuando cae la hoja
    tau = t - T_CAMPANA
    S["campana_t"] = tau
    S["campana_ang"] = 0.5 * math.exp(-2.4 * tau) * math.sin(2 * math.pi * 3.4 * tau) if tau >= 0 else 0.0
    S["campana_on"] = 0 <= tau < DUR_CAMPANA
    # --- hoja
    h = {"vis": False}
    if T_HOJA0 <= t < T_HOJA1:
        v = seg(t, T_HOJA0, T_HOJA1)
        x0 = X_REBOTE + 40
        y0 = GY - 250
        xt, yt = CAMP_X + 14, GY - CAMP_H - 100
        e = ease(v) * 0.5 + 0.5 * v
        h = dict(vis=True, x=lerp(x0, xt, e) + 55 * math.sin(2 * math.pi * 1.5 * v) * (1 - v), y=lerp(y0, yt, v * v * 0.6 + 0.4 * v) - 60 * math.sin(math.pi * seg(v, 0, 0.35)),
                 ang=40 * math.sin(2 * math.pi * 1.1 * v + 0.5) * (1 - 0.7 * v), giro=abs(math.cos(2 * math.pi * 0.85 * v + 0.3)) * 0.85 + 0.15, plano=0.0)
    elif t >= T_HOJA1:
        v = ease(seg(t, T_HOJA1, T_HOJA1 + 0.9))
        xt, yt = CAMP_X + 14, GY - CAMP_H - 100
        h = dict(vis=True, x=lerp(xt, CAMP_X - 215, v), y=lerp(yt, GY - 16, v * v), ang=lerp(-8, -14, v), giro=lerp(0.95, 1.0, v), plano=v)
    S["hoja"] = h
    # --- deslizado final (todo lo superpuesto se va hacia la izquierda)
    S["slide"] = -2400.0 * ease(seg(t, T_SLIDE0, T_SLIDE1)) ** 1.4
    return S


# ------------------------------------------------------------------ dibujo
_FT = {}


def _font(sz):
    if sz not in _FT:
        _FT[sz] = skia.Font(skia.Typeface.MakeFromFile(FUENTE), sz)
    return _FT[sz]


def _p(color, a=255, **kw):
    return skia.Paint(AntiAlias=True, Color=skia.Color(int(color[0]), int(color[1]), int(color[2]), int(a)), **kw)


def _sombra(c, x, y, w, h, a=90):
    """Sombra de contacto: elipse con degradé radial (sin MaskFilter, que deja halos claros en el borde)."""
    c.save()
    c.translate(x, y)
    c.scale(w / 2.0, h / 2.0)
    sh = skia.GradientShader.MakeRadial(skia.Point(0, 0), 1.0, [skia.Color(10, 8, 10, int(a)), skia.Color(10, 8, 10, int(a * 0.55)), skia.Color(10, 8, 10, 0)], [0.0, 0.6, 1.0])
    c.drawCircle(0, 0, 1.0, skia.Paint(AntiAlias=True, Shader=sh))
    c.restore()


def _boton(c, S):
    sc = S["pop"]
    comp = S["comp"]
    g = S["gris"]
    rojo, gris = np.array([214, 38, 40.]), np.array([158, 138, 58.])          # «gris» = oliva dorado del libro (sin grises)
    cap_c = rojo * (1 - g) + gris * g
    base_c = np.array([120, 22, 26.]) * (1 - g) + np.array([86, 86, 92.]) * g
    cap_h = CAP_H0 * (1 - comp)
    c.save()
    c.translate(BX, GY)
    c.scale(sc, sc)
    _sombra(c, 0, 0, BW + 60, 26, 110)
    # base
    c.drawRoundRect(skia.Rect(-BW / 2, -BASE_H, BW / 2, 0), 18, 18, _p(base_c))
    c.drawRoundRect(skia.Rect(-BW / 2, -BASE_H, BW / 2, 0), 18, 18, _p((30, 12, 14), 255, Style=skia.Paint.kStroke_Style, StrokeWidth=3))
    # tapa (se aplasta)
    r = skia.Rect(-BW / 2 + 12, -BASE_H - cap_h, BW / 2 - 12, -BASE_H + 8)
    c.drawRoundRect(r, 24, 24, _p(cap_c))
    c.drawRoundRect(r, 24, 24, _p((40, 14, 16), 255, Style=skia.Paint.kStroke_Style, StrokeWidth=3))
    brillo = skia.Rect(-BW / 2 + 34, -BASE_H - cap_h + 9, BW / 2 - 34, -BASE_H - cap_h + 9 + max(10.0, cap_h * 0.18))
    c.drawRoundRect(brillo, 8, 8, _p((250, 238, 206), 70))
    f = _font(46)
    txt = "SUSCRIBIRSE"
    w = f.measureText(txt)
    c.drawString(txt, -w / 2, -BASE_H - cap_h * 0.5 + 15, f, _p((250, 238, 206), 255))
    c.restore()


def _campana(c, S):
    sc = S["pop"]
    ang = S["campana_ang"]
    c.save()
    c.translate(CAMP_X, GY)
    c.scale(sc, sc)
    _sombra(c, 0, 0, CAMP_W + 40, 22, 100)
    # ondas de sonido
    if S["campana_on"]:
        tau = S["campana_t"]
        for k in range(3):
            u = (tau * 1.6 - k * 0.22)
            if 0 < u < 1:
                a = int(255 * (1 - u) ** 0.7)
                rr = CAMP_W * (0.8 + 1.0 * u)
                for s_ in (-1, 1):
                    p = skia.Path()
                    p.addArc(skia.Rect(-rr, -CAMP_H * 0.6 - rr * 0.8, rr, -CAMP_H * 0.6 + rr * 0.8), 180 + 60 if s_ < 0 else -50, 40 if s_ > 0 else 40)
                    c.drawPath(p, _p((255, 226, 90), a, Style=skia.Paint.kStroke_Style, StrokeWidth=11, StrokeCap=skia.Paint.kRound_Cap))
    c.translate(0, -CAMP_H)                                               # pivote arriba
    c.rotate(math.degrees(ang))
    c.translate(0, CAMP_H)
    w, h = CAMP_W, CAMP_H
    cuerpo = skia.Path()
    cuerpo.moveTo(-w * 0.50, 0)
    cuerpo.cubicTo(-w * 0.52, -h * 0.10, -w * 0.36, -h * 0.20, -w * 0.34, -h * 0.52)
    cuerpo.cubicTo(-w * 0.33, -h * 0.90, -w * 0.12, -h * 0.98, 0, -h * 0.98)
    cuerpo.cubicTo(w * 0.12, -h * 0.98, w * 0.33, -h * 0.90, w * 0.34, -h * 0.52)
    cuerpo.cubicTo(w * 0.36, -h * 0.20, w * 0.52, -h * 0.10, w * 0.50, 0)
    cuerpo.close()
    sh = skia.GradientShader.MakeLinear([skia.Point(-w * 0.4, 0), skia.Point(w * 0.4, 0)], [skia.Color(150, 112, 28), skia.Color(246, 214, 96), skia.Color(176, 132, 36)], [0.0, 0.45, 1.0])
    pp = skia.Paint(AntiAlias=True, Shader=sh)
    c.drawPath(cuerpo, pp)
    c.drawPath(cuerpo, _p((70, 48, 12), 255, Style=skia.Paint.kStroke_Style, StrokeWidth=4))
    c.drawRoundRect(skia.Rect(-w * 0.52, -h * 0.07, w * 0.52, h * 0.02), 8, 8, _p((130, 94, 22)))
    c.drawCircle(0, -h * 1.0, w * 0.07, _p((130, 94, 22)))
    c.drawCircle(0, h * 0.06, w * 0.13, _p((96, 66, 16)))                 # badajo
    c.drawOval(skia.Rect(-w * 0.20, -h * 0.80, -w * 0.08, -h * 0.40), _p((255, 255, 230), 110))
    c.restore()


def _piedra(c, S):
    x = PIEDRA_X + S["piedra_dx"]
    sc = S["pop"]
    c.save()
    c.translate(x, GY)
    c.scale(sc, sc)
    _sombra(c, 6, 0, 130, 20, 100)
    p = skia.Path()
    pts = [(-62, 0), (-54, -26), (-30, -50), (6, -58), (40, -44), (60, -18), (66, 0)]
    p.moveTo(*pts[0])
    for q in pts[1:]:
        p.lineTo(*q)
    p.close()
    c.drawPath(p, _p((134, 92, 62)))
    c.drawPath(p, _p((40, 38, 36), 255, Style=skia.Paint.kStroke_Style, StrokeWidth=4, StrokeJoin=skia.Paint.kRound_Join))
    c.drawPath(skia.Path().moveTo(-30, -48).lineTo(6, -56).lineTo(38, -42).lineTo(0, -34).close(), _p((196, 152, 104)))
    c.restore()


def _hoja(c, S):
    h = S["hoja"]
    if not h["vis"]:
        return
    pw, ph = 150.0, 230.0                                                 # página 15 × 23 cm
    c.save()
    c.translate(h["x"], h["y"])
    c.rotate(h["ang"])
    c.scale(h["giro"], 1.0 - 0.80 * h["plano"])
    _sombra(c, 6, ph * 0.5 + 6, pw * 0.9, 18, 70 if h["plano"] < 0.5 else 110)
    r = skia.Rect(-pw / 2, -ph / 2, pw / 2, ph / 2)
    pth = skia.Path()
    pth.moveTo(-pw / 2 + 4, -ph / 2)
    pth.lineTo(pw / 2 - 2, -ph / 2 + 3)
    pth.lineTo(pw / 2, ph / 2 - 4)
    pth.lineTo(-pw / 2 + 12, ph / 2)
    pth.lineTo(-pw / 2, ph / 2 - 20)
    pth.close()
    c.drawPath(pth, _p((242, 233, 206)))
    c.drawPath(pth, _p((90, 74, 56), 255, Style=skia.Paint.kStroke_Style, StrokeWidth=3, StrokeJoin=skia.Paint.kRound_Join))
    for k in range(1, 9):
        y = -ph / 2 + 24 + k * 22
        c.drawLine(-pw / 2 + 16, y, pw / 2 - 14, y, _p((150, 134, 110), 150, Style=skia.Paint.kStroke_Style, StrokeWidth=1.6))
    c.drawLine(-pw / 2 + 32, -ph / 2 + 10, -pw / 2 + 32, ph / 2 - 10, _p((200, 90, 80), 160, Style=skia.Paint.kStroke_Style, StrokeWidth=1.6))
    for k in range(3):                                                    # garabatos de tinta
        c.drawLine(-pw / 2 + 40, -ph / 2 + 38 + k * 22, -pw / 2 + 110 - 8 * k, -ph / 2 + 36 + k * 22, _p((50, 40, 60), 200, Style=skia.Paint.kStroke_Style, StrokeWidth=2.2))
    c.restore()



def _guau(c, S, t):
    m = S["masc"]
    for q, tb in enumerate(LADRIDOS):
        tt = t - tb
        if 0.0 <= tt < 0.55:
            u = ease(seg(tt, 0.0, 0.12))
            fade = 1.0 - ease(seg(tt, 0.38, 0.55))
            c.save()
            c.translate(m["x"] + 175 + 18 * q, GY - 330 - 22 * q)
            c.rotate(-9 + 9 * q)
            c.scale(0.5 + 0.6 * u, 0.5 + 0.6 * u)
            f = _font(64)
            txt = "¡GUAU!"
            w = f.measureText(txt)
            c.drawString(txt, -w / 2, 0, f, _p((30, 18, 22), int(255 * fade), Style=skia.Paint.kStrokeAndFill_Style, StrokeWidth=14, StrokeJoin=skia.Paint.kRound_Join))
            c.drawString(txt, -w / 2, 0, f, _p((255, 232, 120), int(255 * fade)))
            c.restore()


def _layer(S, t):
    surf = skia.Surface.MakeRaster(skia.ImageInfo.Make(W, H, skia.ColorType.kRGBA_8888_ColorType, skia.AlphaType.kPremul_AlphaType))
    c = surf.getCanvas()
    c.clear(skia.ColorTRANSPARENT)
    c.save()
    c.translate(S["slide"], 0)
    _piedra(c, S)
    _campana(c, S)
    _boton(c, S)
    _hoja(c, S)
    m = S["masc"]
    if m["vis"]:
        pose = dict(m["pose"])
        pose["sombra"] = 0.0                                              # el sprite dibuja su sombra con blur (deja halo): la dibujamos acá
        suelo = S["cap_top"] if T_CONTACTO <= t < T_REBOTE else GY
        alt = max(0.0, suelo - m["yv"]) + pose.get("altura", 0.0) * PX
        ang = pose.get("rot", (0, 0, 0))
        ancho = (330.0 if abs(math.sin(math.radians(ang[0]))) < 0.9 else 360.0) / (1 + alt / 500.0)
        if T_CONTACTO <= t < T_REBOTE or alt < 400:
            _sombra(c, m["x"], suelo - 4, ancho, 34, 150 / (1 + alt / 260.0))
        s3 = S3D.capa("gag", t, PX_POR_M) if S3D.disponible("gag") else None
        if s3 is not None:                                                # mascota 3D (Cycles) ya renderizada
            pre, ax, ay = s3
            sp = skia.Image.fromarray(np.ascontiguousarray((np.clip(pre, 0, 1) * 255 + 0.5).astype(np.uint8)), skia.ColorType.kRGBA_8888_ColorType, skia.AlphaType.kPremul_AlphaType)
            c.drawImage(sp, m["x"] - ax, m["yv"] - ay, skia.SamplingOptions(skia.FilterMode.kLinear), None)
        else:
            spr, piv = MV.render(pose, px=PX)
            sp = skia.Image.fromarray(np.ascontiguousarray(spr), skia.ColorType.kRGBA_8888_ColorType, skia.AlphaType.kUnpremul_AlphaType)
            c.drawImage(sp, m["x"] - piv[0], m["yv"] - piv[1] - FOOT, skia.SamplingOptions(skia.FilterMode.kLinear), None)
        _guau(c, S, t)
    c.restore()
    img = np.array(surf.makeImageSnapshot().toarray())
    a = img[..., 3:4].astype(np.float32) / 255.0
    return img[..., :3].astype(np.float32) / 255.0, a           # RGB premultiplicado (sin halos en las sombras)


def superponer(img, t, pipeline=None):
    if t < 0 or t > DUR:
        return img
    S = estado(t)
    rgb, a = _layer(S, t)
    h, w = img.shape[:2]
    if (h, w) != (H, W):
        import cv2
        rgb, a = cv2.resize(rgb, (w, h)), cv2.resize(a, (w, h))[..., None]
    return img * (1 - a) + rgb


def validar():
    """Comprueba por cálculo las reglas duras del gag; devuelve lista de fallos (vacía = ok)."""
    fallos = []
    fin_campana = T_CAMPANA + DUR_CAMPANA
    if LADRIDOS[0] - fin_campana < 1.2:
        fallos.append(f"campana termina {fin_campana:.2f}s y el 1er ladrido empieza {LADRIDOS[0]:.2f}s (< 1,2 s)")
    # contacto real: mientras dura la caída sobre el botón, el apoyo de la mascota coincide con la tapa
    for k in range(0, 8):
        t = T_CONTACTO + 0.05 * k
        S = estado(t)
        if abs(S["masc"]["yv"] - S["cap_top"]) > 0.5:
            fallos.append(f"sin contacto en t={t:.2f}: yv={S['masc']['yv']:.1f} tapa={S['cap_top']:.1f}")
    S0, S1 = estado(T_CONTACTO + 0.2), estado(T_CONTACTO - 0.02)
    compresion = 1 - (GY - BASE_H - S0["cap_top"]) / CAP_H0
    if not 0.40 <= compresion <= 0.50:
        fallos.append(f"compresión del botón {compresion:.2f} (esperado ≈ 0,45)")
    if estado(T_CLIC + 0.3)["gris"] < 0.99 or estado(T_CLIC - 0.2)["gris"] > 0.01:
        fallos.append("el botón no pasa de rojo a gris en el momento del contacto")
    # queda a la IZQUIERDA del botón
    Sx = estado(T_SUELO + 0.3)
    if Sx["masc"]["x"] + 215 > BX - BW / 2:
        fallos.append(f"la mascota boca abajo invade el botón (borde derecho {Sx['masc']['x'] + 215:.0f} > {BX - BW / 2:.0f})")
    # la hoja llega a la campana antes de que suene
    h = estado(T_CAMPANA)["hoja"]
    if not h["vis"] or abs(h["x"] - CAMP_X) > 40:
        fallos.append("la hoja no cae sobre la campana en el instante en que suena")
    if not CAMP_X < BX:
        fallos.append("la campana debe estar a la izquierda del botón")
    if abs(T_INICIO_ESC({"lineas": [{"t": 0}, {"t": 0}, {"t": 0}, {"t": DUR}]})) > 1e-6:
        fallos.append("T_INICIO_ESC mal definido")
    return fallos


if __name__ == "__main__":
    import cv2
    if len(sys.argv) > 1 and sys.argv[1] == "--check":
        f = validar()
        print("GAG OK" if not f else "\n".join(f))
        sys.exit(1 if f else 0)
    out = sys.argv[1] if len(sys.argv) > 1 else "/tmp/gag_hoja.jpg"
    if len(sys.argv) > 2:                                                 # modo zoom: python gag_v5.py out.jpg t1 t2 ...  (mitad inferior a 960×540)
        bg = np.full((H, W, 3), (0.20, 0.30, 0.36), np.float32)
        tl = []
        for t in [float(a) for a in sys.argv[2:]]:
            im = (np.clip(superponer(bg.copy(), t), 0, 1) * 255).astype(np.uint8)[400:1000, 120:1920]
            im = cv2.resize(im, (960, 320), interpolation=cv2.INTER_AREA)[..., ::-1].copy()
            cv2.putText(im, "%.2f" % t, (6, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
            tl.append(im)
        cv2.imwrite(out, np.vstack(tl))
        sys.exit(0)
    ts = [0.6, 3.2, 5.7, 6.5, 7.02, 7.15, 7.6, 8.3, 9.9, 10.6, 11.5, 12.6, 13.6, 15.5, 17.0, 18.0]
    bg = np.full((H, W, 3), (0.20, 0.30, 0.36), np.float32)
    tiles = []
    for t in ts:
        im = superponer(bg.copy(), t)
        im = cv2.resize((np.clip(im, 0, 1) * 255).astype(np.uint8), (480, 270), interpolation=cv2.INTER_AREA)[..., ::-1].copy()
        cv2.putText(im, "%.2f" % t, (6, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        tiles.append(im)
    rows = [np.hstack(tiles[i:i + 4]) for i in range(0, 16, 4)]
    cv2.imwrite(out, np.vstack(rows))
