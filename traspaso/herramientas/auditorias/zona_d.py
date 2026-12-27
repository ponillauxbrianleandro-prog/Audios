import json, sys, numpy as np, cv2
from scipy import ndimage as ndi
from PIL import Image
sys.path.insert(0, "/home/user/Audios/kernel")
from kernel_ai.character.replica import silueta
REPO = "/home/user/Audios"; SP = "/tmp/claude-0/s/066029360061/scratchpad/audit"
ref = np.asarray(Image.open(f"{REPO}/kernel/tests/fixtures/refs_usuario/img2_realista_revolver.jpg").convert("RGB")); mask = np.load(f"{SP}/mask_g3.npy"); rep = np.load(f"{SP}/img_g3.npy")
H, W = mask.shape
# fila por fila en la zona D: dónde está el borde derecho de la máscara y cómo cambia el color más allá
for y in (280, 310, 340, 370, 400):
    xs = np.nonzero(mask[y])[0]; xr = xs.max()
    row = ref[y].astype(int)
    seg = lambda a, b: tuple(int(v) for v in row[a:b].mean(0))
    print(f"y={y}: borde derecho de la máscara x={xr} | color 8..4 px adentro {seg(xr-8, xr-3)} | 1..4 px afuera {seg(xr+1, xr+5)} | 5..9 px afuera {seg(xr+5, xr+10)} | 12..20 px afuera {seg(min(W-1, xr+12), min(W, xr+20))}")
# recorte ampliado con el borde de la máscara
bnd = mask & ~ndi.binary_erosion(mask); ov = ref.copy(); ov[bnd] = (255, 0, 255)
x0, x1, y0, y1 = 480, 560, 270, 350
Image.fromarray(np.hstack([ref[y0:y1, x0:x1], np.full((y1 - y0, 4, 3), 255, np.uint8), ov[y0:y1, x0:x1]])).resize(((x1 - x0) * 2 * 6 + 24, (y1 - y0) * 6), Image.NEAREST).save(f"{SP}/zona_d.png")
