import sys, json, time
sys.path.insert(0, "/home/user/Audios/kernel")
import numpy as np
from PIL import Image
from kernel_ai.character.replica import seer, silueta
from kernel_ai.character.solid import capas, pintadas
from kernel_ai.character import mesh3d
d = "/home/user/Audios/kernel/tests/fixtures/refs_usuario/img2_realista_revolver"
u8 = np.asarray(Image.open(d + ".jpg").convert("RGB"))
sk = json.load(open(d + ".boceto.json"))
mask, _ = silueta.refine(u8, sk)
t = time.time()
a = seer.see(u8, character_mask=mask, grid_hint={"cell": 1, "offset": (0, 0)}); print("seer", round(time.time() - t, 1))
pr, info = pintadas.ropa_de_boceto(sk, mask); print(info["celdas"], info["de_boceto"])
t = time.time()
m, ex = capas.construir(a, prendas=pr, rgb=u8); print("construir", round(time.time() - t, 1), "s; piezas", len(m.parts))
for p in m.parts:
    i = ex["piezas"].get(p.name, {})
    print(f"  {p.name:22s} {i.get('tipo','?'):7s} celdas {i.get('celdas')}  cuelga_de {i.get('cuelga_de')} cubre {i.get('cubre')}")
# cuánto del hueso queda bajo el abrigo
for h in ("thigh_L", "shin_L", "thigh_R", "shin_R", "upperarm_L", "forearm_L", "upperarm_R", "forearm_R", "torso", "head"):
    mh = ex["_masks"][h]; ab = ex["_masks"].get("abrigo")
    print(h, int(mh.sum()), "bajo el abrigo:", round(float((mh & ab).sum() / max(1, mh.sum())), 2) if ab is not None else None)
for nom, dd in {"brazos": {"upperarm_L": 25, "forearm_L": 15}, "inclinado": {"torso": 12, "head": -8}, "brazo_R": {"upperarm_R": -30, "forearm_R": 20}}.items():
    t = time.time()
    T = capas.matrices(m, capas.pose_relativa(m, dd), ex)
    T2, inf = capas.resolver(m, T, ex)
    pen = capas.penetraciones(m, T, ex); pen2 = capas.penetraciones(m, T2, ex)
    print(nom, "antes", pen["atraviesa"], pen["invade"], "tras empuje", pen2["total"], "sin_resolver", inf["sin_resolver"], round(time.time() - t, 1), "s")
