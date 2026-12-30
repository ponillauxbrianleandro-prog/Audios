"""Construye `lengua.sqlite` (el diccionario de fábrica) desde fuentes abiertas:

  · Wikcionario en español, extraído por Wiktextract/kaikki.org (CC BY-SA 4.0): definiciones, plurales y conjugaciones, regionalismos, traducciones.
  · WordNet 3.0 de Princeton (licencia WordNet): definiciones y categorías en inglés.
  · Wikcionario en inglés (CC BY-SA 4.0): las palabras inglesas que WordNet no tiene (con su traducción al español).

La huella SHA-256 de cada fuente usada queda escrita en la tabla `meta`. El archivo resultante no va a git (pesa decenas de MB)."""
from __future__ import annotations

import gzip
import hashlib
import json
import re
import sqlite3
from pathlib import Path

from . import clases as C

ESQUEMA = 1
LARGO_GLOSA = 220
ACEPCIONES = 6
_POS_ES = {"noun", "adj", "verb", "adv", "name", "phrase", "intj", "num", "pron", "prep", "conj", "article", "participle", "abbrev", "contraction"}
_TABLAS = """
CREATE TABLE meta(k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE entrada(lang TEXT, clave TEXT, palabra TEXT, pos TEXT, acep INTEGER, glosa TEXT, clase TEXT, region TEXT, dominio TEXT, trad TEXT, fuente TEXT);
CREATE TABLE forma(lang TEXT, clave TEXT, lema TEXT, PRIMARY KEY(lang, clave, lema)) WITHOUT ROWID;
"""
_INDICES = "CREATE INDEX i_entrada ON entrada(lang, clave);"


