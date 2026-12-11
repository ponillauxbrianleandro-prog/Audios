#!/usr/bin/env python3
"""Round 6 bench: which motion-analysis tool do we trust to measure how fur / tail / body move in a video?  Decision by numbers, not taste.

Same clip, same window for every candidate. Metric = forward-backward consistency (px) of the flow / tracks on moving pixels (lower = more trustworthy),
plus seconds per frame pair. Candidates: OpenCV Farneback, OpenCV DIS, torchvision RAFT-small, torchvision RAFT-large, CoTracker3 (facebookresearch/co-tracker).

  python tools/bench_flow.py CLIP.mp4 --start 262 --n 12 --crop 0,1000,1080,1700 --out docs/showcase/ep007_flow_bench.json

The winner is the one with the lowest p90 forward-backward error among those under the time limit; the rest are recorded as discarded.
Third-party footage is only read from a local file; nothing is committed except the numbers.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent


def read_frames(path, start, n, crop, scale):
    cap = cv2.VideoCapture(str(path))
    cap.set(cv2.CAP_PROP_POS_FRAMES, start)
    fr = []
    for _ in range(n):
        ok, f = cap.read()
        if not ok:
            break
        if crop:
            x0, y0, x1, y1 = crop
            f = f[y0:y1, x0:x1]
        f = cv2.resize(f, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        fr.append(f)
    return fr


def warp_err(f01, f10, mask_thr=0.5):
    """forward-backward error of dense flows on pixels that actually move"""
    h, w = f01.shape[:2]
    gx, gy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    mx, my = gx + f01[..., 0], gy + f01[..., 1]
    b = cv2.remap(f10, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    err = np.linalg.norm(f01 + b, axis=-1)
    mov = np.linalg.norm(f01, axis=-1) > mask_thr
    inside = (mx > 0) & (mx < w - 1) & (my > 0) & (my < h - 1)
    sel = mov & inside
    return err[sel] if sel.sum() > 50 else err[inside]


def run_cv(frames, kind):
    gs = [cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) for f in frames]
    if kind == "farneback":
        fl = lambda a, b: cv2.calcOpticalFlowFarneback(a, b, None, 0.5, 4, 21, 3, 7, 1.5, 0)
    else:
        dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
        fl = lambda a, b: dis.calc(a, b, None)
    errs, t0 = [], time.time()
    for a, b in zip(gs[:-1], gs[1:]):
        errs.append(warp_err(fl(a, b), fl(b, a)))
    return np.concatenate(errs), (time.time() - t0) / (len(gs) - 1)


def run_raft(frames, large):
    import torch
    from torchvision.models import optical_flow as OF
    w = OF.Raft_Large_Weights.DEFAULT if large else OF.Raft_Small_Weights.DEFAULT
    m = (OF.raft_large if large else OF.raft_small)(weights=w).eval()
    tf = w.transforms()
    def to_t(f):
        t = torch.from_numpy(cv2.cvtColor(f, cv2.COLOR_BGR2RGB)).permute(2, 0, 1)[None].float() / 255.0
        h, wd = t.shape[2] // 8 * 8, t.shape[3] // 8 * 8
        return t[:, :, :h, :wd]
    errs, t0 = [], time.time()
    with torch.no_grad():
        for a, b in zip(frames[:-1], frames[1:]):
            ta, tb = tf(to_t(a), to_t(b))
            f01 = m(ta, tb)[-1][0].permute(1, 2, 0).numpy()
            f10 = m(tb, ta)[-1][0].permute(1, 2, 0).numpy()
            errs.append(warp_err(f01, f10))
    return np.concatenate(errs), (time.time() - t0) / (len(frames) - 1)


def run_cotracker(frames, grid=20):
    import torch
    from cotracker.predictor import CoTrackerPredictor
    ck = ROOT / "cache" / "r6_tools" / "ckpt" / "scaled_offline.pth"
    cot = CoTrackerPredictor(checkpoint=str(ck), v2=False, offline=True, window_len=60).eval()
    vid = torch.from_numpy(np.stack([cv2.cvtColor(f, cv2.COLOR_BGR2RGB) for f in frames])).permute(0, 3, 1, 2)[None].float()
    t0 = time.time()
    with torch.no_grad():
        tr, vis = cot(vid, grid_size=grid)
        trb, visb = cot(vid.flip(1), grid_size=grid, backward_tracking=False)
    # forward tracks started at frame 0; compare with tracks started at the last frame run backward: the grid differs, so use the dedicated check:
    # re-track from the *end positions* backward (queries at last frame) and measure the return error at frame 0
    T = vid.shape[1]
    q = torch.cat([torch.full((tr.shape[2], 1), float(T - 1)), tr[0, -1]], 1)[None]
    with torch.no_grad():
        tr2, _ = cot(vid, queries=q, backward_tracking=True)
    back0 = tr2[0, 0]
    start = tr[0, 0]
    err = (back0 - start).norm(dim=-1).numpy()
    moved = (tr[0, -1] - tr[0, 0]).norm(dim=-1).numpy() > 2.0
    return (err[moved] if moved.sum() > 20 else err), (time.time() - t0) / (T - 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("clip")
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--crop", default=None, help="x0,y0,x1,y1")
    ap.add_argument("--scale", type=float, default=0.5)
    ap.add_argument("--out", default=None)
    ap.add_argument("--time-limit", type=float, default=20.0, help="seconds per frame pair above which a method is not usable here")
    ap.add_argument("--skip", default="", help="comma list of methods to skip")
    a = ap.parse_args()
    crop = [int(v) for v in a.crop.split(",")] if a.crop else None
    fr = read_frames(a.clip, a.start, a.n, crop, a.scale)
    print(f"{len(fr)} frames {fr[0].shape[1]}x{fr[0].shape[0]}")
    res = {}
    skip = set(a.skip.split(","))
    jobs = [("farneback", lambda: run_cv(fr, "farneback")), ("dis", lambda: run_cv(fr, "dis")), ("raft_small", lambda: run_raft(fr, False)), ("raft_large", lambda: run_raft(fr, True)),
            ("cotracker3", lambda: run_cotracker(fr))]
    for name, fn in jobs:
        if name in skip:
            continue
        try:
            e, sec = fn()
            res[name] = dict(fb_err_median_px=round(float(np.median(e)), 3), fb_err_p90_px=round(float(np.percentile(e, 90)), 3), sec_per_pair=round(float(sec), 2), samples=int(len(e)))
        except Exception as ex:
            res[name] = dict(error=str(ex)[:200])
        print(name, res[name], flush=True)
    ok = {k: v for k, v in res.items() if "fb_err_p90_px" in v and v["sec_per_pair"] <= a.time_limit}
    win = min(ok, key=lambda k: ok[k]["fb_err_p90_px"]) if ok else None
    out = dict(clip=Path(a.clip).name, window=dict(start=a.start, n=len(fr), crop=crop, scale=a.scale), results=res, rule="lowest p90 forward-backward error among methods <= time limit",
               time_limit_s=a.time_limit, winner=win, discarded=[k for k in res if k != win])
    print("winner:", win)
    if a.out:
        p = Path(a.out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
