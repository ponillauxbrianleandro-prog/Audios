#!/usr/bin/env python3
"""«Oídos» de ESTABILIDAD y GROSOR de una locución (ronda 4): lo que el autor describe como «hipo», «saltos de 2–3 palabras», «agudos de la nada»,
voz «triste» (caída al final de la frase) y voz «fina» frente a una voz «gruesa, de narrador». Corre con voice_ai/.venv_eval
(parselmouth, librosa, faster-whisper); la discontinuidad NISQA corre aparte en voice_ai/.venv_fx (ext/NISQA, ver `nisqa_ventanas`).

  voice_ai/.venv_eval/bin/python voice_ai/medir_estabilidad.py audio.(wav|mp3) [--palabras p.json] [--json salida.json] [--ventana-s 60] [--nisqa]

Cada métrica es una TASA POR MINUTO o un valor en semitonos, para poder comparar la muestra con la referencia del autor (misma medida, mismo detector):
  saltos_f0_intra_min       pasos de F0 ≥ 2,5 st entre dos cuadros de 10 ms dentro de un mismo tramo sonoro (un cambio real de entonación no salta tan rápido)
  saltos_entre_palabras_min pasos ≥ 4 st entre el final de una palabra y el inicio de la siguiente cuando no hay pausa (< 0,12 s)
  paso_entre_palabras_p90   percentil 90 de |paso| entre palabras contiguas (st)
  zigzag_palabras_st        media de |mediana(palabra i) − promedio(vecinas)| dentro de la frase: sube cuando la voz «salta cada 2–3 palabras»
  rafagas_agudas_min        tramos de 30–250 ms con F0 > mediana local (1 s) + 4,5 st (agudos de la nada)
  cortes_sonoros_min        tramos sonoros cortados 20–80 ms con la misma F0 a ambos lados y sin fricción (posible «hipo»; los cierres de p/t/k también cuentan:
                            sirve para COMPARAR con la referencia, no como valor absoluto)
  caidas_envolvente_min     caídas ≥ 12 dB de la envolvente de 5 ms dentro de un tramo sonoro continuo
  caida_final_frase_st      F0 del último quinto de la frase menos el del primero (muestra de la ronda 3: −3,4 st contra +0,2 de la referencia: la voz «triste»)
Grosor: centroide (Hz), grave/medio (100–300 Hz contra 1–4 kHz, dB), pendiente espectral (dB/octava, 100 Hz–5 kHz), F1 y F2 medianas (Hz), H1−H2 (dB).
"""
import argparse
import json
import subprocess
import sys
import warnings
from pathlib import Path

import numpy as np

warnings.filterwarnings("ignore")
AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import ritmo_voz as RV  # noqa: E402

SR = RV.SR
PASO = 0.01
NISQA_PY = AQUI / ".venv_fx" / "bin" / "python"
NISQA_DIR = AQUI.parent / "ext" / "NISQA"


def _tramos(mask):
    """Tramos contiguos de True → lista de (i0, i1) con i1 exclusivo."""
    d = np.diff(np.concatenate([[0], mask.astype(int), [0]]))
    return list(zip(np.where(d == 1)[0], np.where(d == -1)[0]))


def _st(f, ref):
    return 12 * np.log2(f / ref)


def _mediana_local(s, ok, mitad=50):
    out = np.full(len(s), np.nan)
    for i in range(len(s)):
        v = s[max(0, i - mitad): i + mitad + 1]
        v = v[~np.isnan(v)]
        if len(v) >= 10:
            out[i] = np.median(v)
    return out


