#!/usr/bin/env python3
"""Entregar la app: espera a que termine la compilación de GitHub Actions de una rama, baja lo que se publicó (con su huella SHA-256 verificada) y las capturas de la interfaz.

    python packaging/ship.py [--repo USUARIO/REPO] [--branch RAMA] [--sha COMMIT] [--dispatch] [--timeout-min 120] [--out CARPETA]

  1. (opcional, --dispatch) dispara el flujo `kernel.yml` en la rama.
  2. Busca la corrida de ese commit (por defecto, el último de la rama) y espera a que termine, mostrando el estado de cada trabajo.
  3. Baja los archivos del pre-release `kernel-latest` y COMPRUEBA cada uno contra SHA256SUMS.txt; comprueba además que la publicación sea de ESE commit (no una anterior).
  4. Baja los artefactos `ui-*` (capturas) y `kernel-*` (resultados por sistema) y los extrae.
  5. Imprime las rutas finales y la tabla de resultados de la corrida.

Solo usa `gh api` (REST): anda también donde `gh release`/`gh run` no están permitidos. No guarda ni muestra credenciales."""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import time
import zipfile
from pathlib import Path

for _flujo in (sys.stdout, sys.stderr):
    try:
        _flujo.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

WORKFLOW = "kernel.yml"
TAG = "kernel-latest"


def gh(*args: str, out: Path | None = None, accept: str | None = None, check: bool = True):
    cmd = ["gh", "api", *args]
    if accept:
        cmd[2:2] = ["-H", f"Accept: {accept}"]
    if out is not None:
        with open(out, "wb") as f:
            r = subprocess.run(cmd, stdout=f, stderr=subprocess.PIPE)
        if check and r.returncode != 0:
            raise SystemExit(f"gh api falló ({' '.join(args)}): {r.stderr.decode('utf-8', 'replace')[-400:]}")
        return None
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and r.returncode != 0:
        raise SystemExit(f"gh api falló ({' '.join(args)}): {r.stderr[-400:]}")
    return json.loads(r.stdout) if r.stdout.strip() else None


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_sums(text: str) -> dict[str, str]:
    """SHA256SUMS.txt: «<huella>  <nombre>» (el nombre puede traer un * delante: modo binario)."""
    out = {}
    for line in text.splitlines():
        parts = line.strip().split(None, 1)
        if len(parts) == 2 and len(parts[0]) == 64:
            out[parts[1].lstrip("*").strip()] = parts[0].lower()
    return out


def find_run(repo: str, sha: str, wait_s: int = 180):
    end = time.time() + wait_s
    while True:
        runs = gh(f"repos/{repo}/actions/workflows/{WORKFLOW}/runs?head_sha={sha}&per_page=20")["workflow_runs"]
        runs = [r for r in runs if r["event"] in ("push", "workflow_dispatch")]
        if runs:
            return max(runs, key=lambda r: r["created_at"])
        if time.time() > end:
            raise SystemExit(f"no hay ninguna corrida del flujo para {sha[:7]} (¿cambiaron archivos fuera de kernel/ y del flujo? Usá --dispatch)")
        time.sleep(10)


