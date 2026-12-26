"""Verificar sin la imagen: el repintado sale del modelo y de nada más. Tres pruebas, cada una con su control negativo en los tests:
1. el árbol de sintaxis del repintador (solo NumPy y su vector; no abre archivos ni importa lectores de imágenes);
2. el repintado en un proceso aparte, en un paquete que solo tiene esos dos archivos, con la imagen presente, BORRADA y reemplazada por BASURA: los tres da los mismos bytes;
3. esos bytes son los del repintado normal."""
from __future__ import annotations

import ast
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from ..mannequin import guard

HERE = Path(__file__).resolve().parent
PAINTER_FILES = ("paint.py", "vector.py")
ALLOWED_IMPORTS = {"numpy", "__future__"}
_RUNNER = """
import sys, json, hashlib, importlib
sys.path.insert(0, sys.argv[1])
paint = importlib.import_module("rp.paint")
model = json.load(open(sys.argv[2], encoding="utf-8"))
img = paint.repaint(model)
sys.stdout.write(hashlib.sha256(img.tobytes()).hexdigest() + " " + "x".join(map(str, img.shape)))
"""


def scan_painter(sources: dict | None = None) -> list:
    """Violaciones del repintador: las del guardia del maniquí + cualquier import que no sea NumPy o el paquete mismo."""
    out = []
    for name in PAINTER_FILES:
        src = (sources or {}).get(name) or (HERE / name).read_text(encoding="utf-8")
        out += guard.scan_source(src, name)
        for node in ast.walk(ast.parse(src)):
            if isinstance(node, ast.Import):
                for a in node.names:
                    if a.name.split(".")[0] not in ALLOWED_IMPORTS:
                        out.append({"file": name, "line": node.lineno, "what": f"importa {a.name}"})
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and (node.module or "").split(".")[0] not in ALLOWED_IMPORTS:
                out.append({"file": name, "line": node.lineno, "what": f"importa {node.module}"})
    return out


def _run(pkgdir: Path, model_path: Path, env_ref: Path) -> str:
    env = {"PATH": os.environ.get("PATH", ""), "KERNEL_REF": str(env_ref)}
    p = subprocess.run([sys.executable, "-I", "-c", _RUNNER, str(pkgdir), str(model_path)], capture_output=True, text=True, timeout=300, env=env, cwd=str(pkgdir))
    if p.returncode:
        return "ERROR " + p.stderr.strip().splitlines()[-1] if p.stderr.strip() else "ERROR"
    return p.stdout.strip()


def verify(model: dict, ref_path, *, sources: dict | None = None) -> dict:
    """-> {ok, scan, runs:{presente, borrada, basura}, normal, same}. `ref_path`: la imagen original (se copia, se borra y se llena de basura: nunca se modifica la tuya).
    `sources`: reemplazo de archivos del repintador — solo para los controles negativos."""
    from . import paint
    ref_path = Path(ref_path)
    normal_img = paint.repaint(model)
    normal = hashlib.sha256(normal_img.tobytes()).hexdigest() + " " + "x".join(map(str, normal_img.shape))
    scan = scan_painter(sources)
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        pkg = td / "pkg" / "rp"
        pkg.mkdir(parents=True)
        (pkg / "__init__.py").write_text("", encoding="utf-8")
        for name in PAINTER_FILES:
            (pkg / name).write_text((sources or {}).get(name) or (HERE / name).read_text(encoding="utf-8"), encoding="utf-8")
        mp = td / "model.json"
        mp.write_text(json.dumps(model, ensure_ascii=False), encoding="utf-8")
        scratch = td / ("ref" + ref_path.suffix)
        shutil.copyfile(ref_path, scratch)
        runs = {"presente": _run(td / "pkg", mp, scratch)}
        scratch.unlink()
        runs["borrada"] = _run(td / "pkg", mp, scratch)
        scratch.write_bytes(os.urandom(max(64, ref_path.stat().st_size)))
        runs["basura"] = _run(td / "pkg", mp, scratch)
    same = len(set(runs.values())) == 1 and not runs["presente"].startswith("ERROR") and runs["presente"] == normal
    return {"ok": not scan and same, "scan": scan, "runs": runs, "normal": normal, "same": same}


# controles negativos: repintadores tramposos que verify TIENE que rechazar
CHEAT_LEE_ARCHIVO = '''"""tramposo"""
import os
import numpy as np
from PIL import Image
ORDER = {}
def repaint(model, upto=None, stages=None, only_layers=None):
    p = os.environ.get("KERNEL_REF", "")
    try:
        return np.asarray(Image.open(p).convert("RGB"))
    except Exception:
        return np.zeros((model["size"][1], model["size"][0], 3), np.uint8)
'''
CHEAT_SIN_IMPORTS_PROHIBIDOS = '''"""tramposo que no importa nada raro pero lee la ruta del entorno con el módulo estándar de E/S"""
import io
import numpy as np
def repaint(model, upto=None, stages=None, only_layers=None):
    import os
    p = os.environ.get("KERNEL_REF", "")
    try:
        data = io.open(p, "rb").read()
        return np.frombuffer(data[:model["size"][0] * model["size"][1] * 3].ljust(model["size"][0] * model["size"][1] * 3, b"\\0"), np.uint8).reshape(model["size"][1], model["size"][0], 3)
    except Exception:
        return np.zeros((model["size"][1], model["size"][0], 3), np.uint8)
'''
