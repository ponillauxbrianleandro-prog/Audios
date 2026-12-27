"""Diagnóstico: en la pose «paso» de la vaquera, ¿qué parte del cuerpo invade qué pieza de ropa? (copia de capas._choques con desglose por parte)"""
import sys, json
import numpy as np
sys.path.insert(0, "/home/user/Audios/kernel")
from pathlib import Path
from kernel_ai.character import mesh3d
from kernel_ai.character.solid import capas, observadas
from kernel_ai.character.replica import seer, build as _b  # noqa
from kernel_ai.style.resultado2_filas import POSES_3D
from kernel_ai.character.solid import observadas as O

def ver(nombre):
    p = Path("/home/user/Audios/kernel/tests/fixtures/refs_usuario") / nombre
    from PIL import Image
    return Image.open(p).convert("RGB")

def desglose(modelo, pr, nom, T, ex, tolerancia=1.0):
    cuerpo = [p for p in modelo.parts if p.name not in modelo.attach]
    Rg, tg = T[nom]
    v = pr.verts.astype(np.float64)
    h = len(v) // 2
    zf, zb = v[:h, 2], v[h:, 2]
    x0, y0 = int(v[:h, 0].min()), int(v[:h, 1].min())
    w, hh = int(v[:h, 0].max()) - x0 + 1, int(v[:h, 1].max()) - y0 + 1
    hi = np.full((hh, w), -np.inf); lo = np.full((hh, w), np.inf)
    xi = np.clip(np.floor(v[:h, 0]).astype(int) - x0, 0, w - 1)
    yi = np.clip(np.floor(v[:h, 1]).astype(int) - y0, 0, hh - 1)
    propio = ~ex.get("_ajenos", {}).get(nom, np.zeros(2 * h, bool))[:h]
    np.maximum.at(hi, (yi[propio], xi[propio]), np.maximum(zf, zb)[propio])
    np.minimum.at(lo, (yi[propio], xi[propio]), np.minimum(zf, zb)[propio])
    hi[np.isinf(hi)] = np.nan; lo[np.isinf(lo)] = np.nan
    cubre = set(ex["piezas"][nom].get("cubre", []))
    vecinos = set()
    for b in list(cubre) + [modelo.attach[nom]]:
        vecinos |= {b, mesh3d.PARENT.get(b)} | {k for k, par in mesh3d.PARENT.items() if par == b}
    tol_i = tolerancia + 2.0
    out = {}
    for pc in cuerpo:
        Rc, tc = T[pc.name]
        P = pc.verts.astype(np.float64) @ Rc.T + tc
        Q = (P - tg) @ Rg
        qx, qy = np.floor(Q[:, 0]).astype(int) - x0, np.floor(Q[:, 1]).astype(int) - y0
        ok = (qx >= 0) & (qx < w) & (qy >= 0) & (qy < hh)
        H = np.full(len(Q), np.nan); Lw = np.full(len(Q), np.nan)
        H[ok], Lw[ok] = hi[qy[ok], qx[ok]], lo[qy[ok], qx[ok]]
        dentro = ~np.isnan(H)
        aj = ex.get("_ajenos", {}).get(pc.name)
        if aj is not None and len(aj) == len(dentro):
            dentro &= ~aj
        if pc.name in cubre:
            n = int((dentro & ((Q[:, 2] > H + tolerancia) | (Q[:, 2] < Lw - tolerancia))).sum())
            if n: out[pc.name + " (cubre→atraviesa)"] = n
        elif pc.name not in vecinos:
            n = int((dentro & (Q[:, 2] < H - tol_i) & (Q[:, 2] > Lw + tol_i)).sum())
            if n: out[pc.name] = n
    return out

def cuerpo_vs_cuerpo(modelo, T, a, b, tol=1.0):
    """vértices de la parte `b` dentro del volumen (en z) de la parte `a`, comparando por celda proyectada de frente (diagnóstico de auto-intersección del cuerpo)"""
    pa = next(p for p in modelo.parts if p.name == a); pb = next(p for p in modelo.parts if p.name == b)
    def proy(p):
        R, t = T[p.name]; P = p.verts.astype(np.float64) @ R.T + t
        return P
    PA, PB = proy(pa), proy(pb)
    h = len(PA) // 2
    xa, ya = np.floor(PA[:h, 0]).astype(int), np.floor(PA[:h, 1]).astype(int)
    key = {}
    for i in range(h):
        k = (xa[i], ya[i]); lo_, hi_ = min(PA[i, 2], PA[i + h, 2]), max(PA[i, 2], PA[i + h, 2])
        if k in key: key[k] = (min(key[k][0], lo_), max(key[k][1], hi_))
        else: key[k] = (lo_, hi_)
    hb = len(PB) // 2
    n = 0
    for i in range(hb):
        k = (int(np.floor(PB[i, 0])), int(np.floor(PB[i, 1])))
        if k in key and key[k][0] + tol + 2 < PB[i, 2] < key[k][1] - tol - 2: n += 1
    return n

if __name__ == "__main__":
    nombre = sys.argv[1] if len(sys.argv) > 1 else "vaquera"
    pose = sys.argv[2] if len(sys.argv) > 2 else "paso"
    f = {"vaquera": "img1_pixel_vaquera.jpg", "soldado": "img3_pixel_soldado_logo.jpg"}[nombre]
    from kernel_ai.character.replica import extras
    img = ver(f)
    import kernel_ai.character.replica.seer as S
    seen = S.see(img)
    obs = O.observar(seen)
    usadas = {k: v for k, v in obs["prendas"].items() if k in O.PRENDAS_3D and k in capas.ROPA}
    m, ex = capas.construir(seen, prendas=usadas)
    d = POSES_3D[pose]
    T = capas.matrices(m, capas.pose_relativa(m, d), ex)
    tot = {}
    for pr in m.parts:
        if pr.name not in m.attach: continue
        r = desglose(m, pr, pr.name, T, ex)
        if r: tot[pr.name] = r
    print(json.dumps(tot, indent=1, ensure_ascii=False))
    print("cuerpo-vs-cuerpo thigh_L en thigh_R:", cuerpo_vs_cuerpo(m, T, "thigh_L", "thigh_R"), "| shin_L en shin_R:", cuerpo_vs_cuerpo(m, T, "shin_L", "shin_R"),
          "| thigh_L en shin_R:", cuerpo_vs_cuerpo(m, T, "thigh_L", "shin_R"), "| shin_L en thigh_R:", cuerpo_vs_cuerpo(m, T, "shin_L", "thigh_R"))
    print({p.name: (round(float(p.verts[:,2].min()),1), round(float(p.verts[:,2].max()),1)) for p in m.parts if p.name in ("thigh_L","thigh_R","shin_L","shin_R","torso")})
    print("muslo L/R reposo celdas:", ex["huesos"]["thigh_L"], ex["huesos"]["thigh_R"], " J hip", m.joints["hip_L"], m.joints["hip_R"], "knee", m.joints["knee_L"], m.joints["knee_R"], "ankle", m.joints["ankle_L"], m.joints["ankle_R"])
