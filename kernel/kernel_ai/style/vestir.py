"""Resultado 2 (pixel art): OTRO personaje —equipo y ropa distintos— con las proporciones del primero, pintado con el ESTILO medido del primero.
No se pasa nada por un filtro de color: primero la SILUETA NUEVA (casco, chaleco, mochila, fusil, rodilleras, bolsillo: polígonos con detalle sobre el cuerpo de A), después
partes → volumen → detalle de cada pieza con las reglas del estilo medido (largo de rampa, salto de luz, desvío de tono, luz de borde), todo sobre la retícula de celdas.
El cuerpo (cabeza, torso, brazos y piernas de A) no se mueve: por eso las proporciones del cuerpo se miden aparte, en los dos, con el mismo medidor."""
from __future__ import annotations

import copy
import os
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


def textura_de_tela(idx, mask, ids, rng, tam=2.2, umbral=0.55):
    """Trama de tela/camuflaje: manchas de ~`tam` celdas que suben o bajan un escalón de la rampa de la pieza (A también dibuja sus telas con manchas y celdas sueltas, no con superficies lisas)."""
    campo = ndi.gaussian_filter(rng.standard_normal(mask.shape), tam)
    campo = (campo - campo.mean()) / (campo.std() + 1e-9)
    pos = {int(v): i for i, v in enumerate(ids)}
    ys, xs = np.nonzero(mask & (idx >= 0))
    for y, x in zip(ys, xs):
        i = pos.get(int(idx[y, x]))
        if i is None:
            continue
        if campo[y, x] > umbral:
            idx[y, x] = ids[min(len(ids) - 1, i + 1)]
        elif campo[y, x] < -umbral:
            idx[y, x] = ids[max(0, i - 1)]


def linea(idx, pts, ident, *, dentro=None):
    """Una línea de 1 celda (costura, panel, correa) que pasa por los puntos."""
    for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:]):
        n = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
        for t in np.linspace(0.0, 1.0, n):
            x, y = int(round(x0 + (x1 - x0) * t)), int(round(y0 + (y1 - y0) * t))
            if 0 <= y < idx.shape[0] and 0 <= x < idx.shape[1] and (dentro is None or dentro[y, x]):
                idx[y, x] = ident


