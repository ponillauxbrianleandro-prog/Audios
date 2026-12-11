#!/usr/bin/env python
"""Round-5 render bench: the SAME 2D drawing (cat-head wedge + 7 fur-clump shards with 3 planes each + ears, gradient fills, poster palette)
rendered by every candidate engine, scored with numbers, so the engine is chosen by results and not by taste.

  python tools/bench_render.py [--W 1080 --H 1920] [--out docs/showcase/ep006_bench.json]

Engines: skia (skia-python), cairo (pycairo), blender_gp (Grease Pencil + EEVEE on Mesa software GL), blender_cycles (CPU, flat emission meshes).
Metrics per engine: seconds per frame (best of the repetitions after warm-up), geometry IoU against skia (alpha of the polygons alone),
gradient banding (distinct 8-bit levels over a smooth strip, higher is smoother), mean |dRGB| against skia on the full drawing.
Decision rule (docs/brief.md section 12): Blender wins the tie if IoU >= 0.98, no banding loss > 10 % and <= 8 s per 1080x1920 frame; otherwise skia.
"""
from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from engine import palette_gta6 as PAL  # noqa: E402
from engine.strands import lin_to_srgb  # noqa: E402


def srgb(t, deep=False):
    f = PAL.deep if deep else PAL.air
    return [float(x) for x in np.clip(lin_to_srgb(np.asarray(f(t), np.float32)), 0, 1)]


def make_scene(W, H):
    """Deterministic test drawing in normalised units (x in 0..1, y up in 0..H/W)."""
    rng = np.random.default_rng(7)
    ar = H / W
    polys = []

    def shard(cx, cy, ang, L, Wd, t):
        # a wide leaf with 5 jagged teeth, split in 3 planes (base / shade / light) like an Albion clump
        ca, sa = math.cos(ang), math.sin(ang)
        R = lambda u, v: (cx + u * ca - v * sa, cy + u * sa + v * ca)
        teeth = [(L, 0.0)] + [(L * (0.78 - 0.14 * i), Wd * (0.5 - 0.1 * i) * (1 if i % 2 == 0 else 0.72)) for i in range(4)] + [(0.0, Wd * 0.18)]
        top = [R(u, v) for u, v in teeth]
        bot = [R(u, -v * 0.9) for u, v in teeth][::-1]
        base = top + bot[1:-1] + [R(0.0, -Wd * 0.18)]
        polys.append(dict(poly=base, c0=srgb(t), c1=srgb(min(t + 0.12, 1)), ang=ang))
        shade = [R(L, 0.0)] + [R(u, -v * 0.9) for u, v in teeth[1:-1]] + [R(0.0, -Wd * 0.18), R(L * 0.45, -Wd * 0.05)]
        polys.append(dict(poly=shade, c0=srgb(min(t + 0.2, 1), True), c1=srgb(min(t + 0.3, 1), True), ang=ang + math.pi / 2))
        light = [R(L, 0.0), R(L * 0.78, Wd * 0.5), R(L * 0.5, Wd * 0.42), R(L * 0.62, Wd * 0.08)]
        polys.append(dict(poly=light, c0=srgb(max(t - 0.1, 0)), c1=srgb(t), ang=ang - math.pi / 2))

    for i in range(7):
        shard(0.12 + 0.12 * i, ar * (0.30 + 0.12 * math.sin(i)), math.radians(-70 + 25 * i), 0.28, 0.14, 0.15 + 0.1 * i)
    # head wedge (two planes) with a small muzzle + two tall ears
    head = [(0.60, ar * 0.62), (0.80, ar * 0.66), (0.90, ar * 0.60), (0.86, ar * 0.52), (0.78, ar * 0.49), (0.70, ar * 0.50), (0.62, ar * 0.54)]
    polys.append(dict(poly=head, c0=srgb(0.35), c1=srgb(0.55), ang=0.4))
    polys.append(dict(poly=[head[2], head[3], head[4], (0.80, ar * 0.57)], c0=srgb(0.9), c1=[1.0, 0.89, 0.94], ang=-1.0))
    for ex in (0.64, 0.78):
        polys.append(dict(poly=[(ex, ar * 0.65), (ex + 0.04, ar * 0.79), (ex + 0.11, ar * 0.66)], c0=srgb(0.2), c1=srgb(0.3), ang=1.2))
    return dict(polys=polys, bg=[srgb(0.05), srgb(0.95)], W=W, H=H)


