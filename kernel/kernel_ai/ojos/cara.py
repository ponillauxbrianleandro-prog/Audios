"""El ojo de la cara: 478 puntos y 52 gestos con las redes de MediaPipe (Apache-2.0), corriendo en el motor de redes propio (NumPy, también en el teléfono).

Solo MIDE. Devuelve puntos en píxeles de la imagen de entrada; nunca genera ni cambia una imagen. «l»/«r» son la izquierda y la derecha DE LA PERSONA."""
from __future__ import annotations

import math

import numpy as np

from ..nn import onnxlite

REDES = ("cara_caja", "cara_478", "cara_gestos")
GESTOS = ("_neutral", "browDownLeft", "browDownRight", "browInnerUp", "browOuterUpLeft", "browOuterUpRight", "cheekPuff", "cheekSquintLeft", "cheekSquintRight",
          "eyeBlinkLeft", "eyeBlinkRight", "eyeLookDownLeft", "eyeLookDownRight", "eyeLookInLeft", "eyeLookInRight", "eyeLookOutLeft", "eyeLookOutRight",
          "eyeLookUpLeft", "eyeLookUpRight", "eyeSquintLeft", "eyeSquintRight", "eyeWideLeft", "eyeWideRight", "jawForward", "jawLeft", "jawOpen", "jawRight",
          "mouthClose", "mouthDimpleLeft", "mouthDimpleRight", "mouthFrownLeft", "mouthFrownRight", "mouthFunnel", "mouthLeft", "mouthLowerDownLeft",
          "mouthLowerDownRight", "mouthPressLeft", "mouthPressRight", "mouthPucker", "mouthRight", "mouthRollLower", "mouthRollUpper", "mouthShrugLower",
          "mouthShrugUpper", "mouthSmileLeft", "mouthSmileRight", "mouthStretchLeft", "mouthStretchRight", "mouthUpperUpLeft", "mouthUpperUpRight",
          "noseSneerLeft", "noseSneerRight")
_SUBCONJUNTO = np.array([
    0, 1, 4, 5, 6, 7, 8, 10, 13, 14, 17, 21, 33, 37, 39, 40, 46, 52, 53, 54, 55, 58, 61, 63, 65, 66, 67, 70, 78, 80, 81, 82, 84, 87, 88, 91, 93, 95, 103, 105, 107,
    109, 127, 132, 133, 136, 144, 145, 146, 148, 149, 150, 152, 153, 154, 155, 157, 158, 159, 160, 161, 162, 163, 168, 172, 173, 176, 178, 181, 185, 191, 195, 197,
    234, 246, 249, 251, 263, 267, 269, 270, 276, 282, 283, 284, 285, 288, 291, 293, 295, 296, 297, 300, 308, 310, 311, 312, 314, 317, 318, 321, 323, 324,
    332, 334, 336, 338, 356, 361, 362, 365, 373, 374, 375, 377, 378, 379, 380, 381, 382, 384, 385, 386, 387, 388, 389, 390, 397, 398, 400, 402, 405, 409, 415, 454,
    466, 468, 469, 470, 471, 472, 473, 474, 475, 476, 477])

# contornos cerrados de la malla de 478 puntos (índices públicos de MediaPipe Face Mesh)
OVALO = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152, 148, 176, 149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21,
         54, 103, 67, 109]
