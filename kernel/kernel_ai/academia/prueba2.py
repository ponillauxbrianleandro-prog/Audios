"""Prueba 2: el mismo personaje en otra pose, con otra cámara, otro tamaño y otra dimensión, sin ver resultados anteriores.

Entra: el modelo que el alumno armó (de su dibujo a ciegas) y la pose pedida — por nombre o por POSICIONES (ojos, frente, hombros…), sin imagen.
Se controla lo que no puede cambiar: proporciones, cara, colores y piezas (y las posiciones pedidas). Si algo falla, vuelve al paso del error (cómo
siguen las piezas a los huesos) y rehace; nunca cambia la pose pedida ni las proporciones. Si ninguna forma pasa, se informa y no se aprueba."""
from __future__ import annotations

import shutil
import time
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

from .. import aislado
from ..core.errors import UserError
from ..core.jsonio import read_json, write_json
from . import iluminacion, juez, posar, suelo
from .tresde import escena as E
from .tresde import raster as R

UMBRAL = {"proporciones": 0.01, "cara_de": 3.0, "cara_ssim": 0.9, "color_pieza": 6.0, "posiciones_px": 2.0, "estiramiento": 1.6, "visible_min": 60}
FONDO = (70, 72, 82)
SEGMENTOS = (("hombro_i", "codo_i"), ("codo_i", "muneca_i"), ("hombro_d", "codo_d"), ("codo_d", "muneca_d"), ("cadera_i", "rodilla_i"),
             ("rodilla_i", "tobillo_i"), ("cadera_d", "rodilla_d"), ("rodilla_d", "tobillo_d"), ("hombro_i", "hombro_d"), ("cadera_i", "cadera_d"),
             ("ojo_i", "ojo_d"), ("ojo_i", "menton"))


def _proporciones(a, b) -> dict:
    """Largos entre articulaciones (3D): tienen que ser los mismos."""
    pa, pb = posar.marcas(a), posar.marcas(b)
    difs = {}
    for x, y in SEGMENTOS:
        if x in pa and y in pa and x in pb and y in pb:
            la, lb = float(np.linalg.norm(pa[x] - pa[y])), float(np.linalg.norm(pb[x] - pb[y]))
            difs[f"{x}-{y}"] = abs(la - lb) / max(la, 1e-6)
    return {"max": round(max(difs.values()) if difs else 0.0, 4), "detalle": {k: round(v, 4) for k, v in difs.items()}}


def _estiramiento(a, b) -> float:
    """Cuánto se estiran las aristas de la malla al posar (percentil 99): detecta telarañas y deformaciones."""
    peor = 1.0
    for ma, mb in zip(a.mallas, b.mallas):
        if "bi" not in ma.extra or len(ma.F) < 10:
            continue
        e = np.concatenate([ma.F[:, [0, 1]], ma.F[:, [1, 2]]])
        la = np.linalg.norm(ma.V[e[:, 0]] - ma.V[e[:, 1]], axis=1)
        lb = np.linalg.norm(mb.V[e[:, 0]] - mb.V[e[:, 1]], axis=1)
        ok = la > 1e-3
        if ok.any():
            peor = max(peor, float(np.percentile(lb[ok] / la[ok], 99)))
    return round(peor, 3)


def _caja_cara(esc, cam) -> tuple | None:
    cab = [m for m in esc.mallas if m.nombre == "cabeza"]
    if not cab:
        return None
    uv, _ = cam.proyectar(cab[0].V)
    x0, y0 = np.floor(uv.min(0)).astype(int)
    x1, y1 = np.ceil(uv.max(0)).astype(int)
    w, h = cam.size
    return max(0, x0), max(0, y0), min(w, x1), min(h, y1)


