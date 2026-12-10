"""Pastel band MEASURED from the owner's Albion Online cat image (`refs/albion/albion_cat.jpg`, git-ignored, never committed; only the numbers in
`engine/albion_stats.json` are).  Round 3 look = clean, pastel, hand-painted: the GTA VI poster gradient (`engine/palette_gta6.py`) stays the
*hue source*, this module pulls it into the measured Albion lightness / chroma band.

Tools in this module: colorgram.py (dominant colours of the reference), scikit-learn KMeans in OKLab (cluster check), scikit-image felzenszwalb
(facet / region density = how many "planes" the Albion cat has per area), OpenCV (Canny / blur energy), coloraide (OKLCH gamut mapping of ramp stops).

    python -m engine.palette_albion            # (re)measure refs/albion/albion_cat.jpg -> engine/albion_stats.json and print the summary
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from .strands import lin2oklab, lin_to_srgb, oklab2lin, srgb_to_lin

ROOT = Path(__file__).resolve().parents[1]
REF = ROOT / "refs" / "albion" / "albion_cat.jpg"
STATS_PATH = ROOT / "engine" / "albion_stats.json"
NORM_H = 700          # structure metrics are computed with the animal's bbox height normalised to this many pixels


# ----------------------------------------------------------------------------- helpers (OKLCH <-> linear rgb)
def lin_to_lch(rgb):
    lab = lin2oklab(np.asarray(rgb, np.float32))
    return lab[..., 0], np.hypot(lab[..., 1], lab[..., 2]), np.arctan2(lab[..., 2], lab[..., 1])


def lch_to_lin(L, C, h):
    lab = np.stack([L, C * np.cos(h), C * np.sin(h)], -1).astype(np.float32)
    return oklab2lin(lab)


def gamut_clip(L, C, h, iters=10):
    """Largest chroma <= C that keeps (L, h) inside sRGB (bisection, vectorised). Returns linear rgb."""
    L = np.asarray(L, np.float32); C = np.asarray(C, np.float32); h = np.asarray(h, np.float32)
    lo = np.zeros_like(C); hi = C.copy()
    ok = lambda c: (lch_to_lin(L, c, h) >= -1e-4).all(-1) & (lch_to_lin(L, c, h) <= 1.0001).all(-1)
    inside = ok(hi)
    for _ in range(iters):
        mid = (lo + hi) / 2
        g = ok(mid)
        lo = np.where(g, mid, lo); hi = np.where(g, hi, mid)
    c = np.where(inside, C, lo)
    return np.clip(lch_to_lin(L, c, h), 0, 1)


# ----------------------------------------------------------------------------- measurement of the reference
def animal_mask(rgb01):
    """Cat pixels of the Albion image: not grass/flower green-yellow hues, not the logo band, cleaned morphologically. Returns bool mask."""
    import cv2
    H, W, _ = rgb01.shape
    L, C, h = lin_to_lch(srgb_to_lin(rgb01))
    hd = (np.degrees(h) % 360)
    grass = (C > 0.035) & (hd > 82) & (hd < 190)
    m = ~grass
    m[int(H * 0.86):] = False                                   # logos / copyright line
    m[:int(H * 0.04)] = False
    m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_OPEN, np.ones((7, 7), np.uint8))
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))
    n, lab, stats, _ = cv2.connectedComponentsWithStats(m)
    if n > 1:
        big = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
        m = (lab == big).astype(np.uint8)
    return m.astype(bool)


def structure_metrics(rgb01, mask, norm_h=NORM_H):
    """Facet/region density, edge density and high-frequency energy of the animal region at a normalised size (comparable between our frames and the reference)."""
    import cv2
    from skimage.segmentation import felzenszwalb
    ys, xs = np.nonzero(mask)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    crop = np.ascontiguousarray(rgb01[y0:y1, x0:x1]).astype(np.float32); mk = mask[y0:y1, x0:x1].astype(np.uint8)
    s = norm_h / float(y1 - y0)
    crop = cv2.resize(crop, None, fx=s, fy=s, interpolation=cv2.INTER_AREA); mk = cv2.resize(mk, (crop.shape[1], crop.shape[0]), interpolation=cv2.INTER_NEAREST).astype(bool)
    mk = cv2.erode(mk.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)           # ignore the silhouette edge itself
    lab = lin2oklab(srgb_to_lin(crop))
    seg = felzenszwalb(lab * np.array([1.0, 2.5, 2.5], np.float32), scale=0.06, sigma=0.8, min_size=60)
    reg = np.unique(seg[mk])
    area = float(mk.sum())
    g = lab[..., 0]
    gs = cv2.GaussianBlur(g, (0, 0), 1.2)
    edges = cv2.Canny(np.clip(gs * 255, 0, 255).astype(np.uint8), 12, 30) > 0
    hf = g - cv2.GaussianBlur(g, (0, 0), 3.0)
    return dict(regions_per_100k_px=round(len(reg) / area * 1e5, 2), edge_density=round(float(edges[mk].mean()), 4), hf_std=round(float(hf[mk].std()), 4),
                norm_height_px=norm_h, mask_area_px=int(area))


def measure(path=REF, write=True):
    import cv2
    from sklearn.cluster import KMeans
    import colorgram
    img = cv2.imread(str(path))[:, :, ::-1].astype(np.float32) / 255.0
    m = animal_mask(img)
    lin = srgb_to_lin(img)
    L, C, h = lin_to_lch(lin)
    body = m & (L >= 0.42)                                       # drop the rider, red straps and deepest shadow: the animal's lit/shaded fur is what the pastel band is for
    Lm, Cm, hm = L[body], C[body], np.degrees(h[body]) % 360
    pc = lambda a, ps: {str(p): round(float(np.percentile(a, p)), 4) for p in ps}
    hist, _ = np.histogram(hm, bins=12, range=(0, 360), weights=Cm)
    rgbs = (img[body] * 255).astype(np.uint8)
    side = int(np.sqrt(min(len(rgbs), 60000)))
    cg = colorgram.extract(__import__("PIL.Image", fromlist=["Image"]).fromarray(rgbs[np.random.default_rng(1).choice(len(rgbs), side * side, replace=False)].reshape(side, side, 3)), 8)
    lab = lin2oklab(lin)[body]
    sub = lab[np.random.default_rng(0).choice(len(lab), min(40000, len(lab)), replace=False)]
    km = KMeans(6, n_init=3, random_state=0).fit(sub)
    cnt = np.bincount(km.labels_, minlength=6) / len(sub)
    order = np.argsort(-cnt)
    clusters = []
    for i in order:
        rgb = np.clip(lin_to_srgb(oklab2lin(km.cluster_centers_[i].astype(np.float32))), 0, 1)
        clusters.append(dict(hex="#%02X%02X%02X" % tuple(int(round(v * 255)) for v in rgb), share=round(float(cnt[i]), 3), L=round(float(km.cluster_centers_[i][0]), 3),
                             C=round(float(np.hypot(*km.cluster_centers_[i][1:])), 3)))
    st = dict(source="Albion Online cat mount reference supplied by the owner (not committed)", mask_fraction=round(float(m.mean()), 3), body_fraction=round(float(body.mean()), 3), L=pc(Lm, (5, 10, 25, 50, 75, 90, 95)),
              C=pc(Cm, (5, 10, 25, 50, 75, 90, 95)), hue_deg_chroma_weighted_hist12=[round(float(v / hist.sum()), 3) for v in hist],
              colorgram=[dict(hex="#%02X%02X%02X" % tuple(c.rgb), share=round(c.proportion, 3)) for c in cg], kmeans_oklab=clusters,
              structure=structure_metrics(img, m))
    if write:
        STATS_PATH.write_text(json.dumps(st, indent=1))
    return st


_STATS = None


def stats():
    global _STATS
    if _STATS is None:
        _STATS = json.loads(STATS_PATH.read_text())
    return _STATS


# ----------------------------------------------------------------------------- round 4: measurement WITH the darks (v1 above excluded L<0.42 and was wrong)
STATS_V2_PATH = ROOT / "engine" / "albion_stats_v2.json"
# hand-traced polygons (pixels of the 1080x1096 reference) over the rider, his pouch and the two leather straps: they are not cat fur
RIDER_POLYS = [
    [(436, 168), (520, 170), (560, 215), (610, 250), (640, 300), (655, 390), (700, 430), (742, 470), (738, 505), (690, 508), (640, 470), (600, 455), (560, 500), (470, 520), (440, 490), (448, 430), (470, 380), (438, 300), (452, 230)],
    [(312, 505), (318, 455), (338, 405), (380, 372), (470, 360), (570, 362), (600, 380), (590, 410), (520, 400), (430, 420), (380, 440), (345, 500)],
    [(488, 545), (520, 478), (600, 458), (612, 500), (570, 560), (560, 640), (520, 700), (490, 690), (500, 600)],
]


def cat_mask(rgb01):
    """Animal minus the rider/pouch/straps (hand polygons, only valid for the owner's 1080x1096 image)."""
    import cv2
    m = animal_mask(rgb01)
    rm = np.zeros(m.shape, np.uint8)
    for p in RIDER_POLYS:
        cv2.fillPoly(rm, [np.array(p, np.int32)], 1)
    return m & (rm == 0)


def measure_v2(path=REF, write=True):
    """Full value/chroma distribution of the cat (darks included), 3-colour-family clusters, structure metrics. Thresholds of the round-4 gates come from here."""
    import cv2
    from sklearn.cluster import KMeans
    img = cv2.imread(str(path))[:, :, ::-1].astype(np.float32) / 255.0
    m_all = animal_mask(img); m = cat_mask(img)
    lin = srgb_to_lin(img)
    lab_all = lin2oklab(lin)
    L, C = lab_all[..., 0], np.hypot(lab_all[..., 1], lab_all[..., 2])
    h = np.degrees(np.arctan2(lab_all[..., 2], lab_all[..., 1])) % 360
    pc = lambda a, ps: {str(p): round(float(np.percentile(a, p)), 4) for p in ps}
    ps = (1, 5, 10, 25, 50, 75, 90, 95, 99)
    sub = lab_all[m][np.random.default_rng(0).choice(int(m.sum()), 40000, replace=False)]
    km = KMeans(8, n_init=3, random_state=0).fit(sub)
    cnt = np.bincount(km.labels_, minlength=8) / len(sub)
    clusters = []
    for i in np.argsort(-cnt):
        rgb = np.clip(lin_to_srgb(oklab2lin(km.cluster_centers_[i].astype(np.float32))), 0, 1)
        c = km.cluster_centers_[i]
        clusters.append(dict(hex="#%02X%02X%02X" % tuple(int(round(v * 255)) for v in rgb), share=round(float(cnt[i]), 3), L=round(float(c[0]), 3), C=round(float(np.hypot(c[1], c[2])), 3),
                             hue=round(float(np.degrees(np.arctan2(c[2], c[1])) % 360), 1)))
    dark = m & (L < 0.30)
    st = dict(version=2, source="Albion Online cat mount reference supplied by the owner (not committed); animal = not-green, minus hand-traced rider/straps; DARKS INCLUDED",
              cat_fraction=round(float(m.mean()), 3), animal_incl_rider_fraction=round(float(m_all.mean()), 3),
              L=pc(L[m], ps), C=pc(C[m], ps), L_incl_rider=pc(L[m_all], ps), dark_share_L_lt_030=round(float(dark.sum() / m.sum()), 3),
              dark_hue_median=round(float(np.median(h[dark])), 1) if dark.any() else None, dark_chroma_median=round(float(np.median(C[dark])), 4) if dark.any() else None,
              kmeans_oklab=clusters, structure=structure_metrics(img, m))
    if write:
        STATS_V2_PATH.write_text(json.dumps(st, indent=1))
    return st


_STATS2 = None


def stats_v2():
    global _STATS2
    if _STATS2 is None:
        _STATS2 = json.loads(STATS_V2_PATH.read_text())
    return _STATS2


# ----------------------------------------------------------------------------- pastelisation of the poster ramp
def pastel_params():
    """Affine OKLCH map (L' = a + b*L, C' = k*C) that sends the poster path into the measured Albion band (lightness p10..p90, chroma median)."""
    from . import palette_gta6 as PAL
    t = np.linspace(0, 1, 32, dtype=np.float32)
    Lp, Cp, _ = lin_to_lch(np.concatenate([PAL.air(t), PAL.deep(t)]))
    s = stats()
    L10, L90, Cmed = s["L"]["25"] + 0.04, s["L"]["95"], s["C"]["50"]          # albedo band: lighting darkens it afterwards, so it sits in the upper part of the measured range
    b = (L90 - L10) / max(float(np.percentile(Lp, 95) - np.percentile(Lp, 5)), 1e-3)
    b = float(np.clip(b, 0.5, 1.2))
    a = float(L10 - b * np.percentile(Lp, 5))
    k = float(np.clip(Cmed * 1.25 / max(float(np.median(Cp)), 1e-3), 0.25, 0.85))
    return a, b, k


def pastelize(lin, amount=1.0, params=None, c_gain=1.0, l_shift=0.0):
    """Linear rgb (..., 3) -> pastel linear rgb. amount 0 = unchanged, 1 = full pastel mapping; gamut-clipped by reducing chroma only (hue stays)."""
    a, b, k = params or pastel_params()
    L, C, h = lin_to_lch(lin)
    L2 = (a + b * L) * amount + L * (1 - amount) + l_shift
    C2 = (C * k * c_gain) * amount + C * (1 - amount)
    return gamut_clip(np.clip(L2, 0.02, 0.99), C2, h).astype(np.float32)


def pastel_ramp_check(n=8):
    """Pastel poster stops mapped with coloraide (CSS gamut mapping) - used by the smoke test to cross-check `pastelize`."""
    from coloraide import Color
    from . import palette_gta6 as PAL
    a, b, k = pastel_params()
    out = []
    for hx in [c for _, c in PAL.AIR][::max(1, len(PAL.AIR) // n)]:
        c = Color(hx).convert("oklch")
        c["lightness"] = a + b * c["lightness"]; c["chroma"] = c["chroma"] * k
        out.append(c.fit("srgb").convert("srgb").to_string(hex=True))
    return out


if __name__ == "__main__":
    import sys
    if "--v2" in sys.argv:
        print(json.dumps(measure_v2(), indent=1)); sys.exit(0)
    s = measure()
    print(json.dumps({k: s[k] for k in ("mask_fraction", "L", "C", "structure")}, indent=1))
    print("kmeans:", [(c["hex"], c["share"]) for c in s["kmeans_oklab"]])
    print("colorgram:", [(c["hex"], c["share"]) for c in s["colorgram"]])
    print("pastel params a,b,k =", pastel_params(), "| ramp:", pastel_ramp_check())