# --------------------------------------------------------------------------------------------- engines
def lin_grad_pts(poly, ang):
    p = np.asarray(poly, np.float64)
    d = np.array([math.cos(ang), math.sin(ang)])
    t = p @ d
    c = p.mean(0)
    h0, h1 = t.min(), t.max()
    return c + d * (h0 - c @ d), c + d * (h1 - c @ d)


def render_skia(scene, W, H, bg):
    import skia
    surf = skia.Surface(W, H)
    cv = surf.getCanvas()
    cv.clear(skia.ColorTRANSPARENT)
    S = W

    def pt(x, y):
        return skia.Point(x * S, H - y * S)

    def col(c):
        return skia.Color4f(c[0], c[1], c[2], 1.0)

    def fill(poly, c0, c1, ang):
        p0, p1 = lin_grad_pts(poly, ang)
        paint = skia.Paint(AntiAlias=True)
        paint.setShader(skia.GradientShader.MakeLinear([pt(*p0), pt(*p1)], [col(c0), col(c1)], None, skia.TileMode.kClamp))
        path = skia.Path()
        path.moveTo(pt(*poly[0]))
        for q in poly[1:]:
            path.lineTo(pt(*q))
        path.close()
        cv.drawPath(path, paint)

    if bg:
        fill([(0, 0), (1, 0), (1, H / W), (0, H / W)], scene["bg"][0], scene["bg"][1], -math.pi / 2)
    for it in scene["polys"]:
        fill(it["poly"], it["c0"], it["c1"], it["ang"])
    a = np.array(surf.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType, alphaType=skia.kUnpremul_AlphaType), np.float32) / 255.0
    return a


def render_cairo(scene, W, H, bg):
    import cairo
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    cr = cairo.Context(surf)
    S = W

    def fill(poly, c0, c1, ang):
        p0, p1 = lin_grad_pts(poly, ang)
        g = cairo.LinearGradient(p0[0] * S, H - p0[1] * S, p1[0] * S, H - p1[1] * S)
        g.add_color_stop_rgb(0, *c0)
        g.add_color_stop_rgb(1, *c1)
        cr.set_source(g)
        cr.move_to(poly[0][0] * S, H - poly[0][1] * S)
        for q in poly[1:]:
            cr.line_to(q[0] * S, H - q[1] * S)
        cr.close_path()
        cr.fill()

    if bg:
        fill([(0, 0), (1, 0), (1, H / W), (0, H / W)], scene["bg"][0], scene["bg"][1], -math.pi / 2)
    for it in scene["polys"]:
        fill(it["poly"], it["c0"], it["c1"], it["ang"])
    surf.flush()
    b = np.frombuffer(surf.get_data(), np.uint8).reshape(H, surf.get_stride() // 4, 4)[:, :W].astype(np.float32) / 255.0   # BGRA premultiplied
    a = b[..., 3:4]
    rgb = np.where(a > 0, b[..., [2, 1, 0]] / np.maximum(a, 1e-6), 0)
    return np.concatenate([rgb, a], -1)


def render_blender(scene, W, H, bg, mode, tmp):
    sp = tmp / "scene.json"
    sp.write_text(json.dumps(scene))
    out = tmp / f"{mode}_{'bg' if bg else 'fg'}.npz"
    py = ROOT / ".venv_bpy" / "bin" / "python"
    cmd = [str(py), str(ROOT / "tools" / "bench_blender.py"), str(sp), str(out), "gp" if mode == "blender_gp" else "cycles", str(W), str(H)] + (["--bg"] if bg else [])
    env = {k: v for k, v in __import__("os").environ.items() if k != "LD_LIBRARY_PATH"}      # env.sh points at skia's libEGL stub, which would shadow Mesa's EGL
    env["LIBGL_ALWAYS_SOFTWARE"] = "1"
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=1800, env=env)
    if r.returncode != 0 or not out.exists():
        return None, None, (r.stdout + r.stderr)[-800:]
    z = np.load(out)
    rgba = z["rgba"].copy()
    a = rgba[..., 3:4]
    # Blender gives colour already display-referred; un-premultiply the transparent pass
    if not bg:
        rgba[..., :3] = np.where(a > 1e-4, rgba[..., :3] / np.maximum(a, 1e-4), 0)
    return rgba, float(np.min(z["times"])), ""


