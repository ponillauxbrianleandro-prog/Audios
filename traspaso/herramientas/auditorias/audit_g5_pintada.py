"""G5 pintada: ¿la pose cero FORZADA (1e-6° por parte) da 0 px de diferencia en la réplica realista? (la app la mide así desde f9493e7 y muestra un tilde)"""
import sys, json, gzip, time
sys.path.insert(0, "/home/user/Audios/kernel")
import numpy as np
from kernel_ai.character.replica import model as Mo, paint, pose
REPO = "/home/user/Audios"
t0 = time.time()
M = Mo.expand(json.loads(gzip.open(f"{REPO}/demo/replica/img2_realista.replica.json.gz", "rt", encoding="utf-8").read()))
print("modo:", M.get("mode"), "| trazos:", len(M["strokes"]), f"| cargado en {time.time()-t0:.0f}s", flush=True)
rig = pose.auto_rig(M)
print("partes del rig:", list(rig), flush=True)
base = np.asarray(paint.repaint(M)); print(f"base repintada en {time.time()-t0:.0f}s", flush=True)
for eps in (1e-6, 1e-3):
    P = pose.posar(M, {k: eps for k in rig}, rig=rig)
    img = np.asarray(paint.repaint(P))
    dif = (img != base).any(-1)
    d = np.abs(img.astype(int) - base.astype(int)).max(-1)
    print(f"  forzada {eps:g}°: píxeles distintos = {int(dif.sum())} | diferencia máxima por canal = {int(d.max())} | >2: {int((d>2).sum())} | >8: {int((d>8).sum())} ({time.time()-t0:.0f}s)", flush=True)
