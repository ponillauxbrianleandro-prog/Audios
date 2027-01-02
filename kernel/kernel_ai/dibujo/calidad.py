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


# ------------------------------------------------------------------ la vara exigente: dónde están las cosas, qué forma tienen y cómo se perciben
ZONAS_FINAS = {"ojos": (0.36, 0.38, 0.66, 0.47), "boca": (0.42, 0.53, 0.62, 0.62), "cara": ZONAS["cara"], "pelo": ZONAS["pelo"],
               "coronilla": ZONAS["coronilla"], "tela": ZONAS["tela"], "fondo": ZONAS["fondo"]}
_CARA = slice(23, 91)                                  # los 68 puntos de la cara del esqueleto de 133
_MEMO: dict = {}


def _zona(a: np.ndarray, caja: tuple) -> np.ndarray:
    h, w = a.shape[:2]
    return a[int(caja[1] * h):int(caja[3] * h), int(caja[0] * w):int(caja[2] * w)]


def _de_las_redes(u8: np.ndarray) -> dict:
    """Puntos de la cara y silueta de una imagen (lo caro se guarda: la referencia se mide una sola vez). Lo que no haya queda en None."""
    import hashlib
    clave = hashlib.sha1(u8.tobytes()).hexdigest()
    if clave not in _MEMO:
        r = {"cara": None, "silueta": None}
        try:
            from ..ojos import pose, sesion
            if sesion.disponible("pose"):
                res = pose.puntos(u8)
                if float(np.median(res["confianza"][_CARA])) > 0.3:
                    r["cara"] = res["puntos"][_CARA].astype(np.float32)
        except Exception:  # noqa: BLE001 — sin la red (o sin sus bibliotecas) esa medida no se hace, y se dice
            pass
        try:
            from ..ojos import silueta
            r["silueta"] = silueta.personaje(u8, tipo="foto")["mascara"]
        except Exception:  # noqa: BLE001
            pass
        _MEMO[clave] = r
    return _MEMO[clave]


