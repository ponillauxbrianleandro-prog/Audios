"""Análisis por síntesis: ajustar rasgos, expresión, cabeza y cámara hasta que los puntos de la cara caigan donde caen en una referencia.

De la referencia solo entran NÚMEROS (68 puntos medidos por la red de pose); ningún píxel pasa al dibujo. Lo que ajusta queda escrito en la ficha, así que el
personaje se vuelve a dibujar sin la imagen. Dos vueltas: primero con los puntos de la anatomía; después se renderiza, se mide el render con la misma red y se
corrige el sesgo entre «punto de la malla» y «punto que ve la red»."""
from __future__ import annotations

import copy

import numpy as np
from scipy.optimize import least_squares

from ..pro3d import anatomia as A
from . import cuerpo, facs

# punto de la red (0..67, numeración iBUG) -> punto(s) de la anatomía; «_R» es el lado derecho del personaje (a la izquierda de la imagen)
PARES = ((8, "menton"), (36, "ojo_ext_R"), (39, "ojo_int_R"), (42, "ojo_int_L"), (45, "ojo_ext_L"), ((37, 38), "parpado_sup_R"), ((40, 41), "parpado_inf_R"),
         ((43, 44), "parpado_sup_L"), ((46, 47), "parpado_inf_L"), (30, "nariz"), (31, "aleta_R"), (35, "aleta_L"), (48, "comisura_R"), (54, "comisura_L"),
         (51, "labio_sup"), (57, "labio_inf"), (19, "ceja_R"), (24, "ceja_L"))
RASGOS = ("cara_joven", "cara_ovalada", "cara_redonda", "cara_triangulo", "cara_llena", "cabeza_alta", "cabeza_ancha", "boca_ancha", "boca_alta", "labio_sup", "labio_inf",
          "menton_alto", "menton_ancho", "menton_salido", "nariz_ancha", "nariz_larga", "ojo_grande", "ojo_abierto", "ojo_separado", "ojo_alto")
UNIDADES = ("AU1", "AU4", "AU5", "AU12", "AU15", "AU24", "AU25", "AU43")
HUESOS = (("neck01", 0), ("head", 0), ("head", 1), ("head", 2))
CAMARA = (("giro", 6.0, -35, 35), ("elevacion", 5.0, -15, 25), ("k", 176.0, 90, 330), ("cx", 0.0, -2, 2), ("baja", 0.40, -1.5, 2.0))
FOCAL = 85.0


def proyectar(P: np.ndarray, vista: dict) -> np.ndarray:
    """Puntos del modelo (dm, Y arriba, Z al frente) -> píxeles, con la misma cámara que `render.bpy`."""
    w, h = vista["size"]
    g, e = np.radians(vista["giro"]), np.radians(vista.get("elevacion", 0.0))
    hacia, derecha, arriba = np.array([np.sin(g), 0.0, np.cos(g)]), np.array([np.cos(g), 0.0, -np.sin(g)]), np.array([0.0, 1.0, 0.0])
    mira = hacia * np.cos(e) + arriba * np.sin(e)
    sube = arriba * np.cos(e) - hacia * np.sin(e)
    focal = vista.get("focal") or FOCAL
    dist = max(w, h) / vista["k"] * focal / 36.0
    d = P - (derecha * vista["cx"] + arriba * vista["cy"] + mira * dist)
    hondo = np.maximum(-(d @ mira), 1e-3)
    f = focal / 36.0 * max(w, h)
    return np.stack([w / 2 + f * (d @ derecha) / hondo, h / 2 - f * (d @ sube) / hondo], 1)


def _objetivo(cara68: np.ndarray) -> np.ndarray:
    return np.stack([cara68[list(i)].mean(0) if isinstance(i, tuple) else cara68[i] for i, _ in PARES])


def _ficha_con(base: dict, x: np.ndarray) -> tuple:
    f = copy.deepcopy(base)
    n = 0
    f["rasgos"] = {k: float(x[i]) for i, k in enumerate(RASGOS)}
    n += len(RASGOS)
    f["au"] = {k: float(x[n + i]) for i, k in enumerate(UNIDADES) if x[n + i] > 0.0}
    n += len(UNIDADES)
    huesos: dict = {}
    for i, (h, eje) in enumerate(HUESOS):
        huesos.setdefault(h, [0.0, 0.0, 0.0])[eje] = float(x[n + i])
    f["huesos"] = huesos
    n += len(HUESOS)
    cam = {k: float(x[n + i]) for i, (k, *_) in enumerate(CAMARA)}
    return f, cam


def _puntos(ficha: dict, base_a: dict) -> tuple:
    a, P, M = cuerpo.posar(ficha, base_a)
    cara = A.puntos_de_la_cara(a)
    ojo_y = float((A.punta(a, M, "eye.L")[1] + A.punta(a, M, "eye.R")[1]) / 2)
    return np.stack([P[cara[n]] for _, n in PARES]), ojo_y


def _vista(cam: dict, ojo_y: float, tam: tuple) -> dict:
    return {"giro": cam["giro"], "elevacion": cam["elevacion"], "k": cam["k"], "cx": cam["cx"], "cy": ojo_y - cam["baja"], "size": list(tam), "focal": FOCAL}


