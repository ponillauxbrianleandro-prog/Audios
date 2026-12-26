"""Descripción estructurada de una imagen (JSON). Cada sección declara si sus valores son MEDIDOS (cálculo determinista
sobre los píxeles) o ESTIMADOS (inferencia con incertidumbre), y el método usado. Lo que no se puede saber se dice."""
from __future__ import annotations

import hashlib

import numpy as np

from ..evaluation import metrics
from . import composition, lighting, lines, palette, pixelgrid, segment, shape, texture
from .imageio import fit_side, load_rgba, resize_mask

SCHEMA = "kernel.description/1"
LIMITS = [
    "La silueta se estima sin redes neuronales: es fiable con fondos limpios o transparencia y menos con escenas complejas.",
    "La luz es una estimación a partir de gradientes de una sola imagen (no se conoce la geometría).",
    "El «estilo» propuesto es una clasificación por reglas sobre rasgos medidos; no es una verdad artística.",
    "No se reconstruyen vistas ocultas del objeto: solo se infiere lo visible.",
]


def _compose(rgb, alpha, bg=(1.0, 1.0, 1.0)):
    return rgb * alpha[..., None] + np.asarray(bg, np.float32) * (1 - alpha[..., None])


def describe(src, *, max_side=512, k_colors=8, use_grabcut=True):
    rgb, alpha, info = load_rgba(src, max_side=2048)
    img = _compose(rgb, alpha)
    small = fit_side(img, max_side)
    sh, sw = small.shape[:2]
    alpha_s = resize_mask(alpha, (sw, sh)) if alpha.shape != (sh, sw) else alpha
    seg = segment.main_object(small, alpha=alpha_s if info["has_alpha"] else None, use_grabcut=use_grabcut)
    mask = seg["mask"]
    found = seg["confidence"] > 0.15 and seg["area_frac"] > 0.003
    m_for = mask if found else None
    out = {
        "schema": SCHEMA,
        "image": {"width": int(rgb.shape[1]), "height": int(rgb.shape[0]), "mode": info["mode"], "has_alpha": info["has_alpha"],
                  "content_sha256": hashlib.sha256(np.ascontiguousarray((rgb * 255 + .5).astype(np.uint8)).tobytes()).hexdigest()[:32],
                  "analysis_size": [sw, sh], "kind": "measured"},
        "subject": {"found": bool(found), "method": seg["method"], "confidence": round(seg["confidence"], 3),
                    "bbox": seg["bbox"], "area_frac": seg["area_frac"], "n_components": seg["n_components"],
                    "background_uniformity": seg["bg_uniformity"], "kind": seg["kind"]},
    }
    out["silhouette"] = {**shape.features(m_for), "kind": "measured_on_estimated_mask"} if found else {"empty": True}
    pal_all = palette.extract(small, k=k_colors, accents=4)
    out["palette"] = {"colors": pal_all, "summary": palette.describe(pal_all), "roles": palette.roles(pal_all), "kind": "measured"}
    if found:
        pal_sub = palette.extract(small, k=k_colors, mask=mask)
        out["palette_subject"] = {"colors": pal_sub, "summary": palette.describe(pal_sub), "roles": palette.roles(pal_sub), "kind": "measured"}
    out["lighting"] = lighting.estimate(small, m_for)
    out["lines"] = lines.analyze(small, m_for)
    out["texture"] = texture.analyze(small, m_for)
    out["pixel_art"] = pixelgrid.detect(img)
    out["composition"] = composition.analyze(small, m_for)
    out["style_guess"] = style_guess(out)
    out["limits"] = LIMITS
    return out


# ------------------------------------------------------------------ clasificación por reglas
def _sig(x, k=8.0):
    return float(1 / (1 + np.exp(-k * x)))


def style_guess(d):
    t, ln, lt, px, pal = d.get("texture", {}), d.get("lines", {}), d.get("lighting", {}), d.get("pixel_art", {}), d["palette"]["summary"]
    ev = {}
    flat = t.get("flat_fraction") or 0.0
    grain = t.get("grain") or 0.0
    hard = t.get("edge_hardness") or 0.0
    coh = t.get("orientation_coherence") or 0.0
    reg = t.get("regions", {})
    asp = reg.get("aspect_median") or 1.0
    n_pal = sum(1 for c in d["palette"]["colors"] if c["weight"] > 0.02)
    outlined = bool(ln.get("outlined"))
    bands = lt.get("tonal_bands") or 0
    meanL = pal.get("mean_lightness", 0.5)
    chroma = pal.get("mean_chroma", 0.1)
    inner = ln.get("inner_line_density") or 0.0
    s = {}
    s["pixel_art"] = 0.96 if (px.get("is_pixel_art") and (px.get("n_colors_98") or px.get("n_colors") or 999) <= 96) else 0.0
    nonpix = 1.0 - s["pixel_art"]
    s["flat_vector"] = nonpix * _sig(flat - 0.62, 10) * _sig(10 - n_pal, 0.6) * _sig(0.02 - grain, 80)
    s["cel_shaded"] = nonpix * min(1.0, 0.45 * _sig(flat - 0.5, 8) + 0.3 * float(outlined) + 0.25 * float(2 <= bands <= 5))
    s["painterly"] = nonpix * min(1.0, 0.3 * _sig(grain - 0.012, 100) + 0.25 * _sig(asp - 1.8, 3) + 0.25 * _sig(coh - 0.2, 8)
                                  + 0.2 * _sig(0.5 - flat, 8)) * (0.5 if outlined else 1.0)
    s["line_art"] = nonpix * _sig(meanL - 0.82, 14) * _sig(0.05 - chroma, 40) * _sig(inner + (ln.get("outline_coverage") or 0) - 0.12, 12)
    s["smooth_render_or_photo"] = nonpix * _sig(0.4 - flat, 9) * _sig(n_pal - 5, 1.0) * _sig(0.55 - hard, 6) * (0.4 if outlined else 1.0)
    ev["pixel_art"] = [f"cuadrícula {px.get('cell_size')} px, {px.get('n_colors_98') or px.get('n_colors')} colores dominantes"] if s["pixel_art"] else []
    ev["flat_vector"] = [f"planitud {flat:.2f}", f"{n_pal} colores principales", f"grano {grain:.3f}"]
    ev["cel_shaded"] = [f"bandas tonales {bands}", f"delineado {'sí' if outlined else 'no'}", f"planitud {flat:.2f}"]
    ev["painterly"] = [f"grano {grain:.3f}", f"alargamiento de regiones {asp:.2f}", f"coherencia de orientación {coh:.2f}"]
    ev["line_art"] = [f"luminosidad media {meanL:.2f}", f"croma medio {chroma:.3f}", f"líneas internas {inner:.3f}"]
    ev["smooth_render_or_photo"] = [f"planitud {flat:.2f}", f"dureza de borde {hard:.2f}", f"{n_pal} colores"]
    ranked = sorted(s.items(), key=lambda kv: -kv[1])
    top, top_s = ranked[0]
    return {"kind": "estimated", "method": "reglas sobre rasgos medidos",
            "label": top if top_s >= 0.35 else "indeterminado", "scores": {k: round(v, 3) for k, v in ranked},
            "evidence": {k: ev[k] for k in [r[0] for r in ranked[:2]]}}


