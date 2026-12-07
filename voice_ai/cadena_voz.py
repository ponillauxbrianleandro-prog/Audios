#!/usr/bin/env python3
"""Cadena de voz profesional: OÍDOS (medir) → decidir contra la referencia → MANOS (procesar) → volver a medir, hasta 3 vueltas.

Oídos: LUFS y pico real (BS.1770), cresta, recortes, piso de ruido, bandas de energía, sibilancia, HNR/jitter/shimmer/F0 (Parselmouth vía `critico_voz`),
agudeza (mosqito) y, con `--modelos`, UTMOS (naturalidad), audiobox-aesthetics y faster-whisper (inteligibilidad: WER del procesado contra el original).
Manos: pasa-altos de 40 Hz (solo quita rumble: la fundamental de una voz grave está a 95–100 Hz), ecualización por bandas hacia el perfil de la voz de referencia V2-Y
(`referencia_v2y.json`) SOLO si una banda se desvía más de 3 dB, de-esser de banda dividida SOLO si los agudos (4–8 kHz) superan la referencia, compresor que solo toca los
picos, normalización a −16 LUFS y limitador de pico real propio (`dsp_pro.limitador`). SIN saturación (`tanh`) y SIN el Limiter de pedalboard.
Principio, medido con UTMOS y audiobox a igual sonoridad (ver HERRAMIENTAS.md): cada proceso extra de más baja un poco las métricas de calidad; la cadena existe para
ENTREGAR seguro (−16 LUFS, pico real ≤ −1,5 dBTP, sin recortes) y corregir solo defectos medibles, no para «mejorar» una voz que ya está bien.

  voice_ai/.venv_ears/bin/python voice_ai/cadena_voz.py entrada.mp3 [entrada2.mp3 …] [--salida carpeta] [--lufs -16] [--modelos]
Genera por archivo: <nombre>_pro.wav (24 bits, 44,1 kHz), <nombre>_pro.mp3, <nombre>_informe.json y <nombre>_espectros.png (antes/después).
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import dsp_pro as D  # noqa: E402

SR = 44100
CENTROS = dict(b50_200=None, b200_500=316.0, b500_1k=707.0, b1k_2k=1414.0, b2k_4k=2828.0, b4k_8k=5657.0, b8k_12k=None)
TOPE_EQ = dict(b50_200=(-6.0, 3.0), b200_500=(-6.0, 3.0), b500_1k=(-4.0, 4.0), b1k_2k=(-4.0, 4.0), b2k_4k=(-4.0, 3.0), b4k_8k=(-6.0, 2.0), b8k_12k=(-6.0, 2.0))   # dB (corte, realce) acumulados por banda
HNR_MAX_PERDIDA = 0.6       # dB de HNR sonoro que la cadena puede perder como máximo
PASO_EQ = 3.0               # dB: tope por vuelta
UMBRAL_EQ = 3.0             # dB: una banda solo se corrige si se desvía más que esto de la referencia
SIN_META = ("b8k_12k",)      # banda sin señal en voces de 24 kHz: se informa pero no se persigue (solo subiría ruido)


def leer(ruta, sr=SR):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(ruta), "-f", "f32le", "-ac", "1", "-ar", str(sr), "-"], capture_output=True, check=True).stdout
    return np.frombuffer(r, np.float32).astype(np.float64)


def referencia():
    return json.loads((AQUI / "referencia_v2y.json").read_text())


# ------------------------------------------------------------------------------------------------ OÍDOS
def hnr_sonoro(x, sr=SR):
    """HNR (Praat, método cc) promediado solo en los cuadros con voz detectada y a menos de 30 dB del máximo. A diferencia del HNR global de `critico_voz`,
    no cambia si se sube la ganancia o si hay una cola de sala entre palabras: mide la calidad de la voz, no el ruido de fondo."""
    import parselmouth
    s = parselmouth.Sound(signal.resample_poly(x, 24000, sr).astype(np.float64), 24000)
    h = s.to_harmonicity_cc(0.01, 70, 0.1, 4.5)
    inten, pt = s.to_intensity(70, 0.01), s.to_pitch(0.01, 70, 300)
    n = h.values.shape[1]
    th = np.array([h.get_time_from_frame_number(i + 1) for i in range(n)])
    hv = h.values[0]
    iv = np.array([inten.get_value(t) or -200 for t in th])
    fv = np.array([pt.get_value_at_time(t) for t in th], float)
    ok = (hv > -100) & (iv > np.nanmax(iv) - 30) & np.isfinite(fv)
    return float(hv[ok].mean()) if ok.any() else float("nan")


def oidos(x, sr=SR, rapido=False):
    import critico_voz as CV
    act = np.abs(x) > 1e-4
    h = int(0.05 * sr)
    n = len(x) // h
    r = np.sqrt((x[: n * h].reshape(n, h) ** 2).mean(axis=1))
    rms_act = float(np.sqrt(np.mean(x[act] ** 2))) if act.any() else 1e-9
    pico = float(np.abs(x).max())
    cv = CV.medir(x.astype(np.float32) if sr == CV.SR else signal.resample_poly(x, CV.SR, sr).astype(np.float32), CV.SR)
    # sibilancia: cuánto sobresalen las eses (envolvente 5–9,5 kHz) sobre su mediana, en dB
    sos = signal.butter(4, [5000 / (sr / 2), 9500 / (sr / 2)], "bandpass", output="sos")
    s = signal.sosfiltfilt(sos, x)
    es = np.sqrt((s[: n * h].reshape(n, h) ** 2).mean(axis=1)) + 1e-12
    es = es[r > r.max() * 10 ** (-40 / 20)]
    m = dict(
        lufs=round(D.lufs(x, sr), 2), pico_real_dbtp=round(D.pico_real_db(x, sr), 2), pico_dbfs=round(20 * np.log10(pico + 1e-12), 2),
        cresta_db=round(20 * np.log10(pico / (rms_act + 1e-12)), 1), recorte_pct=round(float(np.mean(np.abs(x) > 0.999) * 100), 4),
        piso_ruido_dbfs=round(float(20 * np.log10(np.percentile(r[r > 1e-5], 10) + 1e-12)), 1) if (r > 1e-5).any() else None,
        bandas_db=D.bandas_db(x, sr), centroide_hz=round(D.centroide_hz(x[act], sr)),
        sibilancia_p95_dB=round(float(20 * np.log10(np.percentile(es, 95) / np.median(es))), 1), sibilancia_nivel_db=round(float(20 * np.log10(np.percentile(es, 90))), 1),
        f0_mediana_hz=cv["f0_mediana"], f0_rango_st=cv["f0_rango_st"], hnr_db=cv["hnr_db"], hnr_sonoro_db=round(hnr_sonoro(x, sr), 2), jitter_pct=cv["jitter_pct"], shimmer_pct=cv["shimmer_pct"],
    )
    try:                                                                       # agudeza (mosqito) sobre 6 s del tramo más fuerte
        from mosqito.sq_metrics import sharpness_din_st
        k = int(np.argmax(np.convolve(r, np.ones(int(6 / 0.05)) / (6 / 0.05), "valid")))
        seg = x[k * h: k * h + 6 * sr]
        seg = signal.resample_poly(seg, 48000, sr) if sr != 48000 else seg
        seg = seg / (np.sqrt(np.mean(seg ** 2)) + 1e-12) * 2e-5 * 10 ** (70 / 20) * np.sqrt(1.0)   # nivel de escucha fijo (70 dB SPL) para comparar archivos
        m["agudeza_acum"] = round(float(sharpness_din_st(seg, 48000, field_type="free")), 3)
    except Exception as e:                                                     # se declara, no se oculta
        m["agudeza_acum"] = "falla: %s" % type(e).__name__
    return m


# ------------------------------------------------------------------------------------------------ MANOS
def manos(x, sr, cfg):
    from pedalboard import Pedalboard, HighpassFilter, LowShelfFilter, HighShelfFilter, PeakFilter, Compressor, Reverb
    eq = cfg["eq"]
    etapas = [HighpassFilter(cutoff_frequency_hz=cfg.get("hpf_hz", 70.0))]
    if abs(eq.get("b50_200", 0)) > 0.1:
        etapas.append(LowShelfFilter(cutoff_frequency_hz=160.0, gain_db=eq["b50_200"], q=0.7))
    for b, fc in CENTROS.items():
        if fc and abs(eq.get(b, 0)) > 0.1:
            etapas.append(PeakFilter(cutoff_frequency_hz=fc, gain_db=eq[b], q=0.8))
    if abs(eq.get("b8k_12k", 0)) > 0.1:
        etapas.append(HighShelfFilter(cutoff_frequency_hz=8500.0, gain_db=eq["b8k_12k"], q=0.7))
    y = Pedalboard(etapas)(x.astype(np.float32)[None, :], sr)[0].astype(np.float64)
    y, red_s = D.de_esser(y, sr, 5000.0, 9500.0, cfg["deess_umbral_db"], 3.0) if cfg["deess_umbral_db"] is not None else (y, 0.0)
    y = Pedalboard([Compressor(threshold_db=cfg["comp_umbral_db"], ratio=2.0, attack_ms=18.0, release_ms=170.0)])(y.astype(np.float32)[None, :], sr)[0].astype(np.float64)
    if cfg["sala"] > 0:
        y = Pedalboard([Reverb(room_size=0.12, damping=0.65, wet_level=cfg["sala"], dry_level=1.0 - cfg["sala"] * 0.5, width=0.7)])(y.astype(np.float32)[None, :], sr)[0].astype(np.float64)
    # sonoridad objetivo + limitador de pico real (la ganancia se afina dos veces porque el limitador baja un poco la sonoridad)
    g = cfg["lufs"] - D.lufs(y, sr)
    for _ in range(3):
        z, red = D.limitador(y * 10 ** (g / 20), sr, cfg["techo_db"], 10.0)
        err = cfg["lufs"] - D.lufs(z, sr)
        if abs(err) < 0.15:
            break
        g += err
    return z, dict(deess_reduccion_max_db=round(red_s, 1), limitador_reduccion_max_db=round(red, 1), ganancia_db=round(g, 1))


# ------------------------------------------------------------------------------------------------ DECIDIR
def decidir(m, ref, cfg, vuelta, m0):
    """Mueve la configuración según la desviación medida contra la referencia. Devuelve (cfg, desvíos, ¿cumple?)."""
    desv = {b: round(ref["bandas_db"][b] - v, 1) for b, v in m["bandas_db"].items() if b in ref["bandas_db"]}
    for b, d in desv.items():
        if b in SIN_META:
            continue
        paso = float(np.clip(0.5 * d, -PASO_EQ, PASO_EQ)) if abs(d) > UMBRAL_EQ else 0.0
        cfg["eq"][b] = float(np.clip(cfg["eq"].get(b, 0.0) + paso, *TOPE_EQ[b]))
    # agudos por encima de la referencia (4–8 kHz) → de-esser; si ya está activo y siguen altos, baja 2 dB. (La «sibilancia p95» se informa pero no se persigue:
    # en habla natural las eses sobresalen 15–25 dB de su mediana y los modelos de calidad penalizan sacarlas.)
    if -desv.get("b4k_8k", 0.0) > 1.5:
        cfg["deess_umbral_db"] = (m["sibilancia_nivel_db"] - 2.0) if cfg["deess_umbral_db"] is None else cfg["deess_umbral_db"] - 2.0
    if m["cresta_db"] < 13.0:                                                  # aplastada (< 13 dB, como pide `critico_voz`): el compresor se relaja
        cfg["comp_umbral_db"] += 3.0
    perdida = m0["hnr_sonoro_db"] - m["hnr_sonoro_db"]
    if perdida > HNR_MAX_PERDIDA:                                              # la calidad de la voz manda sobre el balance tonal
        for b in cfg["eq"]:
            cfg["eq"][b] *= 0.55
        cfg["comp_umbral_db"] += 2.5
    cumple = bool(perdida <= HNR_MAX_PERDIDA and all(abs(d) <= UMBRAL_EQ for b, d in desv.items() if b not in SIN_META) and abs(m["lufs"] - cfg["lufs"]) <= 0.5
              and m["pico_real_dbtp"] <= cfg["techo_db"] + 0.3 and m["recorte_pct"] == 0.0 and m["cresta_db"] >= 13.0)
    return cfg, desv, cumple


def espectros(x0, x1, sr, ruta):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(2, 2, figsize=(13, 6.5), gridspec_kw=dict(width_ratios=[1.6, 1]))
    for i, (x, tit) in enumerate(((x0, "antes"), (x1, "después"))):
        f, t, S = signal.spectrogram(x, sr, nperseg=2048, noverlap=1536)
        ax[i, 0].pcolormesh(t, f / 1000, 10 * np.log10(S + 1e-12), vmin=-110, vmax=-30, shading="auto", cmap="magma")
        ax[i, 0].set_ylim(0, 12); ax[i, 0].set_title("espectrograma — %s" % tit); ax[i, 0].set_ylabel("kHz")
    ref = referencia()["bandas_db"]
    for x, c, n in ((x0, "#888", "antes"), (x1, "#1a7", "después")):
        b = D.bandas_db(x, sr)
        ax[0, 1].plot(list(b), list(b.values()), "o-", color=c, label=n)
    ax[0, 1].plot(list(ref), list(ref.values()), "k--", label="referencia V2-Y"); ax[0, 1].legend(); ax[0, 1].set_title("bandas (dB rel. al total)")
    ax[0, 1].tick_params(axis="x", rotation=30)
    for x, c in ((x0, "#888"), (x1, "#1a7")):
        f, P = signal.welch(x, sr, nperseg=4096)
        ax[1, 1].semilogx(f[1:], 10 * np.log10(P[1:] + 1e-14), color=c, lw=0.9)
    ax[1, 1].set_xlim(50, 16000); ax[1, 1].set_title("espectro promedio"); ax[1, 1].set_xlabel("Hz")
    plt.tight_layout(); plt.savefig(ruta, dpi=100); plt.close()


def procesar(ruta, carpeta, lufs=-16.0, modelos=False, verbose=True):
    ruta = Path(ruta)
    nombre = ruta.stem
    x0 = leer(ruta)
    ref = referencia()
    cfg = dict(eq={}, deess_umbral_db=None, comp_umbral_db=None, sala=0.0, lufs=lufs, techo_db=-1.5, hpf_hz=40.0)
    m0 = oidos(x0)
    act = np.abs(x0) > 1e-4
    cfg["comp_umbral_db"] = round(20 * np.log10(np.sqrt(np.mean(x0[act] ** 2))) + 6.0, 1)            # ~6 dB sobre el RMS activo: solo trabaja en los picos
    if ref["bandas_db"]["b4k_8k"] - m0["bandas_db"]["b4k_8k"] < -1.5:                                  # agudos por encima de la referencia: de-esser desde el inicio
        cfg["deess_umbral_db"] = m0["sibilancia_nivel_db"] - 2.0
    historial = []
    mejor = None
    for v in range(1, 4):
        cfg_v = json.loads(json.dumps(cfg))
        y, info = manos(x0, SR, cfg_v)
        m = oidos(y)
        cfg_sig, desv, cumple = decidir(m, ref, json.loads(json.dumps(cfg_v)), v, m0)
        historial.append(dict(vuelta=v, config=cfg_v, manos=info, medidas=m, desvio_vs_ref_db=desv, cumple=cumple))
        score = sum(abs(d) for b, d in desv.items() if b not in SIN_META) + 6.0 * max(0.0, (m0["hnr_sonoro_db"] - m["hnr_sonoro_db"]) - HNR_MAX_PERDIDA)
        if mejor is None or score < mejor[0]:
            mejor = (score, y, m, cfg_v, info)
        if verbose:
            print("  vuelta %d: LUFS %.1f | %.1f dBTP | cresta %.1f | sibil. %.1f dB | HNR sonoro %.2f (entrada %.2f) | desvío bandas %s | %s" % (v, m["lufs"], m["pico_real_dbtp"], m["cresta_db"], m["sibilancia_p95_dB"], m["hnr_sonoro_db"], m0["hnr_sonoro_db"], desv, "cumple" if cumple else "ajusta"))
        if cumple:
            break
        cfg = cfg_sig
    _, y, m1, cfg_f, info = mejor
    carpeta = Path(carpeta); carpeta.mkdir(parents=True, exist_ok=True)
    wav = carpeta / (nombre + "_pro.wav")
    sf.write(str(wav), y, SR, subtype="PCM_24")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(wav), "-codec:a", "libmp3lame", "-b:a", "256k", str(wav.with_suffix(".mp3"))], check=True)
    espectros(x0, y, SR, carpeta / (nombre + "_espectros.png"))
    inf = dict(archivo=ruta.name, duracion_s=round(len(x0) / SR, 1), antes=m0, despues=m1, config_final=cfg_f, manos=info, vueltas=historial, referencia=ref)
    if modelos:
        inf["modelos"] = modelos_oidos(ruta, wav)
    (carpeta / (nombre + "_informe.json")).write_text(json.dumps(inf, ensure_ascii=False, indent=1))
    return inf


def modelos_oidos(antes, despues):
    """UTMOS, audiobox-aesthetics y faster-whisper: antes y después. Cada modelo que falla se declara en el informe."""
    out = {}
    try:
        import torch
        torch.set_num_threads(2)
        mod = torch.hub.load(str(AQUI.parent / "ext" / "SpeechMOS"), "utmos22_strong", source="local", trust_repo=True)
        for k, f in (("antes", antes), ("despues", despues)):
            w = leer(f, 16000)[: 16000 * 40]
            with torch.no_grad():
                out.setdefault("utmos", {})[k] = round(float(mod(torch.tensor(w, dtype=torch.float32)[None, :], 16000)[0]), 3)
    except Exception as e:
        out["utmos"] = "falla: %s: %s" % (type(e).__name__, str(e)[:160])
    try:
        import torch
        from audiobox_aesthetics.infer import initialize_predictor
        pr = initialize_predictor()
        for k, f in (("antes", antes), ("despues", despues)):
            w = torch.tensor(leer(f, 16000)[: 16000 * 40], dtype=torch.float32)[None, :]      # tensor en memoria (torchcodec no está instalado)
            out.setdefault("audiobox", {})[k] = {a: round(float(b), 2) for a, b in pr.forward([dict(path=w, sample_rate=16000)])[0].items()}
    except Exception as e:
        out["audiobox"] = "falla: %s: %s" % (type(e).__name__, str(e)[:160])
    try:
        from faster_whisper import WhisperModel
        import jiwer
        w = WhisperModel("small", device="cpu", compute_type="int8", cpu_threads=2)
        tx = {}
        for k, f in (("antes", antes), ("despues", despues)):
            import tempfile
            t = tempfile.NamedTemporaryFile(suffix=".wav", delete=False).name
            sf.write(t, leer(f, 16000)[: 16000 * 60], 16000)
            seg, _ = w.transcribe(t, language="es", beam_size=1)
            tx[k] = " ".join(s.text.strip() for s in seg)
        out["whisper"] = dict(wer_despues_vs_antes=round(float(jiwer.wer(tx["antes"].lower(), tx["despues"].lower())), 3), texto_antes=tx["antes"][:240], texto_despues=tx["despues"][:240])
    except Exception as e:
        out["whisper"] = "falla: %s: %s" % (type(e).__name__, str(e)[:160])
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("archivos", nargs="+")
    ap.add_argument("--salida", default=str(AQUI / "procesadas"))
    ap.add_argument("--lufs", type=float, default=-16.0)
    ap.add_argument("--modelos", action="store_true")
    a = ap.parse_args()
    for f in a.archivos:
        print("==", f)
        inf = procesar(f, a.salida, a.lufs, a.modelos)
        for k in ("lufs", "pico_real_dbtp", "cresta_db", "sibilancia_p95_dB", "centroide_hz", "hnr_db", "hnr_sonoro_db", "jitter_pct", "agudeza_acum"):
            print("  %-20s antes %-10s después %s" % (k, inf["antes"].get(k), inf["despues"].get(k)))
