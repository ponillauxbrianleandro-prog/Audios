"""Ejecutor mínimo de grafos ONNX en NumPy (solo las operaciones que usan U²-Netp, MoveNet y las tres redes de cara de MediaPipe).

Los modelos se guardan convertidos en un `.npz` (ver `tools/convert_onnx.py`): pesos + la clave `__graph__` con los nodos en JSON. Así no hace
falta `onnx` ni `onnxruntime` para usarlos (Android no tiene esas ruedas). Disposición de datos: la de ONNX (NCHW)."""
from __future__ import annotations

import json
import math
import threading
from pathlib import Path

import numpy as np

MODELS = Path(__file__).resolve().parent.parent / "models"
_CAST = {1: np.float32, 2: np.uint8, 3: np.int8, 6: np.int32, 7: np.int64, 9: np.bool_, 10: np.float16, 11: np.float64}


class OnnxLite:
    """Un grafo cargado. `run({nombre: matriz})` devuelve {nombre_de_salida: matriz}."""

    def __init__(self, path: Path):
        with np.load(str(path), allow_pickle=False) as z:
            g = json.loads(str(z["__graph__"]))
            self.consts = {}
            for name, key in g["weights"].items():
                a = z[key]
                self.consts[name] = a.astype(np.float32) if a.dtype == np.float16 else a
        self.nodes, self.inputs, self.outputs = g["nodes"], g["inputs"], g["outputs"]
        # cuántas veces falta usar cada valor intermedio: se libera apenas deja de hacer falta (memoria en el teléfono)
        self._uses: dict[str, int] = {}
        for n in self.nodes:
            for i in n["in"]:
                if i:
                    self._uses[i] = self._uses.get(i, 0) + 1

    def run(self, feeds: dict, check=None) -> dict:
        vals = dict(self.consts)
        vals.update(feeds)
        uses = dict(self._uses)
        keep = set(self.outputs) | set(self.consts)
        for k, n in enumerate(self.nodes):
            if check is not None and k % 16 == 0:
                check()
            args = [vals[i] if i else None for i in n["in"]]
            out = _OPS[n["op"]](args, n.get("attr", {}))
            for name, v in zip(n["out"], out):
                vals[name] = v
            for i in n["in"]:
                if i:
                    uses[i] -= 1
                    if uses[i] == 0 and i not in keep:
                        vals.pop(i, None)
        return {o: vals[o] for o in self.outputs}


_cache: dict[str, OnnxLite] = {}
_lock = threading.Lock()


def load(name: str) -> OnnxLite:
    """Modelo de `kernel_ai/models/<name>.npz` (se carga una vez)."""
    with _lock:
        if name not in _cache:
            _cache[name] = OnnxLite(MODELS / f"{name}.npz")
        return _cache[name]


def available(name: str) -> bool:
    return (MODELS / f"{name}.npz").is_file()


# ------------------------------------------------------------------------------------------ operaciones
def _conv(args, a):
    x, w = args[0], args[1]
    b = args[2] if len(args) > 2 else None
    group = a.get("group", 1)
    kh, kw = a.get("kernel_shape", list(w.shape[2:]))
    sh, sw = a.get("strides", [1, 1])
    dh, dw = a.get("dilations", [1, 1])
    pt, pl, pb, pr = a.get("pads", [0, 0, 0, 0])
    n, cin, h, wdt = x.shape
    cout = w.shape[0]
    oh = (h + pt + pb - dh * (kh - 1) - 1) // sh + 1
    ow = (wdt + pl + pr - dw * (kw - 1) - 1) // sw + 1
    out = np.empty((n, cout, oh, ow), np.float32)
    for bi in range(n):
        xp = np.pad(x[bi], ((0, 0), (pt, pb), (pl, pr))) if (pt or pl or pb or pr) else x[bi]
        if group == 1:
            acc = np.zeros((cout, oh * ow), np.float32)
            for i in range(kh):
                for j in range(kw):
                    patch = xp[:, i * dh: i * dh + (oh - 1) * sh + 1: sh, j * dw: j * dw + (ow - 1) * sw + 1: sw]
                    acc += w[:, :, i, j] @ patch.reshape(cin, -1)
            out[bi] = acc.reshape(cout, oh, ow)
        elif group == cin == cout:                           # por canal (depthwise)
            acc = np.zeros((cin, oh, ow), np.float32)
            for i in range(kh):
                for j in range(kw):
                    patch = xp[:, i * dh: i * dh + (oh - 1) * sh + 1: sh, j * dw: j * dw + (ow - 1) * sw + 1: sw]
                    acc += w[:, 0, i, j][:, None, None] * patch
            out[bi] = acc
        else:
            raise ValueError(f"convolución con {group} grupos no soportada")
    if b is not None:
        out += b[None, :, None, None]
    return [out]