def wait_run(repo: str, run_id: int, timeout_min: int):
    end = time.time() + timeout_min * 60
    last = ""
    while True:
        run = gh(f"repos/{repo}/actions/runs/{run_id}")
        jobs = gh(f"repos/{repo}/actions/runs/{run_id}/jobs?per_page=100")["jobs"]
        line = " · ".join(f"{j['name'].split(' (')[0][:18]}{' ' + j['name'].split('(')[1].rstrip(')') if '(' in j['name'] else ''}: {j['conclusion'] or j['status']}" for j in jobs)
        if line != last:
            print(time.strftime("%H:%M:%S"), line, flush=True)
            last = line
        if run["status"] == "completed":
            return run, jobs
        if time.time() > end:
            raise SystemExit(f"la corrida {run_id} no terminó en {timeout_min} min")
        time.sleep(30)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--repo", default="ponillauxbrianleandro-prog/Audios")
    ap.add_argument("--branch", default="claude/sweet-knuth-32qz5u")
    ap.add_argument("--sha", help="commit (por defecto, el último de la rama)")
    ap.add_argument("--dispatch", action="store_true", help="disparar el flujo en la rama antes de esperar")
    ap.add_argument("--timeout-min", type=int, default=120)
    ap.add_argument("--out", type=Path, default=Path("entrega"))
    ap.add_argument("--no-wait", action="store_true", help="no esperar: usar la corrida tal como está")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)

    if a.dispatch:
        subprocess.run(["gh", "api", "-X", "POST", f"repos/{a.repo}/actions/workflows/{WORKFLOW}/dispatches", "-f", f"ref={a.branch}"], check=True)
        print("flujo disparado en", a.branch)
        time.sleep(8)
    sha = a.sha or gh(f"repos/{a.repo}/commits/{a.branch}")["sha"]
    run = find_run(a.repo, sha)
    print(f"corrida {run['id']} del commit {sha[:7]}: {run['html_url']}")
    run, jobs = (run, gh(f"repos/{a.repo}/actions/runs/{run['id']}/jobs?per_page=100")["jobs"]) if a.no_wait else wait_run(a.repo, run["id"], a.timeout_min)
    for j in jobs:
        print(f"  {j['conclusion'] or j['status']:<10} {j['name']}")

    # ── la publicación
    rel = gh(f"repos/{a.repo}/releases/tags/{TAG}", check=False)
    if not rel:
        print(f"NO hay publicación `{TAG}`: el trabajo «publicar» no corrió o no pasó (mirá la tabla de arriba).")
        status = 1
    else:
        body = rel.get("body") or ""
        fresh = sha[:7] in body
        print(f"publicación `{TAG}`: {rel['html_url']}  ({'de este commit' if fresh else 'ES DE OTRO COMMIT: no se baja'})")
        if not fresh:
            status = 1
        else:
            dest = a.out / "descargas"
            dest.mkdir(exist_ok=True)
            assets = {x["name"]: x for x in rel["assets"]}
            if "SHA256SUMS.txt" not in assets:
                raise SystemExit("la publicación no trae SHA256SUMS.txt")
            gh(f"repos/{a.repo}/releases/assets/{assets['SHA256SUMS.txt']['id']}", out=dest / "SHA256SUMS.txt", accept="application/octet-stream")
            sums = parse_sums((dest / "SHA256SUMS.txt").read_text(encoding="utf-8"))
            status = 0
            for name, info in sorted(assets.items()):
                if name == "SHA256SUMS.txt":
                    continue
                f = dest / name
                gh(f"repos/{a.repo}/releases/assets/{info['id']}", out=f, accept="application/octet-stream")
                good = sums.get(name) == sha256(f)
                print(f"  {'OK ' if good else 'MAL'} {name}  {f.stat().st_size / 1e6:.1f} MB  sha256 {'coincide con SHA256SUMS.txt' if good else 'NO coincide'}")
                status |= 0 if good else 1
            (dest / "NOTAS.md").write_text(body, encoding="utf-8")

    # ── capturas y resultados por sistema
    arts = gh(f"repos/{a.repo}/actions/runs/{run['id']}/artifacts?per_page=100")["artifacts"]
    for art in arts:
        if not (art["name"].startswith("ui-") or art["name"].startswith("kernel-") or art["name"] in ("estado-termux", "pruebas-windows")) or art.get("expired"):
            continue
        z = a.out / "artefactos" / f"{art['name']}.zip"
        z.parent.mkdir(parents=True, exist_ok=True)
        gh(f"repos/{a.repo}/actions/artifacts/{art['id']}/zip", out=z)
        folder = a.out / "artefactos" / art["name"]
        with zipfile.ZipFile(z) as zf:
            zf.extractall(folder)
        z.unlink()
        print(f"  artefacto {art['name']}: {sum(1 for _ in folder.rglob('*') if _.is_file())} archivos en {folder}")

    print("\nLista para entregar:", a.out.resolve())
    return status


if __name__ == "__main__":
    sys.exit(main())