def estabilidad(x, palabras, f0=None):
    """x: mono float64 a 16 kHz. palabras: [{w,t0,t1}]. Devuelve el dict de métricas y los conteos brutos (duración incluida)."""
    dur = len(x) / SR
    minutos = dur / 60.0
    t, f = f0 if f0 is not None else RV.f0_contorno(x)
    ok = ~np.isnan(f)
    med = float(np.nanmedian(f))
    s = np.where(ok, _st(np.where(ok, f, med), med), np.nan)
    r = dict(duracion_s=round(dur, 1), f0_mediana_hz=round(med, 1))
    # --- saltos dentro de un tramo sonoro
    d = np.abs(np.diff(s))
    r["saltos_f0_intra_min"] = round(float(np.nansum(d > 2.5)) / minutos, 2)
    # --- entre palabras contiguas
    pw = [p for p in (palabras or []) if p["w"] and p["t1"] > p["t0"]]

    def mediana_en(a, b):
        m = (t >= a) & (t <= b) & ok
        return float(np.median(s[m])) if m.sum() >= 2 else None

    pasos, pw_med = [], []
    for i, p in enumerate(pw):
        pw_med.append(mediana_en(p["t0"], p["t1"]) if (np.sum((t >= p["t0"]) & (t <= p["t1"]) & ok) >= 4) else None)
    for i in range(len(pw) - 1):
        if pw[i + 1]["t0"] - pw[i]["t1"] < 0.12:
            a = mediana_en(pw[i]["t1"] - 0.06, pw[i]["t1"])
            b = mediana_en(pw[i + 1]["t0"], pw[i + 1]["t0"] + 0.06)
            if a is not None and b is not None:
                pasos.append(abs(b - a))
    pasos = np.array(pasos)
    r["saltos_entre_palabras_min"] = round(float((pasos > 4.0).sum()) / minutos, 2) if len(pasos) else None
    r["paso_entre_palabras_p90"] = round(float(np.percentile(pasos, 90)), 2) if len(pasos) else None
    # --- zigzag dentro de la frase (frase = tramo entre pausas ≥ 0,35 s)
    zz, frases, ini = [], [], 0
    for i in range(len(pw) - 1):
        if pw[i + 1]["t0"] - pw[i]["t1"] >= 0.35:
            frases.append((ini, i + 1))
            ini = i + 1
    frases.append((ini, len(pw)))
    for a, b in frases:
        m = pw_med[a:b]
        for k in range(1, len(m) - 1):
            if None not in (m[k - 1], m[k], m[k + 1]):
                zz.append(abs(m[k] - 0.5 * (m[k - 1] + m[k + 1])))
    r["zigzag_palabras_st"] = round(float(np.mean(zz)), 2) if zz else None
    # --- ráfagas agudas
    loc = _mediana_local(s, ok)
    alto = ok & (s > loc + 4.5)
    n_raf = sum(1 for a, b in _tramos(alto) if 3 <= (b - a) <= 25)
    r["rafagas_agudas_min"] = round(n_raf / minutos, 2)
    # --- cortes sonoros (posible hipo) y caídas de envolvente
    h = int(0.005 * SR)
    n = len(x) // h
    env = 20 * np.log10(np.sqrt((x[: n * h].reshape(n, h) ** 2).mean(axis=1)) + 1e-9)
    from scipy.signal import butter, sosfilt
    xa = sosfilt(butter(4, 4000, "highpass", fs=SR, output="sos"), x)
    cortes = 0
    tr = _tramos(ok)
    for (a0, a1), (b0, b1) in zip(tr[:-1], tr[1:]):
        hueco = b0 - a1
        if 2 <= hueco <= 8 and (a1 - a0) >= 5 and (b1 - b0) >= 5:
            izq, der = np.median(s[a1 - 5:a1]), np.median(s[b0:b0 + 5])
            if abs(izq - der) <= 1.5:
                i0, i1 = int(t[a1] * SR), int(t[b0] * SR)
                seg = x[i0:i1]
                if len(seg) > 8:
                    hf = float(np.mean(xa[i0:i1] ** 2) / (np.mean(seg ** 2) + 1e-12))
                    if hf < 0.35:                                  # sin fricción (no es una /s/ ni /f/)
                        cortes += 1
    r["cortes_sonoros_min"] = round(cortes / minutos, 2)
    caidas = 0
    for a, b in tr:
        if (b - a) < 12:
            continue
        i0, i1 = int(t[a] / 0.005), int(t[b - 1] / 0.005)
        e = env[i0:i1]
        for k in range(6, len(e) - 12):
            ref = max(e[k - 6], e[k + 12 - 1])
            if e[k] < ref - 12 and e[k] == e[max(0, k - 6): k + 12].min() and (k == 6 or e[k - 1] >= e[k]):
                caidas += 1
    r["caidas_envolvente_min"] = round(caidas / minutos, 2)
    # --- caída al final de la frase (la «voz triste»)
    pend = []
    for a, b in frases:
        if b - a < 4:
            continue
        m = (t >= pw[a]["t0"]) & (t <= pw[b - 1]["t1"]) & ok
        if m.sum() > 20:
            ss = s[m]
            k = max(3, m.sum() // 5)
            pend.append(float(np.mean(ss[-k:]) - np.mean(ss[:k])))
    r["caida_final_frase_st"] = round(float(np.mean(pend)), 2) if pend else None
    r.update(grupos(x, pw, t, s, ok))
    r.update(grosor(x, t, ok, f))
    return r


def grupos(x, pw, t, s, ok):
    """«Habla entrecortada»: grupos de aliento = tramos entre pausas ≥ 0,12 s. La muestra de la ronda 3 tenía 35 grupos/min de 3 palabras (mediana) contra 14 grupos/min de 9 palabras de la referencia:
    de ahí el «2 o 3 palabras y salta la voz». Se miden también los saltos de F0, de nivel y de ritmo entre grupos consecutivos."""
    from ritmo_voz import silabas_es
    dur = len(x) / SR
    gr, ini = [], 0
    for i in range(len(pw) - 1):
        if pw[i + 1]["t0"] - pw[i]["t1"] >= 0.12:
            gr.append((ini, i + 1))
            ini = i + 1
    gr.append((ini, len(pw)))
    tam = np.array([b - a for a, b in gr])
    meds, niv, rit = [], [], []
    for a, b in gr:
        t0, t1 = pw[a]["t0"], pw[b - 1]["t1"]
        m = (t >= t0) & (t <= t1) & ok
        meds.append(float(np.median(s[m])) if m.sum() >= 5 else np.nan)
        seg = x[int(t0 * SR): int(t1 * SR)]
        niv.append(20 * np.log10(np.sqrt(np.mean(seg ** 2)) + 1e-9) if len(seg) else np.nan)
        sil = sum(max(1, silabas_es(p["w"])) for p in pw[a:b])
        rit.append(sil / max(0.2, t1 - t0))
    meds, niv, rit = np.array(meds), np.array(niv), np.array(rit)
    g = dict(grupos_min=round(len(gr) / (dur / 60), 1), palabras_por_grupo_mediana=float(np.median(tam)), palabras_por_grupo_media=round(float(tam.mean()), 1),
             pct_grupos_3pal_o_menos=round(float(100 * np.mean(tam <= 3)), 0))
    if len(gr) > 2:
        g["salto_f0_grupos_st"] = round(float(np.nanmean(np.abs(np.diff(meds)))), 2)
        g["salto_nivel_grupos_db"] = round(float(np.nanmean(np.abs(np.diff(niv)))), 2)
        g["salto_ritmo_grupos"] = round(float(np.nanmean(np.abs(np.log2(rit[1:] / rit[:-1])))), 2)
    gaps = np.array([pw[i + 1]["t0"] - pw[i]["t1"] for i in range(len(pw) - 1)])
    pa = gaps[(gaps >= 0.15) & (gaps <= 2.0)]
    tot = pw[-1]["t1"] - pw[0]["t0"]
    g["pct_tiempo_en_pausa"] = round(float(100 * pa.sum() / tot), 1)
    return g


def grosor(x, t, ok, f0):
    import librosa
    import parselmouth
    S = np.abs(librosa.stft(x.astype(np.float32), n_fft=1024, hop_length=160)) ** 2
    frec = np.linspace(0, SR / 2, S.shape[0])
    rms = np.sqrt((S.sum(axis=0)))
    nt = min(S.shape[1], len(ok))
    sel = np.zeros(S.shape[1], bool)
    sel[:nt] = ok[:nt] & (rms[:nt] > np.percentile(rms, 40))
    P = S[:, sel].mean(axis=1)

    def banda(a, b):
        return float(P[(frec >= a) & (frec < b)].sum())
    g = {}
    m = (frec >= 80) & (frec <= 8000)
    g["centroide_hz"] = round(float((frec[m] * P[m]).sum() / P[m].sum()), 0)
    g["grave_medio_db"] = round(10 * np.log10(banda(100, 300) / banda(1000, 4000)), 1)
    mm = (frec >= 100) & (frec <= 5000)
    pend = np.polyfit(np.log2(frec[mm]), 10 * np.log10(P[mm] + 1e-20), 1)[0]
    g["pendiente_db_oct"] = round(float(pend), 2)
    snd = parselmouth.Sound(x, SR)
    fo = snd.to_formant_burg(time_step=0.01, max_number_of_formants=5, maximum_formant=5000, window_length=0.025)
    f1, f2 = [], []
    for ti in t[ok]:
        a, b = fo.get_value_at_time(1, ti), fo.get_value_at_time(2, ti)
        if a == a and b == b and 250 < a < 900 and 700 < b < 2800:
            f1.append(a)
            f2.append(b)
    g["f1_hz"] = round(float(np.median(f1)), 0) if f1 else None
    g["f2_hz"] = round(float(np.median(f2)), 0) if f2 else None
    # H1−H2 por cuadro: amplitud en F0 y en 2·F0 (ventana de 40 ms)
    h12 = []
    n40 = int(0.04 * SR)
    win = np.hanning(n40)
    for ti, fi in zip(t[ok][::3], f0[ok][::3]):
        i0 = int(ti * SR) - n40 // 2
        if i0 < 0 or i0 + n40 > len(x):
            continue
        sp = np.abs(np.fft.rfft(x[i0:i0 + n40] * win, 4096))
        fr = np.fft.rfftfreq(4096, 1 / SR)

        def pico(c):
            mk = (fr > c * 0.93) & (fr < c * 1.07)
            return sp[mk].max() if mk.any() else 0
        a, b = pico(fi), pico(2 * fi)
        if a > 0 and b > 0:
            h12.append(20 * np.log10(a / b))
    g["h1_h2_db"] = round(float(np.median(h12)), 1) if h12 else None
    return g


def nisqa_ventanas(ruta, ventana_s=6.0, salto_s=3.0, tmp=None):
    """MOS y discontinuidad NISQA (más alto = mejor) por ventanas de 6 s; necesita .venv_fx y ext/NISQA. Devuelve lista de dicts + resumen."""
    import shutil
    import soundfile as sf
    tmp = Path(tmp or "/tmp/nisqa_win")
    shutil.rmtree(tmp, ignore_errors=True)
    (tmp / "w").mkdir(parents=True)
    (tmp / "o").mkdir()
    x = RV.cargar16(ruta)
    n, h = int(ventana_s * SR), int(salto_s * SR)
    k = 0
    for i in range(0, max(1, len(x) - n + 1), h):
        sf.write(tmp / "w" / ("w%03d.wav" % k), x[i:i + n], SR)
        k += 1
    subprocess.run([str(NISQA_PY), "run_predict.py", "--mode", "predict_dir", "--pretrained_model", "weights/nisqa.tar", "--data_dir", str(tmp / "w"),
                    "--num_workers", "0", "--bs", "1", "--output_dir", str(tmp / "o")], cwd=NISQA_DIR, check=True, capture_output=True)
    import csv
    filas = sorted(csv.DictReader(open(tmp / "o" / "NISQA_results.csv")), key=lambda r: r["deg"].strip())
    v = [dict(t0=round(i * salto_s, 1), mos=float(r["mos_pred"]), ruido=float(r["noi_pred"]), discontinuidad=float(r["dis_pred"]), coloracion=float(r["col_pred"])) for i, r in enumerate(filas)]
    res = dict(nisqa_mos_medio=round(float(np.mean([a["mos"] for a in v])), 2), nisqa_discont_medio=round(float(np.mean([a["discontinuidad"] for a in v])), 2),
               nisqa_discont_min=round(float(np.min([a["discontinuidad"] for a in v])), 2), nisqa_ventanas_discont_menor_4=int(sum(a["discontinuidad"] < 4.0 for a in v)), nisqa_n=len(v))
    return v, res


def medir_ventanas(ruta, palabras, ventana_s=60.0):
    x = RV.cargar16(ruta)
    f0 = RV.f0_contorno(x)
    t, f = f0
    out = []
    n = int(ventana_s * SR)
    for i0 in range(0, max(1, len(x) - n // 2), n):
        seg = x[i0:i0 + n]
        if len(seg) < n // 2:
            break
        a, b = i0 / SR, (i0 + len(seg)) / SR
        pal = [dict(p, t0=p["t0"] - a, t1=p["t1"] - a) for p in palabras if p["t0"] >= a and p["t1"] <= b]
        m = (t >= a) & (t < b)
        out.append(estabilidad(seg, pal, f0=(t[m] - a, f[m])))
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("audio")
    ap.add_argument("--palabras", default=None)
    ap.add_argument("--json", default=None)
    ap.add_argument("--ventana-s", type=float, default=0.0, help="si > 0: mide por ventanas (p. ej. 60 s) y entrega la lista")
    ap.add_argument("--nisqa", action="store_true")
    a = ap.parse_args()
    pal = json.loads(Path(a.palabras).read_text()) if a.palabras and Path(a.palabras).exists() else None
    if pal is None:
        pal = RV.palabras_whisper(RV.cargar16(a.audio))
        if a.palabras:
            Path(a.palabras).write_text(json.dumps(pal, ensure_ascii=False))
    if a.ventana_s > 0:
        res = dict(ventanas=medir_ventanas(a.audio, pal, a.ventana_s))
    else:
        res = estabilidad(RV.cargar16(a.audio), pal)
    if a.nisqa:
        v, rs = nisqa_ventanas(a.audio)
        res.update(rs)
        res["nisqa_ventanas"] = v
    txt = json.dumps(res, indent=1, ensure_ascii=False)
    print(txt)
    if a.json:
        Path(a.json).write_text(txt)
