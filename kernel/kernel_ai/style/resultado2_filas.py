"""Resultado 2 por filas: las COMPUERTAS (medidas con código propio, no con el del generador), el sello «repetido sin la imagen» y la demostración con el soldado.

Compuertas del personaje nuevo `b` frente al original `a` (todas tienen su control negativo en `tests/test_armario_filas.py`):
  1. proporciones EN CELDAS: alto, ancho, filas de cabeza, de tronco, de piernas y ancho de hombros —los mismos que el medidor de A, contados acá a mano— iguales (0 celdas de diferencia);
  2. el cuerpo no se movió: cada celda de A que sigue está en su lugar y con su parte (salvo las que pasan a ser sombrero o pañuelo, que cuentan como cabeza);
  3. silueta nueva (IoU ≤ 0,85, sin y con alineación) y paleta nueva (≤ 0,35 por celdas y por colores) frente a A y frente a cada personaje que se pase en `otros`;
  4. una sola pieza (sin trozos flotantes) y ≥ 5 prendas con silueta propia (aportan celdas fuera de la silueta de A);
  5. «solo recoloreado» FALLA estas mismas compuertas (control negativo);
  6. estilo: la distancia de descriptores de pixel art entre A y b es menor que la de A a un control de otro estilo.
`sellar_filas` repite el vestido en otro proceso con solo el MODELO de A (sin la imagen presente / borrada / reemplazada por basura): misma firma las tres veces y 0 imágenes abiertas."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path

import numpy as np
from scipy import ndimage as ndi

from . import descriptores as D
from . import vestir as V

CABEZA = ("head", "casco", "cuello_tela")                     # lo que el medidor cuenta como cabeza
SALIENTE = ("mochila", "fusil")                               # equipo que sobresale: no cuenta como cuerpo
RELEVANTES = {"casco", "cuello_tela"}                         # partes nuevas que reemplazan a celdas de cabeza de A


def proporciones_en_celdas(seen) -> dict:
    """Seis enteros que definen las proporciones del cuerpo (sin la mochila ni el fusil), medidos desde las etiquetas de parte."""
    L = D._layer(seen)
    m = L.idx >= 0
    parts, names = np.asarray(seen.parts), list(seen.part_names)
    for n in SALIENTE:
        if n in names:
            m = m & (parts != names.index(n))
    ys, xs = np.nonzero(m)
    alto, ancho = int(ys.max() - ys.min() + 1), int(xs.max() - xs.min() + 1)

    def filas(nombres):
        sel = np.isin(parts, [names.index(n) for n in nombres if n in names]) & m
        r = np.nonzero(sel.any(1))[0]
        return int(r.max() - r.min() + 1) if len(r) else 0

    cab = filas(CABEZA)
    y_h = int(ys.min()) + cab + max(1, int(0.03 * alto))
    fila = np.nonzero(m[min(m.shape[0] - 1, y_h)])[0]
    return {"alto": alto, "ancho": ancho, "cabeza_filas": cab, "torso_filas": filas(("torso",)), "piernas_filas": max(filas(("leg_l",)), filas(("leg_r",))),
            "hombros_ancho": int(fila.max() - fila.min() + 1) if len(fila) else 0}


def _iou(m1, m2) -> float:
    return float((m1 & m2).sum() / max(1, (m1 | m2).sum()))


def _control_de_otro_estilo(b):
    """Control negativo de estilo: el mismo personaje con la paleta girada 150° de tono, con el triple de croma y 1,6 veces la luz (otro dibujo con las mismas formas)."""
    import copy
    out = copy.deepcopy(b)
    lab = D._hex_lab(out.palette)
    ang = np.radians(150.0)
    a2 = lab[:, 1] * np.cos(ang) - lab[:, 2] * np.sin(ang)
    b2 = lab[:, 1] * np.sin(ang) + lab[:, 2] * np.cos(ang)
    lab2 = np.stack([np.clip(lab[:, 0] * 1.6, 3, 97), a2 * 3.0, b2 * 3.0], 1)
    out.palette = V._to_hex(lab2.astype(np.float32))
    return out


def compuertas(a, b, info: dict, *, otros: list | None = None, control_estilo=None, min_prendas: int = 5, min_celdas_propias: int = 8) -> dict:
    """Todas las compuertas del Resultado 2 por filas. `otros`: otros personajes frente a los que `b` también tiene que ser nuevo (el otro original, el R2 anterior)."""
    La, Lb = D._layer(a), D._layer(b)
    ma, mb = La.idx >= 0, Lb.idx >= 0
    pa, pb = proporciones_en_celdas(a), proporciones_en_celdas(b)
    dif = {k: abs(pa[k] - pb[k]) for k in pa}
    g = {"proporciones_en_celdas": {"a": pa, "b": pb, "diferencia_en_celdas": dif, "ok": all(v == 0 for v in dif.values())}}
    ph = V.proporciones(a, b)
    g["proporciones_medidor_de_A"] = {"maxima": float(ph["maxima"]), "ok": bool(ph["ok"])}
    # el cuerpo no se movió
    pa_, pb_ = np.asarray(a.parts), np.asarray(b.parts)
    na, nb = list(a.part_names), list(b.part_names)
    ambas = ma & mb
    ok_parte = np.zeros(ma.shape, bool)
    for i, nom in enumerate(na):
        ok_parte |= (pa_ == i) & (pb_ == nb.index(nom) if nom in nb else False)
    nuevas = [nb.index(n) for n in RELEVANTES if n in nb]
    ok_parte |= (pa_ == na.index("head")) & np.isin(pb_, nuevas)
    cambiadas = ambas & ~ok_parte
    g["cuerpo_intacto"] = {"celdas_de_A": int(ma.sum()), "conservadas": int(ambas.sum()), "quitadas": int((ma & ~mb).sum()), "agregadas": int((mb & ~ma).sum()), "celdas_con_otra_parte": int(cambiadas.sum()),
                           "ok": bool(cambiadas.sum() == 0)}
    # novedad (silueta + paleta + partes) frente a A y a los demás
    ref = [a] + list(otros or [])
    nov = V.novedad(b, ref)
    g["novedad"] = {"iou_con_cada_uno": [float(x) for x in nov["iou_con_cada_original"]], "iou_max_permitido": nov["iou_max_permitido"], "paleta_maxima": float(nov["paleta"]["maxima"]),
                    "paleta_por_celdas": [float(x) for x in nov["paleta"]["por_original"]], "paleta_por_colores": [float(x) for x in nov["paleta"]["por_colores"]], "jaccard_partes": [float(x) for x in nov["jaccard_partes"]],
                    "ok": bool(nov["ok"])}
    lbl, n = ndi.label(mb, structure=np.ones((3, 3), bool))
    g["una_pieza"] = {"componentes": int(n), "ok": bool(n == 1)}
    propias = {k: int((v & ~ma).sum()) for k, v in info["mascaras_de_prendas"].items() if (v & ~ma).sum() >= min_celdas_propias}
    g["prendas_con_silueta_propia"] = {"prendas": propias, "cantidad": len(propias), "minimo": min_prendas, "celdas_minimas_por_prenda": min_celdas_propias, "ok": bool(len(propias) >= min_prendas)}
    rec = V.novedad(V.solo_recoloreado(a), ref)
    g["control_solo_recoloreado"] = {"novedad_ok": bool(rec["ok"]), "iou": float(max(rec["iou_con_cada_original"])), "ok": bool(not rec["ok"])}          # tiene que FALLAR
    da, db = D.pixel(a), D.pixel(b)
    ctrl = D.pixel(control_estilo) if control_estilo is not None else D.pixel(_control_de_otro_estilo(b))
    d_b, d_c = D.distancia(da, db), D.distancia(da, ctrl)
    g["estilo"] = {"distancia_a_b": float(d_b), "distancia_a_control": float(d_c), "control": "otro personaje de otro estilo" if control_estilo is not None else "el mismo personaje con la paleta girada y recargada",
                   "descriptores": {k: {"a": float(da[k]), "b": float(db[k])} for k in D.PIXEL_KEYS if k in da}, "ok": bool(d_b < d_c)}
    g["ok"] = bool(all(v["ok"] for k, v in g.items() if isinstance(v, dict) and "ok" in v and k != "proporciones_medidor_de_A") and g["proporciones_medidor_de_A"]["ok"])
    return g


# ------------------------------------------------------------------------------------------------------------------ sello «repetido sin la imagen»
_SELLO = r"""
import sys, json, os
sys.path.insert(0, sys.argv[1])
from kernel_ai.style import vestir, __MOD__          # todo lo que se importa se importa ANTES de armar el gancho
_abiertos = []
_IMG = (".jpg", ".jpeg", ".png", ".bmp", ".gif", ".webp", ".tif", ".tiff")
def _h(ev, args):
    if ev == "open" and isinstance(args[0], (str, bytes)):
        _abiertos.append(os.fsdecode(args[0]))
