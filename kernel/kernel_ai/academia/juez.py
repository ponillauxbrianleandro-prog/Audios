"""El juez: define el «arte limpio», mide cada aspecto por separado y decide si está TODO en verde. Vive del lado del visor (el alumno no lo ve).

Nunca devuelve dónde están los errores (el alumno tiene que encontrarlos): solo cifras globales y qué compuertas fallaron."""
from __future__ import annotations

import numpy as np
from scipy import ndimage as ndi

from ..core.errors import UserError
from ..vision import color

PUERTAS_PIXEL = ("pixeles",)
PUERTAS = ("silueta", "puntos", "proporciones", "color_region", "luz_region", "ssim", "lpips", "luz_direccion", "fondo")
UMBRAL = {"silueta_iou": 0.99, "contorno_px": 2.0, "puntos_px": 2.0, "proporciones": 0.01, "de2000_region": 2.0, "dL_region": 3.0, "ssim": 0.95,
          "lpips": 0.05, "luz_deg": 10.0, "fondo_f1": 0.97}
# (tamaño de lectura, recorte, corrimiento x, y, apariencia): iguales para la referencia y para lo dibujado
LECTURAS = ((768, 1.0, 0.0, 0.0, ""), (1024, 1.0, 0.0, 0.0, "clara"), (768, 1.07, 0.7, 0.5, "oscura"), (1024, 0.95, -0.6, 0.4, "suave"),
            (896, 1.12, 0.4, -0.7, "nitida"), (768, 0.97, -0.4, -0.5, "gris"), (1024, 1.04, 0.2, 0.8, ""), (768, 1.02, -0.8, 0.2, "clara"),
            (1024, 0.93, 0.5, 0.3, "oscura"), (896, 1.0, -0.2, -0.3, "suave"), (768, 1.05, 0.0, 0.6, "nitida"), (1024, 1.1, -0.5, -0.6, "gris"))
CONFIANZA_PUNTO = 0.5                   # solo se miden los puntos del cuerpo que la red ve con seguridad en las dos imágenes
PRECISION_PX = 1.5                      # una diferencia de largo menor que esto está por debajo de lo que la red puede medir
JPEG_COLORES = 1024                                             # un pixel art sin pérdida no tiene tantos colores: es ruido de compresión
DE_FUERTE, DE_RUIDO, DE_ANILLO = 1.0, 5.0, 6.0                  # ΔE (OKLab×100) para juntar un color frecuente, uno raro, y un punto suelto
FRECUENTE = 0.0005                                              # un color que ocupa esto de la imagen es del dibujo, no ruido


