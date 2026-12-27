"""G6 (a73ff13), segunda pasada: (1) mi cobertura SOLO con pares prenda→hueso cuyo anclaje es ese hueso; (2) ¿`resolver` limpia los choques de las poses con pitch?; (3) procedencia real de la espalda."""
import sys, json, time, dataclasses
sys.path.insert(0, "/home/user/Audios/kernel")
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from kernel_ai.character import mesh3d
from kernel_ai.character.replica import seer
from kernel_ai.character.solid import capas
from kernel_ai.style import vestir as V
REPO = "/home/user/Audios"
a = seer.see(np.asarray(Image.open(f"{REPO}/kernel/tests/fixtures/refs_usuario/img1_pixel_vaquera.jpg").convert("RGB")))
b, _ = V.vestir(a); m, ex = capas.construir(b)
L = next(l for l in b.layers if l.name == "personaje"); H, W = (L.idx >= 0).shape
T0 = capas.matrices(m, capas.pose_relativa(m, {}), ex)
POSES = {"brazo_cruzado": {"upperarm_R": -35, "forearm_R": -70}, "paso": {"thigh_L": 20, "shin_L": -15, "thigh_R": -20, "upperarm_L": 25, "forearm_L": 15},
         "inclinado": {"torso": 12, "head": -8, "upperarm_R": 20},
         "pitch_hijo_1": {"pitch": {"thigh_L": 30, "shin_L": -20, "upperarm_R": -30}}, "pitch_hijo_2": {"pitch": {"upperarm_L": 55, "forearm_L": 30, "thigh_R": -20}},
         "pitch_mio_1": {"pitch": {"thigh_R": 40, "shin_R": -30, "upperarm_L": 40, "forearm_L": 20}}, "pitch_mio_2": {"pitch": {"upperarm_R": 60, "forearm_R": 40, "thigh_L": -25}},
         "mixta_mia": {"torso": 8, "upperarm_L": 30, "pitch": {"thigh_L": 25, "shin_L": -35, "upperarm_R": 35}}}
def sub(nombres): return dataclasses.replace(m, parts=[p for p in m.parts if p.name in nombres])
def cob(T, pr, hu):
    _, sb = mesh3d.render(sub({hu}), T, size=(W, H), offset=(0, 0), yaw=0.0, mode="3d2d", supersample=2)
    _, sg = mesh3d.render(sub({pr}), T, size=(W, H), offset=(0, 0), yaw=0.0, mode="3d2d", supersample=2)
    sb, sg = sb > 0.5, sg > 0.5
    return float((sb & sg).sum() / max(1, sb.sum()))
pares = [(p.name, m.attach[p.name]) for p in m.parts if p.name in m.attach and any(q.name == m.attach[p.name] for q in m.parts)]
c0 = {f"{p}→{h}": cob(T0, p, h) for p, h in pares}
pares = [(p, h) for p, h in pares if c0[f"{p}→{h}"] >= 0.15]
print("pares prenda→hueso al que CUELGA (cobertura en reposo ≥0,15):", [(p, h, round(c0[f'{p}→{h}'], 2)) for p, h in pares])
print(f"\n{'pose':14s} | MÍA sigue (mín rel) | MÍA congelada | margen || atraviesa/invade sigue | tras resolver: restante, sin_resolver")
for nom, d in POSES.items():
    T = capas.matrices(m, capas.pose_relativa(m, d), ex)
    Tf = dict(T)
    for k in m.attach: Tf[k] = T0[k]
    s = min(cob(T, p, h) / c0[f"{p}→{h}"] for p, h in pares); f = min(cob(Tf, p, h) / c0[f"{p}→{h}"] for p, h in pares)
    pen = capas.penetraciones(m, T, ex)
    T2, inf = capas.resolver(m, T, ex)
    print(f"{nom:14s} |  {s:6.3f}            |  {f:6.3f}      | {s-f:6.3f} ||  {pen['atraviesa']:4d} / {pen['invade']:4d}          | restante {inf['restante']:4d}  sin_resolver {inf['sin_resolver']}")
# procedencia real de la espalda: ¿back == median(front)*0.94 (no cabeza) / relleno de pelo (cabeza)?
print("\nprocedencia de la espalda (la app llama a _back_texture(nombre, frente, None), sin vista trasera):")
der = tot = 0
for p in m.parts:
    ab = p.back[..., 3] > 0.5
    n = int(ab.sum()); tot += n
    base = p.name.split("@")[0]
    if base == "head":
        continue
    fr = p.front[..., :3]; solid = p.front[..., 3] > 0.5
    size = max(3, int(min(fr.shape[:2]) * 0.09)) | 1
    esp = np.stack([ndi.median_filter(fr[..., i], size) for i in range(3)], -1) * 0.94
    d = float(np.abs(esp[ab] - p.back[..., :3][ab]).mean()) if n else 0.0
    if d < 0.02: der += n
    print(f"    {p.name:22s} texels espalda {n:5d} | |espalda − median(frente)×0,94| medio = {d:.4f}")
cab = sum(int((p.back[..., 3] > 0.5).sum()) for p in m.parts if p.name.split('@')[0] == 'head')
print(f"derivada exacta del frente (mediana ×0,94): {der} de {tot} texels de espalda = {100*der/tot:.1f} % | cabeza (relleno de pelo): {cab} = {100*cab/tot:.1f} % | el hijo marca «copia» el 50,8 %")
