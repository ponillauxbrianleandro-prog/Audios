"""Comprobación de los binarios de Rojo, Lune, StyLua y selene que vienen DENTRO de la rama (engine/vendor/roblox-tools).

Qué protege (y con qué prueba):
  · el archivo es el que fija versions.lock.json y el que describe PROVENANCE.json (mismo SHA-256, mismas versiones, documentos de licencia adentro);
  · el paso `roblox` de bootstrap.sh lo extrae en un prefijo temporal: las cuatro herramientas corren, dicen la versión fijada y su SHA-256 es el anotado en PROVENANCE.json;
  · una segunda corrida no repite nada;
  · controles negativos (cada uno tiene que ser rechazado sin dejar binarios y sin romper la instalación: queda `cargo` para compilar):
      un byte cambiado en el archivo · un archivo «arreglado» con el SHA-256 del lock pero cuyos programas no son los que dicen · otra plataforma · archivo ausente.
    Y el control del control: el mismo archivo sintético con las versiones correctas SÍ se acepta, así que el rechazo anterior se debe a la versión y no al montaje de la prueba.
"""
from __future__ import annotations

import hashlib
import io
import json
import lzma
import os
import shutil
import subprocess
import tarfile
import tempfile
import time
from pathlib import Path

from . import env, manifest
from .registry import check, ev

BOOT = env.ENGINE / "bootstrap.sh"
LOCK = env.ENGINE / "versions.lock.json"
VENDOR = env.ENGINE / "vendor" / "roblox-tools"
TOOLS = ("rojo", "lune", "stylua", "selene")


def _sha(data: bytes | Path) -> str:
    return hashlib.sha256(data if isinstance(data, bytes) else Path(data).read_bytes()).hexdigest()


def _synthetic_archive(versions: dict[str, str]) -> bytes:
    """tar.xz con cuatro «programas» (scripts de shell) que dicen la versión indicada: sirve para probar que el paso mira lo que el programa DICE, no solo el SHA-256."""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as t:
        for name, ver in versions.items():
            body = f"#!/bin/sh\necho '{name} {ver}'\n".encode()
            ti = tarfile.TarInfo(f"bin/{name}")
            ti.size, ti.mode, ti.mtime = len(body), 0o755, 1767225600
            t.addfile(ti, io.BytesIO(body))
        for d in ("share/doc/roblox-tools/NOTICE",):
            ti = tarfile.TarInfo(d)
            ti.size, ti.mode, ti.mtime = 4, 0o644, 1767225600
            t.addfile(ti, io.BytesIO(b"nota"))
    return lzma.compress(buf.getvalue(), format=lzma.FORMAT_XZ)


def _run_step(label: str, *, archive: bytes | None, edit_lock=None, twice: bool = False, boot: Path = BOOT) -> dict:
    """Copia mínima del repositorio (bootstrap.sh + lock + archivo) en un directorio temporal y corre `bootstrap.sh --only roblox` con un prefijo temporal."""
    root = Path(tempfile.mkdtemp(prefix=f"kvendor_{label}_"))
    try:
        (root / "engine" / "vendor" / "roblox-tools").mkdir(parents=True)
        shutil.copy(boot, root / "engine" / "bootstrap.sh")
        lock = json.loads(LOCK.read_text(encoding="utf-8"))
        rel = lock["roblox_tools"]["archive"]
        if archive is not None:
            (root / rel).write_bytes(archive)
        if edit_lock:
            edit_lock(lock)
        (root / "engine" / "versions.lock.json").write_text(json.dumps(lock), encoding="utf-8")
        home = root / "home"
        e = {**os.environ, "KERNEL_ENGINE_HOME": str(home)}
        t0 = time.time()
        runs = [subprocess.run(["bash", str(root / "engine" / "bootstrap.sh"), "--only", "roblox"], env=e, capture_output=True, text=True, timeout=300)]
        first_log = (home / "logs" / "bootstrap.log").read_text(encoding="utf-8") if (home / "logs" / "bootstrap.log").exists() else ""
        seconds = round(time.time() - t0, 1)
        if twice:
            runs.append(subprocess.run(["bash", str(root / "engine" / "bootstrap.sh"), "--only", "roblox"], env=e, capture_output=True, text=True, timeout=300))
        full_log = (home / "logs" / "bootstrap.log").read_text(encoding="utf-8") if (home / "logs" / "bootstrap.log").exists() else ""
        bindir = home / "cargo" / "bin"
        bins = sorted(p.name for p in bindir.iterdir()) if bindir.is_dir() else []
        versions = {}
        for b in bins:
            r = subprocess.run([str(bindir / b), "--version"], capture_output=True, text=True, timeout=60)
            versions[b] = (r.stdout or r.stderr).strip()
        shas = {b: _sha(bindir / b) for b in bins}
        marks = sorted(p.name.split(".")[0] for p in (home / "installed.d").glob("*")) if (home / "installed.d").is_dir() else []
        return {"rc": [r.returncode for r in runs], "bins": bins, "versions": versions, "shas": shas, "markers": marks, "log": first_log, "second_log": full_log[len(first_log):], "seconds": seconds}
    finally:
        shutil.rmtree(root, ignore_errors=True)