# ------------------------------------------------------------------------------------------------------------------ color CIE (D65) y CIEDE2000
def lab(rgb_u8: np.ndarray) -> np.ndarray:
    lin = color.srgb_to_linear(rgb_u8.astype(np.float32) / 255.0).astype(np.float64)
    M = np.array([[0.4124564, 0.3575761, 0.1804375], [0.2126729, 0.7151522, 0.0721750], [0.0193339, 0.1191920, 0.9503041]])
    xyz = lin @ M.T / np.array([0.95047, 1.0, 1.08883])
    d = 6.0 / 29.0
    f = np.where(xyz > d ** 3, np.cbrt(xyz), xyz / (3 * d * d) + 4.0 / 29.0)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def de2000(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    L1, a1, b1 = a[..., 0], a[..., 1], a[..., 2]
    L2, a2, b2 = b[..., 0], b[..., 1], b[..., 2]
    C1, C2 = np.hypot(a1, b1), np.hypot(a2, b2)
    Cm = (C1 + C2) / 2
    G = 0.5 * (1 - np.sqrt(Cm ** 7 / (Cm ** 7 + 25.0 ** 7 + 1e-30)))
    a1p, a2p = (1 + G) * a1, (1 + G) * a2
    C1p, C2p = np.hypot(a1p, b1), np.hypot(a2p, b2)
    h1p = np.degrees(np.arctan2(b1, a1p)) % 360
    h2p = np.degrees(np.arctan2(b2, a2p)) % 360
    dLp, dCp = L2 - L1, C2p - C1p
    dhp = h2p - h1p
    dhp = np.where(dhp > 180, dhp - 360, dhp)
    dhp = np.where(dhp < -180, dhp + 360, dhp)
    dhp = np.where(C1p * C2p == 0, 0, dhp)
    dHp = 2 * np.sqrt(C1p * C2p) * np.sin(np.radians(dhp) / 2)
    Lm, Cmp = (L1 + L2) / 2, (C1p + C2p) / 2
    hsum = h1p + h2p
    hm = np.where(np.abs(h1p - h2p) <= 180, hsum / 2, np.where(hsum < 360, (hsum + 360) / 2, (hsum - 360) / 2))
    hm = np.where(C1p * C2p == 0, hsum, hm)
    T = 1 - 0.17 * np.cos(np.radians(hm - 30)) + 0.24 * np.cos(np.radians(2 * hm)) + 0.32 * np.cos(np.radians(3 * hm + 6)) - 0.20 * np.cos(np.radians(4 * hm - 63))
    dth = 30 * np.exp(-(((hm - 275) / 25) ** 2))
    RC = 2 * np.sqrt(Cmp ** 7 / (Cmp ** 7 + 25.0 ** 7 + 1e-30))
    SL = 1 + 0.015 * (Lm - 50) ** 2 / np.sqrt(20 + (Lm - 50) ** 2)
    SC, SH = 1 + 0.045 * Cmp, 1 + 0.015 * Cmp * T
    RT = -np.sin(np.radians(2 * dth)) * RC
    return np.sqrt((dLp / SL) ** 2 + (dCp / SC) ** 2 + (dHp / SH) ** 2 + RT * (dCp / SC) * (dHp / SH))


# ------------------------------------------------------------------------------------------------------------------ arte limpio
def n_colores(rgb: np.ndarray) -> int:
    v = rgb.reshape(-1, 3).astype(np.int32)
    return int(len(np.unique(v[:, 0] << 16 | v[:, 1] << 8 | v[:, 2])))


def modo_de(rgb: np.ndarray) -> str:
    """"pixel" (pixel art: se exige cada píxel igual) o "pintado" (compuertas perceptuales y geométricas)."""
    from ..vision import pixelgrid
    n = n_colores(rgb)
    if n <= 256:
        return "pixel"
    info = pixelgrid.detect(rgb.astype(np.float32) / 255.0)
    return "pixel" if info.get("is_pixel_art") else "pintado"


def _paleta_limpia(rgb: np.ndarray):
    """Junta los colores del ruido de compresión en los del dibujo: los frecuentes se conservan (salvo casi iguales), los raros van al parecido.
    Cada grupo toma su color más frecuente."""
    v = rgb.reshape(-1, 3)
    key = (v[:, 0].astype(np.int32) << 16) | (v[:, 1].astype(np.int32) << 8) | v[:, 2]
    uni, inv, cnt = np.unique(key, return_inverse=True, return_counts=True)
    cols = np.stack([(uni >> 16) & 255, (uni >> 8) & 255, uni & 255], 1).astype(np.uint8)
    ok = (color.rgb_to_oklab(cols.astype(np.float32) / 255.0) * 100.0).astype(np.float32)
    frecuente = max(8, FRECUENTE * len(v))
    C = np.zeros((min(len(uni), 4096), 3), np.float32)
    pal: list = []
    de = np.zeros(len(uni), np.int32)
    for i in np.argsort(-cnt, kind="stable"):
        if pal:
            d = np.linalg.norm(C[:len(pal)] - ok[i], axis=1)
            k = int(np.argmin(d))
            if d[k] < (DE_FUERTE if cnt[i] >= frecuente else DE_RUIDO) or len(pal) >= len(C):
                de[i] = k
                continue
        de[i] = len(pal)
        C[len(pal)] = ok[i]
        pal.append(cols[i])
    return np.stack(pal), de[inv].reshape(rgb.shape[:2])


def limpiar_arte(rgb: np.ndarray) -> tuple:
    """-> (arte limpio uint8, informe). Si el archivo no tiene ruido (pocos colores o no es pixel art) es el mismo archivo."""
    n = n_colores(rgb)
    modo = modo_de(rgb)
    if modo != "pixel" or n <= JPEG_COLORES:
        return rgb.copy(), {"modo": modo, "limpiado": False, "colores": n}
    from ..vision import pixelgrid
    info = pixelgrid.detect(rgb.astype(np.float32) / 255.0)
    base = rgb.copy()
    celda = int(info.get("cell_size") or 1)
    if celda > 1:                                               # píxeles agrandados: cada celda pareja toma su mediana (lo que no es parejo, p. ej. interfaz, queda)
        ox, oy = info.get("offset", [0, 0])
        h, w = base.shape[:2]
        for y in range(oy - celda, h, celda):
            for x in range(ox - celda, w, celda):
                y0, y1, x0, x1 = max(0, y), min(h, y + celda), max(0, x), min(w, x + celda)
                if y1 - y0 < 2 or x1 - x0 < 2:
                    continue
                bloque = rgb[y0:y1, x0:x1].reshape(-1, 3).astype(np.int32)
                med = np.median(bloque, 0)
                if np.percentile(np.abs(bloque - med).sum(1), 90) < 36:
                    base[y0:y1, x0:x1] = med.astype(np.uint8)
    pal, idx = _paleta_limpia(base)
    out = pal[idx]
    # anillos del JPEG: un píxel distinto de sus ocho vecinos pero parecido a alguno vuelve a ese vecino
    lab_ = color.rgb_to_oklab(out.astype(np.float32) / 255.0) * 100.0
    h, w = idx.shape
    pad = np.pad(idx, 1, mode="edge")
    solo = np.ones((h, w), bool)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            if dx or dy:
                solo &= pad[1 + dy:1 + dy + h, 1 + dx:1 + dx + w] != idx
    ys, xs = np.nonzero(solo)
    padl = np.pad(lab_, ((1, 1), (1, 1), (0, 0)), mode="edge")
    for y, x in zip(ys, xs):
        vecinos = padl[y:y + 3, x:x + 3].reshape(-1, 3)
        d = np.linalg.norm(vecinos - lab_[y, x], axis=1)
        d[4] = 1e9
        k = int(np.argmin(d))
        if d[k] < DE_ANILLO:
            out[y, x] = pal[pad[y:y + 3, x:x + 3].reshape(-1)[k]]
    return out, {"modo": modo, "limpiado": True, "colores": n, "colores_limpios": int(len(np.unique(out.reshape(-1, 3), axis=0))), "celda": celda}


# ------------------------------------------------------------------------------------------------------------------ medidas y compuertas
def _regiones(h: int, w: int, lado: int = 32):
    for y in range(0, h, lado):
        for x in range(0, w, lado):
            yield slice(y, min(h, y + lado)), slice(x, min(w, x + lado))


def _ssim(a, b):
    from ..evaluation.metrics import ssim
    return ssim(a.astype(np.float32) / 255.0, b.astype(np.float32) / 255.0)


def _contorno_px(ma, mb) -> float:
    """Distancia máxima (percentil 99) entre los contornos de dos siluetas."""
    ea, eb = ma & ~ndi.binary_erosion(ma), mb & ~ndi.binary_erosion(mb)
    if not ea.any() or not eb.any():
        return 0.0 if ea.any() == eb.any() else float("inf")
    da, db = ndi.distance_transform_edt(~ea), ndi.distance_transform_edt(~eb)
    return float(max(np.percentile(db[ea], 99), np.percentile(da[eb], 99)))


def _largos(puntos: dict) -> dict:
    def p(n):
        return np.array(puntos[n][:2]) if n in puntos else None

    out = {}
    pares = {"hombros": ("hombro_i", "hombro_d"), "caderas": ("cadera_i", "cadera_d"), "torso": ("hombro_i", "cadera_i"), "pierna": ("cadera_i", "tobillo_i"),
             "brazo": ("hombro_i", "muneca_i"), "cabeza": ("nariz", "hombro_i"), "ojos": ("ojo_i", "ojo_d")}
    for k, (a, b) in pares.items():
        if p(a) is not None and p(b) is not None:
            out[k] = float(np.linalg.norm(p(a) - p(b)))
    return out


def _proporciones(puntos: dict) -> dict:
    """Los mismos largos en relación con torso + pierna."""
    out = _largos(puntos)
    alto = max(out.get("torso", 0) + out.get("pierna", 0), 1e-6)
    return {k: v / alto for k, v in out.items()}


def juzgar(limpio: np.ndarray, salida: np.ndarray, modo: str, *, archivo: np.ndarray | None = None, ojos: bool = True) -> dict:
    if limpio.shape != salida.shape:
        raise UserError("el dibujo no mide lo mismo que la referencia")
    h, w = limpio.shape[:2]
    iguales = (limpio == salida).all(-1)
    cifras = {"pixeles_total": int(h * w), "pixeles_distintos": int((~iguales).sum()), "pixeles_iguales_pct": round(100.0 * float(iguales.mean()), 4)}
    if archivo is not None:
        cifras["iguales_al_archivo_crudo_pct"] = round(100.0 * float((archivo == salida).all(-1).mean()), 4)
    puertas: dict = {}
    if iguales.all():                                           # idéntico: todas las demás medidas son perfectas por definición
        cifras.update({"de2000_region_max": 0.0, "dL_region_max": 0.0, "ssim": 1.0, "lpips": 0.0, "silueta_iou": 1.0, "contorno_px": 0.0, "puntos_px": 0.0,
                       "proporciones_dif": 0.0, "proporciones_fuera": 0, "luz_dif_deg": 0.0, "fondo_f1": 1.0})
        puertas = {k: True for k in (PUERTAS_PIXEL if modo == "pixel" else PUERTAS)}
        if modo == "pixel":
            puertas = {"pixeles": True}
        return {"modo": modo, "verde": True, "puertas": puertas, "cifras": cifras, "parecido_pct": 100.0}
    la, lb = lab(limpio), lab(salida)
    de = de2000(la, lb)
    cifras["de2000_media"] = round(float(de.mean()), 4)
    reg_de, reg_dl = [], []
    for sy, sx in _regiones(h, w):
        reg_de.append(float(de[sy, sx].mean()))
        reg_dl.append(float(abs(la[sy, sx, 0].mean() - lb[sy, sx, 0].mean())))
    cifras["de2000_region_max"] = round(max(reg_de), 4)
    cifras["dL_region_max"] = round(max(reg_dl), 4)
    cifras["ssim"] = round(_ssim(limpio, salida), 5)
    if modo == "pixel":
        puertas["pixeles"] = False
    else:
        cifras.update(_medidas_geometricas(limpio, salida, ojos=ojos))
        puertas["silueta"] = None if cifras.get("silueta_iou") is None else (cifras["silueta_iou"] >= UMBRAL["silueta_iou"] and cifras["contorno_px"] <= UMBRAL["contorno_px"])
        puertas["puntos"] = None if cifras.get("puntos_px") is None else cifras["puntos_px"] <= UMBRAL["puntos_px"]
        puertas["proporciones"] = None if cifras.get("proporciones_fuera") is None else cifras["proporciones_fuera"] == 0
        puertas["color_region"] = cifras["de2000_region_max"] <= UMBRAL["de2000_region"]
        puertas["luz_region"] = cifras["dL_region_max"] <= UMBRAL["dL_region"]
        puertas["ssim"] = cifras["ssim"] >= UMBRAL["ssim"]
        puertas["lpips"] = None if cifras.get("lpips") is None else cifras["lpips"] <= UMBRAL["lpips"]
        puertas["luz_direccion"] = None if cifras.get("luz_dif_deg") is None else cifras["luz_dif_deg"] <= UMBRAL["luz_deg"]
        puertas["fondo"] = cifras["fondo_f1"] >= UMBRAL["fondo_f1"]
    verde = all(v is True for v in puertas.values())
    return {"modo": modo, "verde": verde, "puertas": puertas, "cifras": cifras, "parecido_pct": parecido(cifras, modo)}


def _medidas_geometricas(a, b, *, ojos: bool) -> dict:
    out: dict = {}
    from ..evaluation.metrics import edge_f1
    out["fondo_f1"] = round(edge_f1(a.astype(np.float32) / 255.0, b.astype(np.float32) / 255.0, tol=2), 4)
    from ..vision import lighting
    masc = None
    if ojos:
        from ..ojos import sesion
        if sesion.disponible("silueta_foto") or sesion.disponible("silueta_dibujo"):
            from ..ojos import silueta
            ra = silueta.personaje(a)
            tipo = "foto" if ra["metodo"] == "silueta_foto" else "dibujo"
            ma = ra["mascara"]
            mb = silueta.personaje(b, tipo=tipo)["mascara"]
            mb = _solo_donde_cambia(a, b, ma, mb)
            u = (ma | mb).sum()
            out["silueta_iou"] = round(float((ma & mb).sum() / u) if u else 1.0, 5)
            out["contorno_px"] = round(_contorno_px(ma, mb), 3)
            masc = ma
        if sesion.disponible("pose"):
            from ..ojos import pose
            pa, pb = _puntos(a, masc), _puntos(b, masc)
            comunes = [n for n in pa if n in pb and not n.startswith(("cara", "mano")) and min(pa[n][2], pb[n][2]) >= CONFIANZA_PUNTO]
            if comunes:
                d = [float(np.hypot(pa[n][0] - pb[n][0], pa[n][1] - pb[n][1])) for n in comunes]
                out["puntos_px"] = round(float(max(d)), 3)
                out["puntos_medidos"] = len(comunes)
                qa, qb = _proporciones({n: pa[n] for n in comunes}), _proporciones({n: pb[n] for n in comunes})
                la_, lb2 = _largos({n: pa[n] for n in comunes}), _largos({n: pb[n] for n in comunes})
                difs = {k: abs(qa[k] - qb[k]) / max(qa[k], 1e-6) for k in qa if k in qb}
                out["proporciones_dif"] = round(float(max(difs.values())), 5) if difs else None
                fuera = [k for k, v in difs.items() if v > UMBRAL["proporciones"] and abs(la_[k] - lb2[k]) > PRECISION_PX]
                out["proporciones_fuera"] = len(fuera) if difs else None
        if sesion.disponible("percepcion"):
            try:
                from ..ojos import percepcion
                out["lpips"] = round(percepcion.lpips(a, b), 5)
            except UserError:
                out["lpips"] = None
    m = (masc if masc is not None else np.ones(a.shape[:2], bool)).astype(np.float32)
    la = lighting.estimate(a.astype(np.float32) / 255.0, m)
    lb_ = lighting.estimate(b.astype(np.float32) / 255.0, m)
    if la.get("azimuth_coherence", 0) > 0.1 and lb_.get("azimuth_deg") is not None:
        d = abs(la["azimuth_deg"] - lb_["azimuth_deg"]) % 360
        out["luz_dif_deg"] = round(min(d, 360 - d), 2)
    else:
        out["luz_dif_deg"] = 0.0
    for k in ("silueta_iou", "contorno_px", "puntos_px", "proporciones_dif", "proporciones_fuera", "lpips"):
        out.setdefault(k, None)
    return out


def _variante(img: np.ndarray, cual: str) -> np.ndarray:
    """La misma imagen con otra apariencia (misma geometría): la red mueve los puntos hasta ~1,5 px solo por eso, y promediando se cancela."""
    if not cual:
        return img
    f = img.astype(np.float32)
    if cual == "clara":
        f = 255.0 * (f / 255.0) ** 0.9
    elif cual == "oscura":
        f = 255.0 * (f / 255.0) ** 1.12
    elif cual == "suave":
        f = ndi.gaussian_filter(f, (0.6, 0.6, 0))
    elif cual == "nitida":
        f = f + 1.5 * (f - ndi.gaussian_filter(f, (1.0, 1.0, 0)))
    elif cual == "gris":
        f = 0.65 * f + 0.35 * f.mean(-1, keepdims=True)
    return np.clip(np.rint(f), 0, 255).astype(np.uint8)


def _puntos(img, masc) -> dict:
    """Puntos del cuerpo en píxeles de la original: media recortada de varias lecturas, cada una con la imagen a otro tamaño, con el recorte algo más
    grande o corrido y con otra apariencia (una sola lectura tiembla un par de píxeles; si las lecturas salen iguales, promediarlas no sirve)."""
    from ..ojos import pose, sesion
    caja = _caja(masc)
    lecturas = []
    for lado, agrandado, dx, dy, apariencia in LECTURAS:
        grande, k = sesion.agrandar_para_ver(_variante(img, apariencia), lado)
        recorte = None
        if caja:
            x0, y0, x1, y1 = caja[:4]
            cx, cy, mw, mh = (x0 + x1) / 2 + dx, (y0 + y1) / 2 + dy, (x1 - x0) / 2 * agrandado, (y1 - y0) / 2 * agrandado
            recorte = [(cx - mw) * k, (cy - mh) * k, (cx + mw) * k, (cy + mh) * k]
        d = pose.como_dict(pose.puntos(grande, recorte), 0.3)
        lecturas.append({n: (v[0] / k, v[1] / k, v[2]) for n, v in d.items()})
    comunes = set.intersection(*[set(x) for x in lecturas]) if lecturas else set()
    medio = lambda v: float(np.mean(np.sort(v)[2:-2] if len(v) > 8 else v))                        # noqa: E731
    return {n: tuple(medio([x[n][i] for x in lecturas]) for i in range(3)) for n in comunes}


def _solo_donde_cambia(a, b, ma, mb) -> np.ndarray:
    """La red de silueta puede decidir distinto sobre píxeles iguales (un hueco entre dos faldones): ahí las dos imágenes son la misma, así que no
    hay diferencia de silueta. Solo cuentan los desacuerdos donde la imagen cambió de verdad (ΔE2000 promedio 3×3 > 5)."""
    dist = ndi.uniform_filter(de2000(lab(a), lab(b)), 3)
    cambia = ndi.maximum_filter(dist, 3) > DE_RUIDO
    out = ma.copy()
    out[cambia] = mb[cambia]
    return out


def _caja(m):
    if m is None or not m.any():
        return None
    ys, xs = np.nonzero(m)
    return [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1]


def parecido(c: dict, modo: str) -> float:
    """Porcentaje de parentesco: en pixel art, píxeles idénticos; en pintado, promedio de cuánto cumple cada medida. Vale 100 solo si todo está en verde."""
    if modo == "pixel":
        return float(c["pixeles_iguales_pct"]) if c["pixeles_distintos"] else 100.0
    partes = [max(0.0, min(1.0, c.get("ssim", 0) / UMBRAL["ssim"])), max(0.0, min(1.0, 1 - max(0, c.get("de2000_media", 0) - 1) / 20.0))]
    for k, u, menor in (("lpips", UMBRAL["lpips"], True), ("silueta_iou", UMBRAL["silueta_iou"], False), ("puntos_px", UMBRAL["puntos_px"], True),
                        ("de2000_region_max", UMBRAL["de2000_region"], True), ("dL_region_max", UMBRAL["dL_region"], True), ("fondo_f1", UMBRAL["fondo_f1"], False)):
        v = c.get(k)
        if v is None:
            continue
        partes.append(max(0.0, min(1.0, (u / v if v > u else 1.0) if menor else v / u)))
    return float(min(99.99, round(100.0 * float(np.mean(partes)), 2)))
