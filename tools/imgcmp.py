#!/usr/bin/env python3
"""Image-comparison scoreboard: how close is a render to the owner's Albion Online cat image?  (round 4: the tool the owner asked for.)

    python tools/imgcmp.py CAND.png [CAND2.png ...] [--ref refs/albion/albion_cat.jpg]
                           [--ref-crop x0,y0,x1,y1] [--cand-crop x0,y0,x1,y1]      fractions 0..1 of width/height
                           [--size 288] [--sheet out.png] [--json out.json] [--baseline] [--slow]

* The first candidate is the baseline when --baseline is given; every other candidate gets a "wins" count against it.
* Crops are fractions so the same box works at any resolution (default: centre "cover" crop to the reference aspect).
* Every metric comes from a GitHub tool:  LPIPS (richzhang/PerceptualSimilarity), DISTS-pytorch (dingkeyan93), piq (photosynthesis-team: MS-SSIM on edge maps,
  GMSD), pystiche (pmeier: Gram matrices of VGG16 features = texture/style distance), POT (PythonOT: Earth-mover distance of the colour cloud in OKLab and of the
  value histogram), open_clip (mlfoundations: CLIP cosine), imagehash (JohannesBuchner: perceptual hash), image-similarity-measures (FSIM, --slow).
  DreamSim is tried but its checkpoint lives on a GitHub release host that the proxy blocks: it is reported as n/a, never worked around.
* "L" = OKLab lightness. Lower is better for: lpips dists gmsd gram emd_color emd_L phash.  Higher is better for: clip msssim_edges (fsim).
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
sys.path.insert(0, str(ROOT))
REF_DEFAULT = ROOT / "refs" / "albion" / "albion_cat.jpg"
LOWER_BETTER = ("lpips", "dists", "gmsd", "gram", "emd_color", "emd_L", "phash")
HIGHER_BETTER = ("clip", "msssim_edges", "fsim")
_M: dict = {}          # model cache


# ----------------------------------------------------------------------------- loading / cropping
def load_rgb(path_or_arr) -> np.ndarray:
    if isinstance(path_or_arr, np.ndarray):
        im = path_or_arr
        return im.astype(np.float32) / 255.0 if im.dtype == np.uint8 else im.astype(np.float32)
    im = cv2.imread(str(path_or_arr), cv2.IMREAD_COLOR)
    if im is None:
        raise FileNotFoundError(path_or_arr)
    return cv2.cvtColor(im, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0


def parse_box(s):
    if s is None:
        return None
    b = [float(x) for x in s.split(",")]
    assert len(b) == 4 and 0 <= b[0] < b[2] <= 1 and 0 <= b[1] < b[3] <= 1, "box = x0,y0,x1,y1 as fractions"
    return b


def crop_box(im, box):
    if box is None:
        return im
    H, W = im.shape[:2]
    return im[int(box[1] * H):int(box[3] * H), int(box[0] * W):int(box[2] * W)]


def cover(im, aspect):
    """Centre-crop to the given width/height aspect."""
    H, W = im.shape[:2]
    if W / H > aspect:
        w = int(round(H * aspect)); x0 = (W - w) // 2
        return im[:, x0:x0 + w]
    h = int(round(W / aspect)); y0 = (H - h) // 2
    return im[y0:y0 + h]


def prep(im, box, S, aspect=1.0):
    im = crop_box(im, box)
    if box is None:
        im = cover(im, aspect)
    return cv2.resize(im, (S, int(round(S / aspect))), interpolation=cv2.INTER_AREA)


# ----------------------------------------------------------------------------- colour helpers (OKLab, same maths as engine/strands.py)
def oklab(rgb):
    from engine.strands import lin2oklab, srgb_to_lin
    return lin2oklab(srgb_to_lin(np.clip(rgb, 0, 1).astype(np.float32)))


def tens(rgb, signed=False):
    import torch
    t = torch.from_numpy(np.ascontiguousarray(np.clip(rgb, 0.0, 1.0).transpose(2, 0, 1))).float()[None]
    return t * 2 - 1 if signed else t


# ----------------------------------------------------------------------------- individual metrics
def m_lpips(a, b):
    import torch, lpips
    if "lpips" not in _M:
        _M["lpips"] = lpips.LPIPS(net="alex", verbose=False).eval()
    with torch.no_grad():
        return float(_M["lpips"](tens(a, True), tens(b, True)))


def m_dists(a, b):
    import torch
    from DISTS_pytorch import DISTS
    if "dists" not in _M:
        _M["dists"] = DISTS().eval()
    with torch.no_grad():
        return float(_M["dists"](tens(a), tens(b)))


def m_clip(a, b):
    import torch, open_clip
    if "clip" not in _M:
        model, _, pre = open_clip.create_model_and_transforms("ViT-B-32", pretrained="laion2b_s34b_b79k")
        _M["clip"] = (model.eval(), pre)
    model, pre = _M["clip"]
    from PIL import Image
    with torch.no_grad():
        f = [model.encode_image(pre(Image.fromarray((x * 255).astype(np.uint8)))[None]) for x in (a, b)]
        f = [x / x.norm(dim=-1, keepdim=True) for x in f]
    return float((f[0] * f[1]).sum())


def edge_map(rgb):
    g = cv2.cvtColor((rgb * 255).astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32) / 255.0
    g = cv2.GaussianBlur(g, (0, 0), 1.0)
    e = np.hypot(cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3))
    e = np.clip(e / (np.percentile(e, 99.5) + 1e-6), 0, 1)
    return np.repeat(e[..., None], 3, axis=2)


def m_piq(a, b):
    import torch, piq
    ea, eb = edge_map(a), edge_map(b)
    with torch.no_grad():
        ms = float(piq.multi_scale_ssim(tens(ea), tens(eb), data_range=1.0))
        gm = float(piq.gmsd(tens(a), tens(b), data_range=1.0))
    return ms, gm


def _pystiche():
    """pystiche 1.0.1 still reads torchvision's removed `model_urls`: give it the VGG table (no behaviour change, no network)."""
    import torchvision.models  # noqa: F401
    vgg = sys.modules["torchvision.models.vgg"]
    if not hasattr(vgg, "model_urls"):
        vgg.model_urls = {k: "x" for k in ("vgg11", "vgg13", "vgg16", "vgg19", "vgg11_bn", "vgg13_bn", "vgg16_bn", "vgg19_bn")}
    alex = sys.modules.get("torchvision.models.alexnet")
    if alex is not None and not hasattr(alex, "model_urls"):
        alex.model_urls = {"alexnet": "x"}
    import pystiche
    return pystiche


