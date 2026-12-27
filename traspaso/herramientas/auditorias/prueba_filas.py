import sys, json, time
sys.path.insert(0, "/home/user/Audios/kernel"); sys.path.insert(0, "/tmp/claude-0/s/066029360061/scratchpad/audit")
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
import r2lib as L
from kernel_ai.character.replica import seer
from kernel_ai.style import descriptores as D, vestir as V, armario_filas as AF, cuerpo_filas as CF
REPO = "/home/user/Audios"; SPD = "/tmp/claude-0/s/066029360061/scratchpad/audit"
nombre = sys.argv[1] if len(sys.argv) > 1 else "soldado"
f = {"soldado": "img3_pixel_soldado_logo.jpg", "vaquera": "img1_pixel_vaquera.jpg"}[nombre]
a = seer.see(np.asarray(Image.open(f"{REPO}/kernel/tests/fixtures/refs_usuario/{f}").convert("RGB")))
t = time.time()
b, info = AF.vestir_filas(a)
print("t", round(time.time() - t, 1), "s")
print({k: v for k, v in info.items() if k not in ("mascaras_de_prendas",)})
mA, mB = D._layer(a).idx >= 0, D._layer(b).idx >= 0
print("IoU", round(L.iou(mA, mB), 4), "| celdas A", int(mA.sum()), "B", int(mB.sum()))
from kernel_ai.style import proporciones as P
va = P.vector(*V.cuerpo_para_proporciones(a)); vb = P.vector(*V.cuerpo_para_proporciones(b))
print("prop A", {k: round(float(v), 4) for k, v in va.items()}); print("prop B", {k: round(float(v), 4) for k, v in vb.items()})
print("proporciones (hijo):", {k: v for k, v in V.proporciones(a, b).items() if k in ("maxima", "ok")})
nov = V.novedad(b, [a]); print("novedad:", {k: (round(v, 3) if isinstance(v, float) else v) for k, v in nov.items() if k in ("ok_forma", "ok_paleta", "ok_partes", "ok")}, "iou", [round(x, 3) for x in nov["iou_con_cada_original"]], "pal", round(nov["paleta"]["maxima"], 3), "jacc", [round(x, 3) for x in nov["jaccard_partes"]])
lab, n = ndi.label(mB, structure=np.ones((3, 3))); print("componentes", n)
imgA, imgB = V.render(a), V.render(b)
H = max(imgA.shape[0], imgB.shape[0]); Wd = imgA.shape[1] + imgB.shape[1] + 4
canvas = np.full((H, Wd, 3), 40, np.uint8); canvas[:imgA.shape[0], :imgA.shape[1]] = imgA; canvas[:imgB.shape[0], imgA.shape[1] + 4:] = imgB
k = 8 if nombre == "soldado" else 3
Image.fromarray(np.kron(canvas, np.ones((k, k, 1), np.uint8))).save(f"{SPD}/filas_{nombre}_AB.png")
Image.fromarray(np.kron(imgB, np.ones((k, k, 1), np.uint8))).save(f"{SPD}/filas_{nombre}_B.png")
da, db = D.pixel(a), D.pixel(b)
print(f"{'descriptor':22s} {'A':>9s} {'B':>9s}")
for k in da:
    print(f"{k:22s} {da[k]:9.3f} {db[k]:9.3f}")
cow = seer.see(np.asarray(Image.open(f"{REPO}/kernel/tests/fixtures/refs_usuario/img1_pixel_vaquera.jpg").convert("RGB")))
print("distancia estilo A→B", round(D.distancia(da, db), 3), "| A→vaquera (control de otro estilo)", round(D.distancia(da, D.pixel(cow)), 3))
print("ajuste:", info["ajuste_de_estilo"])
