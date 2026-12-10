"""Silhouette-first comparison, stage gates, flatness detector and contact sheets.

The painter's rule of the channel: block in with simple volumes that already have the right silhouette, then add detail in stages;
after every stage compare against the reference silhouette and discard what does not bring us closer.

  from engine.compare import normalize_mask, silhouette_metrics, StageLedger, flatness, side_by_side, overlay
  ledger = StageLedger("cache/niko/ledger.json", ref_mask)
  ledger.record("S1_massing", our_mask, image)       # computes metrics, applies the gate, appends to ledger.json
Metrics are computed after both silhouettes are normalised (cropped to their bounding box, scaled to the same height, aligned on the
bbox centre), so the gate judges *shape and proportion*, not where/how big the thing was drawn.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

# minimum silhouette IoU per stage (stage prefix -> threshold). "restyle" runs (owner's own drawings, deliberate deviations) use RESTYLE.
GATES = {"S1": 0.80, "S2": 0.90, "S3": 0.93, "S4": 0.93, "S5": 0.93, "S6": 0.93}
RESTYLE = {"S1": 0.72, "S2": 0.80, "S3": 0.85, "S4": 0.85, "S5": 0.85, "S6": 0.85}
MAX_DROP = 0.01        # a stage may not lose more than 1 IoU point against the previous one


# ----------------------------------------------------------------------------- masks
def extract_mask(img_rgb: np.ndarray, method: str = "auto", rect=None) -> np.ndarray:
    """Foreground mask of a reference image (analysis only). auto: rembg (U²-Net) -> GrabCut -> border-colour distance."""
    h, w = img_rgb.shape[:2]
    if method in ("auto", "rembg"):
        try:
            from rembg import new_session, remove
            m = remove(img_rgb, session=new_session("u2net"), only_mask=True)
            m = np.asarray(m)
            if m.ndim == 3:
                m = m[..., 0]
            return m > 127
        except Exception as e:  # noqa: BLE001
            if method == "rembg":
                raise
            print("rembg unavailable, falling back to GrabCut:", repr(e)[:120])
    if method in ("auto", "grabcut"):
        rect = rect or (int(w * 0.04), int(h * 0.04), int(w * 0.92), int(h * 0.92))
        mask = np.zeros((h, w), np.uint8)
        bgd, fgd = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
        small = cv2.resize(img_rgb, (w // 2, h // 2)) if max(h, w) > 900 else img_rgb
        sc = small.shape[1] / w
        r2 = tuple(int(v * sc) for v in rect)
        m2 = np.zeros(small.shape[:2], np.uint8)
        cv2.grabCut(cv2.cvtColor(small, cv2.COLOR_RGB2BGR), m2, r2, bgd, fgd, 6, cv2.GC_INIT_WITH_RECT)
        fg = ((m2 == cv2.GC_FGD) | (m2 == cv2.GC_PR_FGD)).astype(np.uint8)
        return cv2.resize(fg, (w, h), interpolation=cv2.INTER_NEAREST).astype(bool)
    # border colour distance
    border = np.concatenate([img_rgb[0], img_rgb[-1], img_rgb[:, 0], img_rgb[:, -1]]).astype(np.float32)
    bg = np.median(border, axis=0)
    d = np.linalg.norm(img_rgb.astype(np.float32) - bg, axis=-1)
    return d > 28


def clean_mask(m: np.ndarray, keep_largest: bool = True) -> np.ndarray:
    m = m.astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    if keep_largest:
        n, lab, st, _ = cv2.connectedComponentsWithStats(m)
        if n > 2:
            keep = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
            m = (lab == keep).astype(np.uint8)
    return m.astype(bool)


def normalize_mask(m: np.ndarray, size: int = 512, pad: float = 0.06) -> tuple[np.ndarray, dict]:
    """Crop to bbox, scale the longer side to `size`, centre in a square canvas. Returns (mask bool, info)."""
    ys, xs = np.where(m)
    if len(ys) == 0:
        return np.zeros((size, size), bool), dict(bbox=None)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    crop = m[y0:y1, x0:x1].astype(np.uint8)
    s = size * (1 - 2 * pad) / max(crop.shape)
    nh, nw = max(1, int(round(crop.shape[0] * s))), max(1, int(round(crop.shape[1] * s)))
    crop = cv2.resize(crop, (nw, nh), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR)
    out = np.zeros((size, size), np.uint8)
    oy, ox = (size - nh) // 2, (size - nw) // 2
    out[oy:oy + nh, ox:ox + nw] = crop > 0.5 * crop.max()
    return out.astype(bool), dict(bbox=(int(x0), int(y0), int(x1), int(y1)), aspect=float((x1 - x0) / (y1 - y0)), scale=float(s))


# ----------------------------------------------------------------------------- metrics
def _contour(m: np.ndarray, n: int = 256) -> np.ndarray:
    cs, _ = cv2.findContours(m.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not cs:
        return np.zeros((n, 2), np.float32)
    c = max(cs, key=cv2.contourArea)[:, 0, :].astype(np.float32)
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]
    t = np.linspace(0, d[-1], n, endpoint=False)
    return np.stack([np.interp(t, d, c[:, 0]), np.interp(t, d, c[:, 1])], 1)


def _curvature(c: np.ndarray, k: int = 4) -> np.ndarray:
    a = np.roll(c, k, 0) - c
    b = np.roll(c, -k, 0) - c
    cross = a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]
    dot = (a * b).sum(1)
    ang = np.arctan2(cross, dot)
    return np.unwrap(ang) if False else ang


def silhouette_metrics(ours: np.ndarray, ref: np.ndarray, size: int = 512) -> dict:
    a, ia = normalize_mask(ours, size)
    b, ib = normalize_mask(ref, size)
    inter = np.logical_and(a, b).sum()
    uni = np.logical_or(a, b).sum()
    iou = float(inter / max(uni, 1))
    dice = float(2 * inter / max(a.sum() + b.sum(), 1))
    da = cv2.distanceTransform((~a).astype(np.uint8), cv2.DIST_L2, 5)
    db = cv2.distanceTransform((~b).astype(np.uint8), cv2.DIST_L2, 5)
    ca, cb = _contour(a), _contour(b)
    pa = np.clip(ca.round().astype(int), 0, size - 1)
    pb = np.clip(cb.round().astype(int), 0, size - 1)
    d_ab = db[pa[:, 1], pa[:, 0]]       # our contour to the reference silhouette
    d_ba = da[pb[:, 1], pb[:, 0]]
    chamfer = float((d_ab.mean() + d_ba.mean()) / 2 / size)
    hd95 = float(max(np.percentile(d_ab, 95), np.percentile(d_ba, 95)) / size)
    ka, kb = _curvature(ca), _curvature(cb)
    best = -1.0
    for sft in range(0, len(ka), 4):
        r = np.corrcoef(np.roll(ka, sft), kb)[0, 1]
        best = max(best, r if np.isfinite(r) else -1)
    # width profile by height bands (proportions: where the mass is)
    def prof(m):
        ys, xs = np.where(m)
        y0, y1 = ys.min(), ys.max() + 1
        bands = np.linspace(y0, y1, 33).astype(int)
        return np.array([m[bands[i]:bands[i + 1]].any(0).sum() if bands[i + 1] > bands[i] else 0 for i in range(32)], np.float32) / size
    pr = np.corrcoef(prof(a), prof(b))[0, 1]
    mom = lambda m: cv2.moments(m.astype(np.uint8), True)
    ma, mb = mom(a), mom(b)
    cen = lambda mm: np.array([mm["m10"] / mm["m00"], mm["m01"] / mm["m00"]]) / size
    return dict(iou=round(iou, 4), dice=round(dice, 4), chamfer=round(chamfer, 4), hausdorff95=round(hd95, 4),
                curvature_corr=round(float(best), 3), width_profile_corr=round(float(pr), 3),
                centroid_err=round(float(np.linalg.norm(cen(ma) - cen(mb))), 4), area_ratio=round(float(a.sum() / max(b.sum(), 1)), 3),
                aspect_ours=round(ia["aspect"], 3), aspect_ref=round(ib["aspect"], 3))


# ----------------------------------------------------------------------------- stage gate
class StageLedger:
    """Appends one record per stage to a JSON file and applies the silhouette gate."""

    def __init__(self, path: str | Path, ref_mask: np.ndarray, restyle: bool = False):
        self.path = Path(path)
        self.ref = ref_mask
        self.gates = RESTYLE if restyle else GATES
        self.items = json.loads(self.path.read_text()) if self.path.exists() else []

    def record(self, stage: str, mask: np.ndarray, img: np.ndarray | None = None, note: str = "", detail_energy: float | None = None) -> dict:
        m = silhouette_metrics(mask, self.ref)
        if img is not None and detail_energy is None:
            g = cv2.cvtColor((np.clip(img[..., :3], 0, 1) * 255).astype(np.uint8) if img.dtype != np.uint8 else img[..., :3], cv2.COLOR_RGB2GRAY).astype(np.float32)
            lap = cv2.Laplacian(g, cv2.CV_32F)
            detail_energy = float(np.abs(lap)[mask].mean()) if mask.any() else 0.0
        rec = dict(stage=stage, note=note, metrics=m, detail_energy=None if detail_energy is None else round(detail_energy, 3), ok=True, issues=[])
        thr = self.gates.get(stage[:2], 0.0)
        if m["iou"] < thr:
            rec["ok"] = False
            rec["issues"].append(f"IoU {m['iou']:.3f} < gate {thr:.2f}")
        prev = self.items[-1] if self.items else None
        if prev and stage[:2] != "S1":
            if m["iou"] < prev["metrics"]["iou"] - MAX_DROP:
                rec["ok"] = False
                rec["issues"].append(f"IoU dropped {prev['metrics']['iou']:.3f} -> {m['iou']:.3f} (> {MAX_DROP})")
            if rec["detail_energy"] is not None and prev.get("detail_energy") is not None and rec["detail_energy"] < prev["detail_energy"] * 0.9 and stage[:2] in ("S4", "S5"):
                rec["issues"].append("detail energy went down: this stage did not add detail")
        self.items.append(rec)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.items, indent=1))
        return rec


# ----------------------------------------------------------------------------- flatness
def flatness(img: np.ndarray, mask: np.ndarray, field=None, win: int = 21) -> dict:
    """Detects 'flat' renders: large regions with almost constant colour and no relief.
    img float RGB 0..1 or uint8. Fails if > 22 % of the subject is flat, or the shading range is tiny."""
    x = img[..., :3].astype(np.float32)
    if x.max() > 1.5:
        x /= 255.0
    L = 0.2126 * x[..., 0] + 0.7152 * x[..., 1] + 0.0722 * x[..., 2]
    mu = cv2.blur(L, (win, win))
    sd = np.sqrt(np.maximum(cv2.blur(L * L, (win, win)) - mu * mu, 0))
    er = cv2.erode(mask.astype(np.uint8), np.ones((win, win), np.uint8)).astype(bool)   # ignore silhouette-edge windows
    if not er.any():
        er = mask
    flat_frac = float((sd[er] < 0.012).mean())
    rng = float(np.percentile(L[mask], 95) - np.percentile(L[mask], 5))
    # hue/chroma variety inside the subject (gradient fur / skin colour shifts): std of a* b* like channels
    lab = cv2.cvtColor((x * 255).astype(np.uint8), cv2.COLOR_RGB2LAB).astype(np.float32)
    chroma_sd = float(np.sqrt(lab[mask][:, 1].var() + lab[mask][:, 2].var()))
    out = dict(flat_fraction=round(flat_frac, 3), luma_range_p5_p95=round(rng, 3), chroma_sd=round(chroma_sd, 2))
    if field is not None:
        n = field.normals()
        out["normal_var"] = round(float(n[mask][:, :2].var(0).sum()), 4)
    out["pass"] = bool(flat_frac <= 0.22 and rng >= 0.38 and (out.get("normal_var", 1) >= 0.01))
    return out


# ----------------------------------------------------------------------------- sheets
def _fit(img: np.ndarray, h: int) -> np.ndarray:
    s = h / img.shape[0]
    return cv2.resize(img, (max(1, int(img.shape[1] * s)), h), interpolation=cv2.INTER_AREA)


def side_by_side(images: list[np.ndarray], labels: list[str], out: str | Path, h: int = 720):
    """Row of images (uint8 RGB) with labels. This is what the analyst reads to judge likeness."""
    tiles = []
    for im, lab in zip(images, labels):
        if im.dtype != np.uint8:
            im = (np.clip(im, 0, 1) * 255).astype(np.uint8)
        if im.ndim == 2:
            im = np.dstack([im] * 3)
        t = _fit(im[..., :3], h).copy()
        cv2.rectangle(t, (0, 0), (min(t.shape[1], 14 + 9 * len(lab)), 24), (0, 0, 0), -1)
        cv2.putText(t, lab, (6, 17), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
        tiles.append(t)
    sheet = np.hstack(tiles)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out), cv2.cvtColor(sheet, cv2.COLOR_RGB2BGR))
    return str(out)


def overlay(ours: np.ndarray, ref: np.ndarray, out: str | Path, size: int = 720):
    """Normalised silhouettes: reference red, ours cyan, overlap white."""
    a, _ = normalize_mask(ours, size)
    b, _ = normalize_mask(ref, size)
    img = np.zeros((size, size, 3), np.uint8)
    img[b] = (230, 60, 60)
    img[a] = (60, 220, 230)
    img[a & b] = (245, 245, 245)
    cv2.imwrite(str(out), cv2.cvtColor(img, cv2.COLOR_RGB2BGR))
    return str(out)