OJO_R = [33, 246, 161, 160, 159, 158, 157, 173, 133, 155, 154, 153, 145, 144, 163, 7]
OJO_L = [263, 466, 388, 387, 386, 385, 384, 398, 362, 382, 381, 380, 374, 373, 390, 249]
PARPADO_SUP_R, PARPADO_INF_R = OJO_R[:9], [33, 7, 163, 144, 145, 153, 154, 155, 133]
PARPADO_SUP_L, PARPADO_INF_L = OJO_L[:9], [263, 249, 390, 373, 374, 380, 381, 382, 362]
CEJA_R = [70, 63, 105, 66, 107, 55, 65, 52, 53, 46]
CEJA_L = [300, 293, 334, 296, 336, 285, 295, 282, 283, 276]
LABIO_FUERA = [61, 185, 40, 39, 37, 0, 267, 269, 270, 409, 291, 375, 321, 405, 314, 17, 84, 181, 91, 146]
LABIO_DENTRO = [78, 191, 80, 81, 82, 13, 312, 311, 310, 415, 308, 324, 318, 402, 317, 14, 87, 178, 88, 95]
NARIZ = [168, 193, 245, 188, 174, 217, 126, 142, 129, 98, 97, 2, 326, 327, 358, 371, 355, 437, 399, 412, 465, 417]
IRIS_R, IRIS_L = [468, 469, 470, 471, 472], [473, 474, 475, 476, 477]
CONTORNOS = {"ovalo": OVALO, "ojo_r": OJO_R, "ojo_l": OJO_L, "ceja_r": CEJA_R, "ceja_l": CEJA_L, "labios": LABIO_FUERA, "boca": LABIO_DENTRO, "nariz": NARIZ}
# los 68 puntos clásicos dentro de la malla de 478 (para ajustar mallas que traen esa marcación)
IBUG68 = [127, 234, 93, 132, 58, 136, 150, 176, 152, 400, 379, 365, 288, 361, 323, 454, 356, 70, 63, 105, 66, 107, 336, 296, 334, 293, 300, 168, 197, 5, 4, 75, 97, 2, 326,
          305, 33, 160, 158, 133, 153, 144, 362, 385, 387, 263, 373, 380, 61, 39, 37, 0, 267, 269, 291, 405, 314, 17, 84, 181, 78, 82, 13, 312, 308, 317, 14, 87]


def disponible() -> bool:
    return all(onnxlite.available(n) for n in REDES)


def _rgb(im) -> np.ndarray:
    a = np.asarray(im)
    if a.dtype != np.uint8:
        a = (np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)
    return a[..., :3]


def _recorte(a: np.ndarray, cx, cy, lado, ang, n) -> np.ndarray:
    """Recorte cuadrado girado (bilineal, negro afuera) de n×n en float32 0..255."""
    h, w = a.shape[:2]
    if lado / n > 1.6:                                    # antes de achicar mucho se promedia: el bilineal solo dejaría dientes
        from PIL import Image
        f = n * 1.25 / lado
        q = (max(8, int(round(w * f))), max(8, int(round(h * f))))
        b = np.asarray(Image.fromarray(a).resize(q, Image.BOX))
        return _recorte(b, (cx + 0.5) * q[0] / w - 0.5, (cy + 0.5) * q[1] / h - 0.5, lado * q[0] / w, ang, n)
    t = (np.arange(n, dtype=np.float64) + 0.5) / n - 0.5
    u, v = np.meshgrid(t * lado, t * lado)
    c, s = math.cos(ang), math.sin(ang)
    x, y = cx + u * c - v * s, cy + u * s + v * c
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = (x - x0)[..., None], (y - y0)[..., None]
    b = np.zeros((h + 2, w + 2, 3), np.float32)
    b[1:-1, 1:-1] = a
    X0, Y0 = np.clip(x0 + 1, 0, w + 1), np.clip(y0 + 1, 0, h + 1)
    X1, Y1 = np.clip(x0 + 2, 0, w + 1), np.clip(y0 + 2, 0, h + 1)
    return ((b[Y0, X0] * (1 - fx) + b[Y0, X1] * fx) * (1 - fy) + (b[Y1, X0] * (1 - fx) + b[Y1, X1] * fx) * fy).astype(np.float32)


def _anclas() -> np.ndarray:
    out = []
    for lado, cuantas in ((16, 2), (8, 6)):
        y, x = np.mgrid[0:lado, 0:lado]
        out.append(np.repeat(np.stack([(x.ravel() + 0.5) / lado, (y.ravel() + 0.5) / lado], 1), cuantas, 0))
    return np.concatenate(out).astype(np.float32)


_ANCLAS = _anclas()


