"""Descomposición de UNA imagen en personaje / entorno / luz (todo ESTIMADO, con la confianza a la vista):
 - sujeto principal (máscara, silueta) y sus colores por zonas (cabeza/torso/piernas) → borrador de AssetSpec;
 - entorno: paleta del fondo, horizonte, reparto cielo/suelo → borrador de EnvSpec (bioma por reglas de color);
 - luz: dirección y coherencia (medidas sobre el sujeto), color de luz clave y ambiente.
Sirve para «recrear el diseño» con las piezas propias de Kernel (constructores + trazos), no para copiar píxeles."""
from __future__ import annotations

import numpy as np
from scipy import ndimage as ndi

from . import color, lighting, palette, segment, shape
from .imageio import fit_side, load_rgba, resize_mask

SKIN_HUE = (20.0, 70.0)          # tonos de piel típicos en OKLCH (grados)


def _zone_colors(img, mask, box, y0f, y1f, k=3):
    x0, y0, x1, y1 = box
    h = y1 - y0
    zm = np.zeros_like(mask, bool)
    ys, ye = int(y0 + h * y0f), int(y0 + h * y1f)
    zm[ys:ye, x0:x1] = True
    zm &= mask > 0.5
    if zm.sum() < 30:
        return []
    return palette.extract(img, k=k, mask=zm.astype(np.float32), merge_de=5.0)


def _is_skin(c):
    return SKIN_HUE[0] <= c["h"] <= SKIN_HUE[1] and 0.025 <= c["C"] <= 0.14 and 0.5 <= c["L"] <= 0.95


def guess_biome(top_pal, bottom_pal, mean_l):
    """Reglas de color para el bioma (estimación muy gruesa; la confianza queda baja)."""
    if not bottom_pal or not top_pal:
        return "", 0.0
    b, t = bottom_pal[0], top_pal[0]
    if mean_l < 0.3:
        return ("cave", 0.4) if b["h"] < 80 else ("night", 0.3)
    if b["L"] > 0.88 and b["C"] < 0.03:
        return "snow", 0.5
    if 60 <= b["h"] <= 105 and b["C"] > 0.05 and b["L"] > 0.7:
        return "desert", 0.45
    if 110 <= b["h"] <= 170 and b["C"] > 0.04:
        return ("forest" if b["L"] < 0.55 else "meadow"), 0.5
    if t["h"] > 200 and t["L"] > 0.6 and b["C"] < 0.05:
        return "mountain", 0.3
    return "", 0.1


