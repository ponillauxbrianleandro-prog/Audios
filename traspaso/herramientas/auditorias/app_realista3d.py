"""El 3D de la realista por el camino de la APP (sin boceto): silueta del análisis (_silueta_pintada) + extras.solido(mask=)."""
import os, sys, json, tempfile, time, shutil
import numpy as np
from PIL import Image
sys.path.insert(0, "/home/user/Audios/kernel")
tmp = tempfile.mkdtemp()
os.environ["KERNEL_HOME"] = tmp
from kernel_ai.character.library import Library
from kernel_ai.server import characters as C
from kernel_ai.character.replica import extras

REFS = "/home/user/Audios/kernel/tests/fixtures/refs_usuario/"
nombre = "img2_realista_revolver.jpg"
out = sys.argv[1]
lib = Library()
cid = lib.create("x")["id"]
lib.add_image(cid, open(REFS + nombre, "rb").read(), filename=nombre)
img = Image.open(REFS + nombre).convert("RGB")
u8 = np.asarray(img)
t = time.time()
mask = C._silueta_pintada(lib, cid, 1, u8.shape[:2])
print("silueta", round(time.time() - t, 1), "s", mask.shape, round(float(mask.mean()), 3))
os.makedirs(out, exist_ok=True)
t = time.time()
r = extras.solido(REFS + nombre, out, os.path.join(tmp, "trab"), mask=mask, progreso=lambda *a, **k: None)
print("solido", round(time.time() - t, 1), "s")
print(json.dumps({k: r[k] for k in r if k in ("hecho", "motivo", "iou_frente_vs_2d", "prendas", "partes_medidas", "huesos_bloqueados", "poses_probadas", "barrido_de_poses", "choques", "imagen", "inferidas_bajo_ropa")}, ensure_ascii=False, default=str)[:2500])
for f in sorted(os.listdir(out)):
    print(f, os.path.getsize(os.path.join(out, f)))
