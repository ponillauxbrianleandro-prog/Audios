#!/usr/bin/env python
"""ep007 gates (round 6). They measure exactly what the owner complained about: "fur over bones" (the naked body must read as a chubby kitten on its own), too little / badly built fur
(count, coverage, blunt lobes - never spears or shark teeth), static fur (secondary motion measured on the analytic track AND re-measured from video pixels with the tracker that won
the bench, Farneback), plus the inherited gates (palette, foot slip, structure vs the Albion recipe, ffprobe, flicker). Writes gates.json; PASS/FAIL per gate, nothing hidden.

  python gates.py body         # naked body: mass ratios vs ep004 (+-25 %), core solidity, luminance range per lobe (volume is painted)
  python gates.py coat         # clump count / blunt tips / notches / validity / coverage / silhouette bulge
  python gates.py geometry     # over the timeline: valid clumps, fixed z-order, vertex motion, palette, face proportions, foot slip, blinks
  python gates.py motion       # secondary motion: caps, lag of the fur behind the body, fat jiggle, and the video-pixel check (Farneback on/off)
  python gates.py structure    # plane statistics of the drawn cat vs the measured Albion recipe
  python gates.py video        # ffprobe of final.mp4, flicker between frames
"""
from __future__ import annotations

import json
import math
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).parent))
import cv2
import numpy as np
import skia
from shapely.geometry import MultiPoint, Point, Polygon
from shapely.ops import unary_union

import build as BLD
from engine import albion_recipe as AR, palette_gta6 as PAL
from engine.cat2d import body as BD, bust as B, cat_front as CF, cat_side as CS, coat as CT, rig2 as R, secondary as SE

OUT = Path(__file__).parent / "gates.json"
STAND = R.pose(0.0, R.Gait(), moving=0.0)


def _load():
    return json.loads(OUT.read_text()) if OUT.exists() else {}


def _save(d):
    OUT.write_text(json.dumps(d, indent=1))


def _report(res):
    for k, v in res.items():
        print(f"[{'PASS' if v.get('passed') else 'FAIL'}] {k}: {json.dumps({a: b for a, b in v.items() if a != 'note'})[:360]}")


def cat_mask_from_layer(img):
    a = np.array(img.toarray(colorType=skia.kRGBA_8888_ColorType, alphaType=skia.kUnpremul_AlphaType))
    return a[..., :3].astype(np.float32) / 255.0, a[..., 3] > 200


def lobes(items):
    return {it["name"]: it for it in items if it["kind"] == "lobe"}


def L_range(shape, top, bot, kw):
    """CIE L* spread (p95 - p5, in 0..1 units) of the painted volume of one lobe."""
    kw = {k: v for k, v in kw.items() if k != "shadow"}
    arr, x0, y0 = BD.volume_tile(shape, top, bot, **kw)
    m = arr[..., 3] > 200
    lab = cv2.cvtColor(np.ascontiguousarray(arr[..., :3]).astype(np.float32) / 255.0, cv2.COLOR_RGB2Lab)[..., 0] / 100.0
    v = lab[m]
    return float(np.percentile(v, 95) - np.percentile(v, 5))


