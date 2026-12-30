"""Cómo pinta el alumno una imagen que no es pixel art: fondo en degradado → silueta → partes en degradado → pinceladas de gruesas a finas que siguen la forma.

Cada pincelada se queda solo si acerca el lienzo a lo que está mirando. El color sale de lo que ve; el lienzo nunca recibe píxeles, solo instrucciones."""
from __future__ import annotations

import numpy as np
from scipy import ndimage as ndi

from ..character.replica import paint, vector
from . import juez, lienzo, observar
from .pixel import Banco, CRUZ, CUADRADO

RADIOS = (11.0, 5.5, 2.8, 1.5, 0.9, 0.7, 0.6)
UMBRALES = (40.0, 30.0, 20.0, 12.0, 8.0, 5.0, 3.0)            # diferencia media (suma RGB) de la celda para poner una pincelada
LARGOS = (3, 3, 3, 2, 1, 1, 1)                                # pasos a cada lado: las finas cortas copian la textura (medido: LPIPS 0,033)
META_PROPIA = {"ssim": 0.955, "de_region": 1.8, "dL_region": 2.5}   # el alumno se exige un poco más que el juez


def _degradado(banco: Banco, etapa, parte_id, ref, mascara, z, nivel):
    ys, xs = np.nonzero(mascara)
    if len(xs) < 12:
        return
    A = np.stack([np.ones(len(xs)), xs + 0.5, ys + 0.5], 1)
    col = ref[ys, xs].astype(np.float64)
    coef, *_ = np.linalg.lstsq(A, col, rcond=None)                # (3, 3): constante, pendiente x, pendiente y
    lum = coef @ np.array([0.299, 0.587, 0.114])
    d = np.array([lum[1], lum[2]])
    n = np.linalg.norm(d)
    d = d / n if n > 1e-9 else np.array([0.0, 1.0])
    cx, cy = xs.mean() + 0.5, ys.mean() + 0.5
    proy = (xs + 0.5 - cx) * d[0] + (ys + 0.5 - cy) * d[1]
    lo, hi = float(np.percentile(proy, 2)), float(np.percentile(proy, 98))
    if hi - lo < 1.0:
        lo, hi = lo - 1.0, hi + 1.0
    p0 = (cx + d[0] * lo, cy + d[1] * lo)
    p1 = (cx + d[0] * hi, cy + d[1] * hi)
    k = [lienzo.empaquetar(np.clip(np.rint(coef[0] + coef[1] * p[0] + coef[2] * p[1]), 0, 255)) for p in (p0, p1)]
    anillos = vector.rings_of(mascara)
    if not anillos:
        return
    banco.anotar(etapa, ["degradado", int(parte_id), anillos, k[0], k[1], int(round(p0[0] * 4)), int(round(p0[1] * 4)), int(round(p1[0] * 4)), int(round(p1[1] * 4))],
                 z=z, nivel=nivel, parte=parte_id if parte_id >= 0 else -1)


