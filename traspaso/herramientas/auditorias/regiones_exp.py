import sys
sys.path.insert(0, "/home/user/Audios/kernel")
import numpy as np
from pathlib import Path
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
from kernel_ai.character.replica import seer
from kernel_ai.style import descriptores as D, vestir as V
from kernel_ai.style.cuerpo_filas import medir_seen
REF = Path("/home/user/Audios/kernel/tests/fixtures/refs_usuario")
nombre = sys.argv[1]
a = seer.see(np.asarray(Image.open(REF / nombre).convert("RGB")))
idx = D._layer(a).idx
m = idx >= 0
lab = D._hex_lab(a.palette)
c = medir_seen(a)
print("hitos", c.hitos, "eje", c.eje, "mira", c.mira, "y", c.y0, c.y1, "x", c.x0, c.x1)
# familias de color: agrupar la paleta por ΔE < 7 (greedy por frecuencia)
cnt = np.bincount(idx[m], minlength=len(a.palette))
orden = [i for i in np.argsort(-cnt) if cnt[i] > 0]
fam = -np.ones(len(a.palette), int); reps = []
for i in orden:
    for f, r in enumerate(reps):
        if np.sqrt(((lab[i] - lab[r]) ** 2).sum()) < float(sys.argv[2]):
            fam[i] = f; break
    else:
        fam[i] = len(reps); reps.append(i)
print("familias:", len(reps), [(a.palette[r], int(sum(cnt[j] for j in range(len(cnt)) if fam[j] == f))) for f, r in enumerate(reps)])
F = np.where(m, fam[np.maximum(idx, 0)], -1)
# componentes por familia (8-conexo)
regs = []
for f in range(len(reps)):
    cc, n = ndi.label(F == f, structure=np.ones((3, 3), bool))
    for k in range(1, n + 1):
        mk = cc == k
        s = int(mk.sum())
        if s >= 6:
            ys, xs = np.nonzero(mk)
            regs.append((s, f, ys.min(), ys.max(), xs.min(), xs.max(), mk))
regs.sort(key=lambda t: -t[0])
print("regiones >=6 celdas:", len(regs))
names = list(a.part_names); parts = np.asarray(a.parts)
rng = np.random.default_rng(5)
cols = rng.integers(40, 255, (len(regs) + 1, 3)).astype(np.uint8)
mapa = np.zeros(idx.shape + (3,), np.uint8); mapa[:] = (16, 112, 161)
for n, (s, f, y0, y1, x0, x1, mk) in enumerate(regs):
    mapa[mk] = cols[n + 1]
    dom = parts[mk][parts[mk] >= 0]
    d = names[np.bincount(dom, minlength=len(names)).argmax()] if len(dom) else "-"
    if n < 45:
        print(f"  #{n+1:3d} fam {f:2d} {a.palette[reps[f]]} celdas {s:5d} y {y0:3d}–{y1:3d} x {x0:3d}–{x1:3d} parte {d}")
k = int(sys.argv[3])
ys, xs = np.nonzero(m)
big = Image.fromarray(np.kron(mapa[ys.min():ys.max()+1, xs.min():xs.max()+1], np.ones((k, k, 1), np.uint8)))
dr = ImageDraw.Draw(big)
for n, (s, f, y0, y1, x0, x1, mk) in enumerate(regs[:45]):
    cy, cx = np.nonzero(mk); 
    dr.text(((cx.mean() - xs.min()) * k, (cy.mean() - ys.min()) * k), str(n + 1), fill=(255, 255, 255))
big.save(f"/tmp/claude-0/s/066029360061/scratchpad/audit/regiones_{nombre[:4]}.png")
print(big.size)
