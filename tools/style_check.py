#!/usr/bin/env python3
"""Style gate del canal: mide si un cuadro cumple el estilo (1-3 tonos dominantes, paleta Vice City, no clip-art).
Uso: python tools/style_check.py imagen1.png [imagen2.png ...]   |   python tools/style_check.py --video final.mp4 [n]
Métricas: cuota de croma en los 2 tonos dominantes (±25°), ΔE76 a la paleta objetivo, densidad de bordes,
pendiente del espectro de potencia radial (detalle natural ~ -2..-3; clip-art plano es mucho más empinado), contraste local y grano."""
import sys, json, subprocess, tempfile, os
import numpy as np, cv2
from skimage.color import rgb2lab, rgb2hsv

PALETA = ["#ff4f9a", "#c2297a", "#7a2cff", "#2a1260", "#ff8a58", "#ffd07a", "#35e6ff", "#140a38"]   # rosas, violetas, naranja atardecer + acento cian

def hex2rgb(h): return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)]) / 255.0

def metrics(img):
    """img RGB uint8 (h,w,3)."""
    im = cv2.resize(img, (360, 640), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0
    hsv = rgb2hsv(im); lab = rgb2lab(im); h = hsv[..., 0] * 360; w = hsv[..., 1] * hsv[..., 2]      # peso = croma aprox
    hist, _ = np.histogram(h, bins=72, range=(0, 360), weights=w); order = np.argsort(hist)[::-1]
    def share(centers):
        m = np.zeros_like(h, bool)
        for c0 in centers: m |= np.abs(((h - c0 + 180) % 360) - 180) <= 25
        return float(w[m].sum() / (w.sum() + 1e-9))
    c1 = order[0] * 5 + 2.5; c2 = next(o * 5 + 2.5 for o in order if abs(((o * 5 + 2.5 - c1 + 180) % 360) - 180) > 40)
    dom2 = share([c1, c2]); dom3 = share([c1, c2, next(o * 5 + 2.5 for o in order if all(abs(((o * 5 + 2.5 - c + 180) % 360) - 180) > 40 for c in (c1, c2)))])
    pal = rgb2lab(np.array([hex2rgb(p) for p in PALETA])[None]).reshape(-1, 3)
    km = cv2.kmeans(lab.reshape(-1, 3), 5, None, (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0), 2, cv2.KMEANS_PP_CENTERS)
    cent = km[2]; cnt = np.bincount(km[1].ravel(), minlength=5) / km[1].size
    dE = float(sum(cnt[i] * np.min(np.linalg.norm(pal - cent[i], axis=1)) for i in range(5)))
    g = cv2.cvtColor((im * 255).astype(np.uint8), cv2.COLOR_RGB2GRAY)
    edges = float((cv2.Canny(g, 60, 140) > 0).mean())
    f = np.fft.fftshift(np.abs(np.fft.fft2(g.astype(np.float32) - g.mean())) ** 2); yy, xx = np.indices(f.shape); r = np.hypot(yy - f.shape[0] / 2, xx - f.shape[1] / 2).astype(int)
    rad = np.bincount(r.ravel(), f.ravel()) / np.maximum(np.bincount(r.ravel()), 1); k = np.arange(6, 110)
    slope = float(np.polyfit(np.log(k), np.log(rad[k] + 1e-9), 1)[0])
    loc = float(cv2.GaussianBlur((g.astype(np.float32) - cv2.GaussianBlur(g.astype(np.float32), (0, 0), 6)) ** 2, (0, 0), 6).mean() ** 0.5)
    small = cv2.cvtColor(cv2.resize(img, (1080, 1920), interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2GRAY).astype(np.float32)
    hp = small - cv2.GaussianBlur(small, (0, 0), 1.2); flat = cv2.GaussianBlur(np.abs(small - cv2.GaussianBlur(small, (0, 0), 4)), (0, 0), 3) < 1.2
    grano = float(hp[flat].std()) if flat.sum() > 2000 else float(hp.std())
    return dict(cuota_2_tonos=round(dom2, 3), cuota_3_tonos=round(dom3, 3), deltaE_paleta=round(dE, 1), bordes=round(edges, 4), pendiente_espectro=round(slope, 2), contraste_local=round(loc, 1), grano=round(grano, 2))

def verdict(m):
    ok = dict(dominante=m["cuota_3_tonos"] >= 0.55, paleta=m["deltaE_paleta"] <= 38, detalle=-4.2 <= m["pendiente_espectro"] <= -1.2, no_plano=m["contraste_local"] >= 4.0)
    return ok, all(ok.values())

def main():
    a = sys.argv[1:]
    if a and a[0] == "--video":
        n = int(a[2]) if len(a) > 2 else 12; d = tempfile.mkdtemp(); paths = []
        dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", a[1]]).decode().strip())
        for i in range(n):
            t = (i + 0.5) * dur / n; p = os.path.join(d, f"f{i:02d}.png"); subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", a[1], "-frames:v", "1", p], check=True); paths.append((t, p))
    else: paths = [(None, p) for p in a]
    res = []
    for t, p in paths:
        m = metrics(cv2.cvtColor(cv2.imread(p), cv2.COLOR_BGR2RGB)); ok, passed = verdict(m); m.update(t=t, pasa=passed, fallos=[k for k, v in ok.items() if not v]); res.append(m)
        print(("%5.1fs " % t if t is not None else p) + " " + json.dumps({k: v for k, v in m.items() if k != "t"}, ensure_ascii=False))
    print(f"\nCuadros que pasan el gate: {sum(r['pasa'] for r in res)}/{len(res)}")
    return res

if __name__ == "__main__":
    main()