def _cara(esc, posada, M) -> dict:
    """La cara vista igual: se sigue a la cabeza con la cámara de la referencia y se compara con la cara de la pose original."""
    h = esc.huesos["nombres"].index("head")
    inv = np.zeros((3, 4))
    inv[:, :3] = M[h][:, :3].T
    inv[:, 3] = -M[h][:, :3].T @ M[h][:, 3]
    alineada = posar.aplicar(posada, np.repeat(inv[None], len(esc.huesos["nombres"]), 0))
    caja = _caja_cara(esc, esc.cam)
    if caja is None:
        return {"medida": False, "motivo": "no hay cabeza"}
    x0, y0, x1, y1 = caja
    a = R.dibujar(esc.mallas, esc.cam, ss=2, fondo=FONDO)[y0:y1, x0:x1]
    b = R.dibujar(alineada.mallas, esc.cam, ss=2, fondo=FONDO)[y0:y1, x0:x1]
    de = juez.de2000(juez.lab(a), juez.lab(b))
    return {"medida": True, "de2000": round(float(de.mean()), 3), "ssim": round(float(juez._ssim(a, b)), 4)}


def _visibles(esc, cam) -> tuple:
    img, buf = R.dibujar(esc.mallas, cam, ss=1, fondo=FONDO, buffers=True)
    return img, buf["pieza"]


def _colores_y_piezas(esc, posada, cam_colores) -> tuple:
    """Color de cada pieza (mediana en Lab) en la pose original y en la nueva, vista desde la misma dirección; y piezas que se perdieron."""
    from .tresde.construir import bordes_limpios
    limpia = lambda e: posar.Escena(e.cam, bordes_limpios(e.mallas), e.huesos, e.informe)          # sin el anillo de la pieza vecina   # noqa: E731
    a_img, a_id = _visibles(limpia(esc), esc.cam)
    b_img, b_id = _visibles(limpia(posada), cam_colores)
    la, lb = juez.lab(a_img), juez.lab(b_img)
    colores, faltan, tapadas = {}, [], []
    for i, m in enumerate(esc.mallas):
        if "bi" not in m.extra:
            continue
        na, nb = int((a_id == i).sum()), int((b_id == i).sum())
        ia, ib = ndi.binary_erosion(a_id == i), ndi.binary_erosion(b_id == i)   # sin el borde: ahí se mezcla el color del vecino
        if na >= UMBRAL["visible_min"] and nb >= UMBRAL["visible_min"] and min(ia.sum(), ib.sum()) >= 12:
            ca, cb = np.median(la[ia], 0), np.median(lb[ib], 0)
            colores[m.nombre] = round(float(juez.de2000(ca[None], cb[None])[0]), 2)
        elif na >= UMBRAL["visible_min"] and nb < 8:
            solo = _visibles(type(posada)(posada.cam, [posada.mallas[i]], posada.huesos, {}), cam_colores)[1]
            (tapadas if int((solo == 0).sum()) >= UMBRAL["visible_min"] else faltan).append(m.nombre)
    return colores, faltan, tapadas


def comprobar(esc, posada, M, cam_colores, *, pedidas: dict | None = None, error_posiciones: dict | None = None) -> dict:
    prop = _proporciones(esc, posada)
    cara = _cara(esc, posada, M)
    colores, faltan, tapadas = _colores_y_piezas(esc, posada, cam_colores)
    estira = _estiramiento(esc, posada)
    peores = {k: v for k, v in colores.items() if v > UMBRAL["color_pieza"]}
    puertas = {
        "proporciones": prop["max"] <= UMBRAL["proporciones"],
        "cara": bool(cara.get("medida")) and cara["de2000"] <= UMBRAL["cara_de"] and cara["ssim"] >= UMBRAL["cara_ssim"],
        "colores": not peores,
        "piezas": not faltan,
        "deformacion": estira <= UMBRAL["estiramiento"],
    }
    cifras = {"proporciones_max": prop["max"], "cara": cara, "colores_peor": round(max(colores.values()), 2) if colores else None,
              "colores_fuera": peores, "piezas_perdidas": faltan, "piezas_tapadas": tapadas, "estiramiento_p99": estira}
    if pedidas is not None:
        cifras["posiciones_max_px"] = max(error_posiciones.values()) if error_posiciones else None
        puertas["posiciones"] = bool(error_posiciones) and max(error_posiciones.values()) <= UMBRAL["posiciones_px"]
    return {"ok": all(puertas.values()), "puertas": puertas, "cifras": cifras}


