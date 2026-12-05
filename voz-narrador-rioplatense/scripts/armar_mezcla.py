#!/usr/bin/env python3
"""Arma una referencia de timbre "mezcla" uniendo trozos de las referencias por hablante (salida de armar_referencias.py).

Cada referencia por hablante (work/ref/clips/<hablante>.wav) es una concatenación de grabaciones separadas por silencio digital
(compuerta de ruido). Esta herramienta las vuelve a separar en esos silencios (>= 0,15 s de ceros), numera los trozos desde 0
y los une en el orden pedido con 0,2 s de aire. El timbre y el brillo de la voz convertida siguen a esta referencia: mezclar
una voz de estudio (opaca) con una de Common Voice (brillante) fue lo que dio el brillo y el cuerpo de narrador de V2-Y.

Receta de las referencias usadas (22,05 kHz):
  mezcla2 (la de V2-Y):  g8784:1  22e4dbfb1dfd:0  g8784:3  22e4dbfb1dfd:1  22e4dbfb1dfd:2
  mezcla3 (menos parecida al original, pero con tramos que el detector marca como sintéticos):
                         g7049:0  22e4dbfb1dfd:0  g7049:1  22e4dbfb1dfd:1  g7049:3  22e4dbfb1dfd:2

Uso: python3 armar_mezcla.py salida.wav hablante:trozo [hablante:trozo ...] [--carpeta $VOZ_TRABAJO/ref/clips]
"""
import argparse
import os
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

SR = 22050


def trozos(ruta, minimo_silencio=0.15):
    x, sr = sf.read(str(ruta), dtype="float32")
    assert sr == SR, f"{ruta}: se esperaba {SR} Hz y tiene {sr}"
    ceros = np.abs(x) < 1e-6
    salida, inicio, i = [], 0, 0
    while i < len(x):
        if ceros[i]:
            j = i
            while j < len(x) and ceros[j]:
                j += 1
            if j - i >= minimo_silencio * SR:
                salida.append(x[inicio:i])
                inicio = j
            i = j
        else:
            i += 1
    salida.append(x[inicio:])
    return salida


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("salida")
    ap.add_argument("trozos", nargs="+", help="hablante:número de trozo (desde 0), en el orden de la mezcla")
    ap.add_argument("--carpeta", default=str(Path(os.environ.get("VOZ_TRABAJO", "./trabajo")) / "ref" / "clips"))
    a = ap.parse_args()
    cache, orden = {}, []
    for t in a.trozos:
        h, n = t.rsplit(":", 1)
        if h not in cache:
            cache[h] = trozos(Path(a.carpeta) / f"{h}.wav")
            print(f"{h}: trozos de {[round(len(c) / SR, 1) for c in cache[h]]} s")
        orden.append(cache[h][int(n)])
    aire = np.zeros(int(0.2 * SR), dtype="float32")
    mezcla = np.concatenate([p for c in orden for p in (c, aire)][:-1])
    sf.write(a.salida, mezcla, SR)
    print(f"{a.salida}: {len(mezcla) / SR:.1f} s")


if __name__ == "__main__":
    sys.exit(main())
