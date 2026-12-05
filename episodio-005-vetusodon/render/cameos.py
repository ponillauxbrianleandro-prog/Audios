#!/usr/bin/env python3
"""Apariciones breves (≤ 4 s) de la mascota sobre el documental — superposición a 1080p, antes del marco de diario.

  python cameos.py contacto.jpg   → hoja de contactos de todos los cameos
  python cameos.py --check        → valida duraciones (≤ 4 s) y que no pisen a un globo ni al gag

Cada cameo vive en tiempo de ESCENA (segundos desde el inicio de la escena). Tipos:
  mira    · asoma en la esquina inferior derecha y mira el documental con el espectador (parpadea, ladea el libro)
  cruza   · camina por el borde inferior de izquierda a derecha (paso de caricatura, ≤ 4 s)
  asoma   · sube desde abajo del cuadro, mira a cámara, se esconde
  triste  · se sienta en la esquina con ojos tristes (extinción)
  contenta· salta de a poquito con ojos grandes (cierre del bloque de los mamíferos)
"""
import math
import sys
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
sys.path.insert(0, str(AQUI / "personajes"))

W, H = 1920, 1080
PX = 240                                    # tamaño del sprite (a 320 es el del gag)
FOOT = 48 * PX / 320.0
SUELO = H - 96                              # línea de apoyo: justo sobre el borde del marco de diario
DUR_MAX = 4.0

CAMEOS = [
    dict(esc="06", t0=22.0, dur=3.8, tipo="mira"),
    dict(esc="13", t0=20.0, dur=3.9, tipo="cruza"),
    dict(esc="21", t0=25.0, dur=3.0, tipo="asoma"),
    dict(esc="29b", t0=15.0, dur=3.8, tipo="triste"),
    dict(esc="33b", t0=20.0, dur=3.6, tipo="contenta"),
]

_MV = None


def _mv():
    global _MV
    if _MV is None:
        import mascota_v5 as m
        _MV = m
    return _MV


def _util():
    import gag_v5 as g
    return g


def ease(u):
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


def seg(t, a, b):
    return min(1.0, max(0.0, (t - a) / (b - a)))


def buscar(esc, t_esc):
    for c in CAMEOS:
        if c["esc"] == esc and c["t0"] <= t_esc <= c["t0"] + c["dur"]:
            return c, t_esc - c["t0"]
    return None, 0.0


def estado(c, t):
    """→ (x, y_suelo, pose, espejo_lado) para el instante t del cameo."""
    g = _util()
    d = c["dur"]
    boil = int(t * 12) % 7 + 1
    parp = 0.9 if (t * 4.3) % 1 < 0.12 else 0.0
    pose = dict(ojos="abiertos", boil=boil, parpadeo=parp, espejo=False)
    tipo = c["tipo"]
    if tipo == "mira":
        x_fin = W - 260
        u = ease(seg(t, 0.0, 0.55)) * (1 - ease(seg(t, d - 0.55, d)))
        x = x_fin + (1 - u) * 330
        pose.update(espejo=True, mirada=(-0.55, -0.1) if t > 0.7 else (-0.4, 0.0), rot=(0, 0, 2.5 * math.sin(2 * math.pi * t / 2.4) + (-4 if 1.4 < t < 2.2 else 0)),
                    squash=(1 + 0.012 * math.sin(2 * math.pi * t / 1.1), 1 - 0.012 * math.sin(2 * math.pi * t / 1.1)))
        if 1.4 < t < 2.2:
            pose["ojos"] = "grandes"
        return x, SUELO, pose
    if tipo == "cruza":
        pausa = min(max(t - 1.3, 0.0), 0.6)                                # se detiene 0,6 s a mirar el paisaje
        x = -170 + (t - pausa) / (d - 0.6) * (W + 340)
        ph = 2 * math.pi * t / 0.70
        pose.update(patas=g._caminar(t), gait="trote", rot=(0, 0, -10 + 2 * math.sin(ph)), altura=0.03 * abs(math.sin(ph)), mirada=(0.35, 0.0))
        if 1.3 < t < 1.9:
            pose.update(patas=None, gait=None, mirada=(-0.2, -0.3), altura=0.0, rot=(0, 0, 0))
        return x, SUELO, pose
    if tipo == "asoma":
        u = ease(seg(t, 0.0, 0.5)) * (1 - ease(seg(t, d - 0.5, d)))
        x = W * 0.82
        y = SUELO + (1 - u) * 330                                          # sube desde debajo del borde
        pose.update(mirada=(0.0, 0.0), rot=(0, 0, 6 * math.sin(2 * math.pi * t / 1.7)), ojos="grandes" if 0.8 < t < 1.6 else "abiertos")
        return x, y, pose
    if tipo == "triste":
        u = ease(seg(t, 0.0, 0.6)) * (1 - ease(seg(t, d - 0.6, d)))
        x = W - 260 + (1 - u) * 330
        pose.update(espejo=True, ojos="tristes", mirada=(-0.2, 0.5), rot=(0, 0, 3 + 2 * math.sin(2 * math.pi * t / 2.0)), parpadeo=0.0,
                    squash=(1.02, 0.97 + 0.012 * math.sin(2 * math.pi * t / 1.8)))
        return x, SUELO, pose
    if tipo == "contenta":
        u = ease(seg(t, 0.0, 0.5)) * (1 - ease(seg(t, d - 0.5, d)))
        x = 250 - (1 - u) * 330
        sal = abs(math.sin(math.pi * t / 0.62))
        pose.update(ojos="grandes", gait="aire" if sal > 0.18 else None, mirada=(0.3, -0.2), altura=0.22 * sal, rot=(0, 0, 5 * math.sin(2 * math.pi * t / 1.24)),
                    squash=(1 + 0.10 * (1 - sal) * (u > 0.9), 1 - 0.12 * (1 - sal) * (u > 0.9)))
        return x, SUELO, pose
    raise ValueError(tipo)


