"""Mejora continua: Kernel prueba variaciones de su forma de pintar sobre casos chicos (sin renders) y se queda SOLO con lo que mide mejor.

No modifica su propio código: ajusta números que quedan en `~/.kernel/cerebro/ajustes.json`, con historial para deshacer.
También anota lecturas (repositorios sobre la técnica, con su licencia): no baja ni ejecuta nada."""
from __future__ import annotations

import logging
import threading
import time
from pathlib import Path

import numpy as np
from PIL import Image

from ..core import paths
from ..core.jsonio import read_json, write_json

PASADAS = ((2.8, 2), (1.5, 2), (0.9, 1), (0.7, 1), (0.6, 1))
TEMAS = ("stroke based painterly rendering", "differentiable vector painting", "procedural skin shading", "hair cards rendering", "real time grass rendering")
LADO = 192
log = logging.getLogger("kernel.mejora")


class Interrumpida(Exception):
    pass


def _ruta() -> Path:
    return paths.sub("cerebro") / "ajustes.json"


def estado() -> dict:
    p = _ruta()
    d = read_json(p) if p.is_file() else None
    return d if d and d.get("version") == 1 else {"version": 1, "pasadas": [list(x) for x in PASADAS], "historial": [], "lecturas": [], "rondas": 0}


def pasadas() -> tuple:
    return tuple((float(r), int(n)) for r, n in estado()["pasadas"])


def _sintetico(semilla: int) -> np.ndarray:
    """Caso de práctica cuando todavía no hay referencias propias: manchas suaves, bordes duros y líneas finas."""
    r = np.random.default_rng(semilla)
    yy, xx = np.mgrid[0:LADO, 0:LADO].astype(np.float32)
    img = np.stack([80 + 100 * xx / LADO, 90 + 80 * yy / LADO, 140 - 60 * xx / LADO], -1)
    for _ in range(14):
        cx, cy, rx, ry = r.uniform(0, LADO), r.uniform(0, LADO), r.uniform(8, 60), r.uniform(8, 60)
        dentro = ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2 < 1
        img[dentro] = r.uniform(20, 235, 3)
    for _ in range(18):
        x0, y0, m = r.uniform(0, LADO), r.uniform(0, LADO), r.uniform(-2, 2)
        linea = (np.abs((yy - y0) - m * (xx - x0)) < 1.2) & (np.abs(xx - x0) < 25)
        img[linea] = r.uniform(0, 80, 3)
    return np.clip(img, 0, 255).astype(np.uint8)


def casos(maximo: int = 3) -> list:
    """Las referencias que la persona ya subió (achicadas); si no hay, casos de práctica generados."""
    out = []
    for p in sorted(paths.sub("academia_referencias").glob("*/*"))[-maximo:]:
        try:
            with Image.open(p) as im:
                im = im.convert("RGB")
                im.thumbnail((LADO, LADO), Image.LANCZOS)
                out.append(np.asarray(im))
        except OSError:
            continue
    return out or [_sintetico(s) for s in (1, 2)]


def medir(plan, ref: np.ndarray) -> tuple:
    """-> (error medio de color ΔE, pinceladas) pintando `ref` desde cero con esas pasadas."""
    from . import juez, pintura, pixel
    from .cuaderno import Cuaderno
    cu = Cuaderno((ref.shape[1], ref.shape[0]), "pintado")
    banco = pixel.Banco(cu)
    for paso, (radio, largo) in enumerate(plan):
        pintura.pinceladas(banco, ref, radio, 4.0, nivel=1, paso=50 + paso, largo=largo)
    return float(juez.de2000(juez.lab(ref), juez.lab(cu.dibujar())).mean()), len(cu.notas)


def variar(plan, rng) -> list:
    v = [list(x) for x in plan]
    que = rng.integers(0, 4)
    i = int(rng.integers(0, len(v)))
    if que == 0:
        v[i][0] = round(float(np.clip(v[i][0] * rng.uniform(0.75, 1.3), 0.5, 8.0)), 2)
    elif que == 1:
        v[i][1] = int(np.clip(v[i][1] + rng.choice((-1, 1)), 1, 4))
    elif que == 2 and len(v) < 8:
        v.insert(i, [round(float(np.clip(v[i][0] * rng.uniform(0.8, 1.4), 0.5, 8.0)), 2), v[i][1]])
    elif len(v) > 2:
        v.pop(i)
    return v


def es_mejor(nuevo: list, actual: list) -> bool:
    """Mejor = menos error sin gastar más pinceladas, o menos pinceladas sin más error; ningún caso puede empeorar más de 2 %."""
    if any(n[0] > a[0] * 1.02 for n, a in zip(nuevo, actual)):
        return False
    en, ea = np.mean([n[0] for n in nuevo]), np.mean([a[0] for a in actual])
    tn, ta = sum(n[1] for n in nuevo), sum(a[1] for a in actual)
    return bool((en <= ea * 0.99 and tn <= ta * 1.1) or (tn <= ta * 0.95 and en <= ea))