FORMAS = (("como_se_armo", None), ("pesos_suavizados", posar.pesos_suavizados), ("por_zonas", posar.pesos_por_zona))


def prueba2(corrida, *, pose: str | None = None, posiciones: dict | None = None, giro: float = 0.0, subida: float = 0.0, zoom: float = 1.0,
            tam: tuple | None = None, dimensiones=("3d2d", "2d"), nombre: str | None = None, aviso=None, luz: str | None = None) -> dict:
    """`pose`: una de posar.POSES; `posiciones`: {nombre: [x, y]} (sin imagen). -> informe; las imágenes quedan en corrida/prueba2/<nombre>/."""
    run = Path(corrida)
    if not (run / "3d" / "escena" / "escena.json").exists():
        raise UserError("la prueba 2 empieza con el modelo 3D armado (kernel academia 3d)")
    if (pose is None) == (posiciones is None):
        raise UserError("pedí una pose por nombre o por posiciones (una de las dos)")
    if pose is not None and pose not in posar.POSES:
        raise UserError(f"pose desconocida: {pose}. Hay: {', '.join(posar.POSES)}")
    if luz is not None and luz not in iluminacion.LUCES:
        raise UserError(f"luz desconocida: {luz}. Hay: {', '.join(iluminacion.LUCES)}")
    nombre = nombre or (pose or "posiciones") + (f"_{luz}" if luz else "") + (f"_g{int(giro)}" if giro else "") + (f"_z{zoom:g}" if zoom != 1 else "")
    salida = run / "prueba2" / nombre
    shutil.rmtree(salida, ignore_errors=True)          # es salida propia de una corrida anterior: al escribir encima la auditoría lo vería abierto
    salida.mkdir(parents=True, exist_ok=True)
    avisar = aviso or (lambda m: None)
    t0 = time.time()
    previos = [p for p in (run / "prueba2").glob("*/*.png")]
    with aislado.auditar_aperturas(vigiladas=previos) as abiertos:
        esc = E.cargar(run / "3d" / "escena")
        informe = {"pose": pose, "posiciones": posiciones, "camara": {"giro": giro, "subida": subida, "zoom": zoom, "tam": tam}, "intentos": []}
        cam0 = posar.camara(esc, giro=giro, subida=subida, zoom=zoom, tam=tam)
        mejor = None
        for forma, pesos_de in FORMAS:
            pesos = pesos_de(esc) if pesos_de else None
            base = posar.aplicar(esc, np.tile(np.eye(3, 4), (len(esc.huesos["nombres"]), 1, 1)), pesos) if pesos else esc
            error = None
            if posiciones is not None:
                aj = posar.ajustar_a_posiciones(base, posiciones, cam=cam0)
                M, cam, error = aj["M"], aj["cam"], aj["error_px"]
            else:
                M = posar.transformaciones(esc, posar.en_radianes(posar.POSES[pose]))
                cam = None
            posada = posar.aplicar(base, M)
            if posiciones is None:
                M = M.copy()
                M[:, :, 3] += posar.al_piso(base, posada)                        # los pies (o el asiento) en el piso
                posada = posar.aplicar(base, M)
            posada = posar.relajar(base, posada)
            if posiciones is None and pose in posar.CON_ASIENTO:
                posada = posar.Escena(posada.cam, posada.mallas + posar.asiento(posada), posada.huesos, posada.informe)
            cam = cam or posar.camara(posada, giro=giro, subida=subida, zoom=zoom, tam=tam)
            frente = posar.camara(posada, tam=esc.cam.size)                    # los colores se comparan mirando desde donde miraba la referencia
            res = comprobar(base, posada, M, frente, pedidas=posiciones, error_posiciones=error)
            informe["intentos"].append({"forma": forma, "puertas": res["puertas"], "cifras": res["cifras"]})
            avisar(f"prueba 2 ({forma}): " + ("en verde" if res["ok"] else "falla " + ", ".join(k for k, ok in res["puertas"].items() if not ok)))
            puntaje = sum(res["puertas"].values())
            if mejor is None or puntaje > mejor[0]:
                mejor = (puntaje, forma, posada, cam, M, res)
            if res["ok"]:
                break
        _, forma, posada, cam, M, res = mejor
        imagenes = _dibujar(run, posada, cam, M, salida, dimensiones, avisar, luz)
    trampas = [p for p in abiertos if Path(p) in previos]
    informe.update({"forma": forma, "ok": res["ok"] and not trampas, "puertas": res["puertas"], "cifras": res["cifras"], "imagenes": imagenes,
                    "vio_resultados_anteriores": bool(trampas), "segundos": round(time.time() - t0, 1),
                    "aviso": "lo que la referencia no mostraba (espalda, costados) es inferido"})
    write_json(salida / "informe_prueba2.json", informe)
    return informe


