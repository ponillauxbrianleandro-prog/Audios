#!/usr/bin/env python3
"""Narración completa del guion v4: humanizar (prosodia) -> Seed-VC (modo F0) -> posprocesado lineal.
Reanudable: una línea = narracion/linea/<id>.wav (44,1 kHz). Escribe narracion/durs_v4.json (duración final de cada línea).

  .venv_vc/bin/python generar_narracion_v4.py [--ids 01_0 15_0] [--pasos 20] [--cfg 0.7] [--tanda 110] [--limite N]
--tanda N: se detiene limpiamente a los N minutos de reloj (los procesos en segundo plano duran ≤ 2 h); volver a lanzar para seguir.
"""
import argparse, json, os, sys, time
from pathlib import Path
import numpy as np, soundfile as sf
AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
os.environ["VC_F0"] = "1"
import guion_lineas, humanizar_v2 as H, postproceso_voz as P
import torch
from vc_convert import VC           # cambia el directorio de trabajo a tools/seed-vc

REF = AQUI / "voces" / "voz_final_referencia_t22.mp3"
OUT = AQUI / "narracion"
for d in ("fuente", "vc", "linea"):
    (OUT / d).mkdir(parents=True, exist_ok=True)

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", nargs="*"); ap.add_argument("--pasos", type=int, default=20); ap.add_argument("--cfg", type=float, default=0.7)
    ap.add_argument("--tanda", type=float, default=0); ap.add_argument("--limite", type=int)
    a = ap.parse_args()
    L = guion_lineas.lineas()
    if a.ids:
        L = [x for x in L if x["id"] in a.ids]
    if a.limite:
        L = L[: a.limite]
    vc = VC(device=torch.device("cpu"))
    durs_f = OUT / "durs_v4.json"
    durs = json.loads(durs_f.read_text()) if durs_f.exists() else {}
    t0 = time.time(); hechas = 0
    pend = [x for x in L if not (OUT / "linea" / f"{x['id']}.wav").exists()]
    voz_min = sum(len(x["pantalla"].split()) for x in pend) / 150
    print(f"{len(pend)} líneas pendientes (~{voz_min:.0f} min de voz) · pasos {a.pasos} cfg {a.cfg}", flush=True)
    for x in pend:
        if a.tanda and (time.time() - t0) / 60 > a.tanda:
            print(f"== TANDA CUMPLIDA ({a.tanda} min): relanzar para continuar", flush=True); break
        fj = OUT / "fuente" / f"{x['id']}.json"
        if not fj.exists():
            H.escribir(x)
        meta = json.loads(fj.read_text(encoding="utf-8"))
        src, sr = sf.read(OUT / "fuente" / f"{x['id']}.wav", dtype="float32")
        habla = src[int(meta["lead"] * sr):]
        tmp = OUT / "vc" / f"_src_{x['id']}.wav"; sf.write(tmp, habla, sr)
        sr2, y = vc.convertir(tmp, REF, a.pasos, cfg=a.cfg, f0=True, semitonos=meta["semi"])
        sf.write(OUT / "vc" / f"{x['id']}.wav", y, sr2); tmp.unlink(missing_ok=True)
        fin = P.procesar(y, sr2, meta)
        sf.write(OUT / "linea" / f"{x['id']}.wav", fin, P.SR_OUT)
        durs[x["id"]] = round(len(fin) / P.SR_OUT, 3); durs_f.write_text(json.dumps(durs, indent=1))
        hechas += 1
        print(f"{hechas}/{len(pend)} {x['id']} {durs[x['id']]}s · {(time.time()-t0)/60:.1f} min", flush=True)
    print("== NARRACION: " + ("COMPLETA" if all((OUT / 'linea' / f"{x['id']}.wav").exists() for x in guion_lineas.lineas()) else "parcial"), flush=True)
