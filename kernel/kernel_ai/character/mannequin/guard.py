"""Prueba de aislamiento del generador: el código que DIBUJA (maniquí, estilizadores, invención, planificador) no puede leer imágenes de la persona.

La garantía de «nada de recortar y pegar» no depende de que alguien lo prometa: el generador recibe una ficha de diseño (≤ 8 KB de texto cerrado) y una pose, y su código
ni siquiera tiene a mano los módulos que leen píxeles del usuario. Este archivo revisa eso con el árbol de sintaxis (sin ejecutar nada) y lo usan las pruebas, el informe
de cada corrida y el arnés de aceptación. Cada revisión tiene su control negativo en `tests/test_mannequin.py`: un generador tramposo TIENE que ser marcado."""
from __future__ import annotations

import ast
from pathlib import Path

# módulos de Kernel que leen o procesan imágenes del usuario: el generador no puede importarlos (ni de forma relativa ni absoluta)
FORBIDDEN_MODULES = frozenset({"seeing", "fit", "parsing", "cutout", "library", "rig", "puppet", "reconstruct", "trainer", "segment", "animate", "body3d", "poses2d"})
# llamadas que leen archivos de imagen o de datos desde el generador
FORBIDDEN_CALLS = frozenset({"Image.open", "Image.frombytes", "Image.frombuffer", "np.load", "numpy.load", "open", "imageio.imread", "cv2.imread", "plt.imread"})


def _dotted(node: ast.AST) -> str:
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
    return ".".join(reversed(parts))


def scan_source(src: str, filename: str = "<fuente>") -> list:
    """-> lista de violaciones [{file, line, what}]: importa un módulo que lee imágenes, o llama a algo que lee archivos."""
    out = []
    tree = ast.parse(src, filename)
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            mods = set((node.module or "").split("."))
            mods.update(a.name for a in node.names)
            bad = sorted(mods & FORBIDDEN_MODULES)
            if bad:
                out.append({"file": filename, "line": node.lineno, "what": "importa " + ", ".join(bad)})
        elif isinstance(node, ast.Import):
            for a in node.names:
                bad = sorted(set(a.name.split(".")) & FORBIDDEN_MODULES)
                if bad:
                    out.append({"file": filename, "line": node.lineno, "what": "importa " + ", ".join(bad)})
        elif isinstance(node, ast.Call):
            name = _dotted(node.func)
            if name in FORBIDDEN_CALLS:
                out.append({"file": filename, "line": node.lineno, "what": f"llama a {name}()"})
    return out


def scan_files(paths) -> dict:
    """-> {archivo: [violaciones]} solo con los que tienen alguna."""
    res = {}
    for p in paths:
        p = Path(p)
        v = scan_source(p.read_text(encoding="utf-8"), p.name)
        if v:
            res[p.name] = v
    return res


def generator_files() -> list:
    """Los archivos del generador: todo el paquete del maniquí menos este revisor, más el planificador."""
    here = Path(__file__).resolve().parent
    files = [p for p in sorted(here.glob("*.py")) if p.name != "guard.py"]
    files += sorted((here.parent.parent / "agent").glob("*.py"))
    return files


def scan_generator() -> dict:
    """Revisión completa: {"files": n, "violations": {archivo: [...]}}."""
    files = generator_files()
    return {"files": len(files), "violations": scan_files(files)}
