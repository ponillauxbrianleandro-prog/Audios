"""Recortar partes con SAM 2.1 tiny: la imagen se codifica una vez y cada parte se pide con puntos o una caja."""
from __future__ import annotations

import hashlib

import numpy as np

from . import sesion as S

_embed: dict = {}


def _codificar(rgb_u8: np.ndarray):
    clave = hashlib.sha1(rgb_u8.tobytes()).hexdigest() + str(rgb_u8.shape)
    if clave not in _embed:
        chica = S.redimensionar(rgb_u8, 1024, 1024)
        x = (chica.astype(np.float32) / 255.0 - S.IMAGENET_MEDIA) / S.IMAGENET_DESVIO
        x = np.ascontiguousarray(x.transpose(2, 0, 1))[None].astype(np.float32)
        ses = S.sesion("recorte", "vision_encoder.onnx")
        outs = ses.run(None, {"pixel_values": x})
        if len(_embed) > 4:
            _embed.pop(next(iter(_embed)))
        _embed[clave] = outs
    return _embed[clave]


def mascara(rgb, *, puntos=None, etiquetas=None, caja=None) -> dict:
    """puntos [[x, y], …] con etiquetas 1 (es la parte) o 0 (no lo es), y/o caja [x0, y0, x1, y1].
    -> {"mascara": bool H×W, "puntaje": IoU que estima el propio modelo}."""
    img = S.u8(rgb)
    h, w = img.shape[:2]
    emb = _codificar(img)
    kx, ky = 1024.0 / w, 1024.0 / h
    pts = [[float(x) * kx, float(y) * ky] for x, y in (puntos or [])]
    labs = list(etiquetas or [1] * len(pts))
    if not pts:
        pts, labs = [[0.0, 0.0]], [-1]                                             # el modelo exige al menos un punto («ignorar»)
    boxes = np.zeros((1, 0, 4), np.float32) if caja is None else np.array([[[caja[0] * kx, caja[1] * ky, caja[2] * kx, caja[3] * ky]]], np.float32)
    ses = S.sesion("recorte", "prompt_encoder_mask_decoder.onnx")
    iou, masks, _obj = ses.run(None, {
        "input_points": np.array([[pts]], np.float32), "input_labels": np.array([[labs]], np.int64), "input_boxes": boxes,
        "image_embeddings.0": emb[0], "image_embeddings.1": emb[1], "image_embeddings.2": emb[2]})
    iou = iou.reshape(-1)
    masks = masks.reshape((-1,) + masks.shape[-2:])
    k = int(np.argmax(iou))
    import cv2
    m = cv2.resize(masks[k], (w, h), interpolation=cv2.INTER_LINEAR)
    return {"mascara": m > 0.0, "puntaje": float(np.clip(iou[k], 0, 1))}
