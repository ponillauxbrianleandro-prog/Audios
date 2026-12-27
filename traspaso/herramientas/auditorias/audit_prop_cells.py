import sys
sys.path.insert(0, "/home/user/Audios/kernel")
import numpy as np
from PIL import Image
from kernel_ai.character.replica import seer
from kernel_ai.style import vestir as V, proporciones as P
R = "/home/user/Audios/kernel/tests/fixtures/refs_usuario/"
for nom, f in (("vaquera", "img1_pixel_vaquera.jpg"), ("soldado", "img3_pixel_soldado_logo.jpg")):
    try:
        a = seer.see(np.asarray(Image.open(R + f).convert("RGB")))
    except Exception as e:
        print(nom, "no se pudo abrir:", repr(e)[:150]); continue
    mask, parts, names = V.cuerpo_para_proporciones(a)
    v = P.vector(mask, parts, names)
    ys, xs = np.nonzero(mask); H = ys.max() - ys.min() + 1; W = xs.max() - xs.min() + 1
    def span(n):
        sel = (parts == names.index(n)) & mask
        r = np.nonzero(sel)[0]; return int(r.max() - r.min() + 1)
    hd, tr = span("head"), span("torso")
    top = ys.min() + hd; row = np.nonzero(mask[min(mask.shape[0]-1, top + max(1, int(0.03 * H)))])[0]
    sh = int(row.max() - row.min() + 1)
    print(f"{nom}: alto {H} celdas, ancho {W}, cabeza {hd}, torso {tr}, hombros(fila del cuello) {sh}, piernas {max(span('leg_l'), span('leg_r'))}")
    print(f"   1 celda en cada magnitud = alto:{100/H:.1f} % · ancho:{100/W:.1f} % · cabeza:{100/hd:.1f} % · torso:{100/tr:.1f} % · hombros:{100/sh:.1f} %  (la tolerancia del Resultado 2 es 4 %)")
