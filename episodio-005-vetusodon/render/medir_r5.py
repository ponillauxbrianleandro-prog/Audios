#!/usr/bin/env python3
"""Medidores de «planitud» del bosque y de contraste entre partes del animal (ronda 5). Solo miden; no cambian nada.

  python medir_r5.py ANTES DESPUES [--mascaras DIR] [--salida informe.json]

ANTES y DESPUES son carpetas con `p_NNNN.jpg` (cuadros de 960×540 de `prueba_visual_r5.py`). Los números son aproximaciones simples (no «belleza»):
  Árboles (banda de 22–50 % de la altura, donde está el muro de troncos):
    corr_ancho_lum  correlación entre el ancho en pantalla de cada tronco (≈ cercanía) y su luminancia: más negativa = lo lejano se aclara (perspectiva aérea)
    dif_aerea       luminancia media de los troncos finos (lejos) menos la de los gruesos (cerca), en L*: más positiva = más perspectiva aérea
    redondez_cerca  (p90−p10) del perfil lateral de luminancia / media, solo troncos de ≥ 9 px: 0 = raya plana, más = más volumen
    var_tono_cerca  desvío relativo de la luminancia entre troncos cercanos (todos iguales = 0)
  Animal (con la máscara guardada por prueba_visual_r5.py, erosionada 6 px):
    parte_contraste  módulo medio del gradiente de la luminancia suavizada (σ=5) dentro del animal / luminancia media
"""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np


def _grupos(mask):
    idx = np.nonzero(mask)[0]
    if len(idx) == 0:
        return []
    cortes = np.nonzero(np.diff(idx) > 1)[0]
    ini = np.r_[idx[0], idx[cortes + 1]]
    fin = np.r_[idx[cortes], idx[-1]]
    return [(a, b) for a, b in zip(ini, fin)]


def medir_arboles(img):
    H, W = img.shape[:2]
    L = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)[..., 0].astype(np.float64)
    y0, y1 = int(0.22 * H), int(0.50 * H)
    band = L[y0:y1]
    col = band.mean(0)
    thr = np.quantile(col, 0.35)
    gr = [g for g in _grupos(col <= thr) if g[1] - g[0] >= 3]
    if len(gr) < 5:
        return None
    anchos = np.array([b - a + 1 for a, b in gr], float)
    medias = np.array([col[a:b + 1].mean() for a, b in gr])
    # perspectiva aérea: el ancho en pantalla es una medida de cercanía; si lo lejano se aclara, ancho y luminancia se correlacionan en negativo
    corr = float(np.corrcoef(anchos, medias)[0, 1]) if anchos.std() > 0 and medias.std() > 0 else 0.0
    # redondez: solo troncos cercanos (≥ 9 px de ancho), perfil lateral (p90−p10)/media
    red = []
    for (a, b), w in zip(gr, anchos):
        if w >= 9:
            p = col[a:b + 1]
            red.append((np.quantile(p, 0.9) - np.quantile(p, 0.1)) / max(p.mean(), 1.0))
    # variedad de tono entre troncos de ancho parecido (cercanos): desvío relativo de la luminancia
    cerca = medias[anchos >= 9]
    var_tono = float(cerca.std() / max(cerca.mean(), 1.0)) if len(cerca) >= 3 else None
    mitad = np.quantile(anchos, 0.5)
    dif_aerea = float(medias[anchos <= mitad].mean() - medias[anchos > mitad].mean())     # luminancia de los finos (lejos) − la de los gruesos (cerca)
    return dict(corr_ancho_lum=corr, dif_aerea=dif_aerea, redondez_cerca=float(np.mean(red)) if red else None, var_tono_cerca=var_tono, n_troncos=len(gr))


def medir_animal(img, mask):
    if mask is None or (mask > 0).sum() < 2500:
        return None
    L = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)[..., 0].astype(np.float32)
    Lb = cv2.GaussianBlur(L, (0, 0), 5.0)
    gx = cv2.Sobel(Lb, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(Lb, cv2.CV_32F, 0, 1, ksize=3)
    g = np.hypot(gx, gy)
    er = cv2.erode((mask > 0).astype(np.uint8), np.ones((13, 13), np.uint8)) > 0
    if er.sum() < 800:
        return None
    return dict(parte_contraste=float(g[er].mean() / max(L[er].mean(), 1.0)), area_px=int(er.sum()))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("antes")
    ap.add_argument("despues")
    ap.add_argument("--mascaras", default="")
    ap.add_argument("--salida", default="")
    a = ap.parse_args()
    A, D = Path(a.antes), Path(a.despues)
    M = Path(a.mascaras) if a.mascaras else D
    res = {}
    for f in sorted(D.glob("p_*.jpg")):
        n = f.stem[2:]
        fa = A / f.name
        if not fa.exists():
            continue
        ia, idd = cv2.imread(str(fa)), cv2.imread(str(f))
        fm = M / ("m_%s.png" % n)
        mk = cv2.imread(str(fm), cv2.IMREAD_GRAYSCALE) if fm.exists() else None
        r = dict(arbol_antes=medir_arboles(ia), arbol_despues=medir_arboles(idd), animal_antes=medir_animal(ia, mk), animal_despues=medir_animal(idd, mk))
        res[int(n)] = r
    def agr(clave, campo):
        par = [(r[clave + "_antes"][campo], r[clave + "_despues"][campo]) for r in res.values()
               if r[clave + "_antes"] and r[clave + "_despues"] and r[clave + "_antes"].get(campo) is not None and r[clave + "_despues"].get(campo) is not None]
        return (float(np.mean([p[0] for p in par])), float(np.mean([p[1] for p in par])), len(par)) if par else None
    resumen = {c: agr("arbol", c) for c in ("corr_ancho_lum", "dif_aerea", "redondez_cerca", "var_tono_cerca")}
    resumen["parte_contraste"] = agr("animal", "parte_contraste")
    out = dict(resumen=resumen, planos=res)
    print("medida             antes     despues   cambio   n")
    for k, v in resumen.items():
        if v:
            print("%-17s %8.3f  %8.3f  %+6.1f%%  %d" % (k, v[0], v[1], 100.0 * (v[1] - v[0]) / max(abs(v[0]), 1e-9), v[2]))
    if a.salida:
        Path(a.salida).write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
