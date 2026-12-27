import sys
sys.path.insert(0, "/home/user/Audios/kernel")
import numpy as np, string
from pathlib import Path
from PIL import Image
from kernel_ai.character.replica import seer
from kernel_ai.style import descriptores as D
REF = Path("/home/user/Audios/kernel/tests/fixtures/refs_usuario")
nombre = sys.argv[1]
a = seer.see(np.asarray(Image.open(REF / nombre).convert("RGB")))
idx = D._layer(a).idx
cnt = np.bincount(idx[idx >= 0], minlength=len(a.palette))
orden = [int(i) for i in np.argsort(-cnt) if cnt[i] > 0]
letras = string.ascii_letters + string.digits
L = {i: letras[k] for k, i in enumerate(orden[: len(letras)])}
x0, x1, y0, y1 = (int(v) for v in sys.argv[2:6])
print("    " + "".join(str(x // 10 % 10) if x % 10 == 0 else " " for x in range(x0, x1)))
print("    " + "".join(str(x % 10) for x in range(x0, x1)))
for y in range(y0, y1):
    print(f"{y:3d} " + "".join("." if idx[y, x] < 0 else L.get(int(idx[y, x]), "?") for x in range(x0, x1)))
print()
print("leyenda (letra hex celdas):")
print("  ".join(f"{L[i]}={a.palette[i]}({cnt[i]})" for i in orden[:60] if i in L))
