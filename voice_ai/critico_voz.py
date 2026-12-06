#!/usr/bin/env python3
"""Crítico de voz (los «oídos» del plan v3): mide una locución con instrumentos y la compara con la voz de referencia V2-Y.

  voice_ai/.venv_ears/bin/python critico_voz.py archivo1.wav [archivo2.wav …] [--ref ruta] [--json salida.json]
  desde otro script:  import critico_voz as CV ; m = CV.medir(ruta) ; CV.veredicto(m, CV.REFERENCIA)

Mide: pico, RMS, factor de cresta, % de muestras recortadas, F0 mediana y rango (semitonos), HNR (relación armónico/ruido: baja = áspera, «gárgara»),
jitter y shimmer, centroide espectral, reparto de energía por bandas (50-200, 200-500, 500-1k, 1-2k, 2-4k, 4-8k, 8-12k Hz) y planitud espectral sobre 4 kHz
(alta = siseo/ruido de vocoder).  Los umbrales salen de V2-Y (voz que el autor quiere) y de las metas del kit de voz.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import parselmouth
from parselmouth.praat import call
from scipy.signal import welch

SR = 24000
AQUI = Path(__file__).resolve().parent
REF_AUDIO = AQUI.parent / "episodio-005-vetusodon" / "assets" / "ref_local" / "voz_V2_Y.mp3"
BANDAS = dict(b50_200=(50, 200), b200_500=(200, 500), b500_1k=(500, 1000), b1k_2k=(1000, 2000), b2k_4k=(2000, 4000), b4k_8k=(4000, 8000), b8k_12k=(8000, 12000))


def leer(ruta, sr=SR):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(ruta), "-f", "f32le", "-ac", "1", "-ar", str(sr), "-"], capture_output=True, check=True).stdout
    return np.frombuffer(r, np.float32).copy()


def medir(ruta_o_x, sr=SR):
    x = leer(ruta_o_x, sr) if not isinstance(ruta_o_x, np.ndarray) else ruta_o_x.astype(np.float32)
    x = x[np.abs(x) > 1e-4]                                   # fuera el silencio digital
    pico = float(np.max(np.abs(x)))
    rms = float(np.sqrt(np.mean(x ** 2)))
    snd = parselmouth.Sound(x.astype(np.float64), sr)
    f0 = snd.to_pitch(time_step=0.01, pitch_floor=70, pitch_ceiling=300).selected_array["frequency"]
    f0 = f0[f0 > 0]
    hnr = call(snd.to_harmonicity_cc(0.01, 70, 0.1, 4.5), "Get mean", 0, 0)
    pp = call(snd, "To PointProcess (periodic, cc)", 70, 300)
    jit = call(pp, "Get jitter (local)", 0, 0, 0.0001, 0.02, 1.3)
    shim = call([snd, pp], "Get shimmer (local)", 0, 0, 0.0001, 0.02, 1.3, 1.6)
    f, P = welch(x, sr, nperseg=2048)
    tot = 10 * np.log10(P.sum() + 1e-12)
    bandas = {k: round(float(10 * np.log10(P[(f >= a) & (f < b)].sum() + 1e-12) - tot), 1) for k, (a, b) in BANDAS.items()}
    alta = P[(f >= 4000) & (f < 11000)] + 1e-14
    planitud = float(np.exp(np.mean(np.log(alta))) / np.mean(alta))
    return dict(dur_s=round(len(x) / sr, 2), pico=round(pico, 3), rms_db=round(float(20 * np.log10(rms + 1e-9)), 1),
                cresta_db=round(float(20 * np.log10(pico / (rms + 1e-9))), 1), recorte_pct=round(float(np.mean(np.abs(x) > 0.98) * 100), 3),
                f0_mediana=round(float(np.median(f0)), 1) if len(f0) else None,
                f0_rango_st=round(float(12 * np.log2(np.percentile(f0, 95) / np.percentile(f0, 5))), 1) if len(f0) > 10 else None,
                hnr_db=round(float(hnr), 2), jitter_pct=round(float(jit) * 100, 2), shimmer_pct=round(float(shim) * 100, 2),
                centroide_hz=round(float((f * P).sum() / P.sum())), planitud_4k=round(planitud, 4), bandas_db=bandas)


def _ref():
    p = AQUI / "referencia_v2y.json"
    if p.exists():
        return json.loads(p.read_text())
    m = medir(REF_AUDIO)
    p.write_text(json.dumps(m, ensure_ascii=False, indent=1))
    return m


REFERENCIA = _ref()


def veredicto(m, ref=None):
    """Lista de (nombre, valor, meta, ok). Metas = V2-Y y kit de voz (ver plan v3, Paso 3)."""
    ref = ref or REFERENCIA
    b, rb = m["bandas_db"], ref["bandas_db"]
    t = [
        ("HNR dB (≥ 3,6; V2-Y %.1f)" % ref["hnr_db"], m["hnr_db"], m["hnr_db"] >= 3.6),
        ("centroide Hz (450–800; V2-Y %d)" % ref["centroide_hz"], m["centroide_hz"], 450 <= m["centroide_hz"] <= 800),
        ("banda 500-1k vs V2-Y (±1,5 dB)", round(b["b500_1k"] - rb["b500_1k"], 1), abs(b["b500_1k"] - rb["b500_1k"]) <= 1.5),
        ("banda 1-2k vs V2-Y (±2 dB)", round(b["b1k_2k"] - rb["b1k_2k"], 1), abs(b["b1k_2k"] - rb["b1k_2k"]) <= 2.0),
        ("jitter %% (±25 %% de V2-Y %.2f)" % ref["jitter_pct"], m["jitter_pct"], abs(m["jitter_pct"] / ref["jitter_pct"] - 1) <= 0.25),
        ("shimmer %% (±25 %% de V2-Y %.2f)" % ref["shimmer_pct"], m["shimmer_pct"], abs(m["shimmer_pct"] / ref["shimmer_pct"] - 1) <= 0.25),
        ("F0 mediana Hz (95–110)", m["f0_mediana"], m["f0_mediana"] is not None and 95 <= m["f0_mediana"] <= 110),
        ("rango F0 st (12–16)", m["f0_rango_st"], m["f0_rango_st"] is not None and 12 <= m["f0_rango_st"] <= 16),
        ("cresta dB (≥ 13)", m["cresta_db"], m["cresta_db"] >= 13),
        ("recorte % (= 0)", m["recorte_pct"], m["recorte_pct"] == 0),
    ]
    return t


def imprimir(nombre, m, ref=None):
    print("== %s (%.1f s)" % (nombre, m["dur_s"]))
    for n, v, ok in veredicto(m, ref):
        print("  %s %-38s %s" % ("✔" if ok else "✘", n, v))
    print("  bandas dB:", m["bandas_db"], "· planitud>4k", m["planitud_4k"])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("archivos", nargs="+")
    ap.add_argument("--json", default=None)
    a = ap.parse_args()
    print("REFERENCIA V2-Y:", {k: v for k, v in REFERENCIA.items() if k != "bandas_db"}, REFERENCIA["bandas_db"])
    out = {}
    for f in a.archivos:
        m = medir(f)
        out[Path(f).name] = m
        imprimir(Path(f).name, m)
    if a.json:
        Path(a.json).write_text(json.dumps(out, ensure_ascii=False, indent=1))
