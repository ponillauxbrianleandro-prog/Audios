#!/usr/bin/env python3
"""Lado «consumidor» de los sprites 3D de los animales (sin bpy): `creature.render` los pide aquí.

Los sprites los produce `criatura_3d_cola.py` (entorno .venv_bpy, Cycles) uno por animal y por cuadro PAR (el animal se anima «en doses», 12 imágenes por segundo, como
en la animación clásica); en los cuadros impares se reutiliza el sprite del par anterior, desplazado por lo que se movió el centro del cuerpo en pantalla.
Archivo: assets/criatura3d/spr/<plano:04d>_<cuadro_par:06d>_<k>.npz  (k = orden del animal en el cuadro).

Uso (lo activa `Pipeline`): `activar()` una vez; `contexto(i_plano, cuadro)` antes de dibujar cada cuadro del paisaje.
"""
import os
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
SPR = AQUI.parent / "assets" / "criatura3d" / "spr"
FPS = 24
_CTX = dict(i=None, F=None, k=0)
FALTAN = AQUI.parent / "assets" / "criatura3d" / "spr_faltantes.log"
_CACHE = {}


def ruta(i, Fe, k):
    return SPR / ("%04d_%06d_%d.npz" % (i, Fe, k))


def cuadro_de(pl, t):
    return int(round((pl["t0"] + t) * FPS))


def contexto(i, F):
    """Se llama justo antes de dibujar cada cuadro del paisaje: reinicia el orden de los animales."""
    _CTX.update(i=i, F=F, k=0)


def _ancla(spec, cam, pos, heading, pose):
    import creature as C
    c, r, rest, cid = spec.get("builder", C.build)(spec, **pose)
    ch, sh = np.cos(heading), np.sin(heading)
    W = np.column_stack([c[:, 0] * ch - c[:, 2] * sh, c[:, 1], c[:, 0] * sh + c[:, 2] * ch]) + np.asarray(pos)
    k = (cid == C.SKIN)
    u, v, _ = cam.project(W[k].mean(0))
    sel = r > 0.012 * spec["scale"]
    rel = W - cam.pos
    z0 = float(np.median(rel[:, 0] * cam.s + rel[:, 2] * cam.c))
    return (float(u), float(v)), (W[sel][::2], r[sel][::2]), z0


def _leer(f):
    if f not in _CACHE:
        if len(_CACHE) > 6:
            _CACHE.pop(next(iter(_CACHE)))
        z = np.load(f)
        _CACHE[f] = dict(rgb=z["rgb"].astype(np.float32), a=z["a"].astype(np.float32), x0=float(z["x0"]), y0=float(z["y0"]), anc=tuple(z["anc"]), vacio=bool(z["vacio"]))
    return _CACHE[f]


def hook(spec, cam, pos, heading, pose):
    """Devuelve el sprite (dict de `creature.render`), None si el animal no se ve, o NotImplemented si no hay sprite 3D (→ respaldo 2.5D)."""
    i, F = _CTX["i"], _CTX["F"]
    if i is None:
        return NotImplemented
    k = _CTX["k"]
    _CTX["k"] += 1
    Fe = F - (F % 2)
    f = ruta(i, Fe, k)
    if not f.exists():
        if os.environ.get("CRIATURA3D") == "estricto":
            raise FileNotFoundError(str(f))
        try:
            with open(FALTAN, "a") as fh:
                fh.write("%s\n" % f.name)
        except OSError:
            pass
        return NotImplemented
    S = _leer(f)
    anc, shadow, z0 = _ancla(spec, cam, pos, heading, pose)
    if S["vacio"] or z0 < 0.45:
        return None
    dx, dy = anc[0] - S["anc"][0], anc[1] - S["anc"][1]
    h, w = S["a"].shape
    return dict(rgb=S["rgb"], a=S["a"], kind=np.full((h, w), 255, np.uint8), x0=S["x0"] + dx, y0=S["y0"] + dy, zc=z0, shadow=shadow,
                base_y=cam.vh + cam.f * cam.pos[1] / z0)


def activar():
    import creature
    creature.HOOK3D = hook
