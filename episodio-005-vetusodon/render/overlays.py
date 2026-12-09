#!/usr/bin/env python3
"""Globos de científicos sobre el documental (v5): GLOBO (recreación ilustrada), DATO (dato real) y CITA (cita textual).

  globo(img, g, t, dur)    img float32 RGB (H,W,3) en [0,1]; g = {"tipo","quien","texto"}; t = segundos desde que entra el globo.

El científico (busto con respiración, parpadeo y boca que habla mientras se escribe el texto) sube desde el borde inferior con rebote,
dentro del marco; Owen entra por la izquierda, los demás por la derecha. El texto se escribe a mano (tipo máquina de escribir).
Reglas de contenido: DATO y CITA solo con datos reales o parafraseados; GLOBO (bromas) solo Owen y siempre con «recreación ilustrada».
"""
import math
import sys
from pathlib import Path

import cv2
import numpy as np
import skia

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
sys.path.insert(0, str(AQUI / "personajes"))
import cientificos as CI  # noqa: E402

FUENTE = str(AQUI / "fuentes" / "Caveat.ttf")
CREMA = (246, 237, 214)
TINTA = (44, 30, 36)
BURDEOS = (110, 40, 46)
ORO = (192, 170, 78)
LADO = {"Owen": "izq"}                         # el resto entra por la derecha
EXPR_OWEN = [("Cynodontia", "orgulloso"), ("onjetura", "severo"), ("pesadilla", "sorprendido"), ("eptiles", "burlon"), ("Huxley", "indignado"),
             ("robusta", "anotando"), ("atrevimiento", "indignado")]
_BUSTOS = {}
_FUENTES = {}


def _fuente(px):
    px = int(px)
    if px not in _FUENTES:
        _FUENTES[px] = skia.Font(skia.Typeface.MakeFromFile(FUENTE), px)
        _FUENTES[px].setEdging(skia.Font.Edging.kSubpixelAntiAlias)
    return _FUENTES[px]


def _ease(u):
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


def _rebote(u):
    """Entrada con sobrepaso suave (0→1 con ~8 % de pasada)."""
    u = min(1.0, max(0.0, u))
    return 1 - (1 - u) ** 3 * math.cos(u * 5.0) if u < 1 else 1.0


def _expr(g):
    if g["quien"] == "Owen":
        for k, e in EXPR_OWEN:
            if k in g["texto"]:
                return e
        return "neutral"
    return "sonrisa" if g["tipo"] == "DATO" and g["quien"] == "Gaetano" else "neutral"


def _busto(quien, expr, fase, hab, h_px, espejo):
    key = (quien, expr, int(fase * 18) % 18, int(hab * 4), h_px, espejo)
    if key not in _BUSTOS:
        if len(_BUSTOS) > 160:
            _BUSTOS.clear()
        _BUSTOS[key] = CI.busto(quien, expr, (key[3 - 0 + 0] if False else key[2] / 18.0), h_px, hab=key[3] / 4.0, espejo=espejo)
    return _BUSTOS[key]


def _envolver(txt, font, maxw):
    pal, lin, act = txt.split(), [], ""
    for w in pal:
        prueba = (act + " " + w).strip()
        if font.measureText(prueba) <= maxw or not act:
            act = prueba
        else:
            lin.append(act)
            act = w
    if act:
        lin.append(act)
    return lin


def _sticker(rgba, borde):
    a = rgba[..., 3]
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * borde + 1, 2 * borde + 1))
    d = cv2.dilate(a, k)
    out = np.zeros_like(rgba)
    out[..., :3] = (244, 230, 196)
    out[..., 3] = d
    a3 = a[..., None].astype(np.float32) / 255
    out[..., :3] = (out[..., :3] * (1 - a3) + rgba[..., :3] * a3).astype(np.uint8)
    return out


def _blend(img, rgba, x, y, op=1.0):
    H, W = img.shape[:2]
    h, w = rgba.shape[:2]
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, W), min(y + h, H)
    if x1 <= x0 or y1 <= y0:
        return
    s = rgba[y0 - y:y1 - y, x0 - x:x1 - x]
    a = (s[..., 3:4].astype(np.float32) / 255.0) * op
    img[y0:y1, x0:x1] = img[y0:y1, x0:x1] * (1 - a) + (s[..., :3].astype(np.float32) / 255.0) * a


def _col(c, a=255):
    return skia.Color(int(c[0]), int(c[1]), int(c[2]), int(a))


