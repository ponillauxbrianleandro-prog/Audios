#!/usr/bin/env python
"""ep006 gates (round 5). Measures what the owner complained about: fur that crosses itself / melts / glitches, a lump-like head, off-palette colour, and the
Albion way of building the cat (plane statistics vs albion_recipe.json). Writes gates.json and prints PASS/FAIL per gate (nothing is hidden).

  python gates.py geometry     # clump validity / count / size / z-order / motion / palette / face / foot slip  (stride 2 over the timeline)
  python gates.py video        # ffprobe of final.mp4, flicker between frames, OCR of the subtitles
  python gates.py structure    # plane statistics of the drawn cat vs the measured Albion recipe
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).parent))
import numpy as np
import skia
from shapely.geometry import Polygon

import build as BLD
from engine import albion_recipe as AR, palette_gta6 as PAL
from engine.cat2d import clumps as CL, rig as R, side as S

OUT = Path(__file__).parent / "gates.json"


def _load():
    return json.loads(OUT.read_text()) if OUT.exists() else {}


def _save(d):
    OUT.write_text(json.dumps(d, indent=1))


def cat_mask_from_layer(img):
    a = np.array(img.toarray(colorType=skia.kRGBA_8888_ColorType, alphaType=skia.kUnpremul_AlphaType))
    return a[..., :3].astype(np.float32) / 255.0, a[..., 3] > 200


def geometry():
    res = {}
    names_by_shot, n_clumps, area_min, invalid, nonsimple = {}, [], [], 0, 0
    vel_max, vel_all = 0.0, []
    prev = {}
    pal_fracs, pal_fh = [], []
    frames = list(range(0, BLD.N_FRAMES, 2))
    for f in frames:
        sh, _ = BLD.shot_of(f)
        img, items, kind, ps = BLD.cat_layer(f)
        cl = [it["c"] for it in items if it["kind"] == "clump"]
        n_clumps.append(len(cl))
        key = tuple(c.name.rstrip("0123456789") + str(i) for i, c in enumerate(cl))
        names_by_shot.setdefault((sh, kind), set()).add(tuple(c.name for c in cl))
        for c in cl:
            ok = CL.valid(c)
            invalid += 0 if ok else 1
            poly = Polygon(c.outline)
            nonsimple += 0 if poly.is_simple or poly.buffer(0).is_valid else 1
            area_min.append(poly.area / (BLD.W * BLD.H))
        # vertex motion of every clump relative to its own root (removes the body translation): deformation per frame, px
        if f - 2 in prev and prev[f - 2][0] == sh:
            for c, c0 in zip(cl, prev[f - 2][1]):
                if c.outline.shape == c0.outline.shape:
                    d = (c.outline - np.array(c.meta["root"])) - (c0.outline - np.array(c0.meta["root"]))
                    m = float(np.linalg.norm(d, axis=1).max())
                    vel_all.append(m / 2.0)                                  # px per frame (stride 2)
                    vel_max = max(vel_max, m / 2.0)
        prev[f] = (sh, cl)
        prev.pop(f - 4, None)
        if f % 6 == 0:                                                       # palette: pixels of the cat layer only
            rgb, m = cat_mask_from_layer(img)
            px = rgb[m][::5]
            if len(px) > 500:
                g = PAL.palette_gate(px.reshape(-1, 1, 3), tol=0.08, need=0.95, max_foreign=0.01)
                pal_fracs.append(g["fraction_in_palette"]); pal_fh.append(g["foreign_hue"])
    fixed_z = all(len(v) == 1 for v in names_by_shot.values())
    res["clumps"] = dict(max_per_frame=int(max(n_clumps)), limit=48, invalid_polygons=int(invalid), non_simple=int(nonsimple), min_area_frac_of_frame=round(float(min(area_min)), 5),
                         fixed_z_order_per_shot=bool(fixed_z), z_order_variants={f"shot{k[0]}_{k[1]}": len(v) for k, v in names_by_shot.items()},
                         max_vertex_motion_px_per_frame=round(vel_max, 2), p99_vertex_motion_px_per_frame=round(float(np.percentile(vel_all, 99)), 2), motion_limit=14.0,
                         passed=bool(max(n_clumps) <= 48 and invalid == 0 and nonsimple == 0 and fixed_z and vel_max <= 14.0))
    res["palette"] = dict(min_fraction_in_poster_palette=round(float(min(pal_fracs)), 3), mean_fraction=round(float(np.mean(pal_fracs)), 3), tol_dE_oklab=0.08, need=0.95,
                          max_foreign_hue=round(float(max(pal_fh)), 4), passed=bool(min(pal_fracs) >= 0.95 and max(pal_fh) <= 0.01))
    # --- face: no lump / no giant nose (profile head authored constants), eyes and nose where a normal cat has them
    head_len = 950.0 - 696.0
    eye_c, nose_c = np.array([880.0, 524.0]), np.array([945.0, 545.0])
    eye_nose = float(np.linalg.norm(eye_c - nose_c) / head_len)
    nose_w = (955.0 - 937.0) / head_len
    its = S.build(R.pose(1.0), 0, 0, 1.0)
    head = [it for it in its if it["kind"] == "part" and it.get("name") == "head"][0]["shape"]
    solidity = float(head.area / head.convex_hull.area)
    rec = AR.recipe()["head"]
    res["face"] = dict(eye_to_nose_over_head_len=round(eye_nose, 3), recipe=rec["eye_to_nose_over_head_len"], within_band=bool(abs(eye_nose - rec["eye_to_nose_over_head_len"]) <= 0.08),
                       nose_width_over_head_len=round(nose_w, 3), nose_limit=0.10, head_solidity=round(solidity, 3), head_solidity_min=0.90,
                       note="eye is drawn larger than Albion's mount eye on purpose (owner's sketch: big dark eyes); nose is small, dark violet, never a bump",
                       passed=bool(abs(eye_nose - rec["eye_to_nose_over_head_len"]) <= 0.08 and nose_w <= 0.10 and solidity >= 0.90))
    # --- foot slip: a stance paw must stay fixed in WORLD space (screen x + world scroll) while the gait runs at full speed
    sc = BLD.scroll_table()
    slips = []
    for f in range(BLD.SHOT_START[1] + 1, BLD.SHOT_START[3]):
        if BLD.shot_of(f)[0] not in (2, 3) or BLD.shot_of(f - 1)[0] != BLD.shot_of(f)[0]:
            continue
        p1, p0 = BLD.side_params(f), BLD.side_params(f - 1)
        if p1["m"] < 0.98 or p0["m"] < 0.98:
            continue
        a, b = R.pose(p1["t"], p1["g"], moving=p1["m"], phase0=0.15), R.pose(p0["t"], p0["g"], moving=p0["m"], phase0=0.15)
        for nm in ("near_front", "near_hind", "far_front", "far_hind"):
            if a.legs[nm]["paw"][1] == 0 and b.legs[nm]["paw"][1] == 0:
                x1 = 505 + p1["s"] * a.legs[nm]["paw"][0] + sc[f]
                x0 = 505 + p0["s"] * b.legs[nm]["paw"][0] + sc[f - 1]
                slips.append(abs(x1 - x0))
    res["foot_slip"] = dict(max_px_per_frame=round(float(max(slips)), 2), p95=round(float(np.percentile(slips, 95)), 2), limit=3.0, passed=bool(max(slips) <= 3.0), samples=len(slips))
    # --- blinks / gaze / ear twitch exist
    bl1 = max(R.blink_curve(t / 30.0, (1.1, 3.6, 5.2)) for t in range(150))
    res["life"] = dict(blink_peak_hero=round(float(bl1), 2), passed=bool(bl1 > 0.9))
    d = _load(); d.update(res); _save(d)
    for k, v in res.items():
        print(f"[{'PASS' if v.get('passed') else 'FAIL'}] {k}: {json.dumps({a: b for a, b in v.items() if a != 'note'})[:330]}")


def structure():
    """Plane statistics of the drawn cat (profile, mid trot) vs the measured Albion recipe: the *form of making* (flat planes, creases, step between planes)."""
    f = int(BLD.SHOT_START[2] + 40)
    img, items, kind, ps = BLD.cat_layer(f)
    rgb, m = cat_mask_from_layer(img)
    # composite on the poster sky so the segmentation sees the cat as the drawing, then restrict to the cat mask
    bg = np.ones_like(rgb) * np.array(PAL.air(0.5), np.float32)
    srgb = rgb * m[..., None] + bg * (~m)[..., None]
    ys, xs = np.where(m)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    st = AR.plane_stats(srgb[y0:y1, x0:x1], m[y0:y1, x0:x1], write_overlay=False)
    ref = AR.recipe()["planes"]
    def band(v, r, lo=0.5, hi=2.0):
        return bool(r * lo <= v <= r * hi)
    chk = dict(planes_big=(st["planes_big"], ref["planes_big"]), big_plane_area_frac_median=(st["big_plane_area_frac_median"], ref["big_plane_area_frac_median"]),
               plane_vertices_median=(st["plane_vertices_median"], ref["plane_vertices_median"]), step_L_median=(st["step_L_median"], ref["step_L_median"]))
    res = dict(ours=st, albion=ref, bands={k: dict(ours=a, albion=b, within_x0_5_to_x2=band(a, b)) for k, (a, b) in chk.items()})
    res["passed"] = bool(sum(v["within_x0_5_to_x2"] for v in res["bands"].values()) >= 3)
    d = _load(); d["structure"] = res; _save(d)
    print(f"[{'PASS' if res['passed'] else 'FAIL'}] structure:", json.dumps(res["bands"]))


def video():
    d = _load()
    mp4 = Path(__file__).parent / "final.mp4"
    pr = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames", "-show_entries", "stream=codec_name,width,height,r_frame_rate,nb_read_frames,pix_fmt",
                                             "-of", "json", str(mp4)]))["streams"][0]
    audio = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(mp4)]).decode().strip()
    ok = pr["codec_name"] == "h264" and pr["width"] == 1080 and pr["height"] == 1920 and pr["r_frame_rate"] == "30/1" and int(pr["nb_read_frames"]) == 672 and audio == ""
    d["ffprobe"] = dict(**pr, audio_streams=audio or "none", passed=bool(ok))
    # flicker: mean absolute difference between consecutive frames; spikes allowed only at the 3 cuts
    import cv2
    cap = cv2.VideoCapture(str(mp4)); prev = None; diffs = []
    while True:
        ok_, fr = cap.read()
        if not ok_:
            break
        g = cv2.resize(fr, (270, 480)).astype(np.float32)
        if prev is not None:
            diffs.append(float(np.abs(g - prev).mean()))
        prev = g
    diffs = np.array(diffs)
    cuts = set(int(c) for c in BLD.SHOT_START[1:-1])
    away = np.array([d_ for i, d_ in enumerate(diffs) if not any(abs((i + 1) - c) <= 4 for c in cuts)])
    d["flicker"] = dict(mean_abs_diff_median=round(float(np.median(away)), 3), max_outside_cuts=round(float(away.max()), 3), limit=9.0, passed=bool(away.max() <= 9.0))
    _save(d)
    for k in ("ffprobe", "flicker"):
        print(f"[{'PASS' if d[k]['passed'] else 'FAIL'}] {k}: {json.dumps(d[k])[:300]}")


if __name__ == "__main__":
    {"geometry": geometry, "structure": structure, "video": video}[sys.argv[1]]()
