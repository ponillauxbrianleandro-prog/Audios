"""Separar en piezas el personaje que el alumno dibujó (nunca la referencia): SAM con una rejilla de puntos, lo que quede sin cubrir se
agrupa por color, y cada pieza recibe un nombre (de los ojos o por dónde está respecto de los puntos del cuerpo)."""
from __future__ import annotations

import numpy as np
from scipy import ndimage as ndi

from ...ojos import recorte, sesion
from ...vision import color as C

CRUZ = ndi.generate_binary_structure(2, 1)


def _iou(a, b) -> float:
    return float((a & b).sum()) / max(float((a | b).sum()), 1.0)


def segmentar(img: np.ndarray, figura: np.ndarray, *, paso: int | None = None, usar_sam: bool = True) -> np.ndarray:
    """-> mapa int (H,W): −1 fuera de la figura; 0..n−1 cada pieza (todas las piezas quedan cubiertas)."""
    h, w = figura.shape
    total = int(figura.sum())
    if not total:
        return np.full((h, w), -1, np.int32)
    ys, xs = np.nonzero(figura)
    alto = ys.max() - ys.min() + 1
    paso = paso or max(5, int(round(alto / 28)))
    cands = []
    if usar_sam and sesion.disponible("recorte"):
        nucleo = ndi.binary_erosion(figura, structure=CRUZ, iterations=1)
        pts = [(x, y) for y in range(ys.min() + paso // 2, ys.max() + 1, paso) for x in range(xs.min() + paso // 2, xs.max() + 1, paso) if nucleo[y, x]]
        k = 1024.0 / max(h, w) if max(h, w) < 1024 else 1.0
        grande = img
        if k > 1:
            grande, k = sesion.agrandar_para_ver(img, 1024)
        for m, s in recorte.candidatas(grande, [(x * k, y * k) for x, y in pts]):
            if s < 0.72:
                continue
            if k > 1:
                m = sesion.redimensionar(m.astype(np.uint8) * 255, w, h) > 127
            dentro = m & figura
            a = int(dentro.sum())
            if a < max(6, total * 0.0012) or a > total * 0.45 or a < 0.82 * m.sum():
                continue
            cands.append((s, dentro))
    cands.sort(key=lambda c: -c[0])
    elegidas = []
    for s, m in cands:
        if all(_iou(m, o) < 0.6 for o in elegidas):
            elegidas.append(m)
    lab = np.full((h, w), -1, np.int32)
    for i, m in enumerate(sorted(elegidas, key=lambda m: -int(m.sum()))):
        lab[m] = i
    lab = _completar_por_color(img, figura, lab)
    return _renumerar(lab, figura, total)


def _completar_por_color(img, figura, lab) -> np.ndarray:
    """Lo que ninguna pieza cubrió: manchas de color parecido (k-medias en OKLab) si son grandes; si no, la pieza vecina."""
    libre = figura & (lab < 0)
    if not libre.any():
        return lab
    ok = C.rgb_to_oklab(img.astype(np.float32) / 255.0)
    total = int(figura.sum())
    pts = ok[libre] * np.array([1.0, 2.2, 2.2], np.float32)
    k = min(6, max(1, len(pts) // 200))
    centros = pts[np.linspace(0, len(pts) - 1, k).astype(int)]
    for _ in range(12):
        d = ((pts[:, None] - centros[None]) ** 2).sum(-1)
        q = d.argmin(1)
        centros = np.stack([pts[q == j].mean(0) if (q == j).any() else centros[j] for j in range(k)])
    grupos = np.full(figura.shape, -1, np.int32)
    grupos[libre] = q
    siguiente = int(lab.max()) + 1
    for j in range(k):
        comp, n = ndi.label(grupos == j, structure=CRUZ)
        for c, sl in enumerate(ndi.find_objects(comp), 1):
            m = comp[sl] == c
            if m.sum() >= max(40, total * 0.006):
                sub = lab[sl]
                sub[m] = siguiente
                siguiente += 1
    libre = figura & (lab < 0)
    if libre.any() and (lab >= 0).any():
        _, (iy, ix) = ndi.distance_transform_edt(lab < 0, return_indices=True)
        lab[libre] = lab[iy[libre], ix[libre]]
    elif libre.any():
        lab[libre] = 0
    return lab


def _renumerar(lab, figura, total) -> np.ndarray:
    """Migas (<0,08 % de la figura) a la pieza vecina; numeración compacta."""
    lab = np.where(figura, lab, -1)
    for i in np.unique(lab[lab >= 0]):
        if (lab == i).sum() < max(6, total * 0.0008):
            lab[lab == i] = -2
    sueltos = lab == -2
    if sueltos.any():
        _, (iy, ix) = ndi.distance_transform_edt(lab < 0, return_indices=True)
        lab[sueltos] = lab[iy[sueltos], ix[sueltos]]
    out = np.full_like(lab, -1)
    for j, i in enumerate(np.unique(lab[lab >= 0])):
        out[lab == i] = j
    return out


# ---------------------------------------------------------------------------------------------- nombre y clase de cada pieza
CLASES_OJOS = {"face": "cara", "hair": "pelo", "hat": "sombrero", "helmet": "casco", "hood": "capucha", "eyes": "ojos", "mouth": "boca",
               "hand": "mano", "glove": "guante", "shoes": "calzado", "boots": "calzado", "jacket": "torso", "shirt": "torso", "dress": "vestido",
               "skirt": "vestido", "trousers": "pierna", "pants": "pierna", "belt": "cinturon", "bag": "bolso", "cape": "capa", "scarf": "bufanda",
               "weapon": "objeto", "sword": "objeto", "spear": "objeto", "gun": "objeto", "staff": "objeto", "shield": "objeto"}
ES_CLASE = {"cara": "cara", "pelo": "pelo", "sombrero": "sombrero", "casco": "casco", "capucha": "capucha", "ojos": "ojos", "boca": "boca",
            "mano": "mano", "guante": "guante", "calzado": "calzado", "torso": "abrigo o camisa", "vestido": "vestido", "pierna": "pantalón",
            "cinturon": "cinturón", "bolso": "bolso", "capa": "capa", "bufanda": "pañuelo o bufanda", "objeto": "objeto", "piel": "piel",
            "pieza": "pieza", "accesorio": "accesorio", "cuello": "cuello", "brazo": "brazo"}


def _piel(rgb_medio) -> bool:
    ok = C.rgb_to_oklab(np.asarray(rgb_medio, np.float32) / 255.0)
    L, a, b = [float(v) for v in ok]
    return 0.45 < L < 0.93 and 0.01 < a < 0.11 and 0.02 < b < 0.12


def _puntos_de(puntos: dict, *nombres):
    return [puntos[n][:2] for n in nombres if n in puntos and puntos[n][2] >= 0.3]


def nombrar(img: np.ndarray, mapa: np.ndarray, puntos: dict, vistas: list | None = None) -> list:
    """Por cada pieza del mapa: {"id", "nombre", "es", "clase", "bbox", "area", "color", "cuerpo" (zona del cuerpo donde está)}."""
    fig = mapa >= 0
    total = int(fig.sum()) or 1
    cara = [p for n, p in puntos.items() if n.startswith("cara_") and p[2] >= 0.3]
    ojos = _puntos_de(puntos, "ojo_i", "ojo_d")
    hombros = _puntos_de(puntos, "hombro_i", "hombro_d")
    caderas = _puntos_de(puntos, "cadera_i", "cadera_d")
    y_hombro = float(np.mean([p[1] for p in hombros])) if hombros else None
    y_cadera = float(np.mean([p[1] for p in caderas])) if caderas else None
    manos = _puntos_de(puntos, "muneca_i", "muneca_d") + [p[:2] for n, p in puntos.items() if n.startswith("mano_") and n.endswith("_9") and p[2] >= 0.3]
    pies = _puntos_de(puntos, "tobillo_i", "tobillo_d", "talon_i", "talon_d", "dedo_gordo_i", "dedo_gordo_d")
    centro_cara = np.mean([p[:2] for p in cara], 0) if cara else (np.mean(ojos, 0) if ojos else None)
    radio_cara = (max(p[0] for p in cara) - min(p[0] for p in cara)) / 2 if cara else None
    out = []
    for i in range(int(mapa.max()) + 1):
        m = mapa == i
        if not m.any():
            continue
        ys, xs = np.nonzero(m)
        area = int(m.sum())
        medio = np.median(img[m], axis=0)
        cx, cy = xs.mean(), ys.mean()
        clase, nombre = None, None
        if vistas:
            mejor = 0.0
            for en, es, vm in vistas:
                cubre = float((m & vm).sum()) / area
                if cubre >= 0.55 and cubre - 0.000001 * vm.sum() / total > mejor and en in CLASES_OJOS:
                    mejor, clase, nombre = cubre - 0.000001 * vm.sum() / total, CLASES_OJOS[en], en
        if centro_cara is not None and radio_cara:
            d = float(np.hypot(cx - centro_cara[0], cy - centro_cara[1]))
            if _piel(medio) and d < radio_cara * 0.9:
                clase = "cara"
            elif clase in (None, "cara", "torso") and cy < centro_cara[1] - radio_cara * 0.6 and d < radio_cara * 3.0:
                clase = "sombrero" if cy < centro_cara[1] - radio_cara * 1.3 else "pelo"
            elif clase is None and d < radio_cara * 2.0 and cy < (y_hombro or centro_cara[1] + radio_cara) - 1:
                clase = "piel" if _piel(medio) else "pelo"
        if clase in (None, "pieza"):
            if manos and _piel(medio) and min(np.hypot(cx - x, cy - y) for x, y in manos) < max(8.0, np.sqrt(area) * 2):
                clase = "mano"
            elif pies and min(np.hypot(cx - x, cy - y) for x, y in pies) < max(10.0, np.sqrt(area) * 1.5):
                clase = "calzado"
            elif y_cadera is not None and cy > y_cadera:
                clase = "pierna"
            elif y_hombro is not None and cy >= y_hombro:
                clase = "torso"
            elif _piel(medio):
                clase = "piel"
            else:
                clase = "pieza"
        if clase in ("torso", "pierna", "pieza") and area < 0.012 * total:
            clase = "accesorio"
        out.append({"id": i, "nombre": nombre or clase, "es": ES_CLASE.get(clase, clase), "clase": clase,
                    "bbox": [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1], "area": area, "color": [int(v) for v in medio]})
    return out
