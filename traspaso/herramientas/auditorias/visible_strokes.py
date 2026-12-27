"""¿Qué tamaño tienen los trazos que dan el color VISIBLE de cada celda? (un bitmap «disfrazado» de trazos chicos tiene casi todo lo visible pintado por trazos de 1–4 celdas)"""
import json, sys
import numpy as np
sys.path.insert(0, "/home/user/Audios/kernel")
from kernel_ai.character.replica import paint, vector

def auditar(path):
    m = json.load(open(path)); size = m["size"]
    lat = {L["name"]: paint.lattice(L, size) for L in m["layers"]}
    strokes = [s for s in m["strokes"] if s["l"] in lat]
    strokes.sort(key=lambda s: (s.get("z", 0), paint.ORDER[s["st"]], s.get("o", 0)))
    owner = {k: np.full((v[3], v[2]), -1, np.int32) for k, v in lat.items()}
    area = np.zeros(len(strokes), np.int64); suma_por_capa = {k: 0 for k in lat}
    for i, s in enumerate(strokes):
        gx0, gy0, gw, gh, *_ = lat[s["l"]]
        if s["t"] == "dot":
            x, y = s["x"] - gx0, s["y"] - gy0
            if 0 <= x < gw and 0 <= y < gh: owner[s["l"]][y, x] = i; area[i] = 1
        else:
            msk = vector.fill_rings([[[p[0] - gx0, p[1] - gy0] for p in r] for r in s["r"]], gw, gh)
            owner[s["l"]][msk] = i; area[i] = int(msk.sum())
        suma_por_capa[s["l"]] += int(area[i])
    print("=====", path.split("/")[-1])
    tot_vis = 0; hist = np.zeros(5, np.int64)  # ≤1, ≤2, ≤4, ≤8, >8
    for k, o in owner.items():
        vis = o[o >= 0]; union = int((o >= 0).sum())
        print(f"  capa {k}: celdas pintadas {union}, suma de áreas {suma_por_capa[k]} → superposición ×{suma_por_capa[k] / max(1, union):.2f}")
        a = area[vis]
        for j, lim in enumerate((1, 2, 4, 8)):
            hist[j] += int((a <= lim).sum()) - (hist[:j].sum() if False else 0)
        tot_vis += len(vis)
    # acumulados
    vis_all = np.concatenate([area[o[o >= 0]] for o in owner.values()])
    for lim in (1, 2, 4, 8, 16):
        print(f"  celdas VISIBLES pintadas por un trazo de ≤ {lim} celda(s): {100 * (vis_all <= lim).mean():.1f} %")
    # lo mismo por capa del personaje
    for k, o in owner.items():
        v = area[o[o >= 0]]
        if len(v): print(f"    capa {k}: visibles por trazos ≤2: {100 * (v <= 2).mean():.1f} %, ≤4: {100 * (v <= 4).mean():.1f} %, ≤8: {100 * (v <= 8).mean():.1f} %, mediana del trazo visible: {np.median(v):.0f} celdas")

for p in sys.argv[1:]:
    auditar(p)
