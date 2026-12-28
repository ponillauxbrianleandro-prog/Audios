"""Silueta de una imagen pintada: boceto geométrico (cápsulas, elipses, polígonos: es el ÚNICO uso de formas básicas) → contorno medido con los colores de la propia imagen.
El boceto da lo seguro (adentro / afuera) y la banda de duda se decide por color (modelos de primer plano y fondo) y por los bordes de la imagen (filtro guiado)."""
from __future__ import annotations

import numpy as np
from scipy import ndimage as ndi
from scipy.cluster.vq import kmeans2

from . import seer


def sketch_mask(sketch: dict, size) -> np.ndarray:
    """Boceto {"capsules":[[x0,y0,x1,y1,r],...], "ellipses":[[cx,cy,rx,ry],...], "polygons":[[[x,y],...],...]} → máscara bool H×W (se rellena con el mismo par-impar del modelo)."""
    W, H = size
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    m = np.zeros((H, W), bool)
    for x0, y0, x1, y1, r in sketch.get("capsules", []):
        vx, vy = x1 - x0, y1 - y0
        L2 = max(vx * vx + vy * vy, 1e-6)
        t = np.clip(((xx - x0) * vx + (yy - y0) * vy) / L2, 0, 1)
        m |= (xx - (x0 + t * vx)) ** 2 + (yy - (y0 + t * vy)) ** 2 <= r * r
    for cx, cy, rx, ry in sketch.get("ellipses", []):
        m |= ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2 <= 1.0
    for poly in sketch.get("polygons", []):
        P = np.asarray(poly, np.float32)
        inside = np.zeros((H, W), bool)
        n = len(P)
        for i in range(n):
            (ax, ay), (bx, by) = P[i], P[(i + 1) % n]
            if ay == by:
                continue
            cond = ((ay <= yy) & (yy < by)) | ((by <= yy) & (yy < ay))
            xcross = ax + (yy - ay) * (bx - ax) / (by - ay)
            inside ^= cond & (xx < xcross)
        m |= inside
    return m


def contornos(sketch: dict, size) -> tuple:
    """Tramos del contorno trazados a mano sobre el recorte ampliado: -> (forzado_adentro, forzado_afuera), ambos bool H×W.
    Cada tramo {"lado": "dentro"|"fuera", "poly": [[x,y],...], "caja": [x0,y0,x1,y1], "tol": px}:
    · «dentro»: `poly` encierra al personaje; adentro de `poly` a más de `tol` px es personaje seguro y, dentro de `caja`, afuera de `poly` a más de `tol` px es fondo seguro;
    · «fuera»: `poly` encierra fondo; adentro de `poly` a más de `tol` px es fondo seguro.
    Entre los dos queda la franja de ±`tol` px donde decide el color de la imagen (el trazo a mano NO fija el borde: lo mide la imagen)."""
    W, H = size
    fg = np.zeros((H, W), bool)
    bg = np.zeros((H, W), bool)
    for t in sketch.get("contornos", []):
        poly = sketch_mask({"polygons": [t["poly"]]}, (W, H))
        tol = int(round(t.get("tol", 2)))
        if t["lado"] == "dentro":
            x0, y0, x1, y1 = t["caja"]
            box = np.zeros((H, W), bool)
            box[y0:y1, x0:x1] = True
            fg |= ndi.binary_erosion(poly, iterations=tol) & box
            bg |= box & ~ndi.binary_dilation(poly, iterations=tol)
        else:
            bg |= ndi.binary_erosion(poly, iterations=tol)
    fg &= ~bg
    return fg, bg


def _model(lab, mask, k=8, seed=0):
    pts = lab[mask]
    if len(pts) > 6000:
        pts = pts[np.random.default_rng(seed).choice(len(pts), 6000, replace=False)]
    cen, _ = kmeans2(pts.astype(np.float64), k, minit="++", seed=seed)
    return cen.astype(np.float32)


def _dist_to(lab, cen):
    d = np.full(lab.shape[:2], 1e9, np.float32)
    for c in cen:
        d = np.minimum(d, np.linalg.norm(lab - c, axis=2))
    return d