def rematerial(idx, mask, pal_lab, P, base_hex, dL, dH, peso_luz=0.1):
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
        Ln = float(np.clip(Lm + peso_luz * (Lb - Lm) + dl, 8.0, 95.0))                     # casi la misma luz que A (el salto contra el contorno y los vecinos no cambia): el material nuevo cambia sobre todo de tono y croma
        t = float(np.clip(dl / max(1e-6, dL), -1.5, 1.5))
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
CULATA = [(0, 116), (8, 113), (14, 117), (16, 124), (16, 134), (11, 138), (1, 137), (0, 128)]
CUERPO_F = [(1, 134), (16, 133), (19, 142), (16, 152), (2, 150)]
CANON = [(7, 150), (11, 150), (10, 190), (7, 190)]
GUARDAMANO = [(4, 156), (13, 156), (13, 174), (4, 174)]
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
    # restos del sombrero: el contorno oscuro de su ala queda suelto (sin cuerpo detrás) a la izquierda y arriba de la cara; se pela mientras no toque ninguna celda clara
    for _ in range(4):
        oscuro_ = (idx >= 0) & (pal_lab_all[np.maximum(idx, 0), 0] < 24.0) & (parts == pid("head")) & (np.arange(H)[:, None] <= 66)
        claro_ = (idx >= 0) & ~oscuro_
        toca = ndi.binary_dilation(claro_, structure=np.ones((3, 3), bool))
        suelto = oscuro_ & ~toca
        borde_v = oscuro_ & (ndi.convolve((idx < 0).astype(np.int32), np.ones((3, 3), np.int32), mode="constant", cval=1) >= 5) & ~ndi.binary_dilation(claro_ & (pal_lab_all[np.maximum(idx, 0), 0] > 40))
        if not (suelto | borde_v).any():
            break
        idx[suelto | borde_v] = -1
    # y las rayitas finas (1 celda de ancho) que dejó el borde del ala sobre el pelo: lo que no sobrevive a una apertura de 2×2 y es oscuro, arriba de la boca, se quita
    cuerpo_ = idx >= 0
    fino = cuerpo_ & ~ndi.binary_opening(cuerpo_, structure=np.ones((2, 2), bool))
    rayita = fino & (parts == pid("head")) & (np.arange(H)[:, None] <= 60) & (pal_lab_all[np.maximum(idx, 0), 0] < 50.0)
    idx[rayita] = -1
    # trozos sueltos grises del ala (gris = sin croma): componentes chicos de celdas grises de la cabeza, arriba de la boca, que no son pelo ni piel
    chroma_ = np.hypot(pal_lab_all[:, 1], pal_lab_all[:, 2])
    gris_ = (idx >= 0) & (chroma_[np.maximum(idx, 0)] < 4.0) & (parts == pid("head")) & (np.arange(H)[:, None] <= 58)
    lbl, nl = ndi.label(gris_, structure=np.ones((3, 3), bool))
    for i in range(1, nl + 1):
        comp = lbl == i
        if comp.sum() <= 45:
            idx[comp] = -1
    claro_gris = (idx >= 0) & (chroma_[np.maximum(idx, 0)] < 2.0) & (pal_lab_all[np.maximum(idx, 0), 0] >= 46.0) & (parts == pid("head")) & (np.arange(H)[:, None] <= 58)
    if claro_gris.any():                                                                                   # grises claros del ala que quedaron metidos entre el pelo: toman el pelo o la piel más cercana
        _, (gy, gx) = ndi.distance_transform_edt(claro_gris | (idx < 0), return_indices=True)
        idx[claro_gris] = idx[gy[claro_gris], gx[claro_gris]]
    idx[(parts == pid("head")) & (np.arange(H)[:, None] <= 52) & (np.arange(W)[None, :] <= 25)] = -1      # el extremo izquierdo del ala (x 19–25, y 47–52), sin pelo detrás: es del sombrero
    piezas = {}
    piezas["casco"] = _mask((H, W), polys=[CASCO])
    piezas["chaleco"] = _mask((H, W), polys=[CHALECO]) & ((parts == pid("torso")) | (idx < 0) | (parts == pid("arm_l")) | (parts < 0))
    piezas["mochila"] = _mask((H, W), polys=[MOCHILA]) & (idx < 0)
    piezas["fusil"] = _mask((H, W), polys=[CULATA, CUERPO_F, CANON, CARGADOR])
    piezas["madera"] = _mask((H, W), polys=[CULATA, GUARDAMANO]) & piezas["fusil"]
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
    base = {"casco": "#5a6b3a", "chaleco": "#3c4a33", "mochila": "#7a6a45", "fusil": "#2f3136", "madera": "#5a4630", "bolsillo": "#4b4a2e", "rodilleras": "#2a2c2b", "cuello": "#a8845b"}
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
    hair_ids = {i for i in range(len(a.palette)) if 88 < hue[i] <= 120 and ch[i] > 8}
    hair_ids = {i for i in range(len(a.palette)) if 88 < hue[i] <= 120 and ch[i] > 8}
    is_skin = np.isin(idx, list(skin_ids)) & cuerpo
    # la piel se mira por zona: en la cara, el cuello, las manos y los brazos toda celda clara sin pelo es piel (A la dibuja con tonos poco saturados que el matiz solo no separa)
    zona = np.isin(parts, [pid(n) for n in ("head", "arm_l", "arm_r", "hand_l", "hand_r")]) & (np.arange(H)[:, None] >= 47) & (pal_lab[np.maximum(idx, 0), 0] > 28) & ~np.isin(idx, list(hair_ids)) & cuerpo
    voto = ndi.uniform_filter(is_skin.astype(np.float32), size=3) > 0.34                       # una celda es piel si lo es la mayoría de su vecindad (A sombrea la piel con tonos poco saturados)
    gris = zona & (ch[np.maximum(idx, 0)] < 3.0) & ~borde_a                                      # grises sueltos dentro de la piel (jaspeado de la imagen): toman la piel más cercana
    fuente = is_skin & ~gris
    if fuente.any() and gris.any():
        _, (iy, ix) = ndi.distance_transform_edt(~fuente, return_indices=True)
        idx[gris] = idx[iy[gris], ix[gris]]
        is_skin = is_skin | gris
    manga = (parts == pid("arm_l")) & (np.arange(H)[:, None] < 97)                          # la manga corta de A llega hasta y=96: de ahí para abajo el brazo es piel
    is_skin = zona & ~manga                                                                  # toda la zona de cara, cuello, manos y brazos que no es pelo ni contorno es piel (A la sombrea con tonos que el matiz solo no separa)
    is_hair = np.isin(idx, list(hair_ids)) & cuerpo
    torso_cloth = (parts == pid("torso")) & cuerpo & ~is_skin & ~is_hair
    arm_cloth = ((parts == pid("arm_l")) | (parts == pid("arm_r"))) & cuerpo & ~is_skin & ~is_hair
    legs_cloth = ((parts == pid("leg_l")) | (parts == pid("leg_r"))) & cuerpo & ~is_skin & ~is_hair
    feet = ((parts == pid("foot_l")) | (parts == pid("foot_r"))) & cuerpo
    for m, bh, pl in ((is_skin, "#a06f4a", 0.1), (is_hair, "#4a3322", 0.55), (torso_cloth | arm_cloth, "#8a7b52", 0.1), (legs_cloth, "#5b5a3c", 0.1), (feet, "#2b2723", 0.1)):
        rematerial(idx, m & (idx >= 0) & ~borde_a, pal_lab, P, bh, dL, dH, pl)
    # la mano levantada de A rodea con los dedos algo que ya no está (el ala del sombrero): sus agujeros de fondo encerrados se cierran con piel y queda un saludo militar sobre el casco
    mano = ndi.binary_dilation(parts == pid("hand_r"), iterations=2)
    for_ = ndi.binary_fill_holes(idx >= 0) & (idx < 0) & mano
    if for_.any():
        piel_ids = idx[(parts == pid("hand_r")) & (idx >= 0) & ~borde_a]
        if len(piel_ids):
            idx[for_] = int(np.bincount(piel_ids).argmax())
    # ── 3. VOLUMEN: cada pieza nueva con la rampa de A (forma propia)
    pintar_pieza(idx, piezas["mochila"], rampas["mochila"], forma="domo")
    pintar_pieza(idx, piezas["chaleco"], rampas["chaleco"], forma="cilindro")
    pintar_pieza(idx, piezas["cuello"], rampas["cuello"], forma="cilindro")
    pintar_pieza(idx, piezas["bolsillo"], rampas["bolsillo"], forma="plano")
    pintar_pieza(idx, piezas["rodilleras"] & (idx >= 0), rampas["rodilleras"], forma="domo")
    pintar_pieza(idx, piezas["casco"], rampas["casco"], forma="domo")
    rng_t = np.random.default_rng(semilla + 1)
    for k_ in ("chaleco", "mochila", "casco"):
        textura_de_tela(idx, piezas[k_] & (idx >= 0), rampas[k_], rng_t, tam=1.6 if k_ == "casco" else 1.3, umbral=0.8 if k_ == "casco" else 0.45)
    pintar_pieza(idx, piezas["fusil"], rampas["fusil"], forma="cilindro")
    pintar_pieza(idx, piezas["madera"], rampas["madera"], forma="cilindro")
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
    linea(idx, [(8, 152), (8, 188)], rampas["fusil"][-1], dentro=piezas["fusil"])                             # filo claro del cañón
    linea(idx, [(14, 134), (17, 146)], rampas["fusil"][0], dentro=piezas["fusil"])                            # ventana de expulsión
    linea(idx, [(8, 188), (9, 188)], rampas["fusil"][0], dentro=piezas["fusil"])                              # boca
    linea(idx, [(5, 164), (12, 164)], rampas["madera"][0], dentro=piezas["madera"])                           # junta del guardamano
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
    # los oscuros casi neutros (contornos, metal, suelas) se parecen entre dos dibujos cualesquiera: se les da otro matiz (oliva) con la misma luz; es una regla de material, igual para todo el personaje
    usados = np.unique(idx[idx >= 0])
    lab_p = seer.to_lab100(np.array([[int(h[i:i + 2], 16) for i in (1, 3, 5)] for h in P.pal], np.uint8).reshape(-1, 1, 3))[:, 0, :]
    mapa = {}
    for u in usados:
        Lu, au, bu = lab_p[u]
        if Lu < 46.0 and np.hypot(au, bu) < 4.0:
            mapa[int(u)] = P.id(_to_hex(np.array([[Lu, au - 1.6, bu + 3.4]], np.float32))[0])
    for u, v in mapa.items():
        idx[idx == u] = v
    # (sin unir_colores: la rampa de cada región tiene tantos escalones como la de A)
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


