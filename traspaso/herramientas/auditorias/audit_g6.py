"""Auditoría de G6 (1da2fea): mido con funciones propias lo que el hijo declara del cuerpo → ropa → pincel 3D.
Se corre: /opt/kernel-engine/venv/bin/python -I audit_g6.py   (desde /home/user/Audios)"""
import sys, json, time, dataclasses
sys.path.insert(0, "/home/user/Audios/kernel")
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as ndi
from kernel_ai.character import mesh3d
from kernel_ai.character.replica import seer
from kernel_ai.character.solid import capas
from kernel_ai.style import vestir as V

REPO = "/home/user/Audios"; SPD = "/tmp/claude-0/s/066029360061/scratchpad/audit"
FONT = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 13)
t0 = time.time()
uA = np.asarray(Image.open(f"{REPO}/kernel/tests/fixtures/refs_usuario/img1_pixel_vaquera.jpg").convert("RGB"))
a = seer.see(uA)
b, _ = V.vestir(a)
out = {}

# ------------------------------------------------------------------ S0: lo que arma la APP (extras.solido) sobre la imagen ORIGINAL, sin vestir
m0, ex0 = capas.construir(a)
nom0 = [p.name for p in m0.parts]
prendas0 = sorted({n.split("@")[0] for n in nom0 if n.split("@")[0] in capas.ROPA})
print(f"[S0] la app arma el 3D sobre la imagen original: {len(nom0)} piezas, prendas separadas = {prendas0 or 'NINGUNA'}")
print("     piezas:", nom0)
out["S0"] = {"piezas": nom0, "prendas": prendas0}

# ------------------------------------------------------------------ modelo vestido (el de la evidencia del hijo)
m, ex = capas.construir(b)
L = next(l for l in b.layers if l.name == "personaje")
ref = L.idx >= 0
H, W = ref.shape
T0 = capas.matrices(m, capas.pose_relativa(m, {}), ex)
print(f"[modelo] {len(m.parts)} piezas ({sum(1 for p in m.parts if p.name in m.attach)} de ropa), lienzo {W}x{H}, construido en {time.time()-t0:.1f}s")


def sil(model, T, yaw=0.0, ss=2):
    rgb, al = mesh3d.render(model, T, size=(W, H), offset=(0, 0), yaw=yaw, mode="3d2d", supersample=ss)
    return rgb, al > 0.5


def iou(x, y):
    return float((x & y).sum() / max(1, (x | y).sum()))


# ------------------------------------------------------------------ S1: IoU de frente (reproduzco) + qué tan exigente es la medida
rgb0, s0 = sil(m, T0, 0)
ctrl = {"3D de frente": iou(s0, ref)}
ctrl["silueta 2D dilatada 1 celda"] = iou(ndi.binary_dilation(ref), ref)
ctrl["silueta 2D erosionada 1 celda"] = iou(ndi.binary_erosion(ref), ref)
ctrl["silueta 2D corrida 1 celda"] = iou(np.roll(ref, 1, 1), ref)
from scipy.spatial import ConvexHull
ys, xs = np.nonzero(ref)
hull = ConvexHull(np.stack([xs, ys], 1))
_hm = Image.new("L", (W, H), 0)
ImageDraw.Draw(_hm).polygon([(float(xs[i]) + 0.5, float(ys[i]) + 0.5) for i in hull.vertices], fill=255)
hmask = (np.asarray(_hm) > 0) | ref
ctrl["casco convexo de la silueta"] = iou(hmask, ref)
ctrl["3D girado 10° (de frente)"] = iou(sil(m, T0, 10)[1], ref)
ctrl["3D girado 20°"] = iou(sil(m, T0, 20)[1], ref)
print("[S1] IoU contra la silueta 2D del resultado (la MISMA con la que se armó el cuerpo):")
for k, v in ctrl.items():
    print(f"     {k:34s} {v:.4f}")
out["S1"] = ctrl

