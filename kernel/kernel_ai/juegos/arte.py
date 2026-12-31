"""El arte de los objetos de las mecánicas, pintado con los mismos pinceles que el resto del juego: piedra, enredadera, puerta, llave, palanca, puente, agua y piedras del farol."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from ..core.rng import rng
from ..game import art as A
from ..render import sdf
from ..render.sdf import Scene


def _rb(c, size, round_=0.03):
    return {"type": "rbox", "c": c, "size": size, "round": round_}


def _el(tipo: str, seed: int) -> list[tuple]:
    """(nombre, forma, color, z, volumen) dentro de una casilla de 1×1."""
    r = rng(seed, "mech", tipo)
    out = []
    if tipo == "drip":                                          # borde de abajo de los techos: puntas de piedra de distinto largo
        for i, (x, w, largo) in enumerate(((0.08, 0.2, 0.55), (0.3, 0.26, 0.9), (0.54, 0.16, 0.45), (0.72, 0.24, 0.75), (0.93, 0.18, 0.5))):
            out.append((f"punta{i}", {"type": "poly", "pts": [(x - w / 2, 0.0), (x + w / 2, 0.0), (x + float(r.uniform(-0.02, 0.02)), largo)], "round": 0.015}, "stone", i, 0.06))
    elif tipo in ("rock", "ghost"):
        claro = "stone" if tipo == "rock" else "gem"
        out.append(("fondo", _rb((0.5, 0.5), (1.02, 1.02), 0.0), "dark" if tipo == "rock" else "white", -1, 0.0))
        for i, (x, y, w, h) in enumerate(((0.26, 0.24, 0.48, 0.42), (0.76, 0.22, 0.46, 0.4), (0.18, 0.72, 0.32, 0.46), (0.63, 0.7, 0.56, 0.5), (0.96, 0.66, 0.1, 0.4))):
            j = float(r.uniform(-0.02, 0.02))
            out.append((f"p{i}", _rb((x + j, y), (w, h), 0.1), claro, i, 0.09))
    elif tipo == "vine":
        for i, x in enumerate((0.34, 0.66)):
            out.append((f"tallo{i}", _rb((x, 0.5), (0.08, 1.04), 0.04), "leaf_dark", 0, 0.04))
        for i in range(8):
            y = (i + 0.5) / 8
            x = 0.34 if i % 2 else 0.66
            dx = -0.17 if i % 2 else 0.17
            out.append((f"hoja{i}", {"type": "ellipse", "c": (x + dx, y + float(r.uniform(-0.03, 0.03))), "r": (0.17, 0.07)}, "leaf", 1 + i % 2, 0.08))
    elif tipo == "door":
        for i in range(4):
            out.append((f"tabla{i}", _rb(((i + 0.5) / 4, 0.5), (0.24, 1.04), 0.02), "wood", 0, 0.06))
        for i, y in enumerate((0.16, 0.66)):
            out.append((f"fleje{i}", _rb((0.5, y), (1.04, 0.09), 0.02), "metal", 1, 0.04))
            for x in (0.12, 0.38, 0.62, 0.88):
                out.append((f"clavo{i}{int(x * 100)}", {"type": "circle", "c": (x, y), "r": 0.028}, "gold", 2, 0.03))
    elif tipo == "key":
        out += [("aro", {"type": "circle", "c": (0.3, 0.5), "r": 0.22}, "gold", 0, 0.12), ("ojo", {"type": "circle", "c": (0.3, 0.5), "r": 0.09}, "dark", 1, 0.01),
                ("cana", _rb((0.66, 0.5), (0.52, 0.11), 0.05), "gold", 0, 0.08), ("diente1", _rb((0.74, 0.64), (0.09, 0.2), 0.02), "gold", 0, 0.06),
                ("diente2", _rb((0.89, 0.61), (0.09, 0.14), 0.02), "gold", 0, 0.06)]
    elif tipo == "lever":
        out += [("base", _rb((0.5, 0.88), (0.7, 0.2), 0.06), "stone", 1, 0.1), ("brazo", {"type": "poly", "pts": [(0.45, 0.82), (0.55, 0.84), (0.27, 0.22), (0.17, 0.26)], "round": 0.02}, "metal", 0, 0.05),
                ("pomo", {"type": "circle", "c": (0.21, 0.2), "r": 0.14}, "accent", 2, 0.14)]
    elif tipo == "bridge":
        for i in range(4):
            out.append((f"tablon{i}", _rb(((i + 0.5) / 4, 0.55), (0.23, 0.9), 0.05), "wood", 0, 0.1))
        out.append(("soga", _rb((0.5, 0.2), (1.04, 0.1), 0.05), "metal", 1, 0.05))
    elif tipo == "water":
        out.append(("masa", _rb((0.5, 0.56), (1.04, 0.96), 0.0), "water", 0, 0.02))
        for i, (x, y) in enumerate(((0.22, 0.1), (0.72, 0.09), (0.47, 0.34), (0.9, 0.55), (0.18, 0.66), (0.62, 0.8))):
            out.append((f"ola{i}", {"type": "ellipse", "c": (x, y), "r": (0.16, 0.035)}, "white" if i < 2 else "sky", 1, 0.03))
    elif tipo == "pad":
        out += [("base", _rb((0.5, 0.86), (0.92, 0.24), 0.06), "metal", 0, 0.08), ("resorte1", _rb((0.5, 0.62), (0.6, 0.1), 0.05), "stone", 1, 0.05),
                ("resorte2", _rb((0.5, 0.48), (0.66, 0.1), 0.05), "stone", 2, 0.05), ("tapa", _rb((0.5, 0.24), (0.96, 0.26), 0.11), "accent", 3, 0.11)]
    elif tipo == "wind":
        for i, (x, y, w) in enumerate(((0.3, 0.1, 0.4), (0.68, 0.24, 0.3), (0.45, 0.42, 0.46), (0.2, 0.62, 0.28), (0.72, 0.7, 0.4), (0.4, 0.88, 0.34))):
            out.append((f"soplo{i}", {"type": "bezier_ribbon", "ctrl": [(x - w / 2, y + 0.07), (x - w / 6, y - 0.03), (x + w / 6, y + 0.05), (x + w / 2, y - 0.07)], "widths": [0.004, 0.03, 0.03, 0.004]},
                        "white" if i % 2 else "sky", i, 0.02))
    elif tipo == "moon":
        for i, (x, y, k) in enumerate(((0.18, 0.2, 0.05), (0.66, 0.12, 0.03), (0.84, 0.46, 0.06), (0.34, 0.55, 0.035), (0.58, 0.78, 0.05), (0.14, 0.86, 0.03))):
            out.append((f"polvo{i}", {"type": "poly", "pts": [(x, y - k * 1.8), (x + k * 0.45, y - k * 0.45), (x + k * 1.8, y), (x + k * 0.45, y + k * 0.45), (x, y + k * 1.8), (x - k * 0.45, y + k * 0.45),
                                                              (x - k * 1.8, y), (x - k * 0.45, y - k * 0.45)], "round": 0.008}, "gold" if i % 2 else "white", i, 0.02))
    elif tipo == "boost":
        out.append(("chapa", _rb((0.5, 0.5), (1.04, 0.9), 0.06), "metal", 0, 0.1))
        for i, x in enumerate((0.14, 0.46, 0.78)):
            out.append((f"flecha{i}", {"type": "poly", "pts": [(x - 0.08, 0.15), (x + 0.16, 0.5), (x - 0.08, 0.85), (x + 0.02, 0.5)], "round": 0.02}, "gold", 1 + i, 0.08))
    elif tipo == "portal":
        out += [("marco", {"type": "ellipse", "c": (0.5, 0.5), "r": (0.46, 0.49)}, "stone", 0, 0.16), ("hueco", {"type": "ellipse", "c": (0.5, 0.5), "r": (0.33, 0.39)}, "dark", 1, 0.02),
                ("giro1", {"type": "ellipse", "c": (0.5, 0.5), "r": (0.25, 0.31)}, "gem", 2, 0.12), ("giro2", {"type": "ellipse", "c": (0.53, 0.47), "r": (0.14, 0.18)}, "sky", 3, 0.09),
                ("nucleo", {"type": "circle", "c": (0.5, 0.5), "r": 0.065}, "white", 4, 0.05)]
    return out


def _pintar(tipo: str, cap, seed: int, over: dict, *, px: int, celdas: int, repite: bool, pincel=None) -> np.ndarray:
    pal = A._pal(over)
    base = Scene(palette=pal)
    for nm, shp, role, z, inflate in _el(tipo, seed):
        base.add(nm, shp, role, z=z, inflate=inflate, shade=1.0, alpha=1.0, group="mech")
    if not repite:
        if pincel:
            return pincel(base, px, seed=seed)
        return A.paint_rgba(base, cap, size=px, seed=seed, grid=celdas)
    sc = Scene(palette=pal)
    for i in range(3):
        for j in range(3):
            sc.parts.extend(sdf.place(base, s=1 / 3, dx=(i - 1) / 3, dy=(j - 1) / 3, z_offset=0).parts)
    if pincel:
        return pincel(sc, px * 3, seed=seed)[px:2 * px, px:2 * px]
    img = A.paint_rgba(sc, cap, size=px * 3, seed=seed, grid=celdas * 3, outline=False, broken=0.25)
    t = img.shape[0] // 3
    return img[t:2 * t, t:2 * t]


# nombre -> (repite como mosaico, ancho en el mundo de una copia)
PIEZAS = {"rock": (True, 96), "ghost": (True, 48), "vine": (True, 34), "door": (True, 40), "bridge": (True, 64), "water": (True, 128), "key": (False, 48), "lever": (False, 56), "drip": (False, 96),
          "pad": (False, 64), "wind": (True, 192), "moon": (True, 192), "boost": (True, 96), "portal": (False, 80)}


def pintar(cap, carpeta, *, seed: int = 7, quick: bool = False, pincel=None) -> dict:
    """Pinta las piezas en `carpeta/art/` y las suma a `data/art.json` (clave «mech»). `pincel`: el pintado propio de un mundo original."""
    out = Path(carpeta)
    kit = json.loads((out / "data" / "art.json").read_text(encoding="utf-8"))
    over = {k: kit["palette"][k] for k in ("stone", "wood", "metal", "accent", "gold", "gem", "sky", "water", "dark", "white", "leaf", "leaf_dark")}
    pixel = cap.mode == "pixel"
    kit["mech"] = {}
    pixel = pixel and not pincel
    mezcla = lambda a, b, t: "#" + "".join(f"{round(int(a[i:i + 2], 16) * (1 - t) + int(b[i:i + 2], 16) * t):02x}" for i in (1, 3, 5))     # noqa: E731
    roca = {**over, "stone": mezcla(over["stone"], "#3b3550", 0.7), "dark": mezcla(over["dark"], "#14111f", 0.7)}       # la cueva se lee como piedra, no como follaje
    for nombre, (repite, ancho) in PIEZAS.items():
        img = _pintar(nombre, cap, seed + 50, roca if nombre in ("rock", "drip") else over, px=96 if quick else 192, celdas=max(8, round(ancho / A.PS)) if pixel else (20 if quick else 32), repite=repite, pincel=pincel)
        w, h = A._save(img, out / "art" / f"mech_{nombre}.png")
        kit["mech"][nombre] = {"file": f"art/mech_{nombre}.png", "w": w, "h": h, "scale": ancho / w}
    (out / "data" / "art.json").write_text(json.dumps(kit, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return kit["mech"]
