"""
compositor/stylize.py v3 -- Repintado "aire GTA IV": parte del render físico (3D real) y añade solo lo que Rockstar añade:
tono terroso desaturado calibrado a las refs, sombras duras cálido/frío con borde pictórico, tinta fina en siluetas de profundidad,
pincelada suave que conserva textura, niebla dorada por mist, god-rays desde el sol, llovizna con paralaje, bloom, viñeta y grano.
La calibración final empuja saturación / valor medio / negros hacia el rango medido en las refs 3D (ver compositor/match_refs.py).
"""
import os, sys, numpy as np, cv2, OpenEXR
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

def read_frame(path):
    f = OpenEXR.File(path); d = {}
    for p in f.parts:
        nm = p.name() if callable(p.name) else p.name; ch = p.channels
        if nm == 'beauty': d['beauty'] = np.asarray(ch['beauty'].pixels, np.float32)
        elif nm == 'depth': d['depth'] = np.asarray(ch['depth.V'].pixels, np.float32)
        elif nm == 'normal': d['normal'] = np.stack([ch['normal.X'].pixels, ch['normal.Y'].pixels, ch['normal.Z'].pixels], -1).astype(np.float32)
        elif nm == 'mist': d['mist'] = np.asarray(ch['mist.V'].pixels, np.float32)
    return d

def filmic(x, exposure=1.0):
    x = np.maximum(x, 0) * exposure
    A, B, C, D, E, F = 0.22, 0.30, 0.10, 0.20, 0.01, 0.30
    y = ((x * (A * x + C * B) + D * E) / (x * (A * x + B) + D * F)) - E / F
    w = 11.2; wh = ((w * (A * w + C * B) + D * E) / (w * (A * w + B) + D * F)) - E / F
    return np.power(np.clip(y / wh, 0, 1), 1 / 2.2)

def lum(a): return a[..., 0] * .299 + a[..., 1] * .587 + a[..., 2] * .114

def hsv_stats(rgb):
    hsv = cv2.cvtColor((np.clip(rgb, 0, 1) * 255).astype(np.uint8), cv2.COLOR_RGB2HSV).astype(np.float32) / 255
    return hsv[..., 1].mean(), hsv[..., 2].mean()

def rain_layer(h, w, frame, k=1.0):
    rng = np.random.default_rng(900 + frame)
    lay = np.zeros((h, w), np.float32)
    for layer, (n, ln, th, a) in enumerate(((900, 26, 1, 0.20), (500, 44, 1, 0.28), (220, 80, 2, 0.35))):
        for _ in range(int(n * k * (w / 1920))):
            x, y = rng.uniform(0, w), rng.uniform(-ln, h)
            cv2.line(lay, (int(x), int(y)), (int(x - ln * 0.18), int(y + ln)), a, th, cv2.LINE_AA)
    return cv2.GaussianBlur(lay, (0, 0), 0.6)

