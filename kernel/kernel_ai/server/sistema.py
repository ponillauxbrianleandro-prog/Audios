"""El apartado «Sistema» en la app."""
from __future__ import annotations

from .. import sistema
from ..core.errors import UserError


def listar() -> dict:
    from ..proyecto.memoria import Proyecto
    return {"disenos": sistema.listar()[:50], "juegos": [{"id": j["id"], "titulo": j["titulo"]} for j in Proyecto.listar()],
            "conceptos": {k: {"es": v[0], "en": v[1]} for k, v in sistema.CONCEPTOS.items()},
            "mecanicas": {k: {"es": v[0], "en": v[1]} for k, v in sistema._mecanicas().items()}}


def actuar(accion: str, body: dict) -> dict:
    if accion == "buscar":
        return sistema.buscar(str(body.get("game", "")), lang=str(body.get("lang", "es"))[:2])
    if accion == "analizar":
        return sistema.analizar(str(body.get("text", "")))
    if accion == "disenar":
        entradas = [e for e in (body.get("entries") or []) if isinstance(e, dict)][:20]
        return sistema.disenar(str(body.get("name", "")), entradas, agregar=str(body.get("add", "")), recuperar=str(body.get("recover", "")))
    if accion == "aplicar":
        from ..proyecto.memoria import Proyecto
        try:
            return sistema.aplicar(str(body.get("design", "")), Proyecto.abrir(str(body.get("game", ""))))
        except ValueError as e:
            raise UserError(str(e)) from e
    raise UserError(f"acción desconocida: {accion}")
