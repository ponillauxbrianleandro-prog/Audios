"""Guardar y cargar la escena 3D (arreglos en .npz, texturas en PNG, cámara y esqueleto en JSON): portable, sin ejecutar nada al leer."""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image

from ...core.jsonio import read_json, write_json
from . import raster as R
from .construir import Escena


def guardar(esc: Escena, carpeta) -> Path:
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    datos, mallas = {}, []
    texturas: dict = {}
    for i, m in enumerate(esc.mallas):
        datos[f"V{i}"] = m.V.astype(np.float32)
        datos[f"F{i}"] = m.F.astype(np.int32)
        datos[f"UV{i}"] = m.UV.astype(np.float32)
        clave = id(m.tex)
        if clave not in texturas:
            texturas[clave] = f"tex_{len(texturas)}.png"
            Image.fromarray(m.tex, "RGBA").save(carpeta / texturas[clave])
        info = {"nombre": m.nombre, "textura": texturas[clave], **{k: v for k, v in m.extra.items() if k not in ("bi", "bw", "nucleo", "prestado")}}
        if "nucleo" in m.extra:
            datos[f"NU{i}"] = m.extra["nucleo"]
        if "prestado" in m.extra:
            datos[f"PR{i}"] = m.extra["prestado"]
        if "bi" in m.extra:
            datos[f"BI{i}"], datos[f"BW{i}"] = m.extra["bi"].astype(np.int16), m.extra["bw"].astype(np.float32)
        mallas.append(info)
    datos["huesos_cabeza"], datos["huesos_cola"] = esc.huesos["cabeza"].astype(np.float32), esc.huesos["cola"].astype(np.float32)
    np.savez_compressed(carpeta / "escena.npz", **datos)
    write_json(carpeta / "escena.json", {"camara": esc.cam.a_dict(), "mallas": mallas, "huesos": esc.huesos["nombres"], "padre": esc.huesos["padre"],
                                         "informe": esc.informe})
    return carpeta / "escena.json"


def cargar(carpeta) -> Escena:
    carpeta = Path(carpeta)
    meta = read_json(carpeta / "escena.json")
    mallas, texturas = [], {}
    with np.load(carpeta / "escena.npz", allow_pickle=False) as z:
        for i, info in enumerate(meta["mallas"]):
            t = info["textura"]
            if t not in texturas:
                with Image.open(carpeta / Path(t).name) as im:
                    texturas[t] = np.asarray(im.convert("RGBA"))
            extra = {k: v for k, v in info.items() if k not in ("nombre", "textura")}
            if f"NU{i}" in z.files:
                extra["nucleo"] = z[f"NU{i}"]
            if f"PR{i}" in z.files:
                extra["prestado"] = z[f"PR{i}"]
            if f"BI{i}" in z.files:
                extra["bi"], extra["bw"] = z[f"BI{i}"].astype(np.int32), z[f"BW{i}"]
            mallas.append(R.Malla(z[f"V{i}"].astype(np.float64), z[f"F{i}"].astype(np.int64), z[f"UV{i}"].astype(np.float64), texturas[t], info["nombre"], extra))
        huesos = {"nombres": meta["huesos"], "padre": meta["padre"], "cabeza": z["huesos_cabeza"].astype(np.float64), "cola": z["huesos_cola"].astype(np.float64)}
    return Escena(R.Camara.de_dict(meta["camara"]), mallas, huesos, meta.get("informe", {}))
