"""La hoja para la persona: por cada nivel, qué pudo mirar el alumno, qué dibujó desde un lienzo en blanco y dónde difiere. Arriba, el resultado.

Se arma DESPUÉS del examen, leyendo el registro de miradas; el alumno no la ve."""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from ..core.jsonio import read_json
from .cuaderno import NOMBRE_ETAPA

FONDO, TINTA, SUAVE, VERDE, ROJO, PANEL = (24, 24, 30), (236, 236, 240), (150, 150, 165), (80, 200, 120), (235, 90, 90), (40, 40, 50)
ANCHO_PANEL = 300


def letra(tam: int, negrita: bool = False):
    for p in (f"/usr/share/fonts/truetype/dejavu/DejaVuSans{'-Bold' if negrita else ''}.ttf",
              f"/usr/share/fonts/truetype/liberation/LiberationSans-{'Bold' if negrita else 'Regular'}.ttf",
              "DejaVuSans.ttf", "arial.ttf", "/System/Library/Fonts/Helvetica.ttc"):
        try:
            return ImageFont.truetype(p, tam)
        except OSError:
            continue
    return ImageFont.load_default()


def _abrir(p) -> np.ndarray:
    return np.asarray(Image.open(p).convert("RGB"))


def escalar(img: np.ndarray, ancho: int = ANCHO_PANEL) -> Image.Image:
    im = Image.fromarray(img)
    if im.width < ancho:
        k = max(1, ancho // im.width)
        return im.resize((im.width * k, im.height * k), Image.NEAREST)
    k = ancho / im.width
    return im.resize((ancho, max(1, round(im.height * k))), Image.LANCZOS)


def lo_mirado(ref: np.ndarray, registro: list, nivel: int) -> np.ndarray:
    """Lo que el alumno pudo ver en ese nivel, armado sobre negro."""
    h, w = ref.shape[:2]
    out = np.full((h, w, 3), 14, np.uint8)
    ventanas = [m for m in registro if m["tipo"] == "ventana"]
    for m in ventanas:
        x0, y0, x1, y1 = m["caja"]
        out[y0:y1, x0:x1] = ref[y0:y1, x0:x1]
    if any(m["tipo"] == "completa" for m in registro):
        out = ref.copy()
    if any(m["tipo"] == "vistazo" for m in registro):
        f = 48 / max(w, h)
        chico = Image.fromarray(ref).resize((max(1, round(w * f)), max(1, round(h * f))), Image.BOX)
        out = np.asarray(chico.resize((w, h), Image.BILINEAR)).copy()
    return out


def _panel_mirado(ref, entrada, anclas, alto: int) -> Image.Image:
    registro = entrada.get("registro", [])
    tipos = {m["tipo"] for m in registro}
    im = escalar(lo_mirado(ref, registro, entrada["nivel"]))
    d = ImageDraw.Draw(im)
    k = im.width / ref.shape[1]
    f = letra(11)
    for i, m in enumerate([m for m in registro if m["tipo"] == "ventana"]):
        x0, y0, x1, y1 = [v * k for v in m["caja"]]
        d.rectangle([x0, y0, x1 - 1, y1 - 1], outline=(255, 200, 60))
        d.text((x0 + 3, y0 + 2), str(i + 1), fill=(255, 200, 60), font=f)
    if "posiciones" in tipos:
        for nombre, (x, y) in (anclas or {}).items():
            d.ellipse([x * k - 2, y * k - 2, x * k + 2, y * k + 2], fill=(90, 220, 255))
    if not registro:
        d.text((10, im.height // 2 - 8), "a ciegas: nada", fill=SUAVE, font=letra(16, True))
    return im


def _panel_diferencia(ref, dibujo) -> Image.Image:
    mal = ~(ref == dibujo).all(-1)
    out = (ref.astype(np.float32) * 0.25).astype(np.uint8)
    out[mal] = (255, 0, 255)
    im = escalar(out)
    d = ImageDraw.Draw(im)
    txt = "0 píxeles distintos" if not mal.any() else f"{int(mal.sum())} píxeles distintos"
    d.rectangle([4, 4, 8 + len(txt) * 7.6, 24], fill=(0, 0, 0))
    d.text((8, 6), txt, fill=VERDE if not mal.any() else (255, 120, 255), font=letra(12, True))
    return im


def hoja(carpeta, salida=None, *, niveles_max: int = 40) -> Path:
    """Arma la hoja completa de una corrida. -> ruta del PNG."""
    carpeta = Path(carpeta)
    estado = read_json(carpeta / "estado.json")
    ref_p = next(iter(sorted((carpeta / "referencia").iterdir())))
    from . import juez
    crudo = _abrir(ref_p)
    ref = juez.limpiar_arte(crudo)[0]
    anclas = {}
    if (carpeta / "cuaderno.json").exists():
        anclas = read_json(carpeta / "cuaderno.json").get("anclas", {})
    filas = []
    for e in estado["historia"][-niveles_max:]:
        if "dibujo" not in e:
            continue
        dibujo = _abrir(carpeta / e["dibujo"])
        paneles = [_panel_mirado(ref, e, anclas, 0), escalar(dibujo), _panel_diferencia(ref, dibujo)]
        filas.append((e, paneles))
    etapas = [( NOMBRE_ETAPA.get(Path(p).stem.split("_", 1)[1], p), escalar(_abrir(carpeta / p), 220)) for p in estado.get("etapas", [])]
    ancho = 3 * ANCHO_PANEL + 4 * 16
    f_tit, f_sub, f_txt = letra(22, True), letra(14, True), letra(13)
    alto = 150
    por_fila = max(1, (ancho - 16) // (220 + 16))
    if etapas:
        alto += 40 + sum(max(im.height for _, im in etapas[i:i + por_fila]) + 26 for i in range(0, len(etapas), por_fila))
    for e, paneles in filas:
        alto += 56 + max(p.height for p in paneles) + 14
    lienzo = Image.new("RGB", (ancho, alto), FONDO)
    d = ImageDraw.Draw(lienzo)
    titulo = {"aprobado": "APROBADO: la imagen se rehízo sin verla", "trampa": "ANULADO: el alumno miró de más", "atascado": "NO SE ENTREGA: trabado",
              "rechazado": "NO SE ENTREGA", "en curso": "EN CURSO"}.get(estado["estado"], estado["estado"])
    d.text((16, 14), titulo, font=f_tit, fill=VERDE if estado["estado"] == "aprobado" else ROJO)
    y = 48
    cu = estado.get("cuaderno", {})
    renglones = [f"Imagen {estado['size'][0]}×{estado['size'][1]} · modo {estado['modo']} · vueltas: {estado['vuelta']}"]
    if cu:
        renglones.append(f"Cuaderno: {cu.get('instrucciones')} instrucciones de dibujo ({cu.get('bytes', 0) // 1024} KB, {cu.get('colores')} colores). Ningún píxel copiado.")
    if estado.get("sello"):
        renglones.append(f"Sello sin la referencia ({estado['sello']['modo']}): presente, borrada y basura → " + ("mismos bytes" if estado["sello"]["ok"] else "DISTINTO"))
    if estado.get("aprendido"):
        renglones.append("Aprendió: " + "; ".join(estado["aprendido"][:6]) + ("…" if len(estado["aprendido"]) > 6 else ""))
    if estado.get("motivo"):
        renglones.append("Motivo: " + estado["motivo"][:120])
    for r in renglones:
        d.text((16, y), r, font=f_txt, fill=SUAVE)
        y += 19
    y = max(y + 8, 150)
    if etapas:
        d.text((16, y), "Cómo se arma, etapa por etapa (desde un lienzo en blanco)", font=f_sub, fill=TINTA)
        y += 24
        for i in range(0, len(etapas), por_fila):
            x = 16
            alto_fila = max(im.height for _, im in etapas[i:i + por_fila])
            for nombre, im in etapas[i:i + por_fila]:
                lienzo.paste(im, (x, y + 18))
                d.text((x, y), nombre, font=f_txt, fill=SUAVE)
                x += 220 + 16
            y += alto_fila + 26
        y += 16
    for e, paneles in filas:
        estado_txt = "APROBADO" if e.get("verde") else "no pasa → reconoce errores y vuelve"
        d.text((16, y), f"Nivel {e['nivel']} · {e['nombre']}", font=f_sub, fill=TINTA)
        err = e.get("errores") or {}
        extra = f" · reconoció {err.get('cajas')} zonas, vuelve al nivel {err.get('origen')}" if err.get("pixeles") else ""
        d.text((16, y + 19), f"miradas: {e.get('miradas', 0)} · parentesco {e.get('parecido_pct')} % · {estado_txt}{extra}", font=f_txt,
               fill=VERDE if e.get("verde") else ROJO)
        for j, (tit, p) in enumerate(zip(("lo que pudo mirar", "lo que dibujó", "diferencia"), paneles)):
            x = 16 + j * (ANCHO_PANEL + 16)
            d.text((x, y + 38), tit, font=letra(11), fill=SUAVE)
            lienzo.paste(p, (x, y + 54))
        y += 56 + max(p.height for p in paneles) + 14
    salida = Path(salida) if salida else carpeta / "informe" / "hoja.png"
    salida.parent.mkdir(parents=True, exist_ok=True)
    lienzo.save(salida, optimize=True)
    return salida
