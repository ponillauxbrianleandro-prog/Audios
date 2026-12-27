#!/usr/bin/env python3
"""Arma roblox-tools-linux-x86_64.tar.xz (+ SHA256SUMS y PROVENANCE.json) con los binarios de Rojo, Lune, StyLua y selene ya compilados.

No compila nada: la receta de compilación es `engine/bootstrap.sh --only cargo` (ver README.md de esta carpeta). Esto solo empaqueta lo que esa receta dejó en
`$KERNEL_ENGINE_HOME/cargo/bin`, de forma REPRODUCIBLE (mismo contenido y misma versión de liblzma => mismos bytes: orden, fechas, dueños y permisos fijos),
y deja anotado de dónde salió cada binario.

    python3 pack.py [--bin DIR] [--crate-cache DIR ...] [--date AAAA-MM-DD]

Antes de correrlo hay que tener a mano THIRD-PARTY-LICENSES.txt (make_licenses.py), LICENSE-MPL-2.0.txt y NOTICE en esta carpeta."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import lzma
import os
import platform
import re
import subprocess
import sys
import tarfile
from datetime import datetime, timezone
from pathlib import Path
from shutil import which

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent.parent
LOCK = ENGINE / "versions.lock.json"
ARCHIVE = "roblox-tools-linux-x86_64.tar.xz"
DOCS = ("NOTICE", "THIRD-PARTY-LICENSES.txt", "LICENSE-MPL-2.0.txt")
MTIME = 1767225600            # 2026-01-01T00:00:00Z: fecha fija de todos los miembros del tar
REPOS = {"rojo": "https://github.com/rojo-rbx/rojo", "lune": "https://github.com/lune-org/lune", "stylua": "https://github.com/johnnymorganz/stylua",
         "selene": "https://github.com/Kampfkarren/selene"}


def sha256(path_or_bytes) -> str:
    h = hashlib.sha256()
    if isinstance(path_or_bytes, (bytes, bytearray)):
        h.update(path_or_bytes)
    else:
        with open(path_or_bytes, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
    return h.hexdigest()


def max_glibc(data: bytes) -> str:
    """Versión de glibc más alta que pide el binario (las cadenas GLIBC_x.y de su tabla de símbolos): con una glibc más vieja no arranca."""
    found = {tuple(int(x) for x in v.decode().split(".")) for v in re.findall(rb"GLIBC_(\d+\.\d+(?:\.\d+)?)", data)}
    return ".".join(map(str, max(found))) if found else "?"


def find_crate_file(name: str, ver: str, caches: list[Path]) -> Path | None:
    for c in caches:
        if c.is_dir():
            for p in sorted(c.rglob(f"{name}-{ver}.crate")):
                return p
    return None


def tool_version(binary: Path) -> str:
    r = subprocess.run([str(binary), "--version"], capture_output=True, text=True, timeout=60)
    return (r.stdout or r.stderr).strip()


def build_tar(files: list[tuple[str, bytes, int]]) -> bytes:
    """tar GNU determinista: directorios y archivos en orden alfabético, dueño 0:0, fecha fija."""
    buf = io.BytesIO()
    dirs = sorted({str(parent) for name, _, _ in files for parent in Path(name).parents if str(parent) != "."})
    with tarfile.open(fileobj=buf, mode="w", format=tarfile.GNU_FORMAT) as tar:
        def meta(ti: tarfile.TarInfo, mode: int) -> tarfile.TarInfo:
            ti.mtime, ti.uid, ti.gid, ti.uname, ti.gname, ti.mode = MTIME, 0, 0, "", "", mode
            return ti
        members: list[tuple[str, tarfile.TarInfo, bytes | None]] = []
        for d in dirs:
            ti = tarfile.TarInfo(d + "/")
            ti.type = tarfile.DIRTYPE
            members.append((d, meta(ti, 0o755), None))
        for name, data, mode in files:
            ti = tarfile.TarInfo(name)
            ti.size = len(data)
            members.append((name, meta(ti, mode), data))
        for _, ti, data in sorted(members, key=lambda m: m[0]):
            tar.addfile(ti, io.BytesIO(data) if data is not None else None)
    return buf.getvalue()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--bin", default=str(Path(os.environ.get("KERNEL_ENGINE_HOME", "/opt/kernel-engine")) / "cargo" / "bin"), help="carpeta con rojo, lune, stylua y selene compilados")
    ap.add_argument("--crate-cache", action="append", default=[], help="carpeta con los .crate descargados por cargo (registry/cache/index.crates.io-XXXX); se puede repetir")
    ap.add_argument("--date", help="fecha de compilación AAAA-MM-DD (por defecto, la de los binarios)")
    ap.add_argument("--out-dir", default=str(HERE))
    a = ap.parse_args()
    out_dir, bindir = Path(a.out_dir), Path(a.bin)
    caches = [Path(c) for c in a.crate_cache] + [Path.home() / ".cargo" / "registry" / "cache", Path(os.environ.get("KERNEL_ENGINE_HOME", "/opt/kernel-engine")) / "cargo" / "registry" / "cache"]
    lock = json.loads(LOCK.read_text(encoding="utf-8"))
    for d in DOCS:
        if not (HERE / d).is_file():
            print(f"falta {HERE / d}", file=sys.stderr)
            return 1

    files: list[tuple[str, bytes, int]] = []
    tools: dict[str, dict] = {}
    for c in lock["cargo"]:
        name, ver = c["crate"], c["version"]
        b = bindir / name
        if not b.is_file():
            print(f"falta el binario {b}", file=sys.stderr)
            return 1
        shown = tool_version(b)
        if ver not in shown:
            print(f"{name}: el binario dice «{shown}» y versions.lock.json pide {ver}", file=sys.stderr)
            return 1
        data = b.read_bytes()
        crate = find_crate_file(name, ver, caches)
        files.append((f"bin/{name}", data, 0o755))
        tools[name] = {"version": ver, "reports": shown, "license": "MPL-2.0", "features": c.get("features", ""), "repository": REPOS[name],
                       "source": f"https://crates.io/crates/{name}/{ver}", "crate_package_sha256": sha256(crate) if crate else None,
                       "binary_sha256": sha256(data), "binary_bytes": len(data), "min_glibc": max_glibc(data),
                       "cargo_install": f"cargo install --locked --version {ver}" + (f" --features {c['features']}" if c.get("features") else "") + f" {name}"}
        if crate is None:
            print(f"aviso: no encontré {name}-{ver}.crate en el caché de cargo: el SHA-256 del paquete queda sin anotar", file=sys.stderr)
    for d in DOCS:
        files.append((f"share/doc/roblox-tools/{d}", (HERE / d).read_bytes(), 0o644))

    raw = build_tar(files)
    packed = lzma.compress(raw, format=lzma.FORMAT_XZ, check=lzma.CHECK_CRC64, preset=9 | lzma.PRESET_EXTREME)
    out = out_dir / ARCHIVE
    out.write_bytes(packed)
    archive_sha = sha256(packed)

    when = a.date or datetime.fromtimestamp(max(p.stat().st_mtime for p in (bindir / c["crate"] for c in lock["cargo"])), timezone.utc).strftime("%Y-%m-%d")
    rustc = subprocess.run(["rustc", "--version"], capture_output=True, text=True).stdout.strip() if which("rustc") else "?"
    cargo = subprocess.run(["cargo", "--version"], capture_output=True, text=True).stdout.strip() if which("cargo") else "?"
    prov = {
        "schema": 1,
        "archive": {"name": ARCHIVE, "sha256": archive_sha, "bytes": len(packed), "tar_bytes": len(raw), "platform": "Linux-x86_64",
                    "min_glibc": max(t["min_glibc"] for t in tools.values() if t["min_glibc"] != "?") if tools else "?", "contents": [n for n, _, _ in files]},
        "built": {"date": when, "os": platform.platform(), "rustc": rustc, "cargo": cargo, "target": "x86_64-unknown-linux-gnu",
                  "recipe": "engine/bootstrap.sh --only cargo  (cargo install --locked; ver README.md)", "packed_with": "pack.py (tarfile GNU + lzma/xz, preset 9e, CRC64)"},
        "tools": tools,
        "third_party": {"file": "THIRD-PARTY-LICENSES.txt", "sha256": sha256(HERE / "THIRD-PARTY-LICENSES.txt"),
                        "note": "todas las crates que quedan compiladas dentro de los cuatro binarios, con la licencia declarada y el texto de cada archivo de licencia de su paquete"},
    }
    (out_dir / "PROVENANCE.json").write_text(json.dumps(prov, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    sums = [f"{archive_sha}  {ARCHIVE}"] + [f"{sha256(HERE / d)}  {d}" for d in DOCS]
    (out_dir / "SHA256SUMS").write_text("\n".join(sums) + "\n", encoding="utf-8")
    print(json.dumps({"archive": ARCHIVE, "bytes": len(packed), "sha256": archive_sha, "tools": {k: v["version"] for k, v in tools.items()}, "min_glibc": prov["archive"]["min_glibc"]}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
