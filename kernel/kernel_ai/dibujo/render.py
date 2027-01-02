"""Acabado 3D: del personaje que construyó el dibujante a una escena de Blender (piel con sus mapas, ojos por capas, pelo hebra por hebra, telas y cuero con relieve).

Todo sale de la construcción y de reglas; no se abre ninguna imagen ajena. Necesita Blender (PC); sin él, el acabado 3D es el de Godot (`motor/`) y queda el 2D."""
from __future__ import annotations

import json
import math
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

from ..core.errors import UserError
from ..pro3d import blender as BL
from . import detalles as DT
from . import luz as LZ
from . import ojo as O
from . import pelo as P
from . import piel as PL
from .cabeza import union
from .cuerpo import Cuerpo, cabeza_derecha
from .ojo import rgb

GUION = Path(__file__).with_name("render.bpy")
GROSOR = {"campera": 0.035, "faldón": 0.045, "cuello": 0.06, "pañuelo": 0.03, "cinturón": 0.05, "correa": 0.045, "tapa del morral": 0.05, "remera": 0.02, "faja": 0.045,
          "bota izquierda": 0.04, "bota derecha": 0.04}
# cuánto detalle se calcula: hebras de pelo, lado de los mapas de piel y pelusa de la cara. No es un tope: la ficha puede pedir más (`detalle`)
DETALLE = {"borrador": {"hebras": 16000, "mapa": 1024, "cuerpo": 1024, "vello": 0}, "normal": {"hebras": 60000, "mapa": 2048, "cuerpo": 2048, "vello": 9000},
           "final": {"hebras": 110000, "mapa": 4096, "cuerpo": 4096, "vello": 16000}}


def _lineal(c: np.ndarray) -> np.ndarray:
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def _juntar(prefijo: str, curvas: list) -> dict:
    return {f"{prefijo}_p": np.concatenate([c[0] for c in curvas]).astype(np.float32), f"{prefijo}_n": np.array([len(c[0]) for c in curvas]),
            f"{prefijo}_r": np.concatenate([c[1] for c in curvas]).astype(np.float32), f"{prefijo}_c": _lineal(np.concatenate([c[2] for c in curvas])).astype(np.float32)}


def _juntar_parejas(prefijo: str, C: np.ndarray, radio: np.ndarray, col: np.ndarray) -> dict:
    n, k = C.shape[:2]
    return {f"{prefijo}_p": C.reshape(-1, 3), f"{prefijo}_n": np.full(n, k), f"{prefijo}_r": radio.reshape(-1), f"{prefijo}_c": _lineal(col.reshape(-1, 3)).astype(np.float32)}


# ------------------------------------------------------------------ la tela
def bordes(V: np.ndarray, F: np.ndarray, minimo: float = 0.8) -> list:
    """Los cantos abiertos de una malla, como líneas (para los dobladillos)."""
    E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    _, inv, n = np.unique(np.sort(E, 1), axis=0, return_inverse=True, return_counts=True)
    libres = E[n[inv.ravel()] == 1]
    sig: dict = {}
    for a, b in libres:
        sig.setdefault(int(a), []).append(int(b))
    lazos = []
    while sig:
        a = next(iter(sig))
        camino = [a]
        while camino[-1] in sig:
            u = camino[-1]
            v = sig[u].pop()
            if not sig[u]:
                del sig[u]
            camino.append(v)
        if len(camino) > 3:
            p = V[camino]
            q = p.copy()
            for _ in range(3):
                q[1:-1] = (q[:-2] + 2 * q[1:-1] + q[2:]) / 4
            if np.linalg.norm(np.diff(q, axis=0), axis=1).sum() > minimo:
                lazos.append(q)
    return lazos


def piel_visible(c: Cuerpo, pieza) -> dict:
    """La piel que se ve, en cuádruples con su textura: {V, F (n,4; -1 = triángulo), UV por esquina, mat (0 cuerpo · 1 cara · 2 nuca), canto (borde mojado del párpado)}."""
    u = union()
    a = c.a
    if "visible" in pieza.extra:
        vis = pieza.extra["visible"]
    else:
        vis = np.zeros(len(c.V), bool)
        vis[np.unique(pieza.F)] = True
    F4 = u["F4"]
    lleno = F4[:, 3] >= 0
    ok = vis[F4[:, :3]].all(1) & (~lleno | vis[np.maximum(F4[:, 3], 0)])
    de_uv = {}
    for f, t in zip(a["f_body"].tolist(), a["uv_body"].tolist()):
        de_uv[tuple(f)] = t
    nvt = len(a["VT"])
    UV = np.concatenate([a["VT"], u["UV"]])
    T = np.where(u["FT4"] < 0, -1, u["FT4"] + nvt)
    cuerpo = np.flatnonzero((u["mat"] == 0) & ok)
    T[cuerpo] = [de_uv[tuple(f)] for f in F4[cuerpo].tolist()]
    mat = np.where(u["mat"] == 0, 0, np.where(UV[np.maximum(T[:, 0], 0), 0] * 0 + UV[T[:, :3]][..., 0].mean(1) < 1.0, 1, 2))
    return {"V": c.V, "F": F4[ok], "T": T[ok], "UV": UV - np.floor(UV * 0.9999), "mat": mat[ok], "canto": O.borde_mojado(c)}


