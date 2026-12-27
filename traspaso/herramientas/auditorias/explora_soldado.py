import sys
sys.path.insert(0, "/home/user/Audios/kernel")
import numpy as np
from PIL import Image
from kernel_ai.character.replica import seer
from kernel_ai.style import descriptores as D, vestir as V
for nombre, f in (("soldado", "img3_pixel_soldado_logo.jpg"), ("vaquera", "img1_pixel_vaquera.jpg")):
    a = seer.see(np.asarray(Image.open(f"kernel/tests/fixtures/refs_usuario/{f}").convert("RGB")))
    L = D._layer(a); idx = L.idx; parts = a.parts
    m = idx >= 0
    ys, xs = np.nonzero(m)
    print("=====", nombre, "retícula", idx.shape, "bbox x", xs.min(), xs.max(), "y", ys.min(), ys.max(), "H", ys.max() - ys.min() + 1, "W", xs.max() - xs.min() + 1)
    print("partes:", a.part_names)
    for i, n in enumerate(a.part_names):
        s = (parts == i) & m
        if s.any():
            yy, xx = np.nonzero(s)
            print(f"  {n:8s} celdas {s.sum():4d} filas {yy.min():3d}-{yy.max():3d} (span {yy.max()-yy.min()+1:3d})  x {xx.min():3d}-{xx.max():3d}")
    if nombre == "soldado":
        print("fila: [xmin,xmax] silueta | head | torso | arm_l | arm_r | leg_l | leg_r")
        for y in range(ys.min(), ys.max() + 1):
            row = []
            for n in ("head", "torso", "arm_l", "arm_r", "leg_l", "leg_r", "hand_l", "hand_r", "foot_l", "foot_r"):
                if n not in a.part_names: continue
                s = (parts == a.part_names.index(n)) & m
                xx = np.nonzero(s[y])[0]
                row.append(f"{n[:5]}:{xx.min()}-{xx.max()}" if len(xx) else f"{n[:5]}:--")
            xx = np.nonzero(m[y])[0]
            print(f"{y:3d} [{xx.min():2d},{xx.max():2d}] " + " ".join(row))
