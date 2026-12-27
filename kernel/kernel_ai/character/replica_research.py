"""«Investigar» en cada réplica (regla 5 de Kernel: cada corrida busca y lo muestra). Compartido por el trabajo `replica` del servidor y por `kernel replica`."""
from __future__ import annotations

from pathlib import Path


def _idioma(home) -> str:
    """El idioma configurado en la app (el mismo `settings.json` del servidor); «es» si no hay."""
    from ..core import jsonio
    try:
        return str(jsonio.read_json(Path(home) / "settings.json").get("lang") or "es")
    except (OSError, ValueError, AttributeError):
        return "es"


def investigar(nombre_o_ruta, rep: dict, *, kind: str, por_nombre: bool = False, check=None) -> dict:
    """Consultas armadas con lo MEDIDO (pixel o pintada y la paleta); el nombre solo si la persona lo permite (`por_nombre`); nunca rutas ni correo. Nunca lanza (salvo la cancelación): si no hay red o
    falla, queda dicho en `status: "error"` y en `lines`, y la réplica sigue."""
    from ..core import paths as _paths
    from ..research import investigate as INV

    nombre = Path(str(nombre_o_ruta)).stem if por_nombre else ""
    pal = rep.get("palette")
    pal = pal if isinstance(pal, (list, tuple)) else []
    own = [c if isinstance(c, str) else (c.get("hex", "") if isinstance(c, dict) else "") for c in pal]
    own = [c for c in own if isinstance(c, str) and c.startswith("#")][:8]
    try:
        qs = INV.queries_for(kind="pixel" if kind == "pixel" else "painted", name=nombre, by_name=bool(por_nombre), lang=_idioma(_paths.home()))
        res = dict(INV.investigate(_paths.home(), qs, own_palette=own, check=check))
    except Exception as e:   # noqa: BLE001
        if type(e).__name__ == "Cancelled":
            raise
        res = {"status": "error", "queries": [], "sources": [], "findings": [], "n_findings": 0, "lines": [f"La investigación falló ({type(e).__name__}); la réplica sigue con lo que Kernel ya sabe."], "pixels_saved": False}
    res["por_nombre"] = bool(por_nombre)
    return res
