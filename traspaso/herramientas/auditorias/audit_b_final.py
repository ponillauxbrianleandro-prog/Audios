"""Auditoría INDEPENDIENTE del R2 por filas: parte de la IMAGEN renderizada (PNG), no del modelo del generador. Vuelve a «ver» la imagen con seer y mide con código propio."""
import sys
sys.path.insert(0, "/home/user/Audios/kernel")
import numpy as np
from pathlib import Path
from PIL import Image
from scipy import ndimage as ndi
from kernel_ai.character.replica import seer
from kernel_ai.style import vestir as V, descriptores as D, resultado2_filas as RF, armario_filas as AF

REF = Path("/home/user/Audios/kernel/tests/fixtures/refs_usuario")
EV = Path("/home/user/Audios/demo/replica/resultado2/filas")
a_seen = seer.see(np.asarray(Image.open(REF / "img3_pixel_soldado_logo.jpg").convert("RGB")))
b_png = np.asarray(Image.open(EV / "soldado_nuevo_1x.png").convert("RGB"))
a_png = V.render(a_seen)
print("grilla A", a_png.shape, "grilla B (PNG)", b_png.shape)

def mask_png(img):
    # fondo = el color más frecuente en las esquinas y bordes
    borde = np.concatenate([img[0], img[-1], img[:, 0], img[:, -1]])
    cols, cnt = np.unique(borde.reshape(-1, 3), axis=0, return_counts=True)
    fondo = cols[cnt.argmax()]
    return ~(np.abs(img.astype(int) - fondo).sum(-1) < 12), tuple(int(x) for x in fondo)

ma, fa = mask_png(a_png)
mb, fb = mask_png(b_png)
print("fondo A", fa, "fondo B", fb, "celdas A", int(ma.sum()), "B", int(mb.sum()))
inter, uni = (ma & mb).sum(), (ma | mb).sum()
print(f"IoU de siluetas (desde los PNG) = {inter/uni:.3f}")
lbl, n = ndi.label(mb, structure=np.ones((3, 3)))
print("componentes de B (desde el PNG):", n)
ys, xs = np.nonzero(ma); ya, xa = (ys.min(), ys.max()), (xs.min(), xs.max())
ys, xs = np.nonzero(mb); yb, xb = (ys.min(), ys.max()), (xs.min(), xs.max())
print("bbox A", ya, xa, " bbox B", yb, xb)

# re-ver B como imagen nueva (×8 vecino más cercano, como la vería una persona o la IA)
big = np.kron(b_png, np.ones((8, 8, 1), np.uint8))
b2 = seer.see(big)
print("seer(B) →", b2.parts.shape, "partes:", b2.part_names)
def spans(seen):
    L = D._layer(seen); m = L.idx >= 0; parts = np.asarray(seen.parts); names = list(seen.part_names)
    out = {}
    for n in ("head", "torso", "leg_l", "leg_r", "foot_l", "foot_r"):
        sel = (parts == names.index(n)) & m
        r = np.nonzero(sel.any(1))[0]
        out[n] = (int(r.min()), int(r.max()), int(r.max() - r.min() + 1)) if len(r) else None
    return out
print("filas por parte, A (seer):", spans(a_seen))
print("filas por parte, B RE-VISTA por seer (etiquetas que NO puse yo):", spans(b2))
# colores compartidos con A (ΔE OKLab) — implementación propia
def srgb2oklab(rgb):
    c = rgb.astype(np.float64) / 255
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    M1 = np.array([[0.4122214708, 0.5363325363, 0.0514459929], [0.2119034982, 0.6806995451, 0.1073969566], [0.0883024619, 0.2817188376, 0.6299787005]])
    lms = np.cbrt(c @ M1.T)
    M2 = np.array([[0.2104542553, 0.7936177850, -0.0040720468], [1.9779984951, -2.4285922050, 0.4505937099], [0.0259040371, 0.7827717662, -0.8086757660]])
    return lms @ M2.T * np.array([100, 100, 100])
ca = np.unique(a_png[ma].reshape(-1, 3), axis=0); cb = np.unique(b_png[mb].reshape(-1, 3), axis=0)
la, lb = srgb2oklab(ca), srgb2oklab(cb)
d = np.sqrt(((lb[:, None, :] - la[None, :, :]) ** 2).sum(-1))
print(f"colores A {len(ca)}, B {len(cb)}; colores de B a ΔE<2,5 de alguno de A: {(d.min(1) < 2.5).sum()} ({(d.min(1) < 2.5).mean():.1%})")
pix = b_png[mb].reshape(-1, 3)
dp = np.sqrt(((srgb2oklab(pix)[:, None, :] - la[None, :, :]) ** 2).sum(-1)).min(1)
print(f"celdas de B con un color de A (ΔE<2,5): {(dp < 2.5).mean():.1%}")
# celdas de A que siguen en B y con el mismo color
mis = ma & mb
igual = (np.abs(a_png.astype(int) - b_png.astype(int)).sum(-1) < 6) & mis
print(f"de las {int(mis.sum())} celdas comunes, {int(igual.sum())} tienen EXACTAMENTE el mismo color ({igual.sum()/mis.sum():.1%})")
print("celdas nuevas de B (fuera de la silueta de A):", int((mb & ~ma).sum()), "| celdas de A que ya no están:", int((ma & ~mb).sum()))

# ── medidas SIN etiquetas (solo la silueta de los PNG), con la mochila excluida por columnas (x > 39 = fuera de la caja del cuerpo de A)
def sin_mochila(m): 
    m = m.copy(); m[:, 40:] = False; return m
def runs(row):
    r = np.nonzero(row)[0]
    return int((np.diff(r) > 1).sum() + 1) if len(r) else 0
def entrepierna(m):
    y0 = int(np.nonzero(m.any(1))[0].min()); y1 = int(np.nonzero(m.any(1))[0].max())
    for y in range(y0 + (y1 - y0) // 2, y1 + 1):
        if runs(m[y, :30]) >= 2 or runs(m[y]) >= 2 and not m[y, 30:].any():
            return y
    return None
A0, B0 = sin_mochila(ma), sin_mochila(mb)
for nombre, m in (("A", A0), ("B sin la mochila", B0)):
    ys, xs = np.nonzero(m)
    H, W = ys.max() - ys.min() + 1, xs.max() - xs.min() + 1
    print(f"{nombre:18s} alto {H} ancho {W} | ancho/alto {W/H:.4f} | fila de la entrepierna (primera con dos piernas separadas) {entrepierna(m)}")
for y in (10, 14, 18, 21, 22, 30, 36):
    wa = np.nonzero(A0[y])[0]; wb = np.nonzero(B0[y])[0]
    print(f"  fila {y:2d}: ancho de silueta A {wa.max()-wa.min()+1:2d} (x {wa.min()}–{wa.max()}) | B {wb.max()-wb.min()+1:2d} (x {wb.min()}–{wb.max()})")
