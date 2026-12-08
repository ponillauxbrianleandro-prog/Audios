#!/usr/bin/env python3
"""Mezcla de demostración: voz procesada (voice_ai/cadena_voz.py, −16 LUFS) + tango v12 por debajo, con «ducking» y comprobación de inteligibilidad.

  voice_ai/.venv_ears/bin/python episodio-005-vetusodon/musica/mezcla_demo.py [--voz wav] [--tango wav] [--salida base] [--debajo 16] [--sin-whisper]

Reglas (las del autor; la mezcla final se normaliza a −16 LUFS integrados ESTÉREO, y la voz —dual-mono— se mide como estéreo): la música va ≈ 16 dB por DEBAJO de la voz mientras habla; cuando la voz calla, sube hasta 8 dB (sin llegar a taparla al volver); entra 3,5 s antes
que la voz y se apaga en 5 s al final. El ducking sale de la envolvente de la propia voz (actividad a 100 cuadros/s, dilatada 250 ms para que no «bombee» entre palabras,
ataque 120 ms con 80 ms de anticipación, liberación 700 ms). Además un pico ancho de −3 dB a 2,5 kHz en la música deja sitio a la consonante de la voz. Sin compresión sobre
la voz, sin saturación; limitador de pico real ≤ −1,5 dBTP.
Mide: LUFS de la voz y de la música «bajo la voz» (diferencia real), pico real, recortes, y —con faster-whisper— cuánto cambia la transcripción al añadir la música (WER entre
transcripciones de voz sola vs. mezcla; 0 % = igual de inteligible).
"""
import argparse
import json
import subprocess
import sys
import warnings
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import ndimage, signal

warnings.filterwarnings("ignore")
AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
sys.path.insert(0, str(RAIZ / "voice_ai"))
import dsp_pro as D  # noqa: E402
from pedalboard import PeakFilter, Pedalboard  # noqa: E402

SR = 44100


def mono(x):
    return x.mean(1) if x.ndim > 1 else x


def actividad(voz, sr, umbral_rel=-35.0, dilatar_ms=250, fps=100):
    """Actividad de la voz a `fps` cuadros/s: RMS de 30 ms por encima de (máximo + umbral_rel) dB, dilatada para unir las pausas entre palabras."""
    h = int(sr / fps)
    n = len(voz) // h
    rms = np.sqrt(np.mean(voz[: n * h].reshape(n, h) ** 2, axis=1) + 1e-12)
    db = 20 * np.log10(rms)
    act = db > (np.percentile(db, 98) + umbral_rel)
    act = ndimage.binary_dilation(act, structure=np.ones(int(dilatar_ms / 1000 * fps) * 2 + 1))
    return act.astype(float)