def iou_alineada(m1, m2, rango: int = 6) -> float:
    """IoU máximo sobre corrimientos de ±`rango` celdas (en x y en y) de las siluetas SIN llevarlas a la misma caja: la guarda no se esquiva corriendo A unas celdas."""
    H = max(m1.shape[0], m2.shape[0]) + 2 * rango
    W = max(m1.shape[1], m2.shape[1]) + 2 * rango
    a = np.zeros((H, W), bool)
    a[rango:rango + m1.shape[0], rango:rango + m1.shape[1]] = m1
    mejor = 0.0
    for dy in range(-rango, rango + 1):
        for dx in range(-rango, rango + 1):
            b = np.zeros((H, W), bool)
            y0, x0 = rango + dy, rango + dx
            if y0 < 0 or x0 < 0 or y0 + m2.shape[0] > H or x0 + m2.shape[1] > W:
                continue
            b[y0:y0 + m2.shape[0], x0:x0 + m2.shape[1]] = m2
            mejor = max(mejor, float((a & b).sum() / max(1, (a | b).sum())))
    return mejor


def _lab_pal(palette):
    pal = np.array([[int(h[i:i + 2], 16) for i in (1, 3, 5)] for h in palette], np.float32) / 255.0
    return color.rgb_to_oklab(pal) * 100.0