def huella(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


# ------------------------------------------------------------------------------------------------ español
def _leer_es(ruta: Path):
    """-> (entradas, formas). Las «formas» de otra palabra (plurales, conjugaciones) van aparte y no como entrada."""
    entradas, formas = [], set()
    with gzip.open(ruta, "rt", encoding="utf-8") as f:
        for linea in f:
            d = json.loads(linea)
            if d.get("lang_code") != "es" or d.get("pos") not in _POS_ES or not d.get("word"):
                continue
            palabra = d["word"]
            sentidos = d.get("senses") or []
            propios = [s for s in sentidos if not s.get("form_of")]
            for s in sentidos:
                for o in s.get("form_of") or []:
                    if o.get("word"):
                        formas.add((C.clave(palabra), o["word"]))
            for x in d.get("forms") or []:
                if x.get("form") and x["form"] != palabra:
                    formas.add((C.clave(x["form"]), palabra))
            if not propios:
                continue
            sentidos_utiles = []
            for s in propios:
                g = re.sub(r"^\s*\([^)]*\)\s*", "", (s.get("glosses") or [""])[0]).strip()      # los nombres científicos van delante y tapan el género
                if g and len(sentidos_utiles) < ACEPCIONES:
                    sentidos_utiles.append((g[:LARGO_GLOSA], [t for t in s.get("tags") or [] if t[:1].isupper()][:8], (s.get("raw_tags") or [])[:4]))
            if not sentidos_utiles:
                continue
            trad = [t["word"] for t in d.get("translations") or [] if t.get("lang_code") == "en" and t.get("word")]
            entradas.append({"palabra": palabra, "pos": d["pos"], "sentidos": sentidos_utiles, "trad": list(dict.fromkeys(trad))[:6]})
    return entradas, formas


def _filas_es(entradas):
    definicion = {}
    for e in entradas:                                                  # la primera definición de sustantivo manda
        if e["pos"] == "noun":
            definicion.setdefault(C.clave(e["palabra"]), e["sentidos"][0][0])
    n: dict = {}
    for e in entradas:
        for glosa, region, dominio in e["sentidos"]:                    # una fila por acepción: cada una con su clase, su región y su área
            clave = C.clave(e["palabra"])
            n[clave] = acep = n.get(clave, 0) + 1
            clase = C.clase_es(e["palabra"], glosa, dominio, lambda w: definicion.get(C.clave(w), "")) if e["pos"] == "noun" else ""
            yield ("es", clave, e["palabra"], e["pos"], acep, glosa, clase, ",".join(region), ",".join(dominio), ",".join(e["trad"]), "wikcionario-es")


# ------------------------------------------------------------------------------------------------ inglés (WordNet)
_WN = {"noun": "n", "verb": "v", "adj": "a", "adv": "r"}


def _leer_synsets(dir_wn: Path, pos: str) -> dict:
    out = {}
    with open(dir_wn / f"data.{pos}", encoding="utf-8", errors="replace") as f:
        for linea in f:
            if linea.startswith("  "):
                continue
            cab, _, glosa = linea.partition("|")
            t = cab.split()
            n = int(t[3], 16)
            lemas = [t[4 + 2 * i] for i in range(n)]
            k = 4 + 2 * n
            padres = [t[k + 2 + 4 * i] for i in range(int(t[k]) - 0) if t[k + 1 + 4 * i] in ("@", "@i")]
            out[t[0]] = (lemas, padres, glosa.strip().split("; ")[0][:LARGO_GLOSA])
    return out


def _clase_en(off: str, synsets: dict, memo: dict) -> str:
    if off in memo:
        return memo[off]
    memo[off] = ""                                                       # corta ciclos
    lemas, padres, _ = synsets[off]
    clase = next((C.ANCLAS_EN[l.lower()] for l in lemas if l.lower() in C.ANCLAS_EN), "")
    if not clase:
        clase = next((c for p in padres if p in synsets and (c := _clase_en(p, synsets, memo))), "")
    memo[off] = clase
    return clase


def _filas_en(dir_wn: Path):
    for pos, letra in _WN.items():
        synsets = _leer_synsets(dir_wn, pos)
        memo: dict = {}
        with open(dir_wn / f"index.{pos}", encoding="utf-8", errors="replace") as f:
            for linea in f:
                if linea.startswith("  "):
                    continue
                t = linea.split()
                lema, n = t[0], int(t[2])
                offs = [o for o in t[-n:] if o in synsets]              # ya vienen ordenados por frecuencia de uso
                if not offs:
                    continue
                palabra = lema.replace("_", " ")
                for acep, o in enumerate(offs[:ACEPCIONES], 1):
                    clase = _clase_en(o, synsets, memo) if pos == "noun" else ""
                    yield ("en", C.clave(palabra), palabra, "adj" if letra == "a" else pos, acep, synsets[o][2], clase, "", "", "", "wordnet-3.0")
        exc = dir_wn / f"{pos}.exc"
        if exc.exists():
            for linea in exc.read_text(encoding="utf-8").splitlines():
                t = linea.split()
                if len(t) > 1:
                    yield ("forma", C.clave(t[0].replace("_", " ")), t[1].replace("_", " "))


# ------------------------------------------------------------------------------------------------ inglés de hoy (Wikcionario en inglés)
_PALABRA = re.compile(r"[a-z][a-z-]+")


def _clase_por_glosa(glosa: str, nombres: dict, adjetivos: set) -> str:
    """«A sweatshirt with a hood» → la clase del primer sustantivo conocido de la definición (sweatshirt → ropa)."""
    for w in _PALABRA.findall(glosa.lower())[:8]:
        w = w if w in nombres else w.rstrip("s")
        if w in nombres and w not in adjetivos:
            return nombres[w]
    return ""


def _filas_en_wikt(ruta: Path, ya: set, nombres: dict, adjetivos: set):
    """Las palabras inglesas que WordNet (2006) no tiene: «jeans», «hoodie»… Se toman las que alguien se molestó en traducir al español."""
    with gzip.open(ruta, "rt", encoding="utf-8") as f:
        for linea in f:
            if '"es"' not in linea:
                continue
            d = json.loads(linea)
            palabra, pos = d.get("word"), d.get("pos")
            if not palabra or pos not in ("noun", "adj", "verb", "adv") or (C.clave(palabra), pos) in ya:
                continue
            sentidos = [s for s in d.get("senses") or [] if not s.get("form_of") and not s.get("alt_of") and s.get("glosses")]
            trad = [t for t in (d.get("translations") or []) + [t for s in sentidos for t in s.get("translations") or []]
                    if t.get("lang_code") == "es" and t.get("word")]
            if not sentidos or not trad:
                continue
            clave = C.clave(palabra)
            trad_es = ",".join(list(dict.fromkeys(t["word"] for t in trad))[:6])
            for x in d.get("forms") or []:
                if x.get("form") and x["form"] != palabra and "plural" in (x.get("tags") or []):
                    yield ("forma", C.clave(x["form"]), palabra)
            for acep, s in enumerate(sentidos[:3], 1):
                glosa = s["glosses"][-1][:LARGO_GLOSA]
                clase = _clase_por_glosa(glosa, nombres, adjetivos) if pos == "noun" else ""
                yield ("en", clave, palabra, pos, acep, glosa, clase, "", "", trad_es, "wiktionary-en")


# ------------------------------------------------------------------------------------------------ construcción
def construir(destino: Path, wikcionario_es: Path, wordnet: Path, wiktionary_en: Path | None = None) -> dict:
    """Arma la base en un archivo temporal y la pone en su lugar solo si salió entera. -> recuento por idioma."""
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    con = sqlite3.connect(tmp)
    try:
        con.executescript(_TABLAS)
        entradas, formas = _leer_es(Path(wikcionario_es))
        con.executemany("INSERT INTO entrada VALUES(?,?,?,?,?,?,?,?,?,?,?)", _filas_es(entradas))
        con.executemany("INSERT OR IGNORE INTO forma VALUES('es',?,?)", sorted(formas))
        for fila in _filas_en(Path(wordnet)):
            if fila[0] == "forma":
                con.execute("INSERT OR IGNORE INTO forma VALUES('en',?,?)", fila[1:])
            else:
                con.execute("INSERT INTO entrada VALUES(?,?,?,?,?,?,?,?,?,?,?)", fila)
        if wiktionary_en:
            ya, nombres, adjetivos = set(), {}, set()
            for clave, pos, acep, clase in con.execute("SELECT clave, pos, acep, clase FROM entrada WHERE lang='en'"):
                ya.add((clave, pos))
                if pos == "noun" and acep == 1 and clase:
                    nombres[clave] = clase
                elif pos == "adj":
                    adjetivos.add(clave)
            for fila in _filas_en_wikt(Path(wiktionary_en), ya, nombres, adjetivos):
                if fila[0] == "forma":
                    con.execute("INSERT OR IGNORE INTO forma VALUES('en',?,?)", fila[1:])
                else:
                    con.execute("INSERT INTO entrada VALUES(?,?,?,?,?,?,?,?,?,?,?)", fila)
        con.executescript(_INDICES)
        cuenta = dict(con.execute("SELECT lang, COUNT(*) FROM entrada GROUP BY lang"))
        cuenta["formas"] = con.execute("SELECT COUNT(*) FROM forma").fetchone()[0]
        meta = {"esquema": str(ESQUEMA), "sha256_wikcionario_es": huella(Path(wikcionario_es)), "sha256_wordnet_noun": huella(Path(wordnet) / "data.noun"),
                "licencias": "Wikcionario: CC BY-SA 4.0 (colaboradores de es.wiktionary.org, vía kaikki.org/Wiktextract). WordNet 3.0 © Princeton University. Wiktionary en inglés: CC BY-SA 4.0.",
                **({"sha256_wiktionary_en": huella(Path(wiktionary_en))} if wiktionary_en else {}),
                **{f"n_{k}": str(v) for k, v in cuenta.items()}}
        con.executemany("INSERT INTO meta VALUES(?,?)", meta.items())
        con.commit()
    finally:
        con.close()
    tmp.replace(destino)
    return cuenta


if __name__ == "__main__":
    import sys
    print(construir(*[Path(a) for a in sys.argv[1:5]]))
