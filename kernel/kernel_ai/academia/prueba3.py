"""Prueba 3: la animación.

1. El modelo se regenera DESDE CERO: se vuelve a dibujar desde el cuaderno (la memoria, nunca la imagen), se rearma el 3D en una carpeta nueva y
   el visor lo juzga. Tiene que salir en verde 3 veces seguidas; si falla, vuelve al entrenamiento 1 (la escalera entera) y empieza otra vez. También
   tienen que salir otros personajes ya aprendidos (no sirve que funcione con uno solo).
2. Se anima (varios movimientos, cámara que acompaña o gira, otra luz, el entorno) y se controla cuadro por cuadro: proporciones, pies que patinan,
   miembros que atraviesan, parpadeo de colores, cara; y el estilo del video tiene que ser el pedido."""
from __future__ import annotations

import shutil
import time
from pathlib import Path

import numpy as np
from PIL import Image

from ..core.errors import UserError
from ..core.jsonio import read_json, write_json
from ..produccion import fisica, godot_juego, sprites
from . import animar, cuerpo, lote, observar, posar, prueba2, suelo
from .cuaderno import Cuaderno
from .lienzo import firma
from .tresde import escena as E
from .tresde import glb, modelar, pbr
from .tresde import raster as R
from .tresde.construir import bordes_limpios

REPETICIONES = 3
DIMENSIONES = ("3d2d", "3d", "2d")


def _referencia(run: Path) -> Path:
    copias = sorted((run / "referencia").iterdir()) if (run / "referencia").exists() else []
    if not copias:
        raise UserError("esa corrida no tiene la referencia para juzgar")
    return copias[0]


def regenerar(run, destino, *, cerebro=None, ojos: bool = True, variantes=("3d2d",), aviso=None) -> dict:
    """El modelo, otra vez y desde cero, en `destino`."""
    from ..ojos import mirar
    run, destino = Path(run), Path(destino)
    estado = read_json(run / "estado.json")
    if estado.get("estado") != "aprobado":
        raise UserError("la prueba 3 empieza después de aprobar la Academia")
    t = time.time()
    ruta_cu = run / "entrega" / "cuaderno.json"
    if not ruta_cu.exists():
        ruta_cu = run / "cuaderno.json"
    if cerebro is not None:                                             # lo que quedó en el cerebro manda
        caso = next((c for c in cerebro.d["casos"] if c["firma"] == estado.get("firma_ref")), None)
        if caso and Path(caso["cuaderno"]).exists():
            ruta_cu = Path(caso["cuaderno"])
    shutil.rmtree(destino, ignore_errors=True)
    (destino / "entrega").mkdir(parents=True)
    mirar._cache.clear()                                                # nada recordado de antes: vuelve a mirar su dibujo
    cu = Cuaderno.de_dict(read_json(ruta_cu))
    dibujo = cu.dibujar()
    if estado.get("firma_dibujo") and firma(dibujo) != estado["firma_dibujo"]:
        return {"ok": False, "fallan": ["el dibujo desde el cuaderno no sale igual"], "segundos": round(time.time() - t, 1)}
    Image.fromarray(dibujo).save(destino / "entrega" / "resultado.png")
    write_json(destino / "cuaderno.json", cu.a_dict(), indent=None)
    modo = estado.get("modo", "pintado")
    nuevo = {"estado": "aprobado", "modo": modo, "firma_ref": estado.get("firma_ref")}
    antes = estado.get("cuerpo") or {}
    if antes.get("recortado"):                                          # el cuerpo entero también se rehace, con el atuendo ya aprobado
        atuendo = read_json(run / "cuerpo" / "inferencia.json")["atuendo"]
        elecciones = {"abajo": atuendo["abajo"]["prenda"], "color_abajo": atuendo["abajo"]["color"], "calzado": atuendo["calzado"]["prenda"],
                      "color_calzado": atuendo["calzado"]["color"]}
        obs = observar.observar(dibujo, modo=modo, ojos=ojos)
        res = cuerpo.completar(dibujo, obs=obs, elecciones=elecciones, buscar=False, ojos=ojos, modo=modo, cerebro=cerebro)
        cuerpo.guardar(res, destino / "cuerpo")
        nuevo["cuerpo"] = {"recortado": True, "imagen": "cuerpo/cuerpo_completo.png"}
    write_json(destino / "estado.json", nuevo)
    inf = modelar.modelar(destino, referencia=_referencia(run), variantes=variantes, godot=False, giros=False, ojos=ojos, aviso=aviso)
    fallan = [f"{v}:{k}" for v, d in inf["variantes"].items() for k, ok in (d.get("puertas") or {}).items() if ok is not True]
    ok = all(d.get("verde") for d in inf["variantes"].values() if "verde" in d) and not inf.get("trampa")
    return {"ok": bool(ok), "fallan": fallan, "parecido": {v: d.get("parecido_pct") for v, d in inf["variantes"].items()},
            "carpeta": str(destino), "segundos": round(time.time() - t, 1)}