def _celdas_con_error(err: np.ndarray, celda: int, umbral: float, picos: bool) -> list:
    """(x, y) del peor píxel de cada celda que todavía difiere (en el orden de lectura de las celdas)."""
    H, W = err.shape
    ny, nx = -(-H // celda), -(-W // celda)
    borde = np.full((ny * celda, nx * celda), -1.0, np.float32)          # el error nunca es negativo: −1 = fuera de la imagen
    borde[:H, :W] = err
    b = borde.reshape(ny, celda, nx, celda).transpose(0, 2, 1, 3).reshape(ny, nx, celda * celda)
    dentro = b >= 0
    media = np.where(dentro, b, 0).sum(-1, dtype=np.float32) / dentro.sum(-1)
    sirve = media > umbral
    if picos:
        sirve |= b.max(-1) > 3 * umbral
    cy, cx = np.nonzero(sirve)
    iy, ix = np.divmod(b[cy, cx].argmax(-1), celda)
    return list(zip((cx * celda + ix).tolist(), (cy * celda + iy).tolist()))


def pinceladas(banco: Banco, ref: np.ndarray, radio: float, umbral: float, *, nivel: int, paso: int, mascara: np.ndarray | None = None, rng=None, largo: int = 3) -> int:
    """Una pasada de pinceladas de un grosor donde todavía hay diferencia. -> cuántas se quedaron."""
    H, W = ref.shape[:2]
    rng = rng or np.random.default_rng(1000 * nivel + paso)
    canvas = banco.lz.rgb
    tb = ref.astype(np.float32)
    lum = ndi.gaussian_filter(tb @ np.array([0.299, 0.587, 0.114], np.float32), max(0.7, radio / 2.0))
    gx, gy = ndi.sobel(lum, axis=1), ndi.sobel(lum, axis=0)
    err = np.abs(canvas - tb).sum(-1)
    if mascara is not None:
        err = err * mascara
    candidatos = _celdas_con_error(err, max(1, int(round(radio * 1.3))), umbral, radio <= 1.0)
    orden = rng.permutation(len(candidatos))
    puestas = 0
    paso_px = max(1.0, radio)
    tbl, gxl, gyl = tb.tolist(), gx.tolist(), gy.tolist()            # recorrer la curva en listas de Python es varias veces más rápido
    for i in orden:
        x, y = candidatos[i]
        col = tb[y, x]
        if np.abs(canvas[y, x] - col).sum() <= 4:
            continue
        dx, dy = -gyl[y][x], gxl[y][x]
        c0, c1, c2 = tbl[y][x]
        n = (dx * dx + dy * dy) ** 0.5
        if n < 1e-3:
            a = float(rng.random() * np.pi)
            dx, dy = np.cos(a), np.sin(a)
        else:
            dx, dy = dx / n, dy / n
        lados = []
        for signo in (1.0, -1.0):
            px, py = float(x), float(y)
            ux, uy = dx * signo, dy * signo
            pts = []
            for _ in range(largo):
                qx, qy = px + ux * paso_px, py + uy * paso_px
                ix, iy = int(round(qx)), int(round(qy))
                if not (0 <= ix < W and 0 <= iy < H):
                    break
                q0, q1, q2 = tbl[iy][ix]
                if abs(q0 - c0) + abs(q1 - c1) + abs(q2 - c2) > 36 or (mascara is not None and not mascara[iy, ix]):
                    break
                pts.append((qx, qy))
                nx, ny = -gyl[iy][ix], gxl[iy][ix]
                nn = (nx * nx + ny * ny) ** 0.5
                if nn > 1e-3:
                    nx, ny = nx / nn, ny / nn
                    if nx * ux + ny * uy < 0:
                        nx, ny = -nx, -ny
                    ux, uy = nx, ny
                px, py = qx, qy
            lados.append(pts)
        cadena = lados[1][::-1] + [(float(x), float(y))] + lados[0]
        if len(cadena) < 2:
            cadena = [(x - dx * 0.35, y - dy * 0.35), (float(x), float(y)), (x + dx * 0.35, y + dy * 0.35)]
        p0, p2 = np.array(cadena[0]), np.array(cadena[-1])
        medio = np.array(cadena[len(cadena) // 2])
        p1 = 2 * medio - (p0 + p2) / 2
        p = [int(round(v * 4)) for v in (p0[0] + 0.5, p0[1] + 0.5, p1[0] + 0.5, p1[1] + 0.5, p2[0] + 0.5, p2[1] + 0.5)]
        k2 = -1
        if radio >= 1.5 and len(cadena) >= 2:
            a = tb[min(H - 1, max(0, int(round(p0[1])))), min(W - 1, max(0, int(round(p0[0]))))]
            b = tb[min(H - 1, max(0, int(round(p2[1])))), min(W - 1, max(0, int(round(p2[0]))))]
            k, k2 = lienzo.empaquetar(a), lienzo.empaquetar(b)
        else:
            k = lienzo.empaquetar(col)
        op = ["trazo", *p, int(round(2 * radio * 10)), k, k2, 100, 0]
        st = {"p": p, "w": op[7], "k": k, "al": 100, "tx": 0}
        if k2 >= 0:
            st["k2"] = k2
        caja = paint.stroke_box(st, W, H)
        if caja is None:
            continue
        y0, y1, x0, x1 = caja
        antes = canvas[y0:y1, x0:x1].copy()
        e0 = float(np.abs(antes - tb[y0:y1, x0:x1]).sum())
        paint.stamp(canvas, st)
        if float(np.abs(canvas[y0:y1, x0:x1] - tb[y0:y1, x0:x1]).sum()) >= e0:
            canvas[y0:y1, x0:x1] = antes
            continue
        banco.cu.anotar("trazos", op, z=nivel * 100 + paso, nivel=nivel)
        puestas += 1
    return puestas


def control_propio(ref: np.ndarray, img: np.ndarray) -> dict:
    """Lo que el alumno puede comprobar mirando: parecido estructural y color por zona. -> cifras y máscara de zonas flojas."""
    from ..evaluation.metrics import ssim
    a, b = ref.astype(np.float32) / 255.0, img.astype(np.float32) / 255.0
    s = ssim(a, b)
    la, lb = juez.lab(ref), juez.lab(img)
    de = juez.de2000(la, lb)
    h, w = ref.shape[:2]
    flojas = np.zeros((h, w), bool)
    peor_de = peor_dl = 0.0
    for sy, sx in juez._regiones(h, w, 16):
        v, dl = float(de[sy, sx].mean()), float(abs(la[sy, sx, 0].mean() - lb[sy, sx, 0].mean()))
        if v > META_PROPIA["de_region"] or dl > META_PROPIA["dL_region"]:
            flojas[sy, sx] = True
    for sy, sx in juez._regiones(h, w):
        peor_de = max(peor_de, float(de[sy, sx].mean()))
        peor_dl = max(peor_dl, float(abs(la[sy, sx, 0].mean() - lb[sy, sx, 0].mean())))
    ok = s >= META_PROPIA["ssim"] and not flojas.any()
    return {"ok": ok, "ssim": round(float(s), 4), "de_region_max": round(peor_de, 3), "dL_region_max": round(peor_dl, 3), "flojas": flojas}


def afinar(banco: Banco, ref: np.ndarray, *, nivel: int, mascara: np.ndarray | None = None, rondas: int = 8) -> dict:
    """Repite pinceladas finas donde el control propio todavía falla, hasta que pase o dos rondas seguidas ya no mejoren."""
    c = control_propio(ref, banco.lz.imagen())
    mejor, sin_mejora = c["ssim"], 0
    for r in range(rondas):
        if c["ok"] and mascara is None:
            break
        zonas = c["flojas"].copy()
        if c["ssim"] < META_PROPIA["ssim"]:
            err = np.abs(banco.lz.rgb - ref.astype(np.float32)).sum(-1)
            zonas |= ndi.uniform_filter(err, 3) > max(3.0, float(np.percentile(err, 90)))
        if mascara is not None:
            zonas &= mascara
        if not zonas.any():
            break
        n = pinceladas(banco, ref, 0.7 if r % 2 == 0 else 1.2, max(3.0, 6.0 - r), nivel=nivel, paso=10 + r, mascara=ndi.binary_dilation(zonas, iterations=1), largo=1)
        c = control_propio(ref, banco.lz.imagen())
        sin_mejora = sin_mejora + 1 if c["ssim"] - mejor < 0.001 else 0
        mejor = max(mejor, c["ssim"])
        if not n or sin_mejora >= 2:
            break
    return c


def anotar_pintura(cu, ref: np.ndarray, obs: dict, cerebro=None, nivel: int = 1) -> dict:
    h, w = ref.shape[:2]
    fig = obs["figura"]
    mapa, nombres = observar.mapa_de_partes(ref, obs)
    banco = Banco(cu)
    cu.anclas = {n: [round(float(v[0]), 1), round(float(v[1]), 1)] for n, v in obs.get("puntos", {}).items() if not n.startswith(("mano", "cara_"))}
    fondo = ~fig
    media = ref[fondo].mean(0) if fondo.any() else ref.reshape(-1, 3).mean(0)
    banco.anotar("fondo", ["fondo", cu.color(np.rint(media).astype(int))], z=-1, nivel=nivel)
    if fondo.any():
        lleno = fondo | (fig & ndi.binary_closing(fondo, structure=CUADRADO, iterations=2))
        _degradado(banco, "fondo", -2, ref, lleno if lleno.any() else fondo, 0, nivel)
    if fig.any():
        banco.anotar("silueta", ["forma", -3, vector.rings_of(fig), cu.color(np.rint(ref[fig].mean(0)).astype(int))], z=0, nivel=nivel)
        orden = observar.orden_de_partes(mapa, obs, len(nombres))
        despues = {}
        acumulado = np.zeros((h, w), bool)
        for z in reversed(range(len(orden))):
            despues[z] = acumulado.copy()
            acumulado |= mapa == orden[z]
        for z, i in enumerate(orden):
            ys, xs = np.nonzero(mapa == i)
            pid = cu.parte(nombres[i][0], nombres[i][1], [xs.min(), ys.min(), xs.max() + 1, ys.max() + 1], z)
            pm = mapa == i
            _degradado(banco, "partes", pid, ref, pm | (ndi.binary_fill_holes(pm) & despues[z]), z, nivel)
    pasadas = []
    for paso, (radio, umbral, largo) in enumerate(zip(RADIOS, UMBRALES, LARGOS)):
        pasadas.append(pinceladas(banco, ref, radio, umbral, nivel=nivel, paso=paso, largo=largo))
    c = afinar(banco, ref, nivel=nivel)
    return {"reglas": [], "hipotesis": 0, "pinceladas_por_pasada": pasadas, "control": {k: v for k, v in c.items() if k != "flojas"}}
