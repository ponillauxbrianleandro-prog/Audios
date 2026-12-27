"""Auditoría independiente de la réplica pintada (G3): ¿qué dice el modelo, se repinta igual sin la imagen, y las métricas aguantan con otra medición?"""
import gzip, json, sys, time, hashlib
import numpy as np
from scipy import ndimage as ndi
from PIL import Image
sys.path.insert(0, "/home/user/Audios/kernel")
from kernel_ai.character.replica import paint, vector, pintado
from kernel_ai.character.replica import model as MM

REPO = "/home/user/Audios"
M = MM.expand(json.load(gzip.open(f"{REPO}/demo/replica/img2_realista.replica.json.gz", "rt", encoding="utf-8")))
W, H = M["size"]
ref = np.asarray(Image.open(f"{REPO}/kernel/tests/fixtures/refs_usuario/img2_realista_revolver.jpg").convert("RGB"))
assert ref.shape[:2] == (H, W), ref.shape
sk = json.load(open(f"{REPO}/kernel/tests/fixtures/refs_usuario/img2_realista_revolver.boceto.json"))
regions = {k: tuple(v) for k, v in sk["regiones"].items()}

# 1) el modelo: qué hay adentro
br = [s for s in M["strokes"] if s["t"] == "brush"]
poly = [s for s in M["strokes"] if s["t"] == "poly"]
print(f"trazos: {len(M['strokes'])} (pinceladas {len(br)}, polígonos {len(poly)}) | tipos: {sorted({s['t'] for s in M['strokes']})}")
w = np.array([s["w"] / 10.0 for s in br]); a = np.array([s.get("a", 0) for s in br], float)
for lay in ("escenario", "personaje"):
    sel = np.array([s["l"] == lay for s in br]); print(f"  capa {lay}: {int(sel.sum())} pinceladas")
for lim in (1.0, 1.4, 2.0, 3.2, 5.2):
    print(f"  ancho ≤ {lim:>3} px: {100 * (w <= lim + 1e-6).mean():5.1f} % de las pinceladas")
print(f"  ancho > 5.2 px: {100 * (w > 5.2).mean():.1f} % | ancho máx {w.max():.1f} | largo mediana {np.median(a):.1f} px, p90 {np.percentile(a, 90):.1f}, máx {a.max():.0f}")
for lim in (3, 4, 6):
    print(f"  largo ≤ {lim} px: {100 * (a <= lim).mean():.1f} %")
print(f"  con color propio en cada extremo (k2): {100 * np.mean(['k2' in s for s in br]):.1f} % | con textura: {100 * np.mean([s.get('tx', 0) > 0 for s in br]):.1f} %")
st = {}
for s in br:
    st.setdefault(s["st"], []).append(s["w"] / 10.0)
for k, v in st.items():
    v = np.array(v); print(f"  etapa {k}: {len(v)} pinceladas, ancho mediana {np.median(v):.1f} px")
import os
print(f"tamaño: modelo {os.path.getsize(f'{REPO}/demo/replica/img2_realista.replica.json.gz'):,} B (gz) | JPEG original {os.path.getsize(f'{REPO}/kernel/tests/fixtures/refs_usuario/img2_realista_revolver.jpg'):,} B | PNG réplica {os.path.getsize(f'{REPO}/demo/replica/img2_realista_replica.png'):,} B")

# 2) repintar solo con el modelo y comparar con el PNG publicado
t0 = time.time(); img = paint.repaint(M); dt = time.time() - t0
pub = np.asarray(Image.open(f"{REPO}/demo/replica/img2_realista_replica.png").convert("RGB"))
print(f"repintado en {dt:.0f} s | igual al PNG publicado: {bool((img == pub).all())} | píxeles distintos: {int((img != pub).any(-1).sum())}")

# 3) máscara del personaje = el recorte del polígono «silueta» de su capa
ring = [s for s in poly if s["l"] == "personaje" and s["st"] == "silueta"][0]["r"]
mask = vector.fill_rings(ring, W, H)
print(f"silueta: {int(mask.sum())} px ({100 * mask.mean():.1f} % de la imagen)")

