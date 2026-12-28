"""La hoja de un personaje: vueltas (frente, tres cuartos, perfil, espalda), proporciones en cabezas, paleta por parte y piezas, guardada como
perfiles separados de PERSONAJE (rasgos y proporciones) y PRENDA (ropa y equipo). Lo que la referencia no mostraba queda marcado como inferido."""
from __future__ import annotations

import re
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from ..core import paths, perfiles
from ..core.errors import UserError
from ..core.jsonio import read_json, write_json
from . import juez, posar
from .tresde import escena as E
from .tresde import raster as R

RASGOS = ("cara", "ojos", "boca", "pelo", "cuello", "mano", "piel", "brazo")
VUELTAS = (("frente", 0.0), ("tres cuartos (en parte inferido)", 45.0), ("perfil (inferido)", 90.0), ("espalda (inferida)", 180.0),
           ("otro perfil (inferido)", -90.0))
FONDO = (228, 226, 220)


def propias(esc) -> list:
    return [m for m in esc.mallas if "bi" in m.extra]


def proporciones(esc) -> dict:
    """En «cabezas» (la unidad de dibujo): se conservan sin importar tamaño ni cámara."""
    m = posar.marcas(esc)
    mallas = propias(esc)
    V = np.concatenate([x.V for x in mallas])
    alto = float(np.percentile(V[:, 1], 99.9) - np.percentile(V[:, 1], 0.1))
    cab = [x for x in mallas if x.nombre == "cabeza"]
    cabeza = float(np.ptp(cab[0].V[:, 1])) if cab else alto / 7.5

    def largo(*nombres) -> float:
        return float(sum(np.linalg.norm(m[a] - m[b]) for a, b in zip(nombres, nombres[1:])))

    return {"alto_en_cabezas": round(alto / cabeza, 2), "hombros_en_cabezas": round(largo("hombro_i", "hombro_d") / cabeza, 2),
            "caderas_en_cabezas": round(largo("cadera_i", "cadera_d") / cabeza, 2),
            "brazo_en_cabezas": round(largo("hombro_i", "codo_i", "muneca_i") / cabeza, 2),
            "pierna_en_cabezas": round(largo("cadera_i", "rodilla_i", "tobillo_i") / cabeza, 2)}


def colores_de_piezas(esc) -> list:
    """[{nombre, es, clase, color}] con el color mediano de cada pieza, visto desde donde miraba la referencia."""
    img, buf = R.dibujar(esc.mallas, esc.cam, ss=1, fondo=FONDO, buffers=True)
    out = []
    for i, m in enumerate(esc.mallas):
        if "bi" not in m.extra:
            continue
        px = img[buf["pieza"] == i]
        if len(px) >= 6:
            color = [int(v) for v in np.median(px, 0)]
            out.append({"nombre": m.nombre, "es": m.extra.get("es", m.nombre), "clase": m.extra.get("clase", "pieza"), "color": color, "pixeles": int(len(px))})
    return sorted(out, key=lambda p: -p["pixeles"])


def _fuente(estado: dict) -> list:
    sha = str(estado.get("firma_ref", ""))
    if not re.fullmatch(r"[0-9a-f]{64}", sha):
        return []
    return [{"sha256": sha, "nombre": "referencia", "origen": "usuario", "licencia": "propia", "entrenable": True}]


def hoja(corrida, *, nombre: str = "personaje", home=None, guardar_perfiles: bool = True, alto_vista: int = 520) -> dict:
    """Escribe corrida/hoja/hoja.png y hoja.json; devuelve el resumen (con las versiones de perfil guardadas)."""
    run = Path(corrida)
    if not (run / "3d" / "escena" / "escena.json").exists():
        raise UserError("la hoja sale del modelo 3D armado (kernel academia 3d)")
    esc = E.cargar(run / "3d" / "escena")
    estado = read_json(run / "estado.json") if (run / "estado.json").exists() else {}
    salida = run / "hoja"
    salida.mkdir(parents=True, exist_ok=True)

    mallas = propias(esc)
    ancho_vista = int(alto_vista * 0.55)
    vistas = []
    for rotulo, giro in VUELTAS:
        cam = posar.camara(esc, giro=giro, tam=(ancho_vista, alto_vista))
        vistas.append((rotulo, R.dibujar(mallas, cam, ss=3, fondo=FONDO)))

    prop = proporciones(esc)
    piezas = colores_de_piezas(esc)
    paleta: list = []                                            # un color por nombre, y otro si el mismo nombre tiene un color muy distinto
    for p in piezas:
        lab = juez.lab(np.uint8([[p["color"]]]))[0]
        if not any(es == p["es"] and float(juez.de2000(lab, otro)[0]) < 15 for es, _c, otro in paleta):
            paleta.append((p["es"], p["color"], lab))

    fuente = ImageFont.load_default(14)
    W = ancho_vista * len(vistas) + 8 * (len(vistas) + 1)
    H = alto_vista + 150
    lamina = Image.new("RGB", (W, H), FONDO)
    d = ImageDraw.Draw(lamina)
    for k, (rotulo, img) in enumerate(vistas):
        x = 8 + k * (ancho_vista + 8)
        lamina.paste(Image.fromarray(img), (x, 26))
        d.text((x + 4, 6), rotulo, fill=(30, 30, 34), font=fuente)
    y = alto_vista + 40
    x = 10
    for es, color, _lab in paleta[:14]:
        d.rectangle((x, y, x + 28, y + 28), fill=tuple(color), outline=(40, 40, 40))
        d.text((x, y + 32), es[:14], fill=(30, 30, 34), font=fuente)
        x += max(90, int(d.textlength(es[:14], font=fuente)) + 24)
    texto = " · ".join(f"{k.replace('_', ' ')}: {v}" for k, v in prop.items())
    d.text((10, y + 62), texto, fill=(30, 30, 34), font=fuente)
    d.text((10, y + 84), f"{nombre} — {time.strftime('%Y-%m-%d')} — lo que no estaba en la referencia es inferido", fill=(90, 90, 96), font=fuente)
    lamina.save(salida / "hoja.png")

    resumen = {"nombre": nombre, "proporciones": prop, "piezas": piezas, "imagen": str(salida / "hoja.png"), "perfiles": {}}
    if guardar_perfiles:
        pid = (re.sub(r"[^a-z0-9_-]+", "-", nombre.lower()).strip("-_") or "personaje")[:64]
        refs = _fuente(estado)
        dato = lambda v: {"valor": v, "evidencia": "observado", "fuente": refs[0]["sha256"]} if refs else {"valor": v, "evidencia": "inferido"}   # noqa: E731
        rasgos = [p for p in piezas if p["clase"] in RASGOS]
        ropa = [p for p in piezas if p["clase"] not in RASGOS]
        home = Path(home) if home else paths.home()
        for tipo, atributos in (("personaje", {"proporciones": dato(prop), "rasgos": dato(rasgos)}), ("prenda", {"piezas": dato(ropa)})):
            guardado = perfiles.guardar(home, perfiles.nuevo(tipo, pid, nombre, refs, atributos))
            resumen["perfiles"][tipo] = {"id": pid, "version": guardado["version"]}
    write_json(salida / "hoja.json", resumen)
    return resumen
