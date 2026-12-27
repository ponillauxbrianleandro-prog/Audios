"""Medida OBJETIVA e independiente de la silueta: ¿el contorno cae donde la imagen tiene su borde más fuerte?
Para cada píxel del contorno se mira el perfil del gradiente (color) a lo largo de la normal, de −5 a +5 px, y se anota a qué distancia está su máximo.
Solo cuentan los puntos con borde fuerte (el perfil tiene un pico claro); en bordes borrosos (pelo, antialias) no hay dónde apoyarse y se informa cuántos son.
Controles: la misma máscara corrida 3 px (tiene que empeorar) y el modelo anterior (dc6c8eb)."""
import gzip, json, sys
import numpy as np
from scipy import ndimage as ndi
from PIL import Image
sys.path.insert(0, "/home/user/Audios/kernel")
from kernel_ai.character.replica import vector
from kernel_ai.character.replica import model as MM
REPO = "/home/user/Audios"; SP = "/tmp/claude-0/s/066029360061/scratchpad/audit"
ref = np.asarray(Image.open(f"{REPO}/kernel/tests/fixtures/refs_usuario/img2_realista_revolver.jpg").convert("RGB")).astype(np.float32)
H, W = ref.shape[:2]
sm = ndi.gaussian_filter(ref, (0.8, 0.8, 0))
gx = ndi.sobel(sm, axis=1) / 8.0; gy = ndi.sobel(sm, axis=0) / 8.0
gm = np.sqrt((gx ** 2 + gy ** 2).sum(-1))               # fuerza del borde de color

def mask_of(path):
    M = MM.expand(json.load(gzip.open(path, "rt", encoding="utf-8")))
    ring = [s for s in M["strokes"] if s["t"] == "poly" and s["l"] == "personaje" and s["st"] == "silueta"][0]["r"]
    return vector.fill_rings(ring, W, H)

def perfil(mask, dmax=5):
    m = mask.astype(np.float32)
    s = ndi.gaussian_filter(m, 1.5)
    ny, nx = ndi.sobel(s, axis=0), ndi.sobel(s, axis=1)   # apunta hacia adentro
    n = np.hypot(nx, ny) + 1e-9
    ox, oy = -nx / n, -ny / n                             # hacia afuera
    bnd = mask & ~ndi.binary_erosion(mask)
    ys, xs = np.nonzero(bnd)
    ds = np.arange(-dmax, dmax + 0.5, 0.5)
    prof = np.empty((len(ys), len(ds)), np.float32)
    for j, d in enumerate(ds):
        prof[:, j] = ndi.map_coordinates(gm, [ys + oy[ys, xs] * d, xs + ox[ys, xs] * d], order=1, mode="nearest")
    return ds, prof, ys, xs

def informe(nombre, mask, umbral=25.0):
    ds, prof, ys, xs = perfil(mask)
    pk = prof.max(1); base = np.median(prof, 1)
    fuerte = (pk > umbral) & (pk > 2.0 * base)
    d = ds[prof.argmax(1)]
    f = fuerte.sum()
    return {"nombre": nombre, "contorno_px": int(len(ys)), "borde_fuerte_%": round(100 * f / len(ys), 1), "mediana_|d|_px": float(np.median(np.abs(d[fuerte]))),
            "≤1_px_%": round(100 * float((np.abs(d[fuerte]) <= 1.0).mean()), 1), "≤1.5_px_%": round(100 * float((np.abs(d[fuerte]) <= 1.5).mean()), 1), "≤2.5_px_%": round(100 * float((np.abs(d[fuerte]) <= 2.5).mean()), 1),
            "d_medio_con_signo": round(float(d[fuerte].mean()), 2)}

nuevo = mask_of(f"{REPO}/demo/replica/img2_realista.replica.json.gz")
viejo = mask_of(f"{SP}/modelo_viejo_dc6c8eb.json.gz")
res = [informe("NUEVO (818417c)", nuevo), informe("VIEJO (dc6c8eb)", viejo), informe("control: nuevo corrido 3 px a la derecha", np.roll(nuevo, 3, 1)), informe("control: nuevo corrido 3 px abajo", np.roll(nuevo, 3, 0))]
for r in res: print(json.dumps(r, ensure_ascii=False))
print("área nuevo", int(nuevo.sum()), "| viejo", int(viejo.sum()), "| IoU nuevo-viejo", round(float((nuevo & viejo).sum() / (nuevo | viejo).sum()), 4))
# islas y agujeros chicos en la máscara nueva (limpieza del contorno)
for nombre, m in (("nuevo", nuevo), ("viejo", viejo)):
    lab, n = ndi.label(m); sizes = ndi.sum(m, lab, range(1, n + 1))
    holes, nh = ndi.label(~m); hs = ndi.sum(~m, holes, range(1, nh + 1))
    # el fondo exterior es el agujero que toca el borde de la imagen
    ext = set(np.unique(holes[0, :])) | set(np.unique(holes[-1, :])) | set(np.unique(holes[:, 0])) | set(np.unique(holes[:, -1])); ext.discard(0)
    inner = [(i + 1, s) for i, s in enumerate(hs) if (i + 1) not in ext]
    print(f"{nombre}: componentes {n} (tamaños {sorted([int(s) for s in sizes])[:6]}...) | agujeros internos {len(inner)}: {sorted([int(s) for _, s in inner])[:8]}")
