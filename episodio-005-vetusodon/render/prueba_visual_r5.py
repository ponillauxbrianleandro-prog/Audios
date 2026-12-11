#!/usr/bin/env python3
"""Cuadros de prueba para comparar antes/después de los cambios de árboles y animal (ronda 5). Renderiza UN cuadro por plano con el motor actual.

  python prueba_visual_r5.py --salida DIR [--planos 24,133,...] [--conjunto 24] [--frac 0.5] [--mitad]

--conjunto N elige N planos de paisaje repartidos por bioma y acción (determinista); --frac es la fracción de la duración del plano donde se toma el cuadro;
--mitad guarda a 960×540 (para hojas de contacto). Corre con `nice` alto y pocos hilos de numba para no pelear con otros trabajos.
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("NUMBA_NUM_THREADS", "2")
AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))


def conjunto(planos, n):
    por = {}
    for i, p in enumerate(planos):
        if p["modo"] == "paisaje":
            por.setdefault(p["bioma"], []).append(i)
    pesos = {"bosque": 6, "seco": 5, "ladera": 4, "ribera": 4, "extincion": 3}
    tot = sum(pesos.values())
    sel = []
    for b, lst in por.items():
        k = max(1, round(n * pesos.get(b, 2) / tot))
        # elegir planos con acciones distintas, repartidos a lo largo de la lista
        vistos, cand = set(), []
        for i in lst:
            a = planos[i]["accion"]
            if a not in vistos:
                vistos.add(a)
                cand.append(i)
        paso = max(1, len(cand) / k)
        sel += [cand[int(j * paso)] for j in range(min(k, len(cand)))]
    return sorted(sel)[:n]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", required=True)
    ap.add_argument("--planos", default="")
    ap.add_argument("--conjunto", type=int, default=0)
    ap.add_argument("--frac", type=float, default=0.5)
    ap.add_argument("--mitad", action="store_true")
    a = ap.parse_args()
    try:
        os.nice(12)
    except OSError:
        pass
    out = Path(a.salida)
    out.mkdir(parents=True, exist_ok=True)
    planos = json.loads((AQUI / "planos.json").read_text())
    ids = [int(v) for v in a.planos.split(",") if v] if a.planos else conjunto(planos, a.conjunto)
    from pipeline import Pipeline
    import cv2
    P = Pipeline()
    for i in ids:
        f = out / ("p_%04d.jpg" % i)
        if f.exists():
            continue
        pl = P.planos[i]
        t0 = time.time()
        img = P.final(i, max(0.0, min(pl["dur"], a.frac * pl["dur"])))
        if a.mitad:
            img = cv2.resize(img, (960, 540), interpolation=cv2.INTER_AREA)
        cv2.imwrite(str(f), img[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 92])
        try:                                                  # máscara del animal (de la última escena 3D dibujada) para medir el contraste entre partes
            m = getattr(P, "_E3", None)
            m = None if m is None else m.mask_animal
            if m is not None and float(m.max()) > 0.5 and pl["modo"] == "paisaje":
                mm = cv2.resize((m > 0.95).astype("uint8") * 255, (960, 540), interpolation=cv2.INTER_NEAREST)
                cv2.imwrite(str(out / ("m_%04d.png" % i)), mm)
        except Exception as ex:                               # pragma: no cover
            print("sin máscara:", ex)
        print("plano %d (%s/%s/%s) %.0f s  foco %.1f m" % (i, pl["bioma"], pl["accion"], pl["modo"], time.time() - t0, getattr(getattr(P, "_E3", None), "zf_ult", -1.0)), flush=True)
    (out / "planos.json").write_text(json.dumps(ids))


if __name__ == "__main__":
    main()
