"""Arma packaging/kernel.ico (varios tamaños) a partir del ícono de la interfaz web. Un solo dibujo en todos lados. Uso: python packaging/make_icon.py"""
from pathlib import Path

from PIL import Image

AQUI = Path(__file__).resolve().parent
SRC = AQUI.parent / "kernel_ai" / "ui" / "icons" / "icon-512.png"
im = Image.open(SRC).convert("RGBA")
im.save(AQUI / "kernel.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print("escrito", AQUI / "kernel.ico")
