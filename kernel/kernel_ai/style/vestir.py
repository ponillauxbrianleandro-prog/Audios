"""Resultado 2 (pixel art): OTRO personaje —equipo y ropa distintos— con las proporciones del primero, pintado con el ESTILO medido del primero.
No se pasa nada por un filtro de color: primero la SILUETA NUEVA (casco, chaleco, mochila, fusil, rodilleras, bolsillo: polígonos con detalle sobre el cuerpo de A), después
partes → volumen → detalle de cada pieza con las reglas del estilo medido (largo de rampa, salto de luz, desvío de tono, luz de borde), todo sobre la retícula de celdas.
El cuerpo (cabeza, torso, brazos y piernas de A) no se mueve: por eso las proporciones del cuerpo se miden aparte, en los dos, con el mismo medidor."""
from __future__ import annotations

import copy
import json

import numpy as np
from scipy import ndimage as ndi

from ..character.replica import seer
from ..character.replica import silueta as sil
from ..vision import color
from . import descriptores as D

LUZ = np.array([-0.62, -0.78])                      # la luz viene de arriba a la izquierda (como en A: la mano levantada y el sombrero reciben luz de ese lado)


def reglas(seen) -> dict:
    """Las reglas de estilo de A, MEDIDAS (no escritas a mano): largo de rampa, salto de luz por escalón, desvío de tono por escalón, luz de borde."""
    d = D.pixel(seen)
    return {"rampa": int(round(max(3, min(9, d["largo_de_rampa"])))), "salto_de_luz": float(d["salto_de_luz"]), "desvio_de_tono": float(d["desvio_de_tono"]),
            "contorno_luz": float(d["contorno_luz"]), "croma": float(d["croma"]), "descriptores": d}


def _to_hex(lab100):
    rgb = color.oklab_to_rgb(np.asarray(lab100, np.float32) / 100.0, clip=True)
    return ["#%02x%02x%02x" % tuple(int(round(float(v) * 255)) for v in c) for c in rgb]


def rampa(hex_base: str, n: int, dL: float, dH: float, croma_extra: float = 0.0) -> list:
    """`n` colores de oscuro a claro alrededor de `hex_base`: la luz sube `dL` por escalón y el tono se desvía `dH` grados por escalón (luces hacia lo cálido, sombras hacia lo frío)."""
    rgb = np.array([[int(hex_base[i:i + 2], 16) for i in (1, 3, 5)]], np.float32) / 255.0
    L, a, b = (color.rgb_to_oklab(rgb)[0] * 100.0).tolist()
    C = float(np.hypot(a, b)) + croma_extra
    h = float(np.degrees(np.arctan2(b, a)))
    out = []
    for i in range(n):
        t = i - (n - 1) / 2.0
        hh = np.radians(h - t * dH)                                   # luces: tono hacia el amarillo (ángulos menores); sombras: hacia el azul
        c = max(0.0, C * (1.0 - 0.05 * abs(t)))
        out.append([float(np.clip(L + t * dL, 3.0, 97.0)), float(c * np.cos(hh)), float(c * np.sin(hh))])
    return _to_hex(np.array(out, np.float32))


class _Pal:
    """Agrega colores a la paleta de Seen sin repetirlos."""

    def __init__(self, seen):
        self.pal = list(seen.palette)

    def id(self, h: str) -> int:
        if h not in self.pal:
            self.pal.append(h)
        return self.pal.index(h)

    def ramp_ids(self, hex_base, n, dL, dH, croma_extra=0.0):
        return [self.id(h) for h in rampa(hex_base, n, dL, dH, croma_extra)]


def _mask(shape, polys=(), capsules=(), ellipses=()):
    H, W = shape
    return sil.sketch_mask({"polygons": [list(map(list, p)) for p in polys], "capsules": [list(c) for c in capsules], "ellipses": [list(e) for e in ellipses]}, (W, H))


def _normal(mask):
    d = ndi.distance_transform_edt(mask)
    g = ndi.gaussian_filter(d, 1.0)
    gy, gx = np.gradient(g)
    n = np.hypot(gx, gy)
    nx = np.where(n > 1e-3, -gx / np.maximum(n, 1e-3), 0.0)
    ny = np.where(n > 1e-3, -gy / np.maximum(n, 1e-3), 0.0)
    return d, nx, ny


