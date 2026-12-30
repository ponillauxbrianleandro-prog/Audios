"""Repintado de la réplica. RECIBE SOLO EL MODELO (un diccionario de JSON): este archivo no importa lectores de imágenes, ni la biblioteca, ni el módulo que mira la imagen.
`verify` lo revisa con el árbol de sintaxis. Determinista: mismo modelo, mismos bytes."""
from __future__ import annotations

import numpy as np

from . import vector

ORDER = {"silueta": 0, "partes": 1, "volumen": 2, "detalle": 3}


def _hex(h: str):
    return (int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16))


def lattice(layer: dict, size) -> tuple:
    """Celdas de la capa sobre la imagen: (gx0, gy0, gw, gh, cell, ox, oy). gx0/gy0 pueden ser negativos (celda parcial al borde)."""
    W, H = size
    c = int(layer["cell"])
    ox, oy = layer["offset"]
    gx0 = -((ox + c - 1) // c) if ox > 0 else 0
    gy0 = -((oy + c - 1) // c) if oy > 0 else 0
    gx1 = -(-(W - ox) // c)
    gy1 = -(-(H - oy) // c)
    return gx0, gy0, gx1 - gx0, gy1 - gy0, c, ox, oy


def paint_layers(model: dict, upto: int | None = None, stages=None, only_layers=None) -> dict:
    """-> {nombre_de_capa: matriz de índices (gh, gw) int16, -1 = transparente}. `upto`: solo los primeros `upto` trazos en orden de pintor; `stages`: solo esas etapas."""
    size = model["size"]
    pal_n = len(model["palette"])
    lat = {}
    out = {}
    for L in model["layers"]:
        if only_layers is not None and L["name"] not in only_layers:
            continue
        g = lattice(L, size)
        lat[L["name"]] = g
        out[L["name"]] = np.full((g[3], g[2]), -1, np.int16)
    strokes = [s for s in model["strokes"] if (stages is None or s["st"] in stages) and s["l"] in out]
    strokes.sort(key=lambda s: (s.get("z", 0), ORDER[s["st"]], s.get("o", 0)))
    if upto is not None:
        strokes = strokes[:upto]
    for s in strokes:
        gx0, gy0, gw, gh, *_ = lat[s["l"]]
        cv = out[s["l"]]
        c = int(s["c"])
        if not 0 <= c < pal_n:
            raise ValueError("color fuera de la paleta")
        if s["t"] == "dot":
            x, y = s["x"] - gx0, s["y"] - gy0
            if 0 <= x < gw and 0 <= y < gh:
                cv[y, x] = c
        else:
            rings = [[[p[0] - gx0, p[1] - gy0] for p in r] for r in s["r"]]
            cv[vector.fill_rings(rings, gw, gh)] = c
    return out


def to_pixels(model: dict, layers: dict, bg=None) -> np.ndarray:
    """Pasa las capas (de abajo hacia arriba) a una imagen uint8 H×W×3."""
    W, H = model["size"]
    pal = np.array([_hex(h) for h in model["palette"]] + [(0, 0, 0)], np.uint8)
    base = _hex(bg or model.get("bg", "#000000"))
    img = np.empty((H, W, 3), np.uint8)
    img[:] = base
    for L in sorted(model["layers"], key=lambda l: l.get("z", 0)):
        cv = layers.get(L["name"])
        if cv is None:
            continue
        gx0, gy0, gw, gh, c, ox, oy = lattice(L, model["size"])
        big = np.repeat(np.repeat(cv, c, axis=0), c, axis=1)
        x_start = ox + gx0 * c
        y_start = oy + gy0 * c
        ys, xs = max(0, y_start), max(0, x_start)
        sub = big[ys - y_start: ys - y_start + (H - ys), xs - x_start: xs - x_start + (W - xs)]
        h2, w2 = sub.shape
        region = img[ys: ys + h2, xs: xs + w2]
        m = sub >= 0
        region[m] = pal[sub[m]]
    return img


def repaint(model: dict, upto: int | None = None, stages=None, only_layers=None) -> np.ndarray:
    """El repintado completo: modelo → imagen uint8. No hay otra entrada."""
    if model.get("mode") == "painted":
        return repaint_painted(model, upto, stages, only_layers)
    return to_pixels(model, paint_layers(model, upto, stages, only_layers))


# ------------------------------------------------------------------------------------------------------------------ pintado (pinceladas con ancho, color y textura)
def _hash01(x, y, seed):
    h = (x.astype(np.uint64) * np.uint64(374761393) + y.astype(np.uint64) * np.uint64(668265263) + np.uint64(seed & 0xFFFFFF) * np.uint64(2246822519)) & np.uint64(0xFFFFFFFF)
    h = ((h ^ (h >> np.uint64(13))) * np.uint64(1274126177)) & np.uint64(0xFFFFFFFF)
    h = h ^ (h >> np.uint64(16))
    return (h & np.uint64(0xFFFF)).astype(np.float32) / 65536.0


def bezier_points(p, n):
    """3 puntos de control (x0,y0,x1,y1,x2,y2 en cuartos de píxel) → n puntos de la curva (en píxeles)."""
    P = np.asarray(p, np.float32).reshape(3, 2) / 4.0
    t = np.linspace(0.0, 1.0, n, dtype=np.float32)[:, None]
    return (1 - t) ** 2 * P[0] + 2 * (1 - t) * t * P[1] + t ** 2 * P[2]


def stroke_length(p) -> float:
    P = np.asarray(p, np.float32).reshape(3, 2) / 4.0
    return float(np.linalg.norm(P[1] - P[0]) + np.linalg.norm(P[2] - P[1]))


def stroke_box(st: dict, W: int, H: int):
    """Rectángulo (y0, y1, x0, x1) que toca una pincelada, o None si queda afuera."""
    r = st["w"] / 20.0
    pts = bezier_points(st["p"], max(2, int(np.ceil(stroke_length(st["p"]) / 0.75)) + 1))
    x0 = int(max(0, np.floor(pts[:, 0].min() - r - 1)))
    x1 = int(min(W, np.ceil(pts[:, 0].max() + r + 2)))
    y0 = int(max(0, np.floor(pts[:, 1].min() - r - 1)))
    y1 = int(min(H, np.ceil(pts[:, 1].max() + r + 2)))
    return None if (x1 <= x0 or y1 <= y0) else (y0, y1, x0, x1)


def stamp(rgb: np.ndarray, st: dict, owner: np.ndarray | None = None, sid: int = 0):
    """Una pincelada sobre el lienzo float32 (H, W, 3), en el lugar. Misma función para pintar y para entrenar: lo que se mide es lo que se pinta."""
    H, W = rgb.shape[:2]
    w = st["w"] / 10.0
    r = w / 2.0
    n = max(2, int(np.ceil(stroke_length(st["p"]) / 0.75)) + 1)
    pts = bezier_points(st["p"], n)
    x0 = int(max(0, np.floor(pts[:, 0].min() - r - 1)))
    x1 = int(min(W, np.ceil(pts[:, 0].max() + r + 2)))
    y0 = int(max(0, np.floor(pts[:, 1].min() - r - 1)))
    y1 = int(min(H, np.ceil(pts[:, 1].max() + r + 2)))
    if x1 <= x0 or y1 <= y0:
        return None
    xx = np.arange(x0, x1, dtype=np.float32)[None, :]
    yy = np.arange(y0, y1, dtype=np.float32)[:, None]
    nseg = len(pts) - 1
    # todos los tramos de la curva a la vez: distancia de cada píxel al más cercano (ante un empate gana el primero)
    a = pts[:-1]
    d = pts[1:] - a
    ax, ay = a[:, 0, None, None], a[:, 1, None, None]
    vx, vy = d[:, 0, None, None], d[:, 1, None, None]
    L2 = np.maximum(d[:, 0] * d[:, 0] + d[:, 1] * d[:, 1], np.float32(1e-9))[:, None, None]
    t = np.clip(((xx - ax) * vx + (yy - ay) * vy) / L2, 0.0, 1.0)
    dd = (xx - (ax + t * vx)) ** 2 + (yy - (ay + t * vy)) ** 2
    if "k2" in st:                                                  # solo el degradado necesita saber en qué punto de la curva cae cada píxel
        cual = dd.argmin(0).ravel()
        fila = np.arange(cual.size)
        forma = dd.shape[1:]
        d2 = dd.reshape(nseg, -1)[cual, fila].reshape(forma)
        uu = ((cual.astype(np.float32) + t.reshape(nseg, -1)[cual, fila]) / np.float32(nseg)).reshape(forma)
    else:
        d2 = dd.min(0)
    cov = np.clip(r + 0.5 - np.sqrt(d2), 0.0, 1.0) * (st.get("al", 100) / 100.0)
    tx = st.get("tx", 0)
    if tx:
        gx_, gy_ = np.broadcast_to(xx, cov.shape).astype(np.int64), np.broadcast_to(yy, cov.shape).astype(np.int64)
        cov = cov * (1.0 - (tx / 100.0) * _hash01(gx_, gy_, (int(st["p"][0]) * 73856093) ^ (int(st["p"][1]) * 19349663)))
    c = st["k"]
    col = np.array([(c >> 16) & 255, (c >> 8) & 255, c & 255], np.float32)
    reg = rgb[y0:y1, x0:x1]
    if "k2" in st:                                                  # el color va de un extremo al otro (sombreado dentro de una sola pincelada)
        c2 = st["k2"]
        col2 = np.array([(c2 >> 16) & 255, (c2 >> 8) & 255, c2 & 255], np.float32)
        col = col + (col2 - col) * uu[..., None]
    reg += (col - reg) * cov[..., None]
    if owner is not None:
        o = owner[y0:y1, x0:x1]
        o[cov > 0.5] = sid
    return (y0, y1, x0, x1)


def paint_layers_painted(model: dict, upto=None, stages=None, only_layers=None) -> dict:
    """-> {capa: (rgb float32 H×W×3, alfa float32 H×W)}. La silueta de la capa (polígono de la etapa «silueta») es su recorte."""
    W, H = model["size"]
    pal = [_hex(h) for h in model["palette"]]
    out = {}
    cover = {}
    for L in model["layers"]:
        if only_layers is not None and L["name"] not in only_layers:
            continue
        out[L["name"]] = np.zeros((H, W, 3), np.float32)
        cover[L["name"]] = np.zeros((H, W), bool)
    strokes = [s for s in model["strokes"] if (stages is None or s["st"] in stages) and s["l"] in out]
    strokes.sort(key=lambda s: (s.get("z", 0), ORDER[s["st"]], s.get("o", 0)))
    if upto is not None:
        strokes = strokes[:upto]
    for s in strokes:
        cv = out[s["l"]]
        if s["t"] == "poly":
            m = vector.fill_rings(s["r"], W, H)
            cv[m] = pal[int(s["c"])]
            if s["st"] == "silueta":
                cover[s["l"]] |= m
        elif s["t"] == "brush":
            stamp(cv, s)
        else:
            raise ValueError("tipo de trazo no permitido en una réplica pintada")
    res = {}
    for L in model["layers"]:
        if L["name"] not in out:
            continue
        if L.get("clip"):
            a = cover[L["name"]].astype(np.float32)
            for _ in range(int(L.get("feather", 0))):
                p = np.pad(a, 1, mode="edge")
                a = sum(p[i:i + H, j:j + W] for i in range(3) for j in range(3)) / 9.0
        else:
            a = np.ones((H, W), np.float32)
        res[L["name"]] = (out[L["name"]], a)
    return res


def repaint_painted(model: dict, upto=None, stages=None, only_layers=None) -> np.ndarray:
    W, H = model["size"]
    img = np.empty((H, W, 3), np.float32)
    img[:] = _hex(model.get("bg", "#000000"))
    layers = paint_layers_painted(model, upto, stages, only_layers)
    for L in sorted(model["layers"], key=lambda l: l.get("z", 0)):
        if L["name"] in layers:
            rgb, a = layers[L["name"]]
            img += (rgb - img) * a[..., None]
    return np.clip(np.rint(img), 0, 255).astype(np.uint8)


# ------------------------------------------------------------------------------------------------------------------ dueño visible de cada celda / píxel
def _sorted_strokes(model, layer):
    strokes = [s for s in model["strokes"] if s["l"] == layer]
    strokes.sort(key=lambda s: (s.get("z", 0), ORDER[s["st"]], s.get("o", 0)))
    return strokes


def visible_owners(model: dict, layer: str) -> tuple:
    """-> (dueños int32 (alto, ancho) con el índice del trazo que deja visible cada celda o píxel de la capa, −1 donde no hay nada; lista de trazos en orden de pintor).
    Sirve para medir con qué trazos está realmente hecha la imagen que se ve (no los que quedaron tapados)."""
    W, H = model["size"]
    strokes = _sorted_strokes(model, layer)
    if model.get("mode") == "painted":
        own = np.full((H, W), -1, np.int32)
        scratch = np.zeros((H, W, 3), np.float32)
        for i, s in enumerate(strokes):
            if s["t"] == "poly":
                own[vector.fill_rings(s["r"], W, H)] = i
            else:
                stamp(scratch, s, own, i)
        return own, strokes
    L = next(l for l in model["layers"] if l["name"] == layer)
    gx0, gy0, gw, gh, *_ = lattice(L, model["size"])
    own = np.full((gh, gw), -1, np.int32)
    for i, s in enumerate(strokes):
        if s["t"] == "dot":
            x, y = s["x"] - gx0, s["y"] - gy0
            if 0 <= x < gw and 0 <= y < gh:
                own[y, x] = i
        else:
            rings = [[[p[0] - gx0, p[1] - gy0] for p in r] for r in s["r"]]
            own[vector.fill_rings(rings, gw, gh)] = i
    return own, strokes
