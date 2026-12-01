"""
compositor/stylize.py -- Repintado 2D "Rockstar+" sobre las pasadas 3D (beauty, depth, normal, mist).
Receta: tone-map filmic -> suavizado pictórico que conserva bordes (planos de color) -> bandas de luz suaves (cel parcial)
-> tinta de contorno por profundidad+normal (más pesada en sombra, más fina lejos) -> niebla atmosférica por mist ->
color grade (sombras azul-violeta saturadas, luces ámbar, croma +) -> bloom -> viñeta -> grano.
"""
import os, sys, glob
import numpy as np, cv2, OpenEXR
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

def read_frame(path):
    f = OpenEXR.File(path)
    d = {}
    for p in f.parts:
        nm = p.name() if callable(p.name) else p.name
        ch = p.channels
        if nm == 'beauty': d['beauty'] = np.asarray(ch['beauty'].pixels, np.float32)
        elif nm == 'depth': d['depth'] = np.asarray(ch['depth.V'].pixels, np.float32)
        elif nm == 'normal': d['normal'] = np.stack([ch['normal.X'].pixels, ch['normal.Y'].pixels, ch['normal.Z'].pixels], -1).astype(np.float32)
        elif nm == 'mist': d['mist'] = np.asarray(ch['mist.V'].pixels, np.float32)
    return d

def filmic(x):
    """Curva filmic aproximada (Hable) -> sRGB 0..1."""
    x = np.maximum(x, 0) * 1.25
    A, B, C, D, E, F = 0.22, 0.30, 0.10, 0.20, 0.01, 0.30
    y = ((x * (A * x + C * B) + D * E) / (x * (A * x + B) + D * F)) - E / F
    w = 11.2
    wh = ((w * (A * w + C * B) + D * E) / (w * (A * w + B) + D * F)) - E / F
    y = np.clip(y / wh, 0, 1)
    return np.power(y, 1 / 2.2)

def lum(a): return a[..., 0] * .299 + a[..., 1] * .587 + a[..., 2] * .114

def stylize(d, frame=0, out_size=(1920, 1080), style=1.0):
    b = d['beauty'][..., :3]
    alpha = d['beauty'][..., 3:4]
    rgb = filmic(b).astype(np.float32)
    h, w = rgb.shape[:2]
    depth = d['depth'].copy(); depth[~np.isfinite(depth)] = 1e4; depth[depth > 1e3] = 1e3
    mist = np.clip(d['mist'], 0, 1)
    # 1) suavizado pictórico (preserva bordes) en 2 pasos
    u8 = (rgb * 255).astype(np.uint8)
    sm = cv2.bilateralFilter(u8, 7, 28, 5)
    sm = cv2.edgePreservingFilter(sm, flags=1, sigma_s=22, sigma_r=0.22)
    paint = sm.astype(np.float32) / 255
    # 2) bandas de luz suaves (cel parcial): cuantiza luminancia y re-aplica croma
    L = lum(paint)
    nb = 6.0
    Lq = np.floor(L * nb) / nb + (1 / nb) * 0.5
    Ls = L * 0.55 + Lq * 0.45
    ratio = (Ls / np.maximum(L, 1e-3))[..., None]
    paint = np.clip(paint * ratio, 0, 1)
    # 3) croma: sombras frías saturadas, luces cálidas (arte oficial)
    g = lum(paint)[..., None]
    paint = np.clip(g + (paint - g) * 1.28, 0, 1)
    sh = np.array([0.02, 0.04, 0.12], np.float32); hi = np.array([0.12, 0.06, -0.03], np.float32)
    paint = paint + (1 - g) ** 2.4 * sh + g ** 2.0 * hi
    # 4) niebla atmosférica
    fogc = np.array([0.80, 0.78, 0.70], np.float32)
    paint = paint * (1 - mist[..., None] * 0.55) + fogc * mist[..., None] * 0.55
    # 5) tinta: bordes por profundidad + normal (grosor menor lejos)
    ld = np.log(np.maximum(depth, 0.1))
    ld = cv2.GaussianBlur(ld, (0, 0), 0.8)
    gx = cv2.Sobel(ld, cv2.CV_32F, 1, 0, ksize=3); gy = cv2.Sobel(ld, cv2.CV_32F, 0, 1, ksize=3)
    ed = np.sqrt(gx * gx + gy * gy)
    n = cv2.GaussianBlur(d['normal'], (0, 0), 1.6)
    nx = cv2.Sobel(n, cv2.CV_32F, 1, 0, ksize=3); ny = cv2.Sobel(n, cv2.CV_32F, 0, 1, ksize=3)
    en = np.sqrt((nx ** 2).sum(-1) + (ny ** 2).sum(-1))
    edge = np.clip(ed * 3.2, 0, 1) * 0.9 + np.clip(en - 0.5, 0, 1) * 0.5
    edge = np.clip((edge - 0.18) / 0.25, 0, 1)
    edge = cv2.GaussianBlur(edge, (0, 0), 0.6)
    near = np.clip(1.25 - mist * 1.5, 0.2, 1.0)
    edge = edge * near * style
    ink = np.array([0.08, 0.05, 0.12], np.float32)
    paint = paint * (1 - edge[..., None] * 0.85) + ink * edge[..., None] * 0.85
    # 6) upscale + post
    out = cv2.resize(paint, out_size, interpolation=cv2.INTER_CUBIC)
    from engine.post import grade
    u = (np.clip(out, 0, 1) * 255).astype(np.uint8)
    return grade(u, frame, bloom=0.5, vignette=0.38, grain=0.012, ca=0.6, sat=1.04, contrast=1.04, warm=1.0)

if __name__ == '__main__':
    import argparse
    from PIL import Image
    ap = argparse.ArgumentParser(); ap.add_argument('inp'); ap.add_argument('out'); ap.add_argument('--raw', action='store_true')
    a = ap.parse_args()
    d = read_frame(a.inp)
    if a.raw:
        Image.fromarray((filmic(d['beauty'][..., :3]) * 255).astype(np.uint8)).save(a.out)
    else:
        Image.fromarray(stylize(d)).save(a.out)
