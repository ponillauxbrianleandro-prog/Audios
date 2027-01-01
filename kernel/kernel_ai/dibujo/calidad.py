"""El banco de calidad: un retrato con el encuadre de la referencia y cifras por zona para saber en qué se parece y en qué no.

La referencia solo se MIDE (nunca entra en el dibujo). Las zonas son fracciones del cuadro: valen porque el retrato usa la misma composición.
Las cifras no dicen «es igual»: dicen qué falta (luz, color, detalle de piel, pelo y tela, mechones sueltos). La comparación final es a ojo, lado a lado."""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

from ..core.jsonio import write_json
from . import hoja, render

TAMANO = (720, 900)
# zonas (x0, y0, x1, y1) en fracciones del cuadro
ZONAS = {"cara": (0.35, 0.30, 0.68, 0.62), "pelo": (0.06, 0.10, 0.36, 0.70), "coronilla": (0.25, 0.05, 0.70, 0.22),
         "tela": (0.12, 0.76, 0.88, 0.99), "fondo": (0.0, 0.0, 0.12, 0.35)}
ENCUADRE = {"k": 176.0, "baja": 0.40, "giro": 6.0, "elevacion": 5.0, "focal": 85.0}


def recorte(a: np.ndarray, zona: str) -> np.ndarray:
    h, w = a.shape[:2]
    x0, y0, x1, y1 = ZONAS[zona]
    return a[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)]


def _rgb(ruta_o_img) -> np.ndarray:
    im = ruta_o_img if isinstance(ruta_o_img, Image.Image) else Image.open(ruta_o_img)
    return np.asarray(im.convert("RGB").resize(TAMANO, Image.LANCZOS), np.float32) / 255.0


def _luma(a):
    return a @ np.array([0.2126, 0.7152, 0.0722], np.float32)


def rasgos(img: np.ndarray) -> dict:
    """Por zona: luz media, contraste, calidez (rojo − azul) y detalle fino (energía de alta frecuencia sobre la luz local)."""
    y = _luma(img)
    fino = np.abs(y - ndi.gaussian_filter(y, 1.2))
    medio = np.abs(ndi.gaussian_filter(y, 1.2) - ndi.gaussian_filter(y, 5.0))
    out = {}
    for z in ZONAS:
        l, c = recorte(y, z), recorte(img, z)
        base = float(l.mean()) + 0.06
        out[z] = {"luz": float(l.mean()), "contraste": float(np.percentile(l, 95) - np.percentile(l, 5)),
                  "calidez": float((c[..., 0] - c[..., 2]).mean()), "detalle": float(recorte(fino, z).mean() / base),
                  "forma": float(recorte(medio, z).mean() / base)}
    return out


def comparar(salida, referencia) -> dict:
    """-> {"zonas": {zona: {rasgo: {propio, referencia, puntaje}}}, "puntaje": 0..100}. El puntaje es 100 solo si las medidas coinciden."""
    a, b = rasgos(_rgb(salida)), rasgos(_rgb(referencia))
    zonas, todos = {}, []
    for z in ZONAS:
        zonas[z] = {}
        for k, vb in b[z].items():
            va = a[z][k]
            if k in ("detalle", "forma", "contraste"):
                p = min(va, vb) / max(va, vb, 1e-6)
            else:
                p = max(0.0, 1.0 - abs(va - vb) / 0.30)
            zonas[z][k] = {"propio": round(va, 4), "referencia": round(vb, 4), "puntaje": round(100 * p, 1)}
            todos.append(p)
    return {"zonas": zonas, "puntaje": round(100 * float(np.mean(todos)), 1)}


def lado_a_lado(salida, referencia, destino, titulo: str = "") -> Path:
    a, b = Image.fromarray((_rgb(referencia) * 255).astype(np.uint8)), Image.fromarray((_rgb(salida) * 255).astype(np.uint8))
    w, h = TAMANO
    lienzo = Image.new("RGB", (w * 2 + 12, h + 44), (28, 26, 26))
    lienzo.paste(a, (0, 44))
    lienzo.paste(b, (w + 12, 44))
    d = ImageDraw.Draw(lienzo)
    d.text((14, 12), "referencia", font=hoja._fuente(22), fill=(236, 230, 220))
    d.text((w + 26, 12), "Kernel " + titulo, font=hoja._fuente(22), fill=(236, 230, 220))
    Path(destino).parent.mkdir(parents=True, exist_ok=True)
    lienzo.save(destino, quality=90)
    return Path(destino)