def refine(u8: np.ndarray, sketch: dict, *, inner: int = 6, outer: int = 9, rounds: int = 4) -> tuple:
    """-> (máscara bool, informe). `inner`/`outer`: cuántos píxeles adentro/afuera del boceto son seguros."""
    H, W = u8.shape[:2]
    sk = sketch_mask(sketch, (W, H))
    forced = sketch_mask(sketch.get("seguro", {}), (W, H)) if sketch.get("seguro") else np.zeros_like(sk)
    sure_bg_extra = ndi.binary_dilation(forced, iterations=2) if forced.any() else forced
    sk_all = sk | forced
    t_fg, t_bg = contornos(sketch, (W, H))
    sure_fg = ((ndi.binary_erosion(sk, iterations=inner) if inner else sk) | forced | t_fg) & ~t_bg
    sure_bg = ~(ndi.binary_dilation(sk | t_fg, iterations=outer) | sure_bg_extra) | t_bg
    forced = (forced | t_fg) & ~t_bg
    sk = (sk_all | t_fg) & ~t_bg
    lab = seer.to_lab100(u8)
    mask = sk.copy()
    for _ in range(rounds):
        fg = _model(lab, sure_fg | (mask & ndi.binary_erosion(mask, iterations=3)), seed=1)
        bgm = sure_bg | (~mask & ~ndi.binary_dilation(mask, iterations=3))
        bg = _model(lab, bgm, seed=2)
        d_fg, d_bg = _dist_to(lab, fg), _dist_to(lab, bg)
        score = (d_bg - d_fg) / (d_bg + d_fg + 1e-3)                  # >0: más parecido al personaje
        # el vecindario decide: promedio local del puntaje (bordes respetados por el guiado de color)
        from ..cutout import guided_filter
        s = guided_filter(u8.astype(np.float32) / 255.0, score.astype(np.float32), 3, 1e-3)
        new = s > 0.0
        new[sure_fg] = True
        new |= forced
        new[sure_bg] = False
        new = ndi.binary_opening(new, iterations=1) | sure_fg
        lab_c, n = ndi.label(new)
        if n > 1:
            keep = np.argmax(ndi.sum(new, lab_c, range(1, n + 1))) + 1
            new = lab_c == keep
        new = ndi.binary_fill_holes(new) & ~t_bg
        if (new ^ mask).sum() == 0:
            mask = new
            break
        mask = new
    iou = float((mask & sk).sum() / max(1, (mask | sk).sum()))
    return mask, {"area": int(mask.sum()), "iou_con_boceto": round(iou, 4)}


def grabcut(u8: np.ndarray, sketch: dict):
    """Segunda estimación con OTRO método (GrabCut de OpenCV) desde el mismo boceto geométrico y las zonas «seguro»; NO usa los tramos de contorno trazados a mano.
    -> bool H×W, o None si OpenCV no está (en el teléfono no está: ahí la medida queda como «no medida», nunca como aprobada)."""
    try:
        import cv2
    except Exception:
        return None
    H, W = u8.shape[:2]
    s = sketch_mask({k: sketch[k] for k in ("capsules", "ellipses", "polygons") if k in sketch}, (W, H))
    f = sketch_mask(sketch["seguro"], (W, H)) if sketch.get("seguro") else np.zeros_like(s)
    s |= f
    gc = np.full((H, W), cv2.GC_BGD, np.uint8)
    gc[ndi.binary_dilation(s, iterations=9)] = cv2.GC_PR_BGD
    gc[s] = cv2.GC_PR_FGD
    gc[ndi.binary_erosion(s, iterations=6) | f] = cv2.GC_FGD
    cv2.setRNGSeed(0)                       # GrabCut arranca con azar: sin esto la medida cambiaba según qué se hubiera ejecutado antes
    cv2.grabCut(cv2.cvtColor(u8, cv2.COLOR_RGB2BGR), gc, None, np.zeros((1, 65)), np.zeros((1, 65)), 10, cv2.GC_INIT_WITH_MASK)
    return (gc == cv2.GC_FGD) | (gc == cv2.GC_PR_FGD)


def _edge(a):
    return a & ~ndi.binary_erosion(a)


def contour_distances(a: np.ndarray, b: np.ndarray) -> dict:
    """Distancia (px) de cada punto del contorno de `a` al contorno de `b` y al revés."""
    d_ab = ndi.distance_transform_edt(~_edge(b))[_edge(a)]
    d_ba = ndi.distance_transform_edt(~_edge(a))[_edge(b)]
    both = np.concatenate([d_ab, d_ba])
    return {"media_px": round(float(both.mean()), 3), "p95_px": round(float(np.percentile(both, 95)), 3), "pct_a_1_5px": round(float((both <= 1.5).mean() * 100), 2),
            "media_a_hacia_b": round(float(d_ab.mean()), 3), "media_b_hacia_a": round(float(d_ba.mean()), 3)}


def disagreements(a: np.ndarray, b: np.ndarray, min_px: int = 25) -> list:
    """Tramos conectados donde dos máscaras no coinciden y miden más de `min_px` px²: [{"caja","px","solo_en":"a"|"b"}], de mayor a menor."""
    dis = a ^ b
    lab, n = ndi.label(dis)
    out = []
    if n == 0:
        return out
    sizes = ndi.sum(dis, lab, range(1, n + 1))
    for i, sl in enumerate(ndi.find_objects(lab)):
        if sizes[i] > min_px:
            ys, xs = sl
            out.append({"caja": [int(xs.start), int(ys.start), int(xs.stop), int(ys.stop)], "px": int(sizes[i]), "solo_en": "a" if a[lab == i + 1].mean() > 0.5 else "b"})
    return sorted(out, key=lambda z: -z["px"])


