#!/usr/bin/env python
"""Proof stills for docs/pipeline_map.md: one frame, every round-3 tool's contribution isolated (own renders only).
python proof.py [frame=340] -> docs/showcase/ep004_proof_stages.png, ep004_proof_head.png"""
import sys
from pathlib import Path
import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(HERE))
import build as B
from engine import paintlayer as PL
from engine.mesh import chunky as CK, paint as PT

f = int(sys.argv[1]) if len(sys.argv) > 1 else 340
q = 1.0
img, dep, base, st, cm, aux = B.render_layers(f, q)
srgb = PT.to_srgb8(B.post(img, dep, base, st, q)).astype(np.float32) / 255.0
cam = aux["cam"]; sc, sk = B.seeds(aux)
k = np.ones((int(10 * q) | 1,) * 2, np.uint8); k2 = np.ones((int(4 * q) | 1,) * 2, np.uint8); cb = (cm > 0.5).astype(np.uint8)
env_ok = (cv2.dilate(cb, k) == 0).astype(np.float32); cat_ok = (cv2.erode(cb, k) > 0).astype(np.float32)
env_clip = 1.0 - cv2.GaussianBlur(cv2.dilate(cb, k2).astype(np.float32), (0, 0), 1.0 * q + 0.3); cat_clip = cv2.GaussianBlur(cv2.erode(cb, k2).astype(np.float32), (0, 0), 1.0 * q + 0.3)
S = {"1 depth-proxy render (mesh = invisible guide)": srgb}
fl = PL.flatten(srgb, cm, q); S["2 pykuwahara: painted planes"] = fl
o = PL.anchored_strokes(fl, cam, dep, sc, aux["city_P"], q, world_radius=24.0, k_max=7000, blend=0.30, mask=env_ok, clip=env_clip, seed=1)
o = PL.anchored_strokes(o, cam, dep, sk, aux["cat_P"], q, world_radius=2.6, k_max=2600, blend=0.20, mask=cat_ok, clip=cat_clip, rmin=2.5, rmax=10.0, seed=2); S["3 libmypaint: surface-anchored strokes"] = o
o, shade = PL.shade_shapes(o, cm, q); S["4 PyMaxflow: graph-cut shadow shapes"] = o
vis = np.repeat((shade * 255).astype(np.uint8)[..., None], 3, 2).astype(np.float32) / 255; S["4b the cut itself (shade mask)"] = vis
o = PL.rim(o, cam, aux["cat_vis_P"], q, floor_pos=st["pos"], floor_psi=st["psi"]); S["5 skia-pathops: one silhouette -> rim + contact shadow"] = o
o = PL.grade_cat(o, cv2.GaussianBlur((cm > 0.5).astype(np.float32), (0, 0), 0.7 * q + 0.2)); S["6 colorgram/Albion stats: lightness grade"] = o
ys, xs = np.nonzero(cm > 0.5)
x0 = max(0, int(np.percentile(xs, 1)) - 30); x1 = min(srgb.shape[1], int(np.percentile(xs, 99)) + 30); y0 = max(0, ys.min() - 30); y1 = min(srgb.shape[0], ys.max() + 30)
tiles = []
for name, v in S.items():
    t = np.ascontiguousarray((np.clip(v[y0:y1, x0:x1], 0, 1) * 255).astype(np.uint8)); t = cv2.resize(t, (420, int(420 * t.shape[0] / t.shape[1])), interpolation=cv2.INTER_AREA)
    t = np.ascontiguousarray(t); cv2.rectangle(t, (0, 0), (420, 22), (0, 0, 0), -1); cv2.putText(t, name, (4, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (255, 255, 255), 1, cv2.LINE_AA); tiles.append(t)
h = max(t.shape[0] for t in tiles); tiles = [np.pad(t, ((0, h - t.shape[0]), (0, 0), (0, 0))) for t in tiles]
rows = [np.hstack(tiles[i:i + 4] + [np.zeros_like(tiles[0])] * (4 - len(tiles[i:i + 4]))) for i in range(0, len(tiles), 4)]
out = ROOT / "docs" / "showcase"; out.mkdir(parents=True, exist_ok=True)
cv2.imwrite(str(out / "ep004_proof_stages.png"), cv2.cvtColor((np.vstack(rows) * 1).astype(np.uint8), cv2.COLOR_RGB2BGR))
# head: manifold3d union -> decimation A/B (wireframe), from the cached chunky head
V, F = CK.build_head(1.18)
im = np.full((520, 520, 3), 245, np.uint8)
for tri in F:
    p = V[tri][:, [2, 1]] * 17 + np.array([260, 300]); p[:, 1] = 520 - p[:, 1]
    cv2.polylines(im, [p.astype(np.int32)], True, (110, 70, 140), 1, cv2.LINE_AA)
cv2.putText(im, f"chunky head: {len(F)} faces (manifold3d union -> Taubin -> decimation A/B)", (8, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 0, 0), 1, cv2.LINE_AA)
cv2.imwrite(str(out / "ep004_proof_head.png"), im)
print("written", out / "ep004_proof_stages.png", out / "ep004_proof_head.png")
