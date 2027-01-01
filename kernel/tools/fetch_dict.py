#!/usr/bin/env python3
"""Baja las fuentes abiertas y arma `kernel_ai/data/lengua.sqlite` (el diccionario de fábrica). Solo usa la biblioteca estándar (y `zstandard` si hay que recurrir al respaldo de WordNet).

    python tools/fetch_dict.py              # baja y construye si falta o está mal (--force: siempre)
    python tools/fetch_dict.py --check      # ¿está y sabe lo mínimo?

kaikki.org vuelve a generar sus extractos cada semana, así que no se puede fijar una huella: la de lo que se bajó queda escrita dentro de la base y, en cambio,
se exige un mínimo de entradas y que estén las palabras testigo. WordNet 3.0 sí es un archivo fijo."""
from __future__ import annotations

import hashlib
import io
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
# Respaldo si Princeton no responde (el 01/01/2027 presentaba el certificado de otro nombre): el mismo WordNet 3.0 empaquetado por Ubuntu. La huella es la del índice
# firmado de paquetes, así que da igual que el archivo viaje por http: si no coincide, no se usa.
WORDNET_UBUNTU = "http://archive.ubuntu.com/ubuntu/pool/universe/w/wordnet/wordnet-base_3.0-37_all.deb"
WORDNET_UBUNTU_SHA256 = "00942cd2709406378682be3eba4d8ec9b1d1bd9a9035461fa4c6ffb3ae16403a"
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


def _miembro_ar(deb: bytes, prefijo: str) -> tuple[str, bytes]:
    """Un .deb es un archivo `ar`: -> (nombre, contenido) del primer miembro que empieza con `prefijo`."""
    if deb[:8] != b"!<arch>\n":
        raise ValueError("no es un paquete .deb")
    i = 8
    while i + 60 <= len(deb):
        nombre, largo = deb[i:i + 16].decode("ascii").strip().rstrip("/"), int(deb[i + 48:i + 58])
        if nombre.startswith(prefijo):
            return nombre, deb[i + 60:i + 60 + largo]
        i += 60 + largo + (largo & 1)
    raise ValueError(f"el paquete no trae {prefijo}")


def wordnet_de_paquete(deb: Path, destino: Path, huella: str = WORDNET_UBUNTU_SHA256) -> Path:
    datos = deb.read_bytes()
    if hashlib.sha256(datos).hexdigest() != huella:
        raise ValueError("la huella del paquete de WordNet no coincide: no se usa")
    _, comprimido = _miembro_ar(datos, "data.tar")
    destino.mkdir()
    if comprimido[:4] == b"\x28\xb5\x2f\xfd":                                    # zstd, como empaqueta Ubuntu (la biblioteca estándar no lo lee antes de Python 3.14)
        import zstandard                                                          # solo para armar paquetes; lo instala packaging/fetch_models.sh
        comprimido = zstandard.ZstdDecompressor().stream_reader(io.BytesIO(comprimido)).read()
    with tarfile.open(fileobj=io.BytesIO(comprimido)) as t:
        for m in t.getmembers():
            ruta = m.name.lstrip("./")
            if m.isfile() and ruta.startswith("usr/share/wordnet/") and "/" not in ruta[18:] and ".." not in ruta:
                (destino / ruta[18:]).write_bytes(t.extractfile(m).read())
    return destino


def dir_wordnet(tmp: Path) -> Path:
    """El de la máquina si lo hay (KERNEL_WORDNET o el paquete del sistema); si no, el archivo oficial de Princeton."""
    for c in (os.environ.get("KERNEL_WORDNET"), "/usr/share/wordnet"):
        if c and (Path(c) / "data.noun").is_file():
            return Path(c)
    try:
        oficial = bajar(WORDNET, tmp / "wn.tar.gz")
    except OSError as e:                                                          # URLError (certificado, red) es un OSError
        print(f"Princeton no responde bien ({e}); uso el paquete de Ubuntu, con su huella", flush=True)
        return wordnet_de_paquete(bajar(WORDNET_UBUNTU, tmp / "wn.deb"), tmp / "wn")
    with tarfile.open(oficial) as t:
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
