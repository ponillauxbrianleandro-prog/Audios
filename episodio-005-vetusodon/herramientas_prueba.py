#!/usr/bin/env python3
"""Prueba REAL de cada herramienta de audio (Fase 0): corre cada una sobre audio de este proyecto y guarda la salida en herramientas_prueba.json.
Una herramienta que falla queda marcada «falla» con su error; no se reemplaza ni se simula.

  OMP_NUM_THREADS=1 voice_ai/.venv_ears/bin/python episodio-005-vetusodon/herramientas_prueba.py [prueba ...]
"""
import json
import os
import subprocess
import sys
import time
import traceback
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")

RAIZ = Path(__file__).resolve().parents[1]
EP = RAIZ / "episodio-005-vetusodon"
TMP = Path(os.environ.get("PRUEBA_TMP", "/tmp/claude-0/s/541263171189/scratchpad/prueba_audio"))
TMP.mkdir(parents=True, exist_ok=True)
VOZ = RAIZ / "voice_ai" / "muestras" / "muestra-v6-inicio.mp3"
TANGO = EP / "musica" / "ref" / "tango_referencia.mp3"
SALIDA = EP / "herramientas_prueba.json"
R = json.loads(SALIDA.read_text()) if SALIDA.exists() else {}


def wav(origen, nombre, sr=None, mono=True, ini=None, dur=None):
    f = TMP / nombre
    cmd = ["ffmpeg", "-y", "-loglevel", "error"] + (["-ss", str(ini)] if ini else []) + (["-t", str(dur)] if dur else []) + ["-i", str(origen)]
    if sr:
        cmd += ["-ar", str(sr)]
    if mono:
        cmd += ["-ac", "1"]
    subprocess.run(cmd + [str(f)], check=True)
    return f


def registrar(nombre):
    def deco(fn):
        def run():
            t = time.time()
            try:
                out = fn()
                R[nombre] = dict(estado="probada", segundos=round(time.time() - t, 1), salida=out)
            except Exception as e:
                R[nombre] = dict(estado="falla", segundos=round(time.time() - t, 1), error="%s: %s" % (type(e).__name__, str(e)[:400]),
                                 traza=traceback.format_exc()[-600:])
            print("%-16s %s  %s" % (nombre, R[nombre]["estado"], json.dumps(R[nombre].get("salida", R[nombre].get("error")), ensure_ascii=False)[:300]), flush=True)
            SALIDA.write_text(json.dumps(R, indent=1, ensure_ascii=False))
        PRUEBAS[nombre] = run
        return run
    return deco


PRUEBAS = {}


@registrar("pedalboard")
def _():
    import numpy as np, soundfile as sf
    from pedalboard import Pedalboard, HighpassFilter, Compressor, Limiter, Convolution, PeakFilter
    x, sr = sf.read(wav(VOZ, "voz44.wav", 44100))
    tabla = Pedalboard([HighpassFilter(70), PeakFilter(300, -2.0, 1.0), Compressor(threshold_db=-20, ratio=2.2, attack_ms=12, release_ms=140), Limiter(threshold_db=-1.5)])
    y = tabla(x.astype(np.float32)[None, :], sr)[0]
    return dict(duracion_s=round(len(x) / sr, 1), pico_antes=round(float(np.abs(x).max()), 3), pico_despues=round(float(np.abs(y).max()), 3))


@registrar("parselmouth")
def _():
    import parselmouth
    s = parselmouth.Sound(str(wav(VOZ, "voz22.wav", 22050)))
    f0 = s.to_pitch(pitch_floor=60, pitch_ceiling=300)
    v = f0.selected_array["frequency"]; v = v[v > 0]
    hnr = s.to_harmonicity_cc().values; hnr = hnr[hnr > -100]
    pp = parselmouth.praat.call(s, "To PointProcess (periodic, cc)", 60, 300)
    jit = parselmouth.praat.call(pp, "Get jitter (local)", 0, 0, 0.0001, 0.02, 1.3)
    return dict(f0_mediana_hz=round(float(__import__("numpy").median(v)), 1), hnr_db=round(float(hnr.mean()), 1), jitter_local=round(float(jit), 4))


@registrar("pyloudnorm")
def _():
    import soundfile as sf, pyloudnorm as pl, numpy as np
    x, sr = sf.read(wav(VOZ, "voz44.wav", 44100))
    return dict(lufs=round(pl.Meter(sr).integrated_loudness(x), 2), pico_dbfs=round(20 * np.log10(np.abs(x).max()), 2))


@registrar("mosqito")
def _():
    import soundfile as sf, numpy as np
    from mosqito.sq_metrics import loudness_zwst, sharpness_din_st
    x, sr = sf.read(wav(TANGO, "tango48.wav", 48000, ini=30, dur=6))
    x = x * 2.0 * 2e-5 * 10 ** (70 / 20) / (np.sqrt(np.mean(x ** 2)) + 1e-9) * (1 / 1)            # nivel de escucha 70 dB SPL (convención)
    N, N_spec, _ = loudness_zwst(x, sr)
    S = sharpness_din_st(x, sr, field_type="free")
    return dict(sonoridad_sone=round(float(N), 2), agudeza_acum=round(float(S), 3))


