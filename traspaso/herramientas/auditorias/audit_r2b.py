"""Auditoría del Resultado 2 (commit 838f358/0d1aad9): regenero R2 con el código del hijo y lo mido con funciones propias."""
import sys, json, time
sys.path.insert(0, "/home/user/Audios/kernel"); sys.path.insert(0, "/tmp/claude-0/s/066029360061/scratchpad/audit")
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as ndi
import r2lib as L
from kernel_ai.character.replica import seer, paint, build
from kernel_ai.style import descriptores as D, vestir as V
REPO = "/home/user/Audios"; SPD = "/tmp/claude-0/s/066029360061/scratchpad/audit"
t0 = time.time()
uA = np.asarray(Image.open(f"{REPO}/kernel/tests/fixtures/refs_usuario/img1_pixel_vaquera.jpg").convert("RGB"))
uS = np.asarray(Image.open(f"{REPO}/kernel/tests/fixtures/refs_usuario/img3_pixel_soldado_logo.jpg").convert("RGB"))
a = seer.see(uA); o2 = seer.see(uS)
b, info = V.vestir(a)
print(f"vestir: {time.time()-t0:.1f}s | claves de info: {list(info)}")
LA, LB = D._layer(a), D._layer(b)
print("capas: A idx", LA.idx.shape, "| B idx", LB.idx.shape, "| celdas personaje A", int((LA.idx >= 0).sum()), "B", int((LB.idx >= 0).sum()), "| paleta A", len(a.palette), "B", len(b.palette))
imgA, imgB = V.render(a), V.render(b)
print("render A", imgA.shape, "B", imgB.shape)
Image.fromarray(imgA).save(f"{SPD}/r2_A_render.png"); Image.fromarray(imgB).save(f"{SPD}/r2_B_render.png")
np.save(f"{SPD}/r2_idxA.npy", LA.idx); np.save(f"{SPD}/r2_idxB.npy", LB.idx)
json.dump({"palA": list(a.palette), "palB": list(b.palette)}, open(f"{SPD}/r2_pal.json", "w"))
