"""Trabajo pesado repartido en procesos (cada uno con su propio Python): el pintado a pincel es casi todo código de Python y los hilos no lo aceleran.

El resultado es el mismo que en serie (cada cuadro se pinta solo con sus datos y la misma semilla). Donde no se pueden lanzar procesos (Android, o un script sin `if __name__ == "__main__"`)
corre en serie, sin fallar."""
from __future__ import annotations

import multiprocessing
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from pathlib import Path


def pintar_uno(t: dict):
    """Un cuadro pintado a pincel mirando su vista. `t`: img, figura, partes, z, modo, paleta."""
    from . import pintar2d
    return pintar2d.pintar(t["img"], figura=t["figura"], partes=t["partes"], profundidad=t["z"], modo=t["modo"], paleta=t["paleta"])["imagen"]


def _principal_protegido() -> bool:
    """Los procesos nuevos vuelven a importar el programa principal: si no está protegido con `__name__`, lo correrían entero otra vez."""
    if getattr(sys, "frozen", False):                                     # el ejecutable empaquetado llama a freeze_support()
        return True
    ruta = getattr(sys.modules.get("__main__"), "__file__", None)
    if not ruta:                                                          # -c o intérprete interactivo: no se reimporta nada
        return True
    try:
        return "__main__" in Path(ruta).read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return False


def procesos_posibles(trabajos: int) -> int:
    """Cuántos procesos conviene usar (1 = en serie)."""
    if os.environ.get("KERNEL_SIN_PROCESOS") == "1" or hasattr(sys, "getandroidapilevel") or multiprocessing.parent_process() is not None:
        return 1
    n = min(4, os.cpu_count() or 1, trabajos)
    return n if n > 1 and _principal_protegido() else 1


def repartir(f, trabajos: list) -> list:
    """[f(t) for t in trabajos] en procesos aparte; si no se puede (o se cae un proceso), en serie."""
    n = procesos_posibles(len(trabajos))
    if n > 1:
        try:
            with ProcessPoolExecutor(max_workers=n, mp_context=multiprocessing.get_context("spawn")) as equipo:
                return list(equipo.map(f, trabajos))
        except (BrokenProcessPool, OSError, RuntimeError):
            pass
    return [f(t) for t in trabajos]
