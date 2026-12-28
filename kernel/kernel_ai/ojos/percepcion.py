"""Diferencia perceptual LPIPS con base SqueezeNet (Zhang et al. 2018): la que usa el juez para «se ve igual».

Los pesos de SqueezeNet se leen de la exportación ONNX de torchvision y los pesos lineales de LPIPS de su archivo oficial; ambos con huella."""
from __future__ import annotations

from functools import lru_cache

import numpy as np

from ..core.errors import UserError
from . import catalogo


def _varint(b, i):
    s = v = 0
    while True:
        c = b[i]
        i += 1
        v |= (c & 0x7F) << s
        if c < 0x80:
            return v, i
        s += 7


def _campos(b):
    i, n = 0, len(b)
    while i < n:
        k, i = _varint(b, i)
        f, w = k >> 3, k & 7
        if w == 0:
            v, i = _varint(b, i)
        elif w == 2:
            largo, i = _varint(b, i)
            v = b[i:i + largo]
            i += largo
        elif w == 5:
            v = b[i:i + 4]
            i += 4
        elif w == 1:
            v = b[i:i + 8]
            i += 8
        else:
            raise ValueError("protobuf inesperado")
        yield f, w, v


def pesos_onnx(ruta) -> dict:
    """Los inicializadores float32 de un ONNX (lectura mínima del protobuf, sin la biblioteca `onnx`)."""
    m = memoryview(open(ruta, "rb").read())
    grafo = next(v for f, w, v in _campos(m) if f == 7)
    out = {}
    for f, _w, v in _campos(grafo):
        if f != 5:
            continue
        dims, nombre, datos = [], None, None
        for g, wt, x in _campos(v):
            if g == 1:
                if wt == 0:
                    dims.append(x)
                else:
                    j = 0
                    while j < len(x):
                        d, j = _varint(x, j)
                        dims.append(d)
            elif g == 8:
                nombre = bytes(x).decode()
            elif g in (9, 4):
                datos = np.frombuffer(bytes(x), "<f4")
        if nombre and datos is not None and int(np.prod(dims)) == datos.size:
            out[nombre] = datos.reshape(dims).copy()
    return out


@lru_cache(maxsize=1)
def _redes():
    try:
        import torch
    except ImportError as e:
        raise UserError("LPIPS necesita PyTorch: en este equipo no se puede medir (el juez lo informa como «no medido»)") from e
    if not catalogo.presente("percepcion") or any(v != "ok" for v in catalogo.verificar("percepcion").values()):
        raise UserError("faltan los pesos de la medida perceptual: `kernel ojos descargar percepcion`")
    w = {k: torch.from_numpy(v) for k, v in pesos_onnx(catalogo.ruta("percepcion", "squeezenet1_1.onnx")).items()}
    # formato antiguo de PyTorch: hay que dejar que lo lea completo; recién se comprobó su huella SHA-256 (arriba), así que es el archivo oficial
    lin = torch.load(catalogo.ruta("percepcion", "lpips_squeeze.pth"), map_location="cpu", weights_only=False)
    lin = [lin[f"lin{i}.model.1.weight"] for i in range(7)]
    return torch, w, lin


def _rasgos(torch, w, x):
    F = torch.nn.functional

    def conv(t, nombre, pad=0, stride=1):
        return F.conv2d(t, w[nombre + ".weight"], w[nombre + ".bias"], stride=stride, padding=pad)

    def fire(t, i):
        s = F.relu(conv(t, f"features.{i}.squeeze"))
        return torch.cat([F.relu(conv(s, f"features.{i}.expand1x1")), F.relu(conv(s, f"features.{i}.expand3x3", pad=1))], 1)

    def mp(t):
        return F.max_pool2d(t, 3, 2, ceil_mode=True)

    h1 = F.relu(conv(x, "features.0", stride=2))
    h2 = fire(fire(mp(h1), 3), 4)
    h3 = fire(fire(mp(h2), 6), 7)
    h4 = fire(mp(h3), 9)
    h5 = fire(h4, 10)
    h6 = fire(h5, 11)
    h7 = fire(h6, 12)
    return [h1, h2, h3, h4, h5, h6, h7]


def lpips(a, b) -> float:
    """a, b: RGB H×W×3 uint8 o float [0,1] del mismo tamaño. 0 = perceptualmente iguales."""
    a = np.asarray(a)
    b = np.asarray(b)
    if a.shape != b.shape:
        raise UserError("para comparar, las dos imágenes tienen que medir lo mismo")
    if np.array_equal(a, b):
        return 0.0
    torch, w, lin = _redes()

    def t(x):
        x = x.astype(np.float32) / (255.0 if x.dtype == np.uint8 else 1.0)
        if min(x.shape[:2]) < 64:                                   # la red necesita un mínimo de píxeles
            import cv2
            k = int(np.ceil(64 / min(x.shape[:2])))
            x = cv2.resize(x, (x.shape[1] * k, x.shape[0] * k), interpolation=cv2.INTER_NEAREST)
        t_ = torch.from_numpy(np.ascontiguousarray(x.transpose(2, 0, 1)))[None] * 2.0 - 1.0
        desplazamiento = torch.tensor([-0.030, -0.088, -0.188]).view(1, 3, 1, 1)
        escala = torch.tensor([0.458, 0.448, 0.450]).view(1, 3, 1, 1)
        return (t_ - desplazamiento) / escala

    with torch.no_grad():
        total = 0.0
        for fa, fb, peso in zip(_rasgos(torch, w, t(a)), _rasgos(torch, w, t(b)), lin):
            na = fa / (fa.pow(2).sum(1, keepdim=True).sqrt() + 1e-10)
            nb = fb / (fb.pow(2).sum(1, keepdim=True).sqrt() + 1e-10)
            total += float(torch.nn.functional.conv2d((na - nb) ** 2, peso).mean())
    return total
