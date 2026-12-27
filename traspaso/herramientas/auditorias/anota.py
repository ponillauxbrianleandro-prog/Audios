import numpy as np
from PIL import Image, ImageDraw, ImageFont
REPO = "/home/user/Audios"; SP = "/tmp/claude-0/s/066029360061/scratchpad/audit"
ref = np.asarray(Image.open(f"{REPO}/kernel/tests/fixtures/refs_usuario/img2_realista_revolver.jpg").convert("RGB"))
mask = np.load(f"{SP}/mask_g3.npy"); rep = np.load(f"{SP}/img_g3.npy")
x0, x1, y0, y1, Z = 300, 620, 0, 408, 2
layer = np.where(mask[..., None], rep, 255).astype(np.uint8)
f = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 15)
boxes = [("A", (351, 181, 375, 279), (255, 0, 255)), ("B", (390, 23, 415, 64), (255, 0, 255)), ("C", (495, 129, 514, 188), (255, 0, 255)),
         ("D", (506, 276, 537, 407), (0, 200, 255)), ("E", (404, 76, 414, 92), (255, 200, 0)), ("F", (458, 76, 472, 93), (255, 200, 0)), ("G", (443, 13, 455, 24), (255, 200, 0))]
def prep(img):
    im = Image.fromarray(img[y0:y1, x0:x1]).resize(((x1 - x0) * Z, (y1 - y0) * Z), Image.LANCZOS); d = ImageDraw.Draw(im)
    for name, (a, b, c, e), col in boxes:
        d.rectangle([(a - x0) * Z - 3, (b - y0) * Z - 3, (c - x0) * Z + 3, (e - y0) * Z + 3], outline=col, width=2)
        d.text(((a - x0) * Z - 4, (b - y0) * Z - 20), name, fill=col, font=f)
    return im
L, R = prep(layer), prep(ref)
W, H = L.size; leg_h = 120; top = 30
sheet = Image.new("RGB", (W * 2 + 12, H + leg_h + top), (12, 12, 12)); sheet.paste(L, (0, top)); sheet.paste(R, (W + 12, top)); d = ImageDraw.Draw(sheet)
d.text((6, 6), "capa «personaje» de la réplica (sobre blanco)", fill=(255, 255, 255), font=f); d.text((W + 18, 6), "original", fill=(255, 255, 255), font=f)
lines = [("A, B, C", (255, 0, 255), "fondo (pared) que quedó DENTRO de la silueta medida: A ≈ 960 px, B ≈ 440 px, C ≈ 430 px"),
         ("D", (0, 200, 255), "franja clara (iluminada) del costado derecho del vestido, de 6–10 px de ancho, que quedó FUERA (≈ 1.100 px)"),
         ("E, F, G", (255, 200, 0), "manchas negras donde la silueta no llega (orejas y arriba del pelo): ΔE medio 27–31 en 16–30 px cada una")]
yy = H + top + 10
for tag, col, txt in lines:
    d.text((8, yy), tag, fill=col, font=f); d.text((90, yy), txt, fill=(235, 235, 235), font=f); yy += 30
sheet.save(f"{SP}/silueta_errores.png"); print(sheet.size)