def globo(img, g, t, dur=4.4):
    if t < 0 or t > dur:
        return img
    H, W = img.shape[:2]
    k = H / 1080.0
    quien, tipo, texto = g["quien"], g["tipo"], g["texto"]
    nombre_corto = quien.split(",")[0]
    base = quien.split()[0] if tipo != "CITA" else "Abdala"
    lado = LADO.get(base, "der")
    espejo = lado == "der"
    # --- animación de entrada / salida del conjunto
    ent = _rebote(t / 0.45)
    sal = _ease((dur - t) / 0.30)
    pos = min(ent, 1.0 + 0.0) if t < dur - 0.30 else sal
    vis = max(pos, 0.0)
    if vis <= 0.001:
        return img
    h_bust = int(380 * k)
    fase = (t / 2.7) % 1.0
    t_tipeo0, t_tipeo1 = 0.45, 0.45 + min(1.4, 0.02 * len(texto))
    hab = 0.40 * abs(math.sin(2 * math.pi * 3.1 * t)) if t_tipeo0 < t < t_tipeo1 + 0.4 else 0.0
    bust = _busto(base, _expr(g), fase, hab, h_bust, espejo)
    bh, bw = bust.shape[:2]
    st = _sticker(bust, max(3, int(5 * k)))
    sh_, sw_ = st.shape[:2]
    margen_x, margen_y = int(80 * k), int(72 * k)                       # ≥ 4 % del ancho y 6,7 % del alto
    y_bust = int(H - margen_y - sh_ + (1 - vis) * (sh_ + margen_y))
    x_bust = margen_x if lado == "izq" else W - margen_x - sw_
    # sombra y busto
    sombra = np.zeros((sh_ + 30, sw_ + 30, 4), np.uint8)
    sombra[15:15 + sh_, 15:15 + sw_, 3] = st[..., 3]
    sombra[..., 3] = cv2.GaussianBlur(sombra[..., 3], (0, 0), 9 * k + 1) * 0.55
    _blend(img, sombra, x_bust - 15 + int(5 * k), y_bust - 15 + int(9 * k))
    _blend(img, st, x_bust, y_bust)
    # --- globo
    fs = _fuente((58 if tipo == "GLOBO" else 50) * k)
    ft = _fuente(34 * k)
    maxw = 840 * k
    lineas = _envolver(texto, fs, maxw)
    ancho = max(fs.measureText(l) for l in lineas)
    lh = fs.getSpacing() * 0.98
    pad = 30 * k
    cab = (40 * k) if tipo in ("DATO", "CITA") else 0
    pie = (34 * k) if (tipo == "GLOBO" or tipo == "CITA") else 0
    bw_ = ancho + 2 * pad
    bh_ = len(lineas) * lh + 2 * pad + cab + pie
    gap = 16 * k
    gx = x_bust + sw_ + gap if lado == "izq" else x_bust - gap - bw_
    gy = (H - margen_y - 0.30 * sh_) - bh_
    globals()["_ULTIMO"] = dict(bust=(x_bust, y_bust, sw_, sh_), globo=(gx, gy, bw_, bh_))          # para verificar_escenas.py
    anim = _ease(t / 0.30)
    surf = skia.Surface.MakeRaster(skia.ImageInfo.Make(int(bw_ + 80 * k), int(bh_ + 70 * k), skia.ColorType.kRGBA_8888_ColorType, skia.AlphaType.kUnpremul_AlphaType))
    c = surf.getCanvas()
    c.clear(skia.ColorTRANSPARENT)
    ox, oy = 30 * k, 20 * k
    c.translate(ox + bw_ / 2, oy + bh_ + 12 * k)                       # escala desde la base-centro del globo (sale de la boca)
    s = 0.2 + 0.8 * anim
    c.scale(s, s)
    c.translate(-(bw_ / 2), -(bh_ + 12 * k))
    r = skia.Rect(0, 0, bw_, bh_)
    # cola hacia el científico
    tx = -26 * k if lado == "izq" else bw_ + 26 * k
    cola = skia.Path()
    ya = bh_ - 14 * k
    if lado == "izq":
        cola.moveTo(2 * k, ya - 34 * k)
        cola.lineTo(tx, ya + 22 * k)
        cola.lineTo(2 * k, ya + 6 * k)
    else:
        cola.moveTo(bw_ - 2 * k, ya - 34 * k)
        cola.lineTo(tx, ya + 22 * k)
        cola.lineTo(bw_ - 2 * k, ya + 6 * k)
    cola.close()
    sombra_p = skia.Paint(AntiAlias=True, Color=skia.Color(20, 10, 12, 90))
    sombra_p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, 6 * k))
    c.save()
    c.translate(5 * k, 8 * k)
    c.drawRoundRect(r, 26 * k, 26 * k, sombra_p)
    c.restore()
    papel = skia.Paint(AntiAlias=True, Color=_col(CREMA))
    trazo = skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=5 * k, Color=_col(TINTA), StrokeJoin=skia.Paint.kRound_Join)
    c.drawPath(cola, papel)
    c.drawRoundRect(r, 26 * k, 26 * k, papel)
    c.drawPath(cola, trazo)
    c.drawRoundRect(r, 26 * k, 26 * k, trazo)
    c.drawPath(cola, skia.Paint(AntiAlias=True, Color=_col(CREMA)))        # tapa la línea de unión
    c.drawRect(skia.Rect(2 * k if lado == "izq" else bw_ - 8 * k, ya - 31 * k, 8 * k if lado == "izq" else bw_ - 2 * k, ya + 3 * k), papel)
    # cabecera
    y_txt = pad
    if tipo in ("DATO", "CITA"):
        etiqueta = "DATO · " + nombre_corto if tipo == "DATO" else "CITA · " + nombre_corto
        wl = ft.measureText(etiqueta) + 36 * k
        cinta = skia.Rect(pad * 0.6, -16 * k, pad * 0.6 + wl, 26 * k)
        c.drawRoundRect(cinta, 8 * k, 8 * k, skia.Paint(AntiAlias=True, Color=_col(BURDEOS)))
        c.drawRoundRect(cinta, 8 * k, 8 * k, skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=3 * k, Color=_col(ORO)))
        c.drawString(etiqueta, pad * 0.6 + 18 * k, 14 * k, ft, skia.Paint(AntiAlias=True, Color=_col((246, 232, 200))))
        y_txt = pad + cab * 0.6
    # texto escrito a mano (se va escribiendo)
    n_tot = sum(len(l) for l in lineas)
    n_ver = int(n_tot * _ease((t - t_tipeo0) / max(t_tipeo1 - t_tipeo0, 1e-3)))
    cuenta = 0
    x_txt = pad
    for i, l in enumerate(lineas):
        q = max(0, min(len(l), n_ver - cuenta))
        cuenta += len(l)
        if q > 0:
            c.drawString(l[:q], x_txt, y_txt + (i + 0.85) * lh, fs, skia.Paint(AntiAlias=True, Color=_col(TINTA)))
    # pie: aclaraciones de honestidad
    if tipo == "GLOBO":
        c.drawString("recreación ilustrada", bw_ - ft.measureText("recreación ilustrada") - pad, bh_ - 11 * k, ft, skia.Paint(AntiAlias=True, Color=_col((120, 84, 80))))
    elif tipo == "CITA":
        pie_txt = "cita textual" + (" · " + quien.split(",", 1)[1].strip() if "," in quien else "")
        c.drawString(pie_txt, bw_ - ft.measureText(pie_txt) - pad, bh_ - 11 * k, ft, skia.Paint(AntiAlias=True, Color=_col((120, 84, 80))))
    arr = np.array(surf.makeImageSnapshot().toarray())
    fade = 1.0 if t < dur - 0.30 else sal
    _blend(img, arr, int(gx - ox), int(gy - oy), op=fade * min(1.0, anim * 1.3))
    return img


if __name__ == "__main__":
    import json
    import tiempos_v4 as TV
    out = sys.argv[1] if len(sys.argv) > 1 else "/tmp/globos.jpg"
    gl = [(e["esc"], g) for e in TV.cargar() for g in e["globos"]]
    tiles = []
    bg = np.dstack([np.full((1080, 1920), v, np.float32) for v in (0.30, 0.40, 0.42)])
    for esc, g in gl[:8]:
        im = bg.copy()
        im = globo(im, g, 2.4)
        im = cv2.resize((np.clip(im, 0, 1) * 255).astype(np.uint8), (960, 540), interpolation=cv2.INTER_AREA)
        cv2.putText(im, esc, (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        tiles.append(im[..., ::-1].copy())
    cv2.imwrite(out, np.vstack([np.hstack(tiles[i:i + 2]) for i in range(0, len(tiles), 2)]))
