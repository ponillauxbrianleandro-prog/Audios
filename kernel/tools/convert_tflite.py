#!/usr/bin/env python3
"""Convierte un modelo .tflite al formato de `kernel_ai/nn/onnxlite.py` (solo para desarrollar: pide `pip install tflite flatbuffers numpy`).

    python tools/convert_tflite.py face_landmarks_detector.tflite kernel_ai/models/cara_478.npz --origen URL --licencia Apache-2.0

TFLite trabaja en NHWC y el motor propio en NCHW: se lleva la cuenta de en qué disposición está cada valor y se trasponen solo los que hacen falta.
Los pesos que el archivo trae en float16 se guardan en float16 (es el mismo dato, sin pérdida)."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

_TIPOS = {0: np.float32, 1: np.float16, 2: np.int32, 3: np.uint8, 4: np.int64, 6: np.bool_, 9: np.int8}


def _nombres():
    import tflite
    return {v: k for k, v in vars(tflite.BuiltinOperator).items() if not k.startswith("_")}


class Conversor:
    def __init__(self, datos: bytes):
        import tflite
        self.t = tflite
        self.m = tflite.Model.GetRootAsModel(datos, 0)
        self.g = self.m.Subgraphs(0)
        self.ops = _nombres()
        self.nodos, self.pesos, self.matrices, self.const = [], {}, {}, {}
        self.nchw: dict[int, str] = {}                    # tensor -> nombre de su versión NCHW
        self.nhwc: dict[int, str] = {}
        self.n = 0

    # ---------------------------------------------------------------- utilidades
    def _nuevo(self, base="t") -> str:
        self.n += 1
        return f"{base}{self.n}"

    def _peso(self, valor: np.ndarray) -> str:
        nombre, clave = self._nuevo("k"), f"w{len(self.matrices)}"
        self.matrices[clave] = valor
        self.pesos[nombre] = clave
        return nombre

    def _nodo(self, op, entradas, attr=None, salida=None) -> str:
        salida = salida or self._nuevo()
        self.nodos.append({"op": op, "in": list(entradas), "out": [salida], "attr": attr or {}})
        return salida

    def tensor(self, i) -> tuple:
        t = self.g.Tensors(int(i))
        forma = [int(x) for x in np.atleast_1d(t.ShapeAsNumpy())] if t.ShapeLength() else []
        return t, forma

    def constante(self, i):
        """La matriz de un tensor fijo, o None si se calcula."""
        if i in self.const:
            return self.const[i]
        t, forma = self.tensor(i)
        b = self.m.Buffers(t.Buffer())
        if b is None or b.DataLength() == 0:
            return None
        return np.frombuffer(b.DataAsNumpy().tobytes(), _TIPOS[t.Type()]).reshape(forma).copy()

    def leer(self, i, disposicion="nhwc") -> str:
        i = int(i)
        c = self.constante(i)
        if c is not None:
            if disposicion == "nchw":
                c = c.reshape((1,) * (4 - c.ndim) + c.shape).transpose(0, 3, 1, 2) if c.ndim <= 4 else c
            return self._peso(c)
        propio, otro = (self.nchw, self.nhwc) if disposicion == "nchw" else (self.nhwc, self.nchw)
        if i not in propio:
            perm = [0, 3, 1, 2] if disposicion == "nchw" else [0, 2, 3, 1]
            propio[i] = self._nodo("Transpose", [otro[i]], {"perm": perm})
        return propio[i]

    def _activar(self, nombre: str, codigo: int) -> str:
        if codigo == 0:
            return nombre
        if codigo == 1:
            return self._nodo("Relu", [nombre])
        if codigo == 3:
            return self._nodo("Clip", [nombre, self._peso(np.float32(0)), self._peso(np.float32(6))])
        raise ValueError(f"activación {codigo} no soportada")

    @staticmethod
    def _relleno(modo, entrada, k, paso, dil):
        if modo == 1:                                     # VALID
            return 0, 0
        salida = -(-entrada // paso)
        total = max((salida - 1) * paso + (k - 1) * dil + 1 - entrada, 0)
        return total // 2, total - total // 2

    # ---------------------------------------------------------------- operaciones
    def convertir(self) -> dict:
        entradas = [int(x) for x in self.g.InputsAsNumpy()]
        for i in entradas:
            self.nhwc[i] = f"entrada{i}"
        for k in range(self.g.OperatorsLength()):
            o = self.g.Operators(k)
            oc = self.m.OperatorCodes(o.OpcodeIndex())
            nombre = self.ops[max(oc.BuiltinCode(), oc.DeprecatedBuiltinCode())]
            f = getattr(self, "op_" + nombre, None)
            if f is None:
                raise ValueError(f"operación {nombre} no soportada")
            f(o, [int(x) for x in np.atleast_1d(o.InputsAsNumpy())], int(np.atleast_1d(o.OutputsAsNumpy())[0]))
        salidas = [self.leer(int(i)) for i in self.g.OutputsAsNumpy()]
        return {"nodes": self.nodos, "weights": self.pesos, "inputs": [self.nhwc[i] for i in entradas], "outputs": salidas}

    def _opciones(self, o, clase):
        op = clase()
        t = o.BuiltinOptions()
        op.Init(t.Bytes, t.Pos)
        return op

    def op_DEQUANTIZE(self, o, e, s):
        c = self.constante(e[0])
        if c is None:
            raise ValueError("solo se descuantizan constantes float16")
        self.const[s] = c                                  # el motor pasa float16 a float32 al cargar

    def _conv(self, e, s, op, w, b, grupos):
        """w ya viene en OIHW."""
        _, fe = self.tensor(e)
        kh, kw = w.shape[2:]
        dh, dw = op.DilationHFactor(), op.DilationWFactor()
        pt, pb = self._relleno(op.Padding(), fe[1], kh, op.StrideH(), dh)
        pl, pr = self._relleno(op.Padding(), fe[2], kw, op.StrideW(), dw)
        ent = [self.leer(e, "nchw"), self._peso(w)] + ([self._peso(b)] if b is not None else [])
        r = self._nodo("Conv", ent, {"group": grupos, "kernel_shape": [kh, kw], "strides": [op.StrideH(), op.StrideW()], "dilations": [dh, dw], "pads": [pt, pl, pb, pr]})
        self.nchw[s] = self._activar(r, op.FusedActivationFunction())

    def op_CONV_2D(self, o, e, s):
        w = self.constante(e[1]).transpose(0, 3, 1, 2)      # OHWI -> OIHW
        self._conv(e[0], s, self._opciones(o, self.t.Conv2DOptions), w, self.constante(e[2]) if len(e) > 2 and e[2] >= 0 else None, 1)

    def op_DEPTHWISE_CONV_2D(self, o, e, s):
        op = self._opciones(o, self.t.DepthwiseConv2DOptions)
        if op.DepthMultiplier() != 1:
            raise ValueError("multiplicador de profundidad distinto de 1")
        w = self.constante(e[1]).transpose(3, 0, 1, 2)      # 1HWC -> C1HW
        self._conv(e[0], s, op, w, self.constante(e[2]) if len(e) > 2 and e[2] >= 0 else None, w.shape[0])

    def op_MAX_POOL_2D(self, o, e, s):
        op = self._opciones(o, self.t.Pool2DOptions)
        _, fe = self.tensor(e[0])
        k, p = [op.FilterHeight(), op.FilterWidth()], [op.StrideH(), op.StrideW()]
        if k != p or any(sum(self._relleno(op.Padding(), fe[1 + i], k[i], p[i], 1)) for i in (0, 1)):
            raise ValueError("MaxPool con relleno o paso distinto del tamaño")
        self.nchw[s] = self._activar(self._nodo("MaxPool", [self.leer(e[0], "nchw")], {"kernel_shape": k, "strides": p}), op.FusedActivationFunction())

    def _elemento(self, op, e, s, activacion=0):
        """Operación elemento a elemento: en NCHW si alguna entrada ya está así, si no en NHWC."""
        d = "nchw" if any(i in self.nchw and i not in self.nhwc for i in e) and len(self.tensor(s)[1]) == 4 else "nhwc"
        r = self._activar(self._nodo(op, [self.leer(i, d) for i in e]), activacion)
        (self.nchw if d == "nchw" else self.nhwc)[s] = r

    def op_PRELU(self, o, e, s):
        self._elemento("PRelu", e, s)

    def op_RELU(self, o, e, s):
        self._elemento("Relu", e, s)

    def op_LOGISTIC(self, o, e, s):
        self._elemento("Sigmoid", e, s)

    def op_SQRT(self, o, e, s):
        self._elemento("Sqrt", e, s)

    def op_RSQRT(self, o, e, s):
        self._elemento("Rsqrt", e, s)

    def op_NEG(self, o, e, s):
        self._elemento("Neg", e, s)

    def op_SQUARED_DIFFERENCE(self, o, e, s):
        self._elemento("SquaredDifference", e, s)

    def op_ADD(self, o, e, s):
        self._elemento("Add", e, s, self._opciones(o, self.t.AddOptions).FusedActivationFunction())

    def op_SUB(self, o, e, s):
        self._elemento("Sub", e, s, self._opciones(o, self.t.SubOptions).FusedActivationFunction())

    def op_MUL(self, o, e, s):
        self._elemento("Mul", e, s, self._opciones(o, self.t.MulOptions).FusedActivationFunction())

    def op_DIV(self, o, e, s):
        self._elemento("Div", e, s, self._opciones(o, self.t.DivOptions).FusedActivationFunction())

    def op_PAD(self, o, e, s):
        p = self.constante(e[1]).reshape(-1, 2).astype(np.int64)
        d = "nchw" if e[0] in self.nchw and len(p) == 4 else "nhwc"
        if d == "nchw":
            p = p[[0, 3, 1, 2]]
        (self.nchw if d == "nchw" else self.nhwc)[s] = self._nodo("Pad", [self.leer(e[0], d)], {"pads": p[:, 0].tolist() + p[:, 1].tolist()})

    def op_RESHAPE(self, o, e, s):
        self.nhwc[s] = self._nodo("Reshape", [self.leer(e[0]), self._peso(np.array(self.tensor(s)[1], np.int64))])

    def op_TRANSPOSE(self, o, e, s):
        self.nhwc[s] = self._nodo("Transpose", [self.leer(e[0])], {"perm": self.constante(e[1]).astype(int).tolist()})

    def op_CONCATENATION(self, o, e, s):
        op = self._opciones(o, self.t.ConcatenationOptions)
        eje = op.Axis()
        self.nhwc[s] = self._activar(self._nodo("Concat", [self.leer(i) for i in e], {"axis": eje}), op.FusedActivationFunction())

    def _reducir(self, op, o, e, s):
        r = self._opciones(o, self.t.ReducerOptions)
        self.nhwc[s] = self._nodo(op, [self.leer(e[0])], {"axes": np.atleast_1d(self.constante(e[1])).astype(int).tolist(), "keepdims": int(r.KeepDims())})

    def op_MEAN(self, o, e, s):
        self._reducir("ReduceMean", o, e, s)

    def op_SUM(self, o, e, s):
        self._reducir("ReduceSum", o, e, s)

    def op_STRIDED_SLICE(self, o, e, s):
        op = self._opciones(o, self.t.StridedSliceOptions)
        if op.EllipsisMask() or op.NewAxisMask():
            raise ValueError("rebanada con elipsis o eje nuevo")
        ini, fin, paso = (self.constante(i).astype(np.int64).copy() for i in e[1:4])
        _, fe = self.tensor(e[0])
        for k in range(len(ini)):
            if op.BeginMask() >> k & 1:
                ini[k] = 0
            if op.EndMask() >> k & 1:
                fin[k] = fe[k]
            if op.ShrinkAxisMask() >> k & 1:
                fin[k] = ini[k] + 1
        r = self._nodo("Slice", [self.leer(e[0]), self._peso(ini), self._peso(fin), self._peso(np.arange(len(ini))), self._peso(paso)])
        ejes = [k for k in range(len(ini)) if op.ShrinkAxisMask() >> k & 1]
        self.nhwc[s] = self._nodo("Squeeze", [r], {"axes": ejes}) if ejes else r


def convertir(origen: Path, destino: Path, url: str = "", licencia: str = "") -> dict:
    datos = Path(origen).read_bytes()
    c = Conversor(datos)
    g = c.convertir()
    g.update(origin=url, license=licencia, source_sha256=hashlib.sha256(datos).hexdigest())
    Path(destino).parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(str(destino), __graph__=np.array(json.dumps(g)), **c.matrices)
    print(f"{destino}: {Path(destino).stat().st_size / 1e6:.2f} MB, {len(g['nodes'])} nodos, {len(c.matrices)} matrices")
    return g


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("src", type=Path)
    ap.add_argument("dst", type=Path)
    ap.add_argument("--origen", default="")
    ap.add_argument("--licencia", default="")
    a = ap.parse_args()
    convertir(a.src, a.dst, a.origen, a.licencia)
