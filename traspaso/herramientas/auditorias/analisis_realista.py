"""¿Qué partes del cuerpo da el esqueleto de la app (MoveNet + parsing.parts_map) sobre la realista, comparado con las de seer?"""
import os, sys, json, tempfile, time
import numpy as np
from PIL import Image
sys.path.insert(0, "/home/user/Audios/kernel")
tmp = tempfile.mkdtemp()
os.environ["KERNEL_HOME"] = tmp
from kernel_ai.character.library import Library
from kernel_ai.character import parsing
from kernel_ai.character.replica import seer

REFS = "/home/user/Audios/kernel/tests/fixtures/refs_usuario/"
nombre = sys.argv[1] if len(sys.argv) > 1 else "img2_realista_revolver.jpg"
lib = Library()
cid = lib.create("x")["id"]
lib.add_image(cid, open(REFS + nombre, "rb").read(), filename=nombre)
t = time.time()
a = lib.analysis(cid, 1, 1024)
print("analisis", round(time.time() - t, 1), "s | view", a.view, "| fuente joints", set(a.joints_source.values()), "| mask", a.mask.shape, round(float((a.mask > 0.5).mean()), 3))
J = a.joints
print({k: [round(float(v[0])), round(float(v[1]))] for k, v in J.items()})
m = a.mask > 0.5
parts, names = parsing.parts_map(a.mask, J)
tot = float((parts >= 0).sum())
fr = {n: round(float((parts == i).sum()) / tot, 4) for i, n in enumerate(names)}
print("parts_map (esqueleto):", fr)
# seer con la misma silueta, a ese tamaño
u8 = np.asarray(Image.fromarray((a.rgb if a.rgb.dtype == np.uint8 else (a.rgb * 255).astype(np.uint8))).convert("RGB"))
seen = seer.see(u8, character_mask=m, grid_hint={"cell": 1, "offset": (0, 0)})
tot2 = float((seen.parts >= 0).sum())
print("seer (heurística):    ", {n: round(float((seen.parts == i).sum()) / tot2, 4) for i, n in enumerate(seen.part_names)})
# imagen coloreada por partes, para ver
pal = np.array([[230, 60, 60], [60, 160, 230], [90, 200, 90], [230, 200, 60], [180, 90, 220], [60, 220, 200], [250, 140, 40], [140, 140, 250], [200, 200, 200], [120, 80, 40]], np.uint8)
def col(p):
    o = (u8 * 0.35).astype(np.uint8)
    o[p >= 0] = (0.35 * u8[p >= 0] + 0.65 * pal[p[p >= 0]]).astype(np.uint8)
    return o
Image.fromarray(np.hstack([col(parts), col(seen.parts)])).save(f"{os.path.dirname(__file__)}/partes_{nombre.split('.')[0]}.png")
print(names)
