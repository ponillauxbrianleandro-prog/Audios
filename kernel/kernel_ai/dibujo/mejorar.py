"""Kernel se mejora solo un retrato: prueba cambios de la ficha (pelo, luz, color, fondo, expresión, cámara) y se queda SOLO con los que miden mejor.

No pide permiso ni toca código: cambia números de la ficha, cada cambio queda anotado con su cifra, y se puede cortar y seguir cuando se quiera."""
from __future__ import annotations

import colorsys
import copy
import time
from pathlib import Path

import numpy as np

from ..core.jsonio import read_json, write_json
from ..lengua import glosario
from . import calidad
from .luz import ESQUEMAS

# (nombre, dónde va en la ficha, mínimo, máximo, paso, valor si no está)
NUMEROS = (
    ("raya del pelo", "pelo.raya", -0.6, 0.7, 0.22, 0.28), ("pelo sobre la cara", "pelo.cubre", 0.0, 1.0, 0.25, 0.45), ("pelo tras la oreja", "pelo.oreja", 0.0, 1.0, 0.3, 0.5),
    ("despeinado", "pelo.despeinado", 0.0, 1.0, 0.3, 0.0), ("onda", "pelo.onda", 0.0, 1.0, 0.25, 0.5), ("volumen", "pelo.volumen", 0.6, 1.7, 0.2, 1.0),
    ("mechones", "pelo.mechones", 90, 240, 40, 150), ("cejas", "cejas", 0.15, 1.5, 0.25, 1.0), ("humedad", "humedad", 0.0, 1.0, 0.3, 0.0), ("manchas", "manchas", 0.0, 1.0, 0.3, 0.0),
    ("exposición", "luz_ajuste.exposicion", -1.5, 1.5, 0.3, 0.0), ("giro de la luz", "luz_ajuste.giro", -1.6, 1.6, 0.35, 0.0), ("altura de la luz", "luz_ajuste.altura", -0.8, 0.8, 0.25, 0.0),
    ("luz principal", "luz_ajuste.principal", 0.4, 2.0, 0.25, 1.0), ("relleno", "luz_ajuste.relleno", 0.0, 3.0, 0.5, 1.0), ("contraluz", "luz_ajuste.contorno", 0.0, 2.5, 0.5, 1.0),
    ("ambiente", "luz_ajuste.ambiente", 0.2, 3.0, 0.4, 1.0), ("fondo: luz", "fondo.luz", 0.2, 3.5, 0.45, 1.0), ("fondo: calidez", "fondo.calidez", -0.35, 0.35, 0.12, 0.0),
    ("ojo entrecerrado", "au.AU43", 0.0, 0.5, 0.12, 0.0), ("párpado abierto", "au.AU5", 0.0, 1.0, 0.25, 0.0), ("cejas adentro", "au.AU1", 0.0, 1.2, 0.3, 0.0),
    ("ceño", "au.AU4", 0.0, 1.2, 0.3, 0.0), ("comisuras bajas", "au.AU15", 0.0, 1.2, 0.3, 0.0), ("tamaño en cuadro", "encuadre_retrato.k", 120, 260, 6, 176.0),
    ("altura en cuadro", "encuadre_retrato.baja", -0.5, 1.6, 0.08, 0.4),
    ("raíz oscura hasta", "pelo.raiz_hasta", 0.0, 0.8, 0.15, 0.4), ("nacimiento claro", "pelo.nacimiento", 0.0, 1.0, 0.25, 0.0), ("mirada hacia arriba", "mirada_alta", -0.25, 0.45, 0.1, 0.0),
    ("pecas", "pecas", 0.0, 1.0, 0.3, 0.0), ("desgaste", "desgaste", 0.0, 1.0, 0.35, 0.0), ("fondo: objetos", "fondo.objetos", 0.0, 1.0, 0.35, 0.0),
    ("brillo de los ojos", "brillo_ojos", 0.0, 1.5, 0.35, 0.5),
)
COLORES = (("raíz del pelo", "pelo.raiz"), ("puntas del pelo", "pelo.puntas"), ("piel", "piel"), ("ojos", "ojos"), ("remera", "ropa.remera"), ("cejas", "cejas_color"))
ELECCIONES = (("esquema de luz", "luz", tuple(ESQUEMAS)), ("largo del pelo", "pelo.largo", ("corto", "hombros", "largo")))


def _leer(f: dict, ruta: str, defecto=None):
    for k in ruta.split("."):
        if not isinstance(f, dict) or k not in f:
            return defecto
        f = f[k]
    return f


def _poner(f: dict, ruta: str, valor) -> dict:
    g = copy.deepcopy(f)
    d = g
    *antes, ultimo = ruta.split(".")
    for k in antes:
        d = d.setdefault(k, {})
    d[ultimo] = valor
    return g


