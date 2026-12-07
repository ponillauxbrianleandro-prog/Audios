#!/usr/bin/env python3
"""Prueba rápida de que cada herramienta instalada funciona."""
import importlib, os, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("HF_HOME", str(ROOT / "models" / "hf"))
import numpy as np

res = []
def prueba(nombre):
    def deco(fn):
        t = time.time()
        try:
            detalle = fn()
            res.append((nombre, "OK", f"{detalle or ''} ({time.time()-t:.1f}s)"))
        except Exception as e:
            res.append((nombre, "FALLA", repr(e)[:160]))
    return deco

@prueba("skia raster")
def _():
    import skia
    s = skia.Surface(256, 256); c = s.getCanvas(); c.clear(skia.ColorWHITE)
    p = skia.Paint(AntiAlias=True, Color=skia.ColorRED); c.drawCircle(128, 128, 60, p)
    a = np.array(s.makeImageSnapshot()); assert a[128, 128, :3].max() > 200
    return f"skia {skia.__version__}"

@prueba("opencv + xphoto")
def _():
    import cv2
    img = (np.random.rand(64, 64, 3) * 255).astype(np.uint8)
    cv2.edgePreservingFilter(img); cv2.xphoto.oilPainting(img, 3, 1)
    return f"cv2 {cv2.__version__}"

@prueba("numba JIT")
def _():
    import numba
    @numba.njit
    def f(x):
        s = 0.0
        for i in range(x.size): s += x[i]
        return s
    f(np.ones(10)); return f"numba {numba.__version__}"

@prueba("scikit-image/scipy/shapely/opensimplex")
def _():
    import skimage, scipy.ndimage as nd, shapely, opensimplex
    nd.distance_transform_edt(np.ones((8, 8))); return "ok"

@prueba("parselmouth (Praat)")
def _():
    import parselmouth
    s = parselmouth.Sound(np.sin(2*np.pi*120*np.arange(16000)/16000), 16000)
    f0 = s.to_pitch().selected_array["frequency"]; return f"F0≈{np.median(f0[f0>0]):.0f}Hz"

@prueba("pyworld")
def _():
    import pyworld as pw
    x = np.sin(2*np.pi*150*np.arange(16000)/16000).astype(np.float64)
    f0, t = pw.harvest(x, 16000); sp = pw.cheaptrick(x, f0, t, 16000); ap = pw.d4c(x, f0, t, 16000)
    y = pw.synthesize(f0, sp, ap, 16000); return f"{len(y)} muestras"

@prueba("librosa/pyloudnorm/noisereduce")
def _():
    import librosa, pyloudnorm, noisereduce
    return f"librosa {librosa.__version__}"

@prueba("pedalboard")
def _():
    import pedalboard as pb
    b = pb.Pedalboard([pb.Reverb(), pb.Compressor(), pb.Distortion()])
    b(np.random.randn(1, 4800).astype(np.float32) * 0.1, 48000); return pb.__version__

@prueba("tinysoundfont")
def _():
    import tinysoundfont; return "importa"

@prueba("torch CPU")
def _():
    import torch
    return f"torch {torch.__version__} {(torch.randn(64,64)@torch.randn(64,64)).shape}"

@prueba("silero-vad")
def _():
    from silero_vad import load_silero_vad; load_silero_vad(); return "modelo cargado"

@prueba("faster-whisper small (ASR)")
def _():
    from faster_whisper import WhisperModel
    WhisperModel("small", device="cpu", compute_type="int8", download_root=str(ROOT/"models"/"hf")); return "modelo cargado"

@prueba("open_clip")
def _():
    import open_clip; return f"open_clip {open_clip.__version__}"

@prueba("lpips/torchcrepe/demucs import")
def _():
    import lpips, torchcrepe, demucs; return "ok"

@prueba("yt-dlp / youtube-transcript-api / musicbrainz")
def _():
    import yt_dlp, youtube_transcript_api, musicbrainzngs; return f"yt-dlp {yt_dlp.version.__version__}"

@prueba("ffmpeg")
def _():
    import subprocess
    o = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True, text=True).stdout
    assert "libx264" in o; return "libx264 ok"

w = max(len(n) for n, _, _ in res)
for n, e, d in res:
    print(f"{'✔' if e=='OK' else '✘'} {n:<{w}}  {d}")
sys.exit(0 if all(e == "OK" for _, e, _ in res) else 1)
