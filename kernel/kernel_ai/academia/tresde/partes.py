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


def refinar(img: np.ndarray, mapa: np.ndarray, puntos: dict) -> tuple:
    """Con la piel de su propia cara como referencia: separa el cuello (desde el mentón) y el pelo fundido con la cara, y reconoce manos y pelo
    aunque el detector los haya llamado de otra forma. -> (mapa, {id de pieza: clase forzada})."""
    mapa = mapa.copy()
    forzadas: dict = {}
    cara = np.array([puntos[f"cara_{k}"][:2] for k in range(68) if f"cara_{k}" in puntos and puntos[f"cara_{k}"][2] >= 0.3], float)
    if len(cara) < 20:
        return mapa, forzadas
    h, w = mapa.shape
    cx, cy = cara.mean(0)
    r = float(cara[:, 0].max() - cara[:, 0].min()) / 2
    menton = float(cara[:, 1].max())
    yy, xx = np.mgrid[0:h, 0:w]
    casco = _casco_convexo(cara, (h, w))
    muestras = []
    for k_, j_ in ((30, None), (30, 2), (30, 14), (29, None)):
        if f"cara_{k_}" in puntos and puntos[f"cara_{k_}"][2] >= 0.3:
            q = np.array(puntos[f"cara_{k_}"][:2], float)
            if j_ is not None and f"cara_{j_}" in puntos:
                q = (q + np.array(puntos[f"cara_{j_}"][:2], float)) / 2
            muestras.append(img[((xx - q[0]) ** 2 + (yy - q[1]) ** 2 <= max(2.0, 0.12 * r) ** 2)])
    muestras = np.concatenate(muestras) if muestras else img[casco]
    ref = np.median(C.rgb_to_oklab(muestras.astype(np.float32) / 255.0), 0)
    suave = ndi.median_filter(img, (3, 3, 1))
    piel = (np.linalg.norm(C.rgb_to_oklab(suave.astype(np.float32) / 255.0) - ref, axis=-1) < 0.095) & (mapa >= 0)

    def nueva(mascara, clase):
        k = int(mapa.max()) + 1
        mapa[mascara] = k
        if clase:
            forzadas[k] = clase

    # cuello: piel que sale del mentón hacia abajo (lo que la tape, como un pañuelo, la corta ahí)
    hombros = _puntos_de(puntos, "hombro_i", "hombro_d")
    y_hombro = float(np.mean([p[1] for p in hombros])) if hombros else menton + 1.4 * r
    nariz = _puntos_de(puntos, "cara_30")
    de_cara = np.zeros_like(piel)
    if nariz:
        nx, ny = int(round(nariz[0][0])), int(round(nariz[0][1]))
        if 0 <= nx < w and 0 <= ny < h and mapa[ny, nx] >= 0:
            de_cara = mapa == mapa[ny, nx]                           # la pieza de la cara no se toca; lo demás bajo el mentón, sí
    caja = (np.abs(xx - cx) < 0.8 * r) & (yy >= menton - 8) & (yy <= y_hombro + 0.3 * r) & ~de_cara
    d_ = C.rgb_to_oklab(suave.astype(np.float32) / 255.0) - ref                    # con sombra del mentón: mismo tono, otra luz
    piel_cuello = (np.linalg.norm(d_[..., 1:], axis=-1) < 0.03) & (np.abs(d_[..., 0]) < 0.17) & (mapa >= 0)
    lab_, n = ndi.label((piel | piel_cuello) & caja)
    junto = ndi.binary_dilation(casco, iterations=4)
    cuello = np.zeros_like(piel)
    for k in range(1, n + 1):
        m = lab_ == k
        if (m & junto).any():
            cuello |= m
    if cuello.sum() >= 15:
        nueva(cuello, "cuello")
    # pelo fundido con la cara: lo que no es piel y queda fuera de los rasgos, en la pieza de la cara
    if nariz:
        nx, ny = int(round(nariz[0][0])), int(round(nariz[0][1]))
        if 0 <= nx < w and 0 <= ny < h and mapa[ny, nx] >= 0:
            fuera = (mapa == mapa[ny, nx]) & ~ndi.binary_dilation(casco, iterations=2) & ~piel
            fuera = ndi.binary_opening(fuera, structure=np.ones((2, 2), bool))
            if fuera.sum() >= max(40, 0.04 * casco.sum()):
                nueva(fuera, "pelo" if np.nonzero(fuera)[0].mean() > cy - 1.3 * r else None)
    # manos y pelo por piel y posición
    manos = _puntos_de(puntos, "muneca_i", "muneca_d", "mano_i_9", "mano_d_9")
    cerca_cara = ndi.binary_dilation(casco, iterations=4)
    for i in range(int(mapa.max()) + 1):
        if i in forzadas:
            continue
        m = mapa == i
        area = int(m.sum())
        if not area:
            continue
        ys, xs = np.nonzero(m)
        es_piel = float(piel[m].mean())
        if manos and es_piel >= 0.7 and min(np.hypot(xs.mean() - x, ys.mean() - y) for x, y in manos) < max(12.0, np.sqrt(area) * 1.5):
            forzadas[i] = "mano"
        elif es_piel < 0.3 and ys.max() <= menton + 2 and (m & cerca_cara).any() and ys.mean() > cy - 1.3 * r \
                and np.hypot(xs.mean() - cx, ys.mean() - cy) < 2.5 * r and area > 0.08 * casco.sum():
            forzadas[i] = "pelo"
    # una mano que se llevó un borde de la manga: lo que no es piel y tiene el color de la pieza de al lado vuelve a ella
    lab_img = C.rgb_to_oklab(suave.astype(np.float32) / 255.0)
    for i in range(int(mapa.max()) + 1):
        m = mapa == i
        if not manos or not m.any() or piel[m].mean() < 0.5:
            continue
        ys, xs = np.nonzero(m)
        if min(np.hypot(xs.mean() - x, ys.mean() - y) for x, y in manos) >= max(14.0, 1.8 * np.sqrt(m.sum())):
            continue
        resto = m & ~piel
        for j in np.unique(mapa[ndi.binary_dilation(m, iterations=2) & (mapa >= 0) & ~m]):
            mj = mapa == j
            if not resto.any() or piel[mj].mean() > 0.3:
                continue
            pasa = resto & ndi.binary_dilation(mj, iterations=4) & (np.linalg.norm(lab_img - np.median(lab_img[mj], 0), axis=-1) < 0.09)
            mapa[pasa] = j
            resto &= ~pasa
    return _borde_a_la_vecina(img, _sin_astillas(img, mapa, forzadas)), forzadas


