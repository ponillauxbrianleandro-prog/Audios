"""Look 'arte Rockstar': pictórico, tinta, hachurado, mugre, grano, bloom, grade por paleta."""
from __future__ import annotations
import numpy as np, cv2
from .util import blur, fbm, luma, lin2srgb, smoothstep, hex2rgb

def tonemap(x, exposure=1.0):
    x = x * exposure
    a, b, c, d, e = 2.51, 0.03, 2.43, 0.59, 0.14   # ACES filmic
    return np.clip((x * (a * x + b)) / (x * (c * x + d) + e), 0, 1)

def bloom(lin, thr=0.9, sigma=(8, 28, 80), gain=(0.25, 0.3, 0.35), tint=None):
    br = np.clip(lin - thr, 0, None)
    acc = 0
    for s, g in zip(sigma, gain): acc = acc + blur(br, s) * g
    if tint is not None: acc = acc * np.array(tint, np.float32)
    return acc

def split_tone(img, shadow, mid, high, amount=0.5):
    y = luma(img)[..., None]
    sh, mi, hi = [np.array(c, np.float32)[None, None] for c in (shadow, mid, high)]
    ws = (1 - smoothstep(0.0, 0.5, y)); wh = smoothstep(0.5, 1.0, y); wm = 1 - ws - wh
    tone = sh * ws + mi * wm + hi * wh
    return img * (1 - amount) + (img * 0.35 + tone * 0.65 * (0.3 + y)) * amount

def painterly(img, sigma_s=6, sigma_r=0.12, iters=2):
    """Suaviza regiones preservando bordes (aspecto óleo digital)."""
    a = (np.clip(img, 0, 1) * 255).astype(np.uint8)
    for _ in range(iters):
        a = cv2.bilateralFilter(a, d=0, sigmaColor=sigma_r * 255, sigmaSpace=sigma_s)
    return a.astype(np.float32) / 255

def posterize_soft(img, levels=7, amount=0.35):
    y = luma(img); q = np.round(y * levels) / levels
    k = (q + 1e-4) / (y + 1e-4)
    return img * (1 - amount) + np.clip(img * k[..., None], 0, 1) * amount

def ink_lines(depth, normal, color=(0.05, 0.02, 0.08), strength=0.55, seed=3):
    """Contornos tipo tinta/lápiz a partir de saltos de profundidad y normales, con grosor variable."""
    d = cv2.Sobel(blur(depth, 1.0), cv2.CV_32F, 1, 0, ksize=3) ** 2 + cv2.Sobel(blur(depth, 1.0), cv2.CV_32F, 0, 1, ksize=3) ** 2
    n = sum(cv2.Sobel(blur(normal[..., k], 0.8), cv2.CV_32F, 1, 0, ksize=3) ** 2 +
            cv2.Sobel(blur(normal[..., k], 0.8), cv2.CV_32F, 0, 1, ksize=3) ** 2 for k in range(3))
    e = np.sqrt(d) * 55 + np.sqrt(n) * 1.1
    h, w = depth.shape
    wob = fbm(h, w, 1.5, seed)
    e = smoothstep(0.12, 0.5, e * (0.65 + 0.7 * wob))
    return (e * strength)[..., None] * np.array(color, np.float32)[None, None], e * strength

def halftone(y, cell=7, angle=35, strength=0.12):
    h, w = y.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    a = np.deg2rad(angle); u = (xx * np.cos(a) + yy * np.sin(a)) / cell; v = (-xx * np.sin(a) + yy * np.cos(a)) / cell
    pat = 0.5 + 0.25 * (np.cos(2 * np.pi * u) + np.cos(2 * np.pi * v))
    dark = smoothstep(0.35, 0.0, y)
    return ((pat > (0.55 + 0.4 * y)).astype(np.float32) * dark * strength)

def grunge(h, w, seed=1):
    big = fbm(h, w, 2.6, seed); mid = fbm(h, w, 1.6, seed + 1); fine = fbm(h, w, 0.8, seed + 2)
    g = 0.5 * big + 0.3 * mid + 0.2 * fine
    # rasguños finos verticales/diagonales
    rng = np.random.default_rng(seed); sc = np.zeros((h, w), np.float32)
    for _ in range(40):
        x0, y0 = rng.integers(0, w), rng.integers(0, h); L = rng.integers(40, 260); a = rng.uniform(-0.4, 0.4) + np.pi / 2
        cv2.line(sc, (x0, y0), (int(x0 + L * np.cos(a)), int(y0 + L * np.sin(a))), float(rng.uniform(0.2, 0.7)), 1, cv2.LINE_AA)
    return np.clip(g, 0, 1), blur(sc, 0.6)

def finish(lin, g, env_palette, seed=0, exposure=1.0, painterly_on=True, ink=0.5, grain=0.045, vignette=0.45,
           ca=1.2, bloom_gain=1.0, grunge_amt=0.22, tone=None, sat=1.0):
    """lin: imagen lineal iluminada. Devuelve sRGB 0..1 final estilizado."""
    h, w = lin.shape[:2]
    b = bloom(lin, tint=env_palette.get("bloom_tint")) * bloom_gain
    img = tonemap(lin + b, exposure)
    img = lin2srgb(img)
    if painterly_on: img = painterly(img)
    if tone is not None: img = split_tone(img, *tone)
    img = posterize_soft(img, 8, 0.30)
    yv = luma(img)
    # saturación
    gray = yv[..., None]; img = np.clip(gray + (img - gray) * sat, 0, 1)
    # tinta
    if ink > 0 and g is not None:
        ink_rgb, e = ink_lines(g.depth, g.normal, strength=ink, seed=seed)
        img = img * (1 - e[..., None] * 0.9) + ink_rgb * 0.9 * 0 + img * 0
        img = np.clip(img, 0, 1)
    # hachurado en sombras
    img = img * (1 - halftone(yv)[..., None])
    # mugre / papel
    gr, sc = grunge(h, w, seed + 10)
    img = img * (1 - grunge_amt * (1 - gr)[..., None] * (0.35 + 0.65 * (1 - yv[..., None])))
    img = np.clip(img + sc[..., None] * 0.10, 0, 1)
    # aberración cromática radial
    if ca > 0:
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        cx, cy = w / 2, h / 2; r = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / np.hypot(cx, cy)
        for ch, sgn in ((0, 1), (2, -1)):
            mx = (xx + (xx - cx) * r * 0.004 * ca * sgn).astype(np.float32); my = (yy + (yy - cy) * r * 0.004 * ca * sgn).astype(np.float32)
            img[..., ch] = cv2.remap(np.ascontiguousarray(img[..., ch], dtype=np.float32), mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    # viñeta
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    r = np.sqrt(((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2)
    img = img * (1 - vignette * smoothstep(0.55, 1.45, r))[..., None]
    # grano
    rng = np.random.default_rng(seed + 99)
    n = rng.standard_normal((h, w)).astype(np.float32)
    n = blur(n, 0.7) * 1.4
    img = np.clip(img + n[..., None] * grain * (0.5 + 0.8 * (1 - yv[..., None]) ** 0.5 * 0 + 0.5), 0, 1)
    return img
