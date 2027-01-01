"""Busca en la Wikipedia en inglés el artículo de cada término del recetario y anota el enlace de los que EXISTEN (no copia texto). Se corre a mano:
    python tools/verificar_fuentes.py
La fuente queda como «para leer más»: que el artículo exista no dice que la explicación del recetario salga de él."""
from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from kernel_ai.lengua import glosario  # noqa: E402

API = "https://en.wikipedia.org/w/api.php?"
SALIDA = glosario.RECETARIO / "fuentes.json"
# artículos que existen pero hablan de otra cosa (revisados a mano)
OTRA_COSA = frozenset(("acción secundaria", "boca chica", "bake", "cabeza chica", "caja de daño", "campera negra", "capa transparente", "cara llena", "cámara en mano", "color base", "colisión", "construcción", "frotis", "impostor", "lente de retrato", "multiplicar", "paleta limitada", "pantalla de título", "pañuelo azul", "remera negra", "sakuga", "sesgo", "tramado", "tramado cruzado", "dibujo sólido", "atractivo", "hito visual", "lectura a distancia"))

def pedir(titulos: list) -> dict:
    q = {"action": "query", "titles": "|".join(titulos), "redirects": 1, "prop": "info|pageprops", "ppprop": "disambiguation", "format": "json", "formatversion": 2}
    r = urllib.request.urlopen(urllib.request.Request(API + urllib.parse.urlencode(q), headers={"User-Agent": "recetario-verificador/1.0"}), timeout=30)
    d = json.load(r)["query"]
    saltos = {x["from"]: x["to"] for clave in ("normalized", "redirects") for x in d.get(clave, [])}
    paginas = {p["title"]: p for p in d["pages"]}
    out = {}
    for t in titulos:
        fin = saltos.get(t, t)
        fin = saltos.get(fin, fin)
        p = paginas.get(fin)
        if p and not p.get("missing") and "disambiguation" not in p.get("pageprops", {}):
            out[t] = "https://en.wikipedia.org/wiki/" + urllib.parse.quote(fin.replace(" ", "_"))
    return out


def main() -> None:
    terminos = glosario.terminos()
    pendientes = {}
    for d in terminos:
        t = d["en"][:1].upper() + d["en"][1:]
        if len(t) > 3 and "|" not in t:
            pendientes.setdefault(t, []).append(d["es"])
    titulos = sorted(pendientes)
    fuentes = {}
    for i in range(0, len(titulos), 40):
        try:
            hallados = pedir(titulos[i:i + 40])
        except urllib.error.HTTPError as e:
            if e.code != 429:
                raise
            espera = min(int(e.headers.get("Retry-After") or 60), 120)
            print(f"el servidor pide esperar {espera} s", flush=True)
            time.sleep(espera)
            try:
                hallados = pedir(titulos[i:i + 40])
            except urllib.error.HTTPError:
                print("sigue limitado: guardo lo que hay")
                break
        for t, url in hallados.items():
            for es in pendientes[t]:
                fuentes[es] = url
        time.sleep(5.0)
    previas = json.loads(SALIDA.read_text(encoding="utf-8")) if SALIDA.exists() else {}
    fuentes = {k: v for k, v in {**previas, **fuentes}.items() if k not in OTRA_COSA}
    SALIDA.write_text(json.dumps(dict(sorted(fuentes.items())), ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    print(f"{len(fuentes)} de {len(terminos)} términos con artículo")


if __name__ == "__main__":
    main()
