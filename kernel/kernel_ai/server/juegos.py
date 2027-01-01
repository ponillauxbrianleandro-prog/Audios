"""Las operaciones de los proyectos de juego para la interfaz. Todo error de la persona sale como `ValueError` (400)."""
from __future__ import annotations

import mimetypes
from pathlib import Path

from ..core import jsonio
from ..proyecto.memoria import Proyecto


def _p(gid: str) -> Proyecto:
    return Proyecto.abrir(gid)


def listar() -> dict:
    return {"juegos": Proyecto.listar()}


def crear(body: dict) -> dict:
    p = Proyecto.crear(str(body.get("title") or ""), str(body.get("mode") or "guiado"))
    return p.leer("manifest")


def ver(gid: str, lang: str) -> dict:
    p = _p(gid)
    res = p.resumen()
    rev = res["manifest"]["revision"]
    v = p.carpeta / "juego" / f"r{rev}" / "verificacion.json"
    juego = None
    if (p.carpeta / "juego" / f"juego-r{rev}.zip").is_file():
        juego = {"revision": rev, "probado": v.is_file(), "pasa": bool(v.is_file() and jsonio.read_json(v).get("ok"))}
    from ..juegos import recetas
    nombre = 1 if lang == "en" else 0
    aprendido = [v[nombre] for e, v in recetas.EFECTOS.items() if recetas.sabida(e)]          # lo que ya aprendió probando (sirve para todos los juegos)
    hoja = p.carpeta / "hoja"
    from ..proyecto import bloques
    return {**res, "palabras": bloques.vista(lang), "recuperar": p.recuperar()[-100:], "hoja": [n for n in ("hoja.png", "siluetas.png", "retrato.png") if (hoja / n).is_file()], "secciones": p.secciones(lang), "requisitos": p.leer("requisitos"), "juego": juego, "aprendido": aprendido}


def actuar(gid: str, accion: str, body: dict) -> dict:
    p = _p(gid)
    if accion == "block":
        return p.bloque(str(body.get("word") or ""), str(body.get("text") or ""), body.get("images") or [])
    if accion == "all":
        return p.todo(str(body.get("text") or ""))
    if accion == "ref":
        return p.corregir_referencia(int(body.get("number") or 0), body)
    if accion == "say":
        return p.decir(str(body.get("text") or ""), body.get("section") or None)
    if accion == "fix":
        texto = body.get("text")
        return p.corregir(str(body.get("id")), None if texto is None else str(texto))
    if accion == "section":
        p.marcar_seccion(str(body.get("id")), str(body.get("state")))
        return {"ok": True}
    if accion == "decision":
        return p.responder_decision(str(body.get("id")), bool(body.get("accept")))
    if accion == "complete":
        p.completar()
        return {"ok": True}
    if accion == "reopen":
        p.reabrir(str(body.get("why") or "pedido de la persona"))
        return {"ok": True}
    raise ValueError(f"acción desconocida: {accion}")


def descarga(gid: str, revision: int) -> Path:
    ruta = _p(gid).carpeta / "juego" / f"juego-r{int(revision)}.zip"
    if not ruta.is_file():
        raise FileNotFoundError(ruta.name)
    return ruta


def imagen_hoja(gid: str, nombre: str) -> Path:
    ruta = _p(gid).carpeta / "hoja" / nombre
    if nombre not in ("hoja.png", "siluetas.png", "retrato.png") or not ruta.is_file():
        raise FileNotFoundError(nombre)
    return ruta


def adjuntar(gid: str, nombre: str, datos: bytes) -> dict:
    return _p(gid).adjuntar(nombre, datos)


def archivo(gid: str, numero: int) -> tuple[Path, str]:
    p = _p(gid)
    r = next((x for x in p.leer("referencias") if x["numero"] == numero and x["archivo"]), None)
    if r is None:
        raise FileNotFoundError(numero)
    ruta = p.carpeta / "adjuntos" / r["archivo"]
    tipo = mimetypes.guess_type(ruta.name)[0] or "application/octet-stream"
    return ruta, tipo
