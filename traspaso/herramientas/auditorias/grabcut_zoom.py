import sys, json
import numpy as np, cv2
from scipy import ndimage as ndi
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, "/home/user/Audios/kernel")
from kernel_ai.character.replica import silueta
REPO = "/home/user/Audios"; SP = "/tmp/claude-0/s/066029360061/scratchpad/audit"
ref = np.asarray(Image.open(f"{REPO}/kernel/tests/fixtures/refs_usuario/img2_realista_revolver.jpg").convert("RGB"))
mask = np.load(f"{SP}/mask_g3.npy"); rep = np.load(f"{SP}/img_g3.npy")
H, W = mask.shape
sk = json.load(open(f"{REPO}/kernel/tests/fixtures/refs_usuario/img2_realista_revolver.boceto.json"))
skm = silueta.sketch_mask(sk, (W, H)); forced = silueta.sketch_mask(sk.get("seguro", {}), (W, H))
gc = np.full((H, W), cv2.GC_BGD, np.uint8)
gc[ndi.binary_dilation(skm | forced, iterations=10)] = cv2.GC_PR_BGD
gc[skm] = cv2.GC_PR_FGD
gc[ndi.binary_erosion(skm, iterations=6) | forced] = cv2.GC_FGD
bgd = np.zeros((1, 65), np.float64); fgd = np.zeros((1, 65), np.float64)
cv2.grabCut(cv2.cvtColor(ref, cv2.COLOR_RGB2BGR), gc, None, bgd, fgd, 8, cv2.GC_INIT_WITH_MASK)
g = (gc == cv2.GC_FGD) | (gc == cv2.GC_PR_FGD)
iou = lambda a, b: float((a & b).sum() / (a | b).sum())
print(f"boceto a ojo (el del hijo) vs máscara medida: IoU {iou(skm, mask):.4f}  (el hijo informa 0.9108)")
print(f"máscara medida vs GrabCut (OpenCV, arrancando del MISMO boceto): IoU {iou(mask, g):.4f} | solo medida {int((mask & ~g).sum())} px | solo GrabCut {int((g & ~mask).sum())} px | medida {int(mask.sum())} px")
d = mask ^ g
lab, n = ndi.label(ndi.binary_opening(d, iterations=2))
sizes = ndi.sum(d, lab, range(1, n + 1)); order = np.argsort(sizes)[::-1][:6]
for i in order:
    ys, xs = np.nonzero(lab == i + 1); print(f"   zona de desacuerdo ≥ {int(sizes[i])} px en x {xs.min()}–{xs.max()}, y {ys.min()}–{ys.max()}  ({'solo medida' if mask[ys[0], xs[0]] else 'solo GrabCut'})")
ov = ref.copy().astype(np.float32)
ov[mask & ~g] = 0.45 * ov[mask & ~g] + 0.55 * np.array([255, 0, 255]); ov[g & ~mask] = 0.45 * ov[g & ~mask] + 0.55 * np.array([0, 255, 255])
Image.fromarray(ov.astype(np.uint8)[10:408, 300:620]).resize((320 * 2, 398 * 2), Image.NEAREST).save(f"{SP}/desacuerdo_silueta.png")
# zooms originales | réplica | diferencia ×4
def panel(box, z):
    x0, y0, x1, y1 = box
    a = Image.fromarray(ref[y0:y1, x0:x1]).resize(((x1 - x0) * z, (y1 - y0) * z), Image.LANCZOS)
    b = Image.fromarray(rep[y0:y1, x0:x1]).resize(((x1 - x0) * z, (y1 - y0) * z), Image.LANCZOS)
    dd = np.clip(np.abs(rep[y0:y1, x0:x1].astype(int) - ref[y0:y1, x0:x1].astype(int)) * 4, 0, 255).astype(np.uint8)
    c = Image.fromarray(dd).resize(((x1 - x0) * z, (y1 - y0) * z), Image.NEAREST)
    w, h = a.size; out = Image.new("RGB", (w * 3 + 20, h), (20, 20, 20)); out.paste(a, (0, 0)); out.paste(b, (w + 10, 0)); out.paste(c, (2 * w + 20, 0)); return out
rows = [("cara", panel((395, 18, 485, 108), 5)), ("manos y revólver", panel((340, 36, 430, 166), 4)), ("vestido (textura)", panel((418, 190, 538, 280), 4))]
Wt = max(r.size[0] for _, r in rows); Ht = sum(r.size[1] + 26 for _, r in rows)
sheet = Image.new("RGB", (Wt, Ht), (10, 10, 10)); dr = ImageDraw.Draw(sheet); y = 0; ft = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 15)
for name, im in rows:
    dr.text((6, y + 6), f"{name}:  original | réplica de Kernel | diferencia ×4", fill=(230, 230, 230), font=ft); sheet.paste(im, (0, y + 26)); y += im.size[1] + 26
sheet.save(f"{SP}/zoom_original_replica_diferencia.png"); print("zoom:", sheet.size)
