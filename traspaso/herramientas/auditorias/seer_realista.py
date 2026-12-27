import sys, json, time
sys.path.insert(0, "/home/user/Audios/kernel")
import numpy as np
from PIL import Image
from kernel_ai.character.replica import seer, silueta
p = "/home/user/Audios/kernel/tests/fixtures/refs_usuario/img2_realista_revolver"
u8 = np.asarray(Image.open(p + ".jpg").convert("RGB"))
sk = json.load(open(p + ".boceto.json"))
t = time.time()
mask, rep = silueta.refine(u8, sk)
print("silueta", rep, round(time.time() - t, 1), "s; bbox", [int(v) for v in (np.nonzero(mask.any(0))[0][[0, -1]].tolist() + np.nonzero(mask.any(1))[0][[0, -1]].tolist())])
t = time.time()
a = seer.see(u8, character_mask=mask)
print("seer ok", round(time.time() - t, 1), "s; paleta", len(a.palette), "notas", a.notes[:3] if hasattr(a, "notes") else None)
L = next(l for l in a.layers if l.name == "personaje")
print("cell", L.cell, "offset", L.offset, "char celdas", int((L.idx >= 0).sum()), "forma", L.idx.shape)
for i, n in enumerate(a.part_names):
    print(f"{n:8s}", int((a.parts == i).sum()))
# overlay de partes sobre la imagen
pal = {"head": (255, 80, 80), "torso": (80, 200, 80), "arm_l": (80, 120, 255), "arm_r": (255, 200, 60), "hand_l": (255, 120, 255), "hand_r": (60, 230, 230), "leg_l": (200, 160, 100), "leg_r": (140, 90, 200), "foot_l": (255, 255, 255), "foot_r": (0, 0, 0)}
ov = u8.astype(np.float32).copy()
Lp = a.parts
# a.parts está en la retícula del personaje (cell 1 ⇒ misma forma que la imagen, con gx0/gy0)
print("parts forma", a.parts.shape, "gx0 gy0", L.gx0, L.gy0)
H, W = a.parts.shape
for i, n in enumerate(a.part_names):
    m = (a.parts == i) & (L.idx >= 0)
    c = np.array(pal[n], np.float32)
    ov[L.gy0:L.gy0 + H, L.gx0:L.gx0 + W][m] = 0.45 * ov[L.gy0:L.gy0 + H, L.gx0:L.gx0 + W][m] + 0.55 * c
Image.fromarray(np.concatenate([u8, ov.astype(np.uint8)], 1)).save(sys.argv[1] if len(sys.argv) > 1 else "/tmp/x.png")
Image.fromarray((mask * 255).astype(np.uint8)).save((sys.argv[1] if len(sys.argv) > 1 else "/tmp/x.png").replace(".png", "_mask.png"))
