#!/usr/bin/env python
"""ep005 numeric delivery gates (round 4: real Albion look). Usage: python gates.py [frames_dir] [final.mp4]  -> prints a table and writes gates.json

Inherited from ep003 (timeline + frame gates): gaze/blinks, foot slip, frame-diff spikes only at cuts, true-depth parallax, silhouette vs the owner's drawing.
New in round 3, thresholds MEASURED on the owner's Albion image (engine/albion_stats_v2.json = reference measured WITH darks, engine/palette_albion.py):
  pastel   - cat lightness/chroma percentiles inside the Albion band; environment hue stays on the poster ramp
  facets   - big planes: regions per 100k px of the cat <= 1.25x Albion; <= 70 tufts (Cat.n_tufts)
  clean    - no noise: environment high-frequency energy well below ep003's, static grain only
  style    - CLIP similarity to the Albion image higher than ep003's
  script   - OCR of the final MP4 never shows the words 'codigo'/'dibujado'/'pelo por pelo'
"""
from __future__ import annotations

import json
import os
import re
import sys
import unicodedata
from pathlib import Path

os.environ.setdefault("NUMBA_NUM_THREADS", "2")
os.environ.setdefault("OMP_NUM_THREADS", "2")
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(HERE))
import cv2
import numpy as np

import build
from engine import compare, palette_albion as PA, palette_gta6 as PAL
from engine.mesh import cat as CT, motion as M

FPS = 30
NF = int(M.SHOT_START[-1])                       # 672
CUTS = [int(c) for c in M.SHOT_START[1:-1]]      # 150, 252, 492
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
        fa = M.fwd(a["psi"])
        for k in ("LF", "RF", "LH", "RH"):
            if a["pose"]["lifts"][k] > 0.3 or b["pose"]["lifts"][k] > 0.3: continue            # only feet in stance in both frames
            wa = a["pos"] @ fa + a["pose"]["feet"][k][0]; wb = b["pos"] @ fa + b["pose"]["feet"][k][0]
            worst = max(worst, abs(wb - wa)); n += 1
    res["foot_slip"] = dict(max_cm_per_frame=round(worst, 3), stance_samples=n, passed=bool(worst < 0.6))


def _frame(d, f):
    return cv2.imread(str(d / f"f{f:05d}.png"))[:, :, ::-1].astype(np.float32) / 255


def cuts(d):
    prev, diffs = None, []
    for f in range(NF):
        im = cv2.imread(str(d / f"f{f:05d}.png"), cv2.IMREAD_REDUCED_GRAYSCALE_4).astype(np.float32)
        diffs.append(0.0 if prev is None else float(np.abs(im - prev).mean())); prev = im
    diffs = np.array(diffs); med = np.median(diffs)
    spikes = [int(i) for i in np.nonzero(diffs > max(6 * med, 4.0))[0]]
    bad = [i for i in spikes if min(abs(i - c) for c in CUTS) > 5]
    res["frame_diff"] = dict(median=round(float(med), 3), spikes=spikes, spikes_outside_cuts=bad, cuts=CUTS, passed=bool(len(bad) == 0))


