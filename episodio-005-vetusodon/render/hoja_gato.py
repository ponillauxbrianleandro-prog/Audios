#!/usr/bin/env python3
"""Hoja de personaje del GATO peludo: el dibujo del autor vectorizado, el diseño por código en todas las vistas, los 6 estilos y las poses de la animación.

  python3 hoja_gato.py SALIDA.png
"""
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI / "personajes"))
import gato_peludo as G

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_R = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
BG = (232, 230, 224)


def celda(g, pose, w, h, ancla, **kw):
    arr = g.dibujar(pose, w, h, ancla, **kw)
    im = Image.fromarray(arr, "RGBA")
    f = Image.new("RGBA", (w, h), BG + (255,))
    f.alpha_composite(im)
    return f.convert("RGB")


def main(salida):
    cw, ch = 560, 520
    lienzo = Image.new("RGB", (cw * 5, ch * 4 + 150), BG)
    d = ImageDraw.Draw(lienzo)
    ft = ImageFont.truetype(FONT, 26)
    fs = ImageFont.truetype(FONT_R, 20)
    d.text((16, 10), "GATO PELUDO — nueva mascota del canal (dibujo del autor → rig 2D por código; mismos colores que el libro)", font=ft, fill=(40, 30, 30))

    def pegar(im, i, j, rot=None):
        lienzo.paste(im, (i * cw, 50 + j * ch))
        if rot:
            d.text((i * cw + 10, 50 + j * ch + ch - 28), rot, font=fs, fill=(60, 50, 50))

    # fila 0: dibujo vectorizado del autor + vistas del estilo peluche
    bust = Image.open(AQUI.parent / "assets" / "gato" / "busto_frontal.png").convert("RGBA")
    k = min((cw - 20) / bust.width, (ch - 40) / bust.height)
    b = bust.resize((int(bust.width * k), int(bust.height * k)), Image.LANCZOS)
    f = Image.new("RGBA", (cw, ch), BG + (255,))
    f.alpha_composite(b, ((cw - b.width) // 2, 10))
    pegar(f.convert("RGB"), 0, 0, "dibujo del autor (vectorizado con vtracer)")
    g = G.Gato("peluche", px=330)
    gp = G.Gato("peluche", px=250)
    pegar(celda(g, dict(cabeza=dict(yaw=0.0)), cw, ch, (cw / 2, ch - 40), vista="frente"), 1, 0, "peluche · de frente (pata de 6 almohadillas + «3»)")
    pegar(celda(gp, dict(cabeza=dict(yaw=0.55)), cw, ch, (cw / 2 + 10, ch - 40)), 2, 0, "peluche · de perfil (parado: libro con patas)")
    pegar(celda(gp, dict(cabeza=dict(yaw=0.45)), cw, ch, (cw / 2 + 10, ch - 40), pan=True), 3, 0, "peluche · en «pan» (libro en reposo)")
    pegar(celda(gp, dict(cabeza=dict(yaw=0.55)), cw, ch, (cw / 2 - 10, ch - 40), direccion=-1), 4, 0, "mirando a la izquierda: el «3» no se espeja")
    # fila 1-2: estilos en perfil
    estilos = ["realista", "toon3d", "hamster_triste", "shiba_reojo", "capibara_zen"]
    nombres = {"realista": "realista (el de la animación)", "toon3d": "toon3d (formas lisas, tipo gato 3D)", "hamster_triste": "meme: hámster triste", "shiba_reojo": "meme: shiba de reojo", "capibara_zen": "meme: capibara zen"}
    for i, e in enumerate(estilos):
        g = G.Gato(e, px=250)
        pegar(celda(g, dict(cabeza=dict(yaw=0.55)), cw, ch, (cw / 2 + 10, ch - 40)), i, 1, nombres[e])
        pegar(celda(g, dict(cabeza=dict(yaw=0.0)), cw, ch, (cw / 2, ch - 40), vista="frente"), i, 2, nombres[e] + " · frente")
    # fila 3: poses de la animación (estilo realista)
    g = G.Gato("realista", px=250)
    poses = [("camina", dict(patas={"ta": (-0.12, 0.0), "tf": (-0.30, 0.0), "da": (0.46, 0.0), "df": (0.32, 0.07)}, alt=0.51, cabeza=dict(yaw=0.6))),
             ("se agacha para saltar", dict(alt=0.39, sq=(1.05, 0.9), cabeza=dict(yaw=0.8, pitch=8))),
             ("en el aire", dict(alt=0.58, pitch=-10, patas=G.__dict__.get("_x", None) or dict(da=(0.62, 0.18), df=(0.72, 0.22), ta=(-0.6, 0.24), tf=(-0.52, 0.2)), cabeza=dict(yaw=0.85))),
             ("mira y analiza", dict(alt=0.50, pitch=-3, cabeza=dict(yaw=0.85, pitch=34, roll=12, dy=-0.025))),
             ("ladra (boca abierta)", dict(alt=0.52, pitch=-5, cabeza=dict(yaw=0.6, pitch=-20, boca=1.0)))]
    for i, (n, p) in enumerate(poses):
        pegar(celda(g, p, cw, ch, (cw / 2 + 10, ch - 40)), i, 3, n)
    # paleta
    y0 = ch * 4 + 60
    d.text((16, y0 - 6), "Paleta (medida del dibujo del autor y de la tapa del libro; el gato no usa otros colores):", font=fs, fill=(40, 30, 30))
    claves = [("granate", "tapa / pelaje"), ("granate_osc", "sombra de pelo"), ("granate_cla", "luz de pelo"), ("crema", "hojas: cachetes, panza, muslos"), ("oro", "pata de oso"), ("tinta", "ojos, «3», patas"),
              ("oliva", "anillo del ojo"), ("nariz", "nariz y boca"), ("ceja", "cejas")]
    for i, (c, n) in enumerate(claves):
        x = 16 + i * 265
        d.rectangle([x, y0 + 24, x + 40, y0 + 64], fill=G.PAL[c], outline=(40, 30, 30))
        d.text((x + 48, y0 + 24), c, font=fs, fill=(40, 30, 30))
        d.text((x + 48, y0 + 46), n, font=ImageFont.truetype(FONT_R, 15), fill=(70, 60, 60))
    lienzo.save(salida)
    return lienzo.size


if __name__ == "__main__":
    print(main(sys.argv[1] if len(sys.argv) > 1 else "hoja_personaje_gato.png"))
