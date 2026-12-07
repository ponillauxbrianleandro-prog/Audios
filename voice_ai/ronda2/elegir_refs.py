#!/usr/bin/env python3
"""Elige trozos de la voz del autor (ref_nueva/voz_referencia.mp3) para clonar: 8–14 s, limpios, expresivos, con su transcripción.

  voice_ai/.venv_eval/bin/python voice_ai/ronda2/elegir_refs.py
Criterio (todo medido): DNSMOS (señal ≥ 3,3 y fondo ≥ 3,8), rango F0 p5–p95 (st), desvío de energía (dB) y pal/min del trozo (≥ 150).
Ventanas = grupos de segmentos consecutivos de `trans/voz_referencia.json` (cortes en pausas de la propia grabación). Sale `ronda2/refs/ref_N.wav` (24 kHz mono) + `ronda2/refs/refs.json`.
"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
sys.path.insert(0, str(RAIZ / "voice_ai"))
import ritmo_voz as RV  # noqa: E402

SRC = RAIZ / "voice_ai" / "ref_nueva" / "voz_referencia.mp3"
SEG = json.loads((RAIZ / "voice_ai" / "ref_nueva" / "trans" / "voz_referencia.json").read_text())
OUT = AQUI / "refs"
OUT.mkdir(exist_ok=True)


def main():
    from speechmos import dnsmos
    x = RV.cargar16(SRC)
    cand = []
    for i in range(len(SEG)):
        for j in range(i, min(i + 4, len(SEG))):
            t0, t1 = SEG[i]["t0"], SEG[j]["t1"]
            if not (8.0 <= t1 - t0 <= 14.5):
                continue
            # no cruzar un corte de edición (hueco > 1,2 s entre segmentos)
            if any(SEG[k + 1]["t0"] - SEG[k]["t1"] > 1.2 for k in range(i, j)):
                continue
            texto = " ".join(s["text"].strip() for s in SEG[i: j + 1])
            cand.append((t0, t1, texto))
    print(len(cand), "ventanas candidatas", flush=True)
    filas = []
    for (t0, t1, texto) in cand:
        y = x[int(t0 * RV.SR): int(t1 * RV.SR)]
        try:
            d = dnsmos.run(y.astype(np.float32), RV.SR)
        except Exception as e:
            continue
        t, f0 = RV.f0_contorno(y)
        ok = ~np.isnan(f0)
        if ok.sum() < 100:
            continue
        s = RV.st(f0[ok], np.nanmedian(f0))
        h = int(0.02 * RV.SR)
        n = len(y) // h
        db = 20 * np.log10(np.sqrt((y[: n * h].reshape(n, h) ** 2).mean(axis=1)) + 1e-9)
        v = db > np.percentile(db, 95) - 30
        wpm = 60 * len(texto.split()) / (t1 - t0)
        filas.append(dict(t0=t0, t1=t1, texto=texto, sig=float(d["sig_mos"]), bak=float(d["bak_mos"]), rango_st=float(np.percentile(s, 95) - np.percentile(s, 5)),
                          energia_sd=float(np.std(db[v])), wpm=float(wpm)))
    buenas = [f for f in filas if f["sig"] >= 3.3 and f["bak"] >= 3.8 and f["wpm"] >= 150]
    print(len(filas), "medidas;", len(buenas), "pasan el filtro limpio y rápido", flush=True)
    for f in buenas:
        f["puntaje"] = f["rango_st"] / 14.0 + f["energia_sd"] / 7.0 + (f["sig"] - 3.3)
    buenas.sort(key=lambda f: -f["puntaje"])
    elegidas = []
    for f in buenas:
        if all(abs(f["t0"] - e["t0"]) > 20 for e in elegidas):          # separadas ≥ 20 s entre sí
            elegidas.append(f)
        if len(elegidas) == 4:
            break
    for k, f in enumerate(elegidas):
        w = OUT / ("ref_%d.wav" % (k + 1))
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", str(f["t0"]), "-t", str(f["t1"] - f["t0"]), "-i", str(SRC), "-ac", "1", "-ar", "24000", str(w)], check=True)
        f["archivo"] = w.name
        print(k + 1, "%.1f-%.1f s  rango %.1f st  energía sd %.1f dB  %d pal/min  sig %.2f bak %.2f | %s" % (f["t0"], f["t1"], f["rango_st"], f["energia_sd"], f["wpm"], f["sig"], f["bak"], f["texto"][:90]))
    (OUT / "refs.json").write_text(json.dumps(elegidas, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
