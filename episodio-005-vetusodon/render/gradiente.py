#!/usr/bin/env python3
"""Color por escena (v5): TRITONO de un solo matiz.

Regla del autor: «un color dominante por escena; lo que no sea de ese color es una versión más oscura o más clara del mismo».
Cada escena trae sus etiquetas `paleta | clima | luz` (guion_v4.md). Aquí se convierten en un degradé sombra → medio → luz
de UN matiz y se aplica sobre la luminancia del cuadro, mezclado `FUERZA` (≈ 0,88) con el cuadro original para conservar
un resto de materia (pelaje, hojas) sin que aparezca un segundo color vivo.

  grade(img, paleta, luz, clima, t)          img float32 RGB [0,1] (H,W,3) → float32
  params(paleta, luz, clima)                 dict con matiz, claves de luz y fuerza (para el validador)
  matiz_dominante(img)                       (matiz°, fracción de píxeles saturados dentro de ±28° de ese matiz) → validación
"""
import colorsys
import re
from pathlib import Path

import cv2
import numpy as np

AQUI = Path(__file__).resolve().parent
FUERZA = 0.88

# matiz base (grados), saturación (sombra, medio, luz). Colores del libro: crema, púrpura-marrón, amarillo-ocre, blanco.
PALETAS = {
    "libro":   dict(h=38,  s=(0.05, 0.04, 0.05), gris=True),                        # blanco · gris · negro (+ amarillo puesto aparte)
    "ambar":   dict(h=38,  s=(0.46, 0.52, 0.34)),
    "ocre":    dict(h=29,  s=(0.42, 0.44, 0.28)),
    "verde":   dict(h=104, s=(0.32, 0.34, 0.22)),
    "violeta": dict(h=278, s=(0.30, 0.30, 0.20)),
    "rojo":    dict(h=6,   s=(0.46, 0.48, 0.32)),
    "azul":    dict(h=214, s=(0.36, 0.34, 0.22)),
    "ceniza":  dict(h=205, s=(0.08, 0.06, 0.05), gris=True),
}

# luz: (luminosidad de sombra, medio, luz) del degradé, contraste, desplazamiento de matiz en las luces (°), factor de saturación
LUCES = {
    "blanca":        dict(L=(0.10, 0.52, 0.94), c=1.00, dh=0,   sat=1.0),
    "mañana":        dict(L=(0.11, 0.53, 0.93), c=1.00, dh=+4,  sat=1.0),
    "amanecer":      dict(L=(0.10, 0.50, 0.92), c=1.02, dh=+6,  sat=1.0),
    "mediodía":      dict(L=(0.14, 0.58, 0.97), c=0.96, dh=-2,  sat=0.92),
    "tarde":         dict(L=(0.09, 0.48, 0.90), c=1.05, dh=+5,  sat=1.05),
    "atardecer":     dict(L=(0.07, 0.42, 0.88), c=1.10, dh=+8,  sat=1.10),
    "contraluz":     dict(L=(0.05, 0.40, 0.96), c=1.22, dh=+6,  sat=1.0),
    "sombra fría":   dict(L=(0.06, 0.34, 0.76), c=1.05, dh=-6,  sat=0.95),
    "nublado":       dict(L=(0.12, 0.48, 0.82), c=0.90, dh=0,   sat=0.70),
    "tormenta":      dict(L=(0.04, 0.30, 0.74), c=1.25, dh=0,   sat=0.85),
    "noche":         dict(L=(0.03, 0.22, 0.66), c=1.10, dh=-4,  sat=0.90),
    "fuego":         dict(L=(0.03, 0.30, 0.90), c=1.30, dh=+14, sat=1.15),
    "gris":          dict(L=(0.08, 0.40, 0.78), c=0.95, dh=0,   sat=0.60),
    "pálida":        dict(L=(0.20, 0.62, 0.96), c=0.88, dh=0,   sat=0.55),
}


def _norm(s):
    return s.strip().lower().replace("→", ">")


def luz_clave(luz):
    """«amanecer→mediodía» usa la primera; el resto es búsqueda directa."""
    l = _norm(luz).split(">")[0].strip()
    return l if l in LUCES else "blanca"


def _rgb(h, s, l):
    r, g, b = colorsys.hls_to_rgb((h % 360) / 360.0, float(np.clip(l, 0, 1)), float(np.clip(s, 0, 1)))
    return np.array([r, g, b], np.float32)


def params(paleta, luz, clima="ninguno"):
    p = PALETAS.get(_norm(paleta), PALETAS["libro"])
    l = LUCES[luz_clave(luz)]
    d = dict(paleta=_norm(paleta), luz=luz_clave(luz), clima=_norm(clima), h=p["h"], gris=bool(p.get("gris")))
    # clima: la ceniza y la nieve pálidas apagan la saturación; el calor la sube un poco
    k_sat = {"ceniza": 0.8, "nieve": 0.6, "lluvia": 0.85, "calor": 1.1}.get(_norm(clima), 1.0)
    sat = [min(1.0, x * l["sat"] * k_sat) for x in p["s"]]
    d["sat"] = sat
    d["L"] = l["L"]
    d["contraste"] = l["c"]
    d["dh"] = l["dh"]
    return d


_LUT = {}