def _detectar_en(a, x0, y0, lado, umbral) -> list:
    red = onnxlite.load("cara_caja")
    q = _recorte(a, x0 + lado / 2 - 0.5, y0 + lado / 2 - 0.5, lado, 0.0, 128)
    r = red.run({red.inputs[0]: (q / 127.5 - 1.0)[None].astype(np.float32)})
    reg, cls = r[red.outputs[0]][0], r[red.outputs[1]][0, :, 0]
    p = 1 / (1 + np.exp(-np.clip(cls.astype(np.float64), -100, 100)))
    ok = p >= umbral
    if not ok.any():
        return []
    reg, p, an = reg[ok] / 128.0, p[ok], _ANCLAS[ok]
    c = reg[:, :2] + an
    t = reg[:, 2:4]
    k = reg[:, 4:].reshape(-1, 6, 2) + an[:, None]
    cajas = np.concatenate([c - t / 2, c + t / 2], 1) * lado + [x0, y0, x0, y0]
    return [(float(pp), cajas[i], k[i] * lado + [x0, y0]) for i, pp in enumerate(p)]


def _iou(a, b) -> float:
    i = max(0.0, min(a[2], b[2]) - max(a[0], b[0])) * max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    u = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - i
    return i / u if u > 0 else 0.0


def detectar(im, *, umbral: float = 0.5, caja=None) -> list:
    """Caras de la imagen, de la más segura a la menos: [{caja, puntaje, puntos6}]. Si no ve ninguna entera, busca por ventanas (caras chicas)."""
    a = _rgb(im)
    h, w = a.shape[:2]
    if caja is not None:
        x0, y0, x1, y1 = caja
        lado = max(x1 - x0, y1 - y0) * 1.3
        crudas = _detectar_en(a, (x0 + x1 - lado) / 2, (y0 + y1 - lado) / 2, lado, umbral)
    else:
        lado = max(w, h)
        crudas = _detectar_en(a, (w - lado) / 2, (h - lado) / 2, lado, umbral)
        for f in (0.5, 0.3, 0.18):
            if crudas:
                break
            v = f * max(w, h)
            for y0 in np.arange(-v * 0.25, h - v * 0.5, v * 0.5):
                for x0 in np.arange(-v * 0.25, w - v * 0.5, v * 0.5):
                    crudas += _detectar_en(a, x0, y0, v, umbral)
    crudas.sort(key=lambda d: -d[0])
    out = []
    while crudas:                                          # supresión por promedio pesado, como la del original
        p, b, _ = crudas[0]
        grupo = [d for d in crudas if _iou(d[1], b) > 0.3]
        crudas = [d for d in crudas if _iou(d[1], b) <= 0.3]
        s = sum(d[0] for d in grupo)
        out.append({"puntaje": p, "caja": (sum(d[0] * d[1] for d in grupo) / s).tolist(), "puntos6": (sum(d[0] * d[2] for d in grupo) / s).tolist()})
    return out


def _angulo(p0, p1) -> float:
    return math.atan2(p1[1] - p0[1], p1[0] - p0[0])


def _malla(a, cx, cy, lado, ang):
    red = onnxlite.load("cara_478")
    q = _recorte(a, cx - 0.5, cy - 0.5, lado, ang, 256) / 255.0
    r = red.run({red.inputs[0]: q[None].astype(np.float32)})
    p = r[red.outputs[0]].reshape(478, 3).astype(np.float64) / 256.0
    u, v = (p[:, 0] - 0.5) * lado, (p[:, 1] - 0.5) * lado
    c, s = math.cos(ang), math.sin(ang)
    return np.stack([cx + u * c - v * s, cy + u * s + v * c, p[:, 2] * lado], 1), float(r[red.outputs[1]].reshape(-1)[0])