# ------------------------------------------------------------------ vector de estilo y comparación
VECTOR_FIELDS = ["mean_lightness", "value_contrast", "mean_chroma", "max_chroma", "n_colors", "hue_concentration",
                 "flat_fraction", "grain", "edge_hardness", "orientation_coherence", "orientation_entropy",
                 "scale_1", "scale_2", "scale_4", "scale_8", "scale_16", "outline_coverage", "outline_thickness",
                 "inner_line_density", "tonal_bands", "light_contrast", "softness", "is_pixel_art", "region_width", "region_aspect"]


def style_vector(d):
    t, ln, lt, px, pal = d["texture"], d["lines"], d["lighting"], d["pixel_art"], d["palette"]["summary"]
    sp = t.get("scale_spectrum", {})
    v = [pal.get("mean_lightness", 0), pal.get("value_contrast", 0), pal.get("mean_chroma", 0) * 4, pal.get("max_chroma", 0) * 3,
         pal.get("n_colors", 0) / 16, pal.get("hue_concentration") or 0, t.get("flat_fraction", 0), (t.get("grain") or 0) * 25,
         t.get("edge_hardness", 0), t.get("orientation_coherence", 0), t.get("orientation_entropy", 0),
         sp.get("1.0", 0), sp.get("2.0", 0), sp.get("4.0", 0), sp.get("8.0", 0), sp.get("16.0", 0),
         ln.get("outline_coverage") or 0, min(1, (ln.get("outline_thickness_rel") or 0) * 12), min(1, (ln.get("inner_line_density") or 0) * 8),
         (lt.get("tonal_bands") or 0) / 6, lt.get("contrast") or 0, lt.get("softness") or 0,
         float(px.get("is_pixel_art", False)), min(1, (t.get("regions", {}).get("median_width_rel") or 0) * 8),
         min(1, (t.get("regions", {}).get("aspect_median") or 1) / 4)]
    return np.asarray(v, np.float32)


def compare(da, db):
    """Comparación aspecto por aspecto (nunca un único puntaje). Distancias: 0 = iguales."""
    out = {"palette_delta_e": metrics.palette_distance(da["palette"]["colors"], db["palette"]["colors"]),
           "orientation_hist_distance": metrics.circular_hist_distance(da["texture"]["stroke_orientation_hist"], db["texture"]["stroke_orientation_hist"]),
           "scale_spectrum_l1": float(sum(abs(da["texture"]["scale_spectrum"][k] - db["texture"]["scale_spectrum"][k]) for k in da["texture"]["scale_spectrum"])),
           "flat_fraction_diff": abs(da["texture"]["flat_fraction"] - db["texture"]["flat_fraction"]),
           "outline_both": bool(da["lines"].get("outlined")) == bool(db["lines"].get("outlined")),
           "pixel_art_both": bool(da["pixel_art"]["is_pixel_art"]) == bool(db["pixel_art"]["is_pixel_art"]),
           "same_style_label": da["style_guess"]["label"] == db["style_guess"]["label"]}
    la, lb = da["lighting"], db["lighting"]
    if la.get("available") and lb.get("available") and (la.get("azimuth_coherence") or 0) > 0.12 and (lb.get("azimuth_coherence") or 0) > 0.12:
        d = abs(la["azimuth_deg"] - lb["azimuth_deg"]) % 360
        out["light_azimuth_diff_deg"] = float(min(d, 360 - d))
    sa, sb = da["silhouette"], db["silhouette"]
    if not sa.get("empty") and not sb.get("empty"):
        out["silhouette"] = shape.compare(sa, sb)
    va, vb = style_vector(da), style_vector(db)
    out["style_vector_cosine"] = float(va @ vb / (np.linalg.norm(va) * np.linalg.norm(vb) + 1e-9))
    out["style_vector_l1"] = float(np.abs(va - vb).mean())
    return out
