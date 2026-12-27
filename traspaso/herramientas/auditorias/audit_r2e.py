"""R2 (acde88e): el «salto de luz entre vecinos» del hijo mide solo las celdas comunes de A (sin las piezas nuevas).
Mido el salto medio de luz entre celdas vecinas y el desvío de L (textura) POR PIEZA de R2 (incluidas las nuevas) frente a las partes de A."""
import sys, json
sys.path.insert(0, "/home/user/Audios/kernel")
import numpy as np
from PIL import Image
from kernel_ai.character.replica import seer
from kernel_ai.style import descriptores as D, vestir as V
REPO = "/home/user/Audios"
uA = np.asarray(Image.open(f"{REPO}/kernel/tests/fixtures/refs_usuario/img1_pixel_vaquera.jpg").convert("RGB"))
a = seer.see(uA); b, info = V.vestir(a)
def medir(s, nombre_parte=None, mascara=None):
    L = D._layer(s); lab = D._hex_lab(s.palette)
    m = (L.idx >= 0) & (mascara if mascara is not None else True)
    l = np.where(L.idx >= 0, lab[np.maximum(L.idx, 0), 0], np.nan)
    d = []
    for dy, dx in ((0, 1), (1, 0)):
        mm = m[:l.shape[0] - dy, :l.shape[1] - dx] & m[dy:, dx:]
        v = np.abs(l[:l.shape[0] - dy, :l.shape[1] - dx] - l[dy:, dx:])[mm]
        d += list(v[~np.isnan(v)])
    cols = len(np.unique(L.idx[m]))
    return (float(np.mean(d)) if d else float("nan")), (float(np.nanstd(l[m])) if m.any() else float("nan")), int(m.sum()), cols
print(f"partes de A: {a.part_names}\npartes de R2: {b.part_names}\n")
print(f"{'parte':14s} {'celdas A':>8s} {'salto A':>8s} {'desv L A':>8s} {'col A':>5s} | {'celdas R2':>9s} {'salto R2':>8s} {'desv L R2':>9s} {'col R2':>6s} | ratio salto")
filas = {}
for nm in b.part_names:
    mb = b.parts == b.part_names.index(nm)
    sb = medir(b, mascara=mb)
    if nm in a.part_names:
        ma = a.parts == a.part_names.index(nm); sa = medir(a, mascara=ma)
    else:
        sa = (float("nan"),) * 2 + (0, 0)
    r = sb[0] / sa[0] if sa[0] == sa[0] and sa[0] > 0 else float("nan")
    print(f"{nm:14s} {sa[2]:8d} {sa[0]:8.2f} {sa[1]:8.2f} {sa[3]:5d} | {sb[2]:9d} {sb[0]:8.2f} {sb[1]:9.2f} {sb[3]:6d} | {r:5.2f}")
    filas[nm] = {"A": sa, "R2": sb}
# todo el personaje
sa = medir(a); sb = medir(b)
print(f"\nTODO el personaje: A salto {sa[0]:.2f} desv {sa[1]:.2f} celdas {sa[2]} colores {sa[3]} | R2 salto {sb[0]:.2f} desv {sb[1]:.2f} celdas {sb[2]} colores {sb[3]}")
# piezas nuevas (las que no existían en A) juntas
nuevas = [nm for nm in b.part_names if nm not in a.part_names]
mnv = np.zeros(b.parts.shape, bool)
for nm in nuevas: mnv |= b.parts == b.part_names.index(nm)
sn = medir(b, mascara=mnv)
print(f"piezas NUEVAS {nuevas}: salto {sn[0]:.2f} | desv L {sn[1]:.2f} | celdas {sn[2]} | colores {sn[3]}   (A completo: salto {sa[0]:.2f})")
json.dump(filas, open("/tmp/claude-0/s/066029360061/scratchpad/audit/r2e.json", "w"), default=float)
