"""Auditoría de G6 sobre a73ff13: cobertura de la ropa por pose (con pitch), control de prendas congeladas (propio, con mi función de cobertura y con la del hijo),
poses con pitch DISTINTAS de las de su prueba, penetraciones, origen de texturas e informe."""
import sys, json, time, dataclasses
sys.path.insert(0, "/home/user/Audios/kernel")
import numpy as np
from PIL import Image
from kernel_ai.character import mesh3d
from kernel_ai.character.replica import seer
from kernel_ai.character.solid import capas
from kernel_ai.style import vestir as V
REPO = "/home/user/Audios"; SPD = "/tmp/claude-0/s/066029360061/scratchpad/audit"
t0 = time.time()
a = seer.see(np.asarray(Image.open(f"{REPO}/kernel/tests/fixtures/refs_usuario/img1_pixel_vaquera.jpg").convert("RGB")))
b, _ = V.vestir(a)
m, ex = capas.construir(b)
L = next(l for l in b.layers if l.name == "personaje"); H, W = (L.idx >= 0).shape
T0 = capas.matrices(m, capas.pose_relativa(m, {}), ex)
print(f"modelo: {len(m.parts)} piezas ({sum(1 for p in m.parts if p.name in m.attach)} de ropa) en {time.time()-t0:.0f}s")
POSES = {"reposo": {}, "brazo_cruzado": {"upperarm_R": -35, "forearm_R": -70}, "paso": {"thigh_L": 20, "shin_L": -15, "thigh_R": -20, "upperarm_L": 25, "forearm_L": 15},
         "inclinado": {"torso": 12, "head": -8, "upperarm_R": 20},
         "pitch_hijo_1": {"pitch": {"thigh_L": 30, "shin_L": -20, "upperarm_R": -30}}, "pitch_hijo_2": {"pitch": {"upperarm_L": 55, "forearm_L": 30, "thigh_R": -20}},
         # mías (no están en su prueba)
         "pitch_mio_1": {"pitch": {"thigh_R": 40, "shin_R": -30, "upperarm_L": 40, "forearm_L": 20}},
         "pitch_mio_2": {"pitch": {"upperarm_R": 60, "forearm_R": 40, "thigh_L": -25}},
         "mixta_mia": {"torso": 8, "upperarm_L": 30, "pitch": {"thigh_L": 25, "shin_L": -35, "upperarm_R": 35}}}
def cuerpo_sub(model, nombres): return dataclasses.replace(model, parts=[p for p in model.parts if p.name in nombres])
def mi_cobertura(T, prenda, hueso):
    _, sb = mesh3d.render(cuerpo_sub(m, {hueso}), T, size=(W, H), offset=(0, 0), yaw=0.0, mode="3d2d", supersample=2)
    _, sg = mesh3d.render(cuerpo_sub(m, {prenda}), T, size=(W, H), offset=(0, 0), yaw=0.0, mode="3d2d", supersample=2)
    sb, sg = sb > 0.5, sg > 0.5
    return float((sb & sg).sum() / max(1, sb.sum())), int(sb.sum())
pares = [("rodilleras@shin_L", "shin_L"), ("rodilleras@shin_R", "shin_R"), ("chaleco@thigh_L", "thigh_L"), ("chaleco@thigh_R", "thigh_R"), ("casco@forearm_R", "forearm_R"), ("chaleco@torso", "torso"), ("casco@head", "head")]
pares = [(p, h) for p, h in pares if any(x.name == p for x in m.parts) and any(x.name == h for x in m.parts)]
c0 = capas.cobertura(m, T0, ex)
print("cobertura en reposo (hijo):", {k: round(v, 3) for k, v in c0.items()})
mc0 = {f"{p}→{h}": mi_cobertura(T0, p, h)[0] for p, h in pares}
print("cobertura en reposo (mía):", {k: round(v, 3) for k, v in mc0.items()})
res = {}
print(f"\n{'pose':14s} | HIJO sigue (mín rel) | HIJO congelada | margen || MÍA sigue (mín rel) | MÍA congelada | margen || atraviesa/invade sigue | congelada")
for nom, d in POSES.items():
    T = capas.matrices(m, capas.pose_relativa(m, d), ex)
    Tf = dict(T)
    for k in m.attach: Tf[k] = T0[k]
    def rel_h(TT):
        c = capas.cobertura(m, TT, ex); return min(c[k] / c0[k] for k in c0 if c0[k] >= 0.1)
    def rel_m(TT):
        return min(mi_cobertura(TT, p, h)[0] / mc0[f"{p}→{h}"] for p, h in pares if mc0[f"{p}→{h}"] >= 0.1)
    hs, hc = rel_h(T), rel_h(Tf)
    ms, mcg = rel_m(T), rel_m(Tf)
    pen = capas.penetraciones(m, T, ex); penf = capas.penetraciones(m, Tf, ex)
    res[nom] = {"hijo_sigue": hs, "hijo_congelada": hc, "mia_sigue": ms, "mia_congelada": mcg, "pen": [pen["atraviesa"], pen["invade"]], "pen_congelada": [penf["atraviesa"], penf["invade"]]}
    print(f"{nom:14s} |  {hs:6.3f}              |  {hc:6.3f}        | {hs-hc:6.3f} ||  {ms:6.3f}             |  {mcg:6.3f}       | {ms-mcg:6.3f} ||  {pen['atraviesa']:4d} / {pen['invade']:4d}          | {penf['atraviesa']:4d} / {penf['invade']:4d}")
print(f"\n[{time.time()-t0:.0f}s] origen de texturas:")
o = capas.origen_de_texturas(m, ex)
print({k: (round(v, 2) if isinstance(v, float) else v) for k, v in o.items() if k != "piezas"})
for k, v in o["piezas"].items(): print(f"    {k:22s} frente {v['frente']:5d} espalda {v['espalda']:5d} Δ {v['delta_espalda_vs_frente']:.3f} copia={v['espalda_es_copia']}")
print("texturas incompletas:", capas.texturas_incompletas(capas.informe(m, ex)))
json.dump(res, open(f"{SPD}/g6b_resultados.json", "w"), default=float)