def _otros_casos(cerebro, propio: str | None, cuantos: int) -> list:
    """Corridas de otros personajes ya aprendidos (con su referencia para juzgar)."""
    out = []
    for c in reversed(cerebro.d["casos"] if cerebro is not None else []):
        carpeta = Path(c["cuaderno"]).parent.parent
        if c["firma"] != propio and (carpeta / "estado.json").exists() and (carpeta / "referencia").exists():
            out.append(carpeta)
        if len(out) >= cuantos:
            break
    return out


def compuerta(run, salida, *, cerebro=None, ojos: bool = True, variantes=("3d2d",), veces: int = REPETICIONES, reentrenar: bool = True,
              otros: int = 2, aviso=None) -> dict:
    """Desde cero `veces` seguidas. Cada fallo manda de vuelta al entrenamiento 1; dos fallos iguales seguidos = atascado (se informa)."""
    run, salida = Path(run), Path(salida)
    avisar = aviso or (lambda *_: None)
    historia, seguidas, antes, reentrenos = [], 0, None, 0
    while seguidas < veces:
        avisar(f"prueba 3: rearmando desde cero ({seguidas + 1}/{veces})")
        r = regenerar(run, salida / f"intento_{len(historia) + 1}", cerebro=cerebro, ojos=ojos, variantes=variantes, aviso=aviso)
        historia.append(r)
        if r["ok"]:
            seguidas += 1
            continue
        seguidas = 0
        if not reentrenar or reentrenos >= 3 or r["fallan"] == antes:
            return {"ok": False, "seguidas": 0, "historia": historia, "reentrenos": reentrenos,
                    "motivo": "no salió desde cero; fallan " + ", ".join(r["fallan"][:8])}
        antes = r["fallan"]
        avisar("prueba 3: falló; vuelve al entrenamiento 1")
        from . import escalera
        e = escalera.Escalera(_referencia(run), carpeta=salida / f"reentrenamiento_{reentrenos + 1}", cerebro=cerebro, ojos=ojos, aviso=aviso)
        est = e.correr()
        reentrenos += 1
        if est["estado"] != "aprobado":
            return {"ok": False, "seguidas": 0, "historia": historia, "reentrenos": reentrenos, "motivo": "el reentrenamiento no aprobó: " +
                    est.get("motivo", est["estado"])}
        run = e.carpeta
    otros_res = []
    for carpeta in _otros_casos(cerebro, read_json(run / "estado.json").get("firma_ref"), otros):
        avisar("prueba 3: también otro personaje aprendido, desde cero")
        r = regenerar(carpeta, salida / f"otro_{len(otros_res) + 1}", cerebro=cerebro, ojos=ojos, variantes=variantes, aviso=aviso)
        otros_res.append(r)
    ok = all(r["ok"] for r in otros_res)
    return {"ok": ok, "seguidas": seguidas, "historia": historia, "reentrenos": reentrenos, "otros_personajes": otros_res,
            **({} if ok else {"motivo": "otro personaje aprendido no salió desde cero"}), "carpeta": historia[-1]["carpeta"], "corrida": str(run)}