def pintar_pieza(idx, mask, ids, *, forma="domo", nivel_base=None, luz_borde=True):
    """Volumen de una pieza con la rampa `ids` (oscuro → claro): domo (más claro hacia adentro y hacia la luz), plano (casi uniforme con un lado más claro) o cilindro vertical."""
    n = len(ids)
    if not mask.any():
        return
    d, nx, ny = _normal(mask)
    dn = d / max(1.0, d.max())
    lit = nx * LUZ[0] + ny * LUZ[1]                                     # +1: el borde mira a la luz
    ys, xs = np.nonzero(mask)
    cy, cx = ys.mean(), xs.mean()
    yy, xx = np.mgrid[0:mask.shape[0], 0:mask.shape[1]]
    across = ((xx - cx) * LUZ[0] + (yy - cy) * LUZ[1]) / max(1.0, 0.5 * max(xs.max() - xs.min(), ys.max() - ys.min()))
    mid = (n - 1) / 2.0 if nivel_base is None else float(nivel_base)
    if forma == "domo":
        s = mid + (n - 1) * (0.30 * dn + 0.24 * lit * (1.0 - 0.6 * dn) + 0.16 * (-across) * 0 + 0.10 * across * -1) - 0.5 * (n - 1) * 0.0
        s = mid + (n - 1) * (0.34 * (dn - 0.5) + 0.26 * lit * (1.0 - 0.5 * dn) - 0.12 * across)
    elif forma == "cilindro":
        s = mid + (n - 1) * (-0.34 * across + 0.10 * (dn - 0.5))
    else:
        s = mid + (n - 1) * (-0.16 * across + 0.04 * (dn - 0.5))
    lv = np.clip(np.rint(s), 0, n - 1).astype(int)
    if luz_borde:                                                       # luz de borde: el borde que mira a la luz sube un escalón; el opuesto baja uno
        edge = mask & ~ndi.binary_erosion(mask)
        lv = np.where(edge & (lit > 0.45), np.minimum(n - 1, lv + 1), lv)
        lv = np.where(edge & (lit < -0.45), np.maximum(0, lv - 1), lv)
    idx[mask] = np.array(ids)[lv[mask]]


def linea(idx, pts, ident, *, dentro=None):
    """Una línea de 1 celda (costura, panel, correa) que pasa por los puntos."""
    for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:]):
        n = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
        for t in np.linspace(0.0, 1.0, n):
            x, y = int(round(x0 + (x1 - x0) * t)), int(round(y0 + (y1 - y0) * t))
            if 0 <= y < idx.shape[0] and 0 <= x < idx.shape[1] and (dentro is None or dentro[y, x]):
                idx[y, x] = ident


def rematerial(idx, mask, pal_lab, P, base_hex, dL, dH):
    """Cambia de MATERIAL una región sin tocar su dibujo de luz: la claridad mediana de la región pasa a la del material nuevo y cada color de A conserva su diferencia de luz con esa mediana;
    tono y croma son los del material nuevo, con el desvío de tono por escalón de luz del estilo. Un mismo color de A da siempre el mismo color nuevo. Lo casi negro (contorno) no se toca."""
    base = np.array([[int(base_hex[i:i + 2], 16) for i in (1, 3, 5)]], np.float32) / 255.0
    Lb, ab, bb = (color.rgb_to_oklab(base)[0] * 100.0).tolist()
    Cb, hb = float(np.hypot(ab, bb)), float(np.degrees(np.arctan2(bb, ab)))
    cols, cnt = np.unique(idx[mask], return_counts=True)
    ok = (cols >= 0) & (pal_lab[np.maximum(cols, 0), 0] >= 24.0)
    if not ok.any():
        return
    Lm = float(np.average(pal_lab[cols[ok], 0], weights=cnt[ok]))
    for c in cols[ok]:
        dl = float(pal_lab[c, 0] - Lm)
        Ln = float(np.clip(Lb + dl, 8.0, 95.0))
        t = float(np.clip(dl / max(1e-6, dL), -3, 3))
        hh = np.radians(hb - t * dH)
        cc = Cb * float(np.clip(1.0 - 0.01 * abs(dl), 0.4, 1.0))
        new = P.id(_to_hex(np.array([[Ln, cc * np.cos(hh), cc * np.sin(hh)]], np.float32))[0])
        idx[mask & (idx == c)] = new


