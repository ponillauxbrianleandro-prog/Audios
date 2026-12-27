import sys
sys.path.insert(0, "/home/user/Audios/kernel")
import numpy as np
from pathlib import Path
from PIL import Image
from kernel_ai.character.replica import seer
from kernel_ai.character.solid import observadas as O
from kernel_ai.style import descriptores as D
REF = Path("/home/user/Audios/kernel/tests/fixtures/refs_usuario")
a = seer.see(np.asarray(Image.open(REF / "img3_pixel_soldado_logo.jpg").convert("RGB")))
idx = D._layer(a).idx; H, W = idx.shape
lab = np.asarray(D._hex_lab(a.palette))
cont, _ = O.contorno_de(idx, lab)
T = {
 "casco": [(3,22,30),(4,20,31),(5,19,33),(6,19,34),(7,18,34),(8,18,35),(9,18,35),(10,18,35),(11,17,25),(11,34,35)],
 "bolsillo": [(38,35,35),(39,35,37),(40,35,38),(41,35,38),(42,36,38),(43,36,37),(44,35,37),(45,35,37)],
 "rodilleras": [(48,18,20),(49,18,20),(50,18,20),(48,31,33),(49,32,33),(50,32,34)],
 "fusil": [(30,18,27),(31,8,9),(31,11,27),(32,8,9),(32,11,15),(32,18,22),(32,25,27),(33,3,3),(33,8,9),(33,11,12),(33,15,26),(34,18,22),(35,19,22),(36,19,22),(37,19,22),(38,19,22)],
}
def masc(sp):
    mk = np.zeros((H, W), bool)
    for y, x0, x1 in sp: mk[y, x0:x1 + 1] = True
    return mk
r = O.observar(a)
for n, sp in T.items():
    t = masc(sp)
    p = r["prendas"].get(n)
    if p is None:
        print(n, "NO DETECTADA"); continue
    pi = p & ~cont
    if n == "fusil":
        pi = pi & (np.arange(W)[None, :] <= 27)
    inter = (pi & t).sum(); uni = (pi | t).sum()
    print(f"{n:11s} anotadas {int(t.sum()):3d} detectadas(interior) {int(pi.sum()):3d} IoU {inter/uni:.3f}   solo anotadas: {int((t & ~pi).sum())}  solo detectadas: {int((pi & ~t).sum())}")
    ys, xs = np.nonzero(t & ~pi); 
    if len(ys): print("    faltan:", [(int(x), int(y)) for y, x in zip(ys, xs)][:20])
    ys, xs = np.nonzero(pi & ~t)
    if len(ys): print("    sobran:", [(int(x), int(y)) for y, x in zip(ys, xs)][:30])
