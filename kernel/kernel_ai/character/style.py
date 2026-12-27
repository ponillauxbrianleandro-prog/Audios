"""Reconoce el estilo de tus imágenes: qué combina (línea, sombreado, color, proporciones, textura) y le pone nombre."""
from __future__ import annotations

import math

import numpy as np
from PIL import Image

from ..artistic import capsule as capsule_mod
from . import rig

MODE_NAMES = {"painterly": "pictórico (pinceladas visibles)", "smooth": "degradados suaves (tipo 3D o realista)", "flat": "colores planos",
              "cel": "cel shading (sombras por bandas)", "line": "dibujo de línea", "pixel": "pixel art"}
SHORT = {"painterly": "pictórico", "smooth": "suave", "flat": "plano", "cel": "cel", "line": "línea", "pixel": "pixel art"}


def proportions(joints: dict) -> tuple[str, float]:
    """Cuántas veces entra la cabeza en el cuerpo -> nombre de la proporción."""
    head = math.dist(joints["head_top"], joints["neck"]) * 1.08
    body = rig.body_height(joints)
    ratio = head / body if body else 0.2
    if ratio >= 0.3:
        name = "chibi (cabezón)"
    elif ratio >= 0.21:
        name = "caricatura"
    elif ratio >= 0.155:
        name = "semirrealista"
    else:
        name = "realista"
    return name, round(float(ratio), 3)


def _composite(rgb, mask):
    bg = np.ones_like(rgb) * np.array([0.96, 0.96, 0.95], np.float32)
    m = np.clip(mask, 0, 1)[..., None]
    return (rgb * m + bg * (1 - m)).astype(np.float32)


def analyze(samples: list, *, name: str = "", source: str = "", progress=None) -> dict:
    """samples: [(rgb, mask, joints|None)] -> {"mode", "components", "summary", "title", "palette", "proportions", "capsule"}."""
    imgs = []
    for rgb, mask, _j in samples[:8]:
        im = Image.fromarray((np.clip(_composite(rgb, mask), 0, 1) * 255 + 0.5).astype(np.uint8))
        im.thumbnail((640, 640), Image.LANCZOS)
        imgs.append(np.asarray(im, np.float32) / 255.0)
    cap = capsule_mod.fit(imgs, name=name or "estilo", origin="user", license="propia", note="personaje")
    comps = []
    comps.append(MODE_NAMES.get(cap.mode, cap.mode))
    line = cap.line or {}
    if line.get("outlined"):
        thick = line.get("thickness_rel", 0.01)
        width = "grueso" if thick > 0.014 else "fino"
        comps.append(f"delineado {width} {'de color' if line.get('colored') else 'oscuro'}")
    else:
        comps.append("sin delineado (las formas se separan por color)")
    tone = cap.tone or {}
    if cap.mode == "cel" and tone.get("bands"):
        comps.append(f"sombras en {int(tone['bands'])} tonos")
    pal = " y ".join(x for x in (tone.get("key"), tone.get("saturation")) if x)
    if pal:
        comps.append(f"paleta {pal}")
    joints = next((j for _r, _m, j in samples if j), None)
    prop = None
    if joints:
        prop_name, ratio = proportions(joints)
        comps.append(f"proporciones {prop_name}")
        prop = {"name": prop_name, "head_ratio": ratio}
    grain = (cap.stroke or {}).get("stats", {}).get("grain") or 0
    if grain > 0.022 and cap.mode != "pixel":
        comps.append("con textura de grano")
    title = f"Estilo de {source or name}" if (source or name) else "Estilo propio"
    short = [SHORT.get(cap.mode, cap.mode)]
    if line.get("outlined"):
        short.append("delineado")
    if prop:
        short.append(prop["name"].split(" ")[0])
    return {"mode": cap.mode, "components": comps, "summary": "Combina: " + "; ".join(comps) + ".", "title": title,
            "tags": short, "palette": [p["hex"] for p in cap.palette][:10], "proportions": prop, "capsule": cap.to_dict()}
