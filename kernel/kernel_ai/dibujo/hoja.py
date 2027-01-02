"""La hoja del personaje: frente, tres cuartos, perfil y espalda, la sombra exterior y las siluetas internas.

Tres acabados: «2d» (pinceladas), «3d» (render con Cycles; necesita Blender) e «hibrido» (pincel y línea encima del render). «auto» elige 3d si hay Blender."""
from __future__ import annotations

import dataclasses
import math
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as ndi

from ..core.errors import UserError
from ..core.jsonio import write_json
from ..pro3d import blender as BL
from . import compuerta, cuerpo, pelo, render, ropa
from .ficha import desde_texto
from .luz import etalonar
from . import luz as LZ
from .malla import Pieza, Vista, mirar, triangulos
from .pintor import Pintor, rgb

VISTAS = (("frente", 0.0), ("tres cuartos", 40.0), ("perfil", 90.0), ("espalda", 180.0))
ALTO = 2400                       # alto de trabajo de cada vista (se entrega a la mitad)


def armar(ficha: dict) -> tuple:
    """-> (cuerpo, piezas, mechones). Las piezas son la construcción interna; lo que se ve es su silueta pintada."""
    c = cuerpo.armar(ficha)
    # de la piel solo existe lo que se ve: cabeza, cuello, escote y manos (lo que la ropa cubre no puede asomar)
    visible = np.isin(c.grupo, ["cabeza", "mano.L", "mano.R"]) | ((c.grupo == "torso") & (c.V[:, 1] > c.y["cuello"] - 1.2))
    if ficha["ropa"].get("conjunto") == "remera":                  # la piel termina justo debajo del escote: la tela alisada no la deja asomar
        visible &= ~np.isin(c.grupo, ["torso", "brazo.L", "brazo.R"]) | (c.V[:, 1] > ropa.linea_del_escote(c) - 0.34) | (np.linalg.norm(c.V - c.punto("muneca_L"), axis=1) < 0.9) \
            | (np.linalg.norm(c.V - c.punto("muneca_R"), axis=1) < 0.9)
        visible |= np.isin(c.grupo, ["brazo.L", "brazo.R"]) & (c.V[:, 1] > ropa.linea_del_escote(c) - 0.34) & (np.abs(c.V[:, 0]) < 1.9)
        visible |= (c.V[:, 1] > c.y["cuello"] - 0.45) & (np.abs(c.V[:, 0]) < 1.9)
    for lado in "LR":
        visible |= (c.grupo == "brazo." + lado) & (np.linalg.norm(c.V - c.punto("muneca_" + lado), axis=1) < 0.9)
    piel = Pieza("piel", c.V, c.F[visible[c.F].all(1)], ficha["piel"], "piel")
    ojos = []
    for s in "lr":
        F = triangulos(c.a["f_eye_" + s])
        ojos.append(Pieza("ojos", c.V, F, "#cfc6bd", "ojo"))
    ojos = [Pieza("ojos", c.V, np.concatenate([o.F for o in ojos]), "#cfc6bd", "ojo")]
    c0, R, t = cuerpo.cabeza_derecha(c, ficha)
    mech = pelo.mechones(c0, ficha)
    mech = [{**m, "puntos": m["puntos"] @ R.T + t} for m in mech]
    return c, [piel] + ojos + ropa.vestir(c, ficha), mech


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


ACABADOS = {"2d": "pintada a pincel", "cel": "dibujo animado en planos (cel shading)", "3d": "modelo 3D renderizado", "hibrido": "modelo 3D con pincel encima"}
SIN_BLENDER = ("2d", "cel")


def _sobre_fondo(ruta: Path) -> np.ndarray:
    a = np.asarray(Image.open(ruta).convert("RGBA"), np.float32) / 255.0
    yy = np.linspace(0, 1, a.shape[0], dtype=np.float32)[:, None, None]
    fondo = (1 - yy) * np.array([0.70, 0.68, 0.65], np.float32) + yy * np.array([0.50, 0.48, 0.47], np.float32)
    return a[..., :3] * a[..., 3:] + fondo * (1 - a[..., 3:])


def pincelar_encima(p: Pintor, base: np.ndarray) -> np.ndarray:
    """Acabado híbrido: sobre el render, trazos que siguen el volumen y línea de color en cada capa. El pelo y la piel casi no se tocan."""
    p.lienzo.img[:] = base
    # la línea tiene que caer donde el render muestra el canto: acá manda la profundidad real, sin las capas adelantadas del acabado 2D
    reales = [dataclasses.replace(q, extra={**q.extra, "adelante": min(q.extra.get("adelante", 0.0), 0.06)}) for q in p.piezas]
    ids = mirar(reales, p.v)["id"]
    for n, q in enumerate(p.piezas):
        m = ids == n
        if m.any() and q.material not in ("pelo", "piel", "ojo"):
            p.lienzo.clip = m.astype(np.float32)
            p.pincelada_de_volumen(m, 7, 15, 6, 0.45, 0.07)
            p.lienzo.clip = None
    for n, q in enumerate(p.piezas):
        m = ids == n
        if m.sum() > 60 and q.material not in ("pelo", "ojo", "piel"):
            p.linea(m, rgb(q.color) * 0.25, 2.0, 0.8)
    # donde hay pelo manda el render: la línea de la ropa no puede cruzar los mechones
    pelo = ndi.binary_dilation(ids == len(p.piezas) - 1, iterations=4)[..., None]
    return np.where(pelo, base, p.lienzo.image())


