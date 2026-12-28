"""Una sola mirada con todos los ojos: silueta, puntos, objetos nombrados, partes recortadas, profundidad, texto, paleta, cuadrícula y luz.

Cada dato dice de qué ojo salió; lo que ningún ojo pudo medir queda en `faltan` (no se inventa)."""
from __future__ import annotations

import hashlib

import numpy as np

from ..core.errors import UserError
from . import catalogo
from . import sesion as S

PARTES = ["face", "hair", "hat", "helmet", "gas mask", "scarf", "shirt", "vest", "coat", "jacket", "dress", "skirt", "belt", "bag",
          "glove", "trousers", "boots", "weapon", "lantern", "cape"]
ES = {"face": "cara", "hair": "pelo", "hat": "sombrero", "helmet": "casco", "gas mask": "máscara antigás", "scarf": "bufanda", "shirt": "camisa",
      "vest": "chaleco", "coat": "abrigo", "jacket": "chaqueta", "dress": "vestido", "skirt": "falda", "belt": "cinturón", "bag": "bolsa",
      "glove": "guante", "trousers": "pantalón", "boots": "botas", "weapon": "arma", "lantern": "linterna", "cape": "capa"}

NUCLEO = ("face", "hat", "jacket", "dress", "trousers", "boots")       # lo que casi todo personaje tiene
_cache: dict = {}


def _clave(img, partes, tipo):
    h = hashlib.sha256(img.tobytes())
    h.update(repr((img.shape, tuple(partes), tipo)).encode())
    return h.hexdigest()


def _cobertura(dets, mascara_grande) -> float:
    """Qué parte de la figura queda dentro de alguna caja encontrada."""
    if not mascara_grande.any():
        return 1.0
    cubierto = np.zeros_like(mascara_grande)
    ys, xs = np.nonzero(mascara_grande)
    area_fig = (xs.max() + 1 - xs.min()) * (ys.max() + 1 - ys.min())          # la misma regla que al nombrar partes
    for d in dets:
        x0, y0, x1, y1 = (int(v) for v in d["caja"])
        if (x1 - x0) * (y1 - y0) <= 0.55 * area_fig:
            cubierto[max(0, y0):y1, max(0, x0):x1] = True
    return float((cubierto & mascara_grande).sum() / mascara_grande.sum())


def disponibles() -> dict:
    return {h: S.disponible(h) for h in catalogo.CATALOGO}


