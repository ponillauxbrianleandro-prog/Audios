"""G5 pintada (a73ff13): una pose NO nula de la réplica realista con la silueta repartida entre partes: ¿se ve entera, sin rajaduras ni cuñas?"""
import sys, json, gzip, time
sys.path.insert(0, "/home/user/Audios/kernel")
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from kernel_ai.character.replica import model as Mo, paint, pose
REPO = "/home/user/Audios"; SPD = "/tmp/claude-0/s/066029360061/scratchpad/audit"
t0 = time.time()
M = Mo.expand(json.loads(gzip.open(f"{REPO}/demo/replica/img2_realista.replica.json.gz", "rt", encoding="utf-8").read()))
rig = pose.auto_rig(M)
base = np.asarray(paint.repaint(M)); print(f"base {time.time()-t0:.0f}s", flush=True)
poses = {"manga_der_25": {"manga_derecha": 25.0}, "tres_partes": {"manga_derecha": 20.0, "manga_izquierda": -15.0, "cabeza?": 0}}
poses["tres_partes"].pop("cabeza?")
for nom, ang in poses.items():
    ang = {k: v for k, v in ang.items() if k in rig}
    P = pose.posar(M, ang, rig=rig)
    img = np.asarray(paint.repaint(P))
    dif = (img != base).any(-1)
    Image.fromarray(np.concatenate([base, img, np.repeat((dif[..., None] * 255).astype(np.uint8), 3, -1)], 1)).save(f"{SPD}/g5_pintada_pose_{nom}.png")
    print(f"{nom}: {ang} | px distintos {int(dif.sum())} | {time.time()-t0:.0f}s", flush=True)
