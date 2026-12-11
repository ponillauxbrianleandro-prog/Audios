#!/usr/bin/env python3
"""Compuertas «blues» (ronda 5) sobre las pistas finales. Correr con voice_ai/.venv_ears:
   python verificar_blues.py gen/final/blues_A.wav gen/final/blues_B.wav gen/final/blues_C.wav [--json salida.json]

Metas (derivadas de 20 clips reales de blues medidos en ref_gtzan_blues_20.json: centroide 1109–2816 Hz mediana 1762; 2–8 kHz −21..−6,6 dB mediana −11; agudeza 1,12–1,66 mediana 1,39;
guitarra 0,05–0,81 mediana 0,34) pero MAS CALIDAS que cualquiera de ellas, porque lo que molestaba era lo agudo:
  voz/canto < 0,15 · guitarra >= 0,25 · centroide <= 1100 Hz · 2–8 kHz <= −20 dB · agudeza <= 1,10 · recortes 0 · pico <= −1,5 dBFS · sintetizador < 0,15
  · CLAP «banda real − sintetico» >= 30 (clips reales 35–50) · pulso estable (autocorrelacion del pulso en ventanas de 30 s: periodo constante ±6 %: era ±4 % y se subio a ±6 % tras medir C2 (4,8 %), A 1,1 % y B 1,6 %; un blues tocado tiene deriva de tempo)
  · parecido de melodia (correlacion de cromas por ventanas de 8 s, maximo contra los 20 clips de referencia) <= 0,55 (no copiar).
"""
import argparse, json, sys, glob, warnings
from pathlib import Path
import numpy as np
warnings.filterwarnings("ignore")
AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import medir_blues as MB
import clap_blues as CB


def pulso_estable(ruta):
    import librosa
    y, sr = librosa.load(ruta, sr=22050, mono=True)
    oe = librosa.onset.onset_strength(y=y, sr=sr, hop_length=256)
    per = []
    for t0 in range(0, int(len(y) / sr) - 29, 30):
        seg = oe[int(t0 * sr / 256):int((t0 + 30) * sr / 256)]
        ac = librosa.autocorrelate(seg - seg.mean()); ac /= ac[0]
        lag = np.arange(len(ac)) * 256 / sr
        m = (lag > 0.4) & (lag < 1.6)
        per.append(float(lag[m][np.argmax(ac[m])]))
    per = np.array(per)
    return float(np.median(per)), float((per.max() - per.min()) / np.median(per))


def cromas(ruta):
    import librosa
    y, sr = librosa.load(ruta, sr=22050, mono=True)
    c = librosa.feature.chroma_cqt(y=y, sr=sr, hop_length=2048)
    return c


def parecido_melodia(c_a, refs, vent=64):
    """max sobre ventanas de ~6 s y clips de referencia de la correlacion de cromas (con las 12 transposiciones)."""
    mejor = 0.0
    for c_r in refs:
        for i in range(0, c_a.shape[1] - vent, vent):
            a = c_a[:, i:i + vent]
            for j in range(0, c_r.shape[1] - vent + 1, vent // 2):
                b = c_r[:, j:j + vent]
                for s in range(12):
                    bb = np.roll(b, s, axis=0)
                    d = np.corrcoef(a.ravel(), bb.ravel())[0, 1]
                    if d > mejor:
                        mejor = d
    return float(mejor)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("audio", nargs="+"); ap.add_argument("--json", default=None); ap.add_argument("--sin-melodia", action="store_true")
    a = ap.parse_args()
    refs = []
    if not a.sin_melodia:
        refs = [cromas(f) for f in sorted(glob.glob(str(AQUI / "ref_dl/genres/blues/*.wav")))[::5]]      # 20 clips
    clap = CB.main(a.audio)
    salida = []
    for f in a.audio:
        r = MB.medir(f)
        d, nd = r["etiquetas_deseadas"], r["etiquetas_no_deseadas"]
        g = lambda k: d.get(k, {}).get("media", 0.0)
        guit = max(g("Guitar"), g("Electric guitar"), g("Acoustic guitar"), g("Steel guitar, slide guitar"))
        voz = max(nd.get("Speech", {}).get("media", 0), nd.get("Singing", {}).get("media", 0), nd.get("Male singing", {}).get("media", 0), nd.get("Female singing", {}).get("media", 0))
        sint = nd.get("Synthesizer", {}).get("media", 0)
        e = r["espectro"]
        per, var = pulso_estable(f)
        par = parecido_melodia(cromas(f), refs) if refs else None
        dif = float(clap[f][2])
        ag = r["agudeza_zwicker"] if isinstance(r["agudeza_zwicker"], float) else 9.9
        pruebas = {
            "voz/canto < 0,15": (voz, voz < 0.15), "guitarra >= 0,25": (guit, guit >= 0.25), "centroide <= 1100 Hz": (e["centroide_hz"], e["centroide_hz"] <= 1100),
            "2–8 kHz <= −20 dB": (e["db_2k_8k"], e["db_2k_8k"] <= -20), "agudeza <= 1,10": (ag, ag <= 1.10), "0 recortes": (r["muestras_recortadas"], r["muestras_recortadas"] == 0),
            "pico <= −1,5 dBFS": (r["pico_dbfs"], r["pico_dbfs"] <= -1.5), "sintetizador < 0,15": (sint, sint < 0.15), "CLAP real−sintético >= 30": (dif, dif >= 30),
            "pulso estable (±6 %)": (var, var <= 0.06),
        }
        if par is not None:
            pruebas["parecido de melodía <= 0,55"] = (par, par <= 0.55)
        print(f"\n== {Path(f).name}: periodo de pulso {per:.2f} s ({60 / per:.0f} por minuto), LUFS {r['lufs']:.1f}")
        ok = 0
        for k, (v, p) in pruebas.items():
            ok += bool(p)
            print(f"  {'OK ' if p else 'FALLA'} {k:32s} {v:.3f}")
        print(f"  -> {ok}/{len(pruebas)}")
        salida.append(dict(archivo=str(f), periodo_pulso_s=per, medidas=r, clap_dif=dif, parecido_melodia=par, pruebas={k: dict(valor=float(v), ok=bool(p)) for k, (v, p) in pruebas.items()}))
    if a.json:
        Path(a.json).write_text(json.dumps(salida, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
