"""Auditoría independiente del modelo de réplica: mide con la geometría (no con el campo `a` que anota el constructor) cuánto se parece el modelo a un bitmap."""
import json, sys
import numpy as np
sys.path.insert(0, "/home/user/Audios/kernel")
from kernel_ai.character.replica import paint, vector

def auditar(path):
    m = json.load(open(path))
    size = m["size"]
    lat = {L["name"]: paint.lattice(L, size) for L in m["layers"]}
    filas = []
    for s in m["strokes"]:
        gx0, gy0, gw, gh, *_ = lat[s["l"]]
        if s["t"] == "dot":
            area, nv = 1, 1
        else:
            rings = [[[p[0] - gx0, p[1] - gy0] for p in r] for r in s["r"]]
            area = int(vector.fill_rings(rings, gw, gh).sum())
            nv = sum(len(r) for r in s["r"])
        filas.append((s["l"], s["st"], s["t"], area, nv, int(s.get("a", 0))))
    n = len(filas)
    areas = np.array([f[3] for f in filas]); nvs = np.array([f[4] for f in filas]); decl = np.array([f[5] for f in filas])
    celdas_capa = {k: v[2] * v[3] for k, v in lat.items()}
    print("=====", path.split("/")[-1], "| trazos:", n, "| JSON:", len(json.dumps(m, separators=(',', ':'))), "bytes")
    print("  celdas por capa:", celdas_capa, "| total celdas:", sum(celdas_capa.values()))
    for lim in (1, 2, 4, 8):
        print(f"  trazos con área real ≤ {lim} celda(s): {int((areas <= lim).sum())} ({100 * (areas <= lim).mean():.1f} %)")
    print(f"  vértices totales: {int(nvs.sum())} | vértices por celda de la imagen: {nvs.sum() / sum(celdas_capa.values()):.3f} | vértices por trazo: media {nvs.mean():.1f}, mediana {np.median(nvs):.0f}, máx {nvs.max()}")
    print(f"  área real total pintada (con solapes): {int(areas.sum())} celdas = {areas.sum() / sum(celdas_capa.values()):.2f} × el tamaño de la imagen")
    dif = np.abs(areas - decl)
    print(f"  campo `a` declarado vs área real: coinciden {int((dif == 0).sum())}/{n}; difieren >1: {int((dif > 1).sum())}; suma declarada {int(decl.sum())} vs real {int(areas.sum())}")
    por_etapa = {}
    for f in filas:
        por_etapa.setdefault(f[1], []).append(f)
    for st, fs in por_etapa.items():
        a = np.array([f[3] for f in fs]); print(f"  etapa {st}: {len(fs)} trazos, área mediana {np.median(a):.0f}, ≤2 celdas: {int((a <= 2).sum())}")
    por_capa = {}
    for f in filas:
        por_capa.setdefault(f[0], []).append(f)
    for ly, fs in por_capa.items():
        a = np.array([f[3] for f in fs]); print(f"  capa {ly}: {len(fs)} trazos, área mediana {np.median(a):.0f}, ≤2 celdas: {int((a <= 2).sum())}")

for p in sys.argv[1:]:
    auditar(p)
