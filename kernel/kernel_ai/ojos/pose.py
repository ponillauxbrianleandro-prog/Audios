"""133 puntos del personaje (cuerpo, pies, cara, manos) con YOLOX + DWPose (mismo pre y posproceso que sus repositorios)."""
from __future__ import annotations

import numpy as np

from . import sesion as S

CUERPO = ["nariz", "ojo_i", "ojo_d", "oreja_i", "oreja_d", "hombro_i", "hombro_d", "codo_i", "codo_d", "muneca_i", "muneca_d",
          "cadera_i", "cadera_d", "rodilla_i", "rodilla_d", "tobillo_i", "tobillo_d"]
PIES = ["dedo_gordo_i", "dedo_chico_i", "talon_i", "dedo_gordo_d", "dedo_chico_d", "talon_d"]
NOMBRES = CUERPO + PIES + [f"cara_{k}" for k in range(68)] + [f"mano_i_{k}" for k in range(21)] + [f"mano_d_{k}" for k in range(21)]
"""«_i»/«_d» son del PERSONAJE (su izquierda y su derecha), como en COCO."""


def personas(rgb, *, umbral: float = 0.3) -> list:
    """Cajas [x0, y0, x1, y1, puntaje] de las personas/personajes, de mayor a menor puntaje."""
    img = S.u8(rgb)[..., ::-1]                                   # YOLOX se entrenó con BGR
    h, w = img.shape[:2]
    lado = 640
    r = min(lado / h, lado / w)
    chica = S.redimensionar(img, max(1, int(w * r)), max(1, int(h * r)))
    lienzo = np.full((lado, lado, 3), 114, np.uint8)
    lienzo[: chica.shape[0], : chica.shape[1]] = chica
    x = np.ascontiguousarray(lienzo.transpose(2, 0, 1), np.float32)[None]
    ses = S.sesion("persona")
    out = ses.run(None, {ses.get_inputs()[0].name: x})[0][0]
    grids, strides = [], []
    for st in (8, 16, 32):
        n = lado // st
        xv, yv = np.meshgrid(np.arange(n), np.arange(n))
        grids.append(np.stack((xv, yv), 2).reshape(-1, 2))
        strides.append(np.full((n * n, 1), st))
    grid = np.concatenate(grids)
    stride = np.concatenate(strides)
    xy = (out[:, :2] + grid) * stride
    wh = np.exp(out[:, 2:4]) * stride
    score = out[:, 4] * out[:, 5]                              # clase 0 = persona
    ok = score > min(umbral, 0.1)
    if not ok.any():
        return []
    cajas = np.concatenate([xy[ok] - wh[ok] / 2, xy[ok] + wh[ok] / 2], 1) / r
    puntos = score[ok]
    elegidas = _nms(cajas, puntos, 0.45)
    res = [[float(np.clip(cajas[i, 0], 0, w)), float(np.clip(cajas[i, 1], 0, h)), float(np.clip(cajas[i, 2], 0, w)), float(np.clip(cajas[i, 3], 0, h)), float(puntos[i])]
           for i in elegidas if puntos[i] > umbral]
    return sorted(res, key=lambda b: -b[4])


def _nms(cajas, puntos, umbral):
    orden = np.argsort(-puntos)
    out = []
    while len(orden):
        i = orden[0]
        out.append(int(i))
        if len(orden) == 1:
            break
        resto = orden[1:]
        xx0 = np.maximum(cajas[i, 0], cajas[resto, 0])
        yy0 = np.maximum(cajas[i, 1], cajas[resto, 1])
        xx1 = np.minimum(cajas[i, 2], cajas[resto, 2])
        yy1 = np.minimum(cajas[i, 3], cajas[resto, 3])
        inter = np.clip(xx1 - xx0, 0, None) * np.clip(yy1 - yy0, 0, None)
        a = (cajas[i, 2] - cajas[i, 0]) * (cajas[i, 3] - cajas[i, 1])
        b = (cajas[resto, 2] - cajas[resto, 0]) * (cajas[resto, 3] - cajas[resto, 1])
        iou = inter / np.maximum(a + b - inter, 1e-9)
        orden = resto[iou <= umbral]
    return out


def puntos(rgb, caja=None) -> dict:
    """-> {"caja", "puntos": (133, 2) en píxeles, "confianza": (133,), "nombres"}; sin `caja` usa la persona más segura o la imagen entera."""
    img = S.u8(rgb)
    h, w = img.shape[:2]
    if caja is None:
        ps = personas(img)
        caja = ps[0][:4] if ps else [0, 0, w, h]
    W, H = 288, 384
    x0, y0, x1, y1 = caja[:4]
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    sw, sh = max(1.0, x1 - x0) * 1.25, max(1.0, y1 - y0) * 1.25
    if sw > sh * W / H:
        sh = sw * H / W
    else:
        sw = sh * W / H
    import cv2
    M = np.array([[W / sw, 0.0, W / 2.0 - cx * W / sw], [0.0, H / sh, H / 2.0 - cy * H / sh]], np.float32)
    crop = cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR)
    x = (crop.astype(np.float32) - np.array([123.675, 116.28, 103.53], np.float32)) / np.array([58.395, 57.12, 57.375], np.float32)
    x = np.ascontiguousarray(x.transpose(2, 0, 1))[None]
    ses = S.sesion("pose")
    sx, sy = ses.run(None, {ses.get_inputs()[0].name: x})
    sx, sy = sx[0], sy[0]
    lx, ly = sx.argmax(1), sy.argmax(1)
    conf = np.minimum(sx.max(1), sy.max(1))
    xy = np.stack([lx, ly], 1).astype(np.float32) / 2.0                         # SimCC con factor 2
    xy = xy / np.array([W, H], np.float32) * np.array([sw, sh], np.float32) + np.array([cx - sw / 2.0, cy - sh / 2.0], np.float32)
    return {"caja": [float(v) for v in caja[:4]], "puntos": xy.astype(np.float32), "confianza": np.clip(conf, 0, 1).astype(np.float32), "nombres": NOMBRES}


def como_dict(res: dict, umbral: float = 0.3) -> dict:
    """{nombre: [x, y, confianza]} de los puntos confiables."""
    return {n: [round(float(res["puntos"][i, 0]), 2), round(float(res["puntos"][i, 1]), 2), round(float(res["confianza"][i]), 3)]
            for i, n in enumerate(res["nombres"]) if res["confianza"][i] >= umbral}
