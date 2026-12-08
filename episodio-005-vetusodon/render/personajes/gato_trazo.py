#!/usr/bin/env python3
"""Del dibujo del autor al busto frontal vectorial del gato (ronda 4).

  .venv_render/bin/python render/personajes/gato_trazo.py DIBUJO.png [SALIDA_DIR]

1) recorta el gato (sin el libro de referencia), 2) lo vectoriza con `vtracer` (visioncortex/vtracer, trazado por colores en capas apiladas),
3) redibuja las rutas con skia sobre fondo transparente (el exterior se saca por relleno desde las esquinas; las manchas blancas de los ojos se conservan),
4) deja `busto_frontal.png` (RGBA) y `busto_frontal.svg`. Sin IA generativa: solo trazado geométrico del dibujo que el autor cedió para copiar su estilo.
"""
import re
import sys
from pathlib import Path

import numpy as np
import skia
import cv2
from PIL import Image

AQUI = Path(__file__).resolve().parent
ASSETS = AQUI.parents[1] / "assets" / "gato"
ESCALA = 3                                   # el dibujo es de 4050 px de ancho: se traza a 1350


def recortar(ruta):
    im = Image.open(ruta).convert("RGB")
    W, H = im.size
    gato = im.crop((0, int(H * 0.395), W, H))
    return gato.resize((gato.width // ESCALA, gato.height // ESCALA), Image.LANCZOS)


def mascara_exterior(img):
    """alfa = 0 donde el blanco toca el borde (fondo); 255 en el gato (los brillos blancos de los ojos quedan dentro)."""
    a = np.asarray(img)
    blanco = (a.min(axis=2) >= 243).astype(np.uint8)
    h, w = blanco.shape
    relleno = np.zeros((h + 2, w + 2), np.uint8)
    fondo = np.zeros_like(blanco)
    marca = blanco.copy()
    for pt in [(0, 0), (w - 1, 0), (w - 1, h // 3), (0, h // 3), (w // 2, 0)]:
        if marca[pt[1], pt[0]] == 1:
            tmp = marca.copy()
            cv2.floodFill(tmp, relleno.copy(), pt, 2)
            fondo |= (tmp == 2).astype(np.uint8)
    alfa = np.where(fondo == 1, 0, 255).astype(np.uint8)
    alfa = cv2.morphologyEx(alfa, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    return cv2.GaussianBlur(alfa, (0, 0), 0.8)


def rutas_svg(texto):
    """[(path skia, '#rrggbb')] de un SVG de vtracer (M, C, L, Z absolutos y relativos)."""
    out = []
    for m in re.finditer(r'<path d="([^"]+)" fill="(#[0-9A-Fa-f]{6})"(?: transform="translate\(([-\d.]+),([-\d.]+)\)")?', texto):
        d, col, tx, ty = m.groups()
        tx, ty = float(tx or 0), float(ty or 0)
        p = skia.Path()
        toks = re.findall(r"[MmCcLlZz]|-?\d*\.?\d+(?:e-?\d+)?", d)
        i, cmd, x, y, ix, iy = 0, None, 0.0, 0.0, 0.0, 0.0
        num = lambda k: float(toks[k])
        while i < len(toks):
            if toks[i] in "MmCcLlZz":
                cmd = toks[i]
                i += 1
                if cmd in "Zz":
                    p.close()
                    x, y = ix, iy
                    continue
            if cmd in "Mm":
                nx, ny = num(i), num(i + 1)
                x, y = (nx, ny) if cmd == "M" else (x + nx, y + ny)
                p.moveTo(x + tx, y + ty)
                ix, iy = x, y
                i += 2
                cmd = "L" if cmd == "M" else "l"
            elif cmd in "Ll":
                nx, ny = num(i), num(i + 1)
                x, y = (nx, ny) if cmd == "L" else (x + nx, y + ny)
                p.lineTo(x + tx, y + ty)
                i += 2
            elif cmd in "Cc":
                v = [num(i + k) for k in range(6)]
                if cmd == "c":
                    v = [v[0] + x, v[1] + y, v[2] + x, v[3] + y, v[4] + x, v[5] + y]
                p.cubicTo(v[0] + tx, v[1] + ty, v[2] + tx, v[3] + ty, v[4] + tx, v[5] + ty)
                x, y = v[4], v[5]
                i += 6
            else:
                break
        out.append((p, col))
    return out


def dibujar(rutas, w, h, ancho_trazo=0.0):
    surf = skia.Surface(w, h)
    c = surf.getCanvas()
    c.clear(skia.ColorTRANSPARENT)
    for p, col in rutas:
        paint = skia.Paint(AntiAlias=True, Color=skia.Color(int(col[1:3], 16), int(col[3:5], 16), int(col[5:7], 16)))
        paint.setStyle(skia.Paint.kFill_Style)
        c.drawPath(p, paint)
        if ancho_trazo:                                    # cubre las costuras entre capas apiladas
            paint.setStyle(skia.Paint.kStroke_Style)
            paint.setStrokeWidth(ancho_trazo)
            c.drawPath(p, paint)
    return np.frombuffer(surf.makeImageSnapshot().tobytes(), np.uint8).reshape(h, w, 4).copy()


def main():
    import vtracer
    dibujo = Path(sys.argv[1])
    salida = Path(sys.argv[2]) if len(sys.argv) > 2 else ASSETS
    salida.mkdir(parents=True, exist_ok=True)
    gato = recortar(dibujo)
    tmp_png, svg = salida / "_gato_para_trazar.png", salida / "busto_frontal.svg"
    gato.save(tmp_png)
    vtracer.convert_file(str(tmp_png), str(svg))
    tmp_png.unlink()
    rutas = rutas_svg(svg.read_text())
    w, h = gato.size
    rgba = dibujar(rutas, w, h, ancho_trazo=0.6)
    alfa = mascara_exterior(gato)
    rgba[..., 3] = np.minimum(rgba[..., 3], alfa)
    Image.fromarray(cv2.cvtColor(rgba, cv2.COLOR_BGRA2RGBA)).save(salida / "busto_frontal.png")
    print("rutas:", len(rutas), "| tamaño:", (w, h), "| ->", salida / "busto_frontal.png")


if __name__ == "__main__":
    main()
