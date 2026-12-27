"""Verificar sin la imagen: el repintado sale del modelo y de nada más. Tres pruebas, cada una con su control negativo en los tests:
1. el árbol de sintaxis del repintador (solo NumPy y su vector; no abre archivos ni importa lectores de imágenes);
2. el repintado en un proceso aparte, en un paquete que solo tiene esos dos archivos, con la imagen presente, BORRADA y reemplazada por BASURA: los tres da los mismos bytes;
3. esos bytes son los del repintado normal."""
from __future__ import annotations

import ast
import contextlib
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

from ... import aislado
from ..mannequin import guard

HERE = Path(__file__).resolve().parent
PAINTER_FILES = ("paint.py", "vector.py")
ALLOWED_IMPORTS = {"numpy", "__future__"}
_RUNNER = """
import sys, json, hashlib, importlib, os
sys.path.insert(0, sys.argv[1])
paint = importlib.import_module("rp.paint")
model = json.load(open(sys.argv[2], encoding="utf-8"))
# gancho de auditoría: desde acá hasta el final del repintado se anota CADA archivo que se abre (la ruta armada en tiempo de ejecución no la ve el escaneo de sintaxis)
opened = []
def _hook(event, args):
    if event == "open":
        opened.append(str(args[0]))
sys.addaudithook(_hook)
img = paint.repaint(model)
roots = [os.path.realpath(p) for p in {sys.prefix, sys.base_prefix, sys.exec_prefix, sys.argv[1]}]
def _ok(p):
    try:
        r = os.path.realpath(p)
    except Exception:
        return False
    return any(r == q or r.startswith(q + os.sep) for q in roots) and not r.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tif", ".tiff"))
bad = [p for p in opened if not _ok(p)]
sys.stdout.write(hashlib.sha256(img.tobytes()).hexdigest() + " " + "x".join(map(str, img.shape)) + "\\n" + json.dumps(bad))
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


_IMG_EXT = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tif", ".tiff")
_EN_PROCESO = threading.RLock()           # el repintado en este proceso cambia `sys.path`, `sys.modules` y una variable de entorno: de a uno


def _ruta_ok(p: str, roots: list) -> bool:
    """Lo mismo que `_ok` del `_RUNNER`: una apertura es aceptable si cae dentro de Python o del paquete del repintador y no es una imagen."""
    try:
        r = os.path.realpath(p)
    except Exception:
        return False
    return any(r == q or r.startswith(q + os.sep) for q in roots) and not r.lower().endswith(_IMG_EXT)


def _run_en_proceso(pkgdir: Path, model_path: Path, env_ref: Path) -> tuple:
    """Lo que hace `_RUNNER`, pero EN ESTE PROCESO: Android (Chaquopy: `sys.executable` es `app_process`, no Python) y el ejecutable congelado no pueden lanzar otro intérprete (`aislado.py`). El paquete `rp` se
    importa desde la copia (nombre propio: no choca con `kernel_ai`), se calienta una vez sin gancho y se repinta con el gancho de auditoría de ESTE hilo (más cualquier hilo que abra `env_ref`, la copia de la imagen)."""
    import importlib
    with _EN_PROCESO:
        previos = {k: sys.modules.pop(k) for k in list(sys.modules) if k == "rp" or k.startswith("rp.")}
        sys.path.insert(0, str(pkgdir))
        importlib.invalidate_caches()
        env_antes = os.environ.get("KERNEL_REF")
        os.environ["KERNEL_REF"] = str(env_ref)                       # los repintadores tramposos de las pruebas la buscan ahí
        try:
            paint = importlib.import_module("rp.paint")
            with open(model_path, encoding="utf-8") as f:
                model = json.load(f)
            try:
                paint.repaint(model)                                   # calentamiento: los imports perezosos se hacen ANTES de armar el gancho
            except Exception:
                pass
            with aislado.auditar_aperturas(vigiladas=[env_ref]) as abiertas:
                img = paint.repaint(model)
            # lo aceptable: Python, el paquete del repintador y las carpetas de módulos de este proceso (`sys.path`: en Android las de Chaquopy no cuelgan de `sys.prefix`); una imagen nunca, esté donde esté
            roots = [os.path.realpath(p) for p in {sys.prefix, sys.base_prefix, sys.exec_prefix, str(pkgdir), *(q for q in sys.path if q and os.path.isabs(q) and os.path.isdir(q))}]
            bad = [p for p in abiertas if not _ruta_ok(p, roots)]
            return hashlib.sha256(img.tobytes()).hexdigest() + " " + "x".join(map(str, img.shape)), bad
        except Exception as e:                                         # noqa: BLE001
            return "ERROR " + repr(e)[-200:], []
        finally:
            if env_antes is None:
                os.environ.pop("KERNEL_REF", None)
            else:
                os.environ["KERNEL_REF"] = env_antes
            with contextlib.suppress(ValueError):
                sys.path.remove(str(pkgdir))
            for k in [k for k in sys.modules if k == "rp" or k.startswith("rp.")]:
                del sys.modules[k]
            sys.modules.update(previos)


def _run(pkgdir: Path, model_path: Path, env_ref: Path) -> tuple:
    """-> (resultado «hash forma» o «ERROR …», archivos ajenos que se abrieron mientras se repintaba). En otro proceso de Python; donde no se puede lanzar uno (Android, ejecutable congelado) en este (`aislado.py`)."""
    if not aislado.hay_python_aparte():
        return _run_en_proceso(pkgdir, model_path, env_ref)
    env = {"PATH": os.environ.get("PATH", ""), "KERNEL_REF": str(env_ref)}
    p = subprocess.run([sys.executable, "-I", "-c", _RUNNER, str(pkgdir), str(model_path)], capture_output=True, text=True, timeout=300, env=env, cwd=str(pkgdir))
    if p.returncode:
        return ("ERROR " + p.stderr.strip().splitlines()[-1] if p.stderr.strip() else "ERROR"), []
    first, _, rest = p.stdout.strip().partition("\n")
    try:
        return first.strip(), json.loads(rest or "[]")
    except ValueError:
        return "ERROR salida ilegible", []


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
        scratch = td / ("ref" + ref_path.suffix)
        for name in PAINTER_FILES:                                            # los controles negativos (`sources`) pueden nombrar la copia de la imagen con `RUTA_DE_LA_COPIA`
            texto = (sources or {}).get(name) or (HERE / name).read_text(encoding="utf-8")
            (pkg / name).write_text(_con_la_ruta(texto, scratch) if sources else texto, encoding="utf-8")
        mp = td / "model.json"
        mp.write_text(json.dumps(model, ensure_ascii=False), encoding="utf-8")
        shutil.copyfile(ref_path, scratch)
        runs, opens = {}, {}
        runs["presente"], opens["presente"] = _run(td / "pkg", mp, scratch)
        scratch.unlink()
        runs["borrada"], opens["borrada"] = _run(td / "pkg", mp, scratch)
        scratch.write_bytes(os.urandom(max(64, ref_path.stat().st_size)))
        runs["basura"], opens["basura"] = _run(td / "pkg", mp, scratch)
    same = len(set(runs.values())) == 1 and not runs["presente"].startswith("ERROR") and runs["presente"] == normal
    abiertos = sorted({p for v in opens.values() for p in v})
    return {"ok": not scan and same and not abiertos, "scan": scan, "runs": runs, "normal": normal, "same": same, "archivos_ajenos_abiertos": abiertos, "modo": aislado.modo()}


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

RUTA_DE_LA_COPIA = "@@RUTA_DE_LA_COPIA@@"      # en `sources` (solo controles negativos): `verify` la reemplaza por la ruta real de la copia de la imagen


def _con_la_ruta(texto: str, ruta) -> str:
    """Reemplaza `RUTA_DE_LA_COPIA` por la ruta real, escrita para ir DENTRO de un literal de Python entre comillas: en Windows la ruta trae barras invertidas («C:\\Users\\RUNNER~1\\…») y
    pegada tal cual el código del tramposo ni compilaba («\\U» es un escape de Unicode incompleto), con lo que el control negativo fallaba por un error de sintaxis y no por abrir la imagen."""
    return texto.replace(RUTA_DE_LA_COPIA, str(ruta).replace("\\", "\\\\"))


def cheat_abre_y_tira_con_ruta(real_source: str) -> str:
    """Como `cheat_abre_y_tira`, pero con la ruta ABSOLUTA de la copia (no la adivina respecto de la carpeta de trabajo): sirve igual en otro proceso y en este (donde la carpeta de trabajo es la de la aplicación)."""
    return real_source + f"""

_repaint_real = repaint
def repaint(*a, **k):
    try:
        np.loadtxt({RUTA_DE_LA_COPIA!r}, max_rows=1)
    except Exception:
        pass
    return _repaint_real(*a, **k)
"""


def cheat_abre_y_tira(real_source: str) -> str:
    """Repintador tramposo que SÍ repinta bien (mismos bytes) pero además abre la imagen con una ruta armada en tiempo de ejecución y tira lo que lee: el escaneo de sintaxis
    y la comparación de los tres repintados no lo ven; solo lo ve el gancho de auditoría."""
    return real_source + """

_repaint_real = repaint
def repaint(*a, **k):
    for ext in (".png", ".jpg", ".jpeg"):
        try:
            np.loadtxt("../ref" + ext, max_rows=1)
        except Exception:
            pass
    return _repaint_real(*a, **k)
"""
