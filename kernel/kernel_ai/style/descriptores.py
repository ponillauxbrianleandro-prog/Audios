"""Descriptores de estilo medidos sobre una réplica (no sobre «a ojo»). Cada uno es un número con nombre; la distancia entre estilos es la diferencia relativa media."""
from __future__ import annotations

import numpy as np
from scipy import ndimage as ndi

from ..character.replica import paint, seer
from ..vision import color

PIXEL_KEYS = ("colores", "largo_de_rampa", "salto_de_luz", "desvio_de_tono", "contorno_oscuro", "contorno_luz", "brillos_de_1px", "densidad_de_detalle", "croma", "contraste", "armonia")
PINTADO_KEYS = ("pincelada_ancho", "pincelada_largo", "dureza_de_borde", "luz_clave_relleno", "textura", "croma", "contraste", "grading_b")


def _hex_lab(palette):
    rgb = np.array([[int(h[i:i + 2], 16) for i in (1, 3, 5)] for h in palette], np.float32) / 255.0
    return color.rgb_to_oklab(rgb) * 100.0


def _layer(seen_or_layers, name="personaje"):
    return next(L for L in seen_or_layers.layers if L.name == name)


def pixel(seen, strokes: int | None = None) -> dict:
    """Descriptores de pixel art del personaje de una réplica (`seer.Seen`). `strokes`: cantidad de trazos del modelo (densidad de detalle)."""
    L = _layer(seen)
    idx = L.idx
    m = idx >= 0
    lab = _hex_lab(seen.palette)
    used, counts = np.unique(idx[m], return_counts=True)
    w = counts / counts.sum()
    lc = lab[used]
    chroma = np.hypot(lc[:, 1], lc[:, 2])
    hue = np.degrees(np.arctan2(lc[:, 2], lc[:, 1])) % 360
    # rampas: colores de un mismo matiz (30°) y croma apreciable, ordenados por luz
    bins = (hue // 30).astype(int)
    ramp_len, dL, dH = [], [], []
    for b in np.unique(bins[chroma > 4]):
        sel = np.nonzero((bins == b) & (chroma > 4))[0]
        if len(sel) < 2:
            continue
        o = sel[np.argsort(lc[sel, 0])]
        ramp_len.append(len(o))
        dL += list(np.diff(lc[o, 0]))
        hh = np.unwrap(np.radians(hue[o]))
        dH += list(np.abs(np.degrees(np.diff(hh))))
    # contorno: celdas del borde de la silueta
    er = ndi.binary_erosion(m, structure=ndi.generate_binary_structure(2, 1), border_value=0)
    edge = m & ~er
    inner = er & ~ndi.binary_erosion(er, structure=ndi.generate_binary_structure(2, 1), border_value=0)
    Ledge = lab[idx[edge], 0] if edge.any() else np.array([50.0])
    Lall = lab[idx[m], 0]
    Linner = lab[idx[inner], 0] if inner.any() else Lall
    dark = float((Ledge < np.percentile(Lall, 15)).mean())
    light_edge = float(np.median(Ledge) - np.median(Linner))
    # brillos de un píxel: celdas mucho más claras que todos sus vecinos
    Lmap = np.where(m, lab[np.maximum(idx, 0), 0], np.nan)
    pad = np.pad(Lmap, 1, constant_values=np.nan)
    neigh = np.stack([pad[1 + dy: pad.shape[0] - 1 + dy, 1 + dx: pad.shape[1] - 1 + dx] for dy in (-1, 0, 1) for dx in (-1, 0, 1) if (dy, dx) != (0, 0)])
    with np.errstate(invalid="ignore"):
        nmax = np.nanmax(np.where(np.isnan(neigh), -1e9, neigh), axis=0)
    spark = m & (Lmap > nmax + 12.0) & (Lmap > np.percentile(Lall, 85))
    cells = int(m.sum())
    return {
        "colores": float(len(used)), "largo_de_rampa": float(np.mean(ramp_len)) if ramp_len else 1.0, "salto_de_luz": float(np.mean(np.abs(dL))) if dL else 0.0,
        "desvio_de_tono": float(np.mean(dH)) if dH else 0.0, "contorno_oscuro": dark, "contorno_luz": light_edge, "brillos_de_1px": float(spark.sum() / max(1, cells) * 100.0),
        "densidad_de_detalle": float((strokes or 0) / max(1, cells) * 100.0) if strokes else 0.0,
        "croma": float((chroma * w).sum()), "contraste": float(np.percentile(Lall, 95) - np.percentile(Lall, 5)),
        "armonia": float(np.degrees(np.sqrt(-2 * np.log(max(1e-6, np.hypot((np.cos(np.radians(hue)) * w * (chroma > 4)).sum(), (np.sin(np.radians(hue)) * w * (chroma > 4)).sum()) / max(1e-6, (w * (chroma > 4)).sum())))))),
    }


def pintado(model: dict, img: np.ndarray, mask: np.ndarray) -> dict:
    """Descriptores de pintura: ADN de pincelada (de las etapas finas), dureza de borde, luz, textura, croma, contraste y color de conjunto."""
    # ADN de pincelada: de las etapas GRUESAS (partes + volumen: unas miles de pinceladas que deciden cómo se construye el volumen); las ~200 mil del detalle fino son el costo de igualar el grano
    # de la foto y se informan aparte (`pincelada_ancho_detalle`), no definen el estilo
    br = [s for s in model["strokes"] if s["t"] == "brush" and s["l"] == "personaje" and s["st"] in ("partes", "volumen")]
    fino = [s for s in model["strokes"] if s["t"] == "brush" and s["l"] == "personaje" and s["st"] == "detalle"]
    w = np.array([s["w"] / 10.0 for s in br]) if br else np.array([1.0])
    ln = np.array([s.get("a", 1) for s in br], float) if br else np.array([1.0])
    gray = img.astype(np.float64) @ np.array([0.299, 0.587, 0.114])
    gm = np.hypot(ndi.sobel(gray, 0), ndi.sobel(gray, 1))
    ring = ndi.binary_dilation(mask, iterations=2) & ~ndi.binary_erosion(mask, iterations=2)
    lab = color.rgb_to_oklab(img.astype(np.float32) / 255.0) * 100.0
    Lc = lab[..., 0][mask]
    hp = gray - ndi.gaussian_filter(gray, 1.5)
    ch = np.hypot(lab[..., 1], lab[..., 2])[mask]
    return {
        "pincelada_ancho": float(np.median(w)), "pincelada_largo": float(np.median(ln)), "dureza_de_borde": float(gm[ring].mean()),
        "luz_clave_relleno": float(np.percentile(Lc, 95) / max(1e-3, np.percentile(Lc, 25))), "textura": float((hp[mask] ** 2).mean()), "croma": float(ch.mean()),
        "contraste": float(np.percentile(Lc, 95) - np.percentile(Lc, 5)), "grading_b": float(lab[..., 2][mask].mean()),
        "pincelada_ancho_detalle": float(np.median([s["w"] / 10.0 for s in fino])) if fino else 0.0, "pinceladas_gruesas": float(len(br)), "pinceladas_finas": float(len(fino)),
    }


# piso de escala de cada descriptor: una diferencia de 0,03 en algo que vale 0 no es una diferencia de estilo
ESCALA = {"colores": 5.0, "largo_de_rampa": 1.0, "salto_de_luz": 2.0, "desvio_de_tono": 2.0, "contorno_oscuro": 0.2, "contorno_luz": 5.0, "brillos_de_1px": 0.3, "densidad_de_detalle": 10.0,
          "croma": 0.5, "contraste": 8.0, "armonia": 5.0, "pincelada_ancho": 0.5, "pincelada_largo": 2.0, "dureza_de_borde": 10.0, "luz_clave_relleno": 0.3, "textura": 5.0, "grading_b": 0.5}


def _rel(k, x, y):
    return abs(x - y) / (max(abs(x), abs(y)) + ESCALA.get(k, 1e-6))


def distancia(a: dict, b: dict, keys=None) -> float:
    """Diferencia relativa media entre dos juegos de descriptores (0 = iguales)."""
    info = ("pincelada_ancho_detalle", "pinceladas_gruesas", "pinceladas_finas")                 # se informan, no definen el estilo
    keys = [k for k in (keys or a) if k in a and k in b and (keys is not None or k not in info)]
    return float(np.mean([_rel(k, a[k], b[k]) for k in keys])) if keys else 0.0


def icono(a: dict, b: dict, top: int = 4) -> list:
    """«Qué hace icónico a este estilo»: los descriptores que más lo separan del otro."""
    rows = [(k, _rel(k, a[k], b[k])) for k in a if k in b]
    rows.sort(key=lambda t: -t[1])
    return [{"descriptor": k, "este": round(a[k], 3), "otro": round(b[k], 3), "separacion": round(v, 3)} for k, v in rows[:top]]


def aprender(lista: list) -> dict:
    """Estilo de muchas imágenes: mediana por descriptor (robusta a una imagen rara) y su dispersión."""
    keys = lista[0].keys()
    return {"mediana": {k: float(np.median([d[k] for d in lista])) for k in keys}, "dispersion": {k: float(np.std([d[k] for d in lista])) for k in keys}, "imagenes": len(lista)}


# ------------------------------------------------------------------------------------------------------------------ descriptores espaciales («reservados»)
RES_ESCALA = {"borde_interno_x100": 20.0, "region_media": 3.0, "regiones_x100": 5.0, "aisladas_pct": 1.0, "tablero_pct": 0.5, "luz_arriba_menos_abajo": 3.0}


def reservados(seen) -> dict:
    """Cómo está DIBUJADO el personaje (no qué colores usa): bordes de color por celda, tamaño y cantidad de regiones de un color, celdas aisladas, tablero (dithering) y dónde está la luz (arriba − abajo).
    Ninguna regla de transferencia los optimiza: miden si un resultado conserva el dibujo de A."""
    L = _layer(seen)
    idx = L.idx
    m = idx >= 0
    lab = _hex_lab(seen.palette)
    cells = max(1, int(m.sum()))
    pares = 0
    for dy, dx in ((0, 1), (1, 0)):
        a_, b_ = idx[:idx.shape[0] - dy, :idx.shape[1] - dx], idx[dy:, dx:]
        pares += int(((a_ != b_) & (a_ >= 0) & (b_ >= 0)).sum())
    tams = []
    for c in np.unique(idx[m]):
        lbl, n = ndi.label(idx == c)
        if n:
            tams += list(np.bincount(lbl.ravel())[1:])
    pad = np.pad(idx, 1, constant_values=-1)
    vec = np.stack([pad[:-2, 1:-1], pad[2:, 1:-1], pad[1:-1, :-2], pad[1:-1, 2:]])
    a_, b_, c_, d_ = idx[:-1, :-1], idx[:-1, 1:], idx[1:, :-1], idx[1:, 1:]
    ok = (a_ >= 0) & (b_ >= 0) & (c_ >= 0) & (d_ >= 0)
    ys, xs = np.nonzero(m)
    Lm = lab[idx[m], 0]
    mid = (ys.min() + ys.max()) / 2
    return {"borde_interno_x100": pares / cells * 100, "region_media": float(np.mean(tams)), "regiones_x100": len(tams) / cells * 100,
            "aisladas_pct": float((m & np.all(vec != idx, axis=0)).sum() / cells * 100), "tablero_pct": float((((a_ == d_) & (b_ == c_) & (a_ != b_)) & ok).sum() / cells * 100),
            "luz_arriba_menos_abajo": float(Lm[ys < mid].mean() - Lm[ys >= mid].mean())}


def distancia_reservados(a: dict, b: dict) -> float:
    """Diferencia relativa media de dos juegos de `reservados` (0 = mismo dibujo), con la escala fija de cada uno."""
    return float(np.mean([abs(a[k] - b[k]) / (max(abs(a[k]), abs(b[k])) + RES_ESCALA[k]) for k in RES_ESCALA]))


# ------------------------------------------------------------------------------------------------------------------ descriptores RETENIDOS (lo que la transferencia de estadísticos no optimiza)
RET_ESCALA = {"pendiente_espectral": 0.5, "grad_p50": 0.01, "grad_p90": 0.02, "grad_p99": 0.04, "coherencia": 0.05, "contraste_2": 0.01, "contraste_4": 0.01, "contraste_8": 0.01, "contraste_16": 0.01}


def retenidos(img: np.ndarray, mask: np.ndarray) -> dict:
    """Descriptores de lo PINTADO que una igualación de cuantiles/media/desvío/grano no fuerza: (a) pendiente del espectro radial de potencia de la luminancia (lo pintado cae ≈ 1/f; el grano blanco queda plano),
    (b) magnitud del gradiente (percentiles 50/90/99: dureza de borde), (c) coherencia del tensor de estructura por celdas de 8 px (los trazos dan orientaciones coherentes; el grano no), (d) contraste local
    (desvío de la luminancia en bloques de 2/4/8/16 px). Todo dentro de la máscara y sobre la luminancia en [0, 1]."""
    g = (img.astype(np.float64) @ np.array([0.299, 0.587, 0.114])) / 255.0
    ys, xs = np.nonzero(mask)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    gc, mc = g[y0:y1, x0:x1], mask[y0:y1, x0:x1]
    f = np.where(mc, gc - gc[mc].mean(), 0.0)
    P = np.abs(np.fft.fftshift(np.fft.fft2(f * np.hanning(f.shape[0])[:, None] * np.hanning(f.shape[1])[None, :]))) ** 2
    fy, fx = np.indices(P.shape)
    r = np.hypot((fy - P.shape[0] / 2) / P.shape[0], (fx - P.shape[1] / 2) / P.shape[1])
    bins = np.logspace(np.log10(0.03), np.log10(0.35), 14)
    pw, fr = [], []
    for a, b in zip(bins[:-1], bins[1:]):
        s = (r >= a) & (r < b)
        if s.any():
            pw.append(P[s].mean())
            fr.append(np.sqrt(a * b))
    pend = float(np.polyfit(np.log(fr), np.log(np.maximum(pw, 1e-30)), 1)[0])
    gx, gy = ndi.sobel(g, 1) / 8.0, ndi.sobel(g, 0) / 8.0
    mag = np.hypot(gx, gy)[mask]
    out = {"pendiente_espectral": pend, "grad_p50": float(np.percentile(mag, 50)), "grad_p90": float(np.percentile(mag, 90)), "grad_p99": float(np.percentile(mag, 99))}
    jxx, jyy, jxy = (ndi.uniform_filter(a, 8) for a in (gx * gx, gy * gy, gx * gy))
    lam = np.sqrt(((jxx - jyy) / 2) ** 2 + jxy ** 2)
    coh = lam / np.maximum((jxx + jyy) / 2, 1e-9)
    fuerte = mask & ((jxx + jyy) > np.percentile((jxx + jyy)[mask], 50))
    out["coherencia"] = float(coh[fuerte].mean())
    for e in (2, 4, 8, 16):
        m1 = ndi.uniform_filter(g, e)
        v = ndi.uniform_filter(g * g, e) - m1 * m1
        out[f"contraste_{e}"] = float(np.sqrt(np.maximum(v[mask], 0)).mean())
    return out


def distancia_retenidos(a: dict, b: dict) -> float:
    return float(np.mean([abs(a[k] - b[k]) / (max(abs(a[k]), abs(b[k])) + RET_ESCALA[k]) for k in RET_ESCALA]))
