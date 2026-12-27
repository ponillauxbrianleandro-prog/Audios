"""Barrido PROPIO de poses sembradas (semilla distinta de la del hijo): ¿cuántas quedan sin choques tras el empuje de la tela? Funciona con la API de a73ff13 (pose_relativa+matrices+resolver) y con `capas.poner` si existe."""
import sys, json, time, inspect
sys.path.insert(0, "/home/user/Audios/kernel")
import numpy as np
from PIL import Image
from kernel_ai.character.replica import seer
from kernel_ai.character.solid import capas
from kernel_ai.style import vestir as V
REPO = "/home/user/Audios"; SPD = "/tmp/claude-0/s/066029360061/scratchpad/audit"
SEMILLA = int(sys.argv[1]) if len(sys.argv) > 1 else 777; N = int(sys.argv[2]) if len(sys.argv) > 2 else 30
t0 = time.time()
a = seer.see(np.asarray(Image.open(f"{REPO}/kernel/tests/fixtures/refs_usuario/img1_pixel_vaquera.jpg").convert("RGB")))
b, _ = V.vestir(a); m, ex = capas.construir(b)
HUESOS = ["thigh_L", "thigh_R", "shin_L", "shin_R", "upperarm_L", "upperarm_R", "forearm_L", "forearm_R"]
rng = np.random.default_rng(SEMILLA)
poses = []
for i in range(N):
    k = int(rng.integers(3, 6)); hs = list(rng.choice(HUESOS, k, replace=False))
    d = {}
    if rng.random() < 0.5:
        for h in hs: d[h] = float(rng.uniform(-30, 30))
    pitch = {h: float(rng.uniform(-45, 45)) for h in hs if rng.random() < 0.8}
    if pitch: d["pitch"] = pitch
    if rng.random() < 0.3: d["torso"] = float(rng.uniform(-12, 12))
    poses.append(d)
tiene_poner = hasattr(capas, "poner")
print(f"API: {'capas.poner' if tiene_poner else 'pose_relativa+matrices+resolver'} | {N} poses, semilla {SEMILLA}", flush=True)
if tiene_poner: print("firma poner:", inspect.signature(capas.poner), flush=True)
res = []
for i, d in enumerate(poses):
    if tiene_poner:
        out = capas.poner(m, d, ex)
        T = out[0] if isinstance(out, tuple) else out
        pen = capas.penetraciones(m, T, ex)
        info = out[1] if isinstance(out, tuple) and len(out) > 1 and isinstance(out[1], dict) else {}
        limpia_final = pen["atraviesa"] == 0 and pen["invade"] == 0
        res.append({"i": i, "pose": d, "atraviesa": pen["atraviesa"], "invade": pen["invade"], "limpia": limpia_final, "info": {k: v for k, v in info.items() if k in ("restante", "sin_resolver")}})
    else:
        T = capas.matrices(m, capas.pose_relativa(m, d), ex)
        pen0 = capas.penetraciones(m, T, ex)
        T2, inf = capas.resolver(m, T, ex)
        pen = capas.penetraciones(m, T2, ex)
        res.append({"i": i, "pose": d, "antes": [pen0["atraviesa"], pen0["invade"]], "atraviesa": pen["atraviesa"], "invade": pen["invade"], "limpia": pen["atraviesa"] == 0 and pen["invade"] == 0, "sin_resolver": inf["sin_resolver"]})
    r = res[-1]
    print(f"  pose {i:2d}: atraviesa {r['atraviesa']:4d} invade {r['invade']:4d} {'LIMPIA' if r['limpia'] else 'con choques'} {r.get('sin_resolver', '')}  [{time.time()-t0:.0f}s]", flush=True)
l_atr = sum(1 for r in res if r["atraviesa"] == 0); l_all = sum(1 for r in res if r["limpia"])
print(f"\nRESUMEN semilla {SEMILLA}: sin ATRAVESAR {l_atr}/{N} ({100*l_atr/N:.0f} %) | sin ningún choque (atraviesa=0 e invade=0) {l_all}/{N} ({100*l_all/N:.0f} %)")
json.dump(res, open(f"{SPD}/g6_barrido_{SEMILLA}_{'poner' if tiene_poner else 'a73'}.json", "w"), default=float)