def unir_colores(idx, mask, palette, objetivo):
    """Une los colores más parecidos (el menos usado pasa al más usado) hasta quedar `objetivo`: A usa 38 colores, no 120."""
    pal = np.array([[int(h[i:i + 2], 16) for i in (1, 3, 5)] for h in palette], np.uint8)
    lab = color.rgb_to_oklab(pal.astype(np.float32) / 255.0) * 100.0
    while True:
        used, cnt = np.unique(idx[mask], return_counts=True)
        if len(used) <= objetivo:
            return
        l = lab[used]
        d = np.linalg.norm(l[:, None] - l[None], axis=2) + np.eye(len(used)) * 1e9
        d = d * (1.0 + 0.0 * cnt[:, None])
        i, j = np.unravel_index(np.argmin(d), d.shape)
        lo, hi = (i, j) if cnt[i] <= cnt[j] else (j, i)
        idx[mask & (idx == used[lo])] = used[hi]


# ------------------------------------------------------------------------------------------------------------------ el ropero (coordenadas en celdas de la retícula de A)
CASCO = [(30, 46), (30, 36), (34, 28), (42, 22), (53, 20), (64, 23), (71, 29), (75, 37), (79, 42), (80, 47), (72, 48), (60, 47), (46, 48), (34, 49)]
CASCO_BANDA = [(34, 44), (45, 45), (60, 45), (74, 44)]
CHALECO = [(34, 78), (46, 76), (63, 76), (72, 79), (74, 92), (73, 112), (70, 130), (52, 133), (38, 130), (34, 112), (33, 92)]
MOCHILA = [(74, 80), (86, 78), (96, 83), (101, 94), (100, 112), (96, 128), (88, 136), (76, 135), (73, 110)]
FUSIL = [(0, 117), (9, 113), (14, 116), (16, 122), (16, 140), (11, 144), (10, 189), (5, 189), (5, 146), (1, 143), (0, 134)]
CARGADOR = [(11, 128), (17, 128), (18, 150), (13, 150)]
BOLSILLO = [(65, 108), (76, 106), (79, 114), (78, 124), (67, 126), (64, 118)]
RODILLERA_I = [(27, 150), (36, 148), (38, 156), (33, 161), (26, 158)]
RODILLERA_D = [(68, 147), (78, 149), (80, 157), (74, 161), (67, 156)]
CUELLO = [(46, 74), (58, 73), (60, 79), (46, 80)]


