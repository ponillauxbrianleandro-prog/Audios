import sys, json, time
sys.path.insert(0, "/home/user/Audios/kernel")
import numpy as np
from pathlib import Path
from PIL import Image
from kernel_ai.character.replica import seer
from kernel_ai.character.solid import capas
from kernel_ai.character import mesh3d
from kernel_ai.style import armario_filas as AF, descriptores as D
REF = Path("/home/user/Audios/kernel/tests/fixtures/refs_usuario")
a = seer.see(np.asarray(Image.open(REF / "img3_pixel_soldado_logo.jpg").convert("RGB")))
b, info = AF.vestir_filas(a)
b3, prendas = AF.para_3d(a, b, info)
mb = D._layer(b3).idx >= 0
names = list(b3.part_names)
lab = np.asarray(b3.parts)
cubiertas = np.zeros(mb.shape, bool)
for n in names: cubiertas |= (lab == names.index(n))
for m in prendas.values(): cubiertas |= m
print("celdas pintadas", int(mb.sum()), "sin etiqueta y sin prenda:", int((mb & ~cubiertas).sum()), "| prendas:", {k: int(v.sum()) for k, v in prendas.items()})
t0 = time.time()
m, ex = capas.construir(b3, prendas=prendas)
print("construir en %.1f s" % (time.time() - t0), "| piezas:", len(m.parts), "| inferidas bajo la ropa:", ex["inferidas_bajo_ropa"])
for k, v in ex["piezas"].items():
    if v["tipo"] == "ropa": print("  ", k, {kk: vv for kk, vv in v.items() if kk in ("celdas", "sobre_el_cuerpo", "cuelga_de", "cubre")})
H, W = mb.shape
T0 = capas.matrices(m, capas.pose_relativa(m, {}), ex)
rgb0, al0 = mesh3d.render(m, T0, size=(W, H), offset=(0, 0), yaw=0.0, mode="3d2d", supersample=2)
iou = float(((al0 > .5) & mb).sum() / max(1, ((al0 > .5) | mb).sum()))
print("IoU del frente 3D contra la grilla 2D:", round(iou, 4))
bg = np.array([70, 72, 92], np.uint8)
marcos = []
for nom, yaw in (("frente", 0.0), ("tres_cuartos", 35.0), ("costado", 90.0), ("espalda", 180.0)):
    r, al = mesh3d.render(m, T0, size=(W, H), offset=(0, 0), yaw=yaw, mode="3d2d", supersample=2)
    marcos.append((r * 255 * al[..., None] + bg * (1 - al[..., None])).astype(np.uint8))
poses = {"reposo": {}, "paso": {"thigh_L": 20, "shin_L": -15, "thigh_R": -20, "upperarm_L": 25, "forearm_L": 15}, "inclinado": {"torso": 12, "head": -8}}
for nom, d in poses.items():
    T = capas.matrices(m, capas.pose_relativa(m, d), ex)
    T2, inf = capas.resolver(m, T, ex)
    pen0, pen = capas.penetraciones(m, T, ex), capas.penetraciones(m, T2, ex)
    print(f"pose {nom:10s} atraviesa {pen0['atraviesa']} invade antes {pen0['invade']} → restante tras empuje {pen['total']} sin_resolver {inf['sin_resolver']}")
    if nom != "reposo":
        r, al = mesh3d.render(m, T2, size=(W, H), offset=(0, 0), yaw=25.0, mode="3d2d", supersample=2)
        marcos.append((r * 255 * al[..., None] + bg * (1 - al[..., None])).astype(np.uint8))
Image.fromarray(np.kron(np.concatenate(marcos, 1), np.ones((4, 4, 1), np.uint8))).save("/tmp/claude-0/s/066029360061/scratchpad/audit/filas_3d.png")
rep = capas.informe(m, ex)
print("texturas incompletas:", capas.texturas_incompletas(rep))
bar = capas.barrido_de_poses(m, ex, 30)
print("barrido de 30 poses:", {k: v for k, v in bar.items() if k != "malas"})
