import sys
sys.path.insert(0, "/home/user/Audios/kernel")
import numpy as np
from pathlib import Path
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
from kernel_ai.character.replica import seer
from kernel_ai.style import descriptores as D, vestir as V
REF = Path("/home/user/Audios/kernel/tests/fixtures/refs_usuario")
nombre = sys.argv[1] if len(sys.argv) > 1 else "img3_pixel_soldado_logo.jpg"
a = seer.see(np.asarray(Image.open(REF / nombre).convert("RGB")))
L = D._layer(a); idx = L.idx; m = idx >= 0
lab = D._hex_lab(a.palette)
# color de contorno: el más usado entre las celdas que tocan el fondo
borde = m & ndi.binary_dilation(~m, structure=np.ones((3, 3), bool)) 
cnt = np.bincount(idx[borde], minlength=len(a.palette))
oc = int(cnt.argmax())
print("paleta", len(a.palette), "| color de contorno:", a.palette[oc], "usado en", int(cnt[oc]), "de", int(borde.sum()), "celdas de borde; en total", int((idx == oc).sum()), "celdas")
# contornos: colores cercanos (ΔE<4) al más usado
dE = np.sqrt(((lab - lab[oc]) ** 2).sum(1))
es_cont = (dE < 6.0)[np.maximum(idx, 0)] & m
print("celdas de contorno (ΔE<6):", int(es_cont.sum()), "de", int(m.sum()))
interior = m & ~es_cont
cc, n = ndi.label(interior, structure=ndi.generate_binary_structure(2, 1))
print("componentes (4-conexo) de lo que no es contorno:", n)
sizes = np.bincount(cc.ravel())[1:]
orden = np.argsort(-sizes)
img = V.render(a)
k = int(sys.argv[2]) if len(sys.argv) > 2 else 14
H, W = idx.shape
rng = np.random.default_rng(3)
cols = rng.integers(60, 255, (n + 1, 3)).astype(np.uint8); cols[0] = (20, 20, 20)
mapa = cols[cc]
mapa[es_cont] = (0, 0, 0)
mapa[~m] = (16, 112, 161)
big = Image.fromarray(np.kron(mapa, np.ones((k, k, 1), np.uint8)))
dr = ImageDraw.Draw(big)
parts = np.asarray(a.parts); names = list(a.part_names)
for i in orden[:40]:
    ys, xs = np.nonzero(cc == i + 1)
    cy, cx = int(ys.mean()), int(xs.mean())
    dom = np.bincount(parts[cc == i + 1][parts[cc == i + 1] >= 0], minlength=len(names)).argmax()
    mc = a.palette[np.bincount(idx[cc == i + 1]).argmax()]
    print(f"  #{i+1:3d} celdas {sizes[i]:4d} x {xs.min():2d}–{xs.max():2d} y {ys.min():2d}–{ys.max():2d} parte {names[dom]:7s} color {mc}")
    dr.text((cx * k, cy * k), str(i + 1), fill=(255, 255, 255))
big.crop((0, 0, W * k, H * k)).save("/tmp/claude-0/s/066029360061/scratchpad/audit/piezas_%s.png" % nombre[:4])
