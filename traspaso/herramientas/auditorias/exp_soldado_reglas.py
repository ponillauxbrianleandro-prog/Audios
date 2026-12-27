import sys
sys.path.insert(0, "/home/user/Audios/kernel")
import numpy as np
from pathlib import Path
from PIL import Image
from scipy import ndimage as ndi
from kernel_ai.character.replica import seer
from kernel_ai.style import descriptores as D
from kernel_ai.style.cuerpo_filas import medir_seen
REF = Path("/home/user/Audios/kernel/tests/fixtures/refs_usuario")
a = seer.see(np.asarray(Image.open(REF / "img3_pixel_soldado_logo.jpg").convert("RGB")))
idx = D._layer(a).idx; m = idx >= 0
lab = D._hex_lab(a.palette)
c = medir_seen(a)
print("hitos", c.hitos, "eje", c.eje, "mira", c.mira)
print("filas por parte:", {n: c.filas_de(n) for n in a.part_names})
# croma OKLab y luminosidad por color
chroma = np.hypot(lab[:, 1], lab[:, 2]); L = lab[:, 0]
for i, h in enumerate(a.palette):
    pass
cnt = np.bincount(idx[m], minlength=len(a.palette))
print("colores con croma>=7 (OKLab×100):", [(a.palette[i], round(float(chroma[i]), 1), int(cnt[i])) for i in np.argsort(-chroma) if cnt[i] and chroma[i] >= 7][:14])
