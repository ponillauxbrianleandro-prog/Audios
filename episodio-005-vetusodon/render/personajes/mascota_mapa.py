#!/usr/bin/env python3
"""Traduce la pose «de dibujo» (la que producen la coreografía del gag y los cameos) a la pose de la mascota 3D (`mascota_3d.POSE0`).

Sin dependencias (ni bpy ni skia): la usan `mascota_secuencias.py` (entorno .venv_render) para escribir `poses.json`.

Convenciones:
  · 2D (v5): el libro mira a la IZQUIERDA; `espejo=True` lo da vuelta; `rot=(rx,0,rz)`: rx = girar sobre su eje largo (180 = boca abajo), rz = inclinación en el plano;
    `altura` y `y` en «largos de libro» (1 largo = 0,8 m).
  · 3D: mira hacia +X; `yaw` 180° = mira a la izquierda del cuadro, 0° = a la derecha (giro real, no un espejo).
Las marchas se piden con `gait` ('caminar' | 'trote' | 'patalear' | 'aire' | None) y su tiempo `t` (los lleva la coreografía).
"""
import math

LARGO = 0.80                    # m por «largo de libro»
ALT_CADERA = 0.415              # debe coincidir con mascota_3d.ALTURA_CADERA
CENTRO_BOCA_ABAJO = 0.150       # altura del centro del libro cuando descansa boca abajo (m)

# (x, y, z) de cada pie en el sistema del cuerpo (x adelante, y hacia el lomo, z arriba; el cuerpo está a ~0,41 m del suelo)
AIRE = [(0.26, -0.20, -0.30), (0.28, 0.17, -0.27), (-0.22, -0.19, -0.26), (-0.24, 0.20, -0.29)]       # patas recogidas al saltar
ASUSTADA = [(0.30, -0.22, -0.34), (0.26, 0.20, -0.30), (-0.20, -0.22, -0.30), (-0.30, 0.22, -0.33)]


def _patalear(t):
    ph = 2 * math.pi * t / 0.46
    out = []
    for k, (b, off) in enumerate(zip(AIRE, (0.0, 2.0, 4.0, 1.0))):
        bx, by, bz = b
        out.append((bx * -0.2 + 0.20 * math.sin(ph + off), by * 1.1, -0.27 + 0.13 * math.sin(ph + off + 1.0) * (1 if k % 2 == 0 else -1)))   # z<0: boca abajo, apuntan al cielo
    return out


def _ojos(modo, p):
    """(parpadeo, cejas, ojo_esc, mirada) según el estado de ánimo."""
    parp = float(p.get("parpadeo", 0.0))
    mir = tuple(p.get("mirada", (0.0, 0.0)))
    if modo == "grandes":
        return 0.0, -0.1, 1.32, mir
    if modo == "tristes":
        return max(parp, 0.30), 0.95, 1.0, (mir[0], min(mir[1], -0.2))
    if modo == "enojados":
        return max(parp, 0.30), -1.0, 1.0, mir
    if modo == "entornados":
        return max(parp, 0.58), -0.25, 1.0, (0.2, 0.1)
    if modo == "mareados":
        t = p.get("_t", 0.0)
        return 0.35 + 0.25 * math.sin(t * 9.0), 0.4, 1.12, (0.9 * math.sin(t * 7.0), 0.9 * math.cos(t * 7.0))
    return parp, 0.0, 1.0, mir


def pose3d(p, t=0.0, gait_extra=None):
    """p: dict de la pose 2D (claves de mascota_v5: ojos, espejo, altura, squash, rot, patas, y, boca, parpadeo, mirada, yaw)."""
    rx, _ry, rz2 = p.get("rot", (0.0, 0.0, 0.0))
    sx, sy = p.get("squash", (1.0, 1.0))
    alt = float(p.get("altura", 0.0)) * LARGO
    y2 = float(p.get("y", 0.0))
    arriba_abajo = (1 - math.cos(math.radians(rx))) / 2.0                  # 0 de pie · 1 boca abajo
    hc = ALT_CADERA * (1 - arriba_abajo) + CENTRO_BOCA_ABAJO * arriba_abajo
    pz = hc - ALT_CADERA + alt
    # el 2D usaba y<0 como «el centro baja porque está boca abajo»; ya está en `hc`, salvo el resto que ponga la coreografía en el aire
    if "yaw" in p:
        yaw = float(p["yaw"])
    else:
        yaw = 0.0 if p.get("espejo") else 180.0
    P = dict(
        pos=(0.0, 0.0, pz),
        rot=(rx, -rz2 * 0.9, yaw),                                          # inclinación: nariz abajo con rz>0 (se ve en la prueba del tropiezo)
        squash=(max(sx, 0.2), 1.0, max(sy, 0.2)),
        boca=float(p.get("boca", 0.0)),
        cam=(12.0, 36.0 * math.cos(math.radians(yaw)), 3.1, 70.0),       # 3/4 hacia la cara: se ven los ojos mire para donde mire
        cola=0.35 * math.sin(t * 5.0),
        t_cola=(t * 1.3) % 1.0,
    )
    parp, cejas, oe, mir = _ojos(p.get("ojos", "abiertos"), dict(p, _t=t))
    P.update(parpadeo=parp, cejas=cejas, ojo_esc=oe, mirada=mir)
    g = p.get("gait") or gait_extra
    if g == "caminar":
        P.update(fase=(t / 0.70) % 1.0, paso=0.17, alzada=0.085)
    elif g == "trote":
        P.update(fase=(t / 0.42) % 1.0, paso=0.42, alzada=0.12)
    elif g == "patalear":
        P.update(patas_local=_patalear(t))
    elif g == "aire":
        P.update(patas_local=AIRE)
    elif g == "asustada":
        P.update(patas_local=ASUSTADA)
    elif p.get("patas") is not None and g is None:
        P.update(patas_local=AIRE)
    if p.get("vis") is False:
        P["vis"] = False
    return P