def _tono(color: str, valor: float = 1.0, saturacion: float = 1.0, matiz: float = 0.0) -> str:
    r, g, b = (int(color[i:i + 2], 16) / 255 for i in (1, 3, 5))
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    r, g, b = colorsys.hsv_to_rgb((h + matiz) % 1.0, min(1.0, s * saturacion), min(1.0, max(0.03, v * valor)))
    return "#{:02x}{:02x}{:02x}".format(round(r * 255), round(g * 255), round(b * 255))


def tecnicas() -> list:
    """Las técnicas de retrato del recetario que cambian algo: Kernel las prueba solo. Lo que se agregue al recetario entra acá sin tocar código."""
    return glosario.buscar(area="retrato", con_efecto=True)


def variaciones(f: dict, i: int) -> list:
    """Los cambios posibles del parámetro número `i` (da la vuelta sobre la lista) -> [(qué, ficha nueva)]."""
    i %= parametros()
    if i < len(NUMEROS):
        nombre, ruta, lo, hi, paso, defecto = NUMEROS[i]
        v = float(_leer(f, ruta, defecto))
        nuevos = [float(np.clip(v + d, lo, hi)) for d in (paso, -paso)]
        return [(f"{nombre} {v:.2f} → {n:.2f}", _poner(f, ruta, int(round(n)) if ruta == "pelo.mechones" else round(n, 3))) for n in nuevos if abs(n - v) > 1e-6]
    i -= len(NUMEROS)
    if i < len(COLORES):
        nombre, ruta = COLORES[i]
        c = _leer(f, ruta, _leer(f, "pelo.raiz") if ruta == "cejas_color" else None)
        if not c:
            return []
        cambios = (("más claro", {"valor": 1.18}), ("más oscuro", {"valor": 0.84}), ("más apagado", {"saturacion": 0.78}), ("más vivo", {"saturacion": 1.22}))
        return [(f"{nombre}: {que}", _poner(f, ruta, _tono(c, **kw))) for que, kw in cambios]
    i -= len(COLORES)
    if i >= len(ELECCIONES):
        d = tecnicas()[i - len(ELECCIONES)]
        g = f
        for ruta, valor in d["efecto"].items():
            g = _poner(g, ruta, valor)
        return [(f"técnica: {d['es']}", g)] if g != f else []
    nombre, ruta, opciones = ELECCIONES[i]
    v = _leer(f, ruta)
    return [(f"{nombre}: {o}", _poner(f, ruta, o)) for o in opciones if o != v]


def parametros() -> int:
    return len(NUMEROS) + len(COLORES) + len(ELECCIONES) + len(tecnicas())


def _medir(f: dict, referencia, carpeta: Path, muestras: int, escala: float) -> dict:
    img = calidad.retrato(f, carpeta / "prueba.png", muestras=muestras, escala=escala)
    return calidad.parecido(img, referencia)


def mejorar(ficha: dict, referencia, carpeta, *, minutos: float = 20.0, renders: int = 10_000, muestras: int = 10, escala: float = 0.5, avisar=None, seguir=None) -> dict:
    """Busca por coordenadas: recorre los parámetros y adopta cada cambio que sube el parecido más de 0,1 (lo que está por debajo es ruido del render).

    Se puede llamar de nuevo sobre la misma carpeta y sigue donde quedó."""
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    avisar, seguir = avisar or (lambda *_: None), seguir or (lambda: None)
    estado_ = carpeta / "mejora.json"
    if estado_.is_file():
        e = read_json(estado_)
    else:
        base = _medir(ficha, referencia, carpeta, muestras, escala)
        e = {"version": 1, "ficha": ficha, "parecido": base["parecido"], "inicial": base["parecido"], "turno": 0, "renders": 1, "cambios": []}
        write_json(estado_, e)
    fin = time.time() + 60 * minutos
    hechos, sin_mejora = 0, 0
    while time.time() < fin and hechos < renders and sin_mejora < 2 * parametros():
        seguir()
        pruebas = variaciones(e["ficha"], e["turno"])
        subio = False
        for que, candidata in pruebas:
            if time.time() >= fin or hechos >= renders:
                break
            m = _medir(candidata, referencia, carpeta, muestras, escala)
            hechos += 1
            if m["parecido"] > e["parecido"] + 0.1:
                e["cambios"].append({"que": que, "antes": e["parecido"], "despues": m["parecido"]})
                e.update(ficha=candidata, parecido=m["parecido"])
                avisar(f"{que}: parecido {m['parecido']} (subió)")
                subio = True
                break
        sin_mejora = 0 if subio else sin_mejora + 1
        if not subio:                                     # un parámetro que subió se vuelve a probar: puede dar para más
            e["turno"] += 1
        e["renders"] += len(pruebas) if not subio else 1
        write_json(estado_, e)
    (carpeta / "prueba.png").unlink(missing_ok=True)
    return e


__all__ = ["COLORES", "ELECCIONES", "NUMEROS", "mejorar", "parametros", "variaciones"]
