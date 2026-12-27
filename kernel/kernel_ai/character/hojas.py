"""Hojas de cuadros para 2D: hoja en grilla, piel de cebolla y archivo OpenRaster (.ora) con una capa por cuadro, editable en Krita o GIMP."""
from __future__ import annotations

import io
import math
import zipfile
from pathlib import Path
from xml.sax.saxutils import quoteattr

import numpy as np
from PIL import Image


def _rgba(x) -> Image.Image:
    return (x if isinstance(x, Image.Image) else Image.fromarray(np.asarray(x))).convert("RGBA")


def hoja(cuadros: list, columnas: int | None = None) -> Image.Image:
    ims = [_rgba(c) for c in cuadros]
    w, h = ims[0].size
    n = columnas or math.ceil(math.sqrt(len(ims)))
    out = Image.new("RGBA", (w * n, h * math.ceil(len(ims) / n)))
    for i, im in enumerate(ims):
        out.paste(im, ((i % n) * w, (i // n) * h))
    return out


def cebolla(cuadros: list, actual: int, *, antes: int = 1, despues: int = 1, fuerza: float = 0.35) -> Image.Image:
    """El cuadro `actual` entero; lo que cambia en los vecinos, encima: rojo lo anterior, azul lo que sigue."""
    base = np.asarray(_rgba(cuadros[actual]), np.float32)
    out = base.copy()
    for pasos, tinte, signo in ((antes, (220, 40, 40), -1), (despues, (40, 80, 230), 1)):
        for k in range(1, pasos + 1):
            j = actual + signo * k
            if not 0 <= j < len(cuadros):
                continue
            v = np.asarray(_rgba(cuadros[j]), np.float32)
            cambio = (np.abs(v[..., :3] - base[..., :3]).sum(2) > 24)[..., None] * (fuerza / k)
            out[..., :3] = out[..., :3] * (1 - cambio) + np.array(tinte, np.float32) * cambio
    return Image.fromarray(np.clip(out + 0.5, 0, 255).astype(np.uint8))


def _png(im: Image.Image) -> bytes:
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


def ora(cuadros: list, ruta, *, nombres: list | None = None) -> Path:
    """OpenRaster: el primer cuadro visible, los demás apagados; cada uno en su capa."""
    ims = [_rgba(c) for c in cuadros]
    w, h = ims[0].size
    nombres = nombres or [f"cuadro {i + 1}" for i in range(len(ims))]
    capas = "".join(f'<layer name={quoteattr(n)} src="data/{i:04d}.png" x="0" y="0" opacity="1.0" visibility="{"visible" if i == 0 else "hidden"}"/>' for i, n in enumerate(nombres))
    xml = f'<?xml version="1.0" encoding="UTF-8"?><image version="0.0.3" w="{w}" h="{h}"><stack>{capas}</stack></image>'
    ruta = Path(ruta)
    with zipfile.ZipFile(ruta, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(zipfile.ZipInfo("mimetype"), "image/openraster", compress_type=zipfile.ZIP_STORED)
        z.writestr("stack.xml", xml)
        for i, im in enumerate(ims):
            z.writestr(f"data/{i:04d}.png", _png(im))
        z.writestr("mergedimage.png", _png(ims[0]))
        mini = ims[0].copy()
        mini.thumbnail((256, 256))
        z.writestr("Thumbnails/thumbnail.png", _png(mini))
    return ruta


def exportar(cuadros: list, carpeta, nombre: str) -> list[str]:
    carpeta = Path(carpeta)
    hoja(cuadros).save(carpeta / f"{nombre}_hoja.png")
    cebolla(cuadros, min(1, len(cuadros) - 1)).save(carpeta / f"{nombre}_cebolla.png")
    ora(cuadros, carpeta / f"{nombre}.ora")
    return [f"{nombre}_hoja.png", f"{nombre}_cebolla.png", f"{nombre}.ora"]
