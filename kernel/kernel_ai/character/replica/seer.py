"""«Ver»: la ÚNICA etapa de la réplica que mira la imagen. Entrega números (cuadrícula, paleta, capas, silueta, partes) y nada más sale de acá hacia el modelo.

Para pixel art mide la cuadrícula de cada capa por separado (el personaje puede ir en celdas de 6 px y el escenario o la interfaz a 1:1), separa personaje / escenario / interfaz,
cuantiza a una paleta chica (la que tenía el arte antes del ruido de compresión) y limpia el ruido JPEG sin tocar los detalles de un píxel que son del dibujo."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy import ndimage as ndi

from ...vision import color, pixelgrid

DE_STEP = 4.0              # salto de color (Oklab×100) entre vecinos que todavía se considera «fondo suave»
DE_BG_FRINGE = 6.0         # un píxel de borde se queda con el fondo si se parece a él


@dataclass
class LayerSeen:
    name: str
    z: int
    cell: int
    offset: tuple
    gx0: int
    gy0: int
    idx: np.ndarray                      # (gh, gw) int16 índice en la paleta global; -1 = la capa no cubre esa celda
    kind: str = "pixel"


@dataclass
class Seen:
    size: tuple                          # (W, H)
    palette: list                        # «#rrggbb»
    layers: list
    char_mask: np.ndarray                # bool H×W (píxel): silueta del personaje tal como se midió
    char_bbox: tuple
    parts: np.ndarray | None             # int8 (gh, gw) en la retícula del personaje (-1 afuera)
    part_names: list
    bg_hex: str
    grid: dict                           # {capa: {cell, offset, source}}
    notes: list = field(default_factory=list)
    cleaning: dict = field(default_factory=dict)


# ------------------------------------------------------------------------------------------------------------------ color
def to_lab100(u8):
    return color.rgb_to_oklab(np.asarray(u8, np.float32) / 255.0) * 100.0


def _hex(rgb) -> str:
    return "#%02x%02x%02x" % tuple(int(round(float(v))) for v in rgb)


def quantize(u8_pixels: np.ndarray, *, k_min=4, k_max=64, de_mean=1.6, de_p98=5.0, weights=None):
    """Paleta chica por k-medias en Oklab (inicio determinista por el más lejano). -> (centros uint8 [k,3], etiquetas por color único, únicos, cuentas).
    Crece hasta que el error medio y el percentil 98 entran en las metas o se llega al tope."""
    flat = np.asarray(u8_pixels, np.uint8).reshape(-1, 3)
    uniq, inv, cnt = np.unique(flat, axis=0, return_inverse=True, return_counts=True)
    lab = to_lab100(uniq)
    w = cnt.astype(np.float64)
    order = np.argsort(-w)
    k = k_min
    best = None
    while True:
        cent = [lab[order[0]]]
        d = np.linalg.norm(lab - cent[0], axis=1)
        while len(cent) < min(k, len(uniq)):
            j = int(np.argmax(d * np.sqrt(w)))                     # el más lejano, ponderado (lo raro y chico no manda)
            cent.append(lab[j])
            d = np.minimum(d, np.linalg.norm(lab - lab[j], axis=1))
        C = np.array(cent)
        for _ in range(14):
            D = np.linalg.norm(lab[:, None, :] - C[None, :, :], axis=2)
            lab_id = D.argmin(1)
            newC = C.copy()
            for i in range(len(C)):
                sel = lab_id == i
                if sel.any():
                    newC[i] = (lab[sel] * w[sel, None]).sum(0) / w[sel].sum()
            if np.allclose(newC, C, atol=1e-3):
                break
            C = newC
        D = np.linalg.norm(lab[:, None, :] - C[None, :, :], axis=2)
        lab_id = D.argmin(1)
        err = D[np.arange(len(uniq)), lab_id]
        mean = float((err * w).sum() / w.sum())
        o = np.argsort(err)
        cs = np.cumsum(w[o]) / w.sum()
        p98 = float(err[o][np.searchsorted(cs, 0.98)])
        best = (C, lab_id, mean, p98)
        if (mean <= de_mean and p98 <= de_p98) or k >= min(k_max, len(uniq)):
            break
        k = min(k_max, int(k * 1.5) + 1)
    C, lab_id, mean, p98 = best
    # el color de cada grupo = el color REAL (un píxel del original) más cercano al centro, ponderado por frecuencia: así la paleta es de colores que existen
    cents = []
    for i in range(len(C)):
        sel = np.nonzero(lab_id == i)[0]
        if sel.size == 0:
            continue
        mw = np.average(uniq[sel].astype(np.float64), axis=0, weights=w[sel])
        cents.append(mw)
    cents = np.clip(np.round(np.array(cents)), 0, 255).astype(np.uint8)
    return cents, {"mean_de": round(mean, 2), "p98_de": round(p98, 2), "k": int(len(cents))}


def nearest_idx(u8, pal_u8):
    """Índice de la paleta más cercano (Oklab) para cada píxel de `u8` (…×3)."""
    shape = u8.shape[:-1]
    flat = u8.reshape(-1, 3)
    uniq, inv = np.unique(flat, axis=0, return_inverse=True)
    D = np.linalg.norm(to_lab100(uniq)[:, None, :] - to_lab100(pal_u8)[None, :, :], axis=2)
    return D.argmin(1)[inv].reshape(shape).astype(np.int16)


# ------------------------------------------------------------------------------------------------------------------ fondo y capas
def background_mask(u8: np.ndarray) -> np.ndarray:
    """Fondo = lo que se alcanza desde el borde por saltos suaves de color (un degradado o rayos de luz pasan; el borde duro de un personaje no).
    Los huecos del personaje que son del color del fondo (entre el brazo y el cuerpo) también son fondo."""
    sm = ndi.gaussian_filter(to_lab100(u8), sigma=(0.7, 0.7, 0))
    gx = np.zeros(sm.shape[:2])
    gy = np.zeros(sm.shape[:2])
    gx[:, :-1] = np.linalg.norm(np.diff(sm, axis=1), axis=2)
    gx[:, 1:] = np.maximum(gx[:, 1:], gx[:, :-1])
    gy[:-1, :] = np.linalg.norm(np.diff(sm, axis=0), axis=2)
    gy[1:, :] = np.maximum(gy[1:, :], gy[:-1, :])
    smooth = np.maximum(gx, gy) < DE_STEP
    lab, n = ndi.label(smooth)
    border = np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
    border = border[border > 0]
    bg0 = np.isin(lab, border)
    bg = bg0.copy()
    if bg0.any():
        dist, (iy, ix) = ndi.distance_transform_edt(~bg0, return_indices=True)
        # huecos suaves que no tocan el borde pero tienen el color del fondo que los rodea (entre el brazo y el cuerpo)
        rest = smooth & ~bg0
        lab2, n2 = ndi.label(rest)
        for i in range(1, n2 + 1):
            comp = lab2 == i
            if np.linalg.norm(sm[comp].mean(0) - sm[iy[comp], ix[comp]].mean(0)) < DE_BG_FRINGE and comp.sum() < 0.25 * smooth.size:
                bg |= comp                                         # (la camisa es lisa y encerrada, pero NO se parece al fondo: se queda en el personaje)
        # píxeles de borde: del fondo si están a ≤ 1,5 px de él y se parecen al fondo más cercano (la orilla borrosa del JPEG)
        band = (~bg0) & (dist <= 1.5)
        likeness = np.linalg.norm(sm - sm[iy, ix], axis=2)
        bg |= band & (likeness < DE_BG_FRINGE)
    return bg


def split_components(fg: np.ndarray, merge_px: int):
    """Componentes del primer plano (8-conexo, fusionando los que están a menos de `merge_px`). -> (etiquetas, índice del personaje = el de mayor área)."""
    grown = ndi.binary_dilation(fg, structure=np.ones((3, 3), bool), iterations=max(0, merge_px)) if merge_px > 0 else fg
    lab, n = ndi.label(grown, structure=np.ones((3, 3), int))
    lab = np.where(fg, lab, 0)
    if n == 0:
        return lab, 0
    areas = ndi.sum(fg, lab, index=np.arange(1, n + 1))
    return lab, int(np.argmax(areas)) + 1


# ------------------------------------------------------------------------------------------------------------------ cuadrícula y muestreo
def sample_cells(u8: np.ndarray, cell: int, offset, mask: np.ndarray | None = None):
    """Color mediano de cada celda (las parciales del borde incluidas) y, si hay máscara, la fracción de la celda que cae en ella. -> (rgb uint8 [gh,gw,3], frac [gh,gw], gx0, gy0)."""
    H, W = u8.shape[:2]
    ox, oy = offset
    gx0 = -((ox + cell - 1) // cell) if ox > 0 else 0
    gy0 = -((oy + cell - 1) // cell) if oy > 0 else 0
    gw = -(-(W - ox) // cell) - gx0
    gh = -(-(H - oy) // cell) - gy0
    rgb = np.zeros((gh, gw, 3), np.uint8)
    frac = np.zeros((gh, gw), np.float32)
    for j in range(gh):
        ya = max(0, oy + (gy0 + j) * cell)
        yb = min(H, oy + (gy0 + j + 1) * cell)
        for i in range(gw):
            xa = max(0, ox + (gx0 + i) * cell)
            xb = min(W, ox + (gx0 + i + 1) * cell)
            blk = u8[ya:yb, xa:xb].reshape(-1, 3)
            if mask is not None:
                mk = mask[ya:yb, xa:xb].ravel()
                frac[j, i] = float(mk.mean())
                if mk.any():
                    blk = blk[mk]
            rgb[j, i] = np.median(blk, axis=0)
    return rgb, frac, gx0, gy0


def clean_index(idx: np.ndarray, pal_u8: np.ndarray, valid: np.ndarray, *, passes: int = 1):
    """Limpia SOLO lo que es ruido seguro de compresión: una celda sin ningún vecino igual (ni en diagonal) cuyo color es casi el de sus vecinos. Los detalles de una celda con
    vecinos de su color (un brillo en una línea, un ojo, un píxel de contorno) se quedan: medido en la vaquera, limpiar más (halos, celdas con ≤ 2 vecinos iguales) cambiaba
    1 de cada 3 celdas y bajaba el parecido con el original. -> (índices limpios, celdas cambiadas)."""
    out = idx.copy()
    pal_lab = to_lab100(pal_u8)
    changed = 0
    H, W = out.shape
    for _ in range(passes):
        pad = np.pad(out, 1, constant_values=-1)
        nb8 = np.stack([pad[a:a + H, b:b + W] for a in range(3) for b in range(3) if (a, b) != (1, 1)], 0)
        same8 = (nb8 == out[None]).sum(0)
        todo = np.argwhere(valid & (out >= 0) & (same8 == 0))
        new = out.copy()
        mods = 0
        for y, x in todo:
            c = out[y, x]
            neigh = [int(v) for v in nb8[:, y, x] if v >= 0]
            if len(neigh) < 3:
                continue
            vals, cn = np.unique(neigh, return_counts=True)
            a = int(vals[np.argmax(cn)])
            if np.linalg.norm(pal_lab[c] - pal_lab[a]) < 8.0:
                new[y, x] = a
                mods += 1
        out = new
        changed += mods
        if not mods:
            break
    return out, changed


def _split_by_grid(u8, fg_char, cell, offset, purity_min: float = 0.7):
    """-> (personaje alineado a la cuadrícula, el resto del primer plano). Una celda es del personaje si al menos la mitad es primer plano y casi toda tiene un solo color."""
    H, W = fg_char.shape
    lab = to_lab100(u8)
    ox, oy = offset
    gx0 = -((ox + cell - 1) // cell) if ox > 0 else 0
    gy0 = -((oy + cell - 1) // cell) if oy > 0 else 0
    gw = -(-(W - ox) // cell) - gx0
    gh = -(-(H - oy) // cell) - gy0
    ok = np.zeros((gh, gw), bool)
    mg = max(0, (cell - 4) // 2) if cell > 4 else 0
    for j in range(gh):
        ya, yb = max(0, oy + (gy0 + j) * cell), min(H, oy + (gy0 + j + 1) * cell)
        for i in range(gw):
            xa, xb = max(0, ox + (gx0 + i) * cell), min(W, ox + (gx0 + i + 1) * cell)
            if fg_char[ya:yb, xa:xb].mean() < 0.5:
                continue
            # el centro de la celda (4×4): lo que cae a caballo de dos celdas no es de un solo color
            blk = lab[ya + mg: max(ya + mg + 1, yb - mg), xa + mg: max(xa + mg + 1, xb - mg)].reshape(-1, 3)
            if not len(blk):
                continue
            med = np.median(blk, axis=0)
            ok[j, i] = float((np.linalg.norm(blk - med, axis=1) < 5.0).mean()) >= max(purity_min, 0.8)
    lab_c, n = ndi.label(ok)
    if n == 0:
        return fg_char, np.zeros_like(fg_char)
    best = int(np.argmax(ndi.sum(ok, lab_c, range(1, n + 1)))) + 1
    cells = ndi.binary_fill_holes(lab_c == best)
    big = np.repeat(np.repeat(cells, cell, 0), cell, 1)
    yst, xst = oy + gy0 * cell, ox + gx0 * cell
    full = np.zeros((H, W), bool)
    ys, xs = max(0, yst), max(0, xst)
    sub = big[ys - yst: ys - yst + (H - ys), xs - xst: xs - xst + (W - xs)]
    full[ys: ys + sub.shape[0], xs: xs + sub.shape[1]] = sub
    char = fg_char & full
    return char, fg_char & ~full


# ------------------------------------------------------------------------------------------------------------------ ver
def see(u8: np.ndarray, *, character_mask: np.ndarray | None = None, grid_hint: dict | None = None) -> Seen:
    """De una imagen RGB uint8 a lo medido. `character_mask`: corrección de la persona (bool H×W) que reemplaza a la automática."""
    u8 = np.asarray(u8, np.uint8)
    H, W = u8.shape[:2]
    notes = []
    bg = background_mask(u8)
    fg = ~bg
    # personaje = la pieza mayor del primer plano; lo que está pegado a ella (sombra del suelo, arma) se une
    probe = max(2, int(round(0.012 * max(H, W))))
    comp_lab, ci = split_components(fg, probe)
    if character_mask is not None:
        char_px = np.asarray(character_mask, bool)
        notes.append("silueta corregida por la persona")
    else:
        char_px = comp_lab == ci if ci else np.zeros_like(fg)
    ys, xs = np.nonzero(char_px)
    if ys.size == 0:
        raise ValueError("no encontré a ningún personaje (todo es fondo suave)")
    bbox = (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1)
    ui_px = fg & ~char_px
    # cuadrícula del personaje: en un recorte alrededor de él, para que el escenario no confunda la medición
    x0, y0, x1, y1 = bbox
    pad = 6
    crop = u8[max(0, y0 - pad): y1 + pad, max(0, x0 - pad): x1 + pad]
    det = pixelgrid.detect(crop.astype(np.float32) / 255.0)
    cell = int(det["cell_size"] or 1) if det.get("is_pixel_art") else 1
    ox_c, oy_c = det.get("offset", [0, 0])
    cx0, cy0 = max(0, x0 - pad), max(0, y0 - pad)
    offset = ((ox_c + cx0) % cell, (oy_c + cy0) % cell) if cell > 1 else (0, 0)
    if grid_hint:
        cell, offset = int(grid_hint["cell"]), tuple(grid_hint.get("offset", (0, 0)))
    grid = {"personaje": {"cell": cell, "offset": list(offset), "source": "medida (pixelgrid)" if not grid_hint else "indicada"}, "escenario": {"cell": 1, "offset": [0, 0], "source": "1:1"},
            "interfaz": {"cell": 1, "offset": [0, 0], "source": "1:1"}}
    if cell > 1 and character_mask is None:
        # lo que no está alineado con la cuadrícula del personaje (el «29», la botella, los íconos) es de otra capa: se mide por cuántos píxeles de cada celda
        # tienen el color de la celda (en arte alineado la celda es pura; en lo que cae a caballo de dos celdas, no)
        char_px, _ = _split_by_grid(u8, char_px, cell, offset)
        # la franja de 1 celda que rodea al personaje es el borde de su silueta, no interfaz; lo que queda se limpia de motas
        near = ndi.binary_dilation(char_px, iterations=max(1, cell))
        ui_px = fg & ~near
        ul, un = ndi.label(ui_px)
        if un:
            sz = ndi.sum(ui_px, ul, range(1, un + 1))
            ui_px = np.isin(ul, 1 + np.nonzero(sz >= 12)[0])
        notes.append("separé la interfaz por no estar alineada con la cuadrícula del personaje")
        ys, xs = np.nonzero(char_px)
        bbox = (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1)
    # --- escenario: toda la imagen, con el primer plano rellenado por el fondo más cercano (lo que hay detrás)
    scen = u8.copy()
    if bg.any() and fg.any():
        _, (iy, ix) = ndi.distance_transform_edt(~bg, return_indices=True)
        scen[fg] = u8[iy[fg], ix[fg]]
    pal_s, qs = quantize(scen, k_min=4, k_max=32, de_mean=1.2, de_p98=3.5)
    s_idx = nearest_idx(scen, pal_s)
    # --- personaje: retícula propia
    cell_rgb, frac, gx0, gy0 = sample_cells(u8, cell, offset, char_px)
    in_char = frac >= 0.5
    pal_c, qc = quantize(cell_rgb[in_char], k_min=6, k_max=64, de_mean=1.6, de_p98=5.0)
    c_idx = np.where(in_char, nearest_idx(cell_rgb, pal_c), -1).astype(np.int16)
    # --- interfaz: 1:1
    layers = []
    pal_all = []

    def add_palette(p):
        base = len(pal_all)
        pal_all.extend(_hex(c) for c in p)
        return base

    b_s = add_palette(pal_s)
    layers.append(LayerSeen("escenario", 0, 1, (0, 0), 0, 0, (s_idx + b_s).astype(np.int16)))
    b_c = add_palette(pal_c)
    cleaned_c, n_ch = clean_index(c_idx, pal_c, in_char)
    layers.append(LayerSeen("personaje", 1, cell, offset, gx0, gy0, np.where(cleaned_c >= 0, cleaned_c + b_c, -1).astype(np.int16)))
    cleaning = {"personaje": {"cells": int(in_char.sum()), "changed": int(n_ch), "pct": round(100.0 * n_ch / max(1, int(in_char.sum())), 2), "palette": qc},
                "escenario": {"palette": qs}}
    if ui_px.sum() >= 12:
        pal_u, qu = quantize(u8[ui_px], k_min=3, k_max=24, de_mean=1.6, de_p98=5.0)
        ui_idx = np.where(ui_px, nearest_idx(u8, pal_u), -1).astype(np.int16)
        b_u = add_palette(pal_u)
        cleaned_u, n_u = clean_index(ui_idx, pal_u, ui_px)
        layers.append(LayerSeen("interfaz", 2, 1, (0, 0), 0, 0, np.where(cleaned_u >= 0, cleaned_u + b_u, -1).astype(np.int16)))
        cleaning["interfaz"] = {"cells": int(ui_px.sum()), "changed": int(n_u), "pct": round(100.0 * n_u / max(1, int(ui_px.sum())), 2), "palette": qu}
    # --- partes (esqueleto + cápsulas, sobre la silueta ya medida)
    parts, names = None, []
    try:
        from .. import parsing, rig
        rgbf = u8.astype(np.float32) / 255.0
        det_j = rig.detect(rgbf, char_px.astype(np.float32))
        joints = det_j["joints"]
        pm, names = parsing.parts_map(char_px.astype(np.float32), joints)
        # a la retícula del personaje: la parte de la celda es la del píxel central de la celda
        gh, gw = in_char.shape
        parts = np.full((gh, gw), -1, np.int8)
        for j in range(gh):
            yc = int(np.clip(offset[1] + (gy0 + j) * cell + cell // 2, 0, H - 1))
            for i in range(gw):
                xc = int(np.clip(offset[0] + (gx0 + i) * cell + cell // 2, 0, W - 1))
                if in_char[j, i]:
                    p = pm[yc, xc]
                    if p < 0:                                  # el centro cayó fuera de la silueta de píxel: la parte más común de la celda
                        ya, yb = max(0, offset[1] + (gy0 + j) * cell), min(H, offset[1] + (gy0 + j + 1) * cell)
                        xa, xb = max(0, offset[0] + (gx0 + i) * cell), min(W, offset[0] + (gx0 + i + 1) * cell)
                        vals = pm[ya:yb, xa:xb]
                        vals = vals[vals >= 0]
                        p = np.bincount(vals).argmax() if vals.size else 0
                    parts[j, i] = p
    except Exception as e:   # noqa: BLE001 — sin partes la réplica sigue con una sola («personaje») y lo dice
        notes.append(f"no pude medir las partes del cuerpo ({type(e).__name__}): una sola parte")
        parts, names = None, []
    bgc = np.median(u8[bg], axis=0) if bg.any() else np.array([0, 0, 0])
    return Seen((W, H), pal_all, layers, char_px, bbox, parts, list(names), _hex(bgc), grid, notes, cleaning)
