#!/usr/bin/env python3
"""Gag de suscripción con el GATO (nueva mascota del canal) — tira inferior transparente, SIN AUDIO (la animación es el sonido).

Guion del autor (ronda 4): el gato entra caminando (sin aparecer de golpe), SALTA ENCIMA del botón de suscribirse, lo MIRA y lo ANALIZA,
SALTA otra vez y, en el aire, se le cae un PELITO sobre la campanita (la activa); CAE DE PIE, DA MEDIA VUELTA, mira el botón, LE LADRA varias veces
(ladra como perro, con «voz de gato»: se ve una «¡GUAU!» fina y temblorosa en vez de oírse) y SE VA.

Tira de 1920x640 (los 640 px de abajo del cuadro de 1080), 24 fps, ≈ 18 s. Botón y campana aparecen y desaparecen con un fundido.

  python3 gag_gato.py renderizar SALIDA_BASE [--solo A:B]     → SALIDA_BASE.webm (VP9 con alfa), SALIDA_BASE_prev.mp4 (sobre un cuadro del documental), SALIDA_BASE_eventos.json
  python3 gag_gato.py inicio SALIDA_BASE                      → bucle de 8 s del gato echado en «pan» (para el INICIO)
  python3 gag_gato.py hoja SALIDA.png                         → hoja de ≥16 cuadros para mirar a mano
"""
import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent / "personajes"))
import gato_peludo as G

W, H, FPS = 1920, 760, 24
OFF_Y = 1080 - H                                   # la tira cubre la parte baja del cuadro de 1080
DX = 500                                           # el botón y la campana (del gag original) corridos a la derecha para que quepa el aterrizaje a la izquierda
BTN = (300 + DX, 742 - OFF_Y, 840 + DX, 882 - OFF_Y)
BELL = (150 + DX, 800 - OFF_Y + 60)                    # más abajo que en el gag original: el gato pasa por encima de la campana (el borde de abajo queda a la altura de la base del botón)
GROUND = 905 - OFF_Y
BTN_TOP = BTN[1]
PX = 200                                           # largo del cuerpo del gato en píxeles (pequeño: ≈ 10 % del ancho)
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
DUR = 18.0

# tiempos del guion (s)
T_FADE_IN = 0.5
T_WALK0, T_WALK1 = 0.7, 3.2
T_PREP1 = 3.9
T_J1 = (3.9, 4.6)                                  # salto 1: suelo → encima del botón
T_ANALIZA = (4.6, 9.0)
T_PREP2 = 9.5
T_J2 = (9.5, 10.4)                                 # salto 2: botón → suelo (a la izquierda, sobre la campana)
T_HAIR0 = 9.5 + 0.9 * 0.45                         # el pelito se suelta con las 4 patas en el aire
T_HAIR_FALL = 0.85
T_TURN1 = (10.7, 11.3)
BARKS = (11.6, 12.5, 13.4)
T_TURN2 = (14.4, 14.9)
T_LEAVE = (14.9, 17.5)
T_FADE_OUT = (17.3, 17.85)
X_ENTRA, X_PARA = 2250.0, 1560.0
X_J1_FIN = 1080.0
X_J2_INI, X_J2_FIN = 1010.0, 230.0
X_SALE = -330.0


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def seg(t, a, b):
    return max(0.0, min(1.0, (t - a) / (b - a)))


def lerp(a, b, k):
    return a + (b - a) * k