def _cat_lc(img, cm):
    m = cv2.erode((cm > 0.5).astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    lin = np.where(img[m] <= 0.04045, img[m] / 12.92, ((img[m] + 0.055) / 1.055) ** 2.4)
    L, C, h = PA.lin_to_lch(lin.astype(np.float32))
    return L, C


SAMPLE = (40, 100, 200, 300, 400, 560, 640)        # frames sampled for the image gates (outside the cut windows)


def pastel_facets_clean():
    """One pass over SAMPLE frames (no text, painted picture + cat mask re-rendered at q=0.5): pastel band, facet density, environment high-frequency energy."""
    ref = PA.stats_v2()
    pc = ("5", "10", "25", "50", "75", "90", "95")
    Ls, Cs, regs, hfs, envs, burn = [], [], [], [], [], []
    foreign = []
    for f in SAMPLE:
        img, cm = build.frame_image(f, 0.5, no_text=True)
        if (cm > 0.5).sum() < 1500:
            continue
        L, C = _cat_lc(img, cm)
        Ls.append([float(np.percentile(L, int(p))) for p in pc]); Cs.append([float(np.percentile(C, int(p))) for p in pc])
        sm = PA.structure_metrics(img, cm > 0.5)
        regs.append(sm["regions_per_100k_px"]); hfs.append(sm["hf_std"])
        g = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY); env = cm < 0.01
        hf = g - cv2.GaussianBlur(g, (0, 0), 2.0)
        envs.append(float(hf[env].std()))
        from engine.strands import lin2oklab, srgb_to_lin
        Le = lin2oklab(srgb_to_lin(img.astype(np.float32)))[..., 0]; burn.append(float((Le[env] > 0.85).mean()))
        r = PAL.palette_gate(img, tol=0.12, need=0.0, max_foreign=1.0)
        foreign.append(float(r["foreign_hue"]))
    Ls, Cs = np.array(Ls), np.array(Cs)
    Lm, Cm = Ls.mean(0), Cs.mean(0)
    refL = np.array([ref["L"][p] for p in pc]); refC = np.array([ref["C"][p] for p in pc])
    ok_L = bool(all(abs(Lm[i] - refL[i]) <= 0.07 for i in (0, 2, 3, 4, 6)))
    ok_C = bool(abs(Cm[3] - refC[3]) <= 0.3 * refC[3] and Cm[5] <= refC[5] * 1.35)
    res["pastel"] = dict(frames=len(Ls), cat_L_pct=[round(x, 3) for x in Lm], albion_L_pct=[round(float(x), 3) for x in refL], cat_C_pct=[round(x, 3) for x in Cm],
                         albion_C_pct=[round(float(x), 3) for x in refC], mean_foreign_hue=round(float(np.mean(foreign)), 4), passed=bool(ok_L and ok_C and np.mean(foreign) <= 0.02))
    rs = float(np.mean(regs)); lim = 1.25 * ref["structure"]["regions_per_100k_px"]
    ntuft = int(build._CAT.n_tufts()) if build._CAT is not None else -1
    res["facets"] = dict(regions_per_100k_px_mean=round(rs, 1), regions_limit=round(lim, 1), albion_regions=ref["structure"]["regions_per_100k_px"], hf_std_mean=round(float(np.mean(hfs)), 4),
                         albion_hf_std=ref["structure"]["hf_std"], tufts=ntuft, tufts_limit=70, hf_ok=bool(0.65 * ref["structure"]["hf_std"] <= float(np.mean(hfs)) <= 1.4 * ref["structure"]["hf_std"]), passed=bool(rs <= lim and 0 < ntuft <= 70 and 0.65 * ref["structure"]["hf_std"] <= float(np.mean(hfs)) <= 1.4 * ref["structure"]["hf_std"]))
    res["env_burn"] = dict(frac_env_L_gt_085=[round(x, 4) for x in burn], limit=0.05, passed=bool(max(burn) <= 0.05))
    res["clean_env_hf"] = dict(env_hf_std_mean=round(float(np.mean(envs)), 5), per_frame=[round(x, 5) for x in envs])


def ep003_baseline():
    """High-frequency energy of the environment in ep003's final.mp4 (same relative frames) and CLIP reference for the style gate."""
    cap = cv2.VideoCapture(str(ROOT / "episodios/ep003-gato-albion/final.mp4"))
    hf, ims = [], []
    for f in SAMPLE:
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(f * 750 / NF)); ok, fr = cap.read()
        if not ok: continue
        rgb = fr[:, :, ::-1]; ims.append(rgb)
        g = cv2.cvtColor(rgb.astype(np.float32) / 255, cv2.COLOR_RGB2GRAY); hf.append(float((g - cv2.GaussianBlur(g, (0, 0), 2.0)).std()))
    return float(np.mean(hf)), ims