def mirar(rgb, *, partes=None, tipo: str = "auto", profundidad: bool = True, texto: bool = True, nombrar: bool = True, umbral: float = 0.3,
          conocidas=None, suficiente: float = 0.75) -> dict:
    """`conocidas`: partes que ya suele haber en este estilo (las aprendió el cerebro): se buscan primero y, si alcanzan para cubrir la figura, no se busca más."""
    img = S.u8(rgb)
    if img.ndim != 3 or img.shape[2] < 3:
        raise UserError("la imagen tiene que ser de color (RGB)")
    img = img[..., :3]
    partes = list(partes if partes is not None else PARTES)
    primero = [p for p in partes if conocidas and (p in NUCLEO or p in conocidas)]
    if not conocidas or len(set(conocidas)) < 3:
        primero = []
    clave = _clave(img, partes, tipo) + f"{profundidad}{texto}{nombrar}{sorted(primero)}"
    if clave in _cache:
        return _cache[clave]
    big, k = S.agrandar_para_ver(img, 768)
    out: dict = {"size": [img.shape[1], img.shape[0]], "ojos": [], "faltan": []}
    from ..vision import lighting, pixelgrid
    grid = pixelgrid.detect(img.astype(np.float32) / 255.0)
    out["cuadricula"] = {k_: grid.get(k_) for k_ in ("is_pixel_art", "cell_size", "offset", "n_colors", "n_colors_98", "dithering", "antialiasing")}

    from . import silueta
    sil = silueta.personaje(big, tipo=tipo)
    import cv2
    mascara = cv2.resize(sil["alfa"].astype(np.float32), (img.shape[1], img.shape[0]), interpolation=cv2.INTER_AREA) > 0.5
    out["silueta_calces"] = sil.get("calces", {})
    out["silueta"] = mascara
    out["ojos"].append("silueta:" + sil["metodo"])
    ys, xs = np.nonzero(mascara)
    caja = [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1] if len(xs) else [0, 0, img.shape[1], img.shape[0]]
    out["caja"] = caja
    out["luz"] = lighting.estimate(img.astype(np.float32) / 255.0, mascara.astype(np.float32))

    if S.disponible("pose"):
        from . import pose
        r = pose.puntos(big, [v * k for v in caja])
        out["puntos"] = {n: [v[0] / k, v[1] / k, v[2]] for n, v in pose.como_dict(r, umbral).items()}
        out["ojos"].append("puntos:dwpose")
    else:
        out["puntos"] = {}
        out["faltan"].append("puntos")

    out["objetos"], out["partes"] = [], {}
    if nombrar and S.disponible("nombrar"):
        from . import detectar
        if primero:
            dets = detectar.buscar(big, primero, umbral=umbral)
            grande = cv2.resize(mascara.astype(np.uint8), (big.shape[1], big.shape[0]), interpolation=cv2.INTER_NEAREST) > 0
            if _cobertura(dets, grande) < suficiente:
                dets = sorted(dets + detectar.buscar(big, [p for p in partes if p not in primero], umbral=umbral), key=lambda d: -d["puntaje"])
                out["buscadas"] = len(partes)
            else:
                out["buscadas"] = len(primero)
        else:
            dets = detectar.buscar(big, partes, umbral=umbral)
            out["buscadas"] = len(partes)
        x0c, y0c, x1c, y1c = [v * k for v in caja]
        area_fig = max(1.0, (x1c - x0c) * (y1c - y0c))
        mejor: dict = {}
        aceptadas: list = []
        for d in dets:                                             # de mayor a menor puntaje
            x0, y0, x1, y1 = d["caja"]
            if (x1 - x0) * (y1 - y0) > 0.55 * area_fig:             # una caja que abarca casi todo el cuerpo no nombra ninguna parte
                continue
            if d["nombre"] in mejor or any(_iou(d["caja"], o["caja"]) > 0.55 for o in aceptadas):
                continue                                            # el mismo lugar ya tiene un nombre mejor puntuado
            mejor[d["nombre"]] = d
            aceptadas.append(d)
        out["objetos"] = [{"nombre": d["nombre"], "es": ES.get(d["nombre"], d["nombre"]), "caja": [v / k for v in d["caja"]], "puntaje": round(d["puntaje"], 3)}
                          for d in mejor.values()]
        out["ojos"].append("nombres:grounding-dino")
        S.soltar_si_pesa("nombrar")
        if S.disponible("recorte"):
            from . import recorte
            for d in mejor.values():
                x0, y0, x1, y1 = d["caja"]
                m = recorte.mascara(big, caja=d["caja"])
                mm = cv2.resize(m["mascara"].astype(np.uint8), (img.shape[1], img.shape[0]), interpolation=cv2.INTER_NEAREST) > 0
                mm &= mascara
                if mm.sum() >= 4 and mm.sum() <= 0.6 * max(1, int(mascara.sum())):
                    out["partes"][d["nombre"]] = {"mascara": mm, "puntaje": round(m["puntaje"] * d["puntaje"], 3)}
            out["ojos"].append("recorte:sam2.1")
        else:
            out["faltan"].append("recorte")
    else:
        out["faltan"].append("objetos")

    if profundidad and S.disponible("profundidad"):
        from . import profundidad as prof
        z = prof.estimar(big)
        out["profundidad"] = cv2.resize(z, (img.shape[1], img.shape[0]), interpolation=cv2.INTER_AREA)
        out["ojos"].append("profundidad:depth-anything-v2-small")
    else:
        out["faltan"].append("profundidad")
    if texto and S.disponible("texto"):
        from . import texto as tx
        out["texto"] = tx.leer(img)
        out["ojos"].append("texto:paddleocr")
    else:
        out["texto"] = []
        out["faltan"].append("texto")
    if len(_cache) > 8:
        _cache.pop(next(iter(_cache)))
    _cache[clave] = out
    import os
    if os.environ.get("KERNEL_OJOS_RETENER") != "1":
        S.liberar()                                        # la mirada ya está guardada; los modelos no hacen falta en memoria
    return out


def _iou(a, b):
    x0, y0 = max(a[0], b[0]), max(a[1], b[1])
    x1, y1 = min(a[2], b[2]), min(a[3], b[3])
    i = max(0.0, x1 - x0) * max(0.0, y1 - y0)
    u = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - i
    return i / u if u > 0 else 0.0


def etiquetas(v: dict) -> tuple:
    """Mapa H×W con la parte de cada píxel (−1 fuera de toda parte); las partes chicas ganan sobre las grandes. -> (mapa, nombres)."""
    w, h = v["size"]
    mapa = np.full((h, w), -1, np.int16)
    nombres = sorted(v.get("partes", {}), key=lambda n: -int(v["partes"][n]["mascara"].sum()))
    for i, n in enumerate(nombres):
        mapa[v["partes"][n]["mascara"]] = i
    return mapa, nombres


def resumen(v: dict) -> dict:
    """La mirada sin matrices (para informes y JSON)."""
    r = {k: v[k] for k in ("size", "ojos", "faltan", "caja", "cuadricula", "luz", "objetos", "texto") if k in v}
    r["puntos"] = {n: [round(a, 1), round(b, 1), c] for n, (a, b, c) in v.get("puntos", {}).items()}
    r["silueta_px"] = int(np.asarray(v.get("silueta", np.zeros(1))).sum())
    r["partes"] = {n: {"px": int(p["mascara"].sum()), "puntaje": p["puntaje"]} for n, p in v.get("partes", {}).items()}
    return r