def puntos(im, *, caja=None, umbral: float = 0.5, afinar: bool = True) -> dict | None:
    """La cara principal -> {"puntos": 478×3 (x, y en píxeles; z relativa), "presencia", "caja", "giro"} o None si no hay ninguna."""
    if not disponible():
        return None
    a = _rgb(im)
    caras = detectar(a, umbral=umbral, caja=caja)
    if not caras and umbral > 0.25:
        caras = detectar(a, umbral=0.25, caja=caja)         # caras dibujadas, tapadas o muy en sombra
    if not caras:
        return None
    d = max(caras, key=lambda c: (c["caja"][2] - c["caja"][0]) * (c["caja"][3] - c["caja"][1]) * c["puntaje"])
    x0, y0, x1, y1 = d["caja"]
    ang = _angulo(d["puntos6"][0], d["puntos6"][1])
    P, pres = _malla(a, (x0 + x1) / 2, (y0 + y1) / 2, 1.5 * max(x1 - x0, y1 - y0), ang)
    if afinar:                                              # segunda mirada con el recorte que dan los propios puntos
        ang = _angulo(P[33], P[263])
        c, s = math.cos(-ang), math.sin(-ang)
        m = P[:, :2].mean(0)
        Q = (P[:, :2] - m) @ np.array([[c, s], [-s, c]])
        lo, hi = Q.min(0), Q.max(0)
        k = (lo + hi) / 2
        ctr = m + k @ np.array([[math.cos(ang), math.sin(ang)], [-math.sin(ang), math.cos(ang)]])
        P2, pres2 = _malla(a, ctr[0], ctr[1], 1.5 * float((hi - lo).max()), ang)
        if pres2 >= 0.5 * pres:
            P, pres = P2, pres2
    return {"puntos": P, "presencia": pres, "caja": [float(P[:, 0].min()), float(P[:, 1].min()), float(P[:, 0].max()), float(P[:, 1].max())], "giro": math.degrees(ang),
            "puntaje": d["puntaje"]}


def gestos(P: np.ndarray) -> dict:
    """Los 52 gestos (0 a 1) a partir de los 478 puntos."""
    red = onnxlite.load("cara_gestos")
    x = np.asarray(P, np.float32)[_SUBCONJUNTO, :2][None]
    return {n: float(v) for n, v in zip(GESTOS, red.run({red.inputs[0]: x})[red.outputs[0]].reshape(-1))}


def mascara(P: np.ndarray, contorno: str, forma: tuple, suave: int = 4) -> np.ndarray:
    """Máscara booleana (h, w) de un contorno de la cara."""
    from PIL import Image, ImageDraw
    h, w = forma
    im = Image.new("L", (w * suave, h * suave), 0)
    ImageDraw.Draw(im).polygon([(float(x) * suave, float(y) * suave) for x, y in P[CONTORNOS[contorno], :2]], fill=255)
    return np.asarray(im.resize((w, h), Image.BOX)) > 127


def medidas(P: np.ndarray) -> dict:
    """Proporciones de la cara sin unidades (dividen por la distancia entre los extremos de los ojos) y asimetrías en grados o fracciones."""
    p = np.asarray(P, float)
    d = lambda i, j: float(np.linalg.norm(p[i, :2] - p[j, :2]))                    # noqa: E731
    base = d(33, 263) or 1.0
    apert = lambda s, i, e, t: d(s, i) / max(1e-6, d(e, t))                        # noqa: E731
    return {"ancho_cara": d(234, 454) / base, "alto_cara": d(10, 152) / base, "mandibula": d(172, 397) / base, "menton": d(176, 400) / base,
            "entre_ojos": d(133, 362) / base, "ojo_r": d(33, 133) / base, "ojo_l": d(263, 362) / base,
            "apertura_r": apert(159, 145, 33, 133), "apertura_l": apert(386, 374, 263, 362),
            "nariz_ancho": d(129, 358) / base, "nariz_largo": d(168, 2) / base, "boca_ancho": d(61, 291) / base, "boca_abierta": d(13, 14) / base,
            "labio_sup": d(0, 13) / base, "labio_inf": d(14, 17) / base, "ceja_r": d(105, 159) / base, "ceja_l": d(334, 386) / base,
            "filtrum": d(2, 0) / base, "frente": d(10, 168) / base,
            "asimetria_boca": float((p[61, 1] - p[291, 1]) / base), "asimetria_cejas": float((p[105, 1] - p[334, 1]) / base)}
