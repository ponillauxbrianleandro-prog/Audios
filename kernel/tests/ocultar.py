"""Hace que bibliotecas que SÍ están instaladas parezcan NO instaladas, dentro de este proceso.

Se usa para probar Kernel como lo ve el ejecutable empaquetado, Termux y el entorno limpio de GitHub Actions: sin OpenCV, scikit-image, trimesh ni PyTorch.
No se pone `sys.modules[nombre] = None`: eso deja «huellas» que un entorno realmente limpio no tiene (SciPy mira `'torch' in sys.modules` y, al encontrar un None,
se cae con `'NoneType' object has no attribute 'Tensor'`). Acá el buscador de rutas de Python simplemente no encuentra esos nombres:
`import cv2` → ModuleNotFoundError, `importlib.util.find_spec("cv2")` → None, y `"cv2" in sys.modules` → False, igual que si no estuvieran.
"""
import importlib
import importlib.machinery
import sys

OPCIONALES = ("cv2", "skimage", "trimesh", "torch", "torchvision")


def ocultar(nombres=OPCIONALES):
    nombres = frozenset(nombres)

    class _BuscadorSinEllas(importlib.machinery.PathFinder):
        @classmethod
        def find_spec(cls, fullname, path=None, target=None):
            if fullname.partition(".")[0] in nombres:
                return None
            return super().find_spec(fullname, path, target)

    for m in [m for m in sys.modules if m.partition(".")[0] in nombres]:     # si ya se importaron, se olvidan
        del sys.modules[m]
    i = next((i for i, f in enumerate(sys.meta_path) if f is importlib.machinery.PathFinder), None)
    if i is None:
        sys.meta_path.append(_BuscadorSinEllas)
    else:
        sys.meta_path[i] = _BuscadorSinEllas
    importlib.invalidate_caches()
    return nombres
