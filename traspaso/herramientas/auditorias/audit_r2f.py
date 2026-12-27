"""R2 (acde88e): ¿el contorno oscuro de A se aplica a las piezas nuevas? L media de las celdas del borde exterior de la silueta, por parte (A vs R2)."""
import sys
sys.path.insert(0, "/home/user/Audios/kernel")
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from kernel_ai.character.replica import seer
from kernel_ai.style import descriptores as D, vestir as V
REPO = "/home/user/Audios"
a = seer.see(np.asarray(Image.open(f"{REPO}/kernel/tests/fixtures/refs_usuario/img1_pixel_vaquera.jpg").convert("RGB"))); b, _ = V.vestir(a)
def borde(s):
    L = D._layer(s); lab = D._hex_lab(s.palette); m = L.idx >= 0
    # celdas del personaje con algún vecino 4 fuera de la silueta = borde exterior
    er = ndi.binary_erosion(m, structure=ndi.generate_binary_structure(2, 1), border_value=0)
    bd = m & ~er
    l = np.where(m, lab[np.maximum(L.idx, 0), 0], np.nan)
    return bd, l
for nombre, s in (("A", a), ("R2", b)):
    bd, l = borde(s)
    print(f"{nombre}: celdas de borde {int(bd.sum())} | L media {np.nanmean(l[bd]):.1f} | % con L<25: {100*np.mean(l[bd] < 25):.1f} | % con L<35: {100*np.mean(l[bd] < 35):.1f}")
    for nm in s.part_names:
        mp = bd & (s.parts == s.part_names.index(nm))
        if mp.sum() >= 12:
            print(f"     {nm:12s} borde {int(mp.sum()):4d} | L media {np.nanmean(l[mp]):5.1f} | %L<25 {100*np.mean(l[mp] < 25):5.1f}")
