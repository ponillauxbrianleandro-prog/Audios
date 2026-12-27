import sys
sys.path.insert(0, "/home/user/Audios/kernel")
import numpy as np
from pathlib import Path
from PIL import Image, ImageDraw
from kernel_ai.character.replica import seer
from kernel_ai.character.solid import observadas as O
from kernel_ai.style import descriptores as D, vestir as V
REF = Path("/home/user/Audios/kernel/tests/fixtures/refs_usuario")
nombre = sys.argv[1]; k = int(sys.argv[2])
a = seer.see(np.asarray(Image.open(REF / nombre).convert("RGB")))
r = O.observar(a)
print("contorno:", r["contorno"], "| regiones:", r["regiones"], "| frente:", r["frente"])
for n in r["notas"]:
    print(" -", n)
for n, mk in r["prendas"].items():
    ys, xs = np.nonzero(mk)
    print(f"   {n:10s} {int(mk.sum()):4d} celdas  y {ys.min()}–{ys.max()}  x {xs.min()}–{xs.max()}")
img = V.render(a).copy()
col = {"casco": (255, 60, 60), "sombrero": (255, 60, 60), "fusil": (60, 255, 60), "bolsillo": (255, 230, 0), "rodilleras": (60, 160, 255), "botas": (200, 120, 40), "cinturon": (255, 130, 200), "pantalon": (150, 60, 220), "chaleco": (0, 220, 220)}
over = img.copy().astype(np.float64)
for n, mk in r["prendas"].items():
    over[mk] = 0.45 * over[mk] + 0.55 * np.array(col.get(n, (255, 0, 255)))
m = D._layer(a).idx >= 0
ys, xs = np.nonzero(m)
sl = (slice(max(0, ys.min() - 1), ys.max() + 2), slice(max(0, xs.min() - 1), xs.max() + 2))
A = np.kron(img[sl], np.ones((k, k, 1), np.uint8)); B = np.kron(over[sl].astype(np.uint8), np.ones((k, k, 1), np.uint8))
Image.fromarray(np.concatenate([A, B], 1)).save(f"/tmp/claude-0/s/066029360061/scratchpad/audit/observadas_{nombre[:4]}.png")