def _scenarios(boot: Path = BOOT) -> tuple[list[str], dict]:
    """Todas las pruebas contra el script `boot` (el real, o una copia mutada). -> (problemas, detalle)."""
    run = lambda label, **kw: _run_step(label, boot=boot, **kw)      # noqa: E731
    lock = json.loads(LOCK.read_text(encoding="utf-8"))
    rt = lock["roblox_tools"]
    arc = env.REPO / rt["archive"]
    prov = json.loads((VENDOR / "PROVENANCE.json").read_text(encoding="utf-8"))
    probs: list[str] = []
    want = {c["crate"]: c["version"] for c in lock["cargo"]}

    # 1) coherencia entre el archivo, el lock, PROVENANCE.json, SHA256SUMS y los documentos
    real = arc.read_bytes()
    if _sha(real) != rt["sha256"]:
        probs.append(f"el SHA-256 del archivo ({_sha(real)[:12]}…) no es el del lock ({rt['sha256'][:12]}…)")
    if prov["archive"]["sha256"] != rt["sha256"]:
        probs.append("PROVENANCE.json anota otro SHA-256 que el lock")
    if {k: v["version"] for k, v in prov["tools"].items()} != want:
        probs.append(f"PROVENANCE.json y el lock difieren en las versiones: {({k: v['version'] for k, v in prov['tools'].items()})} vs {want}")
    sums = dict(reversed(ln.split("  ", 1)) for ln in (VENDOR / "SHA256SUMS").read_text(encoding="utf-8").splitlines() if ln.strip())
    for name, h in sums.items():
        if _sha(VENDOR / name) != h:
            probs.append(f"SHA256SUMS: {name} no coincide")
    with tarfile.open(fileobj=io.BytesIO(real), mode="r:xz") as t:
        members = {m.name for m in t.getmembers()}
    for need in [f"bin/{n}" for n in TOOLS] + [f"share/doc/roblox-tools/{d}" for d in ("NOTICE", "LICENSE-MPL-2.0.txt", "THIRD-PARTY-LICENSES.txt")]:
        if need not in members:
            probs.append(f"el archivo no trae {need}")
    for tool, info in prov["tools"].items():
        if info["license"] != "MPL-2.0":
            probs.append(f"{tool}: la licencia anotada es {info['license']}, no MPL-2.0")
    # evidencia de licencia: leída del TEXTO de cada licencia, coherente con PROVENANCE.json, con el archivo de licencia de la carpeta y con TOOL_MANIFEST.json
    le = json.loads((VENDOR / "LICENSE-EVIDENCE.json").read_text(encoding="utf-8"))
    if set(le["tools"]) != set(want):
        probs.append(f"LICENSE-EVIDENCE.json cubre {sorted(le['tools'])} y las herramientas son {sorted(want)}")
    mpl_sha = _sha(VENDOR / "LICENSE-MPL-2.0.txt")
    for tool, info in le["tools"].items():
        if info.get("license") != "MPL-2.0" or info.get("version") != want.get(tool):
            probs.append(f"LICENSE-EVIDENCE.json: {tool} {info.get('version')} {info.get('license')} no coincide con el lock ({want.get(tool)}) o no es MPL-2.0")
        if info.get("package_sha256") != prov["tools"][tool]["crate_package_sha256"]:
            probs.append(f"LICENSE-EVIDENCE.json: el paquete de {tool} no es el de PROVENANCE.json")
        if len(info.get("license_file_sha256", "")) != 64 or not info.get("source"):
            probs.append(f"LICENSE-EVIDENCE.json: {tool} sin huella del texto de la licencia o sin dónde se leyó")
        tm = manifest.load()["tools"].get(tool, {})
        if tm.get("license_verified") is not True or "LICENSE-EVIDENCE.json" not in str(tm.get("license_evidence")):
            probs.append(f"TOOL_MANIFEST.json: {tool} no figura con licencia verificada y su evidencia")
    if le["tools"]["rojo"]["license_file_sha256"] != mpl_sha:
        probs.append("LICENSE-MPL-2.0.txt no es el LICENSE.txt de rojo que anota LICENSE-EVIDENCE.json")
    mpl_text = (VENDOR / "LICENSE-MPL-2.0.txt").read_text(encoding="utf-8")
    if "Mozilla Public License Version 2.0" not in mpl_text:
        probs.append("LICENSE-MPL-2.0.txt no es el texto de la MPL 2.0")
    notice = (VENDOR / "NOTICE").read_text(encoding="utf-8")
    for tool, ver in want.items():
        if f"{tool}" not in notice or ver not in notice:
            probs.append(f"NOTICE no menciona {tool} {ver}")

    # 2) camino feliz con el archivo real
    ok1 = run("real", archive=real, twice=True)
    if ok1["rc"] != [0, 0] or ok1["bins"] != sorted(TOOLS):
        probs.append(f"extracción real: rc={ok1['rc']} binarios={ok1['bins']}")
    for tool, ver in want.items():
        if ver not in ok1["versions"].get(tool, ""):
            probs.append(f"{tool} dice «{ok1['versions'].get(tool)}» y el lock pide {ver}")
        if ok1["shas"].get(tool) != prov["tools"][tool]["binary_sha256"]:
            probs.append(f"{tool}: el SHA-256 del binario instalado no es el de PROVENANCE.json")
    if "cargo" not in ok1["markers"] or "roblox" not in ok1["markers"]:
        probs.append(f"marcas {ok1['markers']}: tienen que estar `roblox` y `cargo` (el trabajo de compilar ya está hecho)")
    if "instalados desde la rama" not in ok1["log"]:
        probs.append("el log no dice que se instaló desde la rama")
    if "instalados desde la rama" in ok1["second_log"] or "ya hecho" not in ok1["second_log"]:
        probs.append("la segunda corrida no dijo «ya hecho» o volvió a instalar")

    # 3) controles negativos
    neg: dict[str, dict] = {}

    def refused(label: str, run: dict, why: str) -> None:
        good = run["rc"] == [0] and run["bins"] == [] and "cargo" not in run["markers"] and why in run["log"]
        neg[label] = {"rechazado": good, "rc": run["rc"], "binarios": run["bins"], "marcas": run["markers"], "motivo_en_el_log": why in run["log"]}
        if not good:
            probs.append(f"control negativo «{label}»: NO se rechazó como corresponde ({neg[label]})")

    flipped = bytearray(real)
    flipped[len(flipped) // 2] ^= 0x01
    refused("un byte cambiado en el archivo", run("adulterado", archive=bytes(flipped)), "no coincide con el SHA-256")

    liar = _synthetic_archive({n: "0.0.1" for n in TOOLS})                    # los programas dicen otra versión
    refused("programas que no son los que dicen (SHA-256 «arreglado» en el lock)", run("mentiroso", archive=liar, edit_lock=lambda L: L["roblox_tools"].update(sha256=_sha(liar))),
            "no arranca o no es la versión")
    honest = _synthetic_archive(want)                                          # control del control: el mismo montaje con las versiones correctas se acepta
    run_h = run("honesto", archive=honest, edit_lock=lambda L: L["roblox_tools"].update(sha256=_sha(honest)))
    neg["control del control: el montaje sintético con las versiones correctas se acepta"] = {"aceptado": run_h["bins"] == sorted(TOOLS), "binarios": run_h["bins"]}
    if run_h["bins"] != sorted(TOOLS):
        probs.append(f"el montaje sintético con las versiones correctas no se aceptó ({run_h['bins']}): el control negativo anterior no probaría nada")
    refused("otra plataforma", run("plataforma", archive=real, edit_lock=lambda L: L["roblox_tools"].update(platform="Linux-aarch64")), "son para Linux-aarch64")
    refused("archivo ausente", run("ausente", archive=None), "falta ")

    return probs, {"archivo": rt["archive"], "sha256": rt["sha256"], "bytes": len(real), "herramientas": want, "extraccion_real": {k: ok1[k] for k in ("rc", "bins", "versions", "seconds", "markers")},
                   "controles_negativos": neg}


@check("roblox-vendor", "el archivo de la rama coincide con el lock y con PROVENANCE.json, se extrae, corre y los controles negativos (adulterado, programa falso, otra plataforma, ausente) se rechazan", quick=True)
def _roblox_vendor():
    t_all = time.time()
    probs, det = _scenarios()
    out = ev("roblox-vendor") / "report.json"
    out.write_text(json.dumps({**det, "problemas": probs, "segundos": round(time.time() - t_all, 1)}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    note = (f"archivo {det['bytes'] / 1048576:.1f} MiB con el SHA-256 del lock; las cuatro herramientas se extraen y corren en {det['extraccion_real']['seconds']} s (compilarlas tarda 8–17 min); "
            f"{len(det['controles_negativos'])} controles negativos/del control, todos como corresponde" if not probs else "PROBLEMAS: " + "; ".join(probs)[:500])
    return not probs, note, [out]


# mutantes del paso `roblox` de bootstrap.sh: (nombre, texto exacto, reemplazo). Cada uno rompe una regla a propósito y la comprobación de arriba TIENE que notarlo.
MUTANTS = [
    ("no verifica el SHA-256 del archivo", 'echo "$sha  $arc" | sha256sum -c - >/dev/null 2>&1 || {', 'true || {'),
    ("no mira qué versión dice cada programa", 'if ! { [[ -x "$tmp/bin/$crate" ]] && "$tmp/bin/$crate" --version 2>&1 | grep -q "$ver"; }; then', 'if false; then'),
    ("ignora la plataforma", 'if [[ "$(uname -s)-$(uname -m)" != "$plat" ]]; then', 'if false; then'),
    ("instala aunque el archivo no esté", '[[ -f "$arc" ]] || {', 'true || {'),
    ("no deja la marca de `cargo` al terminar", '  touch "$(marker cargo cargo)"\n}\n\nstep_cargo()', '  true\n}\n\nstep_cargo()'),
]


@check("roblox-vendor", "controles negativos: 5 mutantes del paso `roblox` de bootstrap.sh (cada regla rota a propósito) tienen que ser detectados", quick=False)
def _roblox_vendor_mutants():
    src = BOOT.read_text(encoding="utf-8")
    tmp = Path(tempfile.mkdtemp(prefix="kvmut_"))
    res, missed = {}, []
    try:
        for i, (name, old, new) in enumerate(MUTANTS):
            if src.count(old) != 1:
                return False, f"el mutante «{name}» ya no aplica: el texto a romper aparece {src.count(old)} veces en bootstrap.sh (actualizá MUTANTS)", []
            m = tmp / f"mutante{i}.sh"
            m.write_text(src.replace(old, new, 1), encoding="utf-8")
            probs, _ = _scenarios(m)
            res[name] = {"detectado": bool(probs), "primer_problema": (probs or [""])[0][:160]}
            if not probs:
                missed.append(name)
        clean, _ = _scenarios()                                    # el script sin mutar no da problemas con las mismas pruebas
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    out = ev("roblox-vendor") / "mutants.json"
    out.write_text(json.dumps({"mutantes": res, "sin_mutar": "OK" if not clean else clean}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    ok = not missed and not clean
    return ok, (f"{len(MUTANTS)} mutantes detectados y el script real limpio" if ok else f"NO detectados: {missed}; script real con problemas: {clean}"), [out]
