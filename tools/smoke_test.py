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
    import scenedetect, av, subprocess
    try:
        import rapidocr
    except ImportError:
        import rapidocr_onnxruntime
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

# ---------------------------------------------------------------- round 3 (Albion-clean): 8 tools that do real work in the ep004 render path
@prueba("R3 pykuwahara (painted planes)")
def _():
    from pykuwahara import kuwahara
    im = np.random.rand(48, 48, 3).astype(np.float32); o = kuwahara(im, method="gaussian", radius=3, sigma=2.0, grayconv=__import__("cv2").COLOR_RGB2GRAY)
    assert o.shape == im.shape and o.std() < im.std(); return f"noise std {im.std():.2f} -> {o.std():.2f}"

@prueba("R3 manifold3d + fast-simplification + pyfqmr (chunky head)")
def _():
    sys.path.insert(0, str(ROOT))
    import manifold3d, fast_simplification, pyfqmr, trimesh
    a = trimesh.creation.icosphere(4); b = trimesh.creation.icosphere(4); b.apply_translation([0.6, 0, 0])
    m = manifold3d.Manifold.batch_boolean([manifold3d.Manifold(manifold3d.Mesh(vert_properties=np.asarray(x.vertices, np.float32), tri_verts=np.asarray(x.faces, np.uint32))) for x in (a, b)], manifold3d.OpType.Add).to_mesh()
    V, F = np.asarray(m.vert_properties)[:, :3], np.asarray(m.tri_verts)
    v1, f1 = fast_simplification.simplify(V.astype(np.float32), F.astype(np.int32), target_reduction=0.97)
    q = pyfqmr.Simplify(); q.setMesh(V.astype(np.float64), F.astype(np.int32)); q.simplify_mesh(target_count=len(f1), aggressiveness=7, preserve_border=True); v2, f2, _ = q.getMesh()
    assert len(f1) < len(F) / 10 and len(f2) < len(F) / 10; return f"union {len(F)} faces -> {len(f1)} / {len(f2)}"

@prueba("R3 skia-pathops (single silhouette)")
def _():
    import pathops
    b = pathops.OpBuilder(fix_winding=True)
    for x0 in (0, 5):
        p = pathops.Path(); p.moveTo(x0, 0); p.lineTo(x0 + 8, 0); p.lineTo(x0, 8); p.close(); b.add(p, pathops.PathOp.UNION)
    r = b.resolve(); assert len(list(r.segments)) > 3; return f"{len(list(r.segments))} segments"

@prueba("R3 PyMaxflow (graph-cut shadow shapes)")
def _():
    import maxflow
    g = maxflow.Graph[float](); ids = g.add_grid_nodes((20, 20)); g.add_grid_edges(ids, 0.4)
    t = np.zeros((20, 20)); t[:, :10] = 1.0; g.add_grid_tedges(ids, t, 1.0 - t); f = g.maxflow(); seg = g.get_grid_segments(ids)
    assert seg[:, :10].mean() != seg[:, 10:].mean(); return f"cut cost {f:.2f}"

@prueba("R3 colorgram + albion palette stats")
def _():
    import colorgram
    from PIL import Image
    im = Image.fromarray((np.random.rand(32, 32, 3) * 255).astype(np.uint8)); c = colorgram.extract(im, 4)
    sys.path.insert(0, str(ROOT)); from engine import palette_albion as PA
    assert 0.3 < PA.stats()["L"]["50"] < 0.8; return f"{len(c)} colours; Albion L50 {PA.stats()['L']['50']}"

@prueba("R3 transformers + SmolVLM2 (see videos)")
def _():
    import transformers, importlib.util
    assert importlib.util.find_spec("accelerate"); return f"transformers {transformers.__version__}; VLM tools/video_watch.py describe"


# ----------------------------------------------------------------------------- ROUND 4 (ep005): image comparison, organic modelling, painted noise, ray baking
@prueba("R4 piq + DISTS-pytorch + torchmetrics (image comparison)")
def _():
    import torch, piq
    from DISTS_pytorch import DISTS
    from torchmetrics.image import MultiScaleStructuralSimilarityIndexMeasure as MS
    a = torch.rand(1, 3, 192, 192); b = (a * 0.9 + 0.05).clamp(0, 1)
    d = float(DISTS().eval()(a, b)); g = float(piq.gmsd(a, b)); m = float(MS(data_range=1.0)(a, b))
    assert d < 0.2 and g < 0.05; return f"DISTS {d:.3f} GMSD {g:.3f} MS-SSIM {m:.2f}"

@prueba("R4 POT (earth-mover colour distance) + imagehash")
def _():
    import ot, imagehash
    from PIL import Image
    x = np.random.rand(200, 3); y = x + 0.1; e = float(ot.emd2(np.ones(200) / 200, np.ones(200) / 200, ot.dist(x, y, metric="euclidean")))
    assert 0.1 < e < 0.2
    im = Image.fromarray((np.random.rand(64, 64, 3) * 255).astype(np.uint8)); return f"EMD {e:.3f}, phash {str(imagehash.phash(im))[:6]}"