def ronda(*, variantes: int = 6, aviso=None, revisar=None) -> dict:
    """Una ronda: mide el plan actual, prueba variaciones y adopta la primera que mejora. `revisar()` lanza si hay que cancelar."""
    avisar = aviso or (lambda *_: None)
    seguir = revisar or (lambda: None)
    d = estado()
    refs = casos()
    rng = np.random.default_rng(1000 + d["rondas"])
    actual = [medir(d["pasadas"], r) for r in refs]
    adoptado = None
    for k in range(variantes):
        seguir()
        plan = variar(d["pasadas"], rng)
        cifras = [medir(plan, r) for r in refs]
        avisar(f"variación {k + 1}/{variantes}: error {np.mean([c[0] for c in cifras]):.2f} (actual {np.mean([c[0] for c in actual]):.2f})")
        if es_mejor(cifras, actual):
            adoptado = {"antes": d["pasadas"], "despues": plan, "error": [round(float(np.mean([c[0] for c in x])), 3) for x in (actual, cifras)],
                        "pinceladas": [sum(c[1] for c in x) for x in (actual, cifras)], "cuando": time.strftime("%Y-%m-%d %H:%M")}
            d["pasadas"] = plan
            d["historial"] = (d["historial"] + [adoptado])[-50:]
            break
    d["rondas"] += 1
    write_json(_ruta(), d)
    return {"ronda": d["rondas"], "adoptado": adoptado, "error": round(float(np.mean([c[0] for c in actual])), 3), "casos": len(refs)}


def deshacer() -> bool:
    d = estado()
    if not d["historial"]:
        return False
    d["pasadas"] = d["historial"].pop()["antes"]
    write_json(_ruta(), d)
    return True


def leer_mas(cliente=None) -> dict:
    """Un tema por vez: anota repositorios (nombre, enlace, licencia) como material de lectura. Nada se baja ni se ejecuta."""
    from ..research.http import FetchError, Polite
    from ..research.sources import repositorios
    d = estado()
    tema = TEMAS[d["rondas"] % len(TEMAS)]
    try:
        hallados = repositorios(cliente or Polite(), tema, 5)
    except (FetchError, ValueError, OSError) as e:
        return {"tema": tema, "nuevos": 0, "falta": str(e)}
    vistos = {x["url"] for x in d["lecturas"]}
    nuevos = [{"tema": tema, "nombre": r["nombre"], "url": r["url"], "licencia": r["licencia"], "que": r["que"]} for r in hallados if r["url"] not in vistos]
    d["lecturas"] = (d["lecturas"] + nuevos)[-200:]
    write_json(_ruta(), d)
    return {"tema": tema, "nuevos": len(nuevos)}


def continuar(si: bool) -> None:
    d = estado()
    d["continua"] = bool(si)
    write_json(_ruta(), d)


class Continua:
    """Mientras esté encendida y no haya otro trabajo, hace una ronda cada tanto. `ocupado()` dice si la app está trabajando: la persona va primero."""

    def __init__(self, ocupado, *, cada: float = 600.0):
        self.ocupado, self.cada = ocupado, cada
        self._parar = threading.Event()
        self._hilo = None

    def empezar(self) -> None:
        self._hilo = threading.Thread(target=self._andar, name="kernel-mejora", daemon=True)
        self._hilo.start()

    def parar(self) -> None:
        self._parar.set()
        if self._hilo:
            self._hilo.join(5.0)

    def _revisar(self) -> None:
        if self._parar.is_set() or self.ocupado():
            raise Interrumpida()

    def turno(self) -> dict | None:
        if not estado().get("continua") or self.ocupado():
            return None
        try:
            r = ronda(revisar=self._revisar)
            from ..dibujo import estudio                              # y el último retrato sigue mejorando solo
            r["retrato"] = estudio.seguir_mejorando(revisar=self._revisar)
            if r["ronda"] % 5 == 1:
                r["lectura"] = leer_mas()
            return r
        except Interrumpida:
            return None

    def _andar(self) -> None:
        while not self._parar.wait(self.cada):
            try:
                self.turno()
            except Exception:  # noqa: BLE001 — una ronda que falla no puede tirar la app; queda en el registro
                log.exception("mejora continua")


__all__ = ["PASADAS", "Continua", "casos", "continuar", "deshacer", "es_mejor", "estado", "leer_mas", "medir", "pasadas", "ronda", "variar"]
