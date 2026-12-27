#!/usr/bin/env python3
"""Convierte un modelo .onnx al formato de `kernel_ai/nn/onnxlite.py` (solo para desarrollar: pide `pip install onnx`).

    python tools/convert_onnx.py u2netp.onnx kernel_ai/models/u2netp.npz --origen URL --licencia Apache-2.0

Los pesos se guardan tal cual (float32). Con `--mitad` quedan en float16: la mitad de tamaño, pero el recorte de U²-Netp cambió en 0,3 % de los
píxeles en la prueba de paridad, así que no se usa para los modelos incluidos."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import onnx
from onnx import numpy_helper


def attr_value(a):
    if a.type == onnx.AttributeProto.FLOAT:
        return a.f
    if a.type == onnx.AttributeProto.INT:
        return a.i
    if a.type == onnx.AttributeProto.STRING:
        return a.s.decode()
    if a.type == onnx.AttributeProto.INTS:
        return list(a.ints)
    if a.type == onnx.AttributeProto.FLOATS:
        return list(a.floats)
    raise ValueError(f"atributo no soportado: {a.name} ({a.type})")


def convert(src: Path, dst: Path, origin: str, license_: str, half: bool = False):
    model = onnx.load(str(src))
    g = model.graph
    arrays: dict[str, np.ndarray] = {}
    weights: dict[str, str] = {}

    def put(name: str, value: np.ndarray):
        key = f"w{len(arrays)}"
        if half and value.dtype in (np.float32, np.float64) and value.size > 64:
            value = value.astype(np.float16)
        arrays[key] = value
        weights[name] = key

    for init in g.initializer:
        put(init.name, numpy_helper.to_array(init))
    nodes = []
    for n in g.node:
        attrs = {}
        if n.op_type == "Constant":
            value = next(numpy_helper.to_array(a.t) for a in n.attribute if a.name == "value")
            put(n.output[0], value)
            continue
        for a in n.attribute:
            attrs[a.name] = attr_value(a)
        if n.op_type == "Split" and "split" not in attrs:
            attrs["_noutputs"] = len(n.output)
        nodes.append({"op": n.op_type, "in": list(n.input), "out": list(n.output), "attr": attrs})
    inits = {i.name for i in g.initializer}
    meta = {"nodes": nodes, "weights": weights, "inputs": [i.name for i in g.input if i.name not in inits], "outputs": [o.name for o in g.output],
            "origin": origin, "license": license_, "source_sha256": hashlib.sha256(src.read_bytes()).hexdigest()}
    dst.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(str(dst), __graph__=np.array(json.dumps(meta)), **arrays)
    print(f"{dst}: {dst.stat().st_size / 1e6:.2f} MB, {len(nodes)} nodos, {len(arrays)} matrices")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("src", type=Path)
    ap.add_argument("dst", type=Path)
    ap.add_argument("--origen", default="")
    ap.add_argument("--licencia", default="")
    ap.add_argument("--mitad", action="store_true", help="guardar en float16")
    args = ap.parse_args()
    convert(args.src, args.dst, args.origen, args.licencia, args.mitad)
