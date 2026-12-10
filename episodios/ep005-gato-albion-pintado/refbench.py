"""Reference-pose bench (round 4): render OUR cat in the pose/camera of the owner's Albion image and score it with tools/imgcmp.py.

  python refbench.py render [az el dist] [--q 1.0] [--style albion|albion2] [--out cache/ep005/rb.png]
Cat mask = materials FUR/SKIN/EYE/WHISKER/PAD (never `tid >= ncity`). Both images are composited over the same neutral violet ground before scoring.
"""
import os, sys, time, json, argparse
os.environ.setdefault("NUMBA_NUM_THREADS", "4")
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "tools"))
import numpy as np, cv2
from engine import palette_gta6 as PAL
from engine.mesh import cat as CT, cat2 as C2, geom as G, motion as M, paint as PT, raster as R

CACHE = ROOT / "cache" / "ep005"

def ref_pose():
    """Galloping, front paws reaching: the owner's image shows the cat in mid stride."""
    return CT.gait_pose(0.03, "gallop", amp=1.0)

def render(cat, pose, P, az=40.0, el=48.0, dist=190.0, w=1080, h=1080, fov=34.0, style="albion", yaw=0.0, key=(-0.55, 0.60, 0.65), ss=1.5, ground=True, soup=None):
    S_, meta = cat.soup(pose, P, world=(np.array([0.0, 0.0, 0.0]), yaw, 1.0), vel=(60.0, 0, 0), t=0.3, wind=0.2)
    tgt = np.array([-2.0, 20.0, 0.0])
    a, e = np.radians(az), np.radians(el)
    pos = tgt + dist * np.array([np.cos(e) * np.cos(a), np.sin(e), np.cos(e) * np.sin(a)])
    base = R.Cam(pos, tgt, w, h, fov=fov)
    cam = base.scaled(ss)
    scene = S_
    if ground:
        gcol = PAL.air(0.78) * 0.9
        g = G.quad(np.array([-400, 0, -400]), np.array([-400, 0, 400]), np.array([400, 0, 400]), np.array([400, 0, -400]), col=gcol, mat=PT.DEFAULT, gid=1)
        scene = R.concat(g, S_)
    mcam = R.Cam(pos, tgt, 540, 540, fov=fov)
    light = PT.Light.for_cam(mcam, key=key, haze_k=0.0, haze_h=0.0015, fog_ref=250.0, style=style)
    lc0 = R.LightCam(light.key, tgt, 110, 1536); sd0 = R.shadow_depth(S_, lc0)
    lc1 = R.LightCam(light.key, tgt, 300, 1536); sd1 = R.shadow_depth(scene, lc1)
    vb = R.rasterize(scene, cam)
    rgb, a = PT.shade(vb, cam, light, [(lc0, sd0), (lc1, sd1)], ao_radius=8.0, ao_strength=1.0)
    is_cat = np.isin(vb.soup["mat"], [PT.FUR, PT.SKIN, PT.EYE, PT.WHISKER, PT.PAD])
    vis = vb.tid >= 0
    cp = np.zeros(vb.tid.shape, np.float32); cp[vis] = is_cat[vb.tid[vis]]
    pm = PT.box_downsample(rgb * a[..., None], w, h); al = PT.box_downsample(a, w, h); cm = PT.box_downsample(cp, w, h)
    return pm, al, cm, meta

def to8(lin):
    return PT.to_srgb8(lin)

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("az", type=float, nargs="?", default=40.0); ap.add_argument("el", type=float, nargs="?", default=48.0); ap.add_argument("dist", type=float, nargs="?", default=190.0)
    ap.add_argument("--q", type=float, default=1.0); ap.add_argument("--style", default="albion"); ap.add_argument("--out", default=str(CACHE / "rb.png")); ap.add_argument("--yaw", type=float, default=0.0)
    ap.add_argument("--cat", default="cat2")
    a = ap.parse_args()
    CACHE.mkdir(parents=True, exist_ok=True)
    cat = C2.Cat2() if a.cat == "cat2" else CT.Cat(preset="albion")
    P = dict(head=(0.0, -0.08, 0.0), look=(1, 0, 0), blink=0.0, mouth=0.0, ear=(0.0, 0.0))
    t0 = time.time()
    pm, al, cm, meta = render(cat, ref_pose(), P, a.az, a.el, a.dist, int(1080 * a.q), int(1080 * a.q), style=a.style, yaw=a.yaw)
    print("render", f"{time.time()-t0:.1f}s")
    cv2.imwrite(a.out, cv2.cvtColor(to8(pm), cv2.COLOR_RGB2BGR))
    print("->", a.out)
