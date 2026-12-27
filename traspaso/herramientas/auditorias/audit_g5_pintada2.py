import sys, json, gzip, time, collections
sys.path.insert(0, "/home/user/Audios/kernel")
import numpy as np
from PIL import Image
from kernel_ai.character.replica import model as Mo, paint, pose
REPO = "/home/user/Audios"; SPD = "/tmp/claude-0/s/066029360061/scratchpad/audit"
t0 = time.time()
M = Mo.expand(json.loads(gzip.open(f"{REPO}/demo/replica/img2_realista.replica.json.gz", "rt", encoding="utf-8").read()))
rig = pose.auto_rig(M)
P = pose.posar(M, {k: 1e-6 for k in rig}, rig=rig)
def resumen(S):
    c = collections.Counter((s["t"], s.get("st"), s.get("l")) for s in S["strokes"]); return c
a, b = resumen(M), resumen(P)
print("trazos original:", len(M["strokes"]), "| posado:", len(P["strokes"]))
for k in sorted(set(a) | set(b), key=str):
    if a.get(k, 0) != b.get(k, 0): print("   diferente", k, a.get(k, 0), "→", b.get(k, 0))
# trazos de pincel: ¿cambian coordenadas / orden?
Sa = [s for s in M["strokes"] if s["t"] == "brush"]; Sb = [s for s in P["strokes"] if s["t"] == "brush"]
print("pinceladas:", len(Sa), len(Sb))
n = min(len(Sa), len(Sb)); cambia = 0; ej = None
for x, y in zip(Sa, Sb):
    if x["p"] != y["p"] or x.get("c") != y.get("c") or x.get("w") != y.get("w"):
        cambia += 1
        if ej is None: ej = (x, y)
print("pinceladas con coordenadas/color/ancho distintos (en orden):", cambia)
if ej: print("   ejemplo antes:", {k: ej[0][k] for k in list(ej[0])[:8]}, "\n   ejemplo después:", {k: ej[1][k] for k in list(ej[1])[:8]})
base = np.asarray(paint.repaint(M)); img = np.asarray(paint.repaint(P))
dif = (img != base).any(-1); ys, xs = np.nonzero(dif)
print(f"píxeles distintos: {int(dif.sum())} | caja x {xs.min()}–{xs.max()} y {ys.min()}–{ys.max()} | {time.time()-t0:.0f}s")
np.save(f"{SPD}/g5_pintada_dif.npy", dif)
H = base.shape[0]
hist = np.bincount(ys // 40, minlength=(H + 39) // 40)
print("por franja de 40 px de alto:", hist.tolist())
Image.fromarray(np.concatenate([base, img, np.repeat((dif[..., None] * 255).astype(np.uint8), 3, -1)], 1)).save(f"{SPD}/g5_pintada_dif.png")
