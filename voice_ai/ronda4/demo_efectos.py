#!/usr/bin/env python3
"""Demo de los efectos de voz (ronda 4, A5): `lento`, `rapido`, `grave`, `aparte`, `ternura` y `susurro`, aplicados a UNA toma real ya montada, con la medida de cada uno.

  voice_ai/.venv_eval/bin/python voice_ai/ronda4/demo_efectos.py --toma voice_ai/ronda4/mont_v7/04_1__ref1_s7.wav --salida voice_ai/ronda4/demo_efectos

Medidas por efecto (contra la toma original):
  razón de duración medida / esperada (1/ritmo)   → ±5 %
  correlación del contorno de F0 (st, 100 puntos)  → ≥ 0,90 (el efecto no debe cambiar la melodía, solo la velocidad/tono)
  cambio de F0 mediana (st) y de nivel (dB)        → los de la tabla EFECTOS
  susurro: HNR de Praat (voz normal ≈ 12–18 dB; un susurro es ruido: ≲ 3 dB), fracción sonora por pyin (se informa, pero el estimador marca «sonoro» parte del ruido
           coloreado: por eso el criterio principal es el HNR), WER de Whisper contra el texto (≤ 0,20) y parecido de hablante (informativo).
Escribe `<salida>.wav/.mp3` (normal → efecto, con pausas de 0,7 s y un tono de 0,25 s no: solo silencios) y `<salida>.json`.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
sys.path.insert(0, str(AQUI.parent / "ronda2"))
import voz_fx as FX  # noqa: E402


def f0_st(y, sr):
    import parselmouth
    p = parselmouth.Sound(y.astype(np.float64), sr).to_pitch_ac(time_step=0.01, pitch_floor=65, pitch_ceiling=320, voicing_threshold=0.5)
    f = p.selected_array["frequency"]
    f = np.where(f > 0, f, np.nan)
    return 12 * np.log2(f / 100.0)


def contorno100(y, sr):
    s = f0_st(y, sr)
    ok = ~np.isnan(s)
    if ok.sum() < 20:
        return None
    t = np.arange(len(s))
    c = np.interp(np.linspace(t[ok][0], t[ok][-1], 100), t[ok], s[ok])
    return c


def medidas(y0, y, sr, ritmo_esp):
    c0, c1 = contorno100(y0, sr), contorno100(y, sr)
    s0, s1 = f0_st(y0, sr), f0_st(y, sr)
    r = dict(dur_s=round(len(y) / sr, 2), razon_duracion=round((len(y) / len(y0)) * ritmo_esp, 3),
             nivel_db=round(float(20 * np.log10(np.sqrt(np.mean(y ** 2)) / np.sqrt(np.mean(y0 ** 2)))), 2))
    if c0 is not None and c1 is not None:
        r["corr_f0"] = round(float(np.corrcoef(c0 - c0.mean(), c1 - c1.mean())[0, 1]), 3)
        r["f0_mediana_cambio_st"] = round(float(np.nanmedian(s1) - np.nanmedian(s0)), 2)
    else:
        r["corr_f0"] = None
    return r


def hnr_praat(y, sr):
    import parselmouth
    h = parselmouth.Sound(y.astype(np.float64), sr).to_harmonicity_cc(time_step=0.01, minimum_pitch=65)
    v = h.values[0]
    v = v[v > -100]
    return round(float(np.median(v)), 1) if len(v) else None


def frac_sonora_pyin(y, sr):
    import librosa
    f0, vf, vp = librosa.pyin(y.astype(np.float32), fmin=65, fmax=320, sr=sr, frame_length=2048)
    en = librosa.feature.rms(y=y.astype(np.float32), frame_length=2048, hop_length=512)[0][: len(vf)]
    habla = en > 0.1 * np.percentile(en, 95)
    return round(float(np.mean(vf[habla])) if habla.sum() else 0.0, 3)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--toma", required=True)
    ap.add_argument("--salida", required=True)
    ap.add_argument("--texto", default="")
    a = ap.parse_args()
    y0, sr = sf.read(a.toma, dtype="float32")
    if y0.ndim > 1:
        y0 = y0.mean(1)
    info = json.loads(Path(a.toma).with_suffix(".json").read_text()) if Path(a.toma).with_suffix(".json").exists() else {}
    texto = a.texto or " ".join(o["texto"] for o in info.get("oraciones", []))
    efectos = {}
    piezas = [("normal", y0)]
    for nombre in ("lento", "rapido", "grave", "aparte", "ternura"):
        z = FX.efecto_marca(y0, sr, nombre)
        m = medidas(y0, z, sr, FX.EFECTOS[nombre]["ritmo"])
        m["ok"] = bool(abs(m["razon_duracion"] - 1) <= 0.05 and (m.get("corr_f0") or 0) >= 0.90)
        efectos[nombre] = m
        piezas += [(nombre, z)]
    z = FX.susurro(y0, sr)
    m = dict(dur_s=round(len(z) / sr, 2), hnr_db=hnr_praat(z, sr), hnr_normal_db=hnr_praat(y0, sr), fraccion_sonora_pyin=frac_sonora_pyin(z, sr),
             fraccion_sonora_pyin_normal=frac_sonora_pyin(y0, sr))
    try:
        from ojos_voz import OjosVoz
        o = OjosVoz()
        tmp = Path(a.salida).with_name("_susurro_tmp.wav")
        sf.write(tmp, z, sr)
        r = o.medir(str(tmp), texto=texto) if texto else {}
        m["wer"] = r.get("wer")
        m["similitud_hablante"] = r.get("similitud_hablante")
        tmp.unlink()
    except Exception as e:  # noqa: BLE001
        m["wer_error"] = str(e)[:120]
    m["ok"] = bool((m["hnr_db"] is not None and m["hnr_db"] <= 3.0) and (m.get("wer") is None or m["wer"] <= 0.20))
    efectos["susurro"] = m
    piezas += [("susurro", z)]
    pausa = np.zeros(int(0.7 * sr), np.float32)
    seq = []
    for i, (n, w) in enumerate(piezas):
        seq += [w, pausa]
        if n != "normal" and i < len(piezas) - 1:
            seq += [y0, pausa]                                            # normal, efecto, normal, efecto…
    y = np.concatenate(seq)
    pico = np.abs(y).max()
    y = y / pico * 0.89
    out = Path(a.salida)
    sf.write(out.with_suffix(".wav"), y, sr)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(out.with_suffix(".wav")), "-c:a", "libmp3lame", "-q:a", "2", str(out.with_suffix(".mp3"))], check=True)
    orden = ["normal"] + [p[0] for p in piezas[1:]]
    out.with_suffix(".json").write_text(json.dumps(dict(toma=a.toma, texto=texto, orden_en_el_audio="normal, lento, normal, rapido, normal, grave, normal, aparte, normal, ternura, normal, susurro", efectos=efectos),
                                                  indent=1, ensure_ascii=False, default=float))
    print(json.dumps(efectos, indent=1, ensure_ascii=False, default=float))


if __name__ == "__main__":
    main()
