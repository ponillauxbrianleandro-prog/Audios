"""Leer texto e interfaz dentro de la imagen (detector y lector de PaddleOCR)."""
from __future__ import annotations

import numpy as np

from . import sesion as S


def _cajas(img):
    h, w = img.shape[:2]
    k = min(960 / max(h, w), 4.0)
    nh = max(32, int(round(h * k / 32.0)) * 32)
    nw = max(32, int(round(w * k / 32.0)) * 32)
    chica = S.redimensionar(img, nw, nh)
    x = (chica[..., ::-1].astype(np.float32) / 255.0 - S.IMAGENET_MEDIA) / S.IMAGENET_DESVIO
    ses = S.sesion("texto", "ch_PP-OCRv4_det_infer.onnx")
    prob = ses.run(None, {ses.get_inputs()[0].name: np.ascontiguousarray(x.transpose(2, 0, 1))[None].astype(np.float32)})[0][0, 0]
    import cv2
    binaria = (prob > 0.3).astype(np.uint8)
    cont, _ = cv2.findContours(binaria, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    out = []
    for c in cont:
        if cv2.contourArea(c) < 9:
            continue
        x0, y0, bw, bh = cv2.boundingRect(c)
        if float(prob[y0:y0 + bh, x0:x0 + bw][binaria[y0:y0 + bh, x0:x0 + bw] > 0].mean()) < 0.5:
            continue
        d = int(round(bw * bh * 1.5 / max(1, 2 * (bw + bh))))                   # «unclip» de DB
        out.append([max(0, (x0 - d) * w / nw), max(0, (y0 - d) * h / nh), min(w, (x0 + bw + d) * w / nw), min(h, (y0 + bh + d) * h / nh)])
    return sorted(out, key=lambda b: (b[1], b[0]))


def _leer(img, caja):
    x0, y0, x1, y1 = [int(round(v)) for v in caja]
    rec = img[y0:max(y1, y0 + 1), x0:max(x1, x0 + 1)]
    h, w = rec.shape[:2]
    nw = max(16, min(960, int(round(w * 48.0 / h))))
    x = (S.redimensionar(rec, nw, 48)[..., ::-1].astype(np.float32) / 255.0 - 0.5) / 0.5
    ses = S.sesion("texto", "en_PP-OCRv3_rec_infer.onnx")
    p = ses.run(None, {ses.get_inputs()[0].name: np.ascontiguousarray(x.transpose(2, 0, 1))[None].astype(np.float32)})[0][0]
    chars = ses.get_modelmeta().custom_metadata_map["character"].splitlines()
    tabla = [""] + chars + [" "]
    idx = p.argmax(1)
    conf = p.max(1)
    txt, cs, ant = [], [], -1
    for i, c in zip(idx, conf):
        if i != ant and i != 0 and i < len(tabla):
            txt.append(tabla[i])
            cs.append(float(c))
        ant = i
    return "".join(txt), float(np.mean(cs)) if cs else 0.0


def leer(rgb) -> list:
    """-> [{"texto", "caja": [x0, y0, x1, y1], "puntaje"}]."""
    img = S.u8(rgb)
    grande, k = S.agrandar_para_ver(img, 320)
    out = []
    for caja in _cajas(grande):
        t, c = _leer(grande, caja)
        if t.strip() and c > 0.5:
            out.append({"texto": t.strip(), "caja": [v / k for v in caja], "puntaje": round(c, 3)})
    return out
