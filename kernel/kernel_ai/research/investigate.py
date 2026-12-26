"""«Investigar»: el paso que abre TODA corrida (0.4). Busca referencias abiertas del personaje y del estilo (otras vistas, hojas de modelo, sprites, paleta, materiales), las
analiza EN MEMORIA y devuelve lo que encontró con su fuente, licencia, autoría y qué aportó, para mostrarlo en el procedimiento.

Reglas: solo fuentes con licencia abierta (CC0 / dominio público por defecto), cada fuente con su estado (anda, limitada, caída, bloqueada), si una falla se prueba otra, y
si no hay red se dice «sin red» (no se inventan hallazgos). Las consultas salen de lo MEDIDO (tipo de dibujo, prenda de cabeza, objetos) y, si la persona lo permite
(`por_nombre`), del nombre que ella le puso al personaje; nunca de su correo, rutas, enlaces ni otros datos. Ningún píxel se guarda: solo rasgos y procedencia."""
from __future__ import annotations

import re
import time
from pathlib import Path

from . import health as H
from . import images as RI
from . import sources as S
from .http import FetchError, Polite

DEFAULT_SOURCES = ("wikimedia", "openverse", "cleveland", "artic")
VIEW_WORDS = ("turnaround", "model sheet", "character sheet", "sprite sheet", "spritesheet", "back view", "side view", "front view", "vista", "sheet", "concept art")
HAT_WORDS = {"cowboy": "cowboy hat", "hat": "hat", "helmet": "helmet", "cap": "cap", "hood": "hood", "mask": "mask", "gasmask": "gas mask", "beret": "beret"}
_BAD = re.compile(r"(https?://\S+|www\.\S+|\S+@\S+|[\\/~:][\w./\\-]*)", re.I)


def clean_query(text: str, limit: int = 60) -> str:
    """Deja solo palabras (letras, números, espacios): sin enlaces, correos ni rutas."""
    t = _BAD.sub(" ", text or "")
    t = re.sub(r"[^\w\s-]", " ", t, flags=re.UNICODE)
    return re.sub(r"\s+", " ", t).strip()[:limit]


def queries_for(*, kind: str = "pixel", card: dict | None = None, name: str = "", text: str = "", by_name: bool = True, max_queries: int = 5) -> list[dict]:
    """-> [{q, why}]: de lo medido de la ficha y, si se permite, el nombre del personaje."""
    card = card or {}
    style = "pixel art" if kind == "pixel" else "painted character"
    hat = (card.get("hat") or {}).get("kind")
    hat = HAT_WORDS.get(str(hat), "") if hat and hat != "none" else ""
    gear = [g.get("kind") for g in card.get("gear", []) if isinstance(g, dict) and g.get("kind")]
    qs = [{"q": f"{style} character sprite sheet" if kind == "pixel" else "character turnaround model sheet", "why": "otras vistas y hojas de modelo del estilo"}]
    if hat:
        qs.append({"q": clean_query(f"{hat} {style} character"), "why": f"referencias de la prenda de cabeza que medí ({hat})"})
    if gear:
        qs.append({"q": clean_query(f"{gear[0]} {style} character"), "why": f"referencias del objeto que lleva ({gear[0]})"})
    nm = clean_query(name, 40)
    if by_name and nm:
        qs.append({"q": clean_query(f"{nm} character reference"), "why": "otras vistas del personaje por el nombre que le pusiste"})
    t = clean_query(text, 40)
    if t:
        qs.append({"q": t, "why": "lo que pediste"})
    seen, out = set(), []
    for q in qs:
        if q["q"] and q["q"].lower() not in seen:
            seen.add(q["q"].lower())
            out.append(q)
    return out[:max_queries]


def default_client() -> Polite:
    """Cliente cortés estándar (las pruebas lo reemplazan por uno con red falsa)."""
    return Polite(min_delay=1.0, timeout=15.0)


def classify(title: str) -> str:
    t = (title or "").lower()
    return "view" if any(w in t for w in VIEW_WORDS) else "reference"


def _palette_distance(a_hex: list, b_hex: list) -> float | None:
    """Distancia media (Oklab×100) de cada color de `b` al color más cercano de `a`."""
    import numpy as np
    from ..vision import color
    if not a_hex or not b_hex:
        return None
    A = color.rgb_to_oklab(np.array([color.hex_to_rgb(h) for h in a_hex], np.float32))
    B = color.rgb_to_oklab(np.array([color.hex_to_rgb(h) for h in b_hex], np.float32))
    d = np.sqrt(((B[:, None, :] - A[None, :, :]) ** 2).sum(-1)).min(1)
    return float(d.mean() * 100.0)


