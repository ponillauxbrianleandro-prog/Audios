import os, sys, tempfile
import numpy as np
from PIL import Image
sys.path.insert(0, "/home/user/Audios/kernel")
os.environ["KERNEL_HOME"] = tempfile.mkdtemp()
from kernel_ai.character.library import Library
from kernel_ai.server import characters as C
REFS = "/home/user/Audios/kernel/tests/fixtures/refs_usuario/"
nombre = "img2_realista_revolver.jpg"
lib = Library(); cid = lib.create("x")["id"]
lib.add_image(cid, open(REFS + nombre, "rb").read(), filename=nombre)
u8 = np.asarray(Image.open(REFS + nombre).convert("RGB"))
m = C._silueta_pintada(lib, cid, 1, u8.shape[:2])
o = (u8 * 0.35).astype(np.uint8); o[m] = (0.4 * u8[m] + 0.6 * np.array([255, 40, 40])).astype(np.uint8)
ys, xs = np.nonzero(m)
print("bbox", xs.min(), xs.max(), ys.min(), ys.max(), "area", int(m.sum()))
# componentes conexas
from scipy import ndimage as ndi
lab, n = ndi.label(m)
print("componentes", n, sorted([(int((lab == i).sum())) for i in range(1, n + 1)], reverse=True)[:6])
Image.fromarray(np.hstack([u8, o])).save(sys.argv[1])
np.save(sys.argv[1] + ".npy", m)
