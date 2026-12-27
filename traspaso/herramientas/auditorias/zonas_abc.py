import numpy as np
from scipy import ndimage as ndi
from PIL import Image, ImageDraw, ImageFont
REPO = "/home/user/Audios"; SP = "/tmp/claude-0/s/066029360061/scratchpad/audit"
ref = np.asarray(Image.open(f"{REPO}/kernel/tests/fixtures/refs_usuario/img2_realista_revolver.jpg").convert("RGB")); mask = np.load(f"{SP}/mask_g3.npy")
bnd = mask & ~ndi.binary_erosion(mask); ov = ref.copy(); ov[bnd] = (255, 0, 255)
f = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 14)
def pan(name, x0, x1, y0, y1, z):
    a = Image.fromarray(ref[y0:y1, x0:x1]).resize(((x1 - x0) * z, (y1 - y0) * z), Image.LANCZOS)
    b = Image.fromarray(ov[y0:y1, x0:x1]).resize(((x1 - x0) * z, (y1 - y0) * z), Image.NEAREST)
    w, h = a.size; im = Image.new("RGB", (w * 2 + 6, h + 22), (12, 12, 12)); im.paste(a, (0, 22)); im.paste(b, (w + 6, 22)); ImageDraw.Draw(im).text((4, 3), name, fill=(255, 255, 255), font=f); return im
ps = [pan("A: pared adentro (x 335–395, y 170–290)", 335, 395, 170, 290, 4), pan("B: pared adentro (x 380–430, y 10–75)", 380, 430, 10, 75, 4), pan("C: pared adentro (x 480–530, y 120–200)", 480, 530, 120, 200, 4), pan("D: borde claro del vestido afuera (x 480–560, y 270–350)", 480, 560, 270, 350, 4)]
r1 = ps[:2]; r2 = ps[2:]
Wt = max(sum(p.size[0] for p in r) + 12 for r in (r1, r2)); h1 = max(p.size[1] for p in r1); h2 = max(p.size[1] for p in r2)
sh = Image.new("RGB", (Wt, h1 + h2 + 12), (12, 12, 12)); x = 0
for p in r1: sh.paste(p, (x, 0)); x += p.size[0] + 12
x = 0
for p in r2: sh.paste(p, (x, h1 + 12)); x += p.size[0] + 12
sh.save(f"{SP}/zonas_abc.png"); print(sh.size)
