import sys, json, copy
sys.path.insert(0, "/home/user/Audios/kernel"); sys.path.insert(0, "/tmp/claude-0/s/066029360061/scratchpad/audit")
import numpy as np
from PIL import Image
from kernel_ai.character.replica import seer
from kernel_ai.style import descriptores as D, vestir as V, transferir as T
import audit_estilo as E
REPO = "/home/user/Audios"
uA = np.asarray(Image.open(f"{REPO}/kernel/tests/fixtures/refs_usuario/img1_pixel_vaquera.jpg").convert("RGB"))
uS = np.asarray(Image.open(f"{REPO}/kernel/tests/fixtures/refs_usuario/img3_pixel_soldado_logo.jpg").convert("RGB"))
a = seer.see(uA); s = seer.see(uS); b, _ = V.vestir(a)
# controles: A recoloreada solo con la paleta de S por rango (P1) y restilar(A,S) del paso anterior
p1 = E.paleta_por_rango(a, s)
rest, _ = T.restilar(a, s)
V_ = {"R2 (vestir)": b, "control P1 (A con paleta de S por rango de luz)": p1, "restilar(A,S) del paso anterior": rest}
dA, dS = E.desc_pix(a, None), E.desc_pix(s, None)
rA, rS = E.reservados(a), E.reservados(s)
print("== descriptores directos (sobre el Seen de cada uno, sin volver a ver la imagen) ==")
print(f"{'':44s} {'a A':>8s} {'a S':>8s}   | reservados espaciales: {'a A':>6s} {'a S':>6s}")
print(f"{'A (de la imagen)':44s} {0:8.3f} {D.distancia(dA, dS, D.PIXEL_KEYS):8.3f}   | {'':23s}{0:6.3f} {E.dist_res(rA, rS):6.3f}")
res = {}
for n, v in V_.items():
    d, r = E.desc_pix(v, None), E.reservados(v)
    res[n] = (d, r)
    print(f"{n:44s} {D.distancia(d, dA, D.PIXEL_KEYS):8.3f} {D.distancia(d, dS, D.PIXEL_KEYS):8.3f}   | {'':23s}{E.dist_res(r, rA):6.3f} {E.dist_res(r, rS):6.3f}")
print("== reservados (valores) ==")
print(f"{'':16s} {'A':>8s} {'S':>8s} {'R2':>8s}")
for k in E.ESC_RES:
    print(f"{k:24s} {rA[k]:8.2f} {rS[k]:8.2f} {res['R2 (vestir)'][1][k]:8.2f}")
# granulado: celdas aisladas y fronteras de color en SOLO el cuerpo de A (celdas comunes)
LA, LB = D._layer(a), D._layer(b)
com = (LA.idx >= 0) & (LB.idx >= 0)
def aisladas(idx, m):
    pad = np.pad(idx, 1, constant_values=-1)
    vec = np.stack([pad[:-2, 1:-1], pad[2:, 1:-1], pad[1:-1, :-2], pad[1:-1, 2:]])
    return float((m & np.all(vec != idx, axis=0)).sum() / max(1, m.sum()) * 100)
print(f"celdas aisladas (los 4 vecinos distintos), en el cuerpo común: A {aisladas(LA.idx, com):.2f} % | R2 {aisladas(LB.idx, com):.2f} %   (en A completa {aisladas(LA.idx, LA.idx>=0):.2f} %, en R2 completa {aisladas(LB.idx, LB.idx>=0):.2f} %)")
