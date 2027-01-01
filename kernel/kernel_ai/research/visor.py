"""El visor de video del teléfono: la persona mira un video en un sitio seguro dentro de la app y toma cuadros de SU pantalla. De cada cuadro se miden los rasgos
(paleta, luz, composición) y se anotan en la libreta con la dirección de donde salió; el cuadro no se guarda."""
from __future__ import annotations

import time
from pathlib import Path

from ..core import jsonio
from . import aprender, confiables
from .images import analyze_bytes


def permitido(url: str, home=None) -> bool:
    return bool(confiables.revisar(url, home)["ok"])


def anotar(home, url: str, imagen: bytes) -> dict:
    """-> {"nueva": bool, "motivo", "ficha"}. Lanza si la dirección no es de un sitio seguro."""
    sitio = confiables.exigir(url, home, automatico=False)          # lo está mirando la persona: valen también los sitios de «visor»
    h = aprender.huella(imagen)
    d = aprender.libreta(home)
    if aprender.es_copia(h, [int(f["huella"]) for f in d["fichas"] if f.get("huella")]):
        return {"nueva": False, "motivo": "cuadro casi igual a uno ya anotado", "ficha": None}
    if bin(h).count("1") < 3:
        return {"nueva": False, "motivo": "cuadro liso (¿video protegido o todavía sin cargar?)", "ficha": None}
    r = analyze_bytes(imagen)["features"]
    ficha = {"tipo": "cuadro de video", "url": url, "fuente": sitio["sitio"], "licencia": "sin verificar: solo rasgos medidos", "fecha": time.strftime("%Y-%m-%d", time.gmtime()),
             "huella": str(h), "paleta": r["palette"], "luz": r["lighting"], "composicion": r["composition"], "estilo": r["style_guess"]["label"]}
    d["fichas"] = (d["fichas"] + [ficha])[-aprender.MAX_FICHAS:]
    Path(home).mkdir(parents=True, exist_ok=True)
    jsonio.write_json(Path(home) / aprender.LIBRETA, d)
    return {"nueva": True, "motivo": "anotado", "ficha": ficha}