def m_gram(a, b):
    """Style / texture distance: relative Frobenius gap of pystiche Gram matrices over VGG16 relu1_2, relu2_2, relu3_3, relu4_3."""
    import torch, torchvision
    ps = _pystiche()
    if "vgg" not in _M:
        _M["vgg"] = torchvision.models.vgg16(weights=torchvision.models.VGG16_Weights.IMAGENET1K_V1).features.eval()
    vgg = _M["vgg"]
    mean = torch.tensor([0.485, 0.456, 0.406]).view(1, 3, 1, 1); std = torch.tensor([0.229, 0.224, 0.225]).view(1, 3, 1, 1)

    def feats(x):
        x = (tens(x) - mean) / std; out = []
        for i, layer in enumerate(vgg):
            x = layer(x)
            if i in (3, 8, 15, 22):
                out.append(ps.gram_matrix(x, normalize=True))
            if i >= 22:
                break
        return out
    with torch.no_grad():
        ga, gb = feats(a), feats(b)
    return float(np.mean([float(torch.linalg.norm(x - y) / (torch.linalg.norm(y) + 1e-9)) for x, y in zip(ga, gb)]))


def m_emd(a, b, n=1500, seed=0):
    import ot
    from scipy.stats import wasserstein_distance
    la, lb = oklab(a).reshape(-1, 3), oklab(b).reshape(-1, 3)
    r = np.random.default_rng(seed)
    sa = la[r.choice(len(la), min(n, len(la)), replace=False)]; sb = lb[r.choice(len(lb), min(n, len(lb)), replace=False)]
    cost = ot.dist(sa.astype(np.float64), sb.astype(np.float64), metric="euclidean")
    emd_c = float(ot.emd2(np.ones(len(sa)) / len(sa), np.ones(len(sb)) / len(sb), cost))
    return emd_c, float(wasserstein_distance(la[:, 0], lb[:, 0]))


def m_phash(a, b):
    import imagehash
    from PIL import Image
    ha, hb = (imagehash.phash(Image.fromarray((x * 255).astype(np.uint8)), hash_size=16) for x in (a, b))
    return int(ha - hb)


def m_fsim(a, b):
    import warnings
    warnings.filterwarnings("ignore")
    import image_similarity_measures.quality_metrics as q
    return float(q.fsim((a * 255).astype(np.uint8), (b * 255).astype(np.uint8)))


def m_dreamsim(a, b):
    """Tried, not forced: the fine-tuned checkpoint is a github.com release asset (blocked by the proxy -> 403). Reported as None."""
    return None


def value_table(rgb):
    L = oklab(rgb)[..., 0]
    p = np.percentile(L, [5, 25, 50, 75, 95])
    return [round(float(x), 3) for x in p]