def _sin_astillas(img: np.ndarray, mapa: np.ndarray, forzadas: dict) -> np.ndarray:
    """Restos de borde de 1–3 px de ancho repartidos como «pieza» no son una cosa: cada píxel va a la pieza pegada de color más parecido."""
    lab = C.rgb_to_oklab(img.astype(np.float32) / 255.0)
    mapa = mapa.copy()
    h, w = mapa.shape
    for i in [int(v) for v in np.unique(mapa[mapa >= 0])]:
        m = mapa == i
        area = int(m.sum())
        if i in forzadas or not area or area >= 160 or ndi.distance_transform_edt(np.pad(m, 1)).max() >= 2.0:
            continue
        for y, x in zip(*np.nonzero(m)):
            cerca = [(float(np.linalg.norm(lab[y, x] - lab[v, u])), int(mapa[v, u])) for v in range(max(0, y - 2), min(h, y + 3))
                     for u in range(max(0, x - 2), min(w, x + 3)) if mapa[v, u] >= 0 and mapa[v, u] != i]
            if cerca:
                mapa[y, x] = min(cerca)[1]
    return mapa


def _borde_a_la_vecina(img: np.ndarray, mapa: np.ndarray) -> np.ndarray:
    """Un píxel del borde que no se parece al interior de su pieza y sí a un píxel pegado de otra pieza es de esa otra (mal repartido)."""
    lab = C.rgb_to_oklab(img.astype(np.float32) / 255.0)
    h, w = mapa.shape
    pasan = np.full((h, w), -1)
    for i in np.unique(mapa[mapa >= 0]):
        m = mapa == i
        nucleo = ndi.binary_erosion(m, structure=np.ones((3, 3), bool))
        if not nucleo.any():
            continue
        _, (iy, ix) = ndi.distance_transform_edt(~nucleo, return_indices=True)
        for y, x in zip(*np.nonzero(m & ~nucleo & (np.linalg.norm(lab - lab[iy, ix], axis=-1) > 0.12))):
            cerca = [(float(np.linalg.norm(lab[y, x] - lab[v, u])), int(mapa[v, u])) for v in range(max(0, y - 1), min(h, y + 2))
                     for u in range(max(0, x - 1), min(w, x + 2)) if mapa[v, u] >= 0 and mapa[v, u] != i]
            if cerca and min(cerca)[0] < 0.05:
                pasan[y, x] = min(cerca)[1]
    return np.where(pasan >= 0, pasan, mapa)


