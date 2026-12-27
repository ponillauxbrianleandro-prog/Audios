"""Salud de cada fuente de búsqueda: qué pasó la ÚLTIMA vez que se la consultó de verdad.

No se inventa nada: solo se guarda lo que se midió en una búsqueda real (o en «Probar el buscador»): cuándo fue, si anduvo, cuántos resultados dio y, si falló, por qué
(la fuente prohíbe el pedido en su robots.txt, limita los pedidos, está caída…). Con eso la pantalla «Qué sabe hacer Kernel» puede decir la verdad de cada fuente en vez de
prometer lo que nadie comprobó. Archivo: `research_health.json` en la carpeta de datos de la persona (sin consultas, sin datos personales: fuente, fecha, estado)."""
from __future__ import annotations

import time

from ..core import jsonio

FILE = "research_health.json"
STATES = {"ok": "anda", "blocked": "la fuente no lo permite", "limited": "la fuente limita los pedidos", "down": "no respondió bien", "never": "todavía no se probó"}
KIND_STATE = {"robots": "blocked", "forbidden": "blocked", "rate_limited": "limited", "network": "down", "http": "down", "not_found": "down", "too_large": "down",
              "content_type": "down", "scheme": "down", "internal_host": "down"}


def _path(home):
    from pathlib import Path
    return Path(home) / FILE


def load(home) -> dict:
    try:
        d = jsonio.read_json(_path(home))
        return d if isinstance(d, dict) else {}
    except Exception:   # noqa: BLE001 — un archivo ausente o roto es «nunca se probó»
        return {}


def record(home, source: str, *, ok: bool, kind: str = "", detail: str = "", n: int = 0, now: float | None = None) -> dict:
    """Anota el resultado de consultar `source`. `kind` es el tipo de error de `FetchError` cuando falló."""
    d = load(home)
    t = time.time() if now is None else now
    d[source] = {"state": "ok" if ok else KIND_STATE.get(kind, "down"), "kind": "" if ok else kind, "detail": (detail or "")[:200], "results": int(n),
                 "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t)), "ts": t}
    jsonio.write_json(_path(home), d)
    return d[source]


def record_search(home, sources, errors: dict, cands: list, now: float | None = None) -> None:
    """Anota una búsqueda completa: cada fuente consultada, con su error (`errors` = {fuente: «tipo: mensaje»}) o con cuántos candidatos dio."""
    for s in sources:
        if s in errors:
            kind, _, msg = str(errors[s]).partition(":")
            record(home, s, ok=False, kind=kind.strip(), detail=msg.strip(), now=now)
        else:
            record(home, s, ok=True, n=sum(1 for c in cands if getattr(c, "source", None) == s), now=now)


def summary(home, sources) -> dict:
    """{fuente: {state, label, at, detail, results}} con «never» para las que nunca se probaron."""
    d = load(home)
    out = {}
    for s in sources:
        r = d.get(s)
        if not r:
            out[s] = {"state": "never", "label": STATES["never"], "at": None, "detail": "", "results": 0}
        else:
            out[s] = {"state": r.get("state", "down"), "label": STATES.get(r.get("state"), "?"), "at": r.get("at"), "detail": r.get("detail", ""), "results": r.get("results", 0),
                      "kind": r.get("kind", "")}
    return out
