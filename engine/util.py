"""Utilidades base: ruido fractal por FFT, color, gradientes, skia<->numpy."""
from __future__ import annotations
import numpy as np, skia, cv2
from functools import lru_cache

# ---------- skia <-> numpy ----------
def surface(w, h):
    info = skia.ImageInfo.Make(w, h, skia.kRGBA_8888_ColorType, skia.kPremul_AlphaType)
    s = skia.Surface.MakeRaster(info)
    return s

def to_np(surf) -> np.ndarray:
    """Surface RGBA premultiplicado -> float32 (h,w,4) con color SIN premultiplicar."""
    a = np.asarray(surf.makeImageSnapshot().toarray(), dtype=np.float32) / 255.0
    al = a[..., 3:4]
    rgb = np.where(al > 1e-4, a[..., :3] / np.maximum(al, 1e-4), 0)
    return np.concatenate([np.clip(rgb, 0, 1), al], -1)

def mask_from_paths(w, h, draw_fn) -> np.ndarray:
    """draw_fn(canvas, paint_factory) dibuja en blanco; devuelve máscara AA float32 (h,w)."""
    s = surface(w, h); c = s.getCanvas(); c.clear(skia.ColorTRANSPARENT)
    draw_fn(c)
    return to_np(s)[..., 3]

def poly_path(pts, close=True):
    p = skia.Path(); p.moveTo(*pts[0])
    for q in pts[1:]: p.lineTo(*q)
    if close: p.close()
    return p

def smooth_path(pts, closed=True, tension=0.5):
    """Catmull-Rom -> cúbicas de Bézier (contornos orgánicos)."""
    pts = np.asarray(pts, np.float32); n = len(pts); p = skia.Path()
    if n < 3: return poly_path(pts, closed)
    p.moveTo(*pts[0])
    rng = range(n) if closed else range(n - 1)
    for i in rng:
        p0 = pts[(i - 1) % n] if (closed or i > 0) else pts[i]
        p1, p2 = pts[i], pts[(i + 1) % n]
        p3 = pts[(i + 2) % n] if (closed or i + 2 < n) else p2
        c1 = p1 + (p2 - p0) * tension / 3 * 2 * 0.5 * 1.0
        c2 = p2 - (p3 - p1) * tension / 3 * 2 * 0.5 * 1.0
        p.cubicTo(*c1, *c2, *p2)
    if closed: p.close()
    return p

# ---------- ruido ----------
_rng = np.random.default_rng(12345)

def fbm(h, w, beta=2.0, seed=0, octave_boost=0.0):
    """Ruido 1/f^beta (isotrópico) normalizado a [0,1]. beta~2 nubes/suciedad, ~1 rugoso."""
    rng = np.random.default_rng(seed)
    fy = np.fft.fftfreq(h)[:, None]; fx = np.fft.rfftfreq(w)[None, :]
    f = np.sqrt(fx ** 2 + fy ** 2); f[0, 0] = 1.0
    spec = (rng.standard_normal((h, w // 2 + 1)) + 1j * rng.standard_normal((h, w // 2 + 1)))
    spec *= f ** (-beta / 2.0) * (1 + octave_boost * f)
    spec[0, 0] = 0
    n = np.fft.irfft2(spec, s=(h, w)).astype(np.float32)
    n -= n.min(); n /= max(n.max(), 1e-6)
    return n

def blur(img, sigma):
    if sigma <= 0: return img
    k = int(sigma * 3) * 2 + 1
    return cv2.GaussianBlur(img, (k, k), sigma, borderType=cv2.BORDER_REFLECT)

def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a + 1e-9), 0, 1); return t * t * (3 - 2 * t)

def lerp(a, b, t): return a + (b - a) * t

# ---------- color ----------
def hex2rgb(s):
    s = s.lstrip('#'); return np.array([int(s[i:i + 2], 16) for i in (0, 2, 4)], np.float32) / 255.0

def srgb2lin(x): return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4).astype(np.float32)
def lin2srgb(x):
    x = np.clip(x, 0, None); return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(x, 1 / 2.4) - 0.055).astype(np.float32)

def luma(rgb): return (rgb[..., 0] * 0.2126 + rgb[..., 1] * 0.7152 + rgb[..., 2] * 0.0722)

def gradient_v(h, w, stops):
    """stops: [(t, rgb), ...] t en [0,1] de arriba a abajo -> (h,w,3)."""
    t = np.linspace(0, 1, h, dtype=np.float32)
    ts = np.array([s[0] for s in stops]); cs = np.array([s[1] for s in stops], np.float32)
    col = np.stack([np.interp(t, ts, cs[:, k]) for k in range(3)], -1)
    return np.repeat(col[:, None, :], w, 1)

def save(img, path):
    a = (np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8)
    cv2.imwrite(str(path), cv2.cvtColor(a[..., :3], cv2.COLOR_RGB2BGR))
