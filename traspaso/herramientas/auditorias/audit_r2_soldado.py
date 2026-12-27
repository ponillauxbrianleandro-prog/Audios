"""Auditoría propia del R2 del soldado «en su lugar» (427fba5): regenera con el código del hijo y mide con funciones propias."""
import sys, json
sys.path.insert(0, "/home/user/Audios/kernel"); sys.path.insert(0, "/tmp/claude-0/s/066029360061/scratchpad/audit")
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
import r2lib as L
from kernel_ai.character.replica import seer
from kernel_ai.style import descriptores as D, vestir as V, resultado2 as R
REPO = "/home/user/Audios"; SPD = "/tmp/claude-0/s/066029360061/scratchpad/audit"
uS = np.asarray(Image.open(f"{REPO}/kernel/tests/fixtures/refs_usuario/img3_pixel_soldado_logo.jpg").convert("RGB"))
a = seer.see(uS)
b, info = R.vestir_otro_cuerpo(a, en_su_lugar=True)
LA, LB = D._layer(a), D._layer(b)
mA, mB = LA.idx >= 0, LB.idx >= 0
print("tamaño retícula A", LA.idx.shape, "B", LB.idx.shape, "| celdas personaje A", int(mA.sum()), "B", int(mB.sum()))
print("info:", {k: v for k, v in info.items() if k in ("arma_nueva", "celdas_del_cuerpo_movidas", "celdas_recoloreadas_con_equipo", "celdas_agregadas", "en_su_lugar")})
def hexes(seen):
    return np.array([[int(h[i:i + 2], 16) for i in (1, 3, 5)] for h in seen.palette], np.uint8)
pa, pb = hexes(a), hexes(b)
cA = np.where(mA[..., None], pa[np.clip(LA.idx, 0, None)], 0)
cB = np.where(mB[..., None], pb[np.clip(LB.idx, 0, None)], 0)
quitadas, agregadas = mA & ~mB, ~mA & mB
ambas = mA & mB
dif = ambas & (np.abs(cA.astype(int) - cB.astype(int)).sum(-1) > 12)
print(f"celdas: quitadas {int(quitadas.sum())}, agregadas {int(agregadas.sum())}, en ambas {int(ambas.sum())} de las cuales con OTRO color {int(dif.sum())} ({100*dif.sum()/ambas.sum():.1f} %), con el MISMO color {int((ambas & ~dif).sum())} ({100*(ambas & ~dif).sum()/ambas.sum():.1f} %)")
print("silueta: IoU sin alinear", round(L.iou(mA, mB), 4), "| IoU alineada ±6:", round(L.iou_alineada(mA, mB), 4))
# componentes conexas (flotantes)
for nom, m in (("A", mA), ("B", mB)):
    lab, n = ndi.label(m, structure=np.ones((3, 3)))
    tam = sorted(np.bincount(lab[lab > 0]).tolist()[1:] if n else [], reverse=True) if n else []
    print(f"componentes conexas de {nom} (8-vecindad): {n} → tamaños {tam[:6]}")
# la CABEZA: ¿cambió la forma del casco? (filas superiores del personaje)
ys, xs = np.nonzero(mA); y0 = ys.min()
for filas in (8, 14):
    sA, sB = mA[y0:y0 + filas], mB[y0:y0 + filas]
    print(f"primeras {filas} filas (casco): celdas A {int(sA.sum())}, B {int(sB.sum())}, forma distinta en {int((sA != sB).sum())} celdas; color distinto en {int((sA & sB & (np.abs(cA[y0:y0+filas].astype(int) - cB[y0:y0+filas].astype(int)).sum(-1) > 12)).sum())}")
# paleta por colores (mi medida: ΔE OKLab < 2.5 entre colores usados por celda)
usa = lambda seen, L_, m: np.unique(L_.idx[m])
labA = L.oklab100(pa[usa(a, LA, mA)]); labB = L.oklab100(pb[usa(b, LB, mB)])
cntB = np.array([(LB.idx == c).sum() for c in usa(b, LB, mB)], float)
comp = 0.0
for i in range(len(labB)):
    d = np.sqrt(((labA - labB[i]) ** 2).sum(1)).min()
    if d < 2.5: comp += cntB[i]
print(f"paleta compartida por celdas de B (color de B a ΔE<2.5 de alguno de A): {100*comp/cntB.sum():.1f} %  | colores A {len(labA)} B {len(labB)}")
# proporciones en celdas (independiente): alto, ancho, y ancho de la fila del cuello, torso, cabeza usando las partes ORIGINALES de A (cuerpo)
from kernel_ai.style import proporciones as P
va = P.vector(*V.cuerpo_para_proporciones(a)); vb = P.vector(*V.cuerpo_para_proporciones(b))
print("proporciones (medidor del hijo) A", {k: round(v, 4) for k, v in va.items()}); print("                              B", {k: round(v, 4) for k, v in vb.items()})
# imágenes ×8 lado a lado con grilla
imgA, imgB = V.render(a), V.render(b)
print("render", imgA.shape, imgB.shape)
k = 8
def up(x):
    return np.kron(x, np.ones((k, k, 1), np.uint8))
H = max(imgA.shape[0], imgB.shape[0]); Wd = imgA.shape[1] + imgB.shape[1] + 4
canvas = np.full((H, Wd, 3), 40, np.uint8)
canvas[:imgA.shape[0], :imgA.shape[1]] = imgA; canvas[:imgB.shape[0], imgA.shape[1] + 4:imgA.shape[1] + 4 + imgB.shape[1]] = imgB
Image.fromarray(up(canvas)).save(f"{SPD}/r2_soldado_AB_x8.png")
# mapa de diferencia: celdas con distinto color (rojo), quitadas (azul), agregadas (verde) sobre B
mapa = np.zeros(mA.shape + (3,), np.uint8)
mapa[ambas & ~dif] = (70, 70, 70); mapa[dif] = (230, 60, 60); mapa[quitadas] = (60, 90, 230); mapa[agregadas] = (60, 200, 90)
Image.fromarray(np.kron(mapa, np.ones((8, 8, 1), np.uint8))).save(f"{SPD}/r2_soldado_difmap_x8.png")
json.dump({"celdas_quitadas": int(quitadas.sum()), "celdas_agregadas": int(agregadas.sum()), "con_otro_color": int(dif.sum()), "mismo_color": int((ambas & ~dif).sum()), "iou": L.iou(mA, mB)}, open(f"{SPD}/r2_soldado_resumen.json", "w"))
