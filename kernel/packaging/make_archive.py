#!/usr/bin/env python3
"""Empaqueta la carpeta del programa (la de PyInstaller) en un .zip (Windows) o .tar.gz (Linux y macOS) y VERIFICA que el archivo sirve.

    python packaging/make_archive.py dist/kernel SALIDA.zip|SALIDA.tar.gz [--readme packaging/LEEME_PRIMERO.txt] [--json-out estado.json]

Por qué existe: el artefacto de GitHub Actions es un zip que pierde los permisos de ejecución (un binario de Linux o de macOS bajado de ahí no se puede abrir),
y `Compress-Archive` de PowerShell 5 escribe barras invertidas en los nombres. Acá el archivo trae adentro `LEEME_PRIMERO.txt` y la carpeta `kernel/` con nombres
con barra normal y, en .tar.gz, con los permisos reales. Después de armarlo se lo EXTRAE en una carpeta nueva y se corre `kernel --version` desde ahí:
si faltara el bit de ejecución, un archivo o una biblioteca, se ve acá y no en la computadora de una persona.
Imprime el tamaño y la huella SHA-256; con --json-out los deja en un archivo."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import stat
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path

for _flujo in (sys.stdout, sys.stderr):                  # en Windows la tubería de la consola puede ser cp1252: lo que se imprime acá (acentos, flechas) no tiene que romper la herramienta
    try:
        _flujo.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def files_of(folder: Path):
    for p in sorted(folder.rglob("*")):
        yield p, p.relative_to(folder.parent).as_posix()


def make_zip(folder: Path, readme: Path | None, out: Path) -> None:
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        if readme:
            z.write(readme, "LEEME_PRIMERO.txt")
        for p, arc in files_of(folder):
            if p.is_dir():
                continue
            z.write(p, arc)


def make_targz(folder: Path, readme: Path | None, out: Path) -> None:
    with tarfile.open(out, "w:gz", compresslevel=6) as t:
        if readme:
            t.add(readme, "LEEME_PRIMERO.txt")
        t.add(folder, arcname=folder.name)                                    # recursivo, con permisos y enlaces simbólicos tal cual


def extract(out: Path, dest: Path) -> None:
    if out.suffix == ".zip":
        with zipfile.ZipFile(out) as z:
            bad = [n for n in z.namelist() if "\\" in n or n.startswith("/") or ".." in Path(n).parts]
            if bad:
                raise SystemExit(f"nombres de archivo no válidos en el zip: {bad[:3]}")
            z.extractall(dest)
            for info in z.infolist():                                         # extractall no devuelve los permisos; `unzip` sí: se hace lo mismo para que la prueba sea la de una persona
                mode = (info.external_attr >> 16) & 0o777
                if mode and not info.is_dir():
                    os.chmod(Path(dest) / info.filename, mode)
    else:
        with tarfile.open(out, "r:gz") as t:
            try:
                t.extractall(dest, filter="data")                            # Python ≥ 3.12; antes se revisa a mano abajo
            except TypeError:
                for m in t.getmembers():
                    if m.name.startswith("/") or ".." in Path(m.name).parts:
                        raise SystemExit(f"nombre no válido en el tar: {m.name}")
                t.extractall(dest)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("folder", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--readme", type=Path)
    ap.add_argument("--json-out", type=Path)
    a = ap.parse_args()
    folder = a.folder.resolve()
    exe = folder / ("kernel.exe" if os.name == "nt" else "kernel")
    if not exe.is_file():
        print(f"MAL: no está {exe}", file=sys.stderr)
        return 1
    a.out.parent.mkdir(parents=True, exist_ok=True)
    if a.out.exists():
        a.out.unlink()
    (make_zip if a.out.suffix == ".zip" else make_targz)(folder, a.readme, a.out)
    size = a.out.stat().st_size
    digest = sha256(a.out)
    print(f"{a.out.name}: {size / 1e6:.1f} MB · SHA-256 {digest}")

    # el archivo se extrae en una carpeta nueva y se corre desde ahí
    with tempfile.TemporaryDirectory(prefix="kernel-archivo-") as tmp:
        extract(a.out, Path(tmp))
        got = Path(tmp) / folder.name / exe.name
        has_readme = (Path(tmp) / "LEEME_PRIMERO.txt").is_file() if a.readme else True
        executable = got.is_file() and (os.name == "nt" or bool(got.stat().st_mode & stat.S_IXUSR))
        version = ""
        if executable:
            r = subprocess.run([str(got), "--version"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300, cwd=tmp)
            version = (r.stdout or "").strip()
            executable = r.returncode == 0 and bool(version)
    ok = executable and has_readme
    print(("OK  " if ok else "MAL ") + f"el archivo se extrae y el programa corre desde ahí: {version or 'no corrió'}" + ("" if has_readme else " · falta LEEME_PRIMERO.txt"))
    if a.json_out:
        a.json_out.write_text(json.dumps({"archive": a.out.name, "bytes": size, "sha256": digest, "runs_after_extract": ok, "version": version}, indent=2), encoding="utf-8")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