def decompose(src, *, max_side=512) -> dict:
    rgb, alpha, info = load_rgba(src, max_side=2048)
    img = rgb * alpha[..., None] + (1 - alpha[..., None])
    small = fit_side(img, max_side)
    H, W = small.shape[:2]
    a_s = resize_mask(alpha, (W, H)) if alpha.shape != (H, W) else alpha
    seg = segment.main_object(small, alpha=a_s if info["has_alpha"] else None)
    mask = seg["mask"] > 0.5
    found = bool(seg["confidence"] > 0.15 and mask.sum() > 0.003 * mask.size)
    out = {"kind": "estimated", "image_size": [int(rgb.shape[1]), int(rgb.shape[0])],
           "subject": {"found": found, "confidence": round(float(seg["confidence"]), 3), "method": seg["method"], "area_frac": float(seg["area_frac"]), "bbox": seg["bbox"]}}
    # ---------------- personaje
    if found:
        ys, xs = np.nonzero(mask)
        box = (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1)
        feat = shape.features(mask.astype(np.float32))
        zones = {"head": _zone_colors(small, mask, box, 0.0, 0.26), "torso": _zone_colors(small, mask, box, 0.26, 0.62), "legs": _zone_colors(small, mask, box, 0.62, 1.0)}
        asp = feat["bbox_aspect"]
        guess, why = "prop", "silueta compacta"
        if asp < 0.85 and feat["symmetry_lr"] > 0.6 and feat["limb_fraction"] > 0.04:
            guess, why = "humanoid", f"alta (aspecto {asp:.2f}), simétrica ({feat['symmetry_lr']:.2f}) y con extremidades"
        elif asp >= 1.15 and feat["limb_fraction"] > 0.05:
            guess, why = "creature", f"ancha (aspecto {asp:.2f}) con partes salientes"
        elif feat["compactness"] > 0.6 and feat["limb_fraction"] < 0.03:
            guess, why = "blob", "silueta redondeada sin extremidades"
        head, torso, legs = zones["head"], zones["torso"], zones["legs"]
        colors = {}
        skin = next((c for c in head if _is_skin(c)), None)
        if skin:
            colors["skin"] = skin["hex"]
        hair_c = [c for c in head if c is not skin and c["weight"] > 0.1]
        if guess == "humanoid":
            if hair_c:
                colors["hair"] = hair_c[0]["hex"]
            if torso:
                colors["outfit"] = torso[0]["hex"]
            if legs:
                colors["pants"] = legs[0]["hex"]
                colors["boots"] = legs[-1]["hex"] if len(legs) > 1 else legs[0]["hex"]
        elif guess == "creature":
            pal_s = palette.extract(small, k=4, mask=mask.astype(np.float32), merge_de=5.0)
            colors["fur"] = pal_s[0]["hex"]
        else:
            pal_s = palette.extract(small, k=3, mask=mask.astype(np.float32), merge_de=5.0)
            colors["main" if guess == "prop" else "body"] = pal_s[0]["hex"]
        out["character"] = {"silhouette": feat, "kind_guess": guess, "why": why, "colors": colors, "zones": {k: [c["hex"] for c in v] for k, v in zones.items()},
                            "confidence": round(float(seg["confidence"]) * (0.8 if guess == "humanoid" else 0.6), 3)}
    # ---------------- entorno
    bgm = ~ndi.binary_dilation(mask, iterations=3) if found else np.ones_like(mask)
    if bgm.sum() > 100:
        bg_pal = palette.extract(small, k=6, mask=bgm.astype(np.float32), merge_de=5.0)
        top = palette.extract(small[: H // 3], k=3, mask=bgm[: H // 3].astype(np.float32), merge_de=5.0) if bgm[: H // 3].sum() > 50 else []
        bot = palette.extract(small[2 * H // 3:], k=3, mask=bgm[2 * H // 3:].astype(np.float32), merge_de=5.0) if bgm[2 * H // 3:].sum() > 50 else []
        L = color.rgb_to_oklab(small)[..., 0]
        rows = np.array([L[y][bgm[y]].mean() if bgm[y].sum() > W * 0.1 else np.nan for y in range(H)])
        horizon = None
        if np.isfinite(rows).sum() > H * 0.4:
            r2 = np.where(np.isfinite(rows), rows, np.nanmean(rows))
            g = np.abs(np.gradient(ndi.gaussian_filter1d(r2, 2.0)))
            lo, hi = int(H * 0.2), int(H * 0.85)
            horizon = float((lo + int(np.argmax(g[lo:hi]))) / H) if g[lo:hi].max() > 0.004 else None
        biome, bconf = guess_biome(top, bot, float(L[bgm].mean()))
        out["environment"] = {"palette": [c["hex"] for c in bg_pal], "palette_weights": [round(c["weight"], 3) for c in bg_pal], "top_colors": [c["hex"] for c in top],
                              "bottom_colors": [c["hex"] for c in bot], "horizon_y": horizon, "mean_lightness": float(L[bgm].mean()),
                              "uniform": bool(seg["bg_uniformity"] > 0.8), "biome_guess": biome, "biome_confidence": bconf,
                              "time_guess": "night" if L[bgm].mean() < 0.3 else "day"}
    # ---------------- luz
    lt = lighting.estimate(small, mask.astype(np.float32) if found else None)
    key = None
    if found:
        Lm = color.rgb_to_oklab(small)[..., 0]
        inner = ndi.binary_erosion(mask, iterations=2)
        if inner.sum() > 100:
            thr = np.percentile(Lm[inner], 92)
            key = color.rgb_to_hex(small[inner & (Lm >= thr)].mean(0))
    out["lighting"] = {**{k: lt.get(k) for k in ("available", "azimuth_deg", "azimuth_coherence", "tonal_bands", "shadow_hue_shift_deg", "contrast", "softness", "direction_name")},
                       "key_light_color": key, "ambient_color": out.get("environment", {}).get("palette", [None])[0],
                       "reliable": bool((lt.get("azimuth_coherence") or 0) > 0.12)}
    out["limits"] = ["Todo es una estimación a partir de UNA imagen: sin profundidad real ni vistas ocultas.",
                     "El tipo de sujeto y el bioma se deducen con reglas de forma/color; se muestran junto con su confianza."]
    return out


def to_asset_spec(dec: dict, role="main"):
    """Borrador de AssetSpec desde la descomposición (para recrear el diseño con los constructores de Kernel)."""
    from ..semantic.parser import AssetSpec
    ch = dec.get("character")
    if not ch:
        return None
    kind = ch["kind_guess"]
    spec = AssetSpec(kind=kind, name=f"{kind} (de la referencia)", role=role, colors=dict(ch["colors"]), notes=[f"estimado: {ch['why']} (confianza {ch['confidence']})"])
    if kind == "creature":
        spec.params["species"] = "fox"
        spec.notes.append("especie no identificable: se usó una base genérica de cuadrúpedo")
    elif kind == "blob":
        spec.params["kind"] = "slime"
    elif kind == "prop":
        spec.params["kind"] = "rock"
        spec.notes.append("objeto no identificable: se usó una base genérica")
    else:
        sil = ch["silhouette"]
        spec.params["build"] = "stocky" if sil["bbox_aspect"] > 0.62 else "slim" if sil["bbox_aspect"] < 0.42 else "normal"
    return spec


def to_env_spec(dec: dict):
    from ..semantic.parser import EnvSpec
    env = dec.get("environment")
    if not env:
        return None
    biome = env["biome_guess"] if env["biome_guess"] not in ("night",) else ""
    e = EnvSpec(biome=biome, time=env["time_guess"], text="(de la referencia)")
    if env.get("top_colors"):
        e.colors["sky"] = env["top_colors"][0]
    if env.get("bottom_colors"):
        e.colors["ground"] = env["bottom_colors"][0]
    return e
