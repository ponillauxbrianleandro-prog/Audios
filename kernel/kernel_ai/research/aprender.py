"""Aprender una técnica: del texto salen términos (glosario) y consultas en inglés; se busca en las fuentes abiertas y en GitHub; lo nuevo queda anotado en una
libreta con su procedencia. Las imágenes se miran en memoria: de cada una se guarda solo una huella (para reconocer copias) y de dónde salió."""
from __future__ import annotations

import io
import time
from pathlib import Path

from PIL import Image

from ..core import jsonio
from ..lengua import glosario
from . import sources as S
from .http import FetchError, Polite

LIBRETA = "conocimiento.json"
FUENTES = ("artic", "cleveland", "met", "polyhaven", "ambientcg", "wikimedia")
MAX_FICHAS = 2000
PARECIDAS = 6                    # bits distintos (de 64) hasta los que dos imágenes se consideran la misma


def huella(datos: bytes) -> int:
    """Huella visual de 64 bits (diferencias de brillo): sobrevive a cambios de tamaño y de compresión."""
    im = Image.open(io.BytesIO(datos))
    if im.width * im.height > 40_000_000:
        raise ValueError("imagen demasiado grande")
    px = list(im.convert("L").resize((9, 8), Image.LANCZOS).tobytes())
    return sum(1 << (y * 8 + x) for y in range(8) for x in range(8) if px[y * 9 + x] > px[y * 9 + x + 1])


def es_copia(h: int, otras) -> bool:
    return any(bin(h ^ o).count("1") <= PARECIDAS for o in otras)


def libreta(home) -> dict:
    try:
        d = jsonio.read_json(Path(home) / LIBRETA)
    except Exception:                                     # noqa: BLE001 — sin libreta todavía
        d = None
    return d if isinstance(d, dict) and isinstance(d.get("fichas"), list) else {"schema_version": 1, "fichas": []}


def aprender(home, texto: str, *, client: Polite | None = None, fuentes=FUENTES, por_fuente: int = 3, consultas: int = 3, check=None, progress=None) -> dict:
    """Nunca lanza por la red: lo que falla queda dicho en «errores»."""
    from .investigate import default_client
    client = client or default_client(home)
    terminos = [d["es"] for d in glosario.reconocer(texto)]
    qs = glosario.expandir(texto, consultas) or [" ".join(texto.split())[:60]]
    d = libreta(home)
    urls = {f["url"] for f in d["fichas"]}
    huellas = [int(f["huella"]) for f in d["fichas"] if f.get("huella")]
    nuevas, copias, errores, repos = [], 0, {}, []
    hoy = time.strftime("%Y-%m-%d", time.gmtime())
    for i, q in enumerate(qs):
        if check:
            check()
        if progress:
            progress(0.05 + 0.75 * i / len(qs), f"Buscando «{q}»…")
        cands, err = S.search(client, q, fuentes, por_fuente, public_domain_only=False)
        errores.update(err)
        for c in cands:
            url = c.page_url or c.image_url
            if url in urls:
                continue
            urls.add(url)
            ficha = {"tipo": "referencia", "consulta": q, "titulo": c.title, "autor": c.creator, "licencia": c.license, "url": url, "fuente": c.source, "fecha": hoy}
            try:
                h = huella(client.get(c.image_url, accept=("image/*",)).body)
            except (FetchError, ValueError, OSError) as e:
                ficha["sin_mirar"] = getattr(e, "kind", "imagen ilegible")         # queda la ficha, dicho que la imagen no se pudo ver
            else:
                if es_copia(h, huellas):
                    copias += 1
                    continue
                huellas.append(h)
                ficha["huella"] = str(h)
            nuevas.append(ficha)
    for q in qs[:2]:
        try:
            for r in S.repositorios(client, f"{q} godot", 4) or S.repositorios(client, q, 4):
                if r["url"] not in urls:
                    urls.add(r["url"])
                    repos.append(r)
                    nuevas.append({"tipo": "herramienta", "consulta": q, "titulo": r["nombre"], "que": r["que"], "licencia": r["licencia"], "usable": r["usable"], "url": r["url"],
                                   "fuente": "github", "fecha": hoy})
        except FetchError as e:
            errores["github"] = f"{e.kind}: {e}"
            break
    d["fichas"] = (d["fichas"] + nuevas)[-MAX_FICHAS:]
    Path(home).mkdir(parents=True, exist_ok=True)
    jsonio.write_json(Path(home) / LIBRETA, d)
    return {"texto": texto, "terminos": terminos, "consultas": qs, "nuevas": nuevas, "copias_descartadas": copias, "herramientas": repos, "errores": errores,
            "en_la_libreta": len(d["fichas"]), "pixeles_guardados": False}
