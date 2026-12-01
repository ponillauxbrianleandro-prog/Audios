"""
compositor/match_refs.py -- Ingeniería inversa cuantitativa: mide saturación, valor, negros, rango tonal, temperatura luz/sombra y
paleta k-means en las referencias y en un render; informa si el render cae en el rango de las refs 3D de GTA IV.
Uso:  python compositor/match_refs.py render.png [--montage out.png]
"""
import sys, os, glob, numpy as np, cv2
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REFS3D = ['3d_1', '3d_2', '3d_3', '3d_4', '3d_5', '3d_6']

def metrics(img_bgr):
    im = cv2.resize(img_bgr, (320, int(320 * img_bgr.shape[0] / img_bgr.shape[1])))
    hsv = cv2.cvtColor(im, cv2.COLOR_BGR2HSV).astype(np.float32); g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).astype(np.float32)
    b, gg, r = [im[..., i].astype(np.float32) for i in range(3)]
    sh = g <= np.percentile(g, 25); hl = g >= np.percentile(g, 80)
    return dict(sat=float(hsv[..., 1].mean() / 255), val=float(hsv[..., 2].mean() / 255), dark=float((g < 25).mean()),
                p2=float(np.percentile(g, 2)), p98=float(np.percentile(g, 98)),
                warm_sh=float((r[sh] - b[sh]).mean()) if sh.any() else 0.0, warm_hl=float((r[hl] - b[hl]).mean()) if hl.any() else 0.0)

def palette(img_bgr, k=6):
    im = cv2.resize(img_bgr, (200, int(200 * img_bgr.shape[0] / img_bgr.shape[1])))
    Z = cv2.cvtColor(im, cv2.COLOR_BGR2LAB).reshape(-1, 3).astype(np.float32)
    _, lab, c = cv2.kmeans(Z, k, None, (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0), 3, cv2.KMEANS_PP_CENTERS)
    cnt = np.bincount(lab.ravel(), minlength=k); cols = cv2.cvtColor(c.astype(np.uint8).reshape(1, -1, 3), cv2.COLOR_LAB2RGB)[0]
    o = np.argsort(-cnt)
    return ['#%02x%02x%02x' % tuple(cols[i]) for i in o]

def target():
    ms = []
    for n in REFS3D:
        p = glob.glob(os.path.join(HERE, 'refs', n + '.*'))[0]
        ms.append(metrics(cv2.imread(p)))
    keys = ms[0].keys()
    return {k: (min(m[k] for m in ms), float(np.mean([m[k] for m in ms])), max(m[k] for m in ms)) for k in keys}

def report(path):
    t = target(); m = metrics(cv2.imread(path)); ok = True
    print(f"{'métrica':8s} {'render':>8s}   rango refs 3D (min / media / max)")
    for k, (lo, mean, hi) in t.items():
        tol = 0.15 * (hi - lo + 1e-6)
        good = (lo - tol) <= m[k] <= (hi + tol)
        ok &= good
        print(f"{k:8s} {m[k]:8.3f}   {lo:7.3f} / {mean:7.3f} / {hi:7.3f}  {'OK' if good else '<-- FUERA'}")
    print('PALETA render:', ' '.join(palette(cv2.imread(path))))
    print('RESULTADO:', 'dentro del rango GTA IV' if ok else 'FUERA de rango')
    return ok

if __name__ == '__main__':
    p = sys.argv[1]
    report(p)
    if '--montage' in sys.argv:
        out = sys.argv[sys.argv.index('--montage') + 1]
        im = cv2.imread(p); W = 640
        tiles = [cv2.resize(im, (W, int(W * im.shape[0] / im.shape[1])))]
        for n in ['3d_1', '3d_2', '3d_5', '3d_6']:
            r = cv2.imread(glob.glob(os.path.join(HERE, 'refs', n + '.*'))[0]); tiles.append(cv2.resize(r, (W, int(W * r.shape[0] / r.shape[1]))))
        h = max(t.shape[0] for t in tiles); tiles = [cv2.copyMakeBorder(t, 0, h - t.shape[0], 0, 0, cv2.BORDER_CONSTANT) for t in tiles]
        row1 = np.hstack(tiles[:3]); row2 = np.hstack(tiles[3:] + [np.zeros_like(tiles[0])])
        cv2.imwrite(out, np.vstack([row1, row2]))