def medir(u8: np.ndarray, sketch: dict, mask: np.ndarray) -> dict:
    """Medida de la silueta contra una SEGUNDA estimación independiente (GrabCut) y revisión de cada desacuerdo grande, mirando la imagen.
    `sketch["desacuerdos"]` = [{"caja":[x0,y0,x1,y1], "gana":"medida"|"grabcut", "motivo":"…"}]: lo decidido mirando el recorte ampliado. Los tramos de GrabCut que se dan por
    mal se pisan con la máscara medida; los que gana GrabCut son defectos de la máscara y cuentan como mal. Devuelve las cifras SIN revisar y las revisadas, y qué quedó sin revisar."""
    g = grabcut(u8, sketch)
    if g is None:
        return {"disponible": False, "motivo": "sin OpenCV en este dispositivo: la silueta no se midió contra una segunda estimación"}
    mask = np.asarray(mask, bool)
    raw = contour_distances(mask, g)
    zonas = disagreements(mask, g)
    revis = sketch.get("desacuerdos", [])

    def verdict(z):
        cx, cy = (z["caja"][0] + z["caja"][2]) / 2, (z["caja"][1] + z["caja"][3]) / 2
        for r in revis:
            x0, y0, x1, y1 = r["caja"]
            if x0 <= cx <= x1 and y0 <= cy <= y1:
                return r
        return None

    ann = g.copy()
    sin_revisar, resueltas, defectos = [], [], []
    for z in zonas:
        r = verdict(z)
        if r is None:
            sin_revisar.append(z)
            continue
        x0, y0, x1, y1 = z["caja"]
        if r["gana"] == "medida":
            ann[y0:y1, x0:x1] = np.where((mask ^ g)[y0:y1, x0:x1], mask[y0:y1, x0:x1], ann[y0:y1, x0:x1])
            resueltas.append({**z, "motivo": r.get("motivo", "")})
        else:
            defectos.append({**z, "motivo": r.get("motivo", "")})
    rev = contour_distances(mask, ann)
    px_pisados = int((ann ^ g).sum())
    iou = float((mask & ann).sum() / max(1, (mask | ann).sum()))
    return {"disponible": True, "metodo": "GrabCut (OpenCV) desde el boceto geométrico y las zonas «seguro»", "sin_revisar": raw | {"iou": round(float((mask & g).sum() / (mask | g).sum()), 4)},
            "revisada": rev | {"iou": round(iou, 4)}, "desacuerdos_grandes": len(zonas), "resueltos_mirando": resueltas, "px_resueltos_mirando": px_pisados,
            "defectos_de_la_mascara": defectos, "sin_revisar_lista": sin_revisar}


def evidencia(u8: np.ndarray, mask: np.ndarray, sketch: dict, path, *, zoom: int = 6, tile: int = 240, max_tiles: int = 12):
    """Imagen de revisión a ×`zoom`: un recorte por cada desacuerdo grande (los más grandes primero) con el contorno medido (magenta) y el de la segunda estimación (cian). Devuelve la ruta o None."""
    from PIL import Image, ImageDraw

    g = grabcut(u8, sketch)
    if g is None:
        return None
    zs = disagreements(np.asarray(mask, bool), g)[:max_tiles]
    if not zs:
        return None
    tiles = []
    for z in zs:
        x0, y0, x1, y1 = z["caja"]
        cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
        r = max(24, max(x1 - x0, y1 - y0) // 2 + 8)
        X0, X1, Y0, Y1 = max(0, cx - r), min(u8.shape[1], cx + r), max(0, cy - r), min(u8.shape[0], cy + r)
        c = np.kron(u8[Y0:Y1, X0:X1], np.ones((zoom, zoom, 1), np.uint8)).copy()
        for a, col in ((mask, (255, 0, 255)), (g, (0, 255, 255))):
            mm = np.kron(np.asarray(a, bool)[Y0:Y1, X0:X1], np.ones((zoom, zoom), bool))
            c[mm & ~ndi.binary_erosion(mm, border_value=1)] = col
        im = Image.fromarray(c).resize((tile, tile))
        ImageDraw.Draw(im).text((3, 3), f"{z['px']} px2 [{x0},{y0},{x1},{y1}] solo en {'la medida' if z['solo_en'] == 'a' else 'GrabCut'}", fill=(255, 255, 0))
        tiles.append(im)
    cols = 4
    rows = (len(tiles) + cols - 1) // cols
    sheet = Image.new("RGB", (tile * cols, tile * rows))
    for i, t in enumerate(tiles):
        sheet.paste(t, ((i % cols) * tile, (i // cols) * tile))
    sheet.save(path)
    return path