def clean(d):
    base_hf, _ = ep003_baseline()
    # ep004 frames from the rendered PNGs (full q) at full size, environment = everything but the lower-centre where the cat stands is not separable here, so compare the whole frame
    hf4 = []
    for f in SAMPLE:
        g = cv2.cvtColor(_frame(d, f), cv2.COLOR_RGB2GRAY); hf4.append(float((g - cv2.GaussianBlur(g, (0, 0), 2.0)).std()))
    # temporal shimmer: mean |f(t+1)-f(t)| on the sky strip (top 12 %), static in image space apart from the camera drift -> must be tiny
    sh = []
    for f in (20, 80, 320, 400, 520, 600):
        a = cv2.cvtColor(_frame(d, f), cv2.COLOR_RGB2GRAY)[:230]; b = cv2.cvtColor(_frame(d, f + 1), cv2.COLOR_RGB2GRAY)[:230]
        sh.append(float(np.abs(a - b).mean()))
    res["clean"] = dict(ep003_hf_std=round(base_hf, 5), ep004_hf_std=round(float(np.mean(hf4)), 5), ratio=round(float(np.mean(hf4)) / base_hf, 3), sky_shimmer_mean_abs_diff=round(float(np.mean(sh)), 5),
                        passed=bool(np.mean(hf4) <= 0.85 * base_hf and np.mean(sh) <= 0.012))


def parallax():
    """Exact 3D flow (see ep003): back-project the non-cat pixels with the depth buffer of frame f, project with the camera of f+3, compare near vs far motion."""
    out = []
    tl = build.timeline()
    for f in (70, 190, 260, 380, 470, 600):
        a, dep, base, st, cm, aux = build.render_layers(f, 0.3)
        c2 = tl[f + 3]["cam"]
        cam2 = build.R.Cam(c2["pos"], c2["target"], base.w, base.h, fov=c2["fov"], roll=c2["roll"])
        ys, xs = np.mgrid[0:base.h, 0:base.w].astype(np.float64)
        dx = (xs - base.cx) / base.fpx; dy = -(ys - base.cy) / base.fpx
        z = np.where(dep < 1e5, dep, np.nan)
        P = base.pos[None, None] + z[..., None] * (base.f[None, None] + dx[..., None] * base.r[None, None] + dy[..., None] * base.u[None, None])
        ok = np.isfinite(z) & (cm < 0.01)
        pr = cam2.project(P[ok]); zz = z[ok]
        cam_rot = build.R.Cam(base.pos, base.pos + cam2.f, base.w, base.h, fov=c2["fov"], roll=c2["roll"]); pr_rot = cam_rot.project(P[ok])
        mag = np.hypot(pr[:, 0] - xs[ok], pr[:, 1] - ys[ok]); res_mag = np.hypot(pr[:, 0] - pr_rot[:, 0], pr[:, 1] - pr_rot[:, 1])
        near = zz < np.percentile(zz, 25); far = zz > np.percentile(zz, 75)
        out.append((round(float(np.median(mag[near]) / max(np.median(mag[far]), 1e-3)), 1), round(float(np.median(res_mag[near]) / max(np.median(res_mag[far]), 1e-3)), 1),
                    round(float(np.percentile(zz, 95) / np.percentile(zz, 5)), 0)))
    raw, par, rng = [o[0] for o in out], [o[1] for o in out], [o[2] for o in out]
    res["parallax"] = dict(raw_flow_ratio_near_far=raw, translation_parallax_ratio=par, depth_range_p95_over_p5=rng, median_translation_ratio=float(np.median(par)),
                           passed=bool(np.median(par) >= 5.0 and np.median(rng) >= 15), note="frames 70,190,260,380,470,600; exact reprojection with the true depth buffer")


OWNER_OUTLINE = [(170, 120), (205, 150), (245, 170), (290, 180), (340, 160), (385, 150), (430, 148), (470, 130), (520, 75), (570, 35), (600, 80), (640, 125), (655, 190),
                 (690, 235), (711, 245), (711, 579), (120, 579), (130, 520), (150, 440), (150, 330), (160, 260), (150, 190)]


def silhouette():
    """Hero silhouette vs the owner's drawing (hand-traced outline polygon; automatic segmentation of the drawing failed in round 2)."""
    rm = np.zeros((580, 712), np.uint8); cv2.fillPoly(rm, [np.array(OWNER_OUTLINE, np.int32)], 1); rm = rm.astype(bool)
    best = None
    for f in list(range(10, 150, 10)) + list(range(500, 672, 10)):
        im, dep, base, st, cm, aux = build.render_layers(f, 0.4)
        m = cm > 0.5
        for flip in (False, True):
            mm = m[:, ::-1] if flip else m
            if mm.sum() < 500: continue
            r = compare.silhouette_metrics(compare.clean_mask(mm), rm)
            if best is None or r["iou"] > best[0]["iou"]: best = (r, f, flip)
    res["silhouette_vs_owner_drawing"] = dict(best_frame=best[1], flipped=best[2], **best[0], passed=bool(best[0]["iou"] >= 0.72), note="hand-traced outline; restyle gate 0.72")