# --------------------------------------------------------------------------------------------- metrics
def banding(img):
    strip = img[:, 8:16, :3].mean(1)                    # vertical strip of the smooth background gradient
    q = np.round(strip * 255).astype(np.int32)
    return int(len({tuple(r) for r in q}))


def edge_soft(a):
    m = (a > 0.02) & (a < 0.98)
    return float(m.sum() / max((a > 0.5).sum(), 1))


def iou(a, b):
    A, B = a > 0.5, b > 0.5
    return float((A & B).sum() / max((A | B).sum(), 1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--W", type=int, default=1080)
    ap.add_argument("--H", type=int, default=1920)
    ap.add_argument("--out", default=str(ROOT / "docs" / "showcase" / "ep006_bench.json"))
    ap.add_argument("--no-blender", action="store_true")
    a = ap.parse_args()
    W, H = a.W, a.H
    scene = make_scene(W, H)
    tmp = ROOT / "cache" / "bench"
    tmp.mkdir(parents=True, exist_ok=True)
    res = {"W": W, "H": H, "polygons": len(scene["polys"]), "engines": {}}
    ref_fg = ref_bg = None
    for name in ("skia", "cairo", "blender_gp", "blender_cycles"):
        if a.no_blender and name.startswith("blender"):
            continue
        t0 = time.time()
        if name in ("skia", "cairo"):
            fn = render_skia if name == "skia" else render_cairo
            fn(scene, W, H, False)
            ts = []
            for _ in range(3):
                t = time.time(); fg = fn(scene, W, H, False); ts.append(time.time() - t)
            bgi = fn(scene, W, H, True)
            sec, err = min(ts), ""
        else:
            fg, sec, err = render_blender(scene, W, H, False, name, tmp)
            bgi = render_blender(scene, W, H, True, name, tmp)[0] if fg is not None else None
        if fg is None or bgi is None:
            res["engines"][name] = dict(ok=False, error=err)
            print(name, "FAILED", err[-300:])
            continue
        if name == "skia":
            ref_fg, ref_bg = fg, bgi
        e = dict(ok=True, seconds_per_frame=round(sec, 3), banding_levels=banding(bgi), edge_softness=round(edge_soft(fg[..., 3]), 4),
                 iou_vs_skia=round(iou(fg[..., 3], ref_fg[..., 3]), 4) if ref_fg is not None else 1.0,
                 mean_abs_rgb_vs_skia=round(float(np.abs(bgi[..., :3] - ref_bg[..., :3]).mean()), 4) if ref_bg is not None else 0.0)
        res["engines"][name] = e
        print(name, e)
        try:
            import cv2
            cv2.imwrite(str(tmp / f"{name}.png"), (np.clip(bgi[..., [2, 1, 0]], 0, 1) * 255).astype(np.uint8))
        except Exception:
            pass
    g = res["engines"].get("blender_gp", {})
    sk = res["engines"].get("skia", {})
    ok = bool(g.get("ok") and g["iou_vs_skia"] >= 0.98 and g["banding_levels"] >= 0.9 * sk.get("banding_levels", 1) and g["seconds_per_frame"] <= 8.0)
    res["decision"] = dict(rule="blender_gp wins the tie if IoU>=0.98, banding>=90% of skia, <=8 s/frame at 1080x1920", blender_gp_wins=ok,
                           render_engine="blender_gp" if ok else "skia")
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(res, indent=1))
    print("decision:", res["decision"], "->", a.out)


if __name__ == "__main__":
    main()
