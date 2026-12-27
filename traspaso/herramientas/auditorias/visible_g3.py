"""Qué ancho tiene la pincelada que da el color VISIBLE de cada píxel (réplica pintada G3) + SSIM de las regiones solo sobre el personaje + imagen de contorno para mirar."""
import gzip, json, sys
import numpy as np
from scipy import ndimage as ndi
from PIL import Image
sys.path.insert(0, "/home/user/Audios/kernel")
from kernel_ai.character.replica import paint, vector, pintado
from kernel_ai.character.replica import model as MM
REPO = "/home/user/Audios"; SP = "/tmp/claude-0/s/066029360061/scratchpad/audit"
M = MM.expand(json.load(gzip.open(f"{REPO}/demo/replica/img2_realista.replica.json.gz", "rt", encoding="utf-8")))
W, H = M["size"]
ref = np.asarray(Image.open(f"{REPO}/kernel/tests/fixtures/refs_usuario/img2_realista_revolver.jpg").convert("RGB"))
mask = np.load(f"{SP}/mask_g3.npy"); img = np.load(f"{SP}/img_g3.npy")
for lay in ("personaje", "escenario"):
    ss = [s for s in M["strokes"] if s["l"] == lay and s["t"] == "brush"]
    ss.sort(key=lambda s: (s.get("z", 0), paint.ORDER[s["st"]], s.get("o", 0)))
    cv = np.zeros((H, W, 3), np.float32)
    sil = [s for s in M["strokes"] if s["l"] == lay and s["t"] == "poly"]
    for s in sil:
        pal = M["palette"][int(s["c"])]; cv[vector.fill_rings(s["r"], W, H)] = (int(pal[1:3], 16), int(pal[3:5], 16), int(pal[5:7], 16))
    owner = np.full((H, W), -1, np.int32)
    wid = np.array([s["w"] / 10.0 for s in ss]); ln = np.array([s.get("a", 0) for s in ss], float)
    for i, s in enumerate(ss):
        box = paint.stroke_box(s, W, H)
        if box is None: continue
        y0, y1, x0, x1 = box
        before = cv[y0:y1, x0:x1].copy(); paint.stamp(cv, s)
        ch = np.abs(cv[y0:y1, x0:x1] - before).max(-1) > 2.0
        owner[y0:y1, x0:x1][ch] = i
    area = mask if lay == "personaje" else ~mask
    own = owner[area]; ok = own >= 0
    ww = wid[own[ok]]; ll = ln[own[ok]]
    print(f"== capa {lay}: píxeles con dueño {100 * ok.mean():.1f} % del área | pinceladas que dan color visible: {len(np.unique(own[ok]))} de {len(ss)}")
    for lim in (1.0, 1.5, 2.5, 5.0):
        print(f"   píxeles visibles cuyo color lo puso una pincelada de ancho ≤ {lim} px: {100 * (ww <= lim + 1e-6).mean():5.1f} %")
    print(f"   ≥ 8 px de ancho: {100 * (ww >= 8).mean():.1f} % | largo ≤ 4 px: {100 * (ll <= 4).mean():.1f} %  | ancho mediana del dueño: {np.median(ww):.1f} px")
# SSIM de las regiones SOLO sobre el personaje (caja ∩ máscara)
ga, gb = pintado._gray(img), pintado._gray(ref)
sk = json.load(open(f"{REPO}/kernel/tests/fixtures/refs_usuario/img2_realista_revolver.boceto.json"))
for name, (x0, y0, x1, y1) in sk["regiones"].items():
    m = np.zeros_like(mask); m[y0:y1, x0:x1] = True
    print(f"región {name:9s}: SSIM caja entera {pintado._ssim(ga, gb, m):.4f} | solo lo que es personaje {pintado._ssim(ga, gb, m & mask):.4f} ({int((m & mask).sum())} px) | solo lo que NO es personaje {pintado._ssim(ga, gb, m & ~mask):.4f}")
# imagen de contorno para ver la silueta medida sobre el original (zoom ×3 de la mitad de arriba y la de abajo del personaje)
bnd = mask & ~ndi.binary_erosion(mask)
over = ref.copy(); over[bnd] = (255, 0, 255)
def crop(x0, y0, x1, y1, z=3):
    return Image.fromarray(over[y0:y1, x0:x1]).resize(((x1 - x0) * z, (y1 - y0) * z), Image.NEAREST)
top = crop(330, 15, 540, 215); bot = crop(330, 205, 590, 408, 3)
top.save(f"{SP}/contorno_arriba.png"); bot.save(f"{SP}/contorno_abajo.png")
print("imágenes:", f"{SP}/contorno_arriba.png", f"{SP}/contorno_abajo.png")