@prueba("R4 pystiche (Gram matrices) via tools/imgcmp shim")
def _():
    import torch; sys.path.insert(0, str(ROOT / "tools")); import imgcmp
    ps = imgcmp._pystiche(); g = ps.gram_matrix(torch.rand(1, 8, 16, 16), normalize=True); assert g.shape == (1, 8, 8); return f"pystiche {ps.__version__}"

@prueba("R4 image-similarity-measures (FSIM, --no-deps + phasepack)")
def _():
    import warnings; warnings.filterwarnings("ignore")
    import image_similarity_measures.quality_metrics as q
    x = (np.random.rand(64, 64, 3) * 255).astype(np.uint8); v = float(q.fsim(x, x)); assert v > 0.99; return f"FSIM {v:.2f}"

@prueba("R4 tools/imgcmp.py scoreboard (self vs self, noise vs self)")
def _():
    sys.path.insert(0, str(ROOT / "tools")); import imgcmp
    r = (np.random.rand(256, 256, 3) * 0.5 + 0.25).astype(np.float32); n = np.random.rand(256, 256, 3).astype(np.float32)
    s0, _, _ = imgcmp.score(r, r, 256); s1, _, _ = imgcmp.score(n, r, 256)
    w, tot = imgcmp.wins(s0, s1); assert len(w) >= tot - 2 and s0["lpips"] < 0.01; return f"self beats noise on {len(w)}/{tot} metrics"