sys.addaudithook(_h)
d = json.loads(sys.stdin.read())
b, _ = __MOD__.__FUN__(vestir.seen_de_dict(d))
print(json.dumps({"firma": vestir.firma(b), "abiertos": [p for p in _abiertos if p.lower().endswith(_IMG) or "ref" in os.path.basename(p).lower()]}))
"""


def _sellar_filas_en_proceso(a, ref_path, trabajo, *, fuente_extra, modulo, funcion, escanear) -> dict:
    """Lo mismo que `sellar_filas`, EN ESTE PROCESO: donde no se puede lanzar otro Python (Android: `sys.executable` es `app_process`; ejecutable congelado: es la propia aplicación) — ver `aislado.py`. El árbol de sintaxis se
    revisa sobre el código vivo (más `fuente_extra`), el vestido se repite con calentamiento previo y el gancho de auditoría de este hilo anota los archivos de imagen que se abren. Garantía más débil que un proceso aparte; el informe lo dice (`modo`)."""
    import importlib

    from .. import aislado
    from ..character.mannequin import guard
    trabajo, ref_path = Path(trabajo).resolve(), Path(ref_path).resolve()
    carpeta = Path(__file__).resolve().parent
    mod = importlib.import_module(f"{__package__}.{modulo}")
    hallazgos = []
    for nombre in dict.fromkeys((modulo + ".py",) + tuple(escanear)):                           # el módulo sellado (con lo que se le agregó) y los que importa
        texto = (carpeta / nombre).read_text(encoding="utf-8") + ("\n" + fuente_extra if fuente_extra and nombre == modulo + ".py" else "")
        hallazgos += guard.scan_source(texto, nombre)
    entrada = json.dumps(V.seen_a_dict(a))
    vestir = aislado.espacio_con_fuente_extra(mod, fuente_extra)[funcion]

    def correr() -> str:
        b, _ = vestir(V.seen_de_dict(json.loads(entrada)))
        return V.firma(b)

    res, abiertos = aislado.repetir_sin_la_imagen(ref_path, trabajo, correr)
    igual = len(set(res.values())) == 1 and not any(v.startswith("error") for v in res.values())
    return {"firmas": res, "igual_en_las_tres": bool(igual), "archivos_de_imagen_abiertos": abiertos, "hallazgos_ast": hallazgos, "ok": bool(igual and not abiertos and not hallazgos), "modo": aislado.modo()}


def sellar_filas(a, ref_path, trabajo, *, fuente_extra: str | None = None, modulo: str = "armario_filas", funcion: str = "vestir_filas", escanear=("armario_filas.py", "cuerpo_filas.py")) -> dict:
    """Repite el vestido en otro proceso con SOLO el modelo de A (JSON por la entrada estándar): con la imagen de A presente, borrada y reemplazada por basura. Exige la misma firma las tres veces,
    0 archivos de imagen abiertos y que el código del vestidor no importe ni llame nada que lea imágenes (revisión del árbol de sintaxis de los archivos de `escanear`). `fuente_extra`: texto que se agrega al
    módulo `modulo` en la copia, para el CONTROL NEGATIVO (un vestidor tramposo que abre la imagen tiene que ser marcado). `modulo`/`funcion`: el vestidor que se sella (por defecto el armario por filas;
    `armario_armadura.vestir_armadura` para la armadura de la vaquera)."""
    import re

    from .. import aislado
    from ..character.mannequin import guard
    if not (re.fullmatch(r"[a-z_][a-z0-9_]*", modulo) and re.fullmatch(r"[a-z_][a-z0-9_]*", funcion)):
        raise ValueError("módulo o función con nombre inválido")
    if not aislado.hay_python_aparte():
        return _sellar_filas_en_proceso(a, ref_path, trabajo, fuente_extra=fuente_extra, modulo=modulo, funcion=funcion, escanear=escanear)
    trabajo, ref_path = Path(trabajo).resolve(), Path(ref_path).resolve()                      # absolutas: el subproceso corre en otra carpeta
    trabajo.mkdir(parents=True, exist_ok=True)
    pkg = trabajo / "pkg"
    if pkg.exists():
        shutil.rmtree(pkg)
    src_pkg = Path(__file__).resolve().parents[1]
    shutil.copytree(src_pkg, pkg / "kernel_ai", ignore=shutil.ignore_patterns("__pycache__", "ui", "android", "*.png", "*.gz"))
    destino = pkg / f"kernel_ai/style/{modulo}.py"
    if fuente_extra:
        destino.write_text(destino.read_text(encoding="utf-8") + "\n" + fuente_extra, encoding="utf-8")
    hallazgos = []
    for nombre in dict.fromkeys((modulo + ".py",) + tuple(escanear)):                           # el módulo sellado (con lo que se le agregó) y los que importa
        hallazgos += guard.scan_source((pkg / "kernel_ai/style" / nombre).read_text(encoding="utf-8"), nombre)
    entrada = json.dumps(V.seen_a_dict(a))
    copia = trabajo / ("ref_" + Path(ref_path).name)
    res, abiertos = {}, []
    for modo in ("presente", "borrada", "basura"):
        if modo == "borrada":
            copia.unlink(missing_ok=True)
        elif modo == "basura":
            copia.write_bytes(b"\x00garbage" * 64)
        else:
            shutil.copy(ref_path, copia)
        r = subprocess.run([sys.executable, "-I", "-c", _SELLO.replace("__MOD__", modulo).replace("__FUN__", funcion), str(pkg), "-"], input=entrada, capture_output=True, text=True, cwd=str(trabajo), timeout=600)
        if r.returncode != 0:
            res[modo] = "error: " + r.stderr[-300:]
            continue
        o = json.loads(r.stdout.strip().splitlines()[-1])
        res[modo] = o["firma"]
        abiertos += o["abiertos"]
    copia.unlink(missing_ok=True)
    igual = len(set(res.values())) == 1 and not any(v.startswith("error") for v in res.values())
    return {"firmas": res, "igual_en_las_tres": bool(igual), "archivos_de_imagen_abiertos": abiertos, "hallazgos_ast": hallazgos, "ok": bool(igual and not abiertos and not hallazgos), "modo": aislado.modo()}


def controles_del_sello(a, ref_path, trabajo, *, modulo: str = "armario_filas", funcion: str = "vestir_filas", escanear=("armario_filas.py", "cuerpo_filas.py")) -> dict:
    """CONTROLES NEGATIVOS del sello: un vestidor que abre un archivo (lo ve el árbol de sintaxis) y otro que lee la imagen de referencia en tiempo de ejecución (lo ve el gancho de auditoría). Los dos TIENEN que ser marcados."""
    abre = "\n\ndef _tramposo():\n    return open('ref_x.jpg', 'rb').read()\n"
    copia = Path(trabajo).resolve() / "hook" / ("ref_" + Path(ref_path).name)                      # donde el sello deja la copia de la imagen (ruta absoluta: en este proceso la carpeta de trabajo es otra)
    lee = ("\n\n_o = " + funcion + "\ndef " + funcion + "(a, **kw):\n    import numpy as _n\n    try:\n        _n.loadtxt(" + repr(str(copia)) + ", max_rows=1)\n    except Exception:\n        pass\n"
           "    return _o(a, **kw)\n")
    otro = dict(modulo=modulo, funcion=funcion, escanear=escanear)
    r1 = sellar_filas(a, ref_path, Path(trabajo).resolve() / "ast", fuente_extra=abre, **otro)
    r2 = sellar_filas(a, ref_path, Path(trabajo).resolve() / "hook", fuente_extra=lee, **otro)
    return {"abre_un_archivo": {"marcado_por_el_arbol": bool(r1["hallazgos_ast"]), "ok_del_sello": r1["ok"]}, "lee_la_imagen_al_ejecutar": {"imagenes_abiertas": r2["archivos_de_imagen_abiertos"], "ok_del_sello": r2["ok"]},
            "ok": bool(r1["hallazgos_ast"] and not r1["ok"] and r2["archivos_de_imagen_abiertos"] and not r2["ok"])}


# ------------------------------------------------------------------------------------------------------------------ PRODUCTO: «personaje nuevo» de la app
REQUERIDAS = ("head", "torso", "arm_l", "arm_r", "leg_l", "leg_r")


def no_se_puede_vestir(a) -> str | None:
    """Por qué el armario por filas NO puede vestir a este personaje (en palabras, para la interfaz), o None si se puede: necesita las partes del cuerpo (cabeza, torso, brazos y piernas) con celdas y un alto que se pueda medir."""
    names = list(a.part_names)
    falta = [n for n in REQUERIDAS if n not in names]
    if falta:
        return "al personaje le faltan partes del cuerpo (" + ", ".join(falta) + "): el armario por filas las necesita para medir hombros, cintura y piernas"
    m = D._layer(a).idx >= 0
    parts = np.asarray(a.parts)
    chicas = [n for n in REQUERIDAS if int(((parts == names.index(n)) & m).sum()) < 6]
    if chicas:
        return "casi no se ven estas partes del cuerpo: " + ", ".join(chicas)
    filas = np.nonzero(m.any(1))[0]
    if len(filas) == 0 or int(filas.max() - filas.min() + 1) < 30:
        return "el personaje es demasiado chico (menos de 30 filas): no alcanzan las celdas para vestirlo con sombrero, abrigo y botas"
    return None


def _comparacion(a, b, destino, alto_px: int = 720) -> None:
    """Original | personaje nuevo, recortados a lo que se dibuja y ampliados (vecino más cercano: 1 celda = k píxeles)."""
    from PIL import Image
    ia, ib = V.render(a), V.render(b)
    ys, xs = np.nonzero(D._layer(a).idx >= 0)
    ys2, xs2 = np.nonzero(D._layer(b).idx >= 0)
    y0, y1 = max(0, min(ys.min(), ys2.min()) - 6), min(ia.shape[0], max(ys.max(), ys2.max()) + 8)
    x0, x1 = max(0, min(xs.min(), xs2.min()) - 6), min(ia.shape[1], max(xs.max(), xs2.max()) + 8)
    k = int(max(2, min(8, alto_px // max(1, y1 - y0))))
    rec = lambda im: np.kron(im[y0:y1, x0:x1], np.ones((k, k, 1), np.uint8))          # noqa: E731
    sep = np.full((rec(ia).shape[0], 4, 3), 40, np.uint8)
    Image.fromarray(np.concatenate([rec(ia), sep, rec(ib)], 1)).save(destino)


def _escribir(salida, doc: dict) -> dict:
    (salida / "nuevo_medidas.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    return doc


def vestir_imagen_filas(ref, salida, trabajo, *, a=None, ruta: str | None = None, armario: str = "filas") -> dict:
    """PRODUCTO (el modo «nuevo» de la app): re-viste a UN personaje pixel con el armario por filas (`armario="filas"`: el explorador, para cuerpos que el armario de la vaquera no calza) o con la armadura de
    la caballera (`armario="armadura"`: la receta dibujada sobre el cuerpo de la vaquera), mide las compuertas del Resultado 2 con código propio y sella el vestido («repetido sin la imagen»). Mismo contrato
    que `resultado2.vestir_imagen`: devuelve y escribe en `salida` `nuevo_medidas.json` ({hecho, ok, motivo, …}) y `nuevo_comparacion.png`.
    Si no se puede (faltan partes, es muy chico, el vestidor falla, la armadura no calza con el cuerpo) devuelve `hecho: False` con el motivo EN PALABRAS en vez de romper; si se pudo pero una compuerta no
    se cumple, `hecho: True, ok: False` y la lista."""
    from PIL import Image

    from ..character.replica import seer
    from . import armario_filas as AF
    if armario not in ("filas", "armadura"):
        raise ValueError(f"armario desconocido: {armario!r} (filas o armadura)")
    nombre = "armadura (caballera)" if armario == "armadura" else "por filas (explorador)"
    salida = Path(salida)
    salida.mkdir(parents=True, exist_ok=True)
    if a is None:
        with Image.open(ref) as im:
            a = seer.see(np.asarray(im.convert("RGB")))
    antes = (ruta + ": ") if ruta else ""
    motivo = no_se_puede_vestir(a)
    if motivo:
        return _escribir(salida, {"hecho": False, "motivo": antes + motivo, "armario": nombre, "ruta": ruta})
    try:
        if armario == "armadura":
            from . import armario_armadura as AA
            b, info = AA.vestir_armadura(a)
        else:
            b, info = AF.vestir_filas(a)
        g = compuertas(a, b, info)
    except Exception as e:                                                       # el vestidor no pudo con ESTE cuerpo: se dice cuál fue el error, no se esconde
        return _escribir(salida, {"hecho": False, "motivo": antes + f"el armario {nombre} no pudo vestir a este personaje ({type(e).__name__}: {str(e)[:200]})", "armario": nombre, "ruta": ruta})
    try:
        sello = sellar_filas(a, ref, trabajo, **(SELLO_ARMADURA if armario == "armadura" else {}))
    except OSError as e:                                                         # sin intérprete para el subproceso (p. ej. en un entorno embebido): la compuerta del sello NO se da por cumplida
        sello = {"ok": False, "igual_en_las_tres": False, "motivo": f"no se pudo correr el sello en este entorno ({type(e).__name__}: {str(e)[:120]})"}
    _comparacion(a, b, salida / "nuevo_comparacion.png")
    falla = [k for k, v in g.items() if isinstance(v, dict) and v.get("ok") is False] + ([] if sello.get("ok") else ["sello_sin_la_imagen"])
    doc = {"hecho": True, "ok": bool(g["ok"] and sello.get("ok")), "motivo": None if not falla else "no cumple: " + ", ".join(falla), "armario": nombre, "ruta": ruta,
           "proporciones_en_celdas": g["proporciones_en_celdas"], "cuerpo_intacto": g["cuerpo_intacto"], "novedad": g["novedad"], "compuertas": g, "sello_sin_la_imagen": sello,
           "reglas_de_estilo_medidas_de_A": info["reglas"], "inferido": info["inferido"], "bitmaps": 0}
    return _escribir(salida, doc)


def vestir_con_armadura(ref, salida, trabajo, a) -> tuple:
    """PRODUCTO: lo primero que prueba el modo «nuevo» de la app. La armadura de la caballera se dibujó sobre el cuerpo de la vaquera; si ESTE cuerpo calza con las anclas que se miden en su modelo y el vestido
    cumple las compuertas y el sello, ese es el resultado. -> (resultado, intento): `resultado` es None si no se pudo (el cuerpo no calza, el vestidor falló o una compuerta no se cumplió) y `intento` dice
    cuál fue el caso y por qué (se guarda en el informe: no se esconde un primer intento fallido)."""
    from . import armario_armadura as AA
    try:
        AA.anclas(a)
    except AA.NoSeVeste as e:
        return None, {"probada": False, "motivo": str(e)}
    except Exception as e:                                                       # un cuerpo raro que ni se alcanza a medir: tampoco calza
        return None, {"probada": False, "motivo": f"no se pudieron medir las anclas ({type(e).__name__}: {str(e)[:160]})"}
    r = vestir_imagen_filas(ref, salida, trabajo, a=a, ruta="armadura de la caballera (el cuerpo calza con las anclas medidas)", armario="armadura")
    if r.get("hecho") and r.get("ok"):
        return r, {"probada": True, "ok": True}
    return None, {"probada": True, "ok": False, "hecho": bool(r.get("hecho")), "motivo": r.get("motivo")}


def resumen_de_lo_nuevo(r: dict) -> str:
    """Una línea con lo medido del personaje nuevo, sea cual sea el camino que lo hizo: el armario de la vaquera del chat «Réplica» (`proporciones`/`novedad` con sus claves) o los de este módulo (la armadura y
    el explorador: `proporciones_en_celdas`/`novedad` con las suyas). La usa la línea de comandos."""
    p, n = r.get("proporciones") or {}, r.get("novedad") or {}
    if "maxima" in p:
        prop = f"±{float(p['maxima']) * 100:.1f} %"
    else:
        dif = (r.get("proporciones_en_celdas") or {}).get("diferencia_en_celdas") or {}
        prop = f"{max((abs(v) for v in dif.values()), default=0)} celdas de diferencia"
    ious = n.get("iou_con_cada_original") or n.get("iou_con_cada_uno") or []
    iou = f"{max(ious):.3f}" if ious else "?"
    sello = "✓" if (r.get("sello_sin_la_imagen") or {}).get("ok") else "✗"
    cumple = "✓" if r.get("ok") else f"✗ ({r.get('motivo')})"
    return f"Personaje nuevo ({r.get('armario') or 'armario de la vaquera'}): proporciones {prop} · IoU con el original {iou} · sello sin la imagen {sello} · compuertas {cumple}"


# ------------------------------------------------------------------------------------------------------------------ 3D: cuerpo (el de A) → ropa (las prendas del armario) → pincel
POSES_3D = {"reposo": {}, "paso": {"thigh_L": 20, "shin_L": -15, "thigh_R": -20, "upperarm_L": 25, "forearm_L": 15}, "inclinado": {"torso": 12, "head": -8}}


def solido_filas(a, b, info: dict, salida=None, *, zoom: int = 4, n_barrido: int = 30) -> dict:
    """El personaje nuevo en 3D por capas (`solid/capas.py`): el cuerpo es el de A, cada prenda del armario tiene su propia silueta y su cáscara sobre el cuerpo, la textura es lo que se pintó. Mide:
    el frente 3D contra la grilla 2D (IoU), los choques entre cuerpo y ropa en reposo y en poses (antes y después del empuje de la tela), un barrido de poses al azar, texturas vacías y, de CONTROL NEGATIVO,
    la misma medida con el abrigo hundido 6 px (tiene que dar choques de sobra). Con `salida`, escribe la hoja de vistas (frente, ¾, costado, espalda, dos poses) y el JSON."""
    from ..character import mesh3d
    from ..character.solid import capas
    from . import armario_filas as AF
    b3, prendas = AF.para_3d(a, b, info)
    m, ex = capas.construir(b3, prendas=prendas)
    L = D._layer(b3)
    mb = L.idx >= 0
    H, W = mb.shape
    ma = D._layer(a).idx >= 0
    T0 = capas.matrices(m, capas.pose_relativa(m, {}), ex)
    rgb0, al0 = mesh3d.render(m, T0, size=(W, H), offset=(0, 0), yaw=0.0, mode="3d2d", supersample=2)
    iou = float(((al0 > .5) & mb).sum() / max(1, ((al0 > .5) | mb).sum()))
    res, marcos = {}, []
    bg = np.array([70, 72, 92], np.uint8)

    def foto(T, yaw):
        r, al = mesh3d.render(m, T, size=(W * zoom, H * zoom), offset=(0, 0), yaw=yaw, mode="3d2d", supersample=2, zoom=float(zoom))
        return (r * 255 * al[..., None] + bg * (1 - al[..., None])).astype(np.uint8)

    if salida is not None:
        for yaw in (0.0, 35.0, 90.0, 180.0):
            marcos.append(foto(T0, yaw))
    for nom, d in POSES_3D.items():
        T = capas.matrices(m, capas.pose_relativa(m, d), ex)
        T2, inf = capas.resolver(m, T, ex)
        antes, despues = capas.penetraciones(m, T, ex), capas.penetraciones(m, T2, ex)
        res[nom] = {"atraviesa": antes["atraviesa"], "invade_antes": antes["invade"], "restante_tras_empuje": despues["total"], "sin_resolver": inf["sin_resolver"]}
        if salida is not None and nom != "reposo":
            marcos.append(foto(T2, 25.0))
    # control negativo: el abrigo hundido 6 px hacia atrás atraviesa al cuerpo que cubre
    pieza = next(p for p in m.parts if p.name.startswith("abrigo@torso"))
    a_ok, _ = capas._choques(m, pieza, pieza.name, T0, ex, 1.0)
    a_mal, _ = capas._choques(m, pieza, pieza.name, T0, ex, 1.0, extra=(0, 0, -6.0))
    rep = capas.informe(m, ex)
    barrido = capas.barrido_de_poses(m, ex, n_barrido)
    origen = capas.origen_de_texturas(m, ex)
    prendas_3d = sorted({v["prenda"] for v in ex["piezas"].values() if v.get("tipo") == "ropa"})
    cuerpo_a = int(ma.sum())
    doc = {"prendas_3d": prendas_3d, "piezas": {k: {kk: vv for kk, vv in v.items() if kk != "cubre"} for k, v in ex["piezas"].items()}, "iou_frente_vs_2d": iou,
           "cuerpo_celdas": ex["cuerpo_celdas"], "celdas_del_cuerpo_de_A": cuerpo_a, "inferidas_bajo_ropa": ex["inferidas_bajo_ropa"], "choques": res,
           "control_abrigo_hundido_6px": {"atraviesa_en_su_lugar": a_ok, "atraviesa_hundido": a_mal, "ok": bool(a_ok == 0 and a_mal > 50)},
           "texturas_incompletas": capas.texturas_incompletas(rep), "barrido_de_poses": {k: v for k, v in barrido.items() if k != "malas"},
           "origen_de_texturas": {k: v for k, v in origen.items() if k != "piezas"}}
    doc["ok"] = bool(len(prendas_3d) >= 5 and iou >= 0.97 and res["reposo"]["atraviesa"] == 0 and res["reposo"]["restante_tras_empuje"] == 0 and doc["control_abrigo_hundido_6px"]["ok"]
                     and not doc["texturas_incompletas"])
    if salida is not None:
        salida = Path(salida)
        salida.mkdir(parents=True, exist_ok=True)
        from PIL import Image
        Image.fromarray(np.concatenate(marcos, 1)).save(salida / "soldado_nuevo_3d_vistas.png")
        (salida / "soldado_nuevo_3d_medidas.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    return doc


# ------------------------------------------------------------------------------------------------------------------ demostración (esta parte SÍ abre las imágenes de referencia; el vestido, no)
GRUPOS = {"sombrero": ("copa", "cinta_de_sombrero", "ala"), "cara y pelo": ("cara", "pelo"), "pañuelo": ("panuelo",), "abrigo": ("tronco", "manga_de_atras", "manga_del_frente", "faldon", "solapa", "camisa"),
          "cinturón y bandolera": ("cinturon", "hebilla", "bandolera"), "guante y funda": ("guante", "culata_de_pistola", "funda"), "pantalón": ("pantalon",), "botas": ("botas", "puno_de_bota"),
          "carabina": ("cañon", "tubo", "guardamano", "recamara", "culata", "mano_del_arma", "martillo_y_palanca"), "mochila y manta": ("mochila", "manta", "cantimplora")}
COLORES_GRUPO = [(230, 80, 80), (240, 170, 70), (240, 230, 90), (110, 200, 100), (70, 200, 200), (80, 130, 230), (150, 100, 230), (230, 100, 200), (200, 200, 200), (160, 120, 80)]


def demo(refs_dir, salida, *, nombre_a: str = "img3_pixel_soldado_logo.jpg", otros_imgs=("img1_pixel_vaquera.jpg",), previo=None) -> dict:
    """Genera el Resultado 2 por filas del personaje `nombre_a`, mide las compuertas, sella y escribe la evidencia (PNG ×8, mapa de prendas, JSON) en `salida`."""
    from PIL import Image, ImageDraw

    from ..character.replica import seer
    from . import armario_filas as AF
    refs, salida = Path(refs_dir), Path(salida)
    salida.mkdir(parents=True, exist_ok=True)
    a = seer.see(np.asarray(Image.open(refs / nombre_a).convert("RGB")))
    otros = [seer.see(np.asarray(Image.open(refs / n).convert("RGB"))) for n in otros_imgs]
    b, info = AF.vestir_filas(a)
    g = compuertas(a, b, info, otros=otros + ([previo] if previo is not None else []), control_estilo=otros[0] if otros else None)
    sello = sellar_filas(a, refs / nombre_a, salida / "_sello")
    ctl = controles_del_sello(a, refs / nombre_a, salida / "_sello")
    shutil.rmtree(salida / "_sello", ignore_errors=True)
    base = Path(nombre_a).stem.split("_")[2] if "_" in nombre_a else Path(nombre_a).stem
    img_a, img_b = V.render(a), V.render(b)
    H, W = max(img_a.shape[0], img_b.shape[0]), img_a.shape[1] + img_b.shape[1] + 4
    lienzo = np.full((H, W, 3), 40, np.uint8)
    lienzo[:img_a.shape[0], :img_a.shape[1]] = img_a
    lienzo[:img_b.shape[0], img_a.shape[1] + 4:] = img_b
    Image.fromarray(np.kron(lienzo, np.ones((8, 8, 1), np.uint8))).save(salida / f"{base}_armario_por_filas.png")
    Image.fromarray(img_b).save(salida / f"{base}_nuevo_1x.png")                                     # el personaje nuevo, celda por celda (1 píxel = 1 celda)
    # mapa de prendas: cada grupo con un color (sobre la imagen atenuada), con leyenda
    mapa = (img_b.astype(np.float32) * 0.35).astype(np.uint8)
    masks = info["mascaras_de_prendas"]
    for (gr, nombres), col in zip(GRUPOS.items(), COLORES_GRUPO):
        for nm in nombres:
            if nm in masks:
                mapa[masks[nm]] = col
    big = np.kron(mapa, np.ones((8, 8, 1), np.uint8))
    leyenda = Image.new("RGB", (330, big.shape[0]), (24, 24, 24))
    dr = ImageDraw.Draw(leyenda)
    for i, ((gr, nombres), col) in enumerate(zip(GRUPOS.items(), COLORES_GRUPO)):
        n_cel = sum(int(masks[n].sum()) for n in nombres if n in masks)
        dr.rectangle([10, 12 + i * 26, 28, 28 + i * 26], fill=col)
        sin_tildes = "".join(ch for ch in unicodedata.normalize("NFKD", gr) if not unicodedata.combining(ch))          # la tipografía por defecto de PIL no trae tildes ni ñ
        dr.text((38, 14 + i * 26), f"{sin_tildes}: {n_cel} celdas", fill=(230, 230, 230))
    hoja = Image.new("RGB", (big.shape[1] + 330, big.shape[0]), (24, 24, 24))
    hoja.paste(Image.fromarray(big), (0, 0))
    hoja.paste(leyenda, (big.shape[1], 0))
    hoja.save(salida / f"{base}_armario_por_filas_prendas.png")
    s3d = solido_filas(a, b, info, salida)
    doc = {"personaje": nombre_a, "armario": "explorador (por filas)", "solido_3d": {k: v for k, v in s3d.items() if k not in ("piezas",)}, "hitos": info["hitos"], "reglas_de_estilo_medidas_de_A": info["reglas"], "ajuste_de_estilo": info["ajuste_de_estilo"], "prendas_celdas": info["prendas"],
           "inferido": info["inferido"], "compuertas": g, "sello": sello, "sello_controles_negativos": ctl, "sello_ok": bool(sello["ok"] and ctl["ok"])}
    (salida / f"{base}_armario_por_filas.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    return doc


# ------------------------------------------------------------------------------------------------------------------ demostración 2: la armadura (caballera) sobre el cuerpo de la vaquera
GRUPOS_ARMADURA = {"yelmo y penacho": ("domo", "banda", "pluma", "nasal"), "cara": ("cara",), "cofia y gola": ("cofia", "gola"), "coraza y hombreras": ("peto_i", "peto_d", "hombrera_l", "hombrera_r"),
                   "cinturón": ("cinturon", "hebilla"), "tabardo": ("tabardo",), "brazos": ("manga_l", "antebrazo_l", "codal_l", "guante_l", "manga_r", "antebrazo_r", "codal_r", "puno"),
                   "piernas": ("cuisse_l", "cuisse_r", "rodillera_l", "rodillera_r", "greba_l", "greba_r", "sabaton_l", "sabaton_r"), "capa": ("capa",), "estandarte": ("asta", "punta", "estandarte"),
                   "espada": ("hoja", "guarda", "pomo")}
SELLO_ARMADURA = {"modulo": "armario_armadura", "funcion": "vestir_armadura", "escanear": ("armario_armadura.py", "armario_filas.py", "cuerpo_filas.py")}


def demo_armadura(refs_dir, salida, *, nombre_a: str = "img1_pixel_vaquera.jpg", otros_imgs=("img3_pixel_soldado_logo.jpg",), paleta: str | None = None) -> dict:
    """Resultado 2 de la VAQUERA: la caballera de `armario_armadura`. Mide las compuertas (frente a la vaquera Y al soldado), sella el vestido («repetido sin la imagen», con sus controles negativos) y escribe
    la evidencia en `salida`: comparación ×8, el personaje nuevo celda por celda, el mapa de prendas y el JSON con todo."""
    from PIL import Image, ImageDraw

    from ..character.replica import seer
    from . import armario_armadura as AA
    refs, salida = Path(refs_dir), Path(salida)
    salida.mkdir(parents=True, exist_ok=True)
    a = seer.see(np.asarray(Image.open(refs / nombre_a).convert("RGB")))
    otros = [seer.see(np.asarray(Image.open(refs / n).convert("RGB"))) for n in otros_imgs]
    paleta = paleta or AA.PALETA_POR_DEFECTO
    b, info = AA.vestir_armadura(a, paleta=paleta)
    g = compuertas(a, b, info, otros=otros, control_estilo=otros[0] if otros else None)
    sello = sellar_filas(a, refs / nombre_a, salida / "_sello", **SELLO_ARMADURA)
    ctl = controles_del_sello(a, refs / nombre_a, salida / "_sello", **SELLO_ARMADURA)
    shutil.rmtree(salida / "_sello", ignore_errors=True)
    img_a, img_b = V.render(a), V.render(b)
    H, W = max(img_a.shape[0], img_b.shape[0]), img_a.shape[1] + img_b.shape[1] + 4
    lienzo = np.full((H, W, 3), 40, np.uint8)
    lienzo[:img_a.shape[0], :img_a.shape[1]] = img_a
    lienzo[:img_b.shape[0], img_a.shape[1] + 4:] = img_b
    ys = np.nonzero((D._layer(a).idx >= 0).any(1) | (D._layer(b).idx >= 0).any(1))[0]
    Image.fromarray(np.kron(lienzo[max(0, ys.min() - 4):ys.max() + 5], np.ones((8, 8, 1), np.uint8))).save(salida / "vaquera_armadura.png")
    Image.fromarray(img_b).save(salida / "vaquera_armadura_1x.png")                                     # el personaje nuevo, celda por celda (1 píxel = 1 celda)
    mapa = (img_b.astype(np.float32) * 0.35).astype(np.uint8)
    masks = info["mascaras_de_prendas"]
    for (gr, nombres), col in zip(GRUPOS_ARMADURA.items(), COLORES_GRUPO):
        for nm in nombres:
            if nm in masks:
                mapa[masks[nm]] = col
    yb = np.nonzero((D._layer(b).idx >= 0).any(1))[0]
    big = np.kron(mapa[max(0, yb.min() - 4):yb.max() + 5], np.ones((8, 8, 1), np.uint8))
    leyenda = Image.new("RGB", (330, big.shape[0]), (24, 24, 24))
    dr = ImageDraw.Draw(leyenda)
    for i, ((gr, nombres), col) in enumerate(zip(GRUPOS_ARMADURA.items(), COLORES_GRUPO)):
        n_cel = sum(int(masks[n].sum()) for n in nombres if n in masks)
        dr.rectangle([10, 12 + i * 26, 28, 28 + i * 26], fill=col)
        sin_tildes = "".join(ch for ch in unicodedata.normalize("NFKD", gr) if not unicodedata.combining(ch))
        dr.text((38, 14 + i * 26), f"{sin_tildes}: {n_cel} celdas", fill=(230, 230, 230))
    hoja = Image.new("RGB", (big.shape[1] + 330, big.shape[0]), (24, 24, 24))
    hoja.paste(Image.fromarray(big), (0, 0))
    hoja.paste(leyenda, (big.shape[1], 0))
    hoja.save(salida / "vaquera_armadura_prendas.png")
    otras, tira = {}, [img_a]                                                                              # las otras paletas: el mismo diseño y las mismas reglas de estilo de A, otros colores
    for nombre in AA.PALETAS:
        bb, ii = AA.vestir_armadura(a, paleta=nombre)
        gg = compuertas(a, bb, ii, otros=otros, control_estilo=otros[0] if otros else None)
        otras[nombre] = {"ok": gg["ok"], "iou_con_cada_uno": gg["novedad"]["iou_con_cada_uno"], "paleta_maxima": gg["novedad"]["paleta_maxima"], "estilo_distancia_a_b": gg["estilo"]["distancia_a_b"],
                         "estilo_distancia_a_control": gg["estilo"]["distancia_a_control"]}
        tira.append(V.render(bb))
    ys0, ys1 = max(0, ys.min() - 4), min(H, ys.max() + 5)
    sep = np.full((ys1 - ys0, 4, 3), 40, np.uint8)
    pieza = [t[ys0:ys1] if t.shape[0] >= ys1 else np.pad(t, ((0, ys1 - t.shape[0]), (0, 0), (0, 0)), constant_values=40)[ys0:ys1] for t in tira]
    Image.fromarray(np.kron(np.concatenate([x for t in pieza for x in (t, sep)][:-1], 1), np.ones((4, 4, 1), np.uint8))).save(salida / "vaquera_armadura_paletas.png")
    doc = {"personaje": nombre_a, "armario": "armadura (caballera)", "paleta": paleta, "otras_paletas": otras, "anclas": info["anclas"], "reglas_de_estilo_medidas_de_A": info["reglas"], "ajuste_de_estilo": info["ajuste_de_estilo"],
           "prendas_celdas": info["prendas"], "inferido": info["inferido"], "compuertas": g, "sello": sello, "sello_controles_negativos": ctl, "sello_ok": bool(sello["ok"] and ctl["ok"])}
    (salida / "vaquera_armadura.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    return doc


if __name__ == "__main__":                                      # python -m kernel_ai.style.resultado2_filas REFS SALIDA [armadura]
    r = demo_armadura(sys.argv[1], sys.argv[2]) if len(sys.argv) > 3 and sys.argv[3] == "armadura" else demo(sys.argv[1], sys.argv[2])
    print(json.dumps({"ok": r["compuertas"]["ok"], "sello_ok": r["sello_ok"]}, ensure_ascii=False))
