"""La silueta del protagonista: ISNet-anime para dibujos, BiRefNet lite para fotos y renders, U²-Netp como respaldo liviano."""
from __future__ import annotations

import numpy as np

from . import sesion as S


def _isnet(img):
    h, w = img.shape[:2]
    lado = 1024
    k = lado / max(h, w)
    nh, nw = max(1, int(round(h * k))), max(1, int(round(w * k)))
    lienzo = np.zeros((lado, lado, 3), np.float32)
    y0, x0 = (lado - nh) // 2, (lado - nw) // 2
    lienzo[y0:y0 + nh, x0:x0 + nw] = S.redimensionar(img, nw, nh).astype(np.float32) / 255.0
    ses = S.sesion("silueta_dibujo", "isnetis.onnx")
    m = ses.run(None, {"img": np.ascontiguousarray(lienzo.transpose(2, 0, 1))[None].astype(np.float32)})[0][0, 0]
    return m[y0:y0 + nh, x0:x0 + nw]


def _birefnet(img):
    x = (S.redimensionar(img, 1024, 1024).astype(np.float32) / 255.0 - S.IMAGENET_MEDIA) / S.IMAGENET_DESVIO
    ses = S.sesion("silueta_foto", "birefnet_lite_fp16.onnx")
    m = ses.run(None, {"input_image": np.ascontiguousarray(x.transpose(2, 0, 1))[None].astype(np.float32)})[0][0, 0]
    return 1.0 / (1.0 + np.exp(-m))


def _u2netp(img):
    from ..nn import onnxlite
    from ..vision.imageio import resize
    f = img.astype(np.float32) / 255.0
    x = resize(f, (320, 320))
    x = (x / max(float(x.max()), 1e-6) - S.IMAGENET_MEDIA) / S.IMAGENET_DESVIO
    net = onnxlite.load("u2netp")
    out = net.run({net.inputs[0]: x.transpose(2, 0, 1)[None].astype(np.float32)})
    d = out[net.outputs[0]][0, 0]
    return (d - d.min()) / max(float(d.max() - d.min()), 1e-6)


def calce(alfa: np.ndarray, img: np.ndarray) -> float:
    """Cuánto coincide el borde de una silueta con bordes reales de la imagen (contraste medio a lo largo del contorno)."""
    m = alfa > 0.5
    if not m.any() or m.all():
        return 0.0
    y = img.astype(np.float32) @ np.array([0.299, 0.587, 0.114], np.float32)
    gx = np.zeros_like(y)
    gy = np.zeros_like(y)
    gx[:, 1:-1] = y[:, 2:] - y[:, :-2]
    gy[1:-1, :] = y[2:, :] - y[:-2, :]
    g = np.hypot(gx, gy)
    borde = np.zeros_like(m)
    borde[1:, :] |= m[1:, :] != m[:-1, :]
    borde[:, 1:] |= m[:, 1:] != m[:, :-1]
    return float(np.median(g[borde]))


def personaje(rgb, *, tipo: str = "auto") -> dict:
    """tipo: 'dibujo' | 'foto' | 'auto' (prueba los dos modelos y se queda con el que mejor calza con los bordes).
    -> {"alfa": float H×W en [0,1], "mascara": bool, "metodo", "calces"}."""
    img = S.u8(rgb)
    h, w = img.shape[:2]
    import cv2
    modelos = {"silueta_foto": _birefnet, "silueta_dibujo": _isnet}
    if tipo == "foto":
        orden = ["silueta_foto"]
    elif tipo == "dibujo":
        orden = ["silueta_dibujo"]
    else:
        orden = ["silueta_foto", "silueta_dibujo"]
    candidatas, calces = {}, {}
    for herramienta in orden:
        if S.disponible(herramienta) and S.entra_en_memoria(herramienta):
            a = np.clip(cv2.resize(np.asarray(modelos[herramienta](img), np.float32), (w, h), interpolation=cv2.INTER_LINEAR), 0, 1)
            candidatas[herramienta] = a
            calces[herramienta] = round(calce(a, img), 2)
            S.soltar_si_pesa(herramienta)
    if not candidatas:
        a = np.clip(cv2.resize(np.asarray(_u2netp(img), np.float32), (w, h), interpolation=cv2.INTER_LINEAR), 0, 1)
        candidatas, calces = {"u2netp": a}, {"u2netp": round(calce(a, img), 2)}
    metodo = max(candidatas, key=lambda k_: (calces[k_], k_ == "silueta_foto"))
    alfa = candidatas[metodo]
    return {"alfa": alfa, "mascara": alfa > 0.5, "metodo": metodo, "calces": calces}


def _parece_dibujo(img: np.ndarray) -> bool:
    """Pocos colores distintos y muchas zonas planas: dibujo o pixel art (una foto tiene ruido por todos lados)."""
    chica = img[:: max(1, img.shape[0] // 256), :: max(1, img.shape[1] // 256)]
    cuant = (chica >> 3).reshape(-1, 3)
    n = len(np.unique(cuant[:, 0].astype(np.int32) * 1024 + cuant[:, 1].astype(np.int32) * 32 + cuant[:, 2]))
    plano = float((np.abs(np.diff(chica.astype(np.int16), axis=1)).sum(-1) <= 6).mean())
    return n < 600 or plano > 0.55
