#!/usr/bin/env python3
"""Narración completa del guion v5 con la receta de la voz V2-Y:
   humanizar_v3 (prosodia viva, Kokoro + Praat) -> Seed-VC modo F0 44,1 kHz (referencia de timbre V2-Y, gamma 1,25) -> posprocesado lineal.

Reanudable: una línea = narracion_v5/linea/<id>.wav (44,1 kHz). Escribe narracion_v5/durs_pre.json (duración exacta ANTES de la conversión; la
conversión conserva el largo) y durs_v5.json (duración final). Con --solo-fuente solo hace la parte rápida (Kokoro + Praat) para fijar tiempos.

  .venv_vc/bin/python generar_narracion_v5.py --solo-fuente                  # todas las líneas: audio fuente y durs_pre.json
  .venv_vc/bin/python generar_narracion_v5.py [--ids 05b_3 13b_2] [--pasos 20] [--ref mezcla2|v2y] [--tanda 100] [--semi-extra -0.5]
--tanda N: se detiene limpiamente a los N minutos de reloj; volver a lanzar para seguir (no correr nada pesado en paralelo: la conversión se frena 10×).
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import soundfile as sf

AQUI = Path(__file__).resolve().parent
KIT = AQUI / "kit_voz_v2y" / "voz-narrador-rioplatense"
os.environ.setdefault("VOZ_SEEDVC", str(AQUI / "tools" / "seed-vc-kit"))
os.environ.setdefault("NARRACION_DIR", "narracion_v5")
sys.path.insert(0, str(AQUI))
sys.path.insert(0, str(KIT / "scripts"))
import guion_lineas  # noqa: E402
import humanizar_v3 as H  # noqa: E402
import postproceso_voz as P  # noqa: E402

OUT = AQUI / os.environ["NARRACION_DIR"]
for d in ("fuente", "vc", "linea"):
    (OUT / d).mkdir(parents=True, exist_ok=True)
REFS = {"mezcla2": KIT / "voz-final" / "referencias" / "mezcla2.wav", "v2y": KIT / "voz-final" / "voz_V2_Y.flac"}


def cargar_json(f):
    return json.loads(f.read_text()) if f.exists() else {}


def fuente(x, durs_pre):
    fj = OUT / "fuente" / f"{x['id']}.json"
    if not fj.exists():
        H.escribir(x)
    meta = json.loads(fj.read_text(encoding="utf-8"))
    durs_pre[x["id"]] = meta["dur"]
    return meta


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", nargs="*")
    ap.add_argument("--solo-fuente", action="store_true")
    ap.add_argument("--pasos", type=int, default=20)
    ap.add_argument("--cfg", type=float, default=0.7)
    ap.add_argument("--gamma", type=float, default=1.25)
    ap.add_argument("--ref", default="mezcla2", choices=list(REFS))
    ap.add_argument("--semi-extra", type=float, default=0.0, help="semitonos que se suman al calculado por línea")
    ap.add_argument("--sufijo", default="", help="sufijo del nombre de salida (para pruebas A/B sin pisar la narración)")
    ap.add_argument("--tanda", type=float, default=0)
    a = ap.parse_args()
    L = guion_lineas.lineas()
    if a.ids:
        L = [x for x in L if x["id"] in a.ids]
    durs_f = OUT / "durs_pre.json"
    durs_pre = cargar_json(durs_f)
    t0 = time.time()
    for x in L:
        fuente(x, durs_pre)
    durs_f.write_text(json.dumps(durs_pre, indent=1))
    pal = sum(len(x["pantalla"].split()) for x in L)
    seg = sum(durs_pre[x["id"]] for x in L)
    print(f"fuente lista: {len(L)} líneas · {pal} palabras · {seg/60:.2f} min · {pal/(seg/60):.0f} palabras/min · {(time.time()-t0)/60:.1f} min de reloj", flush=True)
    if a.solo_fuente:
        return

    import torch
    import convertir as CV  # del kit de la voz V2-Y (cambia de carpeta a seed-vc-kit al construir)
    c = CV.Convertidor(bf16=False, f0=True)
    r, sr_r = sf.read(str(REFS[a.ref]), dtype="float32", always_2d=True)
    ref = c.referencia(r.mean(axis=1), sr_r)
    print(f"referencia {a.ref}: {ref['segundos']:.1f} s, F0 {ref['f0_mediana_hz']:.0f} Hz", flush=True)
    durs_f2 = OUT / "durs_v5.json"
    durs = cargar_json(durs_f2)
    pend = [x for x in L if not (OUT / "linea" / f"{x['id']}{a.sufijo}.wav").exists()]
    print(f"{len(pend)} líneas pendientes · pasos {a.pasos} · cfg {a.cfg} · gamma {a.gamma}", flush=True)
    hechas = 0
    for x in pend:
        if a.tanda and (time.time() - t0) / 60 > a.tanda:
            print(f"== TANDA CUMPLIDA ({a.tanda} min): relanzar para continuar", flush=True)
            break
        meta = json.loads((OUT / "fuente" / f"{x['id']}.json").read_text(encoding="utf-8"))
        src, sr = sf.read(OUT / "fuente" / f"{x['id']}.wav", dtype="float32")
        habla = src[int(meta["lead"] * sr):]
        t = time.time()
        y = c.convertir(habla, sr, ref, a.pasos, a.cfg, 1.0, meta["semi"] + a.semi_extra, a.gamma)
        sf.write(OUT / "vc" / f"{x['id']}{a.sufijo}.wav", y, c.sr)
        fin = P.procesar(y, c.sr, meta)
        sf.write(OUT / "linea" / f"{x['id']}{a.sufijo}.wav", fin, P.SR_OUT)
        if not a.sufijo:
            durs[x["id"]] = round(len(fin) / P.SR_OUT, 3)
            durs_f2.write_text(json.dumps(durs, indent=1))
        hechas += 1
        print(f"{hechas}/{len(pend)} {x['id']} {len(fin)/P.SR_OUT:.1f}s en {time.time()-t:.0f}s · semi {meta['semi'] + a.semi_extra:.1f} · {(time.time()-t0)/60:.1f} min", flush=True)
    todas = all((OUT / "linea" / f"{x['id']}{a.sufijo}.wav").exists() for x in guion_lineas.lineas())
    print("== NARRACION: " + ("COMPLETA" if todas else "parcial"), flush=True)


if __name__ == "__main__":
    main()