def _maxpool(args, a):
    x = args[0]
    kh, kw = a["kernel_shape"]
    sh, sw = a.get("strides", [kh, kw])
    pads = a.get("pads", [0, 0, 0, 0])
    if any(pads) or (kh, kw) != (sh, sw):
        raise ValueError("MaxPool solo sin relleno y con paso igual al tamaño")
    n, c, h, w = x.shape
    ceil = a.get("ceil_mode", 0)
    oh = int(math.ceil((h - kh) / sh)) + 1 if ceil else (h - kh) // sh + 1
    ow = int(math.ceil((w - kw) / sw)) + 1 if ceil else (w - kw) // sw + 1
    ph, pw = max(0, oh * sh - h), max(0, ow * sw - w)
    if ph or pw:
        x = np.pad(x, ((0, 0), (0, 0), (0, ph), (0, pw)), constant_values=-np.inf)
    x = x[:, :, :oh * sh, :ow * sw]
    return [x.reshape(n, c, oh, sh, ow, sw).max(axis=(3, 5))]


def _resize(args, a):
    x = args[0]
    scales = args[2] if len(args) > 2 else None
    sizes = args[3] if len(args) > 3 else None
    n, c, h, w = x.shape
    if sizes is not None and sizes.size:
        oh, ow = int(sizes[2]), int(sizes[3])
    else:
        oh, ow = int(math.floor(h * float(scales[2]))), int(math.floor(w * float(scales[3])))
    mode = a.get("coordinate_transformation_mode", "half_pixel")
    if a.get("mode", "nearest") != "linear":
        yi = np.minimum(h - 1, (np.arange(oh) * h) // oh)
        xi = np.minimum(w - 1, (np.arange(ow) * w) // ow)
        return [x[:, :, yi][:, :, :, xi]]

    def coords(out_len, in_len):
        s = out_len / in_len
        o = np.arange(out_len, dtype=np.float32)
        if mode in ("half_pixel", "pytorch_half_pixel"):
            src = (o + 0.5) / s - 0.5
            if mode == "pytorch_half_pixel" and out_len == 1:
                src = np.zeros_like(o)
        elif mode == "align_corners":
            src = o * (in_len - 1) / max(1, out_len - 1)
        else:
            src = o / s
        src = np.clip(src, 0, in_len - 1)
        i0 = np.floor(src).astype(np.int64)
        i1 = np.minimum(i0 + 1, in_len - 1)
        return i0, i1, (src - i0).astype(np.float32)

    y0, y1, fy = coords(oh, h)
    x0, x1, fx = coords(ow, w)
    rows = x[:, :, y0] * (1 - fy)[None, None, :, None] + x[:, :, y1] * fy[None, None, :, None]
    return [rows[:, :, :, x0] * (1 - fx)[None, None, None] + rows[:, :, :, x1] * fx[None, None, None]]


def _slice(args, a):
    data, starts, ends = args[0], args[1], args[2]
    axes = args[3] if len(args) > 3 and args[3] is not None else np.arange(len(starts))
    steps = args[4] if len(args) > 4 and args[4] is not None else np.ones(len(starts), np.int64)
    idx = [slice(None)] * data.ndim
    for s, e, ax, st in zip(starts.tolist(), ends.tolist(), axes.tolist(), steps.tolist()):
        idx[ax] = slice(s, None if e > 2**31 else e, st)
    return [data[tuple(idx)]]


def _reshape(args, a):
    x, shape = args[0], [int(v) for v in args[1].tolist()]
    shape = [x.shape[i] if v == 0 else v for i, v in enumerate(shape)]
    return [x.reshape(shape)]


def _split(args, a):
    x = args[0]
    axis = a.get("axis", 0)
    parts = a.get("split") or ([x.shape[axis] // a["_noutputs"]] * a["_noutputs"])
    return np.split(x, np.cumsum(parts)[:-1], axis=axis)


def _gather_nd(args, a):
    data, idx = args[0], args[1]
    k = idx.shape[-1]
    return [data[tuple(np.moveaxis(idx.reshape(-1, k), -1, 0))].reshape(idx.shape[:-1] + data.shape[k:])]


def _batchnorm(args, a):
    x, scale, bias, mean, var = args[:5]
    shape = (1, -1) + (1,) * (x.ndim - 2)
    return [(x - mean.reshape(shape)) / np.sqrt(var.reshape(shape) + a.get("epsilon", 1e-5)) * scale.reshape(shape) + bias.reshape(shape)]


def _clip(args, a):
    lo = float(args[1]) if len(args) > 1 and args[1] is not None else a.get("min", -np.inf)
    hi = float(args[2]) if len(args) > 2 and args[2] is not None else a.get("max", np.inf)
    return [np.clip(args[0], lo, hi)]


def _div(args, a):
    x, y = args[0], args[1]
    if x.dtype.kind in "iu" and y.dtype.kind in "iu":          # división entera de ONNX: trunca hacia cero (se usa para índices)
        q = x // y
        return [(q + ((q * y != x) & ((x < 0) != (y < 0)))).astype(x.dtype)]
    return [x / y]


def _sigmoid(args, a):
    return [1.0 / (1.0 + np.exp(-np.clip(args[0], -60, 60)))]


def _prelu(args, a):
    x, alfa = args[0], args[1]
    return [np.where(x < 0, x * alfa, x)]


def _pad(args, a):
    p = a["pads"]
    k = len(p) // 2
    return [np.pad(args[0], [(int(p[i]), int(p[i + k])) for i in range(k)], constant_values=a.get("value", 0))]


def _argmax(args, a):
    r = np.argmax(args[0], axis=a.get("axis", 0))
    if a.get("keepdims", 1):
        r = np.expand_dims(r, a.get("axis", 0))
    return [r.astype(np.int64)]


_OPS = {
    "Conv": _conv,
    "MaxPool": _maxpool,
    "Resize": _resize,
    "Relu": lambda x, a: [np.maximum(x[0], 0)],
    "Add": lambda x, a: [x[0] + x[1]],
    "Sub": lambda x, a: [x[0] - x[1]],
    "Mul": lambda x, a: [x[0] * x[1]],
    "Div": _div,
    "Pow": lambda x, a: [np.power(x[0], x[1])],
    "Sqrt": lambda x, a: [np.sqrt(np.maximum(x[0], 0))],
    "Sigmoid": _sigmoid,
    "Clip": _clip,
    "Concat": lambda x, a: [np.concatenate(x, axis=a["axis"])],
    "Shape": lambda x, a: [np.array(x[0].shape, np.int64)],
    "Gather": lambda x, a: [np.take(x[0], x[1], axis=a.get("axis", 0))],
    "GatherND": _gather_nd,
    "Unsqueeze": lambda x, a: [np.expand_dims(x[0], tuple(a["axes"]))],
    "Squeeze": lambda x, a: [np.squeeze(x[0], axis=tuple(a["axes"]) if a.get("axes") else None)],
    "Slice": _slice,
    "Cast": lambda x, a: [x[0].astype(_CAST[a["to"]])],
    "Constant": lambda x, a: [a["value"]],
    "Reshape": _reshape,
    "Transpose": lambda x, a: [np.transpose(x[0], a["perm"])],
    "Split": _split,
    "ArgMax": _argmax,
    "BatchNormalization": _batchnorm,
    "PRelu": _prelu,
    "Pad": _pad,
    "Neg": lambda x, a: [-x[0]],
    "Rsqrt": lambda x, a: [1.0 / np.sqrt(np.maximum(x[0], 1e-20))],
    "SquaredDifference": lambda x, a: [np.square(x[0] - x[1])],
    "ReduceMean": lambda x, a: [x[0].mean(axis=tuple(a["axes"]), keepdims=bool(a.get("keepdims", 1)))],
    "ReduceSum": lambda x, a: [x[0].sum(axis=tuple(a["axes"]), keepdims=bool(a.get("keepdims", 1)))],
}
