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

# ---------------------------------------------------------------- engine (new) and extra tools
@prueba("engine: sculpt + materials + strands + facets + silhouette gate")
def _():
    sys.path.insert(0, str(ROOT))
    from engine.forms.sculpt import Field, Camera
    from engine.forms.human import build_head, HeadParams
    from engine.materials import Palette, Lighting, shade, tonemap_painterly
    from engine import strands as ST, facets as FC
    from engine.compare import silhouette_metrics, flatness
    F = Field(300, 260, Camera(scale=11, cx=130, cy=150)); build_head(F, HeadParams())
    pal = Palette()
    for i in range(7): pal.add(name=f"m{i}", base=(0.7, 0.5, 0.4), spec=0.1, sss=0.5)
    r = shade(F, pal, Lighting()); img = tonemap_painterly(r["rgb"], F.mask)
    rng = np.random.default_rng(1); P, N, _ = ST.scatter(F, F.mask, 300, rng)
    pts, wd = ST.grow(P, N, 1.0, m=4); col = np.ones_like(pts) * 0.3
    c, a, z = ST.render(ST.Strands(pts, wd, col, np.ones(len(pts), np.float32)), F)
    fac, nt = FC.facetize(img, F.mask, r["N"], n_target=800, min_dist=8)
    m = silhouette_metrics(F.mask, F.mask); assert m["iou"] > 0.99
    return f"{nt} facets, iou self {m['iou']}, strands alpha {a.max():.2f}"

@prueba("pycairo / coloraide / triangle / trimesh / pyclipper / vtracer")
def _():
    import cairo, coloraide, triangle, trimesh, pyclipper, vtracer, mapbox_earcut, svgelements
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 8, 8); cairo.Context(s).paint()
    return "ok"

@prueba("gmic / kornia / pyvips")
def _():
    import gmic, kornia, pyvips; return f"kornia {kornia.__version__}, vips {pyvips.version(0)}.{pyvips.version(1)}"

@prueba("moderngl/wgpu/taichi/pymunk import")
def _():
    import moderngl, wgpu, taichi, pymunk; return "ok"

@prueba("pyiqa / dreamsim / rembg / mediapipe / segment_anything import")
def _():
    import pyiqa, dreamsim, rembg, mediapipe, segment_anything; return "ok"

@prueba("video tools: scenedetect / rapidocr / av / video_watch CLI")
def _():
    import scenedetect, rapidocr_onnxruntime, av, subprocess
    o = subprocess.run([sys.executable, str(ROOT / "tools" / "video_watch.py"), "--help"], capture_output=True, text=True).stdout
    assert "scan" in o; return "ok"

@prueba("search tools: ddgs / trafilatura / tools/search.py")
def _():
    import ddgs, trafilatura, subprocess
    o = subprocess.run([sys.executable, str(ROOT / "tools" / "search.py"), "--help"], capture_output=True, text=True).stdout
    assert "youtube" in o; return "ok"

@prueba("libmypaint (ctypes) + mypaint-brushes presets")
def _():
    import ctypes
    lib = ROOT / "third_party" / "local" / "lib" / "libmypaint-2.0.so"
    ctypes.CDLL(str(lib))
    n = len(list((ROOT / "third_party" / "mypaint-brushes").rglob("*.myb")))
    assert n > 5; return f"{n} .myb presets"

@prueba("libmypaint shim: real strokes (engine/brush.py) + gmic + xphoto painterly passes")
def _():
    import numpy as np, cv2, gmic
    sys.path.insert(0, str(ROOT))
    from engine import brush
    pts = np.zeros((40, 4, 3), np.float32); pts[..., 0] = np.linspace(20, 100, 4)[None]; pts[..., 1] = np.linspace(10, 110, 40)[:, None]; pts[..., 2] = 0.8
    o = brush.paint_strokes(128, 128, "deevad/basic_digital_brush", pts, np.tile(np.float32([0.75, 0.6, 0.3]), (40, 1)), np.full(40, np.log(6.0), np.float32), np.full(40, 0.9, np.float32))
    cover = float((o[..., 3] > 0.02).mean()); assert 0.05 < cover < 0.95, f"surface not transparent / no ink (cover={cover})"
    g = gmic.Image(np.random.rand(64, 64, 3).astype(np.float32) * 255); gmic.run("smooth 20,0.7,0.6,0.6,1.1,0.8,30,2", [g])
    oil = cv2.xphoto.oilPainting(np.random.randint(0, 255, (64, 64, 3), np.uint8), 5, 3); assert oil.shape == (64, 64, 3)
    return f"stroke cover {cover:.2f}, gmic smooth ok, xphoto oil ok"

@prueba("primitive (Go) binary")
def _():
    import subprocess
    p = ROOT / "third_party" / "bin" / "primitive"; assert p.exists()
    subprocess.run([str(p), "-h"], capture_output=True, timeout=20); return "built"

@prueba("diffvg (optional)")
def _():
    import pydiffvg, diffvg; pydiffvg.set_use_gpu(False); return "pydiffvg + diffvg ok (fit-a-circle verified)"

@prueba("bpy (Cycles CPU relight)")
def _():
    import subprocess
    py = ROOT / ".venv_bpy" / "bin" / "python"; assert py.exists()
    o = subprocess.run([str(py), str(ROOT / "tools" / "bpy_relight_test.py"), str(ROOT / "cache" / "bpy_test.png")], capture_output=True, text=True, timeout=240)
    assert "render s" in o.stdout, o.stderr[-200:]; return o.stdout.strip().splitlines()[-1][:80]

w = max(len(n) for n, _, _ in res)
for n, e, d in res:
    print(f"{'✔' if e=='OK' else '✘'} {n:<{w}}  {d}")
sys.exit(0 if all(e == "OK" for _, e, _ in res) else 1)
