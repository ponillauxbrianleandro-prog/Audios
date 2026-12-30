#!/usr/bin/env python3
"""Baja las fuentes abiertas y arma `kernel_ai/data/lengua.sqlite` (el diccionario de fábrica). Solo usa la biblioteca estándar.

    python tools/fetch_dict.py              # baja y construye si falta o está mal (--force: siempre)
    python tools/fetch_dict.py --check      # ¿está y sabe lo mínimo?

kaikki.org vuelve a generar sus extractos cada semana, así que no se puede fijar una huella: la de lo que se bajó queda escrita dentro de la base y, en cambio,
se exige un mínimo de entradas y que estén las palabras testigo. WordNet 3.0 sí es un archivo fijo."""
from __future__ import annotations

import os
import shutil
import sqlite3
import sys
import tarfile
import tempfile
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
DESTINO = RAIZ / "kernel_ai" / "data" / "lengua.sqlite"

WIKCIONARIO_ES = "https://kaikki.org/eswiktionary/raw-wiktextract-data.jsonl.gz"
WIKTIONARY_EN = "https://kaikki.org/dictionary/English/kaikki.org-dictionary-English.jsonl.gz"
WORDNET = "https://wordnetcode.princeton.edu/3.0/WNdb-3.0.tar.gz"
UA = "KernelBuild/0.6 (dictionary build; no personal data)"

MINIMOS = {"es": 150_000, "en": 180_000}
TESTIGOS = {"es": ["pantalón", "remera", "campera", "pollera", "frasco", "mate", "espada", "zorro"], "en": ["pants", "jar", "sword", "hoodie", "fox"]}


def revisar(base: Path = DESTINO) -> list[str]:
    """-> problemas encontrados (lista vacía si la base sirve)."""
    if not base.is_file():
        return [f"no está {base}"]
    con = sqlite3.connect(f"file:{base.as_posix()}?mode=ro", uri=True)
    try:
        cuenta = dict(con.execute("SELECT lang, COUNT(*) FROM entrada GROUP BY lang"))
        malo = [f"{l}: {cuenta.get(l, 0)} entradas (mínimo {n})" for l, n in MINIMOS.items() if cuenta.get(l, 0) < n]
        malo += [f"falta «{w}» ({l})" for l, ws in TESTIGOS.items() for w in ws
                 if not con.execute("SELECT 1 FROM entrada WHERE lang=? AND palabra=?", (l, w)).fetchone()]
    except sqlite3.DatabaseError as e:
        malo = [f"la base está dañada: {e}"]
    finally:
        con.close()
    return malo


def bajar(url: str, destino: Path) -> Path:
    print(f"bajando {url}", flush=True)
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=120) as r, open(destino, "wb") as f:
        shutil.copyfileobj(r, f, 1 << 20)
    return destino


def dir_wordnet(tmp: Path) -> Path:
    """El de la máquina si lo hay (KERNEL_WORDNET o el paquete del sistema); si no, el archivo oficial de Princeton."""
    for c in (os.environ.get("KERNEL_WORDNET"), "/usr/share/wordnet"):
        if c and (Path(c) / "data.noun").is_file():
            return Path(c)
    with tarfile.open(bajar(WORDNET, tmp / "wn.tar.gz")) as t:
        miembros = [m for m in t.getmembers() if m.isfile() and m.name.startswith("dict/") and ".." not in m.name and "/" not in m.name[5:]]
        (tmp / "wn").mkdir()
        for m in miembros:
            (tmp / "wn" / m.name[5:]).write_bytes(t.extractfile(m).read())
    return tmp / "wn"


def main(argv: list[str]) -> int:
    if "--check" not in argv and ("--force" in argv or revisar()):               # si ya está y sirve no se vuelve a bajar
        from kernel_ai.lengua.construir import construir
        with tempfile.TemporaryDirectory() as d:
            tmp = Path(d)
            es = bajar(WIKCIONARIO_ES, tmp / "es.jsonl.gz")
            en = bajar(WIKTIONARY_EN, tmp / "en.jsonl.gz")
            print(construir(DESTINO, es, dir_wordnet(tmp), en))
    malo = revisar()
    for m in malo:
        print("MAL:", m)
    print("diccionario: " + ("con problemas" if malo else f"bien ({DESTINO.stat().st_size / 1e6:.0f} MB)"))
    return 1 if malo else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