# ------------------------------------------------------------------------------------------ botón y campana (copiados de gag_suscripcion.py, mismas formas)
def boton(estado, presion):
    x0, y0, x1, y1 = BTN
    w, h = x1 - x0, y1 - y0
    L = Image.new("RGBA", (w + 80, h + 90), (0, 0, 0, 0))
    d = ImageDraw.Draw(L)
    dy = int(14 * presion)
    sh = Image.new("RGBA", L.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([40, 56 - dy // 2, 40 + w, 56 + h - dy // 2 + 6], 36, fill=(0, 0, 0, 120))
    L.alpha_composite(sh.filter(ImageFilter.GaussianBlur(10)))
    base, lite, dark = ((205, 24, 30), (246, 86, 78), (110, 8, 14)) if estado == 0 else ((104, 108, 116), (150, 154, 162), (52, 54, 60))
    d.rounded_rectangle([40, 40 + dy, 40 + w, 40 + h + dy - 16 * (1 - presion)], 36, fill=dark, outline=(24, 14, 14), width=5)
    d.rounded_rectangle([40, 30 + dy, 40 + w, 30 + h + dy - 14], 36, fill=base, outline=(24, 14, 14), width=5)
    d.rounded_rectangle([54, 40 + dy, 40 + w - 14, 40 + dy + h // 3], 28, fill=lite + (120,))
    f = ImageFont.truetype(FONT_B, 56)
    txt = "SUSCRIBIRSE" if estado == 0 else "SUSCRITO"
    tw = d.textlength(txt, font=f)
    d.text((40 + (w - tw) / 2 + 2, 30 + dy + (h - 14) / 2 - 26 + 3), txt, font=f, fill=(0, 0, 0, 90))
    d.text((40 + (w - tw) / 2, 30 + dy + (h - 14) / 2 - 26), txt, font=f, fill=(255, 255, 255, 255))
    return L, (x0 - 40, y0 - 30)


def campana(ang, activa):
    S = 260
    L = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(L)
    cx = S // 2
    col, lite, dark = ((226, 184, 54), (255, 234, 140), (130, 92, 20)) if activa else ((118, 122, 132), (170, 174, 184), (60, 62, 70))
    pts = [(cx - 20, 34), (cx + 20, 34), (cx + 34, 70), (cx + 52, 128), (cx + 78, 170), (cx + 78, 188), (cx - 78, 188), (cx - 78, 170), (cx - 52, 128), (cx - 34, 70)]
    d.line([(cx, 12), (cx, 36)], fill=(24, 14, 14), width=10)
    d.polygon(pts, fill=col)
    d.line(pts + [pts[0]], fill=(24, 14, 14), width=6, joint="curve")
    d.polygon([(cx - 14, 50), (cx - 30, 74), (cx - 44, 130), (cx - 66, 170), (cx - 40, 170), (cx - 26, 130), (cx - 14, 74)], fill=lite)
    d.ellipse([cx - 22, 182, cx + 22, 214], fill=dark, outline=(24, 14, 14), width=5)
    return L.rotate(ang, resample=Image.BICUBIC, center=(cx, 14))


# ------------------------------------------------------------------------------------------ cinemática del gato
AMP, LIFT = 0.16, 0.08
CENTROS = dict(ta=-0.28, tf=-0.20, da=0.36, df=0.44)
FASE_PATA = dict(ta=0.0, df=0.0, tf=0.5, da=0.5)


def pasos(phi, amp=AMP, lift=LIFT):
    pat = {}
    for k, c0 in CENTROS.items():
        f = (phi + FASE_PATA[k]) % 1.0
        if f < 0.55:
            u = f / 0.55
            pat[k] = (c0 + amp * (1 - 2 * u), 0.0)
        else:
            u = (f - 0.55) / 0.45
            pat[k] = (c0 + amp * (-1 + 2 * u), lift * math.sin(math.pi * u))
    return pat


def patas_aire(alt, extension=1.0, tuck=0.0):
    """Cuatro patas estiradas en el aire: delanteras hacia adelante, traseras hacia atrás (marco de la raíz: y desde el ancla)."""
    return dict(da=(0.52 + 0.1 * extension, alt - 0.40 + 0.05 * tuck), df=(0.62 + 0.1 * extension, alt - 0.36 + 0.05 * tuck),
                ta=(-0.50 - 0.1 * extension, alt - 0.34 + 0.06 * tuck), tf=(-0.42 - 0.1 * extension, alt - 0.38 + 0.06 * tuck))


def parabola(t, t0, t1, p0, p1, h):
    s = seg(t, t0, t1)
    x = lerp(p0[0], p1[0], s)
    y = lerp(p0[1], p1[1], s) - 4 * h * s * (1 - s)
    return x, y, s


def estado(t):
    """Todo lo que hay en cada instante: gato (dirección/giro, pose), botón, campana, pelito, texto del ladrido."""
    e = dict(t=t, x=3000.0, ay=GROUND, giro=-1.0, pose={}, vuelo=False, pan=False, boton=0, presion=0.0, campana=(0.0, False, 0.0),
             pelo=None, guau=None, fundido=1.0, fase="fuera", dist=0.0)
    e["fundido"] = ease(seg(t, 0.0, T_FADE_IN)) * (1 - ease(seg(t, *T_FADE_OUT)))
    cola = dict(a0=118.0, curl=9.0, ola=5.0, fase=t * 0.8)
    cab = dict(yaw=0.55, pitch=0.0, roll=0.0)
    pose = dict(cola=cola, cabeza=cab)
    e["pose"] = pose
    lad = 0.0
    if T_WALK0 <= t < T_WALK1:                                        # entra caminando por la derecha (de frente a la izquierda)
        k = seg(t, T_WALK0, T_WALK1)
        e["x"] = lerp(X_ENTRA, X_PARA, 0.85 * k + 0.15 * ease(k))
        e["fase"] = "camina_entra"
        phi = (X_ENTRA - e["x"]) / (2 * AMP * PX / 0.55)
        pose.update(patas=pasos(phi), alt=0.50 + 0.010 * math.cos(4 * math.pi * phi), pitch=1.2 * math.sin(2 * math.pi * phi))
        cab["dy"] = 0.008 * math.sin(4 * math.pi * phi + 0.8)
        cab["yaw"] = 0.5 + 0.25 * ease(seg(t, 2.3, T_WALK1))
        cab["mirada"] = (0.6, -0.1)
        cola["ola"] = 7.0
    elif T_WALK1 <= t < T_J1[0]:                                      # se frena, mira el botón y se agacha
        e["x"] = X_PARA
        e["fase"] = "prepara_salto1"
        k = seg(t, T_WALK1, T_PREP1)
        ag = ease(seg(t, T_WALK1 + 0.3, T_PREP1))
        pose.update(patas=pasos(0.0), alt=0.50 - 0.12 * ag, pitch=-5 * ag, sq=(1 + 0.05 * ag, 1 - 0.09 * ag), pivote=0.0)
        cab.update(yaw=0.8, pitch=8 * ag, dy=-0.03 * ag, mirada=(0.9, 0.0))
        cola.update(ola=3.0, curl=7.0)
    elif T_J1[0] <= t < T_J1[1]:                                      # SALTO 1: suelo → encima del botón
        x, y, s = parabola(t, T_J1[0], T_J1[1], (X_PARA, GROUND), (X_J1_FIN, BTN_TOP), 140)
        e.update(x=x, ay=y, vuelo=0.04 < s < 0.96, fase="salto1")
        alt = 0.52 + 0.06 * math.sin(math.pi * s)
        pose.update(alt=alt, pitch=lerp(16, -16, s), sq=(1 + 0.07 * math.sin(math.pi * s), 1 - 0.06 * math.sin(math.pi * s)), pivote=0.4)
        pose["patas"] = patas_aire(alt, extension=math.sin(math.pi * min(1, s * 1.25)), tuck=0.0) if 0.06 < s < 0.94 else pasos(0.0)
        cab.update(yaw=0.85, pitch=lerp(-8, 14, s), mirada=(1.0, -0.4 * s))
        cola.update(a0=lerp(165, 120, s), curl=6.0, ola=4.0)
    elif T_J1[1] <= t < T_J2[0]:                                      # encima del botón: mira, analiza, toca con la pata, mira a cámara
        e["x"] = X_J1_FIN + (X_J2_INI - X_J1_FIN) * ease(seg(t, T_ANALIZA[1] - 0.6, T_PREP2))
        e["ay"] = BTN_TOP
        e["fase"] = "analiza"
        ta = t - T_ANALIZA[0]
        aterriza = max(0.0, 1 - ta / 0.35)
        hund = aterriza ** 2
        pose.update(patas=pasos(0.0), alt=0.50 - 0.09 * hund, sq=(1 + 0.08 * hund, 1 - 0.14 * hund), pivote=0.0, pitch=0.0)
        mirar_abajo = ease(seg(t, 5.0, 5.5)) * (1 - ease(seg(t, 7.0, 7.4)))
        ladeo = ease(seg(t, 6.3, 6.6)) * (1 - ease(seg(t, 6.9, 7.1))) * 1.0
        olfa = 0.012 * math.sin(t * 22) * mirar_abajo
        cam = ease(seg(t, 8.15, 8.5)) * (1 - ease(seg(t, 8.9, 9.2)))
        cab.update(yaw=0.85 - 0.85 * cam, pitch=34 * mirar_abajo - 6 * cam, dy=-0.025 * mirar_abajo + olfa,
                   roll=16 * math.sin(2 * math.pi * seg(t, 6.2, 7.2)) * ladeo + 5 * cam,
                   mirada=(0.0, -1.0 * mirar_abajo) if cam < 0.5 else (0.0, 0.0), parp=(0.9 if 0 < (t * 3) % 4 < 0.3 else 0.0))
        pose["pitch"] = -3.5 * mirar_abajo
        if 7.2 <= t < 8.1:                                            # toca el botón con la pata delantera (dos golpecitos)
            u = seg(t, 7.2, 8.1)
            lev = max(0.0, math.sin(2 * math.pi * 2 * u)) * (1 if u < 0.95 else 0)
            p = pose["patas"]
            p["da"] = (0.36 + 0.22 * lev, 0.14 * lev + 0.01 * (1 - lev))
            e["presion"] = 0.18 * max(0.0, -math.sin(2 * math.pi * 2 * u + 0.5)) * (1 if u > 0.15 else 0)
        if t >= T_PREP2 - 0.5:
            ag = ease(seg(t, T_PREP2 - 0.5, T_PREP2))
            pose.update(alt=0.50 - 0.12 * ag, sq=(1 + 0.05 * ag, 1 - 0.09 * ag), pitch=-4 * ag)
            cab.update(yaw=0.85, pitch=6 * ag, mirada=(1.0, -0.2))
        e["boton"] = 1
    elif T_J2[0] <= t < T_J2[1]:                                      # SALTO 2: botón → suelo, sobre la campanita
        x, y, s = parabola(t, T_J2[0], T_J2[1], (X_J2_INI, BTN_TOP), (X_J2_FIN, GROUND), 165)
        e.update(x=x, ay=y, vuelo=0.04 < s < 0.96, fase="salto2", boton=1)
        alt = 0.52 + 0.07 * math.sin(math.pi * s)
        pose.update(alt=alt, pitch=lerp(14, -22, s), sq=(1 + 0.08 * math.sin(math.pi * s), 1 - 0.07 * math.sin(math.pi * s)), pivote=0.4)
        pose["patas"] = patas_aire(alt, extension=math.sin(math.pi * min(1, s * 1.2)), tuck=0.2 * s) if 0.06 < s < 0.94 else pasos(0.0)
        cab.update(yaw=0.85, pitch=lerp(-6, 22, s), mirada=(1.0, -0.5 * s))
        cola.update(a0=lerp(170, 115, s), curl=6.0, ola=6.0)
    elif T_J2[1] <= t < T_TURN1[0]:                                   # cae de pie y absorbe el golpe
        e.update(x=X_J2_FIN, ay=GROUND, fase="aterriza", boton=1)
        k = seg(t, T_J2[1], T_J2[1] + 0.3)
        hund = (1 - k) ** 2
        pose.update(patas=pasos(0.0), alt=0.50 - 0.10 * hund, sq=(1 + 0.09 * hund, 1 - 0.15 * hund), pivote=0.0)
        cab.update(yaw=0.85, pitch=10 * hund, mirada=(1.0, -0.3 * hund))
    elif T_TURN1[0] <= t < T_TURN1[1]:                                # DA MEDIA VUELTA (de mirar a la izquierda a mirar a la derecha, pasando de frente)
        e.update(x=X_J2_FIN, ay=GROUND, fase="media_vuelta", boton=1)
        k = ease(seg(t, *T_TURN1))
        e["giro"] = lerp(-1.0, 1.0, k)
        pose.update(patas=pasos(0.0), alt=0.50 + 0.012 * math.sin(math.pi * k), pitch=0.0)
        cab.update(yaw=0.85 * (1 - 2 * ease(seg(t, T_TURN1[0], T_TURN1[1] - 0.05))) if k < 0.5 else 0.0, pitch=0.0, dy=0.0)
        cab["yaw"] = 0.0 if 0.3 < k < 0.8 else (0.85 if k <= 0.3 else 0.5) * (1.0 if k <= 0.3 else 1.0)
        cab["yaw"] = 0.85 * (1 - ease(seg(k, 0.0, 0.35))) + 0.55 * ease(seg(k, 0.75, 1.0)) * 1.0
        cola["ola"] = 10.0
    elif T_TURN1[1] <= t < T_TURN2[0]:                                # mira el botón y le ladra
        e.update(x=X_J2_FIN, ay=GROUND, fase="ladra", boton=1, giro=1.0)
        for tb in BARKS:
            if 0 <= t - tb < 0.5:
                u = (t - tb) / 0.5
                lad = max(lad, math.sin(math.pi * min(1, u * 1.15)) ** 0.7)
                e["guau"] = dict(u=u, n=BARKS.index(tb))
        tem = 0.6 * math.sin(t * 55)
        pose.update(patas=pasos(0.0), alt=0.50 + 0.025 * lad, pitch=-5 * lad + 0.8 * tem * (lad > 0), sq=(1 - 0.03 * lad, 1 + 0.05 * lad), pivote=0.0)
        pose["patas"]["da"] = (0.36 + 0.06 * lad, 0.05 * lad)
        pose["patas"]["df"] = (0.44 + 0.06 * lad, 0.05 * lad)
        cab.update(yaw=0.6, pitch=-20 * lad + 3 * (1 - lad), boca=min(1.0, lad * 1.25), roll=2.0 * tem * (lad > 0), mirada=(0.9, 0.2 * lad), parp=0.0)
        cab["oreja"] = (-8 * lad, -8 * lad)
        cola.update(a0=112.0, curl=6.0, ola=14.0 * (0.4 + lad), fase=t * 3.0)
    elif T_TURN2[0] <= t < T_TURN2[1]:                                # media vuelta para irse
        e.update(x=X_J2_FIN, ay=GROUND, fase="media_vuelta2", boton=1)
        k = ease(seg(t, *T_TURN2))
        e["giro"] = lerp(1.0, -1.0, k)
        pose.update(patas=pasos(0.0), alt=0.50, pitch=0.0)
        cab["yaw"] = 0.6 * (1 - ease(seg(k, 0.0, 0.4))) + 0.75 * ease(seg(k, 0.7, 1.0))
        cola.update(a0=140.0, ola=8.0)
    elif T_LEAVE[0] <= t < T_LEAVE[1]:                                # se va caminando a la izquierda
        k = seg(t, *T_LEAVE)
        e.update(x=lerp(X_J2_FIN, X_SALE, 0.1 * ease(k) + 0.9 * k), ay=GROUND, fase="se_va", boton=1)
        phi = (X_J2_FIN - e["x"]) / (2 * AMP * PX / 0.55)
        pose.update(patas=pasos(phi), alt=0.50 + 0.010 * math.cos(4 * math.pi * phi), pitch=1.2 * math.sin(2 * math.pi * phi))
        cab.update(yaw=0.75, dy=0.008 * math.sin(4 * math.pi * phi + 0.8), mirada=(0.9, 0.0))
        cola.update(a0=150.0, ola=8.0)
    if e["fase"] in ("fuera",) and t >= T_LEAVE[1]:
        e["boton"] = 1
    if t >= T_J1[1]:
        e["boton"] = 1
    if e["fase"] == "analiza" or e["fase"] == "salto1":
        pass
    # botón hundido al aterrizar el salto 1
    if T_J1[1] <= t < T_J1[1] + 0.4:
        e["presion"] = max(e["presion"], ease(seg(t, T_J1[1] - 0.02, T_J1[1] + 0.06)) * (1 - ease(seg(t, T_J1[1] + 0.08, T_J1[1] + 0.4))))
    # PELITO: se suelta en el aire durante el salto 2, flota y cae sobre la campanita
    if t >= T_HAIR0:
        u = (t - T_HAIR0) / T_HAIR_FALL
        xs = lerp(X_J2_INI, X_J2_FIN, 0.45 / 1.0 * 1.0)
        x0, y0 = xs + 80, BTN_TOP - 233 + 150 - 115 + 20                # sale del lomo/cola (el gato va a la izquierda: la cola queda a la derecha)
        x0, y0 = parabola(T_HAIR0, T_J2[0], T_J2[1], (X_J2_INI, BTN_TOP), (X_J2_FIN, GROUND), 165)[:2]
        x0, y0 = x0 + 0.52 * PX, y0 - 0.85 * PX
        x1, y1 = BELL[0] + 6, BELL[1] - 150
        if u < 1.0:
            ue = 1 - (1 - u) ** 1.7
            x = lerp(x0, x1, ue) + 16 * math.sin(2 * math.pi * 1.7 * u) * (1 - u)
            y = lerp(y0, y1, u ** 1.25) + 5 * math.sin(2 * math.pi * 2.4 * u)
            e["pelo"] = (x, y, 40 * math.sin(2 * math.pi * 1.5 * u + 0.6) + 25 * u, 1.0)
        else:
            q = ease(seg(t, T_HAIR0 + T_HAIR_FALL + 0.2, T_HAIR0 + T_HAIR_FALL + 1.1))   # resbala por la campana y cae al piso
            x = x1 + 70 * q
            y = y1 + (GROUND - 12 - y1) * (q ** 1.8)
            e["pelo"] = (x, y, 25 + 70 * q, 1.0)
    t_hit = T_HAIR0 + T_HAIR_FALL
    if t >= t_hit:
        u = t - t_hit
        e["campana"] = (20 * math.exp(-u * 1.7) * math.sin(u * 14), True, min(1.0, u * 3) * math.exp(-max(0, u - 1.4) * 0.45))
    e["guau_lad"] = lad
    return e


# ------------------------------------------------------------------------------------------ composición
_GATO = None


def _gato():
    global _GATO
    if _GATO is None:
        _GATO = G.Gato("realista", px=PX)
    return _GATO


def sombra_png(x, y_suelo, esc, alfa):
    L = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(L).ellipse([x - 150 * esc, y_suelo - 10 * esc, x + 150 * esc, y_suelo + 12 * esc], fill=(0, 0, 0, int(alfa)))
    return L.filter(ImageFilter.GaussianBlur(7))


def capa_gato(e):
    """Dibuja el gato (skia) con giro de cuerpo: perfil izquierda/derecha o de frente."""
    g = _gato()
    pose = dict(e["pose"])
    giro = e["giro"]
    s = abs(giro)
    if s < 0.5:
        vista, direccion = "frente", 1
        sq = pose.get("sq", (1.0, 1.0))
        pose["sq"] = (sq[0], sq[1])
    else:
        vista = "perfil"
        direccion = 1 if giro > 0 else -1
        sq = pose.get("sq", (1.0, 1.0))
        pose["sq"] = (sq[0] * (0.62 + 0.38 * (s - 0.5) / 0.5), sq[1])
    arr = g.dibujar(pose, W, H, (e["x"], e["ay"] - 4), direccion=direccion, vista=vista, pan=e["pan"])
    return arr, g.boca_px, direccion


def texto_guau(U, n, boca, direccion, alfa):
    """«¡GUAU!» fina y temblorosa que sale de la boca (la animación es el sonido)."""
    L = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(L)
    tam = int(40 + 12 * math.sin(math.pi * min(1, U * 1.4)))
    f = ImageFont.truetype(FONT, tam)
    txt = "¡GUAU!"
    rng = np.random.RandomState(int(U * 40) + 7 * n)
    tw = d.textlength(txt, font=f)
    bx, by = boca if boca else (0, 0)
    x = bx + direccion * (46 + 30 * U) - (0 if direccion > 0 else tw)
    y = by - 56 - 26 * U
    capa = Image.new("RGBA", (int(tw) + 40, tam + 40), (0, 0, 0, 0))
    cd = ImageDraw.Draw(capa)
    cx = 20
    for ch in txt:                                                 # letra por letra, cada una con su temblor
        dx, dy = rng.randn() * 1.8, rng.randn() * 1.8
        cd.text((cx + dx, 14 + dy), ch, font=f, fill=G.PAL["crema"] + (int(alfa),), stroke_width=2, stroke_fill=G.PAL["tinta"] + (int(alfa),))
        cx += cd.textlength(ch, font=f)
    capa = capa.rotate(direccion * (6 + 5 * math.sin(U * 20)) * -1, resample=Image.BICUBIC, expand=True)
    L.alpha_composite(capa, (int(x - 20), int(y - 14)))
    return L


def pelito(img, x, y, rot, alfa=255):
    L = Image.new("RGBA", (90, 90), (0, 0, 0, 0))
    d = ImageDraw.Draw(L)
    pts = [(14, 70), (28, 52), (42, 40), (54, 26), (64, 10)]
    d.line(pts, fill=G.PAL["granate"] + (alfa,), width=5, joint="curve")
    d.line([(p[0] + 1, p[1] - 1) for p in pts[1:]], fill=G.PAL["crema"] + (int(alfa * 0.8),), width=1)
    L = L.rotate(rot, resample=Image.BICUBIC)
    img.alpha_composite(L, (int(x - 45), int(y - 45)))


def fotograma(i, info=None):
    t = i / FPS
    e = estado(t)
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    fz = e["fundido"]
    # campana y botón con fundido de entrada/salida
    capas_fijas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bl, pos = boton(e["boton"], e["presion"])
    capas_fijas.alpha_composite(bl, (int(pos[0]), int(pos[1])))
    ang, act, br = e["campana"]
    if br > 0.02:
        glow = Image.new("RGBA", (520, 520), (0, 0, 0, 0))
        ImageDraw.Draw(glow).ellipse([60, 60, 460, 460], fill=(255, 214, 90, int(120 * br)))
        capas_fijas.alpha_composite(glow.filter(ImageFilter.GaussianBlur(40)), (BELL[0] - 260, BELL[1] - 250))
        d = ImageDraw.Draw(capas_fijas)
        for r_ in (105, 150):
            d.arc([BELL[0] - r_, BELL[1] - r_ + 20, BELL[0] + r_, BELL[1] + r_ + 20], -50, 50, fill=(255, 226, 120, int(200 * br)), width=6)
            d.arc([BELL[0] - r_, BELL[1] - r_ + 20, BELL[0] + r_, BELL[1] + r_ + 20], 130, 230, fill=(255, 226, 120, int(200 * br)), width=6)
    capas_fijas.alpha_composite(campana(ang, act), (BELL[0] - 130, BELL[1] - 190))
    if fz < 0.999:
        a = np.array(capas_fijas)
        a[..., 3] = (a[..., 3] * fz).astype(np.uint8)
        capas_fijas = Image.fromarray(a, "RGBA")
    img.alpha_composite(capas_fijas)
    meta = dict(t=round(t, 3), fase=e["fase"], x=round(e["x"], 1), ay=round(e["ay"], 1), giro=round(e["giro"], 2), vuelo=bool(e["vuelo"]), boton=e["boton"],
                presion=round(e["presion"], 3), campana_act=bool(e["campana"][1]), pelo=None if e["pelo"] is None else [round(e["pelo"][0], 1), round(e["pelo"][1], 1)],
                cab_pitch=round(e["pose"].get("cabeza", {}).get("pitch", 0.0), 1), cab_yaw=round(e["pose"].get("cabeza", {}).get("yaw", 0.0), 2),
                boca=round(e["pose"].get("cabeza", {}).get("boca", 0.0), 2), guau=e["guau"] is not None, fundido=round(fz, 3))
    if e["x"] < 2600 and e["x"] > -420:
        # sombra de contacto
        alt_rel = max(0.0, (e["ay"] - 0) )
        suelo = BTN_TOP if (e["fase"] in ("analiza", "prepara_salto2") or (e["fase"] == "salto1" and e["ay"] < GROUND - 163 + 5)) else GROUND
        if e["fase"] == "analiza":
            suelo = BTN_TOP
        elif e["vuelo"]:
            suelo = GROUND if e["fase"] == "salto2" else (BTN_TOP if e["x"] < BTN[2] and e["x"] > BTN[0] else GROUND)
        elev = max(0.0, suelo - e["ay"])
        esc = 1.0 / (1 + elev / 160.0)
        img.alpha_composite(sombra_png(e["x"], suelo, esc * (1.0 if abs(e["giro"]) > 0.5 else 0.6), 110 * esc))
        arr, boca, direccion = capa_gato(e)
        gato = Image.fromarray(arr, "RGBA")
        img.alpha_composite(gato)
        al = arr[..., 3]
        ys = np.where(al.max(axis=1) > 40)[0]
        xs = np.where(al.max(axis=0) > 40)[0]
        if len(ys):
            meta["bbox"] = [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())]
            meta["ymax"] = int(ys.max())
        if e["guau"] is not None and boca is not None:
            U = e["guau"]["u"]
            alfa = 255 * math.sin(math.pi * min(1, U * 1.0)) ** 0.5
            img.alpha_composite(texto_guau(U, e["guau"]["n"], boca, direccion, alfa))
    if e["pelo"] is not None:
        pelito(img, *e["pelo"][:3], alfa=int(255 * fz))
    return img, meta


# ------------------------------------------------------------------------------------------ salida
def _ffmpeg_webm(ruta):
    return subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-an",
                             "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0", "-crf", "30", "-auto-alt-ref", "0", "-row-mt", "1", str(ruta)], stdin=subprocess.PIPE)


def _fondo_previa():
    """Cuadro real del documental (primer fotograma de un plano ya renderizado) para la vista previa; si no hay, un fondo liso del color de la paleta."""
    base = Path(__file__).resolve().parent.parent
    for pat in ("video/planos/*.mkv", "video/planos/**/*.mkv"):
        for f in sorted(base.glob(pat))[200:203] + sorted(base.glob(pat))[:1]:
            try:
                r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "1.0", "-i", str(f), "-frames:v", "1", "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True, timeout=60)
                if r.stdout:
                    from io import BytesIO
                    return Image.open(BytesIO(r.stdout)).convert("RGBA").resize((1920, 1080))
            except Exception:
                continue
    return Image.new("RGBA", (1920, 1080), (40, 52, 60, 255))


def renderizar(base, rango=None, previa=True):
    base = Path(base)
    n = int(DUR * FPS)
    a, b = rango if rango else (0, n)
    web = _ffmpeg_webm(str(base) + ".webm") if rango is None else None
    prev = None
    fondo = None
    if previa and rango is None:
        fondo = _fondo_previa()
        prev = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", "1920x1080", "-r", str(FPS), "-i", "-", "-an",
                                 "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-movflags", "+faststart", str(base) + "_prev.mp4"], stdin=subprocess.PIPE)
    eventos = []
    for i in range(a, b):
        img, meta = fotograma(i)
        eventos.append(meta)
        if web:
            web.stdin.write(img.tobytes())
        if prev:
            f = fondo.copy()
            f.alpha_composite(img, (0, OFF_Y))
            prev.stdin.write(f.tobytes())
        if rango is not None:
            img.save(f"{base}_{i:04d}.png")
        if i % 48 == 0:
            print(f"cuadro {i}/{n}", flush=True)
    for p in (web, prev):
        if p:
            p.stdin.close()
            p.wait()
    Path(str(base) + "_eventos.json").write_text(json.dumps(dict(fps=FPS, W=W, H=H, off_y=OFF_Y, btn=BTN, bell=BELL, ground=GROUND, btn_top=BTN_TOP, px=PX, dur=DUR, cuadros=eventos), ensure_ascii=False))
    return eventos


