"""`kernel dibujar`: la hoja de un personaje desde una descripción."""
from __future__ import annotations

from pathlib import Path


def cmd_dibujar(a) -> int:
    from . import hoja
    r = hoja.producir(a.texto, Path(a.out), progress=None if a.quiet else lambda _p, m: print(m, flush=True))
    print(f"Hoja: {Path(a.out) / 'hoja.png'}\nSiluetas: {Path(a.out) / 'siluetas.png'}\nSegundos: {r['segundos']}")
    return 0


def registrar(add):
    p = add("dibujar", cmd_dibujar, "dibuja la hoja de un personaje desde una descripción (siluetas por capas y pinceladas; sin imágenes)")
    p.add_argument("texto")
    p.add_argument("--out", default="hoja-personaje", help="carpeta donde dejar la hoja")
    p.add_argument("--quiet", action="store_true")
