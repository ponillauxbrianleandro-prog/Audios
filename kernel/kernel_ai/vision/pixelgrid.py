"""Detección de pixel art: tamaño de celda, desfase, cantidad de colores, dithering y anti-aliasing."""
from __future__ import annotations

import numpy as np

from . import color


def _profile(a, thr=30):
    """Fracción de filas donde cambia el color entre columnas contiguas, por columna (vector de largo w-1).
    Robusta a superposiciones (logos, texto suavizado): lo que importa es CUÁNTAS filas tienen borde, no cuánto cambian."""
    return (np.abs(np.diff(a, axis=1)).sum(-1) > thr).mean(0)


def _ratio(cm, s, off):
    j = (np.arange(len(cm)) - off) % s
    across = cm[j == s - 1]
    within = cm[j != s - 1] if s > 1 else np.zeros(1)
    return float(across.mean()), float(within.mean() if within.size else 0.0)


def _best_grid(cx, cy, max_cell):
    """Mejor tamaño de celda y desfase por eje para los perfiles de borde cx (columnas) y cy (filas)."""
    best = None
    for s in range(2, max_cell + 1):
        def sc(o, cm):
            a_, w_ = _ratio(cm, s, o)
            return a_ / (w_ + 0.004)
        # el desfase de la cuadrícula puede ser distinto en x e y (p. ej. un recorte): se elige el mejor por eje
        ox = max(range(s), key=lambda o: sc(o, cx)); oy = max(range(s), key=lambda o: sc(o, cy))
        bx, by = _ratio(cx, s, ox), _ratio(cy, s, oy)
        score = min(sc(ox, cx), sc(oy, cy))                                   # exige la cuadrícula en AMBOS ejes
        # densidad de bordes FUERA de la cuadrícula relativa a la de DENTRO (peor eje): 0 = todos alineados, 1 = sin cuadrícula
        leak = max(bx[1] / max(bx[0], 1e-9), by[1] / max(by[0], 1e-9))
        # soporte: fracción de líneas de cuadrícula que realmente tienen bordes (en el peor eje). Sin esto, dos o tres bordes largos
        # (rectángulos de un vector plano) «alinean» por casualidad con algún tamaño de celda
        def support(cm, o):
            j = (np.arange(len(cm)) - o) % s
            e = cm[j == s - 1] > 0.02
            return float(e.mean()), int(e.sum())
        (fx_, nx_), (fy_, ny_) = support(cx, ox), support(cy, oy)
        # al menos 8 líneas de cuadrícula con bordes por eje (y 10 % de ellas): un puñado de bordes largos puede alinear por azar
        sup = min(fx_, fy_) if min(nx_, ny_) >= 8 else 0.0
        if best is None or score > best["score"]:
            best = {"score": float(score), "s": s, "offs": (int(ox), int(oy)), "leak": float(leak), "support": sup,
                    "across": (bx[0] + by[0]) / 2, "within": (bx[1] + by[1]) / 2}
    return best