def vestir(a: "seer.Seen", *, semilla: int = 7) -> tuple:
    """-> (Seen del personaje nuevo, informe). `a`: lo que vio `seer` de la imagen de A. No modifica `a`."""
    out = copy.deepcopy(a)
    L = D._layer(out)
    idx = L.idx.copy()
    H, W = idx.shape
    R = reglas(a)
    n, dL, dH = R["rampa"], R["salto_de_luz"], R["desvio_de_tono"]
    n_p = min(n, 5)
    P = _Pal(out)
    lab = seer.to_lab100(np.array([[int(h[i:i + 2], 16) for i in (1, 3, 5)] for h in out.palette], np.uint8).reshape(-1, 1, 3))[:, 0, :]
    pal_lab_all = lab
    parts = a.parts if a.parts is not None else np.full((H, W), -1, np.int8)
    names = list(a.part_names)
    pid = lambda nm: names.index(nm)                                                          # noqa: E731
    body_before = idx >= 0
    # ── 1. SILUETA NUEVA: se quita el sombrero (todo lo de la cabeza por encima de la frente) y se agregan las piezas; el cuerpo queda donde estaba
    hat = (parts == pid("head")) & (np.arange(H)[:, None] <= 46) & (idx >= 0)
    # la mano levantada (hand_r, arm_r) no se toca: sigue apoyada en el borde del casco, como en A
    idx[hat] = -1
    piezas = {}
    piezas["casco"] = _mask((H, W), polys=[CASCO])
    piezas["chaleco"] = _mask((H, W), polys=[CHALECO]) & ((parts == pid("torso")) | (idx < 0) | (parts == pid("arm_l")) | (parts < 0))
    piezas["mochila"] = _mask((H, W), polys=[MOCHILA]) & (idx < 0)
    piezas["fusil"] = _mask((H, W), polys=[FUSIL, CARGADOR])
    piezas["bolsillo"] = _mask((H, W), polys=[BOLSILLO])
    piezas["rodilleras"] = _mask((H, W), polys=[RODILLERA_I, RODILLERA_D])
    piezas["cuello"] = _mask((H, W), polys=[CUELLO]) & (idx >= 0)
    # el pistolón de A (celdas oscuras de la mano izquierda, x<14, y>=126) se quita: lo reemplaza el fusil
    pistola = (parts == pid("hand_l")) & (idx >= 0) & (np.arange(W)[None, :] < 14) & (np.arange(H)[:, None] >= 126)
    idx[pistola & ~piezas["fusil"]] = -1
    # las piezas que se agregan primero ocupan celdas vacías; el chaleco y el bolsillo van SOBRE el cuerpo
    for nm in ("mochila",):
        idx[piezas[nm]] = 0
    # ── 2. PARTES: color base de cada región nueva (otra paleta que la de A)
    base = {"casco": "#5a6b3a", "chaleco": "#3c4a33", "mochila": "#7a6a45", "fusil": "#2f3136", "bolsillo": "#4b4a2e", "rodilleras": "#2a2c2b", "cuello": "#a8845b"}
    rampas = {k: P.ramp_ids(v, min(n, 5), dL * 1.3, dH) for k, v in base.items()}
    borde_a = (idx >= 0) & ~ndi.binary_erosion(idx >= 0)
    ids_b, cn_b = np.unique(idx[borde_a], return_counts=True)
    contorno = int(ids_b[np.argmax(cn_b)])                                                    # el contorno de A (su color de borde más usado) se conserva en las piezas nuevas
    # el cuerpo de A conserva su dibujo de luz: cada región se repinta con la rampa nueva en el mismo orden de claridad (el dibujo de luz de A + color nuevo)
    cuerpo = idx >= 0
    skin_like = np.zeros_like(cuerpo)
    pal_lab = lab
    ch = np.hypot(pal_lab[:, 1], pal_lab[:, 2])
    hue = np.degrees(np.arctan2(pal_lab[:, 2], pal_lab[:, 1])) % 360
    skin_ids = {i for i in range(len(a.palette)) if 25 <= hue[i] <= 80 and ch[i] > 4 and pal_lab[i, 0] > 55}
    hair_ids = {i for i in range(len(a.palette)) if 80 < hue[i] <= 115 and ch[i] > 6}
    hair_ids = {i for i in range(len(a.palette)) if 80 < hue[i] <= 115 and ch[i] > 6}
    is_skin = np.isin(idx, list(skin_ids)) & cuerpo
    # la piel se mira por zona: en la cara, el cuello, las manos y los brazos toda celda clara sin pelo es piel (A la dibuja con tonos poco saturados que el matiz solo no separa)
    zona = np.isin(parts, [pid(n) for n in ("head", "arm_l", "arm_r", "hand_l", "hand_r")]) & (np.arange(H)[:, None] >= 47) & (pal_lab[np.maximum(idx, 0), 0] > 40) & ~np.isin(idx, list(hair_ids)) & cuerpo
    voto = ndi.uniform_filter(is_skin.astype(np.float32), size=3) > 0.34                       # una celda es piel si lo es la mayoría de su vecindad (A sombrea la piel con tonos poco saturados)
    gris = zona & (ch[np.maximum(idx, 0)] < 3.0) & ~borde_a                                      # grises sueltos dentro de la piel (jaspeado de la imagen): toman la piel más cercana
    fuente = is_skin & ~gris
    if fuente.any() and gris.any():
        _, (iy, ix) = ndi.distance_transform_edt(~fuente, return_indices=True)
        idx[gris] = idx[iy[gris], ix[gris]]
        is_skin = is_skin | gris
    manga = (parts == pid("arm_l")) & (np.arange(H)[:, None] < 97)                          # la manga corta de A llega hasta y=96: de ahí para abajo el brazo es piel
    is_skin = zona & ~manga & (voto | (pal_lab[np.maximum(idx, 0), 1] > 2.0) | ~np.isin(parts, [pid("head")]))
    is_hair = np.isin(idx, list(hair_ids)) & cuerpo
    torso_cloth = (parts == pid("torso")) & cuerpo & ~is_skin & ~is_hair
    arm_cloth = ((parts == pid("arm_l")) | (parts == pid("arm_r"))) & cuerpo & ~is_skin & ~is_hair
    legs_cloth = ((parts == pid("leg_l")) | (parts == pid("leg_r"))) & cuerpo & ~is_skin & ~is_hair
    feet = ((parts == pid("foot_l")) | (parts == pid("foot_r"))) & cuerpo
    for m, bh in ((is_skin, "#a06f4a"), (is_hair, "#3d2b1f"), (torso_cloth | arm_cloth, "#8a7b52"), (legs_cloth, "#5b5a3c"), (feet, "#2b2723")):
        rematerial(idx, m & (idx >= 0) & ~borde_a, pal_lab, P, bh, dL, dH)
    # ── 3. VOLUMEN: cada pieza nueva con la rampa de A (forma propia)
    pintar_pieza(idx, piezas["mochila"], rampas["mochila"], forma="domo")
    pintar_pieza(idx, piezas["chaleco"], rampas["chaleco"], forma="plano")
    pintar_pieza(idx, piezas["cuello"], rampas["cuello"], forma="cilindro")
    pintar_pieza(idx, piezas["bolsillo"], rampas["bolsillo"], forma="plano")
    pintar_pieza(idx, piezas["rodilleras"] & (idx >= 0), rampas["rodilleras"], forma="domo")
    pintar_pieza(idx, piezas["casco"], rampas["casco"], forma="domo")
    pintar_pieza(idx, piezas["fusil"], rampas["fusil"], forma="cilindro")
    # ── 4. DETALLE: bandas, costuras, bolsillos de tela, correas, mira y cargador (líneas de 1 celda un escalón más oscuras; chispas de luz de 1 celda en el borde que mira a la luz)
    oscuro = lambda k, s=2: rampas[k][max(0, s)]                                              # noqa: E731
    linea(idx, CASCO_BANDA, rampas["casco"][1], dentro=piezas["casco"])
    linea(idx, [(36, 41), (47, 40), (61, 40), (74, 41)], rampas["casco"][-1], dentro=piezas["casco"])
    linea(idx, [(40, 80), (42, 96), (41, 112), (41, 128)], oscuro("chaleco", 1), dentro=piezas["chaleco"])          # correa del hombro
    linea(idx, [(66, 80), (66, 96), (67, 112), (68, 129)], oscuro("chaleco", 1), dentro=piezas["chaleco"])
    for (x0, y0, x1, y1) in ((42, 98, 50, 108), (54, 98, 62, 108), (42, 112, 50, 122), (54, 112, 62, 122)):                # bolsillos del chaleco
        linea(idx, [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)], oscuro("chaleco", 1), dentro=piezas["chaleco"])
        linea(idx, [(x0 + 1, y0 + 1), (x1 - 1, y0 + 1)], rampas["chaleco"][-2], dentro=piezas["chaleco"])
    linea(idx, [(76, 92), (96, 92)], oscuro("mochila", 1), dentro=piezas["mochila"])                                    # solapa de la mochila
    linea(idx, [(80, 92), (80, 100), (92, 100), (92, 92)], oscuro("mochila", 0), dentro=piezas["mochila"])
    linea(idx, [(78, 110), (98, 110)], oscuro("mochila", 1), dentro=piezas["mochila"])
    linea(idx, [(7, 140), (7, 160)], rampas["fusil"][-1], dentro=piezas["fusil"])                             # filo claro del cañón
    linea(idx, [(5, 128), (11, 128), (11, 136), (5, 136), (5, 128)], rampas["fusil"][-2], dentro=piezas["fusil"])   # cargador
    linea(idx, [(66, 112), (77, 112)], oscuro("bolsillo", 1), dentro=piezas["bolsillo"])
    # chispas de 1 celda en el borde de luz (como las de A: se miden y se comparan abajo)
    rng = np.random.default_rng(semilla)
    for k in ("casco", "mochila", "chaleco", "rodilleras", "fusil"):
        m = piezas[k] & (idx >= 0)
        edge = m & ~ndi.binary_erosion(m)
        d, nx, ny = _normal(m)
        cand = np.argwhere(edge & ((nx * LUZ[0] + ny * LUZ[1]) > 0.5))
        if len(cand):
            for y, x in cand[rng.choice(len(cand), size=min(len(cand), max(1, len(cand) // 12)), replace=False)]:
                idx[y, x] = rampas[k][-1]
    # contorno de las piezas nuevas: A tiene un anillo oscuro de 1 celda pegado a todo lo que dibuja; las piezas nuevas lo llevan igual
    anillos = {}
    ocupado = idx >= 0
    for k in ("casco", "mochila", "fusil", "chaleco", "rodilleras"):
        ring = ndi.binary_dilation(piezas[k] & (idx >= 0)) & ~ocupado
        idx[ring] = contorno
        anillos[k] = ring
        ocupado = ocupado | ring
    # ── 5. lo que quedó: el nuevo personaje es la capa idx + sus partes (cada pieza nueva es una parte propia)
    new_parts = parts.copy()
    new_names = names + ["casco", "chaleco", "mochila", "fusil", "bolsillo", "rodilleras", "cuello_tela"]
    for i, k in enumerate(("casco", "chaleco", "mochila", "fusil", "bolsillo", "rodilleras", "cuello")):
        new_parts[piezas[k] & (idx >= 0)] = len(names) + i
    for i, k in enumerate(("casco", "chaleco", "mochila", "fusil", "bolsillo", "rodilleras", "cuello")):
        if k in anillos:
            new_parts[anillos[k]] = len(names) + i
    new_parts[(idx < 0)] = -1
    unir_colores(idx, idx >= 0, P.pal, objetivo=44)
    L.idx = idx
    out.palette = P.pal
    out.parts, out.part_names = new_parts, new_names
    cover = idx >= 0
    ys, xs = np.nonzero(cover)
    out.char_mask = np.zeros(out.char_mask.shape, bool)
    out.char_mask[:H, :W] = cover
    out.char_bbox = (int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max()))
    out.notes = list(out.notes) + ["Resultado 2: personaje vestido de nuevo sobre el cuerpo de A, pintado con las reglas de estilo medidas de A"]
    return out, {"reglas": R, "piezas": {k: int(v.sum()) for k, v in piezas.items()}, "celdas_antes": int(body_before.sum()), "celdas_despues": int(cover.sum())}


# ------------------------------------------------------------------------------------------------------------------ medidas del resultado
def render(seen) -> np.ndarray:
    """RGB uint8 de la capa del personaje sobre el color de fondo, a 1 celda = 1 píxel."""
    L = D._layer(seen)
    H, W = L.idx.shape
    pal = np.array([[int(h[i:i + 2], 16) for i in (1, 3, 5)] for h in seen.palette], np.uint8)
    bg = np.array([int(seen.bg_hex[i:i + 2], 16) for i in (1, 3, 5)], np.uint8)
    img = np.empty((H, W, 3), np.uint8)
    img[:] = bg
    m = L.idx >= 0
    img[m] = pal[L.idx[m]]
    return img


GEAR = ("casco", "chaleco", "mochila", "fusil", "bolsillo", "rodilleras", "cuello_tela")


def cuerpo_para_proporciones(seen) -> tuple:
    """(máscara, partes, nombres) del CUERPO: sin las piezas de equipo que sobresalen (mochila, fusil) y con el casco contado como cabeza. Mismo medidor para A y para el resultado."""
    L = D._layer(seen)
    parts = seen.parts.copy()
    names = list(seen.part_names)
    for g in ("casco", "cuello_tela"):
        if g in names:
            parts[parts == names.index(g)] = names.index("head")
    for g in ("chaleco", "bolsillo", "rodilleras"):
        if g in names:
            parts[parts == names.index(g)] = names.index("torso") if g != "rodilleras" else names.index("leg_l")
    mask = L.idx >= 0
    for g in ("mochila", "fusil"):
        if g in names:
            mask = mask & (parts != names.index(g))
    return mask, parts, names


# ------------------------------------------------------------------------------------------------------------------ el cuerpo de A sin la imagen
def seen_a_dict(seen) -> dict:
    """Lo que hace falta para vestir: la retícula del personaje (índices de paleta), la paleta, las partes y el fondo. Sin píxeles de la imagen: es solo el MODELO de A."""
    L = D._layer(seen)
    return {"palette": list(seen.palette), "idx": L.idx.astype(int).tolist(), "parts": seen.parts.astype(int).tolist(), "part_names": list(seen.part_names), "bg_hex": seen.bg_hex,
            "size": list(seen.size), "layer": L.name}


def seen_de_dict(d: dict):
    """Inversa de `seen_a_dict` (sin tocar archivos): un `Seen` de una sola capa de personaje."""
    idx = np.array(d["idx"], np.int16)
    H, W = idx.shape
    layer = seer.LayerSeen(name=d["layer"], z=1, cell=1, offset=(0, 0), gx0=0, gy0=0, idx=idx, kind="pixel")
    ys, xs = np.nonzero(idx >= 0)
    cm = idx >= 0
    return seer.Seen(size=tuple(d["size"]), palette=list(d["palette"]), layers=[layer], char_mask=cm, char_bbox=(int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())),
                     parts=np.array(d["parts"], np.int8), part_names=list(d["part_names"]), bg_hex=d["bg_hex"], grid={d["layer"]: {"cell": 1, "offset": [0, 0], "source": "modelo"}})


def firma(seen) -> str:
    import hashlib
    L = D._layer(seen)
    h = hashlib.sha256()
    h.update(np.ascontiguousarray(L.idx).tobytes())
    h.update(json.dumps(seen.palette).encode())
    h.update(json.dumps(seen.part_names).encode())
    h.update(np.ascontiguousarray(seen.parts).tobytes())
    return h.hexdigest()


# ------------------------------------------------------------------------------------------------------------------ novedad y proporciones
def _recortar(mask, size=(96, 192)):
    ys, xs = np.nonzero(mask)
    c = mask[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    from PIL import Image
    im = Image.fromarray((c * 255).astype(np.uint8)).resize(size, Image.NEAREST)
    return np.asarray(im) > 127


def iou_silueta(m1, m2) -> float:
    """IoU de dos siluetas llevadas a la misma caja (misma altura y ancho): compara la FORMA, no el lugar ni la escala de cada imagen."""
    a, b = _recortar(m1), _recortar(m2)
    return float((a & b).sum() / max(1, (a | b).sum()))


def _lab_pal(palette):
    pal = np.array([[int(h[i:i + 2], 16) for i in (1, 3, 5)] for h in palette], np.float32) / 255.0
    return color.rgb_to_oklab(pal) * 100.0


def paleta_compartida(seen_b, otros: list, de: float = 2.5) -> dict:
    """Fracción de las CELDAS del personaje nuevo cuyo color está a menos de `de` (Oklab×100) de algún color usado por cada original. El contorno se conserva a propósito (regla de estilo), así que algo se comparte."""
    Lb = D._layer(seen_b)
    ub, cb = np.unique(Lb.idx[Lb.idx >= 0], return_counts=True)
    lb = _lab_pal(seen_b.palette)[ub]
    out = []
    for o in otros:
        Lo = D._layer(o)
        uo = np.unique(Lo.idx[Lo.idx >= 0])
        lo = _lab_pal(o.palette)[uo]
        dmin = np.linalg.norm(lb[:, None] - lo[None], axis=2).min(1)
        out.append(float(cb[dmin < de].sum() / cb.sum()))
    return {"por_original": out, "maxima": max(out), "umbral_de": de}


def conjunto_de_partes(seen) -> set:
    L = D._layer(seen)
    u = np.unique(seen.parts[(L.idx >= 0) & (seen.parts >= 0)])
    return {seen.part_names[i] for i in u}


def novedad(seen_b, originales: list, *, iou_max=0.85, paleta_max=0.35, partes_jaccard_max=0.85) -> dict:
    """Guardas de novedad frente a CADA original: forma (IoU de silueta), paleta y conjunto de partes. Un personaje que es el mismo recoloreado NO las cumple."""
    mb = D._layer(seen_b).idx >= 0
    ious = [iou_silueta(mb, D._layer(o).idx >= 0) for o in originales]
    pal = paleta_compartida(seen_b, originales)
    pb = conjunto_de_partes(seen_b)
    jac = [len(pb & conjunto_de_partes(o)) / max(1, len(pb | conjunto_de_partes(o))) for o in originales]
    ok_iou, ok_pal, ok_par = max(ious) <= iou_max, pal["maxima"] <= paleta_max, max(jac) <= partes_jaccard_max
    return {"iou_con_cada_original": ious, "iou_max_permitido": iou_max, "paleta": pal, "paleta_max_permitida": paleta_max, "partes_nuevas": sorted(pb - set().union(*[conjunto_de_partes(o) for o in originales])),
            "jaccard_partes": jac, "jaccard_max_permitido": partes_jaccard_max, "ok_forma": bool(ok_iou), "ok_paleta": bool(ok_pal), "ok_partes": bool(ok_par), "ok": bool(ok_iou and ok_pal and ok_par)}


def solo_recoloreado(a):
    """CONTROL NEGATIVO: A con otros colores y nada más (misma silueta, mismas partes). Tiene que fallar las guardas de novedad."""
    out = copy.deepcopy(a)
    pal = _lab_pal(out.palette)
    pal[:, 1:] = pal[:, 1:][:, ::-1] * np.array([1.0, -1.0])
    out.palette = _to_hex(pal)
    return out


def proporciones(a, b, tol=0.04) -> dict:
    """Mismo medidor para los dos (cuerpo sin mochila ni fusil; casco como cabeza). Cada magnitud dentro de ±tol (relativo)."""
    from . import proporciones as P
    va = P.vector(*cuerpo_para_proporciones(a))
    vb = P.vector(*cuerpo_para_proporciones(b))
    dif = {k: abs(va[k] - vb[k]) / max(abs(va[k]), abs(vb[k]), 1e-9) for k in va}
    return {"a": va, "b": vb, "diferencia_relativa": dif, "maxima": max(dif.values()), "tolerancia": tol, "ok": bool(max(dif.values()) <= tol)}


# ------------------------------------------------------------------------------------------------------------------ sello «repetido sin la imagen»
_SELLO = r"""
import sys, json, os
sys.path.insert(0, sys.argv[1])
from kernel_ai.style import vestir          # todo lo que se importa se importa ANTES de armar el gancho
_abiertos = []
_IMG = (".jpg", ".jpeg", ".png", ".bmp", ".gif", ".webp", ".tif", ".tiff")
def _h(ev, args):
    if ev == "open" and isinstance(args[0], (str, bytes)):
        _abiertos.append(os.fsdecode(args[0]))
sys.addaudithook(_h)
d = json.loads(open(sys.argv[2]).read()) if False else json.loads(sys.stdin.read())
b, _ = vestir.vestir(vestir.seen_de_dict(d))
print(json.dumps({"firma": vestir.firma(b), "abiertos": [p for p in _abiertos if p.lower().endswith(_IMG) or "ref" in os.path.basename(p).lower()]}))
"""


def sellar(a, ref_path, trabajo, *, fuente_extra: str | None = None) -> dict:
    """Repite el vestido en otro proceso con SOLO el modelo de A (JSON por la entrada estándar), con la imagen presente / borrada / reemplazada por basura, y exige la misma firma en las tres y 0 archivos de imagen
    abiertos. `fuente_extra`: texto agregado a vestir.py para el CONTROL NEGATIVO (un vestidor tramposo que abre la imagen)."""
    import shutil
    import subprocess
    import sys
    from pathlib import Path

    from ..character.mannequin import guard
    trabajo = Path(trabajo)
    pkg = trabajo / "pkg"
    if pkg.exists():
        shutil.rmtree(pkg)
    src_pkg = Path(__file__).resolve().parents[1]
    shutil.copytree(src_pkg, pkg / "kernel_ai", ignore=shutil.ignore_patterns("__pycache__", "ui", "android", "*.png", "*.gz"))
    texto = (pkg / "kernel_ai/style/vestir.py").read_text()
    if fuente_extra:
        texto += "\n" + fuente_extra
        (pkg / "kernel_ai/style/vestir.py").write_text(texto)
    hallazgos = guard.scan_source(texto, "vestir.py")
    entrada = json.dumps(seen_a_dict(a))
    copia = trabajo / ("ref_" + Path(ref_path).name)
    res, abiertos = {}, []
    for modo in ("presente", "borrada", "basura"):
        if modo == "borrada":
            copia.unlink(missing_ok=True)
        elif modo == "basura":
            copia.write_bytes(b"\x00garbage" * 64)
        else:
            shutil.copy(ref_path, copia)
        r = subprocess.run([sys.executable, "-I", "-c", _SELLO, str(pkg), "-"], input=entrada, capture_output=True, text=True, cwd=str(trabajo), timeout=600)
        if r.returncode != 0:
            res[modo] = "error: " + r.stderr[-300:]
            continue
        o = json.loads(r.stdout.strip().splitlines()[-1])
        res[modo] = o["firma"]
        abiertos += o["abiertos"]
    copia.unlink(missing_ok=True)
    return {"firmas": res, "igual_en_las_tres": len(set(res.values())) == 1 and not any(v.startswith("error") for v in res.values()), "archivos_de_imagen_abiertos": abiertos, "hallazgos_ast": hallazgos,
            "ok": bool(len(set(res.values())) == 1 and not abiertos and not hallazgos and not any(v.startswith("error") for v in res.values()))}