# ----------------------------------------------------------------------------- body (no fur): "strip the fur: it must look like a chubby kitten, not a skeleton"
def body():
    its = CS.build(STAND, 0.0, 0.0, 1.0, coat=False)
    lo = lobes(its)
    torso, belly, neck, head, muz = (lo[k]["shape"] for k in ("torso", "belly", "neck_chest", "head", "muzzle"))
    core = unary_union([torso, belly, neck, head, muz])
    tb = unary_union([torso, belly]).bounds
    length, depth = tb[2] - tb[0], tb[3] - tb[1]
    legl = lo["near_front"]["shape"].bounds
    leg_len = 0.0 - legl[1]
    head_w = head.bounds[2] - head.bounds[0]
    paw = lo["near_front_paw"]["shape"].bounds
    paw_w = paw[2] - paw[0]
    # ep004 (the design the owner liked): torso spans x -22..20.5 (42.5 long), depth 2*13 = 26, legs 21 -> depth/length 0.61, leg/depth 0.81 (engine/mesh/cat.py)
    ref_dl, ref_ld = 26.0 / 42.5, 21.0 / 26.0
    r_dl, r_ld, r_hd = depth / length, leg_len / depth, head_w / depth
    sol = float(core.area / core.convex_hull.area)
    ranges = {k: L_range(lo[k]["shape"], lo[k]["top"], lo[k]["bot"], lo[k]["kw"]) for k in ("torso", "head", "neck_chest", "belly", "near_hind", "near_front", "tail")}
    res = {}
    res["body_side"] = dict(torso_depth_over_length=round(r_dl, 3), ep004=round(ref_dl, 3), within_25pct=bool(abs(r_dl / ref_dl - 1) <= 0.25),
                            leg_over_torso_depth=round(r_ld, 3), ep004_leg=round(ref_ld, 3), leg_within_25pct=bool(abs(r_ld / ref_ld - 1) <= 0.25),
                            head_width_over_torso_depth=round(r_hd, 3), head_min=0.75, paw_width_px=round(paw_w, 1),
                            core_solidity=round(sol, 3), core_solidity_min=0.90,
                            luminance_range_per_lobe={k: round(v, 3) for k, v in ranges.items()}, luminance_range_min=0.12,
                            note="mass bands come from ep004's constants (the design the owner preferred); Albion's own masses could not be measured on a standard pose; head band is a design floor",
                            passed=bool(abs(r_dl / ref_dl - 1) <= 0.25 and abs(r_ld / ref_ld - 1) <= 0.25 and r_hd >= 0.75 and sol >= 0.90 and min(ranges.values()) >= 0.12))
    # --- bust: same questions on the front view
    pb = B.bust_pose(1.0)
    fi = CF.build(pb, 0.0, 0.0, 1.0, coat=False)
    fl = lobes(fi)
    fcore = unary_union([fl["head"]["shape"], fl["chest"]["shape"], fl["muzzle"]["shape"]])
    head_wb = fl["head"]["shape"].bounds
    chest_wb = fl["chest"]["shape"].bounds
    hr = (head_wb[2] - head_wb[0]) / (chest_wb[2] - chest_wb[0])
    fr = {k: L_range(fl[k]["shape"], fl[k]["top"], fl[k]["bot"], fl[k]["kw"]) for k in ("head", "chest", "muzzle")}
    fsol = float(fcore.area / fcore.convex_hull.area)
    res["body_front"] = dict(head_width_over_chest_width=round(hr, 3), head_width_min=0.55, core_solidity=round(fsol, 3), core_solidity_min=0.85,
                             luminance_range_per_lobe={k: round(v, 3) for k, v in fr.items()}, luminance_range_min=0.10,
                             passed=bool(hr >= 0.55 and fsol >= 0.85 and min(fr.values()) >= 0.10))
    d = _load(); d.update(res); _save(d); _report(res)