def fondo_de_estudio(tam: tuple, semilla: int = 3) -> np.ndarray:
    """Fondo oscuro y frío, fuera de foco: manchas grandes de valor distinto y un resplandor suave detrás de la cabeza."""
    w, h = tam
    r = np.random.default_rng(semilla)
    n = ndi.gaussian_filter(r.standard_normal((h, w)), w / 22)
    n = n / (np.abs(n).max() + 1e-9)
    fino = ndi.gaussian_filter(r.standard_normal((h, w)), w / 90)
    fino = fino / (np.abs(fino).max() + 1e-9)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    halo = np.exp(-(((xx - w * 0.72) / (w * 0.35)) ** 2 + ((yy - h * 0.28) / (h * 0.30)) ** 2))
    v = np.clip(0.085 + 0.045 * n + 0.012 * fino + 0.07 * halo - 0.035 * (yy / h), 0.01, 1)
    return (v[..., None] * np.array([0.86, 0.97, 1.10], np.float32)).astype(np.float32)


def revelar(crudo: Path, destino: Path, *, semilla: int = 3) -> Path:
    """Del render con transparencia a la foto final: fondo, halo de las luces, viñeta y grano."""
    a = np.asarray(Image.open(crudo).convert("RGBA"), np.float32) / 255.0
    fondo = fondo_de_estudio((a.shape[1], a.shape[0]), semilla)
    img = a[..., :3] * a[..., 3:] + fondo * (1 - a[..., 3:])
    brillo = np.clip(_luma(img) - 0.72, 0, 1)[..., None] * img
    img = img + ndi.gaussian_filter(brillo, (6, 6, 0)) * 0.6
    h, w = img.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    vin = 1.0 - 0.38 * np.clip(((xx - w * 0.5) / (w * 0.72)) ** 2 + ((yy - h * 0.45) / (h * 0.70)) ** 2 - 0.15, 0, 1)
    img = img * vin[..., None]
    grano = np.random.default_rng(semilla + 1).standard_normal((h, w)).astype(np.float32)[..., None]
    img = img + grano * 0.012
    Image.fromarray((np.clip(img, 0, 1) * 255).round().astype(np.uint8)).save(destino)
    return Path(destino)


def retrato(ficha: dict, destino, *, muestras: int = 96, escala: float = 1.0) -> Path:
    """El retrato con la composición de la referencia."""
    c, piezas, mech = hoja.armar(ficha)
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    crudo = destino.with_name("_crudo_" + destino.stem + ".png")
    w, h = int(TAMANO[0] * escala), int(TAMANO[1] * escala)
    vista = {"giro": ENCUADRE["giro"], "cx": 0.0, "cy": float(c.y["ojo"]) - ENCUADRE["baja"], "k": ENCUADRE["k"] * escala, "size": [w, h],
             "elevacion": ENCUADRE["elevacion"], "focal": ENCUADRE["focal"], "salida": str(crudo)}
    render.renderizar(c, ficha, piezas, mech, [vista], muestras=muestras)
    revelar(crudo, destino, semilla=ficha["semilla"])
    crudo.unlink()
    return destino


def evaluar(ficha: dict, referencia, carpeta, *, muestras: int = 96, escala: float = 1.0) -> dict:
    carpeta = Path(carpeta)
    img = retrato(ficha, carpeta / "retrato.png", muestras=muestras, escala=escala)
    res = comparar(img, referencia)
    lado_a_lado(img, referencia, carpeta / "lado_a_lado.jpg", f"· puntaje de medidas {res['puntaje']}")
    write_json(carpeta / "calidad.json", res)
    return res


__all__ = ["ENCUADRE", "TAMANO", "ZONAS", "comparar", "evaluar", "lado_a_lado", "retrato", "revelar", "rasgos"]
