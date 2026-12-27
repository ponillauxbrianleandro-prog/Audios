import sys
sys.path.insert(0, "/home/user/Audios/kernel")
import numpy as np
from pathlib import Path
from PIL import Image
from kernel_ai.character.replica import seer
from kernel_ai.style import descriptores as D
REF = Path("/home/user/Audios/kernel/tests/fixtures/refs_usuario")
nombre = sys.argv[1]
a = seer.see(np.asarray(Image.open(REF / nombre).convert("RGB")))
L = D._layer(a); idx = L.idx
pal = [tuple(int(h[i:i+2], 16) for i in (1, 3, 5)) for h in a.palette]
def clase(rgb):
    r, g, b = rgb
    mx, mn = max(rgb), min(rgb)
    v = mx; s = 0 if mx == 0 else (mx - mn) / mx
    if v < 60: return "#"                      # contorno / negro
    if s < 0.18:
        return "w" if v > 150 else ("g" if v > 95 else "d")   # claro / gris / gris oscuro
    # tono
    import colorsys
    h = colorsys.rgb_to_hsv(r/255, g/255, b/255)[0] * 360
    if h < 20 or h >= 340: return "R" if s > 0.55 else "b"
    if h < 45: return "b" if v < 150 else "o"                 # marrón / naranja-piel
    if h < 70: return "y"
    if h < 170: return "v"
    if h < 260: return "c"
    return "p"
H, W = idx.shape
x0, x1 = int(sys.argv[2]), int(sys.argv[3]); y0, y1 = int(sys.argv[4]), int(sys.argv[5])
print("    " + "".join(str(x // 10 % 10) if x % 10 == 0 else " " for x in range(x0, x1)))
print("    " + "".join(str(x % 10) for x in range(x0, x1)))
for y in range(y0, y1):
    print(f"{y:3d} " + "".join("." if idx[y, x] < 0 else clase(pal[idx[y, x]]) for x in range(x0, x1)))
print("claves: # negro/contorno  d gris oscuro  g gris  w claro  b marron  o naranja/piel  y amarillo/dorado  R rojo  v verde  c cian/azul  p violeta  . fondo")
