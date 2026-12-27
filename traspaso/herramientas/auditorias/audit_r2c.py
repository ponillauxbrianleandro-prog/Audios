import sys, json
sys.path.insert(0, "/home/user/Audios/kernel"); sys.path.insert(0, "/tmp/claude-0/s/066029360061/scratchpad/audit")
import numpy as np
from PIL import Image
import r2lib as L
SPD = "/tmp/claude-0/s/066029360061/scratchpad/audit"
iA, iB = np.load(f"{SPD}/r2_idxA.npy"), np.load(f"{SPD}/r2_idxB.npy")
pal = json.load(open(f"{SPD}/r2_pal.json")); palA, palB = pal["palA"], pal["palB"]
rgb = lambda h: [int(h[i:i+2], 16) for i in (1, 3, 5)]
mA, mB = iA >= 0, iB >= 0
print(f"celdas: A {mA.sum()} | R2 {mB.sum()} | comunes {int((mA & mB).sum())} | solo A (tapadas/borradas) {int((mA & ~mB).sum())} | solo R2 (piezas nuevas y anillos) {int((~mA & mB).sum())}")
# 1) IoU de silueta: sin alinear y alineada (mi función)
print(f"IoU silueta R2↔A: sin alinear {L.iou(mA, mB):.3f} | alineada {L.iou_alineada(mA, mB):.3f}  (límite del plan ≤0,85)")
# 2) el cuerpo de A en R2: sobre las celdas comunes, ¿cada color de A da siempre el mismo color nuevo? (pureza de la correspondencia color de A -> color de R2)
com = mA & mB
pares = np.stack([iA[com], iB[com]], 1)
from collections import Counter, defaultdict
cnt = Counter(map(tuple, pares)); porA = defaultdict(Counter)
for (ca, cb), n in cnt.items(): porA[ca][cb] += n
tot = sum(cnt.values()); pura = sum(c.most_common(1)[0][1] for c in porA.values())
print(f"celdas comunes {tot}: pureza de la correspondencia color-de-A → color-de-R2 = {pura/tot:.3f}  (1,000 = cada color de A da SIEMPRE el mismo color nuevo: el cuerpo es un recoloreo por material del dibujo de A)")
# ¿cuántas de las celdas comunes cambian de color? ¿cuántas conservan EXACTAMENTE el mismo color de A?
mismo = float((iA[com] == iB[com]).mean()) if False else None
# colores de A (hex) vs los de B en esas celdas, comparados como RGB
ra = np.array([rgb(h) for h in palA]); rb = np.array([rgb(h) for h in palB])
igual_rgb = (ra[iA[com]] == rb[iB[com]]).all(1).mean()
print(f"celdas comunes con EXACTAMENTE el mismo RGB que en A: {100*igual_rgb:.1f} %")
# estructura de bordes: las fronteras de color dentro de las celdas comunes, ¿están en los mismos lugares?
def fronteras(idx, m):
    f = np.zeros(idx.shape, bool)
    for dy, dx in ((0, 1), (1, 0)):
        a = idx[: idx.shape[0] - dy, : idx.shape[1] - dx]; b = idx[dy:, dx:]
        ok = (a >= 0) & (b >= 0) & (a != b)
        f[: idx.shape[0] - dy, : idx.shape[1] - dx] |= ok; f[dy:, dx:] |= ok
    return f & m
fA, fB = fronteras(iA, com), fronteras(iB, com)
print(f"fronteras de color en celdas comunes: A {int(fA.sum())} | R2 {int(fB.sum())} | coinciden (Jaccard) {int((fA & fB).sum() / max(1, (fA | fB).sum())):.0f}→{(fA & fB).sum() / max(1, (fA | fB).sum()):.3f}")
# 3) paleta (mis umbrales): colores usados de R2 vs A y vs el soldado
imgA = np.asarray(Image.open(f"{SPD}/r2_A_render.png")); imgB = np.asarray(Image.open(f"{SPD}/r2_B_render.png"))
cB, nB = L.colores(imgB, mB); cA, nA = L.colores(imgA, mA)
for de in (2.0, 2.5):
    p = L.paleta_compartida(cB, nB, cA, de=de)
    print(f"paleta R2 en A (ΔE<{de}): por colores {p['por_colores']:.3f} ({p['n_colores']} colores) | por píxeles {p['por_pixeles']:.3f}")
