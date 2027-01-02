"""Crea el juego de un proyecto: diseña, escribe el Godot, lo juega el robot y, solo si pasa, anota la evidencia en el proyecto."""
from __future__ import annotations

import hashlib
import json
import re
import shutil
from pathlib import Path

from ..core import jsonio
from ..game import godot_project as GP
from ..game.spec import GameSpec
from ..proyecto.memoria import Proyecto
from . import disenar as D
from . import recetas
from ..lengua.glosario import plano
from .componer import escribir
from .tramos import MECANICAS

INTENTOS = 3


def pide_3d(textos: list[str]) -> bool:
    t = plano(" ".join(textos))
    return bool(re.search(r"\b(3d|tercera persona|third person)\b", t))


def crear_3d(p: Proyecto, textos: list[str], *, progress, probar: bool = True, quick: bool = False) -> dict:
    """Aventura 3D en tercera persona: la isla que Kernel ya genera y prueba, con el protagonista dibujado y con esqueleto."""
    from ..dibujo import modelo
    from ..dibujo.ficha import desde_texto
    from . import mundo

    man = p.leer("manifest")
    carpeta = p.carpeta / "juego" / f"r{man['revision']}"
    if carpeta.exists():
        p.punto_de_control("antes de rehacer el juego")
        shutil.rmtree(carpeta)
    carpeta.parent.mkdir(parents=True, exist_ok=True)
    pedido = [r.get("texto", "") for r in p.leer("requisitos") if r.get("area") == "personaje" and r.get("estado") == "vigente"]
    hoja = p.carpeta / "hoja" / "ficha.json"
    # si ya hay una hoja aprobada, el juego usa exactamente ese personaje
    ficha = jsonio.read_json(hoja) if hoja.is_file() else desde_texto(". ".join(pedido or textos))
    semilla = int(hashlib.sha256(" ".join(textos).encode("utf-8")).hexdigest()[:6], 16)
    spec = GameSpec(name=man["titulo"][:60], platform="godot-pc", seed=semilla)
    rep = GP.export_project(spec, None, carpeta, mode="explore3d", dimension="3d", quick=quick, progress=lambda f, m: progress(0.6 * f, m))
    escenario = None
    if not mundo.pide_dibujo_animado(textos):
        progress(0.6, "Sembrando el mundo: árboles, pasto, rocas, cielo…")
        escenario = mundo.vestir(carpeta, textos, semilla=semilla % 1000, progress=lambda f, m: progress(0.6 + 0.02 * f, m))
    progress(0.62, "Armando al protagonista con esqueleto y animaciones…")
    heroe = modelo.exportar(ficha, carpeta / "art" / "hero.glb")
    v = None
    if probar:
        progress(0.7, "El robot juega la isla…")
        v = GP.verify(carpeta, probe_colors=False)
        jsonio.write_json(carpeta / "verificacion.json", v)
    res = {"aprendidas": [], "sin_aprender": {}, "carpeta": str(carpeta), "diseno": {"dimension": "3d", "semilla": semilla}, "niveles": rep["levels"], "mecanicas": [],
           "heroe": heroe, "mundo": escenario, "probado": False, "pasa": False, "intentos": []}
    if v is not None:
        res.update(probado=v["ok"] is not None, pasa=bool(v["ok"]), verificacion={k: s["status"] for k, s in v["steps"].items()})
        if res["pasa"]:
            rel = (carpeta / "verificacion.json").relative_to(p.carpeta).as_posix()
            for c in ("contenido", "abre_en_godot", "pruebas"):
                p.criterio(c, rel)
    zip_ = shutil.make_archive(str(carpeta.parent / f"juego-r{man['revision']}"), "zip", carpeta)
    res["zip"] = Path(zip_).relative_to(p.carpeta).as_posix()
    progress(1.0, "Listo")
    return res


def crear_supervivencia(p: Proyecto, textos: list[str], *, progress, probar: bool = True) -> dict:
    """Supervivencia y disparos en 3D («La Raíz»): personaje, animales, armas, sonidos, historia y mundo hechos por Kernel y jugados por el robot."""
    from ..dibujo.ficha import desde_texto
    from . import supervivencia

    man = p.leer("manifest")
    carpeta = p.carpeta / "juego" / f"r{man['revision']}"
    if carpeta.exists():
        p.punto_de_control("antes de rehacer el juego")
        shutil.rmtree(carpeta)
    carpeta.parent.mkdir(parents=True, exist_ok=True)
    pedido = [r.get("texto", "") for r in p.leer("requisitos") if r.get("area") == "personaje" and r.get("estado") == "vigente"]
    hoja = p.carpeta / "hoja" / "ficha.json"
    ficha = jsonio.read_json(hoja) if hoja.is_file() else desde_texto(". ".join(pedido)) if pedido else None
    semilla = int(hashlib.sha256(" ".join(textos).encode("utf-8")).hexdigest()[:4], 16)
    rep = supervivencia.escribir(carpeta, ficha=ficha, semilla=semilla, progress=lambda f, m: progress(0.75 * f, m))
    res = {"aprendidas": [], "sin_aprender": {}, "carpeta": str(carpeta), "diseno": {"dimension": "3d", "genero": "supervivencia", "semilla": semilla},
           "niveles": rep["capitulos"], "mecanicas": ["disparar", "apuntar", "recargar", "curar", "mejorar armas", "manada", "transformación"], "heroe": rep["heroe"],
           "probado": False, "pasa": False, "intentos": []}
    if probar:
        v = supervivencia.verificar(carpeta, progress=lambda f, m: progress(0.75 + 0.22 * f, m))
        jsonio.write_json(carpeta / "verificacion.json", v)
        res.update(probado=v["ok"] is not None, pasa=bool(v["ok"]), verificacion={k: s["status"] for k, s in v["steps"].items()})
        if res["pasa"]:
            rel = (carpeta / "verificacion.json").relative_to(p.carpeta).as_posix()
            for c in ("contenido", "abre_en_godot", "pruebas"):
                p.criterio(c, rel)
    zip_ = shutil.make_archive(str(carpeta.parent / f"juego-r{man['revision']}"), "zip", carpeta)
    res["zip"] = Path(zip_).relative_to(p.carpeta).as_posix()
    progress(1.0, "Listo")
    return res