def _renderizados(c, f, piezas, mech, salida: Path, acabado: str, avisar, muestras: int) -> tuple:
    """-> (vistas en imagen, retrato)."""
    vistas, pedidos = [], []
    for i, (nombre, giro) in enumerate(VISTAS):
        v = vista(c, giro)
        v.k, v.size = v.k / 2, (v.size[0] // 2, v.size[1] // 2)
        vistas.append(v)
        pedidos.append({"giro": giro, "cx": 0.0, "cy": v.y_arriba - v.size[1] / (2 * v.k), "k": v.k, "size": list(v.size), "salida": str(salida / f"_render_{i}.png")})
    pedidos.append({**LZ.retrato(f, c.y["ojo"]), "salida": str(salida / "_retrato.png")})
    avisar(0.1, "Armando la escena y renderizando (varios minutos sin placa de video)…")
    render.renderizar(c, f, piezas, mech, pedidos, muestras=muestras)
    ims = []
    for i, (v, pedido) in enumerate(zip(vistas, pedidos)):
        a = _sobre_fondo(Path(pedido["salida"]))
        if acabado == "hibrido":
            avisar(0.7 + 0.05 * i, f"Pincel encima: {VISTAS[i][0]}…")
            a = pincelar_encima(Pintor(c, f, piezas, mech, v), a)
        ims.append(_img(a, 600))
    retrato = _img(_sobre_fondo(salida / "_retrato.png"), 900)
    for p in pedidos:
        Path(p["salida"]).unlink()
    return ims, retrato


def producir(texto: str, salida, *, progress=None, acabado: str = "auto", muestras: int = 48) -> dict:
    """Del pedido a la hoja. Deja `hoja.png`, `siluetas.png`, una imagen por vista, `ficha.json` y `informe.json`."""
    t0 = time.time()
    salida = Path(salida)
    salida.mkdir(parents=True, exist_ok=True)
    avisar = progress or (lambda *_: None)
    f = desde_texto(texto)
    if acabado == "auto":                                  # lo que diga el pedido («pintado a mano», «realista»…) y, si no dice, 3d cuando hay Blender
        acabado = f.get("acabado") or ("3d" if BL.find() else "2d")
        if acabado not in SIN_BLENDER and not BL.find():
            acabado = "2d"
    if acabado not in ACABADOS:
        raise UserError(f"Acabado desconocido: {acabado}. Hay: {', '.join(ACABADOS)}.")
    write_json(salida / "ficha.json", f)
    avisar(0.02, "Construyendo el cuerpo, la ropa y los mechones…")
    c, piezas, mech = armar(f)
    pintadas, exteriores, internas, puertas = [], [], [], {}
    for i, (nombre, giro) in enumerate(VISTAS):
        avisar(0.08 + 0.2 * i if acabado in SIN_BLENDER else 0.04 + 0.01 * i, f"Pintando: {nombre}…" if acabado in SIN_BLENDER else f"Siluetas: {nombre}…")
        p = Pintor(c, f, piezas, mech, vista(c, giro))
        capas = [{"nombre": k, "mascara": m} for k, m in p.buf["enteras"].items() if k != "ojos"]
        puertas[nombre] = compuerta.exigir(capas)
        if acabado in SIN_BLENDER:
            pintadas.append(_img(p.cel() if acabado == "cel" else p.pintar(), 600))
        ext, intr = _plano(p)
        exteriores.append(_img(ext, 300))
        internas.append(_img(intr, 300))
    if acabado not in SIN_BLENDER:
        pintadas, retrato = _renderizados(c, f, piezas, mech, salida, acabado, avisar, muestras)
        etalonar(retrato, f.get("grado")).save(salida / "retrato.png")
    pintadas = [etalonar(im, f.get("grado")) for im in pintadas]
    for i, (im, (nombre, _)) in enumerate(zip(pintadas, VISTAS)):
        im.save(salida / f"vista_{i + 1}_{nombre.replace(' ', '_')}.png")
    w, h = pintadas[0].size
    hoja = Image.new("RGB", (w * 4, h + 120), (178, 173, 167))
    d = ImageDraw.Draw(hoja)
    d.rectangle((0, 0, w * 4, 69), fill=(38, 34, 33))
    d.text((24, 18), f"{f['nombre']} · {f['edad']} años · hoja de personaje — {ACABADOS[acabado]} por Kernel desde la ficha, sin imágenes de referencia", font=_fuente(30), fill=(235, 228, 216))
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
    informe = {"acabado": acabado, "texto": texto, "ficha": f, "piezas": [p.nombre for p in piezas], "mechones": len(mech), "compuerta": puertas, "segundos": round(time.time() - t0, 1),
               "inferido": "todo: no hubo imagen de referencia", "archivos": sorted(p.name for p in salida.glob("*.png"))}
    write_json(salida / "informe.json", informe)
    avisar(1.0, "Hoja lista.")
    return informe
