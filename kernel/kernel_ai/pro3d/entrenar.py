"""Entrena una escena 3D con referencia decreciente (`learning/desvanecido.py`): luces, colores, pelo y revelado. Solo el `Jurado` ve la imagen."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from PIL import Image

from ..learning import desvanecido as D
from . import realista as R

COLORES = {"piel": 16, "labio": 16, "pelo": 16, "pelo_luz": 18, "vestido": 14, "cuello": 16, "pared": 12, "azulejo": 14, "acero": 18, "marco": 18, "loza": 16}
LUCES = {"principal": (500, 0, 8000), "contra": (350, 0, 6000), "relleno": (150, 0, 3000), "fondo": (350, 0, 6000), "ambiente": (0.12, 0, 2), "haz_energia": (180, 0, 4000), "exposicion": (0.15, -1.5, 1.5)}


MARGEN = 28
POSICIONES = {"principal_pos": (-13.0, 4.0, 9.0), "contra_pos": (10.0, 1.0, -3.5), "relleno_pos": (2.0, -3.0, 16.0)}


def perillas(escena: dict) -> list:
    escena.setdefault("material_observado", dict(escena["material"]))
    out = [D.Perilla(f"luz.{k}", p, a, b) for k, (p, a, b) in LUCES.items()]
    for k, p in COLORES.items():                                 # el color del material se OBSERVÓ: se afina cerca, no se inventa otro
        base = escena.get("material_observado", escena["material"])[k]       # el margen se mide SIEMPRE desde lo observado: reentrenar no corre el color
        for c in range(3):
            v = int(base[1 + 2 * c:3 + 2 * c], 16)
            out.append(D.Perilla(f"material.{k}#{c}", p * 0.6, max(0, v - MARGEN), min(255, v + MARGEN)))
    # las luces son de tonos creíbles (ningún canal casi apagado) y el entrenamiento también las MUEVE
    out += [D.Perilla(f"luz.{k}#{c}", 16, 110, 255) for k in ("principal_color", "relleno_color", "contra_color", "fondo_color", "haz_color") for c in range(3)]
    out += [D.Perilla(f"luz.{k}.{i}", 3.0, -22.0, 22.0, v) for k, pos in POSICIONES.items() for i, v in enumerate(pos)]
    if escena.get("pintura_pared"):                              # la franja de luz observada: cuánto brilla y de qué tono
        out += [D.Perilla("luz.mancha_fuerza", 0.2, 0.0, 4.0, 0.5)]
    out += [D.Perilla("luz.principal_tam", 2.0, 2.0, 16.0, 4.0)]
    for k in ("desde", "hasta"):
        out += [D.Perilla(f"luz.haz.{k}.{i}", 18, -200, 700) for i in (0, 1)]
    out += [D.Perilla("luz.haz.ancho", 0.35, 0.2, 5), D.Perilla("luz.haz.alto", 1.0, 0.5, 14), D.Perilla("luz.haz.giro", 9, -90, 180),
            D.Perilla("linea_del_pelo", 0.06, 0.4, 0.95, 0.62), D.Perilla("volumen_pelo", 0.03, 0.0, 0.25, 0.10), D.Perilla("raya_x", 0.1, -0.5, 0.6, 0.25)]
    out += [D.Perilla(f"grado.ganancia.{c}", 0.05, 0.8, 1.25) for c in range(3)] + [D.Perilla(f"grado.gamma.{c}", 0.06, 0.8, 1.25) for c in range(3)]
    out += [D.Perilla(f"grado.negro.{c}", 0.012, -0.05, 0.08) for c in range(3)] + [D.Perilla("grado.vineta", 0.1, 0.0, 1.0)]
    return out


class Taller:
    """Dibuja una escena. No conoce la referencia. El revelado no obliga a renderizar de nuevo."""

    def __init__(self, escena: dict, carpeta: Path, escala: float, muestras: int):
        self.carpeta, self.escala, self.muestras = carpeta, escala, muestras
        self.ajuste = R.preparar(escena)[2]
        self.cache: dict = {}

    def __call__(self, escena: dict) -> Image.Image:
        base = {k: v for k, v in escena.items() if k != "grado"}
        clave = hashlib.sha1(json.dumps(base, sort_keys=True).encode()).hexdigest()
        if clave not in self.cache:
            datos, s, _ = R.preparar(base, ajuste=self.ajuste)
            s["escala"], s["muestras"] = self.escala, self.muestras
            out = R.renderizar(datos, s, self.carpeta / "intento.png")
            with Image.open(out) as im:
                self.cache = {**dict(list(self.cache.items())[-8:]), clave: im.convert("RGB")}
        return R.graduar(self.cache[clave], escena.get("grado"))


NEUTRO = {"ganancia": [1.0, 1.0, 1.0], "gamma": [1.0, 1.0, 1.0], "negro": [0.0, 0.0, 0.0], "vineta": 0.0}


def zonas_de(escena: dict) -> dict:
    """Zonas que pesan más, sacadas de los puntos OBSERVADOS: la cara, las manos y la figura."""
    p = {k: (float(v[0]), float(v[1])) for k, v in escena.get("puntos", {}).items()}
    if not p:
        return {}
    xs, ys = [v[0] for v in p.values()], [v[1] for v in p.values()]
    w, h = escena["size"]

    def caja(nombres, margen):
        q = [p[n] for n in nombres if n in p]
        return (max(0, min(a for a, _ in q) - margen), max(0, min(b for _, b in q) - margen), min(w, max(a for a, _ in q) + margen), min(h, max(b for _, b in q) + margen)) if q else None

    out = {(max(0, min(xs) - 30), max(0, min(ys) - 20), min(w, max(xs) + 30), h): 2.0}
    for c, k in ((caja(("ojo_L", "ojo_R", "menton", "coronilla"), 18), 5.0), (caja(("nudillo_L", "nudillo_R"), 30), 3.0)):
        if c:
            out[c] = k
    return out


def entrenar(escena: dict, referencia, salida, *, siempre: int = 320, por_tramo: int = 45, escala: float = 0.5, muestras: int = 12, semilla: int = 0, muestras_final: int = 64, aviso=None) -> dict:
    """Escribe en `salida`: aprendido.json, curva.json, punto_de_control.json y final.png (sin la referencia)."""
    out = Path(salida)
    out.mkdir(parents=True, exist_ok=True)
    escena = json.loads(json.dumps(escena))
    escena.setdefault("grado", json.loads(json.dumps(NEUTRO)))
    with Image.open(referencia) as im:
        jurado = D.Jurado(im, zonas_de(escena))
    taller = Taller(escena, out, escala, muestras)
    r = D.entrenar(escena, perillas(escena), taller, jurado, siempre=siempre, por_tramo=por_tramo, semilla=semilla, guardar=out / "punto_de_control.json", aviso=aviso)
    (out / "aprendido.json").write_text(json.dumps(r["escena"], ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "curva.json").write_text(json.dumps({k: r[k] for k in ("historia", "error_inicial", "error_final", "consultas")}), encoding="utf-8")
    datos, s, _ = R.preparar(r["escena"], ajuste=taller.ajuste)
    s["muestras"] = muestras_final
    R.renderizar(datos, s, out / "final.png")
    return r