def ajustar(ficha: dict, objetivo68: np.ndarray, tam: tuple, *, sesgo: np.ndarray | None = None, desde: np.ndarray | None = None, evaluaciones: int = 60) -> dict:
    """-> {"ficha", "x", "error_px", "error_relativo"}; `objetivo68`: puntos de la cara de la referencia, en píxeles de un cuadro `tam`."""
    meta = _objetivo(np.asarray(objetivo68, float))
    if sesgo is not None:
        meta = meta - sesgo
    entre_ojos = float(np.linalg.norm(meta[1:3].mean(0) - meta[3:5].mean(0))) + 1e-6
    lo = [-0.4 if k in ("ojo_grande", "ojo_abierto") else -1.0 for k in RASGOS] + [0.0] * len(UNIDADES) + [-0.5] * len(HUESOS) + [c[2] for c in CAMARA]
    hi = [1.0] * len(RASGOS) + [0.3 if k == "AU43" else 1.0 for k in UNIDADES] + [0.5] * len(HUESOS) + [c[3] for c in CAMARA]
    if desde is None:
        previo = ficha.get("rasgos", {})
        desde = np.array([previo.get(k, 0.0) for k in RASGOS] + [0.05] * len(UNIDADES) + [0.0] * len(HUESOS) + [c[1] for c in CAMARA], float)
    a = A.cargar()

    def residuos(x):
        f, cam = _ficha_con(ficha, x)
        P, ojo_y = _puntos(f, a)
        r = (proyectar(P, _vista(cam, ojo_y, tam)) - meta).ravel() / entre_ojos
        prior = np.concatenate([0.055 * x[:len(RASGOS)], 0.03 * x[len(RASGOS):len(RASGOS) + len(UNIDADES)],
                                0.12 * x[len(RASGOS) + len(UNIDADES):len(RASGOS) + len(UNIDADES) + len(HUESOS)]])          # sin motivo, la cara queda como es
        return np.concatenate([r, prior])

    paso = np.array([0.15] * (len(RASGOS) + len(UNIDADES)) + [0.05] * len(HUESOS) + [2.0, 2.0, 8.0, 0.1, 0.1])

    def jacobiana(x):                                   # a mano y con paso fijo por parámetro: en cero, un paso relativo no mueve nada
        base = residuos(x)
        J = np.empty((len(base), len(x)))
        for i in range(len(x)):
            h = 0.2 * paso[i] if x[i] + 0.2 * paso[i] <= hi[i] else -0.2 * paso[i]
            y = x.copy()
            y[i] += h
            J[:, i] = (residuos(y) - base) / h
        return J

    sol = least_squares(residuos, np.clip(desde, lo, hi), jac=jacobiana, bounds=(lo, hi), x_scale=paso, max_nfev=evaluaciones)
    f, cam = _ficha_con(ficha, sol.x)
    P, ojo_y = _puntos(f, a)
    vista = _vista(cam, ojo_y, tam)
    dif = proyectar(P, vista) - meta
    f["rasgos"] = {k: round(v, 3) for k, v in f["rasgos"].items()}
    f["au"] = {k: round(v, 3) for k, v in f["au"].items() if v > 0.02}
    f["huesos"] = {k: [round(v, 4) for v in g] for k, g in f["huesos"].items()}
    f["encuadre_retrato"] = {k: round(v, 3) for k, v in cam.items()}
    return {"ficha": f, "x": sol.x, "proyeccion": proyectar(P, vista), "error_px": float(np.linalg.norm(dif, axis=1).mean()),
            "error_relativo": float(np.linalg.norm(dif, axis=1).mean() / entre_ojos)}


def contra_referencia(ficha: dict, referencia, carpeta, *, vueltas: int = 2, muestras: int = 24, avisar=None) -> dict:
    """Ajusta la ficha a una referencia y deja el retrato, el lado a lado y las medidas en `carpeta`."""
    from pathlib import Path

    from ..core.errors import UserError
    from . import calidad

    avisar = avisar or (lambda *_: None)
    carpeta = Path(carpeta)
    ref = (calidad._rgb(referencia) * 255).round().astype(np.uint8)
    objetivo = calidad._de_las_redes(ref)["cara"]
    if objetivo is None:
        raise UserError("no encuentro una cara en la referencia (o faltan los ojos de Kernel: `kernel ojos descargar persona pose`)")
    sesgo, desde, historia = None, None, []
    mejor = None
    for v in range(max(1, vueltas)):
        avisar(v / (vueltas + 0.5), f"Vuelta {v + 1}: ajustando cara, expresión, cabeza y cámara a los puntos medidos…")
        r = ajustar(ficha, objetivo, calidad.TAMANO, sesgo=sesgo, desde=desde)
        res = calidad.evaluar(r["ficha"], referencia, carpeta / f"vuelta-{v + 1}", muestras=muestras)
        historia.append({"vuelta": v + 1, "error_malla": round(r["error_relativo"], 4), "error_visto": res["error_de_cara"], "parecido": res["parecido"], "partes": res["partes"]})
        if mejor is None or res["parecido"] > mejor["medidas"]["parecido"]:
            mejor = {"ficha": r["ficha"], "medidas": res, "carpeta": carpeta / f"vuelta-{v + 1}"}
        visto = calidad._de_las_redes((calidad._rgb(carpeta / f"vuelta-{v + 1}" / "retrato.png") * 255).round().astype(np.uint8))["cara"]
        if visto is None:
            break
        nuevo = _objetivo(visto) - r["proyeccion"]
        sesgo = nuevo if sesgo is None else 0.5 * (sesgo + nuevo)
        desde = r["x"]
    return {**mejor, "historia": historia}


__all__ = ["PARES", "RASGOS", "UNIDADES", "ajustar", "contra_referencia", "proyectar", "facs"]