def paleta_por_colores(seen_b, otros: list, de: float = 2.5) -> list:
    """Fracción de los COLORES (no de las celdas) del personaje nuevo que están a menos de `de` de algún color de cada original."""
    Lb = D._layer(seen_b)
    lb = _lab_pal(seen_b.palette)[np.unique(Lb.idx[Lb.idx >= 0])]
    out = []
    for o in otros:
        Lo = D._layer(o)
        lo = _lab_pal(o.palette)[np.unique(Lo.idx[Lo.idx >= 0])]
        out.append(float((np.linalg.norm(lb[:, None] - lo[None], axis=2).min(1) < de).mean()))
    return out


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
    ious = [max(iou_silueta(mb, D._layer(o).idx >= 0), iou_alineada(mb, D._layer(o).idx >= 0)) for o in originales]      # el máximo entre «a la misma caja» y «alineada con corrimientos»: no se esquiva corriendo A
    pal = paleta_compartida(seen_b, originales)
    pal["por_colores"] = paleta_por_colores(seen_b, originales)
    pal["maxima"] = max(pal["maxima"], max(pal["por_colores"]))                                                             # el límite vale por celdas Y por colores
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
from kernel_ai.style import resultado2
_abiertos = []
_IMG = (".jpg", ".jpeg", ".png", ".bmp", ".gif", ".webp", ".tif", ".tiff")
def _h(ev, args):
    if ev == "open" and isinstance(args[0], (str, bytes)):
        _abiertos.append(os.fsdecode(args[0]))
sys.addaudithook(_h)
d = json.loads(open(sys.argv[2]).read()) if False else json.loads(sys.stdin.read())
if os.environ.get("SELLO_OTRO_CUERPO") == "1":
    b, _ = resultado2.vestir_otro_cuerpo(vestir.seen_de_dict(d), en_su_lugar=True)
else:
    b, _ = vestir.vestir(vestir.seen_de_dict(d))
