"""Auditoría independiente del traspaso de estilo (style/transferir.py) del hijo.
Preguntas:
 1. ¿Mejora la transferencia más que un simple CAMBIO DE PALETA (control)?  -> controles P1 (paleta por rango de luz) y P2 (restilar sin contorno).
 2. ¿Qué pasa con los descriptores que la transferencia NO usa (brillos de 1 px, densidad de detalle, desvío de tono) y con descriptores reservados (held-out) espaciales?
 3. Imágenes A | A→B | B  y  B | B→A | A para mirar a ojo.
Se corre con  /opt/kernel-engine/venv/bin/python -I  desde /home/user/Audios (con el paquete en el path).
"""
import copy
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, "/home/user/Audios/kernel")
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as ndi

from kernel_ai.character.replica import build, paint, seer, train
from kernel_ai.style import descriptores as D
from kernel_ai.style import transferir as T

REFS = Path("/home/user/Audios/kernel/tests/fixtures/refs_usuario")
OUT = Path("/tmp/claude-0/s/066029360061/scratchpad/audit/estilo")
OUT.mkdir(parents=True, exist_ok=True)
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def cargar(nombre):
    u8 = np.asarray(Image.open(REFS / nombre).convert("RGB"))
    t0 = time.time()
    model, _, seen = train.fit(u8, seer.see(u8))
    print(f"  {nombre}: fit {time.time() - t0:.1f}s, {len(model['strokes'])} trazos", flush=True)
    return seen, model, u8


# ------------------------------------------------------------------ controles de paleta (NO tocan silueta ni contorno)
def paleta_por_rango(a, b):
    """P1: cada color de A (ordenado por luz) toma el color de B que ocupa el mismo cuantil de luz (especificación de histograma con la paleta de B). Nada más."""
    out = copy.deepcopy(a)
    LA, LB = D._layer(out), D._layer(b)
    labA, labB = D._hex_lab(out.palette), D._hex_lab(b.palette)
    ua, ca = np.unique(LA.idx[LA.idx >= 0], return_counts=True)
    ub, cb = np.unique(LB.idx[LB.idx >= 0], return_counts=True)
    oa, ob = ua[np.argsort(labA[ua, 0])], ub[np.argsort(labB[ub, 0])]
    cuma = np.cumsum(ca[np.argsort(labA[ua, 0])]) / ca.sum()
    cumb = np.cumsum(cb[np.argsort(labB[ub, 0])]) / cb.sum()
    mid = cuma - (ca[np.argsort(labA[ua, 0])] / ca.sum()) / 2
    base = len(out.palette)
    out.palette = list(out.palette) + list(b.palette)
    idx = LA.idx.copy()
    for c, q in zip(oa, mid):
        j = int(np.searchsorted(cumb, q))
        j = min(j, len(ob) - 1)
        idx[LA.idx == c] = base + int(ob[j])
    LA.idx = idx
    return out