def stylize(d, frame=0, out_size=(1920, 1080), style=1.0, rain=1.0, target_sat=0.25, target_val=0.40):
    b = d['beauty'][..., :3]
    h, w = b.shape[:2]
    depth = d['depth'].copy(); depth[~np.isfinite(depth)] = 1e4; depth[depth > 1e3] = 1e3
    mist = np.clip(d['mist'], 0, 1)
    rgb = filmic(b, 1.0).astype(np.float32)
    # 1) pincelada suave que conserva la textura (mezcla 50/50)
    u8 = (np.clip(rgb, 0, 1) * 255).astype(np.uint8)
    sm = cv2.bilateralFilter(u8, 5, 16, 3).astype(np.float32) / 255
    rgb = rgb * 0.45 + sm * 0.55
    # 2) sombras duras pintadas: máscara de luminancia suavizada -> forma con borde duro, cálido/frío
    L = lum(rgb)
    Lb = cv2.GaussianBlur(L, (0, 0), 2.2)
    shmask = np.clip((0.30 - Lb) / 0.05, 0, 1)
    shmask = cv2.GaussianBlur(shmask, (0, 0), 0.8)[..., None]
    rgb = rgb * (1 - shmask * 0.20) + np.array([0.035, 0.050, 0.075], np.float32) * shmask * 0.5
    # 3) desaturación terrosa + temperatura: luces cálidas, sombras frías-neutras (sin violeta)
    g = lum(rgb)[..., None]
    rgb = g + (rgb - g) * 0.78
    rgb = rgb + np.array([0.030, 0.012, -0.018], np.float32) * (g ** 1.5) - np.array([0.012, 0.003, -0.012], np.float32) * (1 - g) ** 2
    # 4) niebla dorada atmosférica
    fog = np.array([0.66, 0.62, 0.52], np.float32)
    fa = (mist * 0.60)[..., None]
    rgb = rgb * (1 - fa) + fog * fa
    # 5) god-rays desde el sol (zona de alto brillo lejana) con desenfoque radial
    sun = np.array([w * 0.58, h * 0.30])
    br = np.clip((lum(rgb) - 0.62) / 0.38, 0, 1) * (mist > 0.5)
    acc = np.zeros_like(br); cur = br
    for i in range(1, 7):
        s = 1 - i * 0.045
        M = np.array([[s, 0, sun[0] * (1 - s)], [0, s, sun[1] * (1 - s)]], np.float32)
        acc += cv2.warpAffine(br, M, (w, h)) / 6
    rgb = rgb + np.array([1.0, 0.82, 0.55], np.float32) * (acc[..., None] * 0.55)
    # 6) tinta fina en siluetas de profundidad
    ld = cv2.GaussianBlur(np.log(np.maximum(depth, 0.1)), (0, 0), 0.9)
    gx = cv2.Sobel(ld, cv2.CV_32F, 1, 0, ksize=3); gy = cv2.Sobel(ld, cv2.CV_32F, 0, 1, ksize=3)
    ed = np.clip((np.sqrt(gx * gx + gy * gy) * 3.0 - 0.25) / 0.35, 0, 1)
    ed = cv2.GaussianBlur(ed, (0, 0), 0.6) * np.clip(1.2 - mist * 1.6, 0.0, 1.0) * 0.40 * style
    rgb = rgb * (1 - ed[..., None]) + np.array([0.05, 0.04, 0.05], np.float32) * ed[..., None]
    # 7) calibración a las refs: valor medio (gamma) y saturación
    for _ in range(2):
        sa, va = hsv_stats(rgb)
        gam = np.log(target_val) / np.log(max(va, 1e-3))
        rgb = np.power(np.clip(rgb, 0, 1), np.clip(gam, 0.6, 1.8))
    sa, va = hsv_stats(rgb)
    k = float(np.clip(target_sat / max(sa, 1e-3), 0.55, 1.35))
    g = lum(rgb)[..., None]; rgb = np.clip(g + (rgb - g) * k, 0, 1)
    # 8) negros profundos (GTA tiene mucha oscuridad): curva con toe
    rgb = np.clip((rgb - 0.035) / 0.965, 0, 1)
    # 9) upscale
    out = cv2.resize(rgb, out_size, interpolation=cv2.INTER_CUBIC)
    H, W = out.shape[:2]
    # 10) llovizna con paralaje + bloom + viñeta + grano
    if rain > 0:
        rl = rain_layer(H, W, frame, rain)[..., None]
        out = out + rl * np.array([0.75, 0.80, 0.85], np.float32) * 0.45 * (0.6 + 0.4 * (lum(out)[..., None] > 0.2))
    Lw = lum(out); thr = np.clip((Lw - 0.70) / 0.30, 0, 1)[..., None] * out
    b1 = cv2.GaussianBlur(cv2.resize(thr, (W // 4, H // 4)), (0, 0), 6); b1 = cv2.resize(b1, (W, H))
    b2 = cv2.GaussianBlur(cv2.resize(thr, (W // 8, H // 8)), (0, 0), 7); b2 = cv2.resize(b2, (W, H))
    out = out + (b1 * 0.5 + b2 * 0.6) * np.array([1.0, 0.92, 0.78], np.float32) * 0.6
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    rr = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H * 0.48) / (H / 2)) ** 2)
    out = out * (1 - 0.55 * np.clip((rr - 0.45) / 0.9, 0, 1) ** 1.5)[..., None]
    rng = np.random.default_rng(1234 + frame)
    out = out + rng.normal(0, 0.018, (H, W, 1)).astype(np.float32) * (0.5 + 0.9 * (1 - lum(out)[..., None]))
    return (np.clip(out, 0, 1) * 255).astype(np.uint8)

if __name__ == '__main__':
    import argparse
    from PIL import Image
    ap = argparse.ArgumentParser(); ap.add_argument('inp'); ap.add_argument('out'); ap.add_argument('--raw', action='store_true')
    a = ap.parse_args(); d = read_frame(a.inp)
    Image.fromarray((filmic(d['beauty'][..., :3]) * 255).astype(np.uint8) if a.raw else stylize(d)).save(a.out)