def hoja(salida, n=20):
    """Hoja de contacto con n cuadros repartidos a lo largo del gag, sobre fondo gris azulado, para mirar a mano."""
    total = int(DUR * FPS)
    idx = [int(k * (total - 1) / (n - 1)) for k in range(n)]
    cols = 4
    filas = (n + cols - 1) // cols
    cw = 640
    ch = int(cw * H / W)
    sheet = Image.new("RGB", (cols * cw, filas * ch), (46, 58, 70))
    d = ImageDraw.Draw(sheet)
    for k, i in enumerate(idx):
        img, meta = fotograma(i)
        bg = Image.new("RGBA", (W, H), (46, 58, 70, 255))
        bg.alpha_composite(img)
        sm = bg.convert("RGB").resize((cw, ch), Image.LANCZOS)
        sheet.paste(sm, ((k % cols) * cw, (k // cols) * ch))
        d.text(((k % cols) * cw + 6, (k // cols) * ch + 4), f"{i / FPS:4.1f}s {meta['fase']}", fill=(240, 240, 240))
    sheet.save(salida)
    return idx


def inicio(base, dur=8.0):
    """Bucle del INICIO: gato echado en «pan» que respira, parpadea, mueve cola y orejas y gira un poco la cabeza (periódico: empalma sin salto)."""
    base = Path(base)
    n = int(dur * FPS)
    web = _ffmpeg_webm(str(base) + ".webm")
    g = _gato()
    for i in range(n):
        ph = i / n
        pose = dict(alt=0.25, respira=0.5 + 0.5 * math.sin(2 * math.pi * ph * 3),
                    cola=dict(a0=200.0, curl=14.0, ola=9.0, fase=ph * 2),
                    cabeza=dict(yaw=0.3 * math.sin(2 * math.pi * ph) + 0.35, pitch=3 * math.sin(2 * math.pi * ph * 2), roll=3 * math.sin(2 * math.pi * ph),
                                parp=(0.9 if 0.0 < ((ph * 8) % 1.0) < 0.07 else 0.0), oreja=(6 * max(0, math.sin(2 * math.pi * ph * 3)), 0)))
        arr = g.dibujar(pose, W, H, (W / 2, GROUND), direccion=1, pan=True)
        web.stdin.write(arr.tobytes())
    web.stdin.close()
    web.wait()


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "hoja"
    if cmd == "hoja":
        print(hoja(sys.argv[2] if len(sys.argv) > 2 else "hoja_gato.png"))
    elif cmd == "renderizar":
        rango = None
        if "--solo" in sys.argv:
            a, b = sys.argv[sys.argv.index("--solo") + 1].split(":")
            rango = (int(a), int(b))
        renderizar(sys.argv[2], rango)
    elif cmd == "inicio":
        inicio(sys.argv[2])