# ------------------------------------------------------------------ descriptores reservados (held-out): espaciales, que la transferencia no usa ni optimiza
def reservados(seen):
    L = D._layer(seen)
    idx, m = L.idx, L.idx >= 0
    lab = D._hex_lab(seen.palette)
    cells = max(1, int(m.sum()))
    # bordes internos de color: pares 4-vecinos dentro del personaje con distinto índice (por cada 100 celdas)
    pares = 0
    for dy, dx in ((0, 1), (1, 0)):
        a = idx[: idx.shape[0] - dy, : idx.shape[1] - dx]
        b = idx[dy:, dx:]
        ok = (a >= 0) & (b >= 0)
        pares += int(((a != b) & ok).sum())
    borde_interno = pares / cells * 100
    # tamaño medio de región de un mismo color (componentes 4-conexas)
    tams = []
    for c in np.unique(idx[m]):
        lbl, n = ndi.label(idx == c)
        if n:
            tams += list(np.bincount(lbl.ravel())[1:])
    region_media = float(np.mean(tams))
    n_reg = len(tams) / cells * 100
    # celdas aisladas (los 4 vecinos distintos y adentro)
    pad = np.pad(idx, 1, constant_values=-1)
    vec = np.stack([pad[:-2, 1:-1], pad[2:, 1:-1], pad[1:-1, :-2], pad[1:-1, 2:]])
    aislada = m & np.all((vec != idx) , axis=0)
    aisladas = float(aislada.sum() / cells * 100)
    # tablero (dithering): ventanas 2x2 con patrón a b / b a (a != b) dentro del personaje
    a, b, c, d = idx[:-1, :-1], idx[:-1, 1:], idx[1:, :-1], idx[1:, 1:]
    ok = (a >= 0) & (b >= 0) & (c >= 0) & (d >= 0)
    tablero = float((((a == d) & (b == c) & (a != b)) & ok).sum() / cells * 100)
    # dirección de la luz: centroide de luz relativo al centroide de la silueta (fracción del ancho/alto)
    ys, xs = np.nonzero(m)
    Lm = lab[idx[m], 0]
    wL = Lm - Lm.min() + 1e-3
    cx = (xs * wL).sum() / wL.sum() - xs.mean()
    cy = (ys * wL).sum() / wL.sum() - ys.mean()
    W, H = xs.max() - xs.min() + 1, ys.max() - ys.min() + 1
    # luz arriba/abajo (media de luz de la mitad de arriba menos la de abajo)
    mid = (ys.min() + ys.max()) / 2
    top = float(Lm[ys < mid].mean() - Lm[ys >= mid].mean())
    return {"borde_interno_x100": borde_interno, "region_media": region_media, "regiones_x100": n_reg, "aisladas_pct": aisladas, "tablero_pct": tablero,
            "luz_dx": float(cx / W * 100), "luz_dy": float(cy / H * 100), "luz_arriba_menos_abajo": top}


ESC_RES = {"borde_interno_x100": 20.0, "region_media": 3.0, "regiones_x100": 5.0, "aisladas_pct": 1.0, "tablero_pct": 0.5, "luz_dx": 2.0, "luz_dy": 2.0, "luz_arriba_menos_abajo": 3.0}


def rel(x, y, esc):
    return abs(x - y) / (max(abs(x), abs(y)) + esc)


def dist_res(a, b):
    return float(np.mean([rel(a[k], b[k], ESC_RES[k]) for k in ESC_RES]))


def desc_pix(seen, model_or_n):
    n = len(build.build(seen)["strokes"])
    return D.pixel(seen, n)


def tabla(titulo, A, B, variantes):
    """variantes: dict nombre -> Seen. Imprime por descriptor: valor / distancia relativa a B de A y de cada variante (los descriptores se calculan UNA vez por variante)."""
    dA, dB = desc_pix(A, None), desc_pix(B, None)
    rA, rB = reservados(A), reservados(B)
    dV = {n: desc_pix(V, None) for n, V in variantes.items()}
    rV = {n: reservados(V) for n, V in variantes.items()}
    nombres = list(variantes)
    res = {}
    print(f"\n=== {titulo} ===")
    print(f"{'descriptor':26s} {'A':>9s} {'B':>9s} | " + " ".join(f"{n[:14]:>14s}" for n in nombres) + "   (cada columna: valor / dist.rel.a B)")
    for k in D.PIXEL_KEYS:
        row = f"{k:26s} {dA[k]:9.2f} {dB[k]:9.2f} | " + " ".join(f"{dV[n][k]:7.2f}/{D._rel(k, dV[n][k], dB[k]):5.2f}" for n in nombres)
        print(row + f"   [A→B: {D._rel(k, dA[k], dB[k]):.2f}]")
    for k in ESC_RES:
        row = f"{k:26s} {rA[k]:9.2f} {rB[k]:9.2f} | " + " ".join(f"{rV[n][k]:7.2f}/{rel(rV[n][k], rB[k], ESC_RES[k]):5.2f}" for n in nombres)
        print(row + f"   [A→B: {rel(rA[k], rB[k], ESC_RES[k]):.2f}] (reservado)")
    print("-- resumen (distancia media a B; menor = más cerca) --")
    sin_uso = [k for k in D.PIXEL_KEYS if k in ("brillos_de_1px", "densidad_de_detalle", "desvio_de_tono")]
    usados = [k for k in D.PIXEL_KEYS if k not in sin_uso]
    todos = {"A (sin cambiar)": (dA, rA)}
    todos.update({n: (dV[n], rV[n]) for n in nombres})
    for n, (d_, r_) in todos.items():
        r = {"todos": D.distancia(d_, dB, D.PIXEL_KEYS), "los_que_usa": D.distancia(d_, dB, usados), "NO_usa": D.distancia(d_, dB, sin_uso), "reservados": dist_res(r_, rB)}
        res[n] = r
        print(f"  {n:30s} " + "  ".join(f"{kk}={vv:.3f}" for kk, vv in r.items()))
    return res


