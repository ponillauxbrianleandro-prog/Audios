"""Encontrar cosas por su nombre («a hat», «a belt», «boots») con Grounding DINO tiny."""
from __future__ import annotations

import numpy as np

from ..core.errors import UserError
from . import catalogo
from . import sesion as S

_tok = None


def _tokenizador():
    global _tok
    if _tok is None:
        try:
            from tokenizers import Tokenizer
        except ImportError as e:
            raise UserError("falta la biblioteca `tokenizers` para buscar objetos por nombre") from e
        _tok = Tokenizer.from_file(str(catalogo.ruta("nombrar", "tokenizer.json")))
    return _tok


def buscar(rgb, nombres: list[str], *, umbral: float = 0.25) -> list:
    """-> [{"nombre", "caja": [x0, y0, x1, y1], "puntaje"}] (nombres en inglés, que es como se entrenó el modelo), de mayor a menor."""
    img = S.u8(rgb)
    h, w = img.shape[:2]
    lado = 800
    r = min(lado / h, lado / w)
    nh, nw = max(1, int(round(h * r))), max(1, int(round(w * r)))
    chica = S.redimensionar(img, nw, nh)
    x = (chica.astype(np.float32) / 255.0 - S.IMAGENET_MEDIA) / S.IMAGENET_DESVIO
    pix = np.zeros((1, 3, lado, lado), np.float32)
    pix[0, :, :nh, :nw] = x.transpose(2, 0, 1)
    pmask = np.zeros((1, lado, lado), np.int64)
    pmask[0, :nh, :nw] = 1
    out = []
    ses = S.sesion("nombrar", "model_quantized.onnx")
    nombres = [n.strip().lower().rstrip(".") for n in nombres if n.strip()]
    for grupo in _grupos(nombres, 1):                          # una frase por corrida: juntas, el modelo cuantizado pierde aciertos
        texto = " ".join(n + "." for n in grupo)
        enc = _tokenizador().encode(texto)
        ids = np.array([enc.ids], np.int64)
        tramos = []                                              # qué tokens pertenecen a cada frase (se separan con los puntos)
        inicio = 1
        for i in range(1, len(enc.ids) - 1):
            if enc.tokens[i] == ".":
                tramos.append((inicio, i))
                inicio = i + 1
        feeds = {"pixel_values": pix, "input_ids": ids, "token_type_ids": np.zeros_like(ids), "attention_mask": np.ones_like(ids), "pixel_mask": pmask}
        logits, boxes = ses.run(None, feeds)
        prob = 1.0 / (1.0 + np.exp(-logits[0]))
        por_frase = np.stack([prob[:, a:b].max(1) if b > a else np.zeros(len(prob)) for a, b in tramos[:len(grupo)]], 1)
        score = por_frase.max(1)
        cual = por_frase.argmax(1)
        for q in np.nonzero(score > umbral)[0]:
            cx, cy, bw, bh = boxes[0][q] * np.array([w, h, w, h], np.float32)       # relativas a la imagen (sin el relleno)
            out.append({"nombre": grupo[cual[q]], "caja": [float(np.clip(cx - bw / 2, 0, w)), float(np.clip(cy - bh / 2, 0, h)),
                                                           float(np.clip(cx + bw / 2, 0, w)), float(np.clip(cy + bh / 2, 0, h))], "puntaje": float(score[q])})
    out.sort(key=lambda d: -d["puntaje"])
    return _sin_duplicados(out)


def _grupos(xs: list, n: int):
    for i in range(0, len(xs), n):
        yield xs[i:i + n]


def _sin_duplicados(cajas: list, umbral: float = 0.6) -> list:
    fin = []
    for c in cajas:
        if all(not (c["nombre"] == o["nombre"] and _iou(c["caja"], o["caja"]) > umbral) for o in fin):
            fin.append(c)
    return fin


def _iou(a, b):
    x0, y0 = max(a[0], b[0]), max(a[1], b[1])
    x1, y1 = min(a[2], b[2]), min(a[3], b[3])
    i = max(0.0, x1 - x0) * max(0.0, y1 - y0)
    u = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - i
    return i / u if u > 0 else 0.0