def detect(rgb, max_cell=24):
    img = np.asarray(rgb, np.float32)
    h, w = img.shape[:2]
    # Para imágenes grandes, trabajamos con un recorte (la detección es local); se mantienen los píxeles originales
    if max(h, w) > 1024:
        img = img[:1024, :1024]
        h, w = img.shape[:2]
    u8 = (img * 255 + 0.5).astype(np.int16)
    n_colors = len(np.unique(u8.reshape(-1, 3), axis=0)) if h * w < 600_000 else None
    best = None
    # Dos umbrales de borde: 30 (pixel art limpio) y 90 (tolera el ruido de compresión JPEG, que mete bordes falsos dentro de los bloques)
    for thr in (30, 90):
        cx, cy = _profile(u8, thr), _profile(u8.transpose(1, 0, 2), thr)
        cand = _best_grid(cx, cy, max_cell)
        good = lambda c: c["leak"] < 0.20 and c["support"] >= 0.10
        if best is None or (good(cand) and not good(best)) or (good(cand) == good(best) and cand["score"] > best["score"]):
            best = cand
    score, s, (offx, offy), within, across, leak, support = (best["score"], best["s"], best["offs"], best["within"],
                                                             best["across"], best["leak"], best["support"])
    # Bloques homogéneos = hay bordes en la cuadrícula (across alto) y casi ninguno fuera (leak bajo).
    # Superposiciones (logos, texto suavizado) y ruido JPEG agregan algo de «within», por eso se tolera hasta 20 %.
    is_blocky = across > 0.02 and leak < 0.20 and support >= 0.10
    native = False
    if not is_blocky:
        # pixel art a 1:1: pocos colores y bordes duros sin degradados
        gx = np.abs(np.diff(u8, axis=1)).sum(-1)
        hard = float(((gx > 60).sum()) / max(1, (gx > 6).sum()))
        # corrida media de color constante por fila: en pixel art 1:1 las áreas planas son chicas; un vector plano sin AA tiene corridas largas
        run = float(w / (1.0 + (gx > 6).sum(1).mean()))
        native = bool(n_colors is not None and n_colors <= 64 and hard > 0.75 and (max(h, w) <= 640 or run <= 12.0))
    edge_soft = None
    if not is_blocky and not native and max(h, w) <= 640:
        # arte 1:1 guardado como JPEG: el ruido de compresión mete miles de colores y bordes falsos, así que el conteo de colores no sirve.
        # Se mira la estructura tras un mediano de 3×3 (borra el ruido pero no el borde duro): mucho plano y casi todo el borde es de un paso
        # (pixel art) y no degradado (render o foto: bordes suaves, «soft/strong» alto).
        native, edge_soft = _native_denoised(u8)
    cell = int(s) if is_blocky else 1
    if is_blocky and cell > 1:
        # los bloques empiezan en las columnas/filas congruentes con el desfase; se muestrea el centro de cada celda
        sub = u8[(offy + cell // 2) % cell::cell, (offx + cell // 2) % cell::cell]
    else:
        sub = u8
    uniq, cnt = np.unique(sub.reshape(-1, 3), axis=0, return_counts=True)
    sub_n = int(len(uniq))
    # colores dominantes: los que cubren el 98 % de los píxeles (un logo o texto suavizado suma cientos de colores raros)
    cs = np.cumsum(np.sort(cnt)[::-1]) / max(1, cnt.sum())
    n98 = int(np.searchsorted(cs, 0.98) + 1)
    return {
        "available": True, "kind": "measured",
        "is_pixel_art": bool(is_blocky or native),
        "cell_size": cell if (is_blocky or native) else None, "offset": [int(offx), int(offy)] if is_blocky else [0, 0],
        "edge_softness": edge_soft, "block_score": float(score), "within_block_diff": float(within), "grid_leak": float(leak), "grid_support": float(support), "native_resolution": bool(native),
        "n_colors": sub_n if (is_blocky or native) else (n_colors or None),
        "n_colors_98": n98 if (is_blocky or native) else None,
        "dithering": _dither(sub) if (is_blocky or native) else None,
        "antialiasing": _aa(sub) if (is_blocky or native) else None,
    }


def _stepness(y):
    """Mediana de |salto de 1 px| / |cambio total en 5 px| en los bordes fuertes: 1 = escalón de un solo píxel (arte 1:1, con o sin ruido JPEG);
    ≈ 0,2–0,3 = rampa de varios píxeles (arte chico agrandado con suavizado bicúbico o render). Medido: JPEG 1:1 0,95–1,0; vaquera 0,69; bicúbico ×3…×8: 0,22–0,29."""
    out = []
    for a in (y, y.T):
        d = np.diff(a, axis=1)[:, 2:-2]
        T = a[:, 5:] - a[:, :-5]
        n = min(d.shape[1], T.shape[1])
        d, T = d[:, :n], T[:, :n]
        m = np.abs(d) > 40
        if m.any():
            out.append(np.clip(np.abs(d[m]) / np.maximum(np.abs(T[m]), 1e-6), 0, 1.5))
    return float(np.median(np.concatenate(out))) if out else 0.0


def _native_denoised(u8):
    """(¿es arte 1:1 aunque venga con ruido JPEG?, relación bordes suaves/duros). Medido: vaquera (JPEG) 1,39; render realista 4,44."""
    from scipy import ndimage as ndi
    # solo luminancia (×3 para quedar en la misma escala que la suma de canales): el submuestreo de crominancia del JPEG ensancha los bordes de color
    y = (u8.astype(np.float32) @ np.array([0.299, 0.587, 0.114], np.float32)) * 3.0
    m = ndi.median_filter(y, size=3)
    g = np.concatenate([np.abs(np.diff(m, axis=1)).ravel(), np.abs(np.diff(m, axis=0)).ravel()])
    strong = int((g > 40).sum())
    if strong == 0:
        return False, None
    soft = int(((g > 8) & (g <= 40)).sum())
    ratio = soft / strong
    return bool((g <= 8).mean() > 0.70 and strong / g.size > 0.05 and ratio < 2.5 and _stepness(y) >= 0.55), float(ratio)


def _dither(sub):
    """Fracción de píxeles cuyos 4 vecinos son iguales entre sí pero distintos del píxel (tablero/Bayer)."""
    if sub.shape[0] < 4 or sub.shape[1] < 4:
        return 0.0
    c = sub[1:-1, 1:-1]
    n, s, e, w = sub[:-2, 1:-1], sub[2:, 1:-1], sub[1:-1, 2:], sub[1:-1, :-2]
    same = (n == s).all(-1) & (s == e).all(-1) & (e == w).all(-1)
    diff = (c != n).any(-1)
    return float((same & diff).mean())


def _aa(sub):
    """Fracción de colores «intermedios» entre vecinos (señal de suavizado que el pixel art puro no tiene)."""
    f = sub.astype(np.float32)
    if f.shape[1] < 3:
        return 0.0
    a, b, c = f[:, :-2], f[:, 1:-1], f[:, 2:]
    mid = np.abs(b - (a + c) / 2).sum(-1) < 6
    ends = np.abs(a - c).sum(-1) > 60
    return float((mid & ends).mean())