@registrar("madmom")
def _():
    from madmom.features.beats import RNNBeatProcessor, DBNBeatTrackingProcessor
    import numpy as np
    f = wav(TANGO, "tango44_mono.wav", 44100, ini=20, dur=60)
    act = RNNBeatProcessor()(str(f))
    b = DBNBeatTrackingProcessor(fps=100, min_bpm=60, max_bpm=200)(act)
    ibi = np.diff(b)
    return dict(pulsos=len(b), tempo_bpm=round(60.0 / float(np.median(ibi)), 1), desvio_ibi_ms=round(float(np.std(ibi) * 1000), 1))


@registrar("panns")
def _():
    import numpy as np, soundfile as sf, librosa
    from panns_inference import AudioTagging, labels
    x, sr = sf.read(wav(TANGO, "tango32.wav", 32000, ini=30, dur=10))
    at = AudioTagging(checkpoint_path=None, device="cpu")
    p, _e = at.inference(x[None, :].astype(np.float32))
    top = np.argsort(p[0])[::-1][:8]
    return {labels[i]: round(float(p[0][i]), 3) for i in top}


@registrar("audiobox")
def _():
    from audiobox_aesthetics.infer import initialize_predictor
    pr = initialize_predictor()
    import torch, soundfile as sf
    x, sr = sf.read(wav(TANGO, "tango16.wav", 16000, ini=30, dur=10))      # tensor en memoria: evita torchcodec, que no está instalado
    out = pr.forward([dict(path=torch.tensor(x, dtype=torch.float32)[None, :], sample_rate=sr)])
    return out[0]


@registrar("whisper")
def _():
    from faster_whisper import WhisperModel
    m = WhisperModel("small", device="cpu", compute_type="int8", cpu_threads=1)
    seg, info = m.transcribe(str(wav(VOZ, "voz16.wav", 16000)), language="es", beam_size=1)
    txt = " ".join(s.text.strip() for s in seg)
    return dict(idioma=info.language, texto=txt[:200])


@registrar("utmos")
def _():
    import torch, soundfile as sf
    torch.set_num_threads(1)
    modelo = torch.hub.load(str(RAIZ / "ext" / "SpeechMOS"), "utmos22_strong", source="local", trust_repo=True)
    x, sr = sf.read(wav(VOZ, "voz16.wav", 16000))
    with torch.no_grad():
        mos = modelo(torch.tensor(x, dtype=torch.float32)[None, :], sr)
    return dict(utmos=round(float(mos[0]), 3))


@registrar("sfizz")
def _():
    import mido
    sfz = RAIZ / "ext" / "karoryfer.meatbass" / "Programs" / "pizz_basic.sfz"
    m = mido.MidiFile(ticks_per_beat=480)
    tr = mido.MidiTrack(); m.tracks.append(tr)
    tr.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(122)))
    for n in (40, 43, 47, 52):
        tr.append(mido.Message("note_on", note=n, velocity=90, time=0)); tr.append(mido.Message("note_off", note=n, velocity=0, time=480))
    mid = TMP / "bajo.mid"; m.save(mid)
    out = TMP / "bajo_sfizz.wav"
    exe = RAIZ / "ext" / "sfizz" / "build" / "library" / "bin" / "sfizz_render"
    r = subprocess.run([str(exe), "--sfz", str(sfz), "--midi", str(mid), "--wav", str(out), "--samplerate", "44100", "--quality", "3"], capture_output=True, text=True, timeout=300)
    import soundfile as sf, numpy as np
    x, sr = sf.read(out)
    return dict(rc=r.returncode, duracion_s=round(len(x) / sr, 2), pico=round(float(np.abs(x).max()), 3), rms_db=round(20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-9), 1), stderr=r.stderr[-160:])


@registrar("fluidsynth_sf3")
def _():
    import mido, soundfile as sf, numpy as np
    sf3 = EP / "musica" / "sf2" / "MuseScore_General.sf3"
    m = mido.MidiFile(ticks_per_beat=480)
    tr = mido.MidiTrack(); m.tracks.append(tr)
    tr.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(122)))
    tr.append(mido.Message("program_change", program=21, time=0))                     # GM 21 = Acordeón
    for n in (60, 64, 67, 72):
        tr.append(mido.Message("note_on", note=n, velocity=80, time=0)); tr.append(mido.Message("note_off", note=n, velocity=0, time=480))
    mid = TMP / "acordeon.mid"; m.save(mid)
    out = TMP / "acordeon_fs.wav"
    r = subprocess.run(["fluidsynth", "-ni", "-g", "0.8", "-r", "44100", "-F", str(out), str(sf3), str(mid)], capture_output=True, text=True, timeout=300)
    x, sr = sf.read(out)
    return dict(rc=r.returncode, duracion_s=round(len(x) / sr, 2), pico=round(float(np.abs(x).max()), 3))


if __name__ == "__main__":
    quer = sys.argv[1:] or list(PRUEBAS)
    for q in quer:
        PRUEBAS[q]()
