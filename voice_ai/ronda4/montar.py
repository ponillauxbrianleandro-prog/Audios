#!/usr/bin/env python3
"""Montaje v2 de la voz del autor (ronda 4): de las tomas crudas por ORACIÓN (gen_cb_v2.py) a una línea continua, «más gruesa, de narrador», sin saltos.

  voice_ai/.venv_eval/bin/python voice_ai/ronda4/montar.py --cands voice_ai/ronda4/cands --salida voice_ai/ronda4/mont [--lineas 01_0,01_1] [--sin-grueso]

Por toma y por oración (todo parte de la toma cruda; nada se procesa dos veces):
  1. recorta los bordes y acorta SOLO las pausas internas (comas) a ≤ 0,14 s   (voz_fx.limpiar_pausas_internas)   → grupos de aliento largos, como la referencia (9 palabras)
  2. nivela las oraciones de la línea a ±3 dB                                   (voz_fx.nivelar)                    → sin saltos de volumen entre oraciones
  3. PSOLA: ritmo objetivo 7,0 sílabas/s de articulación (± deriva lenta suave) y, si la caída final de F0 pasa de −1 st (la voz «triste»), la levanta hasta ≈ −0,4 st
     (voz_fx.manipular: un solo remuestreo, sin atempo)
  4. efectos de las marcas del guion (lento, rápido, grave, aparte, ternura, energía, suspiro) sumados a los parámetros de 3
  5. pausas entre oraciones lognormales (mediana 0,27 s, tope 0,7 s) — irregulares pero no entrecortadas
  6. engrosado mínimo sobre la línea entera (voz_fx.grueso: estante grave +3 dB @200 Hz, cuerpo +1 dB, agudos −1,5 dB), sin resintetizar
"""
import argparse
import json
import re
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
import guion_lineas as GL  # noqa: E402
import voz_fx as FX  # noqa: E402
import ritmo_voz as RV  # noqa: E402

SPS_OBJ = 7.0
ALFA_DECL = 0.75                                      # fracción de la declinación de F0 de cada oración que se quita
RITMO_MAX = 1.45
SORDO = 0.30                                          # reparto del acortamiento entre vocales y consonantes (voz_fx.manipular)
PAUSA_MED, PAUSA_SIGMA, PAUSA_MIN, PAUSA_MAX = 0.15, 0.35, 0.09, 0.50      # (0,22 → 0,15 en la ronda 4b: pareado sobre 18 tomas no cambia parecido/DNSMOS/caída; solo acorta)
NIVEL_OBJ_DB = -22.0                                  # nivel de habla de cada línea antes de la mezcla final (la mezcla final normaliza a −16 LUFS)


def silabas_texto(t):
    return sum(RV.silabas_es(w) for w in re.findall(r"\w+", t, re.U))


def recortar(y, sr, margen=0.03):
    sil, h = FX._tramos_habla(y, sr)
    idx = np.where(sil)[0]
    if len(idx) == 0:
        return y
    a = max(0, idx[0] * h - int(margen * sr))
    b = min(len(y), (idx[-1] + 1) * h + int(margen * sr))
    out = y[a:b].copy()
    k = int(0.008 * sr)
    out[:k] *= np.linspace(0, 1, k)
    out[-k:] *= np.linspace(1, 0, k)
    return out


def tiempo_habla(y, sr):
    sil, h = FX._tramos_habla(y, sr)
    return max(0.3, float(sil.sum()) * h / sr)


def caida_final_st(y, sr, ventana=0.35):
    """Mediana de F0 de los últimos `ventana` s sonoros menos la mediana de la oración (en st). Negativa = cae (suena triste/cerrada)."""
    import parselmouth
    p = parselmouth.Sound(y.astype(np.float64), sr).to_pitch(time_step=0.01, pitch_floor=65, pitch_ceiling=320)
    f = p.selected_array["frequency"]
    t = p.xs()
    ok = f > 0
    if ok.sum() < 20:
        return 0.0
    st = 12 * np.log2(f / 100.0)
    fin = t[ok][-1]
    ult = ok & (t > fin - ventana)
    if ult.sum() < 5:
        return 0.0
    return float(np.median(st[ult]) - np.median(st[ok]))


def efectos(marcas):
    ritmo, nivel, tono, grave, soplo_ = 1.0, 0.0, 0.0, 0.0, False
    for m in marcas:
        if m == "suspiro":
            soplo_ = True
        elif m in FX.EFECTOS:
            e = FX.EFECTOS[m]
            ritmo *= e["ritmo"]
            nivel += e["nivel"]
            tono += e["tono"]
            grave += e.get("grave_db", 0.0)
    return dict(ritmo=ritmo, nivel=nivel, tono=tono, grave=grave, soplo=soplo_)


