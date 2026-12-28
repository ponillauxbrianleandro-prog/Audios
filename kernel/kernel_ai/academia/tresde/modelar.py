"""El 3D y el 3D+2D de una corrida aprobada de la Academia: se arman solo con el dibujo que el alumno hizo a ciegas y su cuaderno; el visor tiene la
referencia y únicamente juzga. Deja la escena, el GLB (probado en Godot si está), vistas girando la cámara y un informe."""
from __future__ import annotations

import math
import os
import time
from pathlib import Path

import numpy as np
from PIL import Image

from ... import aislado
from ...core.errors import UserError
from ...core.jsonio import read_json, write_json
from .. import observar, visor as V
from ..cuaderno import Cuaderno
from . import construir as C
from . import escena as E
from . import glb, motor_godot, pbr
from . import raster as R


def camara_girada(esc, grados: float, subida: float = 0.0) -> R.Camara:
    centro = esc.huesos["cabeza"][0]
    return R.Camara(esc.cam.f, esc.cam.dist, esc.cam.x, esc.cam.y, esc.cam.size, giro=math.radians(grados), pivote=(float(centro[0]), float(centro[1]), float(centro[2])),
                    subida=math.radians(subida))


def _abrir(run: Path, referencia, ojos: bool, limpiar: bool, aparte):
    if referencia is None:
        copias = sorted((run / "referencia").iterdir()) if (run / "referencia").exists() else []
        if not copias:
            raise UserError("no encuentro la referencia para juzgar")
        referencia = copias[0]
    return V.abrir(referencia, limpiar=limpiar, ojos=ojos, aparte=aparte), Path(referencia)


def modelar(carpeta, *, referencia=None, salida=None, variantes=("3d2d", "3d"), ojos: bool = True, limpiar: bool = True, aparte=None,
            godot: bool = True, giros: bool = True, aviso=None) -> dict:
    run = Path(carpeta)
    estado = read_json(run / "estado.json")
    if estado.get("estado") != "aprobado":
        raise UserError("el 3D empieza después de aprobar la Academia 2D: primero el dibujo a ciegas en verde")
    salida = Path(salida or run / "3d")
    salida.mkdir(parents=True, exist_ok=True)
    avisar = aviso or (lambda m: None)
    t0 = time.time()
    with Image.open(run / "entrega" / "resultado.png") as im:
        dib = np.asarray(im.convert("RGB"))
    cu = Cuaderno.de_dict(read_json(run / "cuaderno.json"))
    modo = estado.get("modo", "pintado")
    ss = 1 if modo == "pixel" else 3
    avisar("3D: mirando su propio dibujo (cuerpo, puntos y piezas)")
    obs = observar.observar(dib, modo=modo, ojos=ojos)
    vistas = [(n, es, m) for n, es, m in obs["partes"]]
    fondo = cu.dibujar(hasta="fondo")
    visor, ruta_ref = _abrir(run, referencia, ojos, limpiar, aparte)
    informe: dict = {"modo": modo, "intentos": [], "variantes": {}}
    try:
        with aislado.auditar_aperturas(vigiladas=[ruta_ref]) as abiertos:
            esc = _armar(run, salida, dib, obs, vistas, fondo, visor, informe, variantes, modo, ss, giros, avisar)
    finally:
        visor.cerrar()
    prohibida = os.path.realpath(run / "referencia")
    trampas = [p for p in abiertos if os.path.realpath(p) == os.path.realpath(ruta_ref) or os.path.realpath(p).startswith(prohibida + os.sep)]
    if trampas:
        for v in informe["variantes"].values():
            v["verde"] = False
        informe["trampa"] = trampas
    if godot and motor_godot.G.find():
        try:
            informe["godot"] = motor_godot.dibujar(salida / "personaje_3d2d.glb", esc.cam.a_dict(), salida / "godot.png")
        except UserError as e:
            informe["godot"] = {"error": str(e)}
    informe["segundos"] = round(time.time() - t0, 1)
    write_json(salida / "informe_3d.json", informe)
    return informe


def _armar(run, salida, dib, obs, vistas, fondo, visor, informe, variantes, modo, ss, giros, avisar):
    esc = None
    for i, ajustes in enumerate(({"usar_sam": True}, {"usar_sam": False})):
        avisar(f"3D: armando el modelo (intento {i + 1})")
        esc_i = C.construir(dib, obs["figura"], obs["puntos"], vistas=vistas, fondo_limpio=fondo, **ajustes)
        img = R.dibujar(esc_i.mallas, esc_i.cam, ss=ss)
        v = visor.juzgar(img)
        informe["intentos"].append({**ajustes, "verde": v["verde"], "parecido_pct": v["parecido_pct"],
                                    "fallan": [k for k, ok in v["puertas"].items() if ok is not True]})
        if esc is None or v["parecido_pct"] > informe["variantes"]["3d2d"]["parecido_pct"]:
            esc = esc_i
            informe["variantes"]["3d2d"] = {"verde": v["verde"], "parecido_pct": v["parecido_pct"], "puertas": v["puertas"], "cifras": v["cifras"]}
            Image.fromarray(img).save(salida / "vista_3d2d.png")
        if v["verde"]:
            break
    E.guardar(esc, salida / "escena")
    informe["escena"] = esc.informe
    otras = C.Escena(esc.cam, C.bordes_limpios(esc.mallas), esc.huesos, esc.informe)          # para otros ángulos y para exportar
    informe["glb_3d2d"] = glb.exportar(otras, salida / "personaje_3d2d.glb", sin_luces=True)
    if giros:
        tira = [R.dibujar(otras.mallas, camara_girada(esc, g), ss=2, fondo=(40, 40, 48)) for g in (-40, -20, 0, 20, 40)]
        Image.fromarray(np.concatenate(tira, 1)).save(salida / "giros_3d2d.png")
    if "3d" in variantes:
        from ...pro3d import blender
        if blender.find():
            masc = obs["figura"].astype(np.float32)
            from ...vision import lighting
            luz = pbr.luz_estimada(lighting.estimate(dib.astype(np.float32) / 255.0, masc))
            avisar("3D: luz física en Blender y corrección de texturas")
            r = pbr.afinar_3d(esc, dib, luz, salida / "pbr", aviso=avisar, muestras=64 if modo == "pixel" else 128)
            v = visor.juzgar(r["render"])
            Image.fromarray(r["render"]).save(salida / "vista_3d.png")
            informe["variantes"]["3d"] = {"verde": v["verde"], "parecido_pct": v["parecido_pct"], "puertas": v["puertas"], "cifras": v["cifras"],
                                          "luz": luz, "correccion": r["error"]}
            esc3 = C.Escena(esc.cam, r["mallas"], esc.huesos, esc.informe)
            E.guardar(esc3, salida / "escena_3d")
            limpias = C.bordes_limpios(r["mallas"])
            informe["glb_3d"] = glb.exportar(C.Escena(esc.cam, limpias, esc.huesos, esc.informe), salida / "personaje_3d.glb", sin_luces=False)
            if giros:
                cams = [camara_girada(esc, g) for g in (-40, -20, 20, 40)]
                imgs = pbr.renderizar(limpias, cams, luz, salida / "pbr" / "giros", muestras=48)
                Image.fromarray(np.concatenate(imgs[:2] + [r["render"]] + imgs[2:], 1)).save(salida / "giros_3d.png")
        else:
            informe["variantes"]["3d"] = {"omitido": "no encontré Blender en esta computadora"}
    return esc