def _capa(x, y, pose, tag=None, t=0.0):
    """Sprite + sombra → (rgb premultiplicado, alfa) del tamaño del cuadro (recortado a una ventana para ir rápido)."""
    import skia
    import sprites3d as S3D
    g = _util()
    MV = _mv()
    pose = dict(pose)
    pose["sombra"] = 0.0
    s3 = S3D.capa(tag, t, 437.0 * PX / 320.0) if (tag and S3D.disponible(tag)) else None
    if s3 is not None:
        pre, ax, ay = s3
        spr = (np.clip(pre, 0, 1) * 255 + 0.5).astype(np.uint8)
        piv = (ax, ay - FOOT)                                              # el ancla 3D es el apoyo en el suelo; abajo se resta FOOT como en el 2D
    else:
        spr, piv = MV.render(pose, px=PX)
    wv, hv = spr.shape[1] + 120, spr.shape[0] + 120
    x0, y0 = int(round(x - piv[0])) - 60, int(round(y - piv[1] - FOOT)) - 60
    surf = skia.Surface.MakeRaster(skia.ImageInfo.Make(wv, hv, skia.ColorType.kRGBA_8888_ColorType, skia.AlphaType.kPremul_AlphaType))
    c = surf.getCanvas()
    c.clear(skia.ColorTRANSPARENT)
    alt = max(0.0, SUELO - y) + pose.get("altura", 0.0) * PX
    if alt < 400:
        g._sombra(c, x - x0, SUELO - 4 - y0 + (y - SUELO if y > SUELO else 0), 190.0 / (1 + alt / 500.0), 20, 140 / (1 + alt / 260.0))
    sp = skia.Image.fromarray(np.ascontiguousarray(spr), skia.ColorType.kRGBA_8888_ColorType, skia.AlphaType.kPremul_AlphaType if s3 is not None else skia.AlphaType.kUnpremul_AlphaType)
    c.drawImage(sp, 60, 60, skia.SamplingOptions(skia.FilterMode.kLinear), None)
    out = np.array(surf.makeImageSnapshot().toarray())
    return x0, y0, out[..., :3].astype(np.float32) / 255.0, out[..., 3:4].astype(np.float32) / 255.0


def superponer(img, c, t):
    """Compone el cameo `c` en el instante t (s desde su inicio) sobre `img` (float 0–1, HxWx3)."""
    if t < 0 or t > c["dur"]:
        return img
    x, y, pose = estado(c, t)
    x0, y0, rgb, a = _capa(x, y, pose, "cameo_" + c["esc"], t)
    h, w = img.shape[:2]
    k = w / float(W)
    if abs(k - 1.0) > 1e-3:                                                # (el pipeline trabaja a 1920×1080; por si acaso)
        import cv2
        x0, y0 = int(x0 * k), int(y0 * k)
        rgb = cv2.resize(rgb, None, fx=k, fy=k)
        a = cv2.resize(a, None, fx=k, fy=k)[..., None]
    hh, ww = rgb.shape[:2]
    xa, ya = max(0, x0), max(0, y0)
    xb, yb = min(w, x0 + ww), min(h, y0 + hh)
    if xb <= xa or yb <= ya:
        return img
    r = rgb[ya - y0:yb - y0, xa - x0:xb - x0]
    al = a[ya - y0:yb - y0, xa - x0:xb - x0]
    out = img.copy()
    out[ya:yb, xa:xb] = out[ya:yb, xa:xb] * (1 - al) + r
    return out


def validar(escenas=None):
    fallos = []
    if escenas is None:
        import tiempos_v4
        escenas = {e["esc"]: e for e in tiempos_v4.cargar()}
    for c in CAMEOS:
        e = escenas[c["esc"]]
        if c["dur"] > DUR_MAX:
            fallos.append(f"cameo {c['esc']} dura {c['dur']} s (> {DUR_MAX})")
        if c["t0"] + c["dur"] > e["dur"] - 0.3:
            fallos.append(f"cameo {c['esc']} se pasa del final de la escena ({e['dur']:.1f} s)")
        n = len(e["globos"])
        for q in range(n):
            g0 = e["dur"] * (0.30 + 0.30 * q / max(n, 1))
            if c["t0"] < g0 + 5.4 and g0 < c["t0"] + c["dur"]:
                fallos.append(f"cameo {c['esc']} coincide con un globo ({g0:.1f}–{g0 + 5.4:.1f} s)")
    return fallos


if __name__ == "__main__":
    if "--check" in sys.argv:
        f = validar()
        print("CAMEOS OK" if not f else "\n".join(f))
        sys.exit(1 if f else 0)
    import cv2
    out = sys.argv[1] if len(sys.argv) > 1 else "cameos.jpg"
    fondo = np.full((H, W, 3), (0.80, 0.74, 0.62), np.float32)
    fotos = []
    for c in CAMEOS:
        for t in (0.5, c["dur"] * 0.45, c["dur"] * 0.8):
            fotos.append(cv2.resize((np.clip(superponer(fondo, c, t), 0, 1) * 255).astype(np.uint8)[..., ::-1], (480, 270)))
    filas = [np.hstack(fotos[i:i + 3]) for i in range(0, len(fotos), 3)]
    cv2.imwrite(out, np.vstack(filas))
    print(out)