print(json.dumps({"firma": vestir.firma(b), "abiertos": [p for p in _abiertos if p.lower().endswith(_IMG) or "ref" in os.path.basename(p).lower()]}))
"""


def _fuentes_de_resultado2(pkg) -> str:
    """Código de las funciones de `resultado2` que usa el vestido en otro cuerpo (no el generador de demostración, que sí abre imágenes)."""
    import ast
    texto = (pkg / "kernel_ai/style/resultado2.py").read_text()
    usa = {"anclas", "_mapa", "vestir_otro_cuerpo", "_en_su_lugar"}
    return "\n\n".join(ast.get_source_segment(texto, n) for n in ast.parse(texto).body if isinstance(n, ast.FunctionDef) and n.name in usa)


def _sellar_en_proceso(a, ref_path, trabajo, *, fuente_extra: str | None, otro_cuerpo: bool) -> dict:
    """Lo mismo que `sellar`, EN ESTE PROCESO: donde no se puede lanzar otro Python (Android: `sys.executable` es `app_process`; ejecutable congelado: es la propia aplicación) — ver `aislado.py`. El árbol de sintaxis se revisa
    sobre el código vivo (más `fuente_extra`), el vestido se repite con calentamiento previo y el gancho de auditoría de este hilo anota los archivos de imagen que se abren. Garantía más débil que un proceso aparte; el informe lo dice (`modo`).
    Con `otro_cuerpo` y `fuente_extra` el control corre solo en el árbol de sintaxis: `resultado2.vestir_otro_cuerpo` llama al módulo vivo."""
    import sys
    from pathlib import Path

    from .. import aislado
    from ..character.mannequin import guard
    from . import resultado2
    raiz = Path(__file__).resolve().parents[2]
    texto = Path(__file__).read_text(encoding="utf-8") + ("\n" + fuente_extra if fuente_extra else "")
    hallazgos = guard.scan_source(texto, "vestir.py") + guard.scan_source(_fuentes_de_resultado2(raiz), "resultado2.py (solo lo que usa el vestido)")
    entrada = json.dumps(seen_a_dict(a))
    ns = aislado.espacio_con_fuente_extra(sys.modules[__name__], fuente_extra)

    def correr() -> str:
        s = ns["seen_de_dict"](json.loads(entrada))
        b, _ = resultado2.vestir_otro_cuerpo(s, en_su_lugar=True) if otro_cuerpo else ns["vestir"](s)
        return ns["firma"](b)

    res, abiertos = aislado.repetir_sin_la_imagen(ref_path, Path(trabajo), correr)
    igual = len(set(res.values())) == 1 and not any(v.startswith("error") for v in res.values())
    return {"firmas": res, "igual_en_las_tres": bool(igual), "archivos_de_imagen_abiertos": abiertos, "hallazgos_ast": hallazgos, "ok": bool(igual and not abiertos and not hallazgos), "modo": aislado.modo()}


def sellar(a, ref_path, trabajo, *, fuente_extra: str | None = None, otro_cuerpo: bool = False) -> dict:
    """Repite el vestido en otro proceso con SOLO el modelo de A (JSON por la entrada estándar), con la imagen presente / borrada / reemplazada por basura, y exige la misma firma en las tres y 0 archivos de imagen
    abiertos. `fuente_extra`: texto agregado a vestir.py para el CONTROL NEGATIVO (un vestidor tramposo que abre la imagen). Donde no se puede lanzar otro Python (Android, ejecutable congelado) corre en este proceso
    (`_sellar_en_proceso`) y el informe dice `modo`."""
    import shutil
    import subprocess
    import sys
    from pathlib import Path

    from .. import aislado
    from ..character.mannequin import guard
    if not aislado.hay_python_aparte():
        return _sellar_en_proceso(a, ref_path, trabajo, fuente_extra=fuente_extra, otro_cuerpo=otro_cuerpo)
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
    hallazgos = guard.scan_source(texto, "vestir.py") + guard.scan_source(_fuentes_de_resultado2(pkg), "resultado2.py (solo lo que usa el vestido)")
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
        r = subprocess.run([sys.executable, "-I", "-c", _SELLO, str(pkg), "-"], input=entrada, capture_output=True, text=True, cwd=str(trabajo), timeout=600,
                           env={**os.environ, "SELLO_OTRO_CUERPO": "1" if otro_cuerpo else "0"})
        if r.returncode != 0:
            res[modo] = "error: " + r.stderr[-300:]
            continue
        o = json.loads(r.stdout.strip().splitlines()[-1])
        res[modo] = o["firma"]
        abiertos += o["abiertos"]
    copia.unlink(missing_ok=True)
    return {"firmas": res, "igual_en_las_tres": len(set(res.values())) == 1 and not any(v.startswith("error") for v in res.values()), "archivos_de_imagen_abiertos": abiertos, "hallazgos_ast": hallazgos,
            "ok": bool(len(set(res.values())) == 1 and not abiertos and not hallazgos and not any(v.startswith("error") for v in res.values())), "modo": aislado.modo()}