def _guardar_mapas(f: dict, c: Cuerpo, carpeta: Path, lados: dict) -> dict:
    """Los mapas de piel en disco (los lee Blender): color, [aspereza, mojado, cavidad] y altura en 16 bits (±0,6 mm)."""
    out = {}
    for i, z in enumerate(("cuerpo", "cara", "cabeza")):
        m = PL.mapas(f, z, lados["cuerpo"] if z == "cuerpo" else (lados["mapa"] if z == "cara" else max(1024, lados["mapa"] // 2)), c.gesto.get("m"))
        rutas = {}
        for n in ("color", "orm"):
            rutas[n] = str(carpeta / f"{z}_{n}.png")
            Image.fromarray(m[n]).save(rutas[n], compress_level=1)
        rutas["alto"] = str(carpeta / f"{z}_alto.png")
        Image.fromarray(((np.clip(m["alto"], -0.6, 0.6) + 0.6) / 1.2 * 65535).astype(np.uint16)).save(rutas["alto"], compress_level=1)
        out[str(i)] = rutas
    return out


def escena(c: Cuerpo, f: dict, piezas: list, mech: list, giro_mirada: float = 0.0, detalle: str = "normal") -> tuple:
    """-> (arreglos para Blender, descripción de las piezas)."""
    nivel = {**DETALLE.get(detalle, DETALLE["normal"]), **(f.get("detalle") or {})}
    datos: dict = {}
    desc = []
    nuevas, hilos = DT.de_campera(c, f, piezas)
    puntadas = []
    for i, p in enumerate([q for q in piezas if q.nombre != "ojos"] + nuevas):
        vivo = "#{:02x}{:02x}{:02x}".format(*(int(x * 0.72 * 255) for x in rgb(p.color)))
        desc.append({"nombre": p.nombre, "color": p.color, "material": p.material, "grosor": GROSOR.get(p.nombre, 0.0), "vivo": vivo,
                     "radio_vivo": 0.022 if p.material == "cuero" else 0.028})
        if p.material == "piel":
            for k, v in piel_visible(c, p).items():
                datos["piel_" + k] = v
            datos[f"V{i}"], datos[f"F{i}"] = p.V, p.F
            continue
        datos[f"V{i}"], datos[f"F{i}"] = p.V, p.F
        if "metal_desde" in p.extra:
            datos[f"metal{i}"] = (np.arange(len(p.F)) >= p.extra["metal_desde"]).astype(np.int32)
        if p.extra.get("metal"):
            datos[f"metal{i}"] = np.ones(len(p.F), np.int32)
            desc[-1]["grosor"] = 0.0
            continue
        if "suela" in p.extra:
            desc[-1]["suela"] = float(p.extra["suela"])
        if p.extra.get("puntada"):
            centro = p.V.mean(0)
            puntadas += DT._puntadas([centro + (q - centro) * 0.9 + (0, 0, 0.03) for q in bordes(p.V, p.F, 0.3)])
            desc[-1]["grosor"] = 0.03
        elif p.nombre not in ("cinturón", "correa"):
            lz = bordes(p.V, p.F)
            if lz:
                datos[f"borde{i}_p"] = np.concatenate(lz)
                datos[f"borde{i}_n"] = np.array([len(x) for x in lz])
    # lo de adentro de la cabeza: boca, encías con lengua, dientes, cuencas y la lágrima del borde
    for k, partes in (("boca", ("boca",)), ("encias", ("encias",)), ("dientes", ("dientes",)), ("cuenca", ("cuenca_L", "cuenca_R")), ("lagrima", ("lagrimal_L", "lagrimal_R"))):
        F = np.concatenate([c.parte(q) for q in partes])
        usados, inv = np.unique(F[F >= 0], return_inverse=True)
        G = np.full(F.shape, -1)
        G[F >= 0] = inv.ravel()
        datos[f"int_{k}_V"], datos[f"int_{k}_F"] = c.V[usados], G
    for lado in "LR":
        g = O.globo(c, lado, f)
        for k in ("esclera", "iris", "pupila", "cornea"):
            datos[f"{k}_{lado}_V"], datos[f"{k}_{lado}_F"], datos[f"{k}_{lado}_uv"] = g[k]
    c0, R, t = cabeza_derecha(c, f)
    gira = lambda p: p @ R.T + t                                             # noqa: E731  (lo armado sobre la cabeza derecha acompaña a la posada)
    if f.get("pelo"):
        C, radio, col = P.hebras(c0, f, int(nivel["hebras"]), int(nivel.get("puntos", P.PUNTOS)))
        datos.update(_juntar_parejas("pelo", gira(C.reshape(-1, 3)).reshape(C.shape).astype(np.float32), radio, col))
    datos.update(_juntar("cejas", P.cejas(c, f)))
    datos.update(_juntar("pestanas", O.pestanas(c, f)))
    if nivel["vello"]:
        datos.update(_juntar_parejas("vello", *P.vello(c, f, int(nivel["vello"]))))
    if puntadas:
        datos.update(_juntar("puntadas", [(q, np.full(len(q), 0.007), np.tile(hilos[0], (len(q), 1))) for q in puntadas]))
    return datos, desc


def renderizar(c: Cuerpo, f: dict, piezas: list, mech: list, vistas: list, *, muestras: int = 64, progress=None, exe: str | None = None, timeout: float = 7200, detalle: str = "normal") -> None:
    """`vistas`: [{"giro" grados, "cx", "cy" (dm, en ejes de la cámara), "k" px/dm, "size" (ancho, alto), "salida" png}]."""
    exe = exe or BL.find()
    if not exe:
        raise UserError("El acabado 3D necesita Blender. Instalalo (o definí KERNEL_BLENDER) o usá el acabado 2D.")
    nivel = {**DETALLE.get(detalle, DETALLE["normal"]), **(f.get("detalle") or {})}
    datos, desc = escena(c, f, piezas, mech, detalle=detalle)
    semilla = int(f.get("semilla", 7))
    with tempfile.TemporaryDirectory(prefix="kernel-dibujo-") as tmp:
        tmp = Path(tmp)
        ir, alto = O.iris(f["ojos"], semilla, float(f.get("pupila", 0.36)), 1024, float(f.get("iris_calido", 0.45)))
        Image.fromarray((ir * 255 + 0.5).astype(np.uint8)).save(tmp / "iris.png")
        Image.fromarray(((alto - alto.min()) / (np.ptp(alto) + 1e-9) * 65535).astype(np.uint16)).save(tmp / "iris_alto.png")
        cans = float(np.clip(0.35 * float(f.get("humedad", 0.0)) + float(f.get("cansancio", 0.15)), 0, 1))
        Image.fromarray((O.esclera(semilla, round(cans, 2), 1024, float(f["edad"])) * 255 + 0.5).astype(np.uint8)).save(tmp / "esclera.png")
        mapas = _guardar_mapas(f, c, tmp, nivel)
        np.savez(tmp / "datos.npz", **{k: np.asarray(v, np.float32) if np.asarray(v).dtype == np.float64 else v for k, v in datos.items()})
        cam = f.get("camara") or {}
        (tmp / "escena.json").write_text(json.dumps({"piezas": desc, "vistas": vistas, "muestras": muestras, "luz": LZ.esquema(f), "raiz": (f.get("pelo") or {}).get("raiz", "#201812"),
                                                     "desgaste": float(f.get("desgaste", 0.0)), "manchas": float(f.get("manchas", 0.0)), "cuello_y": float(c.y["cuello"]), "mapas": mapas,
                                                     "iris": str(tmp / "iris.png"), "iris_alto": str(tmp / "iris_alto.png"), "esclera": str(tmp / "esclera.png"), "ojo": c.ojo.tolist(),
                                                     "apertura": float(cam.get("apertura", 5.6)), "sss": float(f.get("traslucidez", 1.0)), "pelo_brillo": float((f.get("pelo") or {}).get("brillo", 0.5))}),
                                         encoding="utf-8")
        (tmp / "render.py").write_text(GUION.read_text(encoding="utf-8"), encoding="utf-8")
        cmd = [exe, "-b", "--factory-startup", "--python-exit-code", "1", "-P", str(tmp / "render.py"), "--", str(tmp / "datos.npz"), str(tmp / "escena.json")]
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
        cola, hechas = [], 0
        try:
            for ln in p.stdout:
                cola = (cola + [ln.rstrip()])[-60:]
                if ln.startswith("KERNEL_VISTA"):
                    hechas += 1
                    if progress:
                        progress(hechas / max(1, len(vistas)), f"Render {hechas} de {len(vistas)} listo…")
            p.wait(timeout=timeout)
        finally:
            if p.poll() is None:
                p.kill()
        if p.returncode != 0 or hechas < len(vistas):
            raise UserError("Blender no terminó el render: " + " | ".join([x for x in cola if x.strip()][-6:]))


__all__ = ["DETALLE", "GROSOR", "bordes", "escena", "piel_visible", "renderizar"]
