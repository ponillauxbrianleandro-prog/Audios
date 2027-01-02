#!/usr/bin/env python3
"""Arma `kernel_ai/pro3d/data/cuerpos_cc0.npz`: las formas de cuerpo ADULTO (hombre y mujer, joven y mayor, músculo y peso) que se suman a la anatomía.

    python tools/make_cuerpos.py /ruta/al/clon/makehuman      (https://github.com/makehumancommunity/makehuman, commit a8bc2d5; datos CC0 1.0, no se usa su código)

Cada forma es un delta sobre la «mujer joven» de `anatomia_cc0.npz`, en int16 con su escala. Van también los vértices de las articulaciones, para mover el esqueleto con el cuerpo.
Las formas de bebé y de niño de MakeHuman NO se incluyen: los personajes son adultos."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

N = 19158


def main(root: str) -> None:
    data = Path(root) / "makehuman" / "data"

    def t(nombre: str) -> np.ndarray:
        d = np.zeros((N, 3))
        for ln in open(data / "targets" / "macrodetails" / f"{nombre}.target", encoding="utf-8"):
            if ln.strip() and not ln.startswith("#"):
                p = ln.split()
                d[int(p[0])] = [float(x) for x in p[1:4]]
        return d

    mujer = t("caucasian-female-young") + 0.45 * t("universal-female-young-averagemuscle-minweight")          # la base de `anatomia_cc0.npz`
    formas = {
        "hombre": t("caucasian-male-young") - mujer,                                                          # hombre joven de contextura media
        "mujer_media": t("caucasian-female-young") - mujer,
        "mujer_mayor": t("caucasian-female-old") - t("caucasian-female-young"), "hombre_mayor": t("caucasian-male-old") - t("caucasian-male-young"),
        "mujer_musculo": t("universal-female-young-maxmuscle-averageweight"), "hombre_musculo": t("universal-male-young-maxmuscle-averageweight"),
        "mujer_blanda": t("universal-female-young-minmuscle-averageweight"), "hombre_blando": t("universal-male-young-minmuscle-averageweight"),
        "mujer_peso": t("universal-female-young-averagemuscle-maxweight"), "hombre_peso": t("universal-male-young-averagemuscle-maxweight"),
        "mujer_flaca": t("universal-female-young-averagemuscle-minweight"), "hombre_flaco": t("universal-male-young-averagemuscle-minweight"),
    }
    sk = json.load(open(data / "rigs" / "default.mhskel", encoding="utf-8"))
    bones, orden, pend = sk["bones"], [], dict(sk["bones"])
    while pend:
        for n in list(pend):
            if pend[n]["parent"] is None or pend[n]["parent"] in orden:
                orden.append(n)
                del pend[n]
    out = {"nombres": np.array(list(formas)), "huesos": np.array(orden)}
    for cual in ("head", "tail"):
        listas = [sk["joints"][bones[n][cual]] for n in orden]
        out[cual + "_n"] = np.array([len(x) for x in listas], np.int16)
        out[cual + "_i"] = np.array([i for x in listas for i in x], np.int32)
    for nombre, d in formas.items():
        ids = np.flatnonzero(np.abs(d).max(1) > 5e-4)
        escala = float(np.abs(d).max()) / 32767
        out[nombre + "_i"], out[nombre + "_d"], out[nombre + "_e"] = ids.astype(np.uint16), np.round(d[ids] / escala).astype(np.int16), np.float32(escala)
    dest = Path(__file__).resolve().parents[1] / "kernel_ai" / "pro3d" / "data" / "cuerpos_cc0.npz"
    np.savez_compressed(dest, **out)
    print(dest, round(dest.stat().st_size / 1e6, 2), "MB", {k: int(len(out[k + "_i"])) for k in formas})


if __name__ == "__main__":
    main(sys.argv[1])