def crear(p: Proyecto, *, progress=None, probar: bool = True, quick: bool = False) -> dict:
    P = progress or (lambda f, m: None)
    man = p.leer("manifest")
    textos = [r["texto"] for r in p.leer("requisitos") if r["estado"] == "vigente"]
    if not textos:
        raise ValueError("contame primero algo del juego")
    from . import supervivencia

    if supervivencia.pide_supervivencia(textos):
        return crear_supervivencia(p, textos, progress=P, probar=probar)
    if pide_3d(textos):
        return crear_3d(p, textos, progress=P, probar=probar, quick=quick)
    decisiones = p.leer("decisiones")
    # la semilla sale solo del pedido: rechazar una propuesta no rehace todo lo demás
    rechazadas = [d["mecanica"] for d in decisiones if d.get("mecanica") and d["estado"] == "rechazada"]
    diseno = D.disenar(textos, rechazadas=rechazadas)
    aprendidas, sin_aprender = [], {}
    for mid in [m for m in diseno["mecanicas"] if m in recetas.EFECTOS]:          # lo que todavía no sabe hacer, lo aprende antes de diseñar
        if recetas.sabida(mid):
            continue
        try:
            recetas.aprender(mid, progress=lambda f, m: P(0.02, m), palabra=diseno["pedidas"].get(mid, ""))
            aprendidas.append(mid)
        except recetas.NoAprendida as e:
            sin_aprender[mid] = str(e)
    if sin_aprender:                                                              # se dice, y el juego se arma sin lo que no pudo aprender
        diseno = D.disenar(textos, rechazadas=rechazadas, imposibles=list(sin_aprender))
    ya = {d.get("mecanica") for d in decisiones}
    for mid in diseno["propuestas"]:
        if mid not in ya:
            p.decidir(f"Sumar la mecánica «{MECANICAS[mid][0]}»", "no la pediste; hace falta para que el juego tenga variedad. Si la rechazás, rehago el juego sin ella", mecanica=mid)
    carpeta = p.carpeta / "juego" / f"r{man['revision']}"
    if carpeta.exists():
        p.punto_de_control("antes de rehacer el juego")
        shutil.rmtree(carpeta)
    carpeta.parent.mkdir(parents=True, exist_ok=True)
    spec = GameSpec(name=man["titulo"][:60], platform="godot-pc", seed=diseno["semilla"])
    intentos, v = [], None
    for intento in range(1, INTENTOS + 1):
        if carpeta.exists():
            shutil.rmtree(carpeta)
        rep = escribir(spec, D.niveles(diseno), carpeta, quick=quick, mundo=diseno["mundo"], progress=lambda f, m: P(0.5 * f, m))
        jsonio.write_json(carpeta / "diseno.json", diseno)
        if not probar:
            break
        P(0.6, f"El robot juega el juego completo (intento {intento})…")
        v = GP.verify(carpeta, probe_colors=False)
        jsonio.write_json(carpeta / "verificacion.json", v)
        informe = (v["steps"].get("selftest") or {}).get("report") or {}
        fallados = [l["level"] for l in informe.get("levels", []) if not l.get("won")]
        intentos.append({"intento": intento, "ok": v["ok"], "niveles_fallados": fallados})
        if v["ok"] is not False or not fallados:          # pasó, no hay con qué probar, o falla algo que rehacer un nivel no arregla
            break
        for n in fallados:                                # el motor vuelve al paso del error: se rehace ese nivel
            diseno["niveles"][int(n) - 1]["variante"] = intento
    res = {"aprendidas": aprendidas, "sin_aprender": sin_aprender, "carpeta": str(carpeta), "diseno": diseno, "niveles": rep["levels"], "mecanicas": rep["mechanics"], "probado": False, "pasa": False, "intentos": intentos}
    if v is not None:
        res.update(probado=v["ok"] is not None, pasa=bool(v["ok"]), verificacion={k: s["status"] for k, s in v["steps"].items()})
        if res["pasa"]:
            rel = (carpeta / "verificacion.json").relative_to(p.carpeta).as_posix()
            for c in ("mecanicas", "contenido", "abre_en_godot", "pruebas"):
                p.criterio(c, rel)
            for t in p.leer("tareas"):
                if t["area"] in ("mecanica", "entorno"):
                    p.avanzar(t["id"], "hecha", rel)
    zip_ = shutil.make_archive(str(carpeta.parent / f"juego-r{man['revision']}"), "zip", carpeta)
    res["zip"] = Path(zip_).relative_to(p.carpeta).as_posix()
    P(1.0, "Listo")
    return res
