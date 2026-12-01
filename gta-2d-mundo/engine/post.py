"""
engine/post.py -- Revelado final: bloom, grade split-tone, viñeta, aberración cromática, grano.
Entrada/salida: numpy uint8 RGBA/RGB. Todo en float32; determinista por (frame_idx).
"""
import numpy as np, cv2

def _lum(a):
    return a[..., 0] * 0.299 + a[..., 1] * 0.587 + a[..., 2] * 0.114

def grade(rgb, frame=0, bloom=0.45, vignette=0.42, grain=0.020, ca=0.7, sat=1.12, contrast=1.10, warm=1.0):
    h, w = rgb.shape[:2]
    a = rgb.astype(np.float32) / 255.0
    # --- bloom (dos radios) sobre las altas luces
    L = _lum(a)
    thr = np.clip((L - 0.62) / 0.38, 0, 1)[..., None] * a
    sm = cv2.resize(thr, (w // 4, h // 4), interpolation=cv2.INTER_AREA)
    b1 = cv2.resize(cv2.GaussianBlur(sm, (0, 0), 6), (w, h), interpolation=cv2.INTER_LINEAR)
    sm2 = cv2.resize(thr, (w // 8, h // 8), interpolation=cv2.INTER_AREA)
    b2 = cv2.resize(cv2.GaussianBlur(sm2, (0, 0), 7), (w, h), interpolation=cv2.INTER_LINEAR)
    a = a + bloom * (0.65 * b1 + 0.75 * b2) * np.array([1.0, 0.93, 0.80], np.float32)
    # --- curva S + gamma
    a = np.clip(a, 0, 1.4)
    a = a / (1 + 0.0 * a)
    a = 0.5 + (a - 0.5) * contrast
    a = np.clip(a, 0, 1)
    # --- split-tone: sombras azul-violeta, luces ámbar
    L = _lum(a)[..., None]
    sh = np.array([0.05, 0.07, 0.17], np.float32)
    hi = np.array([0.10, 0.06, -0.02], np.float32) * warm
    a = a + (1 - L) ** 2.2 * sh * 0.9 + L ** 2.0 * hi
    # --- saturación (menos gris que GTA, sin perder el tono)
    g = _lum(a)[..., None]
    a = g + (a - g) * sat
    # --- aberración cromática radial suave
    if ca > 0:
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        cx, cy = w / 2, h / 2
        dx, dy = (xx - cx) / cx, (yy - cy) / cy
        r2 = dx * dx + dy * dy
        sc = ca / w * 6
        mapx_r = xx - dx * r2 * ca * (w / 1920.0) * 2.2
        mapy_r = yy - dy * r2 * ca * (w / 1920.0) * 2.2
        mapx_b = xx + dx * r2 * ca * (w / 1920.0) * 2.2
        mapy_b = yy + dy * r2 * ca * (w / 1920.0) * 2.2
        r = cv2.remap(a[..., 0], mapx_r, mapy_r, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        b = cv2.remap(a[..., 2], mapx_b, mapy_b, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        a = np.stack([r, a[..., 1], b], -1)
    # --- viñeta
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    rr = np.sqrt(((xx - w / 2) / (w / 2)) ** 2 * 0.9 + ((yy - h * 0.46) / (h / 2)) ** 2)
    v = 1 - vignette * np.clip((rr - 0.55) / 0.9, 0, 1) ** 1.6
    a = a * v[..., None] * np.array([1.0, 0.99, 1.04], np.float32)
    # --- grano de película (animado)
    rng = np.random.default_rng(1234 + frame)
    n = rng.normal(0, grain, (h, w, 1)).astype(np.float32)
    a = a + n * (0.6 + 0.8 * (1 - _lum(a)[..., None]))
    return (np.clip(a, 0, 1) * 255).astype(np.uint8)