def _lut(par):
    key = (par["paleta"], par["luz"], par["clima"])
    if key in _LUT:
        return _LUT[key]
    h, (ss, sm, sl), (ls, lm, ll), dh = par["h"], par["sat"], par["L"], par["dh"]
    cs, cm, cl = _rgb(h, ss, ls), _rgb(h, sm, lm), _rgb(h + dh, sl, ll)
    x = np.linspace(0, 1, 1024, dtype=np.float32)
    out = np.empty((1024, 3), np.float32)
    # degradé suave de tres paradas: el medio queda en x=0,5 (se desplaza con el contraste vía curva previa)
    w = np.clip(x / 0.5, 0, 1)[:, None]
    w2 = np.clip((x - 0.5) / 0.5, 0, 1)[:, None]
    lo = cs[None] * (1 - w) + cm[None] * w
    hi = cm[None] * (1 - w2) + cl[None] * w2
    out[:] = np.where((x < 0.5)[:, None], lo, hi)
    _LUT[key] = out
    return out


def norma(img):
    """(lo, hi) de luminancia (percentiles 1 y 99) de un cuadro: se fija una vez por plano para que el degradé no parpadee."""
    lum = np.clip(img, 0, 1) @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    lo, hi = np.percentile(lum[::4, ::4], [1.0, 99.0])
    return float(lo), float(hi)


def grade(img, paleta, luz="blanca", clima="ninguno", t=0.0, fuerza=FUERZA, norm=None):
    """Aplica el tritono. Devuelve float32 RGB [0,1]. `norm` = (lo, hi) fijo del plano (si no, se mide en este cuadro)."""
    par = params(paleta, luz, clima)
    lut = _lut(par)
    img = np.clip(img, 0, 1)
    lum = img @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    # curva de contraste (S suave) centrada en el gris medio, y normalización por percentiles para aprovechar todo el rango del tritono
    lo, hi = norm if norm is not None else np.percentile(lum[::4, ::4], [1.0, 99.0])
    y = np.clip((lum - lo) / max(hi - lo, 0.12), 0, 1)
    c = par["contraste"]
    y = np.clip(0.5 + (y - 0.5) * c, 0, 1)
    y = y * y * (3 - 2 * y) * 0.35 + y * 0.65
    tri = lut[np.clip((y * 1023).astype(np.int32), 0, 1023)]
    out = tri * fuerza + img * (1 - fuerza)
    if par["gris"]:
        # en paletas grises el resto de color también se apaga: 100 % tritono de luminancia
        out = tri * min(1.0, fuerza + 0.10) + (lum[..., None] * np.ones(3, np.float32)) * (1 - min(1.0, fuerza + 0.10))
    return np.clip(out, 0, 1).astype(np.float32)


def matiz_dominante(img, ancho=28.0):
    """(matiz en grados, fracción) de los píxeles saturados que caen dentro de ±ancho° del matiz más frecuente."""
    hsv = cv2.cvtColor((np.clip(img, 0, 1) * 255).astype(np.uint8), cv2.COLOR_RGB2HSV)
    h = hsv[..., 0].astype(np.float32) * 2.0
    m = (hsv[..., 1] > 40) & (hsv[..., 2] > 35)
    if m.sum() < 50:
        return None, 1.0                                                  # casi gris: se considera escena monocromática
    hist = np.bincount((h[m] // 5).astype(np.int32) % 72, minlength=72).astype(np.float32)
    hist = np.convolve(np.r_[hist[-6:], hist, hist[:6]], np.ones(11), mode="same")[6:-6]
    c = (np.argmax(hist) + 0.5) * 5
    d = np.abs((h[m] - c + 180) % 360 - 180)
    return float(c), float((d <= ancho).mean())


# ------------------------------------------------------------------ etiquetas de cada escena del guion
def etiquetas(ruta=AQUI.parent / "guion_v4.md"):
    out = {}
    for l in Path(ruta).read_text(encoding="utf-8").splitlines():
        m = re.match(r"## (\d+[a-z]?)\s*·\s*(.+?)\s*\|\s*paleta:\s*([^|]+?)\s*\|\s*clima:\s*([^|]+?)\s*\|\s*luz:\s*(.+?)\s*$", l)
        if m:
            out[m.group(1)] = dict(titulo=m.group(2), paleta=_norm(m.group(3)), clima=_norm(m.group(4)), luz=_norm(m.group(5)))
    return out


if __name__ == "__main__":                       # hoja de contacto: una imagen con todas las paletas × 3 luces
    import sys
    src = cv2.cvtColor(cv2.imread(str(AQUI.parent.parent / "assets" / "ref" / "vetusodon-referencia.png")), cv2.COLOR_BGR2RGB).astype(np.float32) / 255
    src = cv2.resize(src, (480, 270), interpolation=cv2.INTER_AREA)
    filas = []
    for pal in ("ambar", "ocre", "verde", "violeta", "rojo", "azul", "ceniza", "libro"):
        fila = []
        for luz in ("mañana", "atardecer", "noche"):
            g = grade(src, pal, luz, "polen")
            h, fr = matiz_dominante(g)
            g8 = (g * 255).astype(np.uint8).copy()
            cv2.putText(g8, f"{pal}/{luz} {'-' if h is None else int(h)} {fr:.0%}", (6, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
            fila.append(g8.astype(np.float32) / 255)
        filas.append(np.hstack(fila))
    out = sys.argv[1] if len(sys.argv) > 1 else "gradiente_test.png"
    cv2.imwrite(out, cv2.cvtColor((np.vstack(filas) * 255).astype(np.uint8), cv2.COLOR_RGB2BGR))
    print("ok", out, len(etiquetas()), "escenas etiquetadas")
