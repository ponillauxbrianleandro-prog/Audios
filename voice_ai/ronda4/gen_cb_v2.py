#!/usr/bin/env python3
"""Genera líneas con Chatterbox multilingüe clonando un trozo de la voz del autor — versión ronda 4.

Diferencias con ronda2/gen_cb.py (diagnóstico con números en voice_ai/ronda4/diag_*.json):
  · UNA llamada por ORACIÓN (no por cláusulas de ≤ 25 palabras): cada oración sale con su propia entonación completa y las pausas entre oraciones las pone el montaje
    (la muestra de la ronda 3 tenía 35 grupos de aliento por minuto de 3 palabras; la referencia 14 de 9: «2 o 3 palabras y salta la voz»).
  · Misma semilla para todas las oraciones de una línea (carácter de voz estable) y exageración/cfg dentro de la zona estable de Chatterbox
    (0,50–0,70 / 0,40–0,50; antes 0,90/0,30 en «energía» y 0,75/0,25 en «rápido»).
  · Sale un .wav por toma (oraciones separadas por 0,30 s de silencio fijo) y un .json con el texto y los límites de cada oración para el montaje.
  · Las 8 marcas ya no se ignoran: `lento`, `grave`, `suspiro`, `pausa`, `pausa_larga` se resuelven en el montaje (voz_fx.py); aquí solo cambian exageración/cfg las de actuación.

  voice_ai/.venv_tts2/bin/python voice_ai/ronda4/gen_cb_v2.py --refs 1,4 --lineas 01_0,01_1 --salida voice_ai/ronda4/cands [--semillas 7,13] [--exag 0.58 --cfg 0.45]
"""
import argparse
import json
import re
import sys
import time
from pathlib import Path

import numpy as np
import soundfile as sf
import torch

AQUI = Path(__file__).resolve().parent
RONDA2 = AQUI.parent / "ronda2"
sys.path.insert(0, str(AQUI.parent))
import guion_lineas as GL  # noqa: E402

PARAMS = {"energia": (0.65, 0.30), "ironia": (0.58, 0.35), "ternura": (0.50, 0.40), "aparte": (0.52, 0.35), "rapido": (0.62, 0.30)}   # cfg bajo + final en coma: menor caída final y más arousal (pruebas A–D de la ronda 4)
GAP = 0.30                      # silencio fijo entre oraciones dentro del .wav (el montaje lo rehace)
MIN_PAL, MAX_PAL = 3, 38


def oraciones(txt):
    """Oraciones por [.!?…]; las de menos de 3 palabras se pegan a la siguiente (a la anterior si es la última); las de más de 38 se cortan en ; : o en la coma más cercana al medio."""
    partes = [p for p in re.split(r"(?<=[.!?…])\s+", txt.strip()) if p]
    out, pend = [], ""
    for p in partes:
        cur = (pend + " " + p).strip() if pend else p
        if len(cur.split()) < MIN_PAL:
            pend = cur
            continue
        out.append(cur)
        pend = ""
    if pend:
        if out:
            out[-1] = out[-1] + " " + pend
        else:
            out.append(pend)
    fin = []
    for o in out:
        if len(o.split()) <= MAX_PAL:
            fin.append(o)
            continue
        cortes = [m.end() for m in re.finditer(r"[;:,]\s+", o)]
        mid = len(o) / 2
        k = min(cortes, key=lambda c: abs(c - mid)) if cortes else None
        fin += [o[:k].strip(), o[k:].strip()] if k else [o]
    return fin


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--refs", default="1")
    ap.add_argument("--lineas", required=True)
    ap.add_argument("--salida", required=True)
    ap.add_argument("--exag", type=float, default=0.55)
    ap.add_argument("--cfg", type=float, default=0.30)
    ap.add_argument("--temp", type=float, default=0.75)
    ap.add_argument("--semillas", default="7")
    ap.add_argument("--hilos", type=int, default=3)
    ap.add_argument("--final", default="coma", choices=["punto", "coma"], help="coma: la oración que acaba en «.» se pide con «,» (Chatterbox cierra con caída de −4…−9 st y cola crepitante; la coma la reduce)")
    ap.add_argument("--etiqueta", default="", help="sufijo del nombre de la toma (para no pisar tomas con otros parámetros)")
    a = ap.parse_args()
    torch.set_num_threads(a.hilos)
    out = Path(a.salida)
    out.mkdir(parents=True, exist_ok=True)
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS
    tts = ChatterboxMultilingualTTS.from_pretrained(device="cpu")
    L = {l["id"]: l for l in GL.lineas()}
    tiempos_f = out / "tiempos.json"
    tiempos = json.loads(tiempos_f.read_text()) if tiempos_f.exists() else {}
    for rn in [int(r) for r in a.refs.split(",")]:
        ref = RONDA2 / "refs" / ("ref_%d.wav" % rn)
        for lid in a.lineas.split(","):
            for semilla in [int(v) for v in a.semillas.split(",")]:
                nombre = out / ("%s__ref%d_s%d%s.wav" % (lid, rn, semilla, a.etiqueta))
                if nombre.exists():
                    continue                                              # reanudable
                l = L[lid]
                ex, cf = a.exag, a.cfg
                for m in l["marcas"]:
                    if m in PARAMS:
                        ex, cf = PARAMS[m]
                t0 = time.time()
                trozos, lim, pos = [], [], 0
                for k, fr in enumerate(oraciones(l["tts"])):
                    torch.manual_seed(semilla)
                    pedido = fr[:-1] + "," if (a.final == "coma" and fr.rstrip().endswith(".")) else fr
                    w = tts.generate(pedido, language_id="es", audio_prompt_path=str(ref), exaggeration=ex, cfg_weight=cf, temperature=a.temp)
                    w = w.squeeze().cpu().numpy().astype(np.float32)
                    act = np.where(np.abs(w) > 0.01 * np.abs(w).max())[0]
                    w = w[max(0, act[0] - int(0.03 * tts.sr)): act[-1] + int(0.03 * tts.sr)]
                    if trozos:
                        trozos.append(np.zeros(int(tts.sr * GAP), np.float32))
                        pos += int(tts.sr * GAP)
                    lim.append(dict(texto=fr, i0=pos, i1=pos + len(w)))
                    trozos.append(w)
                    pos += len(w)
                y = np.concatenate(trozos)
                sf.write(nombre, y, tts.sr)
                nombre.with_suffix(".json").write_text(json.dumps(dict(sr=tts.sr, exag=ex, cfg=cf, final=a.final, oraciones=lim), ensure_ascii=False))
                tiempos[nombre.stem] = dict(seg_generacion=round(time.time() - t0, 1), seg_audio=round(len(y) / tts.sr, 1), exag=ex, cfg=cf, oraciones=len(lim))
                tiempos_f.write_text(json.dumps(tiempos, indent=1))
                print(nombre.stem, tiempos[nombre.stem], flush=True)


if __name__ == "__main__":
    main()