def _ssim_luz(a: np.ndarray, b: np.ndarray) -> float:
    """SSIM de la luz a baja resolución: mide dónde caen las luces, las sombras y las formas, no el grano."""
    from ..evaluation.metrics import ssim
    x = [np.asarray(Image.fromarray((_luma(v) * 255).astype(np.uint8)).resize((max(16, v.shape[1] // 4), max(16, v.shape[0] // 4)), Image.BOX), np.float32) / 255.0 for v in (a, b)]
    return float(max(0.0, ssim(np.repeat(x[0][..., None], 3, 2), np.repeat(x[1][..., None], 3, 2))))


def _percepcion(a: np.ndarray, b: np.ndarray) -> float | None:
    try:
        from ..ojos import percepcion
        return float(percepcion.lpips(a, b))
    except Exception:  # noqa: BLE001
        return None


def parecido(salida, referencia) -> dict:
    """La medida exigente (0..100): rasgos de la cara en su lugar, silueta, estructura de luz y diferencia perceptual, más las cifras por zona.

    100 solo si la imagen es la referencia. Lo que no se pueda medir en esta máquina queda en None y en `no_medido`."""
    a, b = _rgb(salida), _rgb(referencia)
    ua, ub = (a * 255).round().astype(np.uint8), (b * 255).round().astype(np.uint8)
    base = comparar(salida, referencia)
    partes: dict = {"color_luz_detalle": base["puntaje"]}
    estructura = {z: round(100 * _ssim_luz(_zona(a, c), _zona(b, c)), 1) for z, c in ZONAS_FINAS.items()}
    partes["estructura"] = round(float(np.mean(list(estructura.values()))), 1)
    perc = {z: _percepcion(_zona(ua, c), _zona(ub, c)) for z, c in ZONAS_FINAS.items()}
    ok = [v for v in perc.values() if v is not None]
    partes["percepcion"] = round(100 * float(np.mean([max(0.0, 1.0 - v) for v in ok])), 1) if ok else None
    ra, rb = _de_las_redes(ua), _de_las_redes(ub)
    partes["rasgos"] = partes["silueta"] = None
    error_cara = None
    if rb["cara"] is not None:
        if ra["cara"] is None:
            partes["rasgos"] = 0.0                          # la referencia tiene cara y en la salida no se la encuentra
        else:
            ojo_i, ojo_d = rb["cara"][36:42].mean(0), rb["cara"][42:48].mean(0)
            d = float(np.linalg.norm(ojo_i - ojo_d)) + 1e-6
            error_cara = float(np.mean(np.linalg.norm(ra["cara"] - rb["cara"], axis=1)) / d)
            partes["rasgos"] = round(100 * max(0.0, 1.0 - error_cara / 0.5), 1)
    if ra["silueta"] is not None and rb["silueta"] is not None:
        u = (ra["silueta"] | rb["silueta"]).sum()
        partes["silueta"] = round(100 * float((ra["silueta"] & rb["silueta"]).sum() / max(u, 1)), 1)
    medidas = [v for v in partes.values() if v is not None]
    return {"parecido": round(float(np.mean(medidas)), 1), "partes": partes, "no_medido": sorted(k for k, v in partes.items() if v is None),
            "estructura": estructura, "perceptual": {z: None if v is None else round(v, 3) for z, v in perc.items()},
            "error_de_cara": None if error_cara is None else round(error_cara, 3), "zonas": base["zonas"]}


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


def objetos_de_fondo(fondo: np.ndarray, cuanto: float) -> np.ndarray:
    """Utilería de taller fuera de foco detrás del personaje: un caño vertical con bridas y su codo, y un tablero con repisas."""
    h, w = fondo.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    capa = fondo.copy()

    def caja(x0, x1, y0, y1, valor):
        m = (xx >= x0 * w) & (xx < x1 * w) & (yy >= y0 * h) & (yy < y1 * h)
        capa[m] = capa[m] * (1 - cuanto) + np.array([0.90, 0.96, 1.05], np.float32) * valor * cuanto

    def cano(cx, ancho, y0, y1):
        u = (xx / w - cx) / (ancho / 2)
        m = (np.abs(u) < 1) & (yy >= y0 * h) & (yy < y1 * h)
        v = 0.03 + 0.17 * np.clip(1 - (u + 0.35) ** 2, 0, 1)              # cilindro iluminado desde la izquierda
        capa[m] = capa[m] * (1 - cuanto) + (v[m][:, None] * np.array([0.92, 0.97, 1.06], np.float32)) * cuanto

    caja(0.02, 0.24, 0.40, 0.78, 0.075)
    for y in (0.47, 0.58, 0.69):
        caja(0.0, 0.27, y, y + 0.012, 0.16)
    cano(0.80, 0.085, 0.08, 1.0)
    for y in (0.22, 0.52):
        cano(0.80, 0.115, y, y + 0.022)
    cano(0.93, 0.040, 0.30, 1.0)
    return ndi.gaussian_filter(capa, (w / 150, w / 150, 0)).astype(np.float32)


def revelar(crudo: Path, destino: Path, *, semilla: int = 3, fondo_ajuste: dict | None = None) -> Path:
    """Del render con transparencia a la foto final: fondo, halo de las luces, viñeta y grano."""
    a = np.asarray(Image.open(crudo).convert("RGBA"), np.float32) / 255.0
    fa = fondo_ajuste or {}
    fondo = fondo_de_estudio((a.shape[1], a.shape[0]), semilla) * float(fa.get("luz", 1.0))
    fondo = np.clip(fondo * np.array([1 + fa.get("calidez", 0.0), 1.0, 1 - fa.get("calidez", 0.0)], np.float32), 0, 1)
    if fa.get("objetos"):
        fondo = objetos_de_fondo(fondo, float(fa["objetos"]))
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
    e = {**ENCUADRE, "cx": 0.0, **ficha.get("encuadre_retrato", {})}
    vista = {"giro": e["giro"], "cx": e["cx"], "cy": float(c.y["ojo"]) - e["baja"], "k": e["k"] * escala, "size": [w, h],
             "elevacion": e["elevacion"], "focal": e["focal"], "salida": str(crudo)}
    render.renderizar(c, ficha, piezas, mech, [vista], muestras=muestras)
    revelar(crudo, destino, semilla=ficha["semilla"], fondo_ajuste=ficha.get("fondo"))
    crudo.unlink()
    return destino


def evaluar(ficha: dict, referencia, carpeta, *, muestras: int = 96, escala: float = 1.0) -> dict:
    carpeta = Path(carpeta)
    img = retrato(ficha, carpeta / "retrato.png", muestras=muestras, escala=escala)
    res = parecido(img, referencia)
    res["puntaje"] = res["partes"]["color_luz_detalle"]
    lado_a_lado(img, referencia, carpeta / "lado_a_lado.jpg", f"· parecido {res['parecido']} (color y detalle {res['puntaje']})")
    write_json(carpeta / "calidad.json", res)
    return res


__all__ = ["ENCUADRE", "TAMANO", "ZONAS", "ZONAS_FINAS", "comparar", "parecido", "evaluar", "lado_a_lado", "retrato", "revelar", "rasgos"]