# 4) métricas: las del hijo, sin erosión, y con otras implementaciones
ga, gb = pintado._gray(img), pintado._gray(ref)
inner = ndi.binary_erosion(mask, iterations=3)
print(f"SSIM del hijo, personaje con banda de 3 px adentro excluida: {pintado._ssim(ga, gb, inner):.4f}")
print(f"SSIM del hijo, personaje ENTERO (sin excluir el borde):       {pintado._ssim(ga, gb, mask):.4f}")
band = mask & ~inner
print(f"SSIM del hijo, SOLO la banda del borde (3 px adentro):         {pintado._ssim(ga, gb, band):.4f}")
fuera = ndi.binary_dilation(mask, iterations=6) & ~mask
print(f"SSIM del hijo, banda de 6 px AFUERA del personaje:             {pintado._ssim(ga, gb, fuera):.4f}")
from skimage.metrics import structural_similarity as ssim
smap = ssim(gb, ga, data_range=255, gaussian_weights=True, sigma=1.5, use_sample_covariance=False, full=True)[1]
smap7 = ssim(gb, ga, data_range=255, win_size=7, full=True)[1]
print(f"skimage SSIM (gauss 11, σ1.5) personaje erosionado {smap[inner].mean():.4f} | entero {smap[mask].mean():.4f} | toda la imagen {smap.mean():.4f}")
print(f"skimage SSIM (ventana 7 uniforme) personaje erosionado {smap7[inner].mean():.4f} | entero {smap7[mask].mean():.4f} | toda {smap7.mean():.4f}")
smc = ssim(ref, img, data_range=255, channel_axis=2, gaussian_weights=True, sigma=1.5, use_sample_covariance=False, full=True)[1].mean(-1)
print(f"skimage SSIM por canal RGB (gauss 11) personaje erosionado {smc[inner].mean():.4f} | entero {smc[mask].mean():.4f}")
for name, (x0, y0, x1, y1) in regions.items():
    m = np.zeros_like(mask); m[y0:y1, x0:x1] = True
    print(f"  región {name:9s} {x1 - x0}×{y1 - y0} px: SSIM hijo {pintado._ssim(ga, gb, m):.4f} | skimage {smap[m].mean():.4f} | dentro del personaje {100 * (m & mask).sum() / m.sum():.0f} % de la caja")
# ΔE
from kernel_ai.character.replica import seer
de = np.linalg.norm(seer.to_lab100(img) - seer.to_lab100(ref), axis=2)
print(f"ΔE (el del hijo, Lab/100) personaje erosionado: media {de[inner].mean():.3f}, p95 {np.percentile(de[inner], 95):.2f} | entero: media {de[mask].mean():.3f}, p95 {np.percentile(de[mask], 95):.2f}, p99 {np.percentile(de[mask], 99):.2f}")
from skimage.color import rgb2lab, deltaE_ciede2000
d00 = deltaE_ciede2000(rgb2lab(ref), rgb2lab(img))
print(f"ΔE2000 (estándar CIE) personaje: media {d00[mask].mean():.3f}, p95 {np.percentile(d00[mask], 95):.2f}, p99 {np.percentile(d00[mask], 99):.2f} | toda la imagen media {d00.mean():.3f}")
print(f"PSNR toda {10 * np.log10(255 ** 2 / ((img.astype(float) - ref) ** 2).mean()):.2f} dB | personaje {10 * np.log10(255 ** 2 / ((img.astype(float) - ref)[mask] ** 2).mean()):.2f} dB")
np.save("/tmp/claude-0/s/066029360061/scratchpad/audit/mask_g3.npy", mask); np.save("/tmp/claude-0/s/066029360061/scratchpad/audit/img_g3.npy", img)

# 5) ¿el contorno medido sigue los bordes reales de la imagen? (si lo desplazo, el borde debería empeorar)
g = ndi.gaussian_filter(gb, 1.0); mag = np.hypot(ndi.sobel(g, 0), ndi.sobel(g, 1))
def score(m):
    b = m & ~ndi.binary_erosion(m); return float(mag[b].mean())
base = score(mask)
res = []
for dy in range(-6, 7, 2):
    for dx in range(-6, 7, 2):
        if (dx, dy) != (0, 0):
            res.append(score(np.roll(np.roll(mask, dy, 0), dx, 1)))
print(f"borde del contorno: fuerza media del gradiente = {base:.1f}; con la máscara corrida ±2..6 px: media {np.mean(res):.1f}, máx {np.max(res):.1f} → el contorno medido {'SÍ' if base > np.max(res) else 'NO'} es el que más se pega a los bordes")
# 6) ¿tan pegada al borde como un detector independiente? (Canny de OpenCV)
import cv2
edges = cv2.Canny(ref, 40, 120) > 0
bnd = mask & ~ndi.binary_erosion(mask)
dist_edge = ndi.distance_transform_edt(~edges)
print(f"borde de la máscara a ≤ 1.5 px de un borde Canny: {100 * (dist_edge[bnd] <= 1.5).mean():.1f} % (referencia: la misma forma corrida 5 px: {100 * (dist_edge[np.roll(bnd, 5, 1)] <= 1.5).mean():.1f} %)")
