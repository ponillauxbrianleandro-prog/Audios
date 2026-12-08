#!/usr/bin/env python3
"""Hoja de comparación: la foto de libros gordos del autor (izquierda) y la mascota en la vista equivalente (derecha).
Uso: .venv_bpy/bin/python render/personajes/hoja_libro_gordo.py [salida.jpg]"""
import sys
from pathlib import Path

import cv2
import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import mascota_3d as M3  # noqa: E402

RAIZ = AQUI.parents[2]
FOTO = RAIZ / "assets" / "ref" / "libro_gordo_autor.png"
SALIDA = Path(sys.argv[1]) if len(sys.argv) > 1 else AQUI.parents[1] / "informes" / "libro_gordo" / "hoja_vs_foto.jpg"
H = 420
FOTO_PANELES = {            # (x0, y0, x1, y1) sobre la foto 1312×1199
    "canto largo": (580, 0, 1312, 392),
    "3/4": (580, 395, 1312, 756),
    "cabeza": (580, 762, 1312, 1199),
}
VISTAS = {
    "canto largo": dict(cam=(6.0, 180.0, 3.2, 70.0)),
    "3/4": dict(cam=(24.0, 35.0, 3.2, 70.0)),
    "cabeza": dict(cam=(6.0, 90.0, 3.2, 70.0)),
}


def recorte(im, alto, margen=14):
    a = im[..., 3] > 20
    ys, xs = np.where(a)
    c = im[max(0, ys.min() - margen): ys.max() + margen, max(0, xs.min() - margen): xs.max() + margen]
    fondo = np.zeros_like(c[..., :3]); fondo[:] = (118, 126, 132)
    al = c[..., 3:4].astype(np.float32) / 255
    c = (c[..., :3] * al + fondo * (1 - al)).astype(np.uint8)
    return cv2.resize(c, (int(c.shape[1] * alto / c.shape[0]), alto), interpolation=cv2.INTER_AREA)


def main():
    foto = cv2.imread(str(FOTO))
    m = M3.Mascota(px=900, muestras=64, sombra=False, hilos=4)
    filas = []
    for nombre, (x0, y0, x1, y1) in FOTO_PANELES.items():
        izq = foto[y0:y1, x0:x1]
        izq = cv2.resize(izq, (int(izq.shape[1] * H / izq.shape[0]), H), interpolation=cv2.INTER_AREA)
        P = dict(VISTAS[nombre], patas_local=[(0.255, -0.165, -0.50), (0.255, 0.165, -0.50), (-0.255, -0.165, -0.50), (-0.255, 0.165, -0.50)])
        tmp = Path("/tmp") / ("hlg_%s.png" % nombre.replace("/", "_").replace(" ", "_"))
        m.render(P, tmp)
        der = recorte(cv2.imread(str(tmp), cv2.IMREAD_UNCHANGED), H)
        tmp.unlink()
        ancho = max(izq.shape[1], der.shape[1])
        fila = np.hstack([cv2.copyMakeBorder(izq, 0, 0, 0, 12, cv2.BORDER_CONSTANT, value=(255, 255, 255)),
                          cv2.copyMakeBorder(der, 0, 0, 0, 0, cv2.BORDER_CONSTANT, value=(118, 126, 132))])
        cv2.putText(fila, "foto del autor: " + nombre, (10, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2, cv2.LINE_AA)
        cv2.putText(fila, "mascota", (izq.shape[1] + 24, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2, cv2.LINE_AA)
        filas.append(fila)
    W = max(f.shape[1] for f in filas)
    filas = [cv2.copyMakeBorder(f, 0, 0, 0, W - f.shape[1], cv2.BORDER_CONSTANT, value=(255, 255, 255)) for f in filas]
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(SALIDA), np.vstack(filas), [cv2.IMWRITE_JPEG_QUALITY, 90])
    print("hoja:", SALIDA)


if __name__ == "__main__":
    main()
