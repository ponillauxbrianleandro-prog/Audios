import sys, numpy as np
from scipy import ndimage as ndi
from PIL import Image
sys.path.insert(0, "/home/user/Audios/kernel")
from kernel_ai.character.replica import seer
REPO = "/home/user/Audios"; SP = "/tmp/claude-0/s/066029360061/scratchpad/audit"
ref = np.asarray(Image.open(f"{REPO}/kernel/tests/fixtures/refs_usuario/img2_realista_revolver.jpg").convert("RGB"))
mask = np.load(f"{SP}/mask_g3.npy"); rep = np.load(f"{SP}/img_g3.npy")
de = np.linalg.norm(seer.to_lab100(rep) - seer.to_lab100(ref), axis=2)
print(f"píxeles con ΔE > 6: {int((de > 6).sum())} ({100*(de>6).mean():.2f} % de la imagen); > 10: {int((de > 10).sum())}; > 20: {int((de > 20).sum())}")
bnd = mask & ~ndi.binary_erosion(mask, iterations=3); near = ndi.binary_dilation(mask, iterations=3) & ~mask
print(f"de los píxeles con ΔE>10: {100*((de>10)&bnd).sum()/max(1,(de>10).sum()):.0f} % están a ≤3 px adentro del borde de la máscara, {100*((de>10)&near).sum()/max(1,(de>10).sum()):.0f} % a ≤3 px afuera; {100*((de>10)&~(bnd|near)).sum()/max(1,(de>10).sum()):.0f} % en el resto")
m = ndi.binary_opening(de > 8, iterations=1)
lab, n = ndi.label(ndi.binary_dilation(m, iterations=2))
areas = ndi.sum(m, lab, range(1, n + 1)); order = np.argsort(areas)[::-1][:10]
print("peores manchas (ΔE>8) — bbox x0–x1, y0–y1 | px | ΔE medio | dentro/borde/afuera de la máscara")
for i in order:
    sel = (lab == i + 1) & m; ys, xs = np.nonzero(sel)
    print(f"  x {xs.min():3d}–{xs.max():3d}, y {ys.min():3d}–{ys.max():3d} | {int(sel.sum()):4d} px | {de[sel].mean():5.1f} | {100*mask[sel].mean():3.0f} % dentro, {100*(bnd[sel]).mean():3.0f} % en el borde")