def investigate(home, queries: list, *, client: Polite | None = None, sources=DEFAULT_SOURCES, per_query: int = 4, analyze: int = 2, own_palette: list | None = None,
                public_domain_only: bool = False, check=None) -> dict:
    """Corre las consultas y arma el informe visible. Nunca lanza: lo que falla queda dicho."""
    t0 = time.time()
    client = client or default_client()
    src_state: dict = {s: {"source": s, "label": S_LABEL.get(s, s), "queries": 0, "found": 0, "error": ""} for s in sources}
    findings: list = []
    seen_urls: set = set()
    ran: list = []
    for q in queries:
        if check:
            check()
        cands: list = []
        errors: dict = {}
        for s in sources:                                        # si una fuente falla se pasa a la siguiente (la búsqueda por fuente ya aísla los errores)
            c, e = S.search(client, q["q"], (s,), per_query, public_domain_only=public_domain_only)
            cands += c
            errors.update(e)
            src_state[s]["queries"] += 1
            src_state[s]["found"] += len(c)
            if s in e:
                src_state[s]["error"] = e[s]
        try:
            H.record_search(home, tuple(sources), errors, cands)
        except Exception:   # noqa: BLE001 — la salud es un dato de cortesía
            pass
        ran.append({"q": q["q"], "why": q.get("why", ""), "found": len(cands), "errors": errors})
        for c in cands:
            if c.page_url in seen_urls or c.image_url in seen_urls:
                continue
            seen_urls.add(c.page_url or c.image_url)
            findings.append({"source": c.source, "title": c.title, "creator": c.creator, "license": c.license, "license_url": c.license_url, "page_url": c.page_url,
                             "kind": classify(c.title), "query": q["q"], "image_url": c.image_url})
    findings.sort(key=lambda f: (f["kind"] != "view", f["source"]))
    for f in findings[:analyze]:                                 # medir de verdad unas pocas (en memoria): paleta y estilo
        try:
            a = RI.analyze_image_url(client, f["image_url"], source={"source": f["source"], "title": f["title"], "license": f["license"]}, compact=True)
        except FetchError as e:
            f["analysis_error"] = e.kind
            continue
        feat = a["features"]
        f["palette"] = [x["hex"] for x in feat["palette"][:6]]
        f["style_guess"] = feat["style_guess"]["label"]
        f["shading"] = feat["lighting"].get("shading_style")
        dist = _palette_distance(own_palette or [], f["palette"])
        f["palette_distance"] = None if dist is None else round(dist, 1)
    for f in findings:
        f.pop("image_url", None)
        if f["kind"] == "view":
            f["changed"] = "Aporta otra vista o una hoja de modelo: queda registrada como referencia para completar lo que tu imagen no muestra (se marca «inferido» hasta incorporarla)."
        else:
            f["changed"] = "Referencia de estilo/objeto: sirve para comparar paleta y material."
        if f.get("palette_distance") is not None:
            f["changed"] += f" Paleta medida a {f['palette_distance']} de distancia media (Oklab×100) de la tuya."
    total_err = sum(1 for s in src_state.values() if s["error"])
    if not findings:
        status = "sin_acceso" if (src_state and total_err == len(src_state) and all(s["error"].startswith(("network", "robots")) for s in src_state.values())) else "sin_resultados"
    else:
        status = "ok"
    lines = []
    for r in ran:
        lines.append(f"Busqué «{r['q']}» ({r['why']}): {r['found']} resultado(s) con licencia abierta" + (f"; fallaron: {', '.join(r['errors'])}" if r["errors"] else "") + ".")
    if status == "sin_acceso":
        lines.append("No pude consultar ninguna fuente ahora (sin red o la fuente no dejó leer su robots.txt; el motivo de cada una está en la lista): lo dejo anotado y sigo con lo que ya sé; la próxima corrida lo vuelve a intentar.")
    elif status == "sin_resultados":
        lines.append("Ninguna fuente devolvió resultados abiertos para estas consultas; anoté el motivo de cada una y la próxima corrida prueba otras palabras.")
    return {"status": status, "queries": ran, "sources": list(src_state.values()), "findings": findings[:12], "n_findings": len(findings), "lines": lines,
            "seconds": round(time.time() - t0, 1), "pixels_saved": False,
            "note": "Las imágenes se analizaron en memoria; no se guardó ningún píxel, solo rasgos y la procedencia (autoría, licencia, enlace)."}


S_LABEL = {"wikimedia": "Wikimedia Commons", "openverse": "Openverse", "cleveland": "Cleveland Museum of Art", "artic": "Art Institute of Chicago"}
