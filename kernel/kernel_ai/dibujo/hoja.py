"""La hoja del personaje: frente, tres cuartos, perfil y espalda pintados, la sombra exterior, las siluetas internas y los pasos por capas."""
from __future__ import annotations

import math
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from ..core.jsonio import write_json
from . import compuerta, cuerpo, pelo, ropa
from .ficha import desde_texto
from .malla import Pieza, Vista, triangulos
from .pintor import Pintor, rgb

VISTAS = (("frente", 0.0), ("tres cuartos", 40.0), ("perfil", 90.0), ("espalda", 180.0))
ALTO = 2400                       # alto de trabajo de cada vista (se entrega a la mitad)


def armar(ficha: dict) -> tuple:
    """-> (cuerpo, piezas, mechones). Las piezas son la construcción interna; lo que se ve es su silueta pintada."""
    c = cuerpo.armar(ficha)
    # de la piel solo existe lo que se ve: cabeza, cuello, escote y manos (lo que la ropa cubre no puede asomar)
    visible = np.isin(c.grupo, ["cabeza", "mano.L", "mano.R"]) | ((c.grupo == "torso") & (c.V[:, 1] > c.y["cuello"] - 1.2))
    for lado in "LR":
        visible |= (c.grupo == "brazo." + lado) & (np.linalg.norm(c.V - c.punto("muneca_" + lado), axis=1) < 0.9)
    piel = Pieza("piel", c.V, c.F[visible[c.F].all(1)], ficha["piel"], "piel")
    ojos = []
    for s in "lr":
        F = triangulos(c.a["f_eye_" + s])
        ojos.append(Pieza("ojos", c.V, F, "#cfc6bd", "ojo"))
    ojos = [Pieza("ojos", c.V, np.concatenate([o.F for o in ojos]), "#cfc6bd", "ojo")]
    return c, [piel] + ojos + ropa.vestir(c, ficha), pelo.mechones(c, ficha)


def vista(c, giro: float) -> Vista:
    alto = c.y["tope"] - c.y["piso"] + 1.6
    return Vista(math.radians(giro), ALTO / alto, (int(ALTO * 0.50), ALTO), c.y["tope"] + 1.0)


def _fuente(t: int):
    for ruta in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(ruta, t)
        except OSError:
            continue
    return ImageFont.load_default(t)


def _img(a: np.ndarray, ancho: int) -> Image.Image:
    im = Image.fromarray((np.clip(a, 0, 1) * 255).round().astype(np.uint8))
    return im.resize((ancho, round(ancho * im.height / im.width)), Image.LANCZOS)


def _plano(p: Pintor) -> tuple:
    """(sombra exterior, siluetas internas por color de pieza)"""
    ids = p.buf["id"]
    fondo = np.array([0.93, 0.92, 0.90], np.float32)
    exterior = np.where((ids >= 0)[..., None], np.array([0.09, 0.08, 0.09], np.float32), fondo)
    colores = np.stack([rgb(q.color) for q in p.piezas] + [fondo])
    colores[[q.nombre for q in p.piezas].index("pelo")] = rgb(p.f["pelo"]["raiz"])
    return exterior, colores[ids]


def producir(texto: str, salida, *, progress=None) -> dict:
    """Del pedido a la hoja. Deja `hoja.png`, `siluetas.png`, una imagen por vista, `ficha.json` y `informe.json`."""
    t0 = time.time()
    salida = Path(salida)
    salida.mkdir(parents=True, exist_ok=True)
    avisar = progress or (lambda *_: None)
    f = desde_texto(texto)
    write_json(salida / "ficha.json", f)
    avisar(0.02, "Construyendo el cuerpo, la ropa y los mechones…")
    c, piezas, mech = armar(f)
    pintadas, exteriores, internas, puertas = [], [], [], {}
    for i, (nombre, giro) in enumerate(VISTAS):
        avisar(0.08 + 0.2 * i, f"Pintando: {nombre}…")
        p = Pintor(c, f, piezas, mech, vista(c, giro))
        capas = [{"nombre": k, "mascara": m} for k, m in p.buf["enteras"].items() if k != "ojos"]
        puertas[nombre] = compuerta.exigir(capas)
        a = p.pintar()
        pintadas.append(_img(a, 600))
        pintadas[-1].save(salida / f"vista_{i + 1}_{nombre.replace(' ', '_')}.png")
        ext, intr = _plano(p)
        exteriores.append(_img(ext, 300))
        internas.append(_img(intr, 300))
    w, h = pintadas[0].size
    hoja = Image.new("RGB", (w * 4, h + 120), (178, 173, 167))
    d = ImageDraw.Draw(hoja)
    d.rectangle((0, 0, w * 4, 69), fill=(38, 34, 33))
    d.text((24, 18), f"{f['nombre']} · {f['edad']} años · hoja de personaje — dibujada por Kernel desde la ficha, sin imágenes de referencia", font=_fuente(30), fill=(235, 228, 216))
    for i, (im, (nombre, _)) in enumerate(zip(pintadas, VISTAS)):
        hoja.paste(im, (i * w, 70))
        d.text((i * w + 20, h + 82), nombre, font=_fuente(26), fill=(50, 40, 36))
    hoja.save(salida / "hoja.png")
    sw, sh = exteriores[0].size
    sil = Image.new("RGB", (sw * 8, sh + 50), (238, 235, 230))
    d = ImageDraw.Draw(sil)
    for i, im in enumerate(exteriores + internas):
        sil.paste(im, (i * sw, 50))
    d.text((16, 12), "1 · sombra exterior (cada mechón)", font=_fuente(24), fill=(40, 30, 28))
    d.text((sw * 4 + 16, 12), "2 · siluetas internas (cuerpo, pelo, ropa, equipo)", font=_fuente(24), fill=(40, 30, 28))
    sil.save(salida / "siluetas.png")
    informe = {"texto": texto, "ficha": f, "piezas": [p.nombre for p in piezas], "mechones": len(mech), "compuerta": puertas, "segundos": round(time.time() - t0, 1),
               "inferido": "todo: no hubo imagen de referencia", "archivos": sorted(p.name for p in salida.glob("*.png"))}
    write_json(salida / "informe.json", informe)
    avisar(1.0, "Hoja lista.")
    return informe