# ------------------------------------------------------------------ imágenes para mirar
def render(seen):
    model = build.build(seen)
    return paint.repaint(model)


def hoja(titulo, trios, ruta, zoom=3):
    fnt = ImageFont.truetype(FONT, 15)
    imgs = []
    for nombre, arr in trios:
        im = Image.fromarray(arr).convert("RGB")
        im = im.resize((im.width * zoom, im.height * zoom), Image.NEAREST)
        imgs.append((nombre, im))
    W = sum(i.width for _, i in imgs) + 12 * (len(imgs) + 1)
    H = max(i.height for _, i in imgs) + 56
    sheet = Image.new("RGB", (W, H), (240, 240, 240))
    d = ImageDraw.Draw(sheet)
    d.text((10, 6), titulo, fill=(0, 0, 0), font=fnt)
    x = 12
    for nombre, im in imgs:
        d.text((x, 30), nombre, fill=(0, 0, 0), font=fnt)
        sheet.paste(im, (x, 52))
        x += im.width + 12
    sheet.save(ruta)


def recorte_personaje(arr, seen):
    ys, xs = np.nonzero(seen.char_mask)                       # silueta medida (píxeles); la restilada tiene la misma silueta
    y0, y1 = max(0, ys.min() - 6), min(arr.shape[0], ys.max() + 7)
    x0, x1 = max(0, xs.min() - 6), min(arr.shape[1], xs.max() + 7)
    return arr[y0:y1, x0:x1]


if __name__ == "__main__":
    t0 = time.time()
    print("cargando referencias (ajuste de la réplica de cada una)…", flush=True)
    V, mv, uv = cargar("img1_pixel_vaquera.jpg")
    S, ms, us = cargar("img3_pixel_soldado_logo.jpg")
    allres = {}
    for nombre, A, B, uA, uB in (("vaquera→soldado", V, S, uv, us), ("soldado→vaquera", S, V, us, uv)):
        full, info = T.restilar(A, B)
        sin_contorno, _ = T.restilar(A, B, contorno=False)
        p1 = paleta_por_rango(A, B)
        ctrl_aa, _ = T.restilar(A, A)
        # control de «paleta de B pegada al azar» para ver que la métrica no se deja engañar por cualquier cambio
        rng = np.random.default_rng(1)
        azar = copy.deepcopy(A)
        LA = D._layer(azar)
        usedA = np.unique(LA.idx[LA.idx >= 0])
        pb = list(B.palette)
        azar.palette = list(azar.palette) + pb
        perm = rng.integers(0, len(pb), len(usedA))
        idx = LA.idx.copy()
        for c, j in zip(usedA, perm):
            idx[LA.idx == c] = len(A.palette) + int(j)
        LA.idx = idx
        res = tabla(nombre, A, B, {"restilar (completo)": full, "restilar sin contorno": sin_contorno, "P1 paleta por rango": p1, "control azar (colores de B)": azar, "restilar A→A": ctrl_aa})
        allres[nombre] = res
        # imágenes
        imA, imB = recorte_personaje(render(A), A), recorte_personaje(render(B), B)
        hoja(f"{nombre}:  A | restilar completo | P1 solo paleta | B (el estilo objetivo)",
             [("A", imA), ("restilar completo", recorte_personaje(render(full), full)), ("P1: solo paleta por rango", recorte_personaje(render(p1), p1)), ("B", imB)],
             OUT / f"hoja_{nombre.replace('→', '_a_')}.png", zoom=3 if nombre.startswith("vaq") else 2)
    (OUT / "resultados.json").write_text(json.dumps(allres, indent=1, ensure_ascii=False))
    print(f"\nlisto en {time.time() - t0:.0f}s -> {OUT}", flush=True)