# ----------------------------------------------------------------------------- coat
def coat():
    specs, bspecs = CT.specs(), CT.bust_specs_cached()
    tips, notches, bad = [], [], 0
    per_clump = {}
    for sp in list(specs) + list(bspecs):
        rs = CT.rest_shape(sp.L, sp.W, sp.nl, sp.seed)
        o = rs["outline"]
        if not (o.is_valid and o.geom_type == "Polygon" and o.area > 10):
            bad += 1
        ta = CT.tip_angles(o)
        nn = CT.notch_count(o)
        tips += ta
        notches.append(nn)
        per_clump[sp.name] = (min(ta) if ta else 180.0, nn)
    tips = np.array(tips)
    min_per = np.array([v[0] for v in per_clump.values()])
    res = {}
    res["clump_shapes"] = dict(n_side=len(specs), n_bust=len(bspecs), limit_side=[44, 64], tip_angle_median_deg=round(float(np.median(tips)), 1), tip_angle_min_deg=round(float(tips.min()), 1),
                               tip_angle_p5=round(float(np.percentile(tips, 5)), 1), clumps_with_min_tip_under_45=int((min_per < 45).sum()),
                               notches_median=float(np.median(notches)), notches_min=int(min(notches)), notches_max=int(max(notches)), invalid_rest_polygons=int(bad),
                               rule="blunt lobes: median tip angle >= 70 deg, none < 45 deg; 3-5 shallow notches (plan)",
                               passed=bool(44 <= len(specs) <= 64 and np.median(tips) >= 70 and (min_per < 45).sum() == 0 and 3 <= np.median(notches) <= 5 and bad == 0))
    # coverage + bulge on the standing profile
    ps = R.pose(0.0, R.Gait(), moving=0.0)
    its_n = CS.build(ps, 0.0, 0.0, 1.0, coat=False)
    its_c = CS.build(ps, 0.0, 0.0, 1.0, coat=True, coat_fn=CT.make_coat_fn(which="side"))
    ln = lobes(its_n)
    body_core = unary_union([ln[k]["shape"] for k in ("torso", "belly", "neck_chest")])
    clumps = [it["c"] for it in its_c if it["kind"] == "clump" and it["c"].spec.slot in ("back", "thigh", "chest")]
    cu = unary_union([Polygon(r) for c in clumps for r in c.outline if len(r) > 3]).buffer(0)
    head_s = ln["head"]["shape"].buffer(4)
    bd = body_core.exterior
    n = int(bd.length // 6)
    pts = [bd.interpolate(i * 6.0) for i in range(n)]
    pts = [p for p in pts if not head_s.contains(p) and p.y < -60.0]                 # head hides part of the outline; the belly line near the ground is the pale fringe
    cov = float(np.mean([cu.buffer(5).contains(p) for p in pts]))
    ratio = float(unary_union([body_core, cu]).area / body_core.area)
    h_n = body_core.bounds[3] - body_core.bounds[1]
    uni = unary_union([body_core, cu])
    h_c = uni.bounds[3] - uni.bounds[1]
    res["coat_coverage"] = dict(outline_covered=round(cov, 3), need=0.90, silhouette_area_ratio=round(ratio, 3), silhouette_height_ratio=round(h_c / h_n, 3), bulge_band=[1.15, 1.30],
                                note="area ratio of (body + torso coat) over the naked torso/neck/belly; height ratio is the same on the bounding box",
                                passed=bool(cov >= 0.90 and 1.15 <= ratio <= 1.30))
    d = _load(); d.update(res); _save(d); _report(res)


# ----------------------------------------------------------------------------- geometry over the whole timeline
def geometry():
    res = {}
    names_by_shot, n_side, n_bust, invalid, nonsimple = {}, [], [], 0, 0
    vel_max, vel_all = 0.0, []
    prev = {}
    pal_fracs, pal_fh = [], []
    frames = list(range(0, BLD.N_FRAMES, 3))
    for f in frames:
        sh, _ = BLD.shot_of(f)
        img, items, kind, ps = BLD.cat_layer(f)
        cl = [it["c"] for it in items if it["kind"] == "clump"]
        (n_side if kind == "side" else n_bust).append(len(cl))
        names_by_shot.setdefault((sh, kind), set()).add(tuple(c.spec.name for c in cl))
        for c in cl:
            for r in c.outline:
                poly = Polygon(r)
                if not (poly.is_valid and poly.area > 10):
                    invalid += 1
                nonsimple += 0 if poly.is_simple else 1
        if f - 3 in prev and prev[f - 3][0] == sh:
            for c, c0 in zip(cl, prev[f - 3][1]):
                if len(c.outline) == len(c0.outline) and c.outline[0].shape == c0.outline[0].shape:
                    d = (c.outline[0] - np.array(c.root)) - (c0.outline[0] - np.array(c0.root))
                    m = float(np.linalg.norm(d, axis=1).max())
                    vel_all.append(m / 3.0); vel_max = max(vel_max, m / 3.0)
        prev[f] = (sh, cl); prev.pop(f - 6, None)
        if f % 9 == 0:
            rgb, m = cat_mask_from_layer(img)
            px = rgb[m][::5]
            if len(px) > 500:
                g = PAL.palette_gate(px.reshape(-1, 1, 3), tol=0.08, need=0.95, max_foreign=0.01)
                pal_fracs.append(g["fraction_in_palette"]); pal_fh.append(g["foreign_hue"])
    fixed_z = all(len(v) == 1 for v in names_by_shot.values())
    res["clumps"] = dict(max_side=int(max(n_side)), min_side=int(min(n_side)), max_bust=int(max(n_bust)), limit=64, invalid_polygons=int(invalid), non_simple=int(nonsimple),
                         fixed_z_order_per_shot=bool(fixed_z), z_order_variants={f"shot{k[0]}_{k[1]}": len(v) for k, v in names_by_shot.items()},
                         max_vertex_motion_px_per_frame=round(vel_max, 2), p99_vertex_motion_px_per_frame=round(float(np.percentile(vel_all, 99)), 2), motion_limit=14.0,
                         passed=bool(max(n_side) <= 64 and min(n_side) >= 44 and invalid == 0 and nonsimple == 0 and fixed_z and vel_max <= 14.0))
    res["palette"] = dict(min_fraction_in_poster_palette=round(float(min(pal_fracs)), 3), mean_fraction=round(float(np.mean(pal_fracs)), 3), tol_dE_oklab=0.08, need=0.95,
                          max_foreign_hue=round(float(max(pal_fh)), 4), passed=bool(min(pal_fracs) >= 0.95 and max(pal_fh) <= 0.01))
    # --- face: eye-to-nose over head length (head length includes the backward cheek ruff), like Albion's mount (recipe 0.227)
    its = CS.build(STAND, 0.0, 0.0, 1.0, coat=True, coat_fn=CT.make_coat_fn(which="side"))
    lo = lobes(its)
    muz = lo["muzzle"]["shape"].bounds
    ruff = [c for it in its if it["kind"] == "clump" for c in [it["c"]] if c.spec.slot == "cheek" and c.spec.name.startswith("cheek")]
    ruff_x0 = min(float(r[:, 0].min()) for c in ruff for r in c.outline)
    F0 = CS.Frame(STAND, 0, 0, 1.0)
    eye_c = F0.pts_head([(104.0, -4.0)])[0]
    nose_c = F0.pts_head([(205.0, 44.0)])[0]
    head_len = float(max(muz[2], nose_c[0] + 12) - ruff_x0)
    eye_nose = float(np.linalg.norm(eye_c - nose_c) / head_len)
    nose_w = 22.0 / head_len
    head = lo["head"]["shape"]
    solidity = float(head.area / head.convex_hull.area)
    rec = AR.recipe()["head"]
    res["face"] = dict(eye_to_nose_over_head_len=round(eye_nose, 3), recipe=rec["eye_to_nose_over_head_len"], within_band=bool(abs(eye_nose - rec["eye_to_nose_over_head_len"]) <= 0.08),
                       nose_width_over_head_len=round(nose_w, 3), nose_limit=0.10, head_solidity=round(solidity, 3), head_solidity_min=0.90,
                       note="eyes are larger than Albion's mount eye on purpose (owner's sketch); nose is small and dark violet",
                       passed=bool(abs(eye_nose - rec["eye_to_nose_over_head_len"]) <= 0.08 and nose_w <= 0.10 and solidity >= 0.90))
    # --- foot slip
    sc = BLD.scroll_table()
    slips = []
    for f in range(BLD.SHOT_START[1] + 1, BLD.SHOT_START[3]):
        if BLD.shot_of(f)[0] not in (2, 3) or BLD.shot_of(f - 1)[0] != BLD.shot_of(f)[0]:
            continue
        p1, p0 = BLD.side_params(f), BLD.side_params(f - 1)
        if p1["m"] < 0.98 or p0["m"] < 0.98:
            continue
        a, b = BLD.side_pose_at(p1["sh"], p1["t"]), BLD.side_pose_at(p0["sh"], p0["t"])
        for nm in ("near_front", "near_hind", "far_front", "far_hind"):
            if a.legs[nm]["paw"][1] == 0 and b.legs[nm]["paw"][1] == 0:
                x1 = 560 + p1["s"] * a.legs[nm]["paw"][0] + sc[f]
                x0 = 560 + p0["s"] * b.legs[nm]["paw"][0] + sc[f - 1]
                slips.append(abs(x1 - x0))
    res["foot_slip"] = dict(max_px_per_frame=round(float(max(slips)), 2), p95=round(float(np.percentile(slips, 95)), 2), limit=3.0, passed=bool(max(slips) <= 3.0), samples=len(slips))
    bl1 = max(R.blink_curve(t / 30.0, (1.1, 3.6, 5.2)) for t in range(150))
    res["life"] = dict(blink_peak_hero=round(float(bl1), 2), passed=bool(bl1 > 0.9))
    d = _load(); d.update(res); _save(d); _report(res)


# ----------------------------------------------------------------------------- motion
def _xcorr_lag(a, b, dt, maxlag=0.25):
    """Lag (s) at which b best matches a (positive = b lags a), and the peak correlation."""
    a = (a - a.mean()) / (a.std() + 1e-9)
    b = (b - b.mean()) / (b.std() + 1e-9)
    n = len(a)
    best = (-9, 0.0)
    for k in range(-int(maxlag / dt), int(maxlag / dt) + 1):
        if k >= 0:
            c = float(np.mean(a[: n - k] * b[k:]))
        else:
            c = float(np.mean(a[-k:] * b[: n + k]))
        if c > best[0]:
            best = (c, k * dt)
    return best[1], best[0]


def motion():
    res = {}
    tr = BLD.track(2)
    ab = tr.ab
    caps = dict(max_a=round(float(np.abs(ab[..., 0]).max()), 2), max_b=round(float(np.abs(ab[..., 1]).max()), 2))
    nm = tr.names
    reg = {}
    for j, sp in enumerate(CT.specs()):
        reg.setdefault(sp.region, []).append(float(np.sqrt((ab[:, j, 0] ** 2).mean())))
    # lag of the fur tip behind the body: vertical velocity of the body (torso bob) vs vertical velocity of the absolute tip of crest clumps (g = shot-2 trot)
    dt = 1.0 / 120.0
    ts = np.arange(0.2, BLD.SHOT_DUR[2] - 0.2, dt)
    crest = [(j, sp) for j, sp in enumerate(CT.specs()) if sp.region == "crest"]
    body_y, tip_y = [], []
    for t in ts:
        ps = BLD.side_pose_at(2, t)
        F = CS.Frame(ps, 0, 0, 1.0)
        sec = tr.at(t)
        body_y.append(F.pts_torso([(0.0, -300.0)])[0][1])
        ty = 0.0
        for j, sp in crest:
            root, hd = CT.anchor_of(sp, F, ps)
            a, b = sec["clump"][sp.name]
            ty += root[1] + sp.L * 0.8 * math.sin(math.radians(hd + a + 0.6 * b))
        tip_y.append(ty / len(crest))
    vb, vt = np.gradient(np.array(body_y), dt), np.gradient(np.array(tip_y), dt)
    lag, corr = _xcorr_lag(vb, vt, dt)
    # the tip's displacement relative to its own root (what the eye reads as 'fur moving on the body')
    rel = []
    for t in ts[::6]:
        ps = BLD.side_pose_at(2, t); F = CS.Frame(ps, 0, 0, 1.0); sec = tr.at(t)
        rel.append(np.mean([sp.L * 0.8 * (math.sin(math.radians(CT.anchor_of(sp, F, ps)[1] + sec["clump"][sp.name][0])) - math.sin(math.radians(CT.anchor_of(sp, F, ps)[1]))) for _, sp in crest]))
    rel_amp = float(np.ptp(rel))
    jb, jc = tr.jig["belly"], tr.jig["cheek"]
    res["secondary_track"] = dict(caps=caps, cap_limits=dict(a=SE.A_MAX, b=SE.B_MAX), rms_swing_deg_by_region={k: round(float(np.mean(v)), 2) for k, v in reg.items()},
                                  crest_tip_lag_ms=round(lag * 1000, 1), crest_lag_corr=round(corr, 3), crest_tip_rel_swing_px_ptp=round(rel_amp, 1),
                                  belly_jiggle_px_ptp=round(float(np.ptp(jb)), 2), cheek_jiggle_px_ptp=round(float(np.ptp(jc)), 2),
                                  note="no Albion footage could be obtained (YouTube bot check, never evaded): spring constants are standard secondary-animation values, not fitted",
                                  passed=bool(caps["max_a"] <= SE.A_MAX + 1e-6 and caps["max_b"] <= SE.B_MAX + 1e-6 and lag > 0.0 and rel_amp >= 6.0 and np.ptp(jb) >= 3.0))
    d = _load(); d.update(res); _save(d); _report(res)


def motion_video():
    """Re-measure the secondary motion FROM PIXELS with the bench winner (Farneback): render shot-2 frames twice (secondary motion on / off), take the flow difference inside the crest
    clumps and correlate it with the exact analytic displacement of those clumps. High correlation = the tracker sees the motion the code put there."""
    f0 = int(BLD.SHOT_START[1]) + 8
    frames = list(range(f0, f0 + 48))
    scale = 0.5
    box = (150, 950, 1080, 1560)                                  # x0, y0, x1, y1 crop of the cat region at full resolution

    def layer(f, on):
        BLD.SEC_ENABLED = on
        img, items, kind, ps = BLD.cat_layer(f)
        rgb, m = cat_mask_from_layer(img)
        g = np.where(m[..., None], rgb, 0.55)
        g = cv2.cvtColor((g * 255).astype(np.uint8), cv2.COLOR_RGB2GRAY)
        g = cv2.resize(g[box[1]:box[3], box[0]:box[2]], None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        crest = [c for it in items if it["kind"] == "clump" for c in [it["c"]] if c.spec.region == "crest"]
        mk = np.zeros(g.shape, np.uint8)
        for c in crest:
            for r in c.outline:
                cv2.fillPoly(mk, [((r - [box[0], box[1]]) * scale).astype(np.int32)], 255)
        cen = np.array([np.mean(c.outline[0], axis=0) for c in crest])
        return g, mk > 0, cen

    on = [layer(f, True) for f in frames]
    off = [layer(f, False) for f in frames]
    BLD.SEC_ENABLED = True
    meas, ana = [], []
    for i in range(1, len(frames)):
        fo = cv2.calcOpticalFlowFarneback(on[i - 1][0], on[i][0], None, 0.5, 4, 21, 4, 7, 1.5, 0)
        ff = cv2.calcOpticalFlowFarneback(off[i - 1][0], off[i][0], None, 0.5, 4, 21, 4, 7, 1.5, 0)
        mk = on[i][1] & off[i][1]
        if mk.sum() < 200:
            continue
        d = (fo - ff)[mk].mean(0) / scale                                       # px per frame at full resolution
        meas.append(d)
        a = (on[i][2] - on[i - 1][2]) - (off[i][2] - off[i - 1][2])
        ana.append(a.mean(0))
    meas, ana = np.array(meas), np.array(ana)
    cx = float(np.corrcoef(meas[:, 0], ana[:, 0])[0, 1]) if ana[:, 0].std() > 1e-6 else 0.0
    cy = float(np.corrcoef(meas[:, 1], ana[:, 1])[0, 1]) if ana[:, 1].std() > 1e-6 else 0.0
    res = dict(secondary_from_pixels=dict(tracker="Farneback (winner of tools/bench_flow.py, docs/showcase/ep007_flow_bench.json)", frames=len(meas),
                                          measured_rms_px_per_frame=round(float(np.sqrt((meas ** 2).mean())), 3), analytic_rms_px_per_frame=round(float(np.sqrt((ana ** 2).mean())), 3),
                                          corr_x=round(cx, 3), corr_y=round(cy, 3), need_corr=0.5, need_rms=0.15,
                                          passed=bool(max(cx, cy) >= 0.5 and np.sqrt((meas ** 2).mean()) >= 0.15)))
    d = _load(); d.update(res); _save(d); _report(res)


# ----------------------------------------------------------------------------- structure / video (as ep006)
def structure():
    f = int(BLD.SHOT_START[2] + 40)
    img, items, kind, ps = BLD.cat_layer(f)
    rgb, m = cat_mask_from_layer(img)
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
    {"body": body, "coat": coat, "geometry": geometry, "motion": motion, "motion_video": motion_video, "structure": structure, "video": video}[sys.argv[1]]()
