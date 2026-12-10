#!/usr/bin/env python
"""ep003 numeric delivery gates (plan R2 section 8). Usage: python gates.py [frames_dir] [q]   -> prints a table and writes gates.json
timeline gates (gaze, foot slip) need no frames; frame gates (palette, cuts, parallax, style, silhouette) read the rendered PNGs / re-render at low q."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

os.environ.setdefault("NUMBA_NUM_THREADS", "2")
os.environ.setdefault("OMP_NUM_THREADS", "2")
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(HERE))
import cv2
import numpy as np

import build
from engine import compare, palette_gta6 as PAL
from engine.mesh import cat as CT, motion as M

FPS = 30
res = {}


def gaze():
    tl = build.timeline()
    yaw = np.array([abs(t["head"][0]) for t in tl])
    on_cam = []
    for t in tl:
        hy, hp = t["head"][0], t["head"][1]
        fl = np.array([np.cos(hp) * np.cos(hy), np.sin(hp), -np.cos(hp) * np.sin(hy)])
        wf = CT.Ry(t["psi"]) @ fl
        hw = t["pos"] + np.array([0, 44.0, 0])
        dc = np.asarray(t["cam"]["pos"]) - hw; dc /= np.linalg.norm(dc)
        on_cam.append(float(np.degrees(np.arccos(np.clip(wf @ dc, -1, 1)))))
    on_cam = np.array(on_cam)
    off = yaw > np.radians(35)
    runs, start = [], None
    for i, v in enumerate(off):
        if v and start is None: start = i
        if (not v or i == len(off) - 1) and start is not None:
            if i - start >= 8: runs.append((start, i))
            start = None
    cam_s = float((on_cam < 20).sum() / FPS)
    blinks = sum(len(v) for v in M.BLINKS.values())
    res["gaze"] = dict(head_yaw_off_travel_gt35deg_intervals=len(runs), intervals_frames=runs, seconds_head_toward_camera_lt20deg=round(cam_s, 2), blinks=blinks,
                       passed=bool(len(runs) >= 3 and cam_s >= 2.0 and blinks >= 6))


def slip():
    tl = build.timeline(); worst = 0.0; n = 0
    for a, b in zip(tl[:-1], tl[1:]):
        if a["shot"] != b["shot"] or a["speed"] <= 1.0: continue
        fa, fb = M.fwd(a["psi"]), M.fwd(b["psi"])
        for k in ("LF", "RF", "LH", "RH"):
            if a["pose"]["lifts"][k] > 0.3 or b["pose"]["lifts"][k] > 0.3: continue            # only feet in stance in both frames
            wa = a["pos"] @ fa + a["pose"]["feet"][k][0]; wb = b["pos"] @ fa + b["pose"]["feet"][k][0]
            worst = max(worst, abs(wb - wa)); n += 1
    res["foot_slip"] = dict(max_cm_per_frame=round(worst, 3), stance_samples=n, passed=bool(worst < 0.6))


def palette(d, q):
    rs = []
    for f in range(15, 750, 30):
        if any(abs(f - c) < 6 for c in (150, 330, 570)): continue
        img = cv2.imread(str(d / f"f{f:05d}.png"))[:, :, ::-1].astype(np.float32) / 255
        rs.append(PAL.palette_gate(img, tol=0.07, need=0.90, max_foreign=0.01))
    fr = np.array([r["fraction_in_palette"] for r in rs]); fh = np.array([r["foreign_hue"] for r in rs])
    res["palette"] = dict(frames=len(rs), mean_fraction_in_palette=round(float(fr.mean()), 3), min_fraction=round(float(fr.min()), 3), mean_foreign_hue=round(float(fh.mean()), 4),
                          max_foreign_hue=round(float(fh.max()), 4), per_frame_pass_rate=round(float(np.mean([r["passed"] for r in rs])), 3), passed=bool(fr.mean() >= 0.85 and fh.mean() <= 0.02))


def cuts(d):
    prev, diffs = None, []
    for f in range(750):
        im = cv2.imread(str(d / f"f{f:05d}.png"), cv2.IMREAD_REDUCED_GRAYSCALE_4).astype(np.float32)
        diffs.append(0.0 if prev is None else float(np.abs(im - prev).mean())); prev = im
    diffs = np.array(diffs); med = np.median(diffs)
    spikes = [int(i) for i in np.nonzero(diffs > max(6 * med, 4.0))[0]]
    bad = [i for i in spikes if min(abs(i - c) for c in (150, 330, 570)) > 5]
    res["frame_diff"] = dict(median=round(float(med), 3), spikes=spikes, spikes_outside_cuts=bad, passed=bool(len(bad) == 0))


OWNER_OUTLINE = [(170, 120), (205, 150), (245, 170), (290, 180), (340, 160), (385, 150), (430, 148), (470, 130), (520, 75), (570, 35), (600, 80), (640, 125), (655, 190),
                 (690, 235), (711, 245), (711, 579), (120, 579), (130, 520), (150, 440), (150, 330), (160, 260), (150, 190)]


def parallax():
    """Exact 3D flow: back-project every non-cat pixel with the depth buffer of frame f, project it with the camera of frame f+3 and compare near vs far
    pixel motion (pixels of the nearest / farthest quarter of the geometry). A flat cut-out layer stack would give ~1; true depth gives >> 1."""
    out = []
    tl = build.timeline()
    for f in (70, 190, 250, 380, 470, 640):
        a, dep, base, st, cm = build.render_layers(f, 0.3)
        c2 = tl[f + 3]["cam"]
        cam2 = build.R.Cam(c2["pos"], c2["target"], base.w, base.h, fov=c2["fov"], roll=c2["roll"])
        ys, xs = np.mgrid[0:base.h, 0:base.w].astype(np.float64)
        dx = (xs - base.cx) / base.fpx; dy = -(ys - base.cy) / base.fpx
        z = np.where(dep < 1e5, dep, np.nan)
        P = base.pos[None, None] + z[..., None] * (base.f[None, None] + dx[..., None] * base.r[None, None] + dy[..., None] * base.u[None, None])
        ok = np.isfinite(z) & (cm < 0.01)
        pr = cam2.project(P[ok]); zz = z[ok]
        cam_rot = build.R.Cam(base.pos, base.pos + cam2.f, base.w, base.h, fov=c2["fov"], roll=c2["roll"]); pr_rot = cam_rot.project(P[ok])       # same position, new orientation
        mag = np.hypot(pr[:, 0] - xs[ok], pr[:, 1] - ys[ok])                                                                                       # what the viewer sees
        res_mag = np.hypot(pr[:, 0] - pr_rot[:, 0], pr[:, 1] - pr_rot[:, 1])                                                                       # translation parallax only
        near = zz < np.percentile(zz, 25); far = zz > np.percentile(zz, 75)
        out.append((round(float(np.median(mag[near]) / max(np.median(mag[far]), 1e-3)), 1), round(float(np.median(res_mag[near]) / max(np.median(res_mag[far]), 1e-3)), 1),
                    round(float(np.percentile(zz, 95) / np.percentile(zz, 5)), 0)))
    raw, par, rng = [o[0] for o in out], [o[1] for o in out], [o[2] for o in out]
    res["parallax"] = dict(raw_flow_ratio_near_far=raw, translation_parallax_ratio=par, depth_range_p95_over_p5=rng, median_translation_ratio=float(np.median(par)),
                           passed=bool(np.median(par) >= 5.0 and np.median(rng) >= 15),
                           note="exact reprojection with the true depth buffer (frames 70,190,250,380,470,640); translation_parallax_ratio removes the camera-rotation part "
                                "(depth independent) and compares the nearest vs farthest quarter of the non-cat geometry; raw ratio is what the eye sees")


def silhouette():
    """Hero silhouette vs the owner's drawing. The drawing (a cropped face bust on a gradient with white whiskers) cannot be segmented automatically
    (Lab distance, GrabCut and u2net all failed), so its outline was hand-traced as a polygon (OWNER_OUTLINE, crop of the drawing at y>=540, x>=20)."""
    rm = np.zeros((580, 712), np.uint8); cv2.fillPoly(rm, [np.array(OWNER_OUTLINE, np.int32)], 1); rm = rm.astype(bool)
    best = None
    for f in list(range(10, 150, 10)) + list(range(570, 750, 10)):
        im, dep, base, st, cm = build.render_layers(f, 0.4)
        m = cm > 0.5
        for flip in (False, True):
            mm = m[:, ::-1] if flip else m
            if mm.sum() < 500: continue
            r = compare.silhouette_metrics(compare.clean_mask(mm), rm)
            if best is None or r["iou"] > best[0]["iou"]: best = (r, f, flip)
    res["silhouette_vs_owner_drawing"] = dict(best_frame=best[1], flipped=best[2], **best[0], passed=bool(best[0]["iou"] >= 0.72), note="hand-traced outline; restyle gate 0.72")


def style():
    import open_clip, torch
    model, _, pre = open_clip.create_model_and_transforms("ViT-B-32", pretrained="laion2b_s34b_b79k"); model.eval()
    def emb(rgb):
        from PIL import Image
        x = pre(Image.fromarray(rgb)).unsqueeze(0)
        with torch.no_grad(): e = model.encode_image(x)
        return (e / e.norm(dim=-1, keepdim=True))[0].numpy()
    def crop_sq(a):
        h, w = a.shape[:2]; s = min(h, w); y0 = (h - s) // 2
        return a[y0:y0 + s, (w - s) // 2:(w - s) // 2 + s]
    alb = emb(cv2.imread(str(ROOT / "refs/albion/albion_cat_mount.jpg"))[:, :, ::-1])
    pst = emb(cv2.imread(str(ROOT / "refs/gta6/poster.jpg"))[:, :, ::-1])
    cap = cv2.VideoCapture(str(ROOT / "episodios/ep002-gato-nuevo-estilo/final.mp4")); v1 = []
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    for f in np.linspace(60, n - 60, 6).astype(int):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(f)); ok, fr = cap.read()
        if ok: v1.append(emb(crop_sq(fr[:, :, ::-1])))
    v3 = []
    for f in (100, 262, 420, 480, 640):
        im = cv2.imread(str(Path(sys.argv[1] if len(sys.argv) > 1 else build.CACHE / "frames" / "q0.4") / f"f{f:05d}.png"))[:, :, ::-1]
        v3.append(emb(crop_sq(im)))
    s = lambda L, r: float(np.mean([l @ r for l in L]))
    res["style_clip"] = dict(ep003_vs_albion=round(s(v3, alb), 4), ep002v1_vs_albion=round(s(v1, alb), 4), ep003_vs_poster=round(s(v3, pst), 4), ep002v1_vs_poster=round(s(v1, pst), 4),
                             passed=bool(s(v3, alb) > s(v1, alb)), note="CLIP ViT-B/32 cosine similarity of centre-cropped frames; higher = closer to the reference")


if __name__ == "__main__":
    d = Path(sys.argv[1]) if len(sys.argv) > 1 else build.CACHE / "frames" / "q0.4"
    q = float(sys.argv[2]) if len(sys.argv) > 2 else 0.4
    for name, fn in (("gaze", gaze), ("slip", slip), ("palette", lambda: palette(d, q)), ("cuts", lambda: cuts(d)), ("parallax", parallax), ("silhouette", silhouette), ("style", style)):
        try:
            fn()
        except Exception as e:                                           # a failing gate must be visible, not silent
            res[name] = dict(error=repr(e)[:300], passed=False)
        print(name, json.dumps(res.get({"slip": "foot_slip", "cuts": "frame_diff", "style": "style_clip", "silhouette": "silhouette_vs_owner_drawing"}.get(name, name)), default=str)[:600], flush=True)
    (HERE / "gates.json").write_text(json.dumps(res, indent=1, default=str))
    print("ALL PASS" if all(v.get("passed") for v in res.values()) else "SOME GATES FAIL:", [k for k, v in res.items() if not v.get("passed")])