def envolvente_ducking(act, fps=100, ataque_ms=120, liberacion_ms=700, anticipo_ms=80):
    ant = int(anticipo_ms / 1000 * fps)
    a = np.concatenate([act[ant:], np.zeros(ant)])                                 # la música baja un poco ANTES de que entre la voz
    ca, cl = np.exp(-1.0 / (ataque_ms / 1000 * fps)), np.exp(-1.0 / (liberacion_ms / 1000 * fps))
    y = np.zeros_like(a)
    v = 0.0
    for i, t in enumerate(a):
        c = ca if t > v else cl
        v = c * v + (1 - c) * t
        y[i] = v
    return y


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--voz", default=str(RAIZ / "voice_ai" / "procesadas" / "muestra-v6-inicio_pro.wav"))
    ap.add_argument("--tango", default=str(AQUI / "tango_v12.wav"))
    ap.add_argument("--salida", default=str(AQUI / "demo_voz_tango"))
    ap.add_argument("--debajo", type=float, default=16.0, help="dB que la música queda por debajo de la voz mientras habla")
    ap.add_argument("--sube-en-pausas", type=float, default=8.0, help="dB que se suben en las pausas (hasta −8 dB de la voz)")
    ap.add_argument("--entra", type=float, default=3.5)
    ap.add_argument("--lufs", type=float, default=-16.0, help="LUFS integrados (estéreo) de la mezcla final")
    ap.add_argument("--sin-whisper", action="store_true")
    a = ap.parse_args()
    voz, sr = sf.read(a.voz)
    voz = mono(voz)
    if sr != SR:                       # la voz nueva (Chatterbox) sale a 24 kHz: se lleva a la tasa de la mezcla con un polifásico exacto (sin otro procesado)
        from math import gcd
        g = gcd(SR, sr)
        voz = signal.resample_poly(voz, SR // g, sr // g)
    tg, sr2 = sf.read(a.tango)
    assert sr2 == SR
    if tg.ndim == 1:
        tg = np.stack([tg, tg], 1)
    cola = 5.0
    total = a.entra + len(voz) / SR + cola
    n = int(total * SR)
    # --- música: recorte desde el inicio del tango (intro de 8 s + tema A), fundido de salida de 5 s
    m = tg[:n].copy()
    fo = int(cola * SR)
    m[-fo:] *= (np.cos(np.linspace(0, np.pi / 2, fo)) ** 2)[:, None]
    fi = int(1.5 * SR)
    m[:fi] *= (np.sin(np.linspace(0, np.pi / 2, fi)) ** 2)[:, None]
    m = Pedalboard([PeakFilter(2500, -3.0, 0.6)])(m.T.astype(np.float32), SR).T.astype(np.float64)
    # --- voz en su sitio
    v = np.zeros(n)
    i0 = int(a.entra * SR)
    v[i0: i0 + len(voz)] = voz
    # --- ducking
    act = actividad(v, SR)
    env = envolvente_ducking(act)
    t_env = np.arange(len(env)) / 100.0
    env_s = np.interp(np.arange(n) / SR, t_env, env)
    # nivel base: música «bajo la voz» = voz − debajo; en pausas sube `sube_en_pausas` dB
    est = lambda x: np.stack([x, x], 1)                                              # la voz sale por los dos canales (dual-mono): se mide como estéreo
    lu_v = D.lufs(est(voz), SR)
    # medir la música sola dentro de las zonas con voz para fijar la ganancia
    zona = env_s > 0.9
    ganancia_pausa_db = a.sube_en_pausas
    g_pausa = 10 ** (ganancia_pausa_db / 20)
    curva = g_pausa + (1.0 - g_pausa) * env_s                                      # 1 con voz, g_pausa sin voz
    lu_m_zona = D.lufs(m[zona] if zona.sum() > SR * 5 else m, SR)
    base_db = (lu_v - a.debajo) - lu_m_zona
    base = 10 ** (base_db / 20)
    mus = m * (base * curva)[:, None]
    mezcla = mus.copy()
    mezcla[:, 0] += v
    mezcla[:, 1] += v
    g_final = a.lufs - D.lufs(mezcla, SR)                                           # nivel del conjunto (estéreo, BS.1770): la proporción voz/música no cambia
    mezcla *= 10 ** (g_final / 20)
    mus *= 10 ** (g_final / 20)
    v = v * 10 ** (g_final / 20)
    y, red = D.limitador(mezcla, SR, techo_db=-1.5)
    out = Path(a.salida)
    sf.write(str(out) + ".wav", y.astype(np.float32), SR, subtype="PCM_24")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(out) + ".wav", "-codec:a", "libmp3lame", "-b:a", "192k", str(out) + ".mp3"], check=True)
    # --- medidas reales
    musica_bajo_voz = D.lufs(mus[zona], SR) if zona.sum() > SR * 5 else float("nan")
    voz_en_zona = D.lufs(est(v[zona]), SR)
    rep = dict(duracion_s=round(n / SR, 1), voz_lufs_estereo_antes=round(lu_v, 2), ganancia_final_db=round(g_final, 2), musica_bajo_voz_lufs=round(float(musica_bajo_voz), 2), voz_en_zona_lufs=round(float(voz_en_zona), 2),
               diferencia_real_db=round(float(voz_en_zona - musica_bajo_voz), 1), objetivo_db=a.debajo, ganancia_base_db=round(base_db, 1),
               musica_sube_en_pausas_db=a.sube_en_pausas, mezcla_lufs=round(D.lufs(y, SR), 2), pico_real_db=round(D.pico_real_db(y, SR), 2),
               recortes=int((np.abs(y) >= 0.999).sum()), reduccion_limitador_db=round(float(red), 2), pct_tiempo_con_voz=round(float(zona.mean() * 100), 1))
    if not a.sin_whisper:
        from faster_whisper import WhisperModel
        import jiwer
        wm = WhisperModel("small", device="cpu", compute_type="int8", cpu_threads=2)

        def transcribir(x):
            tmp = out.with_suffix(".tmp16.wav")
            import librosa
            sf.write(tmp, librosa.resample(mono(x).astype(np.float64), orig_sr=SR, target_sr=16000), 16000)
            seg, _ = wm.transcribe(str(tmp), language="es", beam_size=1, condition_on_previous_text=False, vad_filter=True)
            t = " ".join(s.text.strip() for s in seg)
            tmp.unlink()
            return t
        t_sola = transcribir(v)
        t_mezcla = transcribir(y)
        norm = jiwer.Compose([jiwer.ToLowerCase(), jiwer.RemovePunctuation(), jiwer.RemoveMultipleSpaces(), jiwer.Strip()])
        rep["whisper_wer_mezcla_vs_voz_sola_pct"] = round(100 * jiwer.wer(norm(t_sola), norm(t_mezcla)), 1)
        rep["palabras_voz_sola"] = len(t_sola.split())
        rep["palabras_mezcla"] = len(t_mezcla.split())
        rep["texto_voz_sola"] = t_sola[:240]
        rep["texto_mezcla"] = t_mezcla[:240]
    Path(str(out) + "_informe.json").write_text(json.dumps(rep, indent=1, ensure_ascii=False))
    print(json.dumps(rep, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
