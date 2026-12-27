#!/usr/bin/env python3
"""Arma THIRD-PARTY-LICENSES.txt: la lista de TODAS las crates de Rust que quedan compiladas dentro de rojo, lune, stylua y selene (sus licencias declaradas) con el texto de cada archivo de licencia
que trae su paquete. Es lo que hay que acompañar al redistribuir los binarios (MPL-2.0 para las herramientas; MIT/Apache-2.0/BSD/ISC/etc. para las dependencias).

    python3 make_licenses.py --out THIRD-PARTY-LICENSES.txt \
        --tree rojo=ARBOL_ROJO.txt --tree lune=ARBOL_LUNE.txt --tree stylua=ARBOL_STYLUA.txt --tree selene=ARBOL_SELENE.txt \
        --registry ~/.cargo/registry/src/index.crates.io-XXXX --registry /opt/kernel-engine/cargo/registry/src/index.crates.io-XXXX

Cada ARBOL sale de `cargo tree --locked -e normal,build --prefix none --target x86_64-unknown-linux-gnu --format '{p}|{l}'` (con `--features luau` para stylua), corrido dentro del código
fuente publicado de la herramienta: es el conjunto exacto de dependencias de Linux (lo que `cargo install --locked` compila). Ver README.md de esta carpeta."""
from __future__ import annotations

import argparse
import hashlib
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

LICENSE_FILE = re.compile(r"^(licen[sc]e|copying|notice|unlicense|copyright)([-_.].*)?$", re.I)
LINE = re.compile(r"^(?P<name>[A-Za-z0-9_.\-]+) v(?P<ver>[0-9][^ ]*)(?: \([^)]*\))*\|(?P<lic>.*?)(?: \(\*\))?$")


def parse_tree(path: Path) -> dict[tuple[str, str], str]:
    out = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        m = LINE.match(raw.strip())
        if m:
            out[(m["name"], m["ver"])] = m["lic"].strip()
    return out


def find_dir(name: str, ver: str, registries: list[Path]) -> Path | None:
    for r in registries:
        d = r / f"{name}-{ver}"
        if d.is_dir():
            return d
    return None


def license_files(d: Path) -> list[Path]:
    found = [p for p in sorted(d.iterdir()) if p.is_file() and LICENSE_FILE.match(p.name)]
    for sub in ("licenses", "LICENSES", "license"):
        if (d / sub).is_dir():
            found += [p for p in sorted((d / sub).rglob("*")) if p.is_file()]
    return found


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--tree", action="append", required=True, metavar="HERRAMIENTA=ARCHIVO")
    ap.add_argument("--registry", action="append", required=True, type=Path)
    a = ap.parse_args()

    crates: dict[tuple[str, str], str] = {}
    used_by: dict[tuple[str, str], set[str]] = defaultdict(set)
    for spec in a.tree:
        tool, _, f = spec.partition("=")
        for key, lic in parse_tree(Path(f)).items():
            crates[key] = lic
            used_by[key].add(tool)
    roots = {"rojo", "lune", "stylua", "selene"}

    texts: dict[str, str] = {}            # huella del texto -> primera crate donde apareció
    lines: list[str] = []
    missing: list[str] = []
    by_license: Counter = Counter()
    body: list[str] = []
    for (name, ver) in sorted(crates):
        lic = crates[(name, ver)] or "(sin campo license: ver el archivo de licencia del paquete)"
        by_license[lic] += 1
        d = find_dir(name, ver, a.registry)
        head = f"\n{'=' * 100}\n{name} {ver} — {lic} — usada por: {', '.join(sorted(used_by[(name, ver)]))}\n{'=' * 100}\n"
        files = license_files(d) if d else []
        if not d:
            missing.append(f"{name} {ver}")
            body.append(head + "(no se encontró el código fuente de este paquete en el caché: licencia según el campo declarado arriba)\n")
            continue
        if not files:
            body.append(head + "(el paquete publicado no trae archivo de licencia; la licencia es la declarada en su Cargo.toml)\n")
            continue
        chunk = [head]
        for f in files:
            txt = f.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n").strip()
            h = hashlib.sha256(re.sub(r"\s+", " ", txt).encode("utf-8")).hexdigest()
            if h in texts:
                chunk.append(f"--- {f.name}: texto idéntico al ya incluido para {texts[h]}\n")
            else:
                texts[h] = f"{name} {ver} ({f.name})"
                chunk.append(f"--- {f.name}\n{txt}\n")
        body.append("".join(chunk))

    lines.append("Licencias de terceros de los binarios de rojo, lune, stylua y selene (Linux x86_64)")
    lines.append("=" * 100)
    lines.append("Las cuatro herramientas se distribuyen bajo la Mozilla Public License 2.0 (MPL-2.0); su código fuente completo, sin modificar, está en crates.io:")
    lines.append("  rojo 7.8.1 · lune 0.11.2 · stylua 2.7.0 · selene 0.33.0   →   https://crates.io/crates/<nombre>/<versión>  (ver NOTICE y README.md de esta carpeta)")
    lines.append(f"Estos binarios llevan compiladas {len(crates)} crates (las herramientas incluidas). Resumen por licencia declarada:")
    lines.append("")
    for lic, n in by_license.most_common():
        lines.append(f"  {n:4d}  {lic}")
    lines.append("")
    lines.append("Lista completa (nombre versión — licencia):")
    for (name, ver) in sorted(crates):
        mark = "  [herramienta]" if name in roots and (name, ver) in crates and used_by[(name, ver)] == {name} else ""
        lines.append(f"  {name} {ver} — {crates[(name, ver)] or '(sin campo license)'}{mark}")
    lines.append("")
    lines.append("Textos de licencia, por crate (los textos idénticos se incluyen una sola vez):")
    a.out.write_text("\n".join(lines) + "".join(body), encoding="utf-8")
    print(f"{a.out}: {len(crates)} crates, {len(texts)} textos distintos, {a.out.stat().st_size / 1e6:.2f} MB; sin fuente en el caché: {len(missing)} {missing[:5]}")
    return 0 if not missing else 1


if __name__ == "__main__":
    sys.exit(main())
