"""Arma `kernel_ai/pro3d/data/anatomia_cc0.npz` desde los DATOS CC0 de MakeHuman (malla base, targets, esqueleto y pesos). No usa ni copia su código (AGPL).
    python tools/make_anatomy.py /ruta/al/clon/makehuman
Licencia de los datos: CC0 1.0 (LICENSE.ASSETS.md del repositorio makehumancommunity/makehuman, commit a8bc2d5)."""
import json
import sys
from pathlib import Path

import numpy as np

GRUPOS = {"body": "body", "tights": "helper-tights", "skirt": "helper-skirt", "hair": "helper-hair", "eye_l": "helper-l-eye", "eye_r": "helper-r-eye",
          "lash_l": "helper-l-eyelashes-2", "lash_r": "helper-r-eyelashes-2", "teeth_up": "helper-upper-teeth", "teeth_lo": "helper-lower-teeth"}
# mujer joven: base femenina caucásica + un poco de peso mínimo (figura delgada)
# rasgos de la cara que se pueden graduar (un par decr/incr = un solo mando de -1 a 1; «l-»/«r-» juntos). Van como deltas dispersos.
MORPHS = {"ojo_grande": ("eyes/{s}-eye-scale-incr", "eyes/{s}-eye-scale-decr"), "ojo_abierto": ("eyes/{s}-eye-height2-incr", "eyes/{s}-eye-height2-decr"),
          "cara_redonda": ("head/head-round", None), "cara_ovalada": ("head/head-oval", None), "cara_triangulo": ("head/head-invertedtriangular", None),
          "cara_joven": ("head/head-age-decr", "head/head-age-incr"), "cara_llena": ("head/head-fat-incr", "head/head-fat-decr"),
          "menton_alto": ("chin/chin-height-incr", "chin/chin-height-decr"), "menton_ancho": ("chin/chin-width-incr", "chin/chin-width-decr"),
          "menton_salido": ("chin/chin-prominent-incr", "chin/chin-prominent-decr"),
          "nariz_punta": ("nose/nose-base-up", "nose/nose-base-down"), "nariz_curva": ("nose/nose-curve-concave", "nose/nose-curve-convex"),
          "boca_ancha": ("mouth/mouth-scale-horiz-incr", "mouth/mouth-scale-horiz-decr"), "labio_sup": ("mouth/mouth-upperlip-volume-incr", "mouth/mouth-upperlip-volume-decr"),
          "ojo_separado": ("eyes/{s}-eye-trans-out", "eyes/{s}-eye-trans-in"), "ojo_alto": ("eyes/{s}-eye-trans-up", "eyes/{s}-eye-trans-down"),
          "nariz_larga": ("nose/nose-scale-vert-incr", "nose/nose-scale-vert-decr"), "nariz_ancha": ("nose/nose-scale-horiz-incr", "nose/nose-scale-horiz-decr"),
          "cabeza_ancha": ("head/head-scale-horiz-incr", "head/head-scale-horiz-decr"), "cabeza_alta": ("head/head-scale-vert-incr", "head/head-scale-vert-decr"),
          "labio_inf": ("mouth/mouth-lowerlip-volume-incr", "mouth/mouth-lowerlip-volume-decr"), "boca_alta": ("mouth/mouth-trans-up", "mouth/mouth-trans-down")}
TARGETS = (("macrodetails/caucasian-female-young.target", 1.0), ("macrodetails/universal-female-young-averagemuscle-minweight.target", 0.45))


def main(root: str) -> None:
    data = Path(root) / "makehuman" / "data"
    V, VT, faces, fuv, g = [], [], {}, {}, None
    for ln in open(data / "3dobjs" / "base.obj", encoding="utf-8"):
        if ln.startswith("v "):
            V.append([float(t) for t in ln.split()[1:4]])
        elif ln.startswith("vt "):
            VT.append([float(t) for t in ln.split()[1:3]])
        elif ln.startswith("g "):
            g = ln.split()[1]
        elif ln.startswith("f "):
            idx = [p.split("/") for p in ln.split()[1:]]
            faces.setdefault(g, []).append([int(p[0]) - 1 for p in idx])
            fuv.setdefault(g, []).append([int(p[1]) - 1 for p in idx])
    V = np.array(V, np.float64)
    for name, k in TARGETS:
        for ln in open(data / "targets" / name, encoding="utf-8"):
            if ln.strip() and not ln.startswith("#"):
                p = ln.split()
                V[int(p[0])] += k * np.array([float(p[1]), float(p[2]), float(p[3])])
    morphs = {}
    for nombre, par in MORPHS.items():
        for signo, patron in zip(("mas", "menos"), par):
            if patron is None:
                continue
            d = {}
            for lado in (("l", "r") if "{s}" in patron else ("",)):
                for ln in open(data / "targets" / (patron.format(s=lado) + ".target"), encoding="utf-8"):
                    if ln.strip() and not ln.startswith("#"):
                        p = ln.split()
                        d[int(p[0])] = [float(p[1]), float(p[2]), float(p[3])]
            morphs[f"morph_{nombre}_{signo}_i"] = np.array(list(d), np.int32)
            morphs[f"morph_{nombre}_{signo}_d"] = np.array(list(d.values()), np.float32)
    sk = json.load(open(data / "rigs" / "default.mhskel", encoding="utf-8"))
    bones = sk["bones"]
    order, pend = [], dict(bones)
    while pend:                                                   # padres antes que hijos
        for n in list(pend):
            if pend[n]["parent"] is None or pend[n]["parent"] in order:
                order.append(n)
                del pend[n]
    pos = lambda j: V[sk["joints"][j]].mean(0)                    # noqa: E731
    head = np.array([pos(bones[n]["head"]) for n in order])
    tail = np.array([pos(bones[n]["tail"]) for n in order])
    parent = np.array([order.index(bones[n]["parent"]) if bones[n]["parent"] else -1 for n in order], np.int16)
    weights = json.load(open(data / "rigs" / "default_weights.mhw", encoding="utf-8"))["weights"]
    W = np.zeros((len(V), len(order)), np.float32)
    for n, lst in weights.items():
        if n in order:
            for i, w in lst:
                W[i, order.index(n)] = w
    bi = np.argsort(-W, axis=1)[:, :4]
    bw = np.take_along_axis(W, bi, 1)
    bw[bw.sum(1) < 1e-6, 0] = 1.0                                 # sin peso: al hueso raíz
    bw /= bw.sum(1, keepdims=True)
    out = {"V": V.astype(np.float32), "VT": np.array(VT, np.float32), "bones": np.array(order), "parent": parent, "head": head.astype(np.float32),
           "tail": tail.astype(np.float32), "bi": bi.astype(np.int16), "bw": bw.astype(np.float32)}
    out.update(morphs)
    for key, grp in GRUPOS.items():
        out["f_" + key] = np.array(faces[grp], np.int32)
        out["uv_" + key] = np.array(fuv[grp], np.int32)
    dest = Path(__file__).resolve().parents[1] / "kernel_ai" / "pro3d" / "data" / "anatomia_cc0.npz"
    np.savez_compressed(dest, **out)
    print(dest, round(dest.stat().st_size / 1e6, 2), "MB", len(V), "vértices", len(order), "huesos", {k: len(out["f_" + k]) for k in GRUPOS})


if __name__ == "__main__":
    main(sys.argv[1])