# ------------------------------------------------------------------ S2: vistas que NO se usaron para armar (huecos y fragmentos)
yaws = [0, 15, 30, 45, 60, 75, 90, 120, 150, 180]
vist = {}
base_holes = None
print("[S2] siluetas a otros ángulos: área, ancho, componentes, huecos encerrados (px)")
for y in yaws:
    r, s = sil(m, T0, y)
    lab, nc = ndi.label(s, structure=np.ones((3, 3)))
    sizes = ndi.sum(s, lab, range(1, nc + 1)) if nc else []
    holes = int((ndi.binary_fill_holes(s) & ~s).sum())
    ys_, xs_ = np.nonzero(s)
    vist[y] = {"area": int(s.sum()), "ancho": int(xs_.max() - xs_.min() + 1), "componentes": int(nc), "fragmentos_menores_de_20px": int(sum(1 for z in sizes if z < 20)), "huecos_px": holes}
    print(f"     yaw {y:3d}°: area {int(s.sum()):5d} ancho {vist[y]['ancho']:3d} componentes {nc} (<20px: {vist[y]['fragmentos_menores_de_20px']}) huecos {holes}")
out["S2"] = vist

# ------------------------------------------------------------------ S3: choques — reproduzco, y pruebo si la medida ve una prenda que se despega del cuerpo
POSES = {"reposo": {}, "brazo_cruzado": {"upperarm_R": -35, "forearm_R": -70}, "paso": {"thigh_L": 20, "shin_L": -15, "thigh_R": -20, "upperarm_L": 25, "forearm_L": 15},
         "inclinado": {"torso": 12, "head": -8, "upperarm_R": 20}}


def cuerpo_sub(model, nombres):
    return dataclasses.replace(model, parts=[p for p in model.parts if p.name in nombres])


def cobertura(T, prenda, hueso):
    """fracción de la silueta del hueso que queda bajo la silueta de la prenda en esa pose."""
    _, sb = mesh3d.render(cuerpo_sub(m, {hueso}), T, size=(W, H), offset=(0, 0), yaw=0.0, mode="3d2d", supersample=2)
    _, sg = mesh3d.render(cuerpo_sub(m, {prenda}), T, size=(W, H), offset=(0, 0), yaw=0.0, mode="3d2d", supersample=2)
    sb, sg = sb > 0.5, sg > 0.5
    return float((sb & sg).sum() / max(1, sb.sum())), int(sb.sum())


pares = [("rodilleras@shin_L", "shin_L"), ("rodilleras@shin_R", "shin_R"), ("chaleco@thigh_L", "thigh_L"), ("chaleco@thigh_R", "thigh_R"), ("casco@forearm_R", "forearm_R")]
pen = {}
print("[S3] choques por pose; control propio: las prendas se quedan en el reposo mientras el hueso se mueve ('congelada')")
cov = {}
for nom, d in POSES.items():
    T = capas.matrices(m, capas.pose_relativa(m, d), ex)
    r = capas.penetraciones(m, T, ex)
    Tf = dict(T)
    for k in m.attach:
        Tf[k] = T0[k]
    rf = capas.penetraciones(m, Tf, ex)
    pen[nom] = {"atraviesa": r["atraviesa"], "invade": r["invade"], "congelada_atraviesa": rf["atraviesa"], "congelada_invade": rf["invade"]}
    print(f"     {nom:14s} atraviesa {r['atraviesa']:4d} invade {r['invade']:3d} | prendas congeladas: atraviesa {rf['atraviesa']:4d} invade {rf['invade']:4d}")
    if nom in ("reposo", "paso", "inclinado"):
        cov[nom] = {}
        for pr, hu in pares:
            c, area = cobertura(T, pr, hu)
            cf, _ = cobertura(Tf, pr, hu)
            cov[nom][f"{pr}→{hu}"] = {"cobertura": round(c, 3), "cobertura_si_la_prenda_se_queda": round(cf, 3), "area_hueso": area}