def vista_con_partes(esc, cam, *, ss: int = 3, sombra: dict | None = None) -> tuple:
    """(imagen, figura, partes, profundidad) de la escena: lo que hace falta para pintarla en 2D. `sombra`: la de contacto sigue a los pies."""
    img, buf = suelo.dibujar(esc.mallas, cam, sombra, esc, ss=ss, fondo=FONDO)
    propias = [i for i, m in enumerate(esc.mallas) if "bi" in m.extra]
    figura = np.isin(buf["pieza"], propias)
    partes = [(esc.mallas[i].nombre, esc.mallas[i].extra.get("es", esc.mallas[i].nombre), buf["pieza"] == i) for i in propias if (buf["pieza"] == i).any()]
    return img, figura, partes, -np.where(np.isfinite(buf["z"]), buf["z"], 1e9)


def _dibujar(run: Path, posada, cam, M, salida: Path, dimensiones, avisar, luz: str | None = None) -> dict:
    out = {}
    modo = read_json(run / "estado.json").get("modo", "pintado")
    from .tresde.construir import bordes_limpios
    # al moverse, el anillo de un píxel que cada pieza tiene de su vecina quedaría a la vista como una línea de otro color
    limpia = posar.Escena(posada.cam, bordes_limpios(posada.mallas), posada.huesos, posada.informe)
    sombra = suelo.preparar(E.cargar(run / "3d" / "escena"))                  # la sombra de contacto acompaña a los pies
    img, figura, partes, z = vista_con_partes(limpia, cam, ss=1 if modo == "pixel" else 3, sombra=sombra)
    if luz:
        img = iluminacion.iluminar(img, figura, luz, FONDO)
    Image.fromarray(img).save(salida / "3d2d.png")
    out["3d2d"] = str(salida / "3d2d.png")
    if "2d" in dimensiones:
        from . import pintar2d
        paleta = None
        if modo == "pixel":
            with Image.open(run / "entrega" / "resultado.png") as im:
                paleta = np.concatenate([np.asarray(im.convert("RGB")).reshape(-1, 3), np.array([FONDO])])
        plana = pintar2d.pintar(img, figura=figura, partes=partes, profundidad=z, modo=modo, paleta=paleta)
        Image.fromarray(plana["imagen"]).save(salida / "2d.png")
        write_json(salida / "2d_cuaderno.json", plana["cuaderno"].a_dict(), indent=None)
        out["2d"] = str(salida / "2d.png")
        out["2d_fidelidad"] = plana["fidelidad"]
    if "3d" in dimensiones and (run / "3d" / "escena_3d" / "escena.json").exists():
        from ..pro3d import blender
        if blender.find():
            from .tresde import construir, pbr
            avisar("prueba 2: luz física en Blender")
            esc3 = E.cargar(run / "3d" / "escena_3d")
            posada3 = posar.relajar(esc3, posar.aplicar(esc3, M))
            base_luz = read_json(run / "3d" / "informe_3d.json")["variantes"]["3d"].get("luz")
            luz3 = dict(base_luz, **iluminacion.LUCES[luz]["blender"]) if luz else base_luz
            mallas3 = suelo.poner(suelo.preparar(esc3), construir.bordes_limpios(posada3.mallas))     # la sombra la calcula la luz
            render = pbr.renderizar(mallas3, [cam], luz3, salida / "pbr", muestras=64)[0]
            Image.fromarray(render).save(salida / "3d.png")
            out["3d"] = str(salida / "3d.png")
    return out