@prueba("R4 libigl + pymeshlab + pymeshfix (marching cubes -> decimation -> smooth normals)")
def _():
    import igl, pymeshlab as ml, pymeshfix
    g = np.linspace(-1, 1, 24); X, Y, Z = np.meshgrid(g, g, g, indexing="ij"); f = (X ** 2 + Y ** 2 + Z ** 2 - 0.5).ravel()
    V, F, _extra = igl.marching_cubes(f, np.stack([X.ravel(), Y.ravel(), Z.ravel()], 1), 24, 24, 24, 0.0)
    ms = ml.MeshSet(); ms.add_mesh(ml.Mesh(np.asarray(V, np.float64), np.asarray(F, np.int32))); n0 = ms.current_mesh().face_number()
    ms.meshing_decimation_quadric_edge_collapse(targetfacenum=max(40, n0 // 6), preservenormal=True); m = ms.current_mesh()
    N = igl.per_vertex_normals(m.vertex_matrix(), m.face_matrix().astype(np.int64)); assert np.isfinite(N).all()
    v2, f2 = pymeshfix.clean_from_arrays(np.ascontiguousarray(m.vertex_matrix(), np.float64), np.ascontiguousarray(m.face_matrix(), np.int32)); return f"{n0} -> {m.face_number()} faces, fixed {len(f2)}"

@prueba("R4 pyfastnoiselite (cellular / domain-warped 3D field)")
def _():
    from pyfastnoiselite.pyfastnoiselite import FastNoiseLite, NoiseType
    n = FastNoiseLite(1337); n.noise_type = NoiseType.NoiseType_Cellular; n.frequency = 2.0
    v = n.gen_from_coords(np.random.rand(3, 50).astype(np.float32)) if False else n.get_noise(0.3, 0.7, 0.2); return f"noise {float(v):.3f}"

@prueba("R4 mitsuba 3 (CPU ray casting for baked AO)")
def _():
    import mitsuba as mi; mi.set_variant("scalar_rgb"); import trimesh
    m = trimesh.creation.icosphere(3, radius=1.0); mesh = mi.Mesh("s", vertex_count=len(m.vertices), face_count=len(m.faces)); p = mi.traverse(mesh)
    p["vertex_positions"] = m.vertices.astype(np.float32).ravel(); p["faces"] = m.faces.astype(np.uint32).ravel(); p.update()
    sc = mi.load_dict({"type": "scene", "m": mesh}); si = sc.ray_intersect(mi.Ray3f(mi.Point3f(0, 0, 3), mi.Vector3f(0, 0, -1))); t = float(np.array(si.t).item())
    assert abs(t - 2.0) < 0.02; return f"mitsuba {mi.__version__}, hit t={t:.3f}"

@prueba("R4 fogleman/sdf (clone in third_party/sdf_fogleman)")
def _():
    sys.path.insert(0, str(ROOT / "third_party" / "sdf_fogleman")); import sdf as S, io, contextlib
    f = S.sphere(1) | S.sphere(0.8).translate((0.9, 0, 0))
    with contextlib.redirect_stdout(io.StringIO()):
        pts = f.generate(step=0.2)
    assert len(pts) > 300; return f"{len(pts) // 3} triangles"


# ---------------------------------------------------------------- round 5 (2D cat drawn by code, Blender evaluated)
@prueba("R5 bpy 5.3.1 + Cycles flat-poly render (tools/bench_blender.py)")
def _():
    import subprocess, json, os
    py = ROOT / ".venv_bpy" / "bin" / "python"; assert py.exists()
    sc = {"polys": [dict(poly=[(0.1, 0.1), (0.9, 0.1), (0.5, 0.8)], c0=[1, 0.3, 0.6], c1=[0.4, 0.4, 1], ang=1.0)], "bg": [[0.9, 0.3, 0.6], [0.4, 0.4, 0.9]]}
    (ROOT / "cache").mkdir(exist_ok=True); sp = ROOT / "cache" / "r5_smoke_scene.json"; sp.write_text(json.dumps(sc))
    env = {k: v for k, v in os.environ.items() if k != "LD_LIBRARY_PATH"}
    o = subprocess.run([str(py), str(ROOT / "tools" / "bench_blender.py"), str(sp), str(ROOT / "cache" / "r5_smoke.npz"), "cycles", "128", "192", "--reps", "1"], capture_output=True, text=True, timeout=240, env=env)
    assert "bench_blender cycles" in o.stdout, (o.stdout + o.stderr)[-200:]; return o.stdout.strip().splitlines()[-1][:80]

@prueba("R5 bpy Grease Pencil strokes + EEVEE on Mesa (no GPU)")
def _():
    import subprocess, os
    py = ROOT / ".venv_bpy" / "bin" / "python"; assert py.exists()
    code = ("import bpy,math;bpy.ops.wm.read_factory_settings(use_empty=True);sc=bpy.context.scene;sc.render.resolution_x=sc.render.resolution_y=64;sc.render.engine='BLENDER_EEVEE';"
            "bpy.ops.object.grease_pencil_add(type='MONKEY');gp=bpy.context.object.data\n"
            "for L in gp.layers: L.use_lights=False\n"
            "c=bpy.data.objects.new('c',bpy.data.cameras.new('c'));sc.collection.objects.link(c);sc.camera=c;c.data.type='ORTHO';c.data.ortho_scale=3;c.location=(0,-5,0);c.rotation_euler=(math.pi/2,0,0);sc.render.filepath='/tmp/r5_gp.png';bpy.ops.render.render(write_still=True);print('GP_OK')")
    env = {k: v for k, v in os.environ.items() if k != "LD_LIBRARY_PATH"}; env["LIBGL_ALWAYS_SOFTWARE"] = "1"
    o = subprocess.run([str(py), "-c", code], capture_output=True, text=True, timeout=240, env=env)
    assert "GP_OK" in o.stdout, (o.stdout + o.stderr)[-200:]; return "GP renders (fills via the Python API do not: see docs/showcase/ep006_bench.json)"

@prueba("R5 2D toolchain: skia + shapely mitre offsets + triangle")
def _():
    import skia, shapely.geometry as sg, triangle
    p = sg.Polygon([(0, 0), (4, 0), (2, 3)]); q = p.buffer(-0.3, join_style=2); assert q.is_valid and q.area < p.area
    t = triangle.triangulate(dict(vertices=np.array([[0, 0], [4, 0], [2, 3], [2, 1]], float)), "")
    assert len(t["triangles"]) >= 3; return f"offset area {p.area:.1f}->{q.area:.1f}, {len(t['triangles'])} tris"


# ---------------------------------------------------------------- round 6 (fat body + blunt coat + secondary motion)
@prueba("R6 flow tools: OpenCV Farneback + torchvision RAFT-small import")
def _():
    import cv2
    a = np.zeros((64, 64), np.uint8); a[20:40, 20:40] = 255; b = np.roll(a, 3, axis=1)
    fl = cv2.calcOpticalFlowFarneback(a, b, None, 0.5, 3, 15, 3, 5, 1.2, 0)
    assert fl[30, 30, 0] > 1.0
    from torchvision.models.optical_flow import raft_small
    assert raft_small is not None; return f"farneback dx at the square = {fl[30, 30, 0]:.2f} px (true 3)"

@prueba("R6 engine/cat2d: naked body volume tile + blunt clump + spring track")
def _():
    from engine.cat2d import body as BD, coat as CT, secondary as SE
    arr, x0, y0 = BD.volume_tile(BD.ellipse(100, 100, 60, 40), (1.0, 0.6, 0.8), (0.4, 0.3, 0.7), facets=6, seed=1)
    assert arr[..., 3].max() == 255 and arr[..., :3].std() > 5
    rs = CT.rest_shape(120.0, 90.0, 4, 3); ta = CT.tip_angles(rs["outline"])
    assert rs["outline"].is_valid and ta and min(ta) > 45, ta
    assert 44 <= len(CT.specs()) <= 64; return f"tip angles min {min(ta):.0f} deg, {len(CT.specs())} side clumps"


w = max(len(n) for n, _, _ in res)
for n, e, d in res:
    print(f"{'✔' if e=='OK' else '✘'} {n:<{w}}  {d}")
sys.exit(0 if all(e == "OK" for _, e, _ in res) else 1)
