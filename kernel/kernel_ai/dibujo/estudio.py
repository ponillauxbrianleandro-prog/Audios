"""El estudio de retrato de la Academia: de una referencia y un pedido en palabras a una ficha que mide cada vez más parecido.

1) ajusta rasgos, expresión, cabeza y cámara a los puntos de la cara medidos; 2) mejora solo pelo, luz, color y ropa; 3) entrega el render final y el lado
a lado. La corrida queda en la Academia y la mejora continua puede retomarla cuando la app está libre."""
from __future__ import annotations

import shutil
import time
from pathlib import Path

from ..core import paths
from ..core.jsonio import read_json, write_json
from . import ajuste, calidad, ficha, mejorar


def _anotar(c: Path, **k) -> dict:
    p = c / "estado.json"
    e = read_json(p) if p.is_file() else {"version": 1, "modo": "retrato", "historia": [], "estado": "en_curso", "nivel": 0}
    e.update(k)
    write_json(p, e)
    return e


def entregar(carpeta, referencia, *, muestras: int = 96) -> dict:
    """El render final de la mejor ficha encontrada, con su lado a lado y sus cifras."""
    c = Path(carpeta)
    m = read_json(c / "mejora" / "mejora.json")
    r = calidad.evaluar(m["ficha"], referencia, c, muestras=muestras)
    write_json(c / "ficha.json", m["ficha"])
    e = _anotar(c, estado="listo")
    e["historia"].append({"vuelta": len(e["historia"]) + 1, "nombre": "retrato final", "parecido_pct": r["parecido"], "segundos": 0})
    write_json(c / "estado.json", e)
    return r


def estudiar(referencia, texto: str, carpeta, *, minutos: float = 20.0, muestras: int = 96, aviso=None, revisar=None) -> dict:
    avisar, seguir = aviso or (lambda *_: None), revisar or (lambda: None)
    c = Path(carpeta)
    c.mkdir(parents=True, exist_ok=True)
    _anotar(c, referencia=str(referencia), pedido=texto, estado="en_curso")
    t0 = time.time()
    if not (c / "mejora" / "mejora.json").is_file():
        f = ficha.desde_texto(texto)
        seguir()
        a = ajuste.contra_referencia(f, referencia, c / "ajuste", vueltas=2, avisar=lambda _p, m: avisar(m))
        base = a["ficha"]
        e = _anotar(c)
        e["historia"] += [{"vuelta": h["vuelta"], "nombre": "ajuste de la cara", "parecido_pct": h["parecido"], "segundos": 0} for h in a["historia"]]
        write_json(c / "estado.json", e)
    else:
        base = read_json(c / "mejora" / "mejora.json")["ficha"]
    seguir()
    m = mejorar.mejorar(base, referencia, c / "mejora", minutos=minutos, avisar=avisar, seguir=seguir)
    r = entregar(c, referencia, muestras=muestras)
    for sobra in (c / "ajuste").glob("vuelta-*"):
        shutil.rmtree(sobra, ignore_errors=True)
    avisar(f"Retrato listo: parecido {r['parecido']}")
    return {"corrida": c.name, "parecido": r["parecido"], "partes": r["partes"], "cambios": len(m["cambios"]), "segundos": round(time.time() - t0)}


def ultimo() -> Path | None:
    """La corrida de retrato más reciente cuya referencia todavía está."""
    base = paths.sub("academia")
    for p in sorted(base.glob("*/estado.json"), key=lambda x: x.stat().st_mtime, reverse=True):
        try:
            e = read_json(p)
        except (OSError, ValueError):
            continue
        if e.get("modo") == "retrato" and Path(e.get("referencia", "")).is_file() and (p.parent / "mejora" / "mejora.json").is_file():
            return p.parent
    return None


def seguir_mejorando(*, renders: int = 4, revisar=None) -> dict | None:
    """Un turno de la mejora continua sobre el último retrato: pocos renders y, si subió, se vuelve a entregar."""
    c = ultimo()
    if c is None:
        return None
    ref = read_json(c / "estado.json")["referencia"]
    antes = read_json(c / "mejora" / "mejora.json")["parecido"]
    m = mejorar.mejorar({}, ref, c / "mejora", minutos=30, renders=renders, seguir=revisar)
    if m["parecido"] > antes:
        entregar(c, ref, muestras=48)
    return {"corrida": c.name, "antes": antes, "despues": m["parecido"]}


__all__ = ["entregar", "estudiar", "seguir_mejorando", "ultimo"]
