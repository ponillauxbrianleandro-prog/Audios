import sys
sys.path.insert(0, "/home/user/Audios/kernel")
import numpy as np
from pathlib import Path
from PIL import Image, ImageDraw
from kernel_ai.character.replica import seer
from kernel_ai.style import descriptores as D, vestir as V
REF = Path("/home/user/Audios/kernel/tests/fixtures/refs_usuario")
a = seer.see(np.asarray(Image.open(REF / "img1_pixel_vaquera.jpg").convert("RGB")))
img = V.render(a)
idx = D._layer(a).idx
ys, xs = np.nonzero(idx >= 0)
y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
print("bbox", y0, y1, x0, x1, "H", y1 - y0, "W", x1 - x0, "paleta", len(a.palette))
k = 5
crop = img[y0:y1, x0:x1]
big = Image.fromarray(np.kron(crop, np.ones((k, k, 1), np.uint8)))
dr = ImageDraw.Draw(big)
for y in range(y0, y1, 10):
    dr.line([(0, (y - y0) * k), (big.width, (y - y0) * k)], fill=(255, 255, 255) if y % 50 == 0 else (120, 120, 120), width=1)
    dr.text((2, (y - y0) * k + 1), str(y), fill=(255, 255, 0))
for x in range(x0 - x0 % 10 + 10, x1, 10):
    dr.line([((x - x0) * k, 0), ((x - x0) * k, big.height)], fill=(255, 255, 255) if x % 50 == 0 else (120, 120, 120), width=1)
    dr.text(((x - x0) * k + 1, 2), str(x), fill=(255, 255, 0))
big.save("/tmp/claude-0/s/066029360061/scratchpad/audit/vaquera_k5.png")
print(big.size)
cnt = np.bincount(idx[idx >= 0], minlength=len(a.palette))
print(" ".join(f"{h}({c})" for h, c in sorted(zip(a.palette, cnt), key=lambda t: -t[1])[:42]))
print(a.part_names)