# ------------------------------------------------------------------------------------------------ animar
def animar_modelo(modelo, salida, *, movimientos=animar.MOVIMIENTOS, estilo: str = "natural", segundos: float = 3.0, dimensiones=("3d2d",),
                  tam: tuple | None = None, giro: float = 25.0, orbita: tuple | None = (-35.0, 35.0), luz: str | None = "atardecer",
                  video=None, muestras: int = 32, juego: bool = True, aviso=None) -> dict:
    """`modelo`: carpeta de la regeneración (con 3d/escena). Deja un clip por movimiento y dimensión, y el control cuadro por cuadro.
    El primer movimiento usa la cámara que gira; el último, otra luz."""
    if estilo not in animar.ESTILOS:
        raise UserError(f"estilo desconocido: {estilo} (hay {', '.join(animar.ESTILOS)})")
    modelo, salida = Path(modelo), Path(salida)
    salida.mkdir(parents=True, exist_ok=True)
    avisar = aviso or (lambda *_: None)
    esc = E.cargar(modelo / "3d" / "escena")
    pixel = read_json(modelo / "estado.json").get("modo") == "pixel"
    if tam is None:                                                     # pintado y 3D: al doble de la referencia; píxel art: nativo
        k_res = 1 if pixel else max(1, min(2, 1000 // esc.cam.size[1]))
        tam = (esc.cam.size[0] * k_res, esc.cam.size[1] * k_res)
    conf = animar.ESTILOS[estilo]
    cada = int(conf.get("sostener", 1))
    movimientos = list(movimientos)
    if video is not None:
        movimientos = ["video"]
    informe: dict = {"estilo": estilo, "clips": {}}
    secuencias: dict = {}                                              # lo que se entrega al juego (GLB animado y hoja de sprites)
    sombra = suelo.preparar(esc)                                       # la sombra de contacto de la referencia, que acompañe a los pies
    for m_i, mov in enumerate(movimientos):
        avisar(f"prueba 3: animando «{mov}» ({estilo})")
        if mov == "video":
            seq = animar.movimiento_de_video(esc, animar.leer_video(video))
        else:
            seq = animar.cuadros_de(esc, mov, segundos)
        indices = [(k // cada) * cada for k in range(len(seq))]
        unicos = sorted(set(indices))
        posadas = animar.posados(esc, [seq[k] for k in unicos])
        aplastes = None
        if conf.get("aplastar"):
            aplastes = animar.factores_cartoon(len(seq), conf["aplastar"])
            posadas = [animar._aplastar(p, aplastes[k]) for p, k in zip(posadas, unicos)]
        de_indice = {k: p for k, p in zip(unicos, posadas)}
        escenas = [de_indice[k] for k in indices]
        orb = orbita if m_i == 0 and len(movimientos) > 1 and mov != "caminar" else None
        cams = animar.camaras_de(esc, escenas, giro=giro, tam=tam, orbita=orb)
        cams = [cams[k] for k in indices]                               # un dibujo sostenido es el mismo dibujo, misma cámara
        luz_clip = luz if m_i == len(movimientos) - 1 and len(movimientos) > 1 else None
        lejos = max(float(np.asarray(p.informe.get("raiz", (0, 0, 0)))[2]) for p in escenas)
        piso = animar.piso_extendido(esc, cams[0].dist + max(0.0, lejos) + 2.0, tex=sombra["tex"] if sombra else None) if lejos > 0.5 else []
        for dim in dimensiones:
            u_escenas, u_cams = [escenas[k] for k in unicos], [cams[k] for k in unicos]
            if dim == "3d2d":
                u_imgs = animar.dibujar_cuadros(esc, u_escenas, u_cams, fondo_extra=piso, luz=luz_clip, sombra=sombra,
                                                ss=1 if pixel else (2 if tam[1] > esc.cam.size[1] else 3))
            elif dim == "2d":
                u_imgs = _cuadros_pintados(u_escenas, u_cams, piso, luz_clip, modelo, sombra)
            elif dim == "3d":
                u_imgs = _cuadros_3d(esc, modelo, u_escenas, u_cams, piso, luz_clip, salida / "blender" / f"{mov}", muestras)
                if u_imgs is None:
                    informe["clips"][f"{mov}_{dim}"] = {"omitido": "no hay modelo 3D con texturas físicas o Blender"}
                    continue
            else:
                raise UserError(f"dimensión desconocida: {dim}")
            por_indice = dict(zip(unicos, u_imgs))
            imgs = [por_indice[k] for k in indices]
            prioridad = {"2d": 3, "3d2d": 2, "3d": 1}[dim]                   # los sprites salen del dibujo más propio del estilo
            if prioridad > secuencias.get(mov, {}).get("prioridad", 0):
                secuencias[mov] = {"prioridad": prioridad, "escenas": escenas, "camaras": cams, "imagenes": imgs, "indices": indices, "cada": cada,
                                   "aplastes": aplastes}
            if conf.get("brillos"):                                         # los brillos van sobre el dibujo ya hecho, en cualquier dimensión
                imgs = [animar.brillos_en(x, p, cam, k) for k, (x, p, cam) in enumerate(zip(imgs, escenas, cams))]
            control = animar.controlar(esc, escenas, cams, imgs, sostener=cada, aplastes=aplastes)
            visto = animar.reconocer_estilo(imgs)
            control["puertas"]["estilo_pedido"] = visto.get("estilo") == estilo
            control["ok"] = all(control["puertas"].values())
            clip = animar.guardar_clip(imgs, salida, f"{mov}_{dim}", ampliar=max(1, 840 // tam[1]) if pixel else 1)
            _hoja_de_cuadros(imgs, salida / f"{mov}_{dim}_cuadros.png")
            informe["clips"][f"{mov}_{dim}"] = {"ok": control["ok"], "control": control, "estilo_visto": visto, "cuadros": len(imgs), **clip,
                                                "camara": "gira" if orb else ("acompaña" if mov == "caminar" else "fija"), "luz": luz_clip or "la suya"}
    informe["ok"] = all(c.get("ok", True) for c in informe["clips"].values()) and any("ok" in c for c in informe["clips"].values())
    if juego and secuencias:
        avisar("prueba 3: preparando la entrega para el juego (Godot)")
        informe["juego"] = entregar_al_juego(modelo, esc, salida / "juego", secuencias, tam=tam, pixel=pixel)
        prueba = informe["juego"]["godot"]
        if prueba.get("probado"):
            informe["ok"] = informe["ok"] and prueba["ok"]
    write_json(salida / "animacion.json", informe)
    return informe


def entregar_al_juego(modelo: Path, esc, salida: Path, secuencias: dict, *, tam: tuple, pixel: bool) -> dict:
    """GLB con esqueleto, animaciones, enchufes y física; hoja de sprites; y la batería GdUnit4 en Godot. Mide cuánto difiere el esqueleto solo
    (lo que hace Godot en tiempo real) de los cuadros de Kernel (que además acomodan la ropa)."""
    salida.mkdir(parents=True, exist_ok=True)
    fis = fisica.descripcion(esc)
    limpias = animar.limpiador(esc)
    anims, lbs = [], []
    for mov, sec in secuencias.items():
        anims.append(glb.animacion_de(esc, sec["escenas"], mov, animar.FPS, interpolacion="STEP" if sec["cada"] > 1 else "LINEAR", aplastes=sec["aplastes"]))
        if sec["aplastes"] is None:
            for p_ in sec["escenas"][::max(1, len(sec["escenas"]) // 6)]:
                q = posar.aplicar(esc, np.asarray(p_.informe["M"]))
                lbs += [np.linalg.norm(a.V - b.V, axis=1) for a, b in zip(q.mallas, p_.mallas) if "bi" in a.extra]
    base = posar.Escena(esc.cam, limpias(esc), esc.huesos, esc.informe)
    res = {"glb": glb.exportar(base, salida / "personaje.glb", sin_luces=True, animaciones=anims, fondo=False, enchufes=fis["enchufes"],
                               extras={"fisica": fis})}
    if (modelo / "3d" / "escena_3d").exists():
        e3 = E.cargar(modelo / "3d" / "escena_3d")
        res["glb_pbr"] = glb.exportar(posar.Escena(e3.cam, bordes_limpios(e3.mallas), esc.huesos, esc.informe), salida / "personaje_pbr.glb",
                                      sin_luces=False, animaciones=anims, fondo=False, enchufes=fis["enchufes"], extras={"fisica": fis})
    if lbs:
        d = np.concatenate(lbs) * glb.ESCALA * 100.0
        res["esqueleto_solo_vs_cuadros_cm"] = {"media": round(float(d.mean()), 2), "p99": round(float(np.percentile(d, 99)), 2)}
    cuadros = {}
    for mov, sec in secuencias.items():
        hechos: dict = {}
        fila = []
        for k, p_, cam, img in zip(sec["indices"], sec["escenas"], sec["camaras"], sec["imagenes"]):
            if k not in hechos:
                hechos[k] = sprites.recortar(limpias(p_), cam, img, ss=1 if pixel else 3)
            fila.append((k, hechos[k]))
        cuadros[mov] = fila
    h2d = sprites.hoja(cuadros, salida / "hoja_sprites.png", fps=animar.FPS, escala=min(1.0, esc.cam.size[1] / tam[1]), pixel=pixel)
    write_json(salida / "fisica.json", fis)
    proyecto = godot_juego.proyecto(salida / "godot", salida / "personaje.glb", godot_juego.datos_para_godot(esc, fis, anims, h2d or None),
                                    hoja_png=salida / "hoja_sprites.png" if h2d else None)
    res["proyecto_godot"] = str(proyecto)
    res["godot"] = godot_juego.probar(proyecto)
    write_json(salida / "entrega.json", res)
    return res


def _cuadros_pintados(escenas: list, camaras: list, piso: list, luz: str | None, modelo: Path, sombra: dict | None = None) -> list:
    """2D: cada cuadro se pinta a pincel mirando la vista del propio modelo (como la prueba 2)."""
    modo = read_json(modelo / "estado.json").get("modo", "pintado")
    paleta = None
    if modo == "pixel":
        with Image.open(modelo / "entrega" / "resultado.png") as im:
            paleta = np.concatenate([np.asarray(im.convert("RGB")).reshape(-1, 3), np.array([prueba2.FONDO])])

    def vista(k: int) -> dict:
        p, cam = escenas[k], camaras[k]
        mallas = bordes_limpios(p.mallas) + piso
        if luz:
            mallas = animar._tenir(mallas, animar.LUCES[luz])
        img, figura, partes, z = prueba2.vista_con_partes(posar.Escena(p.cam, mallas, p.huesos, p.informe), cam, ss=1 if modo == "pixel" else 3,
                                                          sombra=sombra)
        return {"img": img, "figura": figura, "partes": partes, "z": z, "modo": modo, "paleta": paleta}

    return lote.repartir(lote.pintar_uno, animar.en_paralelo(vista, len(escenas)))


def _cuadros_3d(esc, modelo: Path, escenas: list, camaras: list, piso: list, luz: str | None, carpeta: Path, muestras: int):
    from ..pro3d import blender
    carpeta3 = modelo / "3d" / "escena_3d"
    if not blender.find() or not carpeta3.exists():
        return None
    base = E.cargar(carpeta3)
    limpio = suelo.preparar(base)                                        # la sombra pintada se borra y después se pone donde pisan
    texturas = {m.nombre: m for m in suelo.poner(limpio, base.mallas)}
    lz = dict(read_json(modelo / "3d" / "informe_3d.json")["variantes"]["3d"]["luz"])
    if luz == "atardecer":
        lz.update({"color": [1.0, 0.72, 0.5], "direccion": [lz["direccion"][0] * 2.0 + 0.6, lz["direccion"][1] * 0.6, lz["direccion"][2]]})
    elif luz == "noche":
        lz.update({"color": [0.55, 0.65, 1.0], "sol": lz["sol"] * 0.55, "ambiente": lz["ambiente"] * 0.7})
    cuadros = []
    for p in escenas:
        mallas = [R.Malla(m.V, m.F, m.UV, texturas[m.nombre].tex, m.nombre, texturas[m.nombre].extra) if m.nombre in texturas else m
                  for m in p.mallas]
        cuadros.append(bordes_limpios(mallas) + piso)
    imgs = pbr.renderizar(cuadros[0], camaras, lz, carpeta, muestras=muestras, cuadros=cuadros)
    if not limpio or not limpio["fuerza"]:
        return imgs

    def con_sombra(k: int):                                              # el piso no recibe luz (la trae pintada): la sombra de contacto va aparte
        _, buf = R.dibujar(cuadros[k], camaras[k], ss=2, fondo=prueba2.FONDO, buffers=True)
        return suelo.sombrear(imgs[k], buf, camaras[k], cuadros[k], limpio, escenas[k])

    return animar.en_paralelo(con_sombra, len(imgs))


def _hoja_de_cuadros(imgs: list, ruta: Path, n: int = 8) -> None:
    elegidos = [imgs[int(round(i * (len(imgs) - 1) / (n - 1)))] for i in range(n)]
    Image.fromarray(np.concatenate(elegidos, 1)).save(ruta)


def prueba3(run, *, salida=None, cerebro=None, ojos: bool = True, variantes=("3d2d",), dimensiones=None, estilo: str = "natural",
            movimientos=animar.MOVIMIENTOS, video=None, veces: int = REPETICIONES, reentrenar: bool = True, aviso=None, **mas) -> dict:
    """Las dos partes seguidas. `variantes` que se regeneran ("3d2d", "3d"); `dimensiones` que se animan (por defecto, las mismas)."""
    run = Path(run)
    salida = Path(salida or run / "prueba3")
    salida.mkdir(parents=True, exist_ok=True)
    g = compuerta(run, salida / "desde_cero", cerebro=cerebro, ojos=ojos, variantes=variantes, veces=veces, reentrenar=reentrenar, aviso=aviso)
    informe = {"desde_cero": g, "ok": False}
    if g["ok"]:
        informe["animacion"] = animar_modelo(g["carpeta"], salida / "animacion", movimientos=movimientos, estilo=estilo,
                                             dimensiones=dimensiones or variantes, video=video, aviso=aviso, **mas)
        informe["ok"] = informe["animacion"]["ok"]
    write_json(salida / "informe.json", informe)
    return informe
