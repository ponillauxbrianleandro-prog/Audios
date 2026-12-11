"""The Albion *recipe*: how the reference builds its cat, measured as numbers (analysis only; nothing of the image is reused).

Round 5 owner feedback: Albion makes one BIG fur clump (mechon) first, then adds shadow colours; the face stays a normal cat's; the fur is
simple and clean. This module turns the owner's Albion image (git-ignored `refs/albion/albion_cat.jpg`) into target numbers for the 2D cat:

* flat-plane statistics of the cat (felzenszwalb regions on a lightly smoothed Lab image, rider/straps excluded): how many big planes, how big
  (median area / cat area), how many vertices each plane polygon has (jagged teeth), the value steps between neighbouring planes
  (base -> added shadow -> light edge, in OKLab L), crease angles between consecutive polygon edges;
* head proportions from hand-placed landmarks of the profile head (the head is the one place where a measuring error is visible at once):
  muzzle length, nose size, eye size, ear height, all as fractions of the head length.

    python -m engine.albion_recipe            # writes engine/albion_recipe.json + cache/albion_recipe_regions.png (debug overlay)
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
REF = ROOT / "refs" / "albion" / "albion_cat.jpg"
OUT = ROOT / "engine" / "albion_recipe.json"

# Landmarks of the profile head in the owner's 1080x1096 image (x, y in pixels), placed by hand on the zoomed crop (cache/r5_head.png).
HEAD_LM = dict(
    nose_tip=(925.0, 763.0), eye_centre=(878.0, 729.0), eye_front=(889.0, 733.0), eye_back=(861.0, 726.0),
    ear_tip=(871.0, 525.0), ear_base_front=(838.0, 640.0), ear_base_back=(757.0, 628.0),
    cheek_ruff_tip=(672.0, 728.0), chin=(850.0, 830.0), forehead=(884.0, 672.0), brow=(868.0, 705.0),
)


def head_proportions():
    d = lambda a, b: float(np.hypot(HEAD_LM[a][0] - HEAD_LM[b][0], HEAD_LM[a][1] - HEAD_LM[b][1]))
    L = d("cheek_ruff_tip", "nose_tip")                                   # head length including the cheek ruff
    skull = d("ear_base_back", "nose_tip")                                # skull + muzzle, without the backward ruff
    return dict(
        head_length_px=round(L, 1),
        eye_to_nose_over_head_len=round(d("eye_centre", "nose_tip") / L, 3),
        eye_width_over_head_len=round(d("eye_front", "eye_back") / L, 3),
        ear_height_over_head_len=round(d("ear_tip", "ear_base_front") / L, 3),
        ear_height_over_skull=round(d("ear_tip", "ear_base_front") / skull, 3),
        head_height_over_head_len=round(abs(HEAD_LM["chin"][1] - HEAD_LM["ear_tip"][1]) / L, 3),
        muzzle_drop_over_head_len=round((HEAD_LM["chin"][1] - HEAD_LM["eye_centre"][1]) / L, 3),
        note="small muzzle: eye-to-nose is about 0.23 of the head length (head length includes the backward cheek ruff); ears are tall (about 0.47 of the head length); the nose is a small notch, never a lump; hand-placed landmarks, +-3 %",
    )


def plane_stats(rgb01=None, mask=None, write_overlay=True):
    import cv2
    from skimage.color import rgb2lab
    from skimage.segmentation import felzenszwalb, find_boundaries
    from . import palette_albion as PA
    from .strands import lin2oklab, srgb_to_lin
    if rgb01 is None:
        rgb01 = cv2.imread(str(REF))[:, :, ::-1].astype(np.float32) / 255.0
    if mask is None:
        mask = PA.cat_mask(rgb01)
    sm = cv2.bilateralFilter((rgb01 * 255).astype(np.uint8), 9, 30, 7).astype(np.float32) / 255.0
    lab = rgb2lab(sm)
    seg = felzenszwalb(lab, scale=2400, sigma=1.5, min_size=400)
    seg = np.where(mask, seg, -1)
    ids = [i for i in np.unique(seg) if i >= 0]
    cat_area = float(mask.sum())
    ok = lin2oklab(srgb_to_lin(rgb01))
    regs = []
    for i in ids:
        m = seg == i
        a = float(m.sum())
        if a < 0.005 * cat_area:
            continue
        cs, _ = cv2.findContours(m.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        c = max(cs, key=cv2.contourArea)
        per = cv2.arcLength(c, True)
        ap = cv2.approxPolyDP(c, 0.02 * per, True)[:, 0, :]
        ang = []
        n = len(ap)
        for k in range(n):
            p0, p1, p2 = ap[k - 1].astype(float), ap[k].astype(float), ap[(k + 1) % n].astype(float)
            v1, v2 = p0 - p1, p2 - p1
            cosv = np.dot(v1, v2) / (np.linalg.norm(v1) * np.linalg.norm(v2) + 1e-9)
            ang.append(float(np.degrees(np.arccos(np.clip(cosv, -1, 1)))))
        regs.append(dict(id=int(i), area_frac=a / cat_area, verts=int(n), L=float(ok[..., 0][m].mean()), ang=ang, mask=m))
    big = [r for r in regs if r["area_frac"] >= 0.012]
    # value step between touching planes (OKLab L of the means)
    ks = np.ones((3, 3), np.uint8)
    steps = []
    for r in big:
        d = cv2.dilate(r["mask"].astype(np.uint8), ks, iterations=2).astype(bool) & ~r["mask"]
        for s in big:
            if s["id"] <= r["id"]:
                continue
            if (d & s["mask"]).sum() > 25:
                steps.append(abs(r["L"] - s["L"]))
    allang = np.concatenate([r["ang"] for r in big]) if big else np.zeros(1)
    out = dict(
        cat_area_px=int(cat_area), planes_total=len(regs), planes_big=len(big),
        big_plane_area_frac_median=round(float(np.median([r["area_frac"] for r in big])), 4),
        big_plane_area_frac_p10_p90=[round(float(np.percentile([r["area_frac"] for r in big], 10)), 4), round(float(np.percentile([r["area_frac"] for r in big], 90)), 4)],
        plane_vertices_median=float(np.median([r["verts"] for r in big])), plane_vertices_p10_p90=[float(np.percentile([r["verts"] for r in big], 10)), float(np.percentile([r["verts"] for r in big], 90))],
        step_L_median=round(float(np.median(steps)), 4) if steps else None, step_L_p25_p75=[round(float(np.percentile(steps, 25)), 4), round(float(np.percentile(steps, 75)), 4)] if steps else None,
        crease_angle_deg_p10_p50_p90=[round(float(np.percentile(allang, q)), 1) for q in (10, 50, 90)],
        note="planes = felzenszwalb regions of the bilateral-smoothed Lab cat (rider excluded); area_frac relative to the cat; L is OKLab lightness",
    )
    if write_overlay:
        ov = (rgb01 * 255).astype(np.uint8).copy()
        for r in big:
            b = find_boundaries(r["mask"], mode="inner")
            ov[b] = (255, 255, 255)
        ov[~mask] = (ov[~mask] * 0.35).astype(np.uint8)
        (ROOT / "cache").mkdir(exist_ok=True)
        cv2.imwrite(str(ROOT / "cache" / "albion_recipe_regions.png"), ov[:, :, ::-1])
    return out


def build(write=True):
    rec = dict(planes=plane_stats(), head=head_proportions(),
               clump_rules=dict(
                   max_clumps_in_video=48,
                   planes_per_clump="2-3 flat planes: base, shadow added on the underside, light on the upper edge",
                   teeth_per_clump="5-7 jagged teeth on the lower border, pointed tip",
                   layering="2 rows stacked, later row in front; fixed z-order, no crossing"))
    if write:
        OUT.write_text(json.dumps(rec, indent=1))
    return rec


_R = None


def recipe():
    global _R
    if _R is None:
        _R = json.loads(OUT.read_text()) if OUT.exists() else build()
    return _R


if __name__ == "__main__":
    r = build()
    print(json.dumps(r, indent=1)[:2500])