def montar_toma(wav, js, marcas, semilla=0, sps_obj=SPS_OBJ, con_grueso=True, info=None):
    y, sr = sf.read(wav, dtype="float32")
    meta = json.loads(Path(js).read_text())
    trozos = []
    for o in meta["oraciones"]:
        s = recortar(y[o["i0"]:o["i1"]], sr)
        s = FX.limpiar_pausas_internas(s, sr, desde=0.07, tope=0.07)
        trozos.append((o["texto"], s))
    niv = FX.nivelar([t for _, t in trozos], sr)
    ef = efectos(marcas)
    rng = np.random.RandomState(1000 + semilla)
    out, fin_txt = [], []
    for k, ((txt, _), s) in enumerate(zip(trozos, niv)):
        sps = silabas_texto(txt) / tiempo_habla(s, sr)
        ritmo = float(np.clip(sps_obj * ef["ritmo"] / sps, 0.90, RITMO_MAX))
        perfil, pend, caida = FX.contorno_plan(s, sr, alfa=ALFA_DECL) if txt.rstrip()[-1:] in ".…" else (None, 0.0, 0.0)
        elev = float(np.clip(-0.4 - caida, 0.0, 3.0)) if caida < -1.0 else 0.0
        z = FX.manipular(s, sr, ritmo=ritmo, elevacion=elev, tono=ef["tono"], deriva=0.03, semilla=semilla + k, perfil=perfil, sordo=SORDO)
        out.append(z)
        fin_txt.append(txt.rstrip()[-1:])
        if info is not None:
            info.setdefault("oraciones", []).append(dict(texto=txt, sps_toma=round(sps, 2), ritmo=round(ritmo, 3), pendiente_st_s=round(pend, 2), caida_final_residual_st=round(caida, 2), elevacion_st=round(elev, 2)))
    partes = []
    if ef["soplo"]:
        partes += [FX.soplo(sr, nivel=0.35 * float(np.sqrt(np.mean(out[0] ** 2)))), np.zeros(int(0.12 * sr), np.float32)]
    for k, z in enumerate(out):
        partes.append(z)
        if k < len(out) - 1:
            p = float(np.clip(rng.lognormal(np.log(PAUSA_MED), PAUSA_SIGMA), PAUSA_MIN, PAUSA_MAX)) + (0.06 if fin_txt[k] in "?" else 0.0)
            partes.append(np.zeros(int(p * sr), np.float32))
    x = np.concatenate(partes)
    x = FX.nivelar_suave(x, sr)
    if con_grueso:
        x = FX.grueso(x, sr)
        if ef["grave"]:
            x = FX.grueso(x, sr, estante_db=ef["grave"], cuerpo_db=0.0, agudos_db=0.0)
    x = x * 10 ** ((NIVEL_OBJ_DB + ef["nivel"] - FX.nivel_habla_db(x, sr)) / 20)
    from scipy.signal import butter, sosfilt
    x = sosfilt(butter(2, 40, "highpass", fs=sr, output="sos"), x).astype(np.float32)
    pico = float(np.abs(x).max())
    if pico > 0.97:
        x *= 0.97 / pico
    return x, sr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cands", required=True)
    ap.add_argument("--salida", required=True)
    ap.add_argument("--lineas", default="")
    ap.add_argument("--sin-grueso", action="store_true")
    ap.add_argument("--sps", type=float, default=SPS_OBJ)
    ap.add_argument("--sordo", type=float, default=SORDO)
    ap.add_argument("--ritmo-max", type=float, default=RITMO_MAX)
    ap.add_argument("--pausa-med", type=float, default=PAUSA_MED, help="mediana (s) de la pausa entre oraciones de UNA línea")
    a = ap.parse_args()
    globals().update(SORDO=a.sordo, RITMO_MAX=a.ritmo_max, PAUSA_MED=a.pausa_med)
    cands, salida = Path(a.cands), Path(a.salida)
    salida.mkdir(parents=True, exist_ok=True)
    L = {l["id"]: l for l in GL.lineas()}
    pedidas = set(a.lineas.split(",")) if a.lineas else None
    n = 0
    for w in sorted(cands.glob("*__ref*.wav")):
        lid = w.name.split("__")[0]
        if pedidas and lid not in pedidas:
            continue
        dest = salida / w.name
        if dest.exists() and dest.stat().st_mtime > w.stat().st_mtime:
            continue
        js = w.with_suffix(".json")
        if not js.exists():
            continue
        info = {}
        x, sr = montar_toma(w, js, L[lid]["marcas"], semilla=int(re.search(r"_s(\d+)", w.name).group(1)), sps_obj=a.sps, con_grueso=not a.sin_grueso, info=info)
        sf.write(dest, x, sr)
        dest.with_suffix(".json").write_text(json.dumps(info, ensure_ascii=False))
        n += 1
        print("montada", dest.name, "%.1f s" % (len(x) / sr), flush=True)
    print("tomas montadas:", n)


if __name__ == "__main__":
    main()