def _casco_convexo(pts: np.ndarray, forma: tuple) -> np.ndarray:
    from scipy.spatial import ConvexHull, Delaunay
    h, w = forma
    tri = Delaunay(pts[ConvexHull(pts).vertices])
    yy, xx = np.mgrid[0:h, 0:w]
    return (tri.find_simplex(np.stack([xx.ravel(), yy.ravel()], 1)) >= 0).reshape(h, w)


def nombrar(img: np.ndarray, mapa: np.ndarray, puntos: dict, vistas: list | None = None, forzadas: dict | None = None) -> list:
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
    menton = max(p[1] for p in cara) if cara else None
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
                if _piel(medio):
                    clase = "piel"
                else:                                        # lo que nace bajo el mentón no es pelo: es algo puesto en el cuello
                    clase = "pelo" if menton is None or ys.min() < menton - 0.2 * radio_cara else "bufanda"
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
        if centro_cara is not None and radio_cara:                  # sentido común por posición, diga lo que diga el detector
            if clase in ("capa", "torso", "vestido", "pierna", "calzado", "cinturon", "bolso", "bufanda", "guante") and ys.max() < centro_cara[1]:
                clase, nombre = "sombrero", None
            elif clase in ("sombrero", "casco") and y_hombro is not None and ys.min() > y_hombro:
                clase, nombre = ("torso" if y_cadera is None or cy < y_cadera else "pierna"), None
        if forzadas and i in forzadas:
            clase, nombre = forzadas[i], None
        if clase in ("torso", "pierna", "pieza") and area < 0.012 * total:
            clase = "accesorio"
        out.append({"id": i, "nombre": nombre or clase, "es": ES_CLASE.get(clase, clase), "clase": clase,
                    "bbox": [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1], "area": area, "color": [int(v) for v in medio]})
    _colas(img, mapa, out)
    return out


def _colas(img: np.ndarray, mapa: np.ndarray, piezas: list) -> None:
    """La punta que cuelga de un pañuelo (pegada a él y de su mismo color) es del pañuelo, no del abrigo."""
    tono = lambda c: C.rgb_to_oklab(np.asarray(c, np.float32) / 255.0)
    cambio = True
    while cambio:
        cambio = False
        for p in [p for p in piezas if p["clase"] in ("torso", "accesorio", "pieza")]:
            cerca = ndi.binary_dilation(mapa == p["id"], iterations=2)
            for b in [b for b in piezas if b["clase"] == "bufanda"]:
                if (cerca & (mapa == b["id"])).any() and float(np.linalg.norm(tono(p["color"]) - tono(b["color"]))) < 0.08:
                    p["clase"], p["es"], p["nombre"] = "bufanda", ES_CLASE["bufanda"], b["nombre"]
                    cambio = True
                    break
