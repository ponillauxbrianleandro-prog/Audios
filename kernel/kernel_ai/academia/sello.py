"""El sello «sin la referencia»: vuelve a dibujar el cuaderno aparte, con la copia de la imagen presente, borrada y cambiada por basura; tienen que salir los
mismos bytes. Además revisa que el lienzo no importe nada capaz de leer una imagen."""
from __future__ import annotations

import ast
import json
import subprocess
import sys
from pathlib import Path

from .. import aislado
from . import lienzo

PERMITIDOS = {"__future__", "hashlib", "numpy", "paint", "vector", "errors", "replica", "character", "core"}


def revisar_lienzo(ruta=None) -> list:
    """Importaciones del lienzo (y del pincel) que no están permitidas."""
    malas = []
    rutas = [Path(ruta or lienzo.__file__)]
    from ..character.replica import paint, vector
    rutas += [Path(paint.__file__), Path(vector.__file__)]
    for p in rutas:
        for n in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            if isinstance(n, ast.Import):
                nombres = [a.name.split(".")[0] for a in n.names]
            elif isinstance(n, ast.ImportFrom):
                nombres = (n.module or "").split(".") if n.module else [a.name for a in n.names]
                nombres = [x for x in nombres if x]
            elif isinstance(n, ast.Call) and getattr(n.func, "id", getattr(n.func, "attr", "")) in ("open", "__import__", "exec", "eval", "load", "read_bytes"):
                malas.append(f"{p.name}: llama a {getattr(n.func, 'id', getattr(n.func, 'attr', ''))}")
                continue
            else:
                continue
            malas += [f"{p.name}: importa {x}" for x in nombres if x not in PERMITIDOS]
    return malas


_CODIGO = ("import sys, json; sys.path.insert(0, sys.argv[1]); from kernel_ai.academia import cuaderno, lienzo; "
           "c = cuaderno.Cuaderno.de_dict(json.load(sys.stdin)); print(lienzo.firma(c.dibujar()))")


def sellar(cu, ref_path, firma_esperada: str, *, trabajo) -> dict:
    texto = cu.texto()
    if aislado.hay_python_aparte():
        raiz = str(Path(__file__).resolve().parents[2])

        def correr():
            r = subprocess.run([sys.executable, "-I", "-c", _CODIGO, raiz], input=texto.encode("utf-8"), capture_output=True, cwd=str(trabajo), timeout=1800)
            if r.returncode:
                raise RuntimeError(r.stderr.decode("utf-8", "replace")[-300:])
            return r.stdout.decode().strip()
    else:
        from .cuaderno import Cuaderno

        def correr():
            return lienzo.firma(Cuaderno.de_dict(json.loads(texto)).dibujar())

    res, abiertos = aislado.repetir_sin_la_imagen(ref_path, trabajo, correr)
    importa = revisar_lienzo()
    ok = all(v == firma_esperada for v in res.values()) and len(res) == 3 and not abiertos and not importa
    return {"ok": ok, "corridas": {k: v[:16] for k, v in res.items()}, "esperada": firma_esperada[:16], "abiertos": abiertos,
            "importaciones_prohibidas": importa, "modo": aislado.modo()}