# ----------------------------------------------------------------------------- scoreboard
def score(cand, ref, S=288, ref_box=None, cand_box=None, slow=False):
    """Return dict of metrics for one candidate image vs the reference (both arrays/paths)."""
    r = load_rgb(ref); c = load_rgb(cand)
    ra = (crop_box(r, ref_box).shape[1] / crop_box(r, ref_box).shape[0]) if ref_box else 1.0
    R = prep(r, ref_box, S, ra); C = prep(c, cand_box, S, ra)
    out = {}
    t0 = time.time()
    out["lpips"] = m_lpips(C, R)
    out["dists"] = m_dists(C, R)
    out["clip"] = m_clip(C, R)
    out["msssim_edges"], out["gmsd"] = m_piq(C, R)
    out["gram"] = m_gram(C, R)
    out["emd_color"], out["emd_L"] = m_emd(C, R)
    out["phash"] = m_phash(C, R)
    if slow:
        out["fsim"] = m_fsim(C, R)
    out["dreamsim"] = m_dreamsim(C, R)
    out["L_p5_25_50_75_95"] = value_table(C)
    out["ref_L_p5_25_50_75_95"] = value_table(R)
    out["secs"] = round(time.time() - t0, 1)
    return {k: (round(v, 4) if isinstance(v, float) else v) for k, v in out.items()}, R, C


def wins(a, b):
    """Metrics where `a` is better than `b` (dicts from score())."""
    w, tot = [], 0
    for k in LOWER_BETTER + HIGHER_BETTER:
        if k in a and k in b and a[k] is not None and b[k] is not None:
            tot += 1
            if (a[k] < b[k]) if k in LOWER_BETTER else (a[k] > b[k]):
                w.append(k)
    return w, tot


def make_sheet(R, C, path, h=640):
    """[reference | candidate | edge overlay | |dL| heat]."""
    def rs(x):
        return cv2.resize(x, (int(x.shape[1] * h / x.shape[0]), h), interpolation=cv2.INTER_AREA)
    R8, C8 = (np.clip(rs(x) * 255, 0, 255).astype(np.uint8) for x in (R, C))
    la, lb = oklab(rs(R))[..., 0], oklab(rs(C))[..., 0]
    heat = cv2.applyColorMap(np.clip(np.abs(la - lb) * 400, 0, 255).astype(np.uint8), cv2.COLORMAP_INFERNO)
    ov = np.zeros_like(R8)
    ea, eb = edge_map(rs(R))[..., 0] > 0.25, edge_map(rs(C))[..., 0] > 0.25
    ov[..., 0] = (ea * 255); ov[..., 1] = (eb * 255); ov[..., 2] = (eb * 255)                    # ref edges = red (RGB), cand edges = cyan
    ov = np.maximum(ov, 20)
    tiles = [R8, C8, ov, cv2.cvtColor(heat, cv2.COLOR_BGR2RGB)]
    for t, name in zip(tiles, ("reference", "candidate", "edges ref=red cand=cyan", "|dL| heat")):
        cv2.putText(t, name, (10, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2, cv2.LINE_AA)
    cv2.imwrite(str(path), cv2.cvtColor(np.hstack(tiles), cv2.COLOR_RGB2BGR))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cands", nargs="+")
    ap.add_argument("--ref", default=str(REF_DEFAULT))
    ap.add_argument("--ref-crop"); ap.add_argument("--cand-crop")
    ap.add_argument("--size", type=int, default=288)
    ap.add_argument("--sheet"); ap.add_argument("--json")
    ap.add_argument("--baseline", action="store_true", help="first candidate is the baseline for the wins count")
    ap.add_argument("--slow", action="store_true", help="also FSIM (image-similarity-measures)")
    a = ap.parse_args(argv)
    rb, cb = parse_box(a.ref_crop), parse_box(a.cand_crop)
    res = {}
    for i, p in enumerate(a.cands):
        s, R, C = score(p, a.ref, a.size, rb, cb, a.slow)
        res[p] = s
        if a.sheet:
            sp = Path(a.sheet) if len(a.cands) == 1 else Path(a.sheet).with_name(Path(a.sheet).stem + f"_{i}" + Path(a.sheet).suffix)
            make_sheet(R, C, sp)
    cols = [k for k in LOWER_BETTER + HIGHER_BETTER if any(k in s for s in res.values())]
    print("metric".ljust(30) + "".join(k.rjust(14) for k in cols) + "   wins-vs-baseline")
    print("direction".ljust(30) + "".join(("v" if k in LOWER_BETTER else "^").rjust(14) for k in cols))
    base = res[a.cands[0]] if a.baseline else None
    for p, s in res.items():
        line = Path(p).name[:29].ljust(30) + "".join(str(s.get(k)).rjust(14) for k in cols)
        if base is not None and s is not base:
            w, t = wins(s, base); line += f"   {len(w)}/{t} {w}"
        print(line)
        print("  L p5/25/50/75/95 cand", s["L_p5_25_50_75_95"], " ref", s["ref_L_p5_25_50_75_95"], " dreamsim:", s["dreamsim"] if s["dreamsim"] is not None else "n/a (checkpoint host blocked)")
    if a.json:
        Path(a.json).write_text(json.dumps(res, indent=1))
    return res


if __name__ == "__main__":
    main()
