import sys, json, time
sys.path.insert(0, "/home/user/Audios/kernel")
import numpy as np
from PIL import Image
from kernel_ai.character.replica import extras, silueta
d = "/home/user/Audios/kernel/tests/fixtures/refs_usuario/img2_realista_revolver"
u8 = np.asarray(Image.open(d + ".jpg").convert("RGB"))
sk = json.load(open(d + ".boceto.json"))
mask, _ = silueta.refine(u8, sk)
out = sys.argv[1]
t = time.time()
r = extras.solido(d + ".jpg", out, None, mask=mask, sketch=sk)
print("hecho", r.get("hecho"), "motivo", r.get("motivo"), "t", round(time.time() - t), "s")
if r.get("hecho"):
    print("iou", r["iou_frente_vs_2d"], "prendas", r["prendas"], "partes", r["partes_medidas"])
    print("choques", json.dumps({k: {kk: vv for kk, vv in v.items()} for k, v in r["choques"].items()}, ensure_ascii=False)[:900])
    print("barrido", r["barrido_de_poses"], "texturas incompletas", r["texturas_incompletas"], "inferidas", r["inferidas_bajo_ropa"])