def style(d):
    """Round 4: tools/imgcmp.py scoreboard (LPIPS, DISTS, CLIP, MS-SSIM edges, GMSD, Gram, EMD colour/value, phash) of ep005 vs ep004 frames at the SAME indices, both against the owner's Albion image."""
    sys.path.insert(0, str(ROOT / "tools"))
    import imgcmp
    cap = cv2.VideoCapture(str(ROOT / "episodios/ep004-gato-albion-limpio/final.mp4"))
    ref = ROOT / "refs/albion/albion_cat.jpg"
    A, B = [], []
    for f in SAMPLE:
        cap.set(cv2.CAP_PROP_POS_FRAMES, f); ok, fr = cap.read()
        if not ok: continue
        old = cv2.cvtColor(fr, cv2.COLOR_BGR2RGB); new = (_frame(d, f) * 255).astype(np.uint8)
        sa, _, _ = imgcmp.score(old, ref, 224); sb, _, _ = imgcmp.score(new, ref, 224)
        A.append(sa); B.append(sb)
    keys = [k for k in imgcmp.LOWER_BETTER + imgcmp.HIGHER_BETTER if k in A[0] and A[0][k] is not None]
    ma = {k: float(np.mean([x[k] for x in A])) for k in keys}; mb = {k: float(np.mean([x[k] for x in B])) for k in keys}
    w, tot = imgcmp.wins(mb, ma)
    res["imgcmp_vs_ep004"] = dict(frames=len(A), ep004={k: round(v, 4) for k, v in ma.items()}, ep005={k: round(v, 4) for k, v in mb.items()}, wins=w, total=tot, passed=bool(len(w) >= 6 and mb["clip"] > ma["clip"]),
                                  note="both vs the owner's Albion image, centre-cover crop; ep005 must win >= 6 metrics and CLIP")


def script(mp4):
    sys.path.insert(0, str(ROOT / "tools"))
    import video_watch as VW
    seen = []
    tmp = HERE.parents[1] / "cache" / "ep005" / "ocr"
    tmp.mkdir(parents=True, exist_ok=True)
    cap = cv2.VideoCapture(str(mp4)); n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    for f in range(0, n, 12):                                              # every 0.4 s
        cap.set(cv2.CAP_PROP_POS_FRAMES, f); ok, fr = cap.read()
        if not ok: continue
        p = tmp / f"o{f:05d}.png"; cv2.imwrite(str(p), fr)
        for txt, c in VW.ocr_lines(p):
            if c > 0.5: seen.append((f, txt))
    norm = lambda t: unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()
    bad = [(f, t) for f, t in seen if re.search(r"codigo|dibujad|pelo por pelo", norm(t)) and "descripcion" not in norm(t)]
    words = sorted({t for _, t in seen})
    res["script"] = dict(frames_ocr=n // 12, forbidden_hits=bad, lines_seen=words[:40], passed=bool(len(bad) == 0 and len(words) >= 4))


if __name__ == "__main__":
    d = Path(sys.argv[1]) if len(sys.argv) > 1 else build.CACHE / "frames" / "q1.0"
    mp4 = Path(sys.argv[2]) if len(sys.argv) > 2 else HERE / "final.mp4"
    for name, fn in (("gaze", gaze), ("slip", slip), ("cuts", lambda: cuts(d)), ("pastel", pastel_facets_clean), ("clean", lambda: clean(d)), ("parallax", parallax),
                     ("silhouette", silhouette), ("imgcmp", lambda: style(d)), ("script", lambda: script(mp4))):
        try:
            fn()
        except Exception as e:                                           # a failing gate must be visible, not silent
            res[name] = dict(error=repr(e)[:300], passed=False)
        print(name, "done", flush=True)
    for k, v in res.items():
        print(k, json.dumps(v, default=str)[:700], flush=True)
    (HERE / "gates.json").write_text(json.dumps(res, indent=1, default=str))
    fails = [k for k, v in res.items() if v.get("passed") is False]
    print("ALL PASS" if not fails else f"SOME GATES FAIL: {fails}")
