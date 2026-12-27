"""Medidas propias (sin usar style/proporciones.py ni style/vestir.py del hijo) para auditar el Resultado 2 pixel.
Todo trabaja sobre PNG de salida: silueta = píxeles distintos del color de fondo; colores = los usados."""
import numpy as np
from PIL import Image
from scipy import ndimage as ndi


# ------------------------------------------------------------------ color: OKLab (×100), implementado acá a propósito
def oklab100(rgb):
    c = np.asarray(rgb, np.float64) / 255.0
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    M1 = np.array([[0.4122214708, 0.5363325363, 0.0514459929], [0.2119034982, 0.6806995451, 0.1073969566], [0.0883024619, 0.2817188376, 0.6299787005]])
    lms = np.cbrt(c @ M1.T)
    M2 = np.array([[0.2104542553, 0.7936177850, -0.0040720468], [1.9779984951, -2.4285922050, 0.4505937099], [0.0259040371, 0.7827717662, -0.8086757660]])
    return (lms @ M2.T) * 100.0


def cargar(path):
    return np.asarray(Image.open(path).convert("RGB"))


def fondo(img):
    """color de fondo = el más frecuente en el borde de la imagen"""
    b = np.concatenate([img[0], img[-1], img[:, 0], img[:, -1]])
    cols, cnt = np.unique(b.reshape(-1, 3), axis=0, return_counts=True)
    return cols[cnt.argmax()]


def silueta(img, bg=None):
    bg = fondo(img) if bg is None else bg
    m = np.any(img != bg, axis=-1)
    # el fondo puede tener pixeles sueltos del mismo color que el personaje: nos quedamos con todo lo que no es fondo
    return m


def colores(img, mask):
    px = img[mask]
    cols, cnt = np.unique(px.reshape(-1, 3), axis=0, return_counts=True)
    return cols, cnt


def bbox(m):
    ys, xs = np.nonzero(m)
    return ys.min(), ys.max() + 1, xs.min(), xs.max() + 1


# ------------------------------------------------------------------ novedad de silueta
def iou(a, b):
    return float((a & b).sum() / max(1, (a | b).sum()))


def alinear_base(m, H, W, alto, ancho_ref=None):
    """lleva la silueta a un lienzo H×W: escala a `alto` filas (vecino más cercano) y la apoya con la base abajo y el centro de la caja al centro del lienzo"""
    y0, y1, x0, x1 = bbox(m)
    rec = m[y0:y1, x0:x1]
    h, w = rec.shape
    s = alto / h
    nh, nw = max(1, int(round(h * s))), max(1, int(round(w * s)))
    yy = np.minimum((np.arange(nh) / s).astype(int), h - 1)
    xx = np.minimum((np.arange(nw) / s).astype(int), w - 1)
    rs = rec[np.ix_(yy, xx)]
    out = np.zeros((H, W), bool)
    oy = H - nh
    ox = (W - nw) // 2
    ys0, xs0 = max(0, oy), max(0, ox)
    out[ys0:ys0 + min(nh, H - ys0), xs0:xs0 + min(nw, W - xs0)] = rs[: min(nh, H - ys0), : min(nw, W - xs0)]
    return out


def iou_alineada(a, b, H=None, W=None):
    """IoU después de poner las dos con la misma altura y la base y el centro de la caja alineados"""
    ya0, ya1, _, _ = bbox(a)
    alto = ya1 - ya0
    H = H or max(a.shape[0], b.shape[0]) + 4
    W = W or max(a.shape[1], b.shape[1]) * 2
    return iou(alinear_base(a, H, W, alto), alinear_base(b, H, W, alto))


# ------------------------------------------------------------------ novedad de paleta
def paleta_compartida(cols_a, cnt_a, cols_b, de=2.0):
    """qué parte de los colores de A (por cantidad de colores y por píxeles) tiene en B un color a ΔE OKLab(×100) < de"""
    la, lb = oklab100(cols_a), oklab100(cols_b)
    d = np.linalg.norm(la[:, None] - lb[None], axis=2).min(1)
    return {"por_colores": float((d < de).mean()), "por_pixeles": float(cnt_a[d < de].sum() / cnt_a.sum()), "n_colores": int(len(cols_a)), "distancia_mediana": float(np.median(d))}