out["S3"] = {"choques": pen, "cobertura": cov}
print("[S3b] cobertura = fracción del hueso que queda bajo su prenda (la prenda sigue al hueso vs se queda quieta):")
for nom, d in cov.items():
    for k, v in d.items():
        print(f"     {nom:10s} {k:34s} sigue {v['cobertura']:.3f} | quieta {v['cobertura_si_la_prenda_se_queda']:.3f}")

# ------------------------------------------------------------------ S4: pincel — cuánto de la textura es pintado de frente y cuánto es copia suavizada
tot_f = tot_b = 0
copia = []
filas = []
for p in m.parts:
    f, bk = p.front, p.back
    al = f[..., 3] > 0.5
    n = int(al.sum())
    d = float(np.abs(f[..., :3] - bk[..., :3]).mean(-1)[al].mean()) if n else 0.0
    tot_f += n
    tot_b += int((bk[..., 3] > 0.5).sum())
    filas.append((p.name, n, d))
print("[S4] textura: texels de frente (pintados por la réplica) y de espalda (copia suavizada ×0,94 / color de pelo); diferencia media frente↔espalda por pieza:")
filas.sort(key=lambda t: t[2])
for nme, n, d in filas[:5] + filas[-4:]:
    print(f"     {nme:22s} texels {n:5d}  |frente−espalda| {d:.3f}")
print(f"     texels de frente {tot_f}, de espalda {tot_b} → la espalda es {100*tot_b/(tot_f+tot_b):.1f} % de la superficie texturada y ninguna se pintó con el procedimiento")
out["S4"] = {"texels_frente": tot_f, "texels_espalda": tot_b, "piezas": {n: {"texels": k, "dif_frente_espalda": round(d, 3)} for n, k, d in filas}}
inf = ex["inferidas_bajo_ropa"]
print(f"     celdas de cuerpo inferidas bajo la ropa: {inf} de {ex['cuerpo_celdas']} ({100*inf/ex['cuerpo_celdas']:.0f} %)")
out["S4"]["inferidas_bajo_ropa"] = inf; out["S4"]["cuerpo_celdas"] = ex["cuerpo_celdas"]

# ------------------------------------------------------------------ hoja visual: de frente / 30° / 60° / costado / espalda, huecos en rojo
bg = np.array([70, 72, 92], np.uint8)
cols = []
for y in (0, 30, 60, 90, 180):
    r, s = sil(m, T0, y)
    _, al = mesh3d.render(m, T0, size=(W, H), offset=(0, 0), yaw=y, mode="3d2d", supersample=2)
    img = (r * 255 * al[..., None] + bg * (1 - al[..., None])).astype(np.uint8)
    holes = ndi.binary_fill_holes(s) & ~s
    k = 3
    big = np.kron(img, np.ones((k, k, 1), np.uint8))
    hb = np.kron(holes, np.ones((k, k), bool))
    big[hb] = (255, 40, 40)
    cols.append(Image.fromarray(big))
ww = sum(c.width for c in cols) + 8 * (len(cols) - 1)
sheet = Image.new("RGB", (ww, cols[0].height + 40), (235, 235, 235))
x = 0
dr = ImageDraw.Draw(sheet)
for c, y in zip(cols, (0, 30, 60, 90, 180)):
    sheet.paste(c, (x, 40)); dr.text((x + 4, 4), f"yaw {y}°  huecos {vist[y]['huecos_px']} px", fill=(0, 0, 0), font=FONT)
    dr.text((x + 4, 22), f"comp. {vist[y]['componentes']}  ancho {vist[y]['ancho']}", fill=(60, 60, 60), font=FONT)
    x += c.width + 8
sheet.save(f"{SPD}/g6_vistas.png")
json.dump(out, open(f"{SPD}/g6_resultados.json", "w"), indent=1, default=float)
print(f"[fin] {time.time()-t0:.0f}s → g6_vistas.png, g6_resultados.json")
