"""Fondos 'horneados' para el montaje: cada escena se pinta una vez, con margen para cámara y más resolución que la pantalla.
Mapeo: píxel de fondo (u,v) = (x + m*W, y + m*H) * BS, donde (x,y) son coordenadas de MUNDO (pantalla 1080x1920 = mundo 0..W, 0..H)."""
import os, numpy as np, cv2
from .util import hex2rgb, srgb2lin, lin2srgb, luma, blur, fbm, smoothstep, lerp

W, H = 1080, 1920
M = 0.12          # margen de cámara a cada lado (fracción)
BS = 1.25         # sobre-resolución respecto al mundo
CACHE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "cache", "bk")

def size():
    return int(round(W * (1 + 2 * M) * BS)), int(round(H * (1 + 2 * M) * BS))

TONE = (hex2rgb("#140a38"), hex2rgb("#b83a86"), hex2rgb("#ffcf9a"))

def _street(kind, seed, horizon, sun_x):
    from .scenes import street
    Wb, Hb = size()
    im, em, info = street.build(Wb, Hb, kind, seed=seed, horizon=horizon, sun_x=sun_x)
    return street.grade(im, em, info["P"], seed=seed, tone=TONE, grain=0.0, vign=0.0), info

def _skyline(seed, sun_x, horizon):
    from .scenes import vice_skyline
    Wb, Hb = size()
    img, info = vice_skyline.render(Wb, Hb, seed, grain=0.0, vign=0.0, sun_x=sun_x, horizon=horizon)
    return img, info

def dull(img):
    """Versión 'mundo apagado' (gris azulado, sol sin brillo) para el plano del gancho."""
    y = luma(img)[..., None]
    g = np.concatenate([y * 0.95, y * 1.02, y * 1.12], -1)
    out = lerp(g, img, 0.07)
    out = (out - 0.45) * 1.05 + 0.40
    return np.clip(out * np.array([0.92, 0.98, 1.06], np.float32), 0, 1)

def bake(name, force=False):
    os.makedirs(CACHE, exist_ok=True); p = os.path.join(CACHE, name + ".npy")
    if os.path.exists(p) and not force: return p
    if name == "skyline": img, info = _skyline(3, 0.34, 0.585)
    elif name == "skyline_dull": img = dull(np.load(bake("skyline")).astype(np.float32) / 255.0)
    elif name == "night_neon": img, info = _street("night_neon", 4, 0.50, 0.62)
    elif name == "golden_lot": img, info = _street("golden_lot", 5, 0.50, 0.66)
    elif name == "dusk_hwy": img, info = _street("dusk_hwy", 6, 0.50, 0.40)
    elif name == "skyline_end": img, info = _skyline(8, 0.62, 0.585)
    else: raise KeyError(name)
    np.save(p, (np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8)); return p

def load(name):
    return np.load(bake(name), mmap_mode="r")

def world_to_bk():
    """Matriz 3x3 mundo -> píxel de fondo."""
    return np.array([[BS, 0, M * W * BS], [0, BS, M * H * BS], [0, 0, 1]], np.float64)

if __name__ == "__main__":
    import sys, time
    for n in (sys.argv[1:] or ["skyline", "skyline_dull", "night_neon", "golden_lot", "dusk_hwy", "skyline_end"]):
        t = time.time(); p = bake(n, force=True); print(n, f"{time.time()-t:.1f}s", p, flush=True)