# ------------------------------------------------------------------ proporciones con puntos de referencia propios (perfil de ancho por fila)
def perfil(m):
    y0, y1, x0, x1 = bbox(m)
    rec = m[y0:y1, x0:x1]
    return rec.sum(1).astype(float), rec


def corridas(fila):
    d = np.diff(np.concatenate([[0], fila.astype(int), [0]]))
    return list(zip(np.nonzero(d == 1)[0], np.nonzero(d == -1)[0]))


def referencias(m):
    """cuello = mínimo local del ancho entre el 10 y el 32 % de la altura (por debajo de lo más ancho de arriba: ala del sombrero / casco);
    hombros = el ancho máximo entre el cuello y el 55 %; entrepierna = primera fila (desde el 45 %) donde la silueta se parte en dos corridas
    separadas por ≥2 celdas hasta el pie. Devuelve fracciones de la altura total. Los valores None = no se pudo detectar."""
    w, rec = perfil(m)
    H = len(w)
    out = {"alto": H, "ancho_sobre_alto": rec.shape[1] / H}
    a, b = int(0.08 * H), int(0.34 * H)
    cuello = a + int(np.argmin(w[a:b]))
    out["cuello"] = cuello / H
    hs = cuello + int(np.argmax(w[cuello:int(0.55 * H)]))
    out["hombros_fila"] = hs / H
    out["hombros_ancho"] = w[hs] / H
    # entrepierna
    ent = None
    for y in range(int(0.45 * H), H):
        r = corridas(rec[y])
        if len(r) >= 2 and all(r[i + 1][0] - r[i][1] >= 2 for i in range(len(r) - 1)):
            # la partición se mantiene hasta el pie (al menos 3 filas seguidas)
            if all(len(corridas(rec[min(H - 1, y + k)])) >= 2 for k in range(1, min(4, H - y))):
                ent = y
                break
    out["entrepierna"] = None if ent is None else ent / H
    out["cabeza_sobre_alto"] = out["cuello"]
    out["torso_sobre_alto"] = None if ent is None else (ent - cuello) / H
    out["piernas_sobre_alto"] = None if ent is None else (H - ent) / H
    return out


def dif_rel(a, b):
    ks = [k for k in ("cabeza_sobre_alto", "hombros_ancho", "torso_sobre_alto", "piernas_sobre_alto", "ancho_sobre_alto") if a.get(k) is not None and b.get(k) is not None]
    return {k: abs(a[k] - b[k]) / max(abs(a[k]), abs(b[k]), 1e-9) for k in ks}


# ------------------------------------------------------------------ controles negativos
def recolorear_tono(img, grados=120):
    """A «solo recoloreada»: gira el tono de todos los colores en OKLab, la forma queda igual"""
    out = img.copy()
    cols = np.unique(img.reshape(-1, 3), axis=0)
    lab = oklab100(cols)
    ang = np.radians(grados)
    a, b = lab[:, 1] * np.cos(ang) - lab[:, 2] * np.sin(ang), lab[:, 1] * np.sin(ang) + lab[:, 2] * np.cos(ang)
    new = oklab_to_rgb(np.stack([lab[:, 0], a, b], 1))
    lut = {tuple(c): tuple(n) for c, n in zip(cols, new)}
    flat = out.reshape(-1, 3)
    mapped = np.array([lut[tuple(p)] for p in flat], np.uint8).reshape(out.shape)
    return mapped


def oklab_to_rgb(lab100):
    lab = np.asarray(lab100, np.float64) / 100.0
    M2i = np.linalg.inv(np.array([[0.2104542553, 0.7936177850, -0.0040720468], [1.9779984951, -2.4285922050, 0.4505937099], [0.0259040371, 0.7827717662, -0.8086757660]]))
    M1i = np.linalg.inv(np.array([[0.4122214708, 0.5363325363, 0.0514459929], [0.2119034982, 0.6806995451, 0.1073969566], [0.0883024619, 0.2817188376, 0.6299787005]]))
    lms = (lab @ M2i.T) ** 3
    c = lms @ M1i.T
    c = np.clip(c, 0, 1)
    c = np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)
    return np.clip(np.round(c * 255), 0, 255).astype(np.uint8)
