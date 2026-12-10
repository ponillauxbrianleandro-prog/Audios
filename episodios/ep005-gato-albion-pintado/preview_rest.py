"""Dev preview of the cat v4 rest mesh: python preview_rest.py [target_faces] [step]  -> cache/cat2/preview_*.png"""
import os, sys, time
os.environ.setdefault("NUMBA_NUM_THREADS", "4")
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
import numpy as np, cv2
from engine.mesh import cat as C, sdfcat as S, raster as R

class _S: fat = 1.20
def rest_geo():
    pose = C.gait_pose(0.0, "idle"); P = dict(head=(0, 0, 0), look=(1, 0, 0), blink=0, mouth=0, ear=(0, 0))
    return C.Cat._geometry(_S(), pose, P)

def decimate(V, F, n):
    import pymeshlab as ml
    ms = ml.MeshSet(); ms.add_mesh(ml.Mesh(V, F))
    ms.meshing_decimation_quadric_edge_collapse(targetfacenum=int(n), qualitythr=0.5, preserveboundary=True, preservenormal=True, optimalplacement=True, planarquadric=True)
    m = ms.current_mesh(); return m.vertex_matrix(), m.face_matrix().astype(np.int32)

def view(V, F, name, az, el, dist=150, tgt=(-4, 24, 0), w=720, h=720, smooth_n=True):
    import igl
    N = igl.per_vertex_normals(V, F)
    P = V[F].astype(np.float32); Nn = N[F].astype(np.float32)
    fn = R.face_normals(P)
    col = np.tile(np.array([0.6, 0.55, 0.6], np.float32), (len(F), 3, 1))
    S_ = R.make_soup(P, col, Nn)
    a, e = np.radians(az), np.radians(el)
    pos = np.array(tgt) + dist * np.array([np.cos(e) * np.cos(a), np.sin(e), np.cos(e) * np.sin(a)])
    cam = R.Cam(pos, np.array(tgt), w, h, fov=34.0)
    vb = R.rasterize(S_, cam)
    tid = vb.tid; ok = tid >= 0
    Nf = R.face_normals(vb.soup["P"])
    img = np.zeros((h, w, 3), np.float32) + 0.16
    nf = Nf[tid[ok]]; vdir = cam.pos - (vb.soup["P"][tid[ok]].mean(1)); vdir /= np.linalg.norm(vdir, axis=1, keepdims=True)
    nf = np.where(((nf * vdir).sum(1) < 0)[:, None], -nf, nf)
    L = np.array([-0.5, 0.7, 0.55]); L /= np.linalg.norm(L)
    ndl = np.clip(nf @ L, 0, 1)
    img[ok] = (0.18 + 0.82 * ndl)[:, None] * np.array([1.0, 0.82, 0.78]) + 0.06
    return (np.clip(img, 0, 1) * 255).astype(np.uint8)

if __name__ == "__main__":
    n_tgt = int(sys.argv[1]) if len(sys.argv) > 1 else 2500
    step = float(sys.argv[2]) if len(sys.argv) > 2 else 0.6
    geo = rest_geo(); G = S.body_groups(geo)
    t0 = time.time()
    fld, org = S.eval_grid(lambda p: S.union(G, p, 2.0), (-68, 0, -20), (30, 50, 20), step)
    print("field", fld.shape, f"{time.time()-t0:.1f}s")
    V, F = S.mesh_from_field(fld, org, step)
    print("mc", len(V), len(F), f"{time.time()-t0:.1f}s")
    V2, F2 = decimate(V, F, n_tgt); print("dec", len(V2), len(F2), f"{time.time()-t0:.1f}s")
    tiles = [view(V2, F2, "a", az, el) for az, el in ((60, 28), (90, 8), (150, 30), (0, 20))]
    cv2.imwrite(str(ROOT / "cache/cat2/preview_body.png"), cv2.cvtColor(np.hstack(tiles), cv2.COLOR_RGB2BGR))
    np.savez(ROOT / "cache/cat2/body_dev.npz", V=V2, F=F2)
