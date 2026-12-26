"""Cápsula de estilo: lo que Kernel «aprende» de una o varias referencias, en un formato pequeño, versionado y portable
(archivo JSON, carpeta/rama de git o bloque de texto pegable). Contiene paleta, estructura de valores y luz, delineado, ADN de
pincelada (parámetros del pintor), rasgos de forma, reglas de pixel art y un vector de estilo. NO contiene píxeles de las referencias."""
from __future__ import annotations

import math
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np

from ..core import jsonio
from ..vision import color, describe as D, palette as PAL
from .painter import PainterDNA

SCHEMA = "kernel.capsule/1"
KIND_TEXT = "STYLE"
MODES = ("painterly", "smooth", "flat", "cel", "line", "pixel")
LABEL_TO_MODE = {"pixel_art": "pixel", "flat_vector": "flat", "cel_shaded": "cel", "painterly": "painterly", "line_art": "line",
                 "smooth_render_or_photo": "smooth", "indeterminado": "smooth"}
LIMITS = ["Aprendido de pocas referencias: describe rasgos medibles (paleta, trazo, luz, línea), no el «estilo» completo del artista.",
          "La cápsula no contiene píxeles de las referencias, solo estadísticas y parámetros.",
          "La luz y la silueta de las referencias son estimaciones."]


@dataclass
class StyleCapsule:
    name: str = "estilo"
    mode: str = "painterly"
    palette: list = field(default_factory=list)       # [{"hex","oklab","weight","L","C","h"}]
    paper: str = "#f4efe6"                            # color de fondo/papel
    tone: dict = field(default_factory=dict)
    line: dict = field(default_factory=dict)
    stroke: dict = field(default_factory=dict)        # {"dna": {...}, "stats": {...}}
    shape: dict = field(default_factory=dict)
    pixel: dict = field(default_factory=dict)
    embedding: list = field(default_factory=list)
    sources: list = field(default_factory=list)       # [{"content_sha256","origin","license","note"}]
    fit_report: dict = field(default_factory=dict)
    created: str = ""
    schema: str = SCHEMA
    limits: list = field(default_factory=lambda: list(LIMITS))
    model: dict | None = None                         # pesos opcionales pequeños (política de pincel) en base64/npz

    # ---------------------------------------------------------------- acceso cómodo
    def dna(self) -> PainterDNA:
        return PainterDNA.from_dict(self.stroke.get("dna", {}))

    @property
    def id(self) -> str:
        core = {k: v for k, v in self.to_dict().items() if k not in ("created", "name", "fit_report")}
        return jsonio.digest(core, 10)

    def palette_rgb(self):
        return np.array([color.hex_to_rgb(p["hex"]) for p in self.palette], np.float32)

    def palette_lab(self):
        return np.array([p["oklab"] for p in self.palette], np.float32)

    # ---------------------------------------------------------------- serialización
    def to_dict(self):
        d = asdict(self)
        return d

    @staticmethod
    def from_dict(d):
        d = dict(d)
        if d.get("schema") != SCHEMA:
            raise ValueError(f"cápsula de formato desconocido: {d.get('schema')!r} (se esperaba {SCHEMA})")
        known = StyleCapsule.__dataclass_fields__
        return StyleCapsule(**{k: v for k, v in d.items() if k in known})

    def save(self, path):
        return jsonio.write_json(path, self.to_dict())

    @staticmethod
    def load(path):
        return StyleCapsule.from_dict(jsonio.read_json(path))

    def to_text(self):
        d = self.to_dict()
        d.pop("model", None)
        return jsonio.to_text_block(KIND_TEXT, d)

    @staticmethod
    def from_text(text):
        return StyleCapsule.from_dict(jsonio.from_text_block(text, KIND_TEXT))

    def summary_es(self):
        s = self.stroke.get("dna", {})
        parts = {"painterly": "pictórico (pinceladas visibles)", "smooth": "suave / degradados", "flat": "plano / vectorial",
                 "cel": "cel-shading (bandas de luz)", "line": "dibujo de línea", "pixel": "pixel art"}[self.mode]
        txt = [f"Estilo {parts}"]
        qual = ", ".join(x for x in (self.tone.get("key"), self.tone.get("saturation")) if x)
        txt.append(f"paleta de {len(self.palette)} colores" + (f" ({qual})" if qual else ""))
        if self.line.get("outlined"):
            txt.append(f"con delineado {'de color' if self.line.get('colored') else 'oscuro'}")
        if self.mode in ("painterly", "smooth"):
            txt.append(f"pincel «{s.get('brush')}», {s.get('n_layers')} capas de grueso a fino")
        if self.mode == "pixel":
            txt.append(f"cuadrícula de {self.pixel.get('grid_w')} px de ancho, {self.pixel.get('n_colors')} colores")
        return "; ".join(txt) + "."


# ------------------------------------------------------------------------------------------ ajuste desde imágenes
def _avg(vals, default=None):
    v = [x for x in vals if x is not None]
    return float(np.mean(v)) if v else default


def _circ_mean_deg(angs, weights):
    a = np.radians(np.asarray(angs, float)); w = np.asarray(weights, float)
    if w.sum() <= 0:
        return None
    return float(np.degrees(np.arctan2((w * np.sin(a)).sum(), (w * np.cos(a)).sum())) % 360)


def aggregate(descs):
    """Estadísticas medias de varias descripciones (una por imagen)."""
    t = [d["texture"] for d in descs]
    reg = [x.get("regions", {}) for x in t]
    st = {
        "flat_fraction": _avg([x.get("flat_fraction") for x in t], 0.3), "grain": _avg([x.get("grain") for x in t], 0.01),
        "edge_hardness": _avg([x.get("edge_hardness") for x in t], 0.6), "orientation_coherence": _avg([x.get("orientation_coherence") for x in t], 0.2),
        "orientation_entropy": _avg([x.get("orientation_entropy") for x in t], 0.9), "dominant_stroke_deg": _circ_mean_deg([x.get("dominant_stroke_deg", 0) * 2 for x in t], [x.get("orientation_coherence", 0.1) for x in t]),
        "region_width_rel": _avg([r.get("median_width_rel") for r in reg], 0.03), "region_width_area_rel": _avg([r.get("area_weighted_width_rel") for r in reg], 0.08),
        "region_length_rel": _avg([r.get("median_length_rel") for r in reg], 0.06), "region_aspect": _avg([r.get("aspect_median") for r in reg], 1.8),
        "scale_spectrum": {k: _avg([x["scale_spectrum"][k] for x in t], 0.2) for k in t[0]["scale_spectrum"]},
        "orientation_hist": [float(v) for v in np.mean([x["stroke_orientation_hist"] for x in t], axis=0)],
    }
    if st["dominant_stroke_deg"] is not None:
        st["dominant_stroke_deg"] = st["dominant_stroke_deg"] / 2
    return st


def dna_from_stats(st, mode, outlined=False):
    aw, mw, asp = st["region_width_area_rel"], st["region_width_rel"], max(1.0, st["region_aspect"])
    grain, hard, coh, flat = st["grain"] or 0.01, st["edge_hardness"], st["orientation_coherence"], st["flat_fraction"]
    radius_max = float(np.clip(aw * 0.5, 0.02, 0.075))
    radius_min = float(np.clip(mw * 0.22, 0.0025, radius_max * 0.5))
    n_layers = int(np.clip(round(math.log2(radius_max / radius_min)) + 1, 3, 6))
    max_len = float(np.clip(asp * 2.0, 2.5, 11.0))
    dna = dict(radius_max=radius_max, radius_min=radius_min, n_layers=n_layers, max_len=max_len, min_len=max(1.5, 0.3 * max_len),
               curvature=float(np.clip(0.55 + 0.4 * coh, 0.5, 0.92)), seed=0)
    if st["orientation_entropy"] < 0.72 and coh > 0.55 and st["dominant_stroke_deg"] is not None:
        dna.update(orientation="fixed", fixed_angle=math.radians(st["dominant_stroke_deg"]))
    if mode == "painterly":
        brush = "oil_bristle"
        if grain > 0.022 and hard < 0.55:
            brush = "dry_brush"
        elif asp > 2.4:
            brush = "flat_bristle"
        dna.update(brush=brush, alpha=0.95, alpha_fine=0.9, threshold=4.0, jitter_color=float(np.clip(grain * 0.6 + 0.004, 0.004, 0.03)), edge_tol=14.0)
    elif mode == "smooth":
        dna.update(brush="round_soft", alpha=0.75, alpha_fine=0.6, threshold=3.0, jitter_color=0.004, edge_tol=16.0, curvature=0.9, max_len=5.0)
    elif mode in ("flat", "cel"):
        dna.update(brush="gouache", alpha=1.0, alpha_fine=1.0, threshold=6.0, jitter_color=0.002, edge_tol=8.0, n_layers=min(n_layers, 4), underpaint_brush=None, max_len=min(max_len, 6.0))
    elif mode == "line":
        dna.update(brush="pencil", alpha=0.9, alpha_fine=0.9, threshold=5.0, jitter_color=0.01, edge_tol=12.0)
    return PainterDNA.from_dict(dna)


def _tone_from(descs):
    L = [d["lighting"] for d in descs if d["lighting"].get("available")]
    pal = [d["palette"]["summary"] for d in descs]
    coh = [x.get("azimuth_coherence", 0) for x in L]
    az = _circ_mean_deg([x["azimuth_deg"] for x in L], coh) if L and max(coh) > 0.12 else None
    shifts = [x["shadow_hue_shift_deg"] for x in L if x.get("shadow_hue_shift_deg") is not None]
    bands = [x["tonal_bands"] for x in L if x.get("tonal_bands")]
    return {
        "light_azimuth_deg": az if az is not None else 135.0,       # 135° ≈ luz desde arriba-izquierda por defecto
        "light_known": az is not None,
        "bands": int(np.median(bands)) if bands else 0,
        "contrast": _avg([x.get("contrast") for x in L], 0.4),
        "softness": _avg([x.get("softness") for x in L], 0.5),
        "shadow_hue_shift_deg": float(np.clip(np.median(shifts), -45, 45)) if shifts else 0.0,
        "rim": _avg([x.get("rim_light") for x in L], 0.0),
        "mean_lightness": _avg([p.get("mean_lightness") for p in pal], 0.6),
        "mean_chroma": _avg([p.get("mean_chroma") for p in pal], 0.09),
        "value_contrast": _avg([p.get("value_contrast") for p in pal], 0.5),
        "key": "", "saturation": "",
        "scheme": pal[0].get("scheme", "") if len({p.get("scheme", "") for p in pal}) == 1 else "variada",
    }


def _label_tone(tone: dict) -> dict:
    """Etiquetas cualitativas (clave, saturación) calculadas desde los números promediados."""
    from ..vision import palette as _pal
    tone["key"] = _pal.key_label(float(tone.get("mean_lightness", 0.6)))
    tone["saturation"] = _pal.saturation_label(float(tone.get("mean_chroma", 0.09)))
    return tone


def _line_from(descs):
    L = [d["lines"] for d in descs if d["lines"].get("available")]
    if not L:
        return {"outlined": False}
    outlined = np.mean([bool(x.get("outlined")) for x in L]) >= 0.5
    th = _avg([x.get("outline_thickness_rel") for x in L if x.get("outlined")], 0.02)
    cols = [x["ink_color"] for x in L if x.get("ink_color") and x.get("outlined")]
    return {"outlined": bool(outlined), "thickness_rel": float(np.clip(th, 0.006, 0.06)),
            "color": cols[0] if cols else "#1f1a24", "colored": bool(np.mean([bool(x.get("colored_outline")) for x in L]) >= 0.5),
            "variation": float(np.clip(_avg([x.get("thickness_variation") for x in L if x.get("outlined")], 0.3), 0.1, 0.6)),
            "inner_density": _avg([x.get("inner_line_density") for x in L], 0.0), "edge_hardness": _avg([x.get("edge_hardness") for x in L], 0.7)}


def _pixel_from(descs):
    P = [d["pixel_art"] for d in descs if d["pixel_art"].get("is_pixel_art")]
    if not P:
        return {"is_pixel": False}
    cell = int(np.median([p["cell_size"] or 1 for p in P]))
    w = descs[0]["image"]["width"]
    grid_w = int(np.clip(round(w / max(1, cell)), 16, 192))
    return {"is_pixel": True, "cell": cell, "grid_w": grid_w, "n_colors": int(np.median([p.get("n_colors_98") or p["n_colors"] or 16 for p in P])),
            "dithering": _avg([p.get("dithering") for p in P], 0.0), "antialiasing": _avg([p.get("antialiasing") for p in P], 0.0)}


def _shape_from(descs):
    S = [d["silhouette"] for d in descs if not d["silhouette"].get("empty") and d["subject"].get("background_uniformity", 0) > 0.6]
    if not S:
        return {}
    return {"angularity": _avg([s.get("angularity") for s in S], None), "compactness": _avg([s.get("compactness") for s in S], None),
            "symmetry_lr": _avg([s.get("symmetry_lr") for s in S], None), "limb_fraction": _avg([s.get("limb_fraction") for s in S], None),
            "thickness_mean": _avg([s.get("thickness_mean") for s in S], None)}


def fit_from_descriptions(descs, name="estilo", *, mode=None, origin="user", license="desconocida", note=""):
    votes = {}
    for d in descs:
        m = LABEL_TO_MODE.get(d["style_guess"]["label"], "smooth")
        votes[m] = votes.get(m, 0) + 1
    mode = mode or max(votes, key=votes.get)
    pal_pool = []
    for d in descs:
        for c in d["palette"]["colors"]:
            if mode == "pixel" and c.get("accent"):
                continue            # el pixel art tiene una paleta cerrada y exacta: los píxeles sueltos de borde o de compresión no son «acentos»
            pal_pool.append({**c, "weight": c["weight"] / len(descs)})
    if mode == "pixel":
        tot = sum(c["weight"] for c in pal_pool) or 1.0
        pal_pool = [{**c, "weight": c["weight"] / tot} for c in pal_pool]
    palette = _merge_palettes([pal_pool], 10)
    st = aggregate(descs)
    line = _line_from(descs)
    dna = dna_from_stats(st, mode, line.get("outlined", False))
    bgs = [d["palette"]["roles"].get("light") for d in descs]
    cap = StyleCapsule(
        name=name, mode=mode, palette=palette, paper=_paper_color(descs), tone=_label_tone(_tone_from(descs)), line=line,
        stroke={"dna": dna.to_dict(), "stats": st}, shape=_shape_from(descs), pixel=_pixel_from(descs),
        embedding=[float(v) for v in np.mean([D.style_vector(d) for d in descs], axis=0)],
        sources=[{"content_sha256": d["image"]["content_sha256"], "origin": origin, "license": license, "note": note,
                  "size": [d["image"]["width"], d["image"]["height"]]} for d in descs],
        fit_report={"style_votes": votes, "n_images": len(descs), "dna_source": "mapeo medido->ADN (sin refinar)"},
        created=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    return cap


def _paper_color(descs):
    for d in descs:
        if d["subject"].get("background_uniformity", 0) > 0.8 and d["palette"]["roles"].get("light"):
            return d["palette"]["roles"]["light"]
    light = [p for d in descs for p in d["palette"]["colors"] if p["L"] > 0.85 and not p.get("accent")]      # un acento (el cielo, una nube) no es el papel
    return light[0]["hex"] if light else "#f4efe6"


def _merge_accents(pools, n=4, merge_de=7.0):
    """Los acentos (chicos y vivos) no entran al k-means por área —los absorbería un color grande—: se juntan aparte y se conservan los que más se ven."""
    items = sorted((c for pool in pools for c in pool if c.get("accent") and c["weight"] > 0), key=lambda c: -c["weight"] * c["C"])     # peso 0 = esa cápsula no entra a la mezcla: sus acentos tampoco
    keep: list[dict] = []
    for c in items:
        for kc in keep:
            if color.delta_e(c["oklab"], kc["oklab"]) < merge_de:
                tot = kc["weight"] + c["weight"]
                kc["oklab"] = [float((a * kc["weight"] + b * c["weight"]) / tot) for a, b in zip(kc["oklab"], c["oklab"])]
                kc["weight"] = tot
                break
        else:
            keep.append({"oklab": list(c["oklab"]), "weight": float(c["weight"]), "accent": c["accent"] if isinstance(c["accent"], str) else "vivid"})
    out = []
    for kc in keep[:n]:
        lab = np.asarray(kc["oklab"], np.float32)
        lch = color.to_oklch(lab)
        out.append({"hex": color.rgb_to_hex(color.oklab_to_rgb(lab)), "oklab": [float(x) for x in lab], "weight": kc["weight"], "L": float(lch[0]), "C": float(lch[1]), "h": float(lch[2]), "accent": kc["accent"]})
    return out


def _merge_palettes(pools, k=10, merge_de=4.0):
    acc = _merge_accents(pools)
    pools = [[c for c in pool if not c.get("accent")] for pool in pools]
    main = _merge_main(pools, k, merge_de)
    if not acc or not main:
        return main or acc
    share = min(0.5, sum(a["weight"] for a in acc))         # parte de los píxeles que ocupan (promedio entre las imágenes); los de fondo se reparten el resto
    tot = sum(a["weight"] for a in acc)
    for o in main:
        o["weight"] *= 1.0 - share
    for a in acc:
        a["weight"] = a["weight"] / tot * share
    return main + acc


def _merge_main(pools, k=10, merge_de=4.0):
    pts, w = [], []
    for pool in pools:
        for c in pool:
            pts.append(c["oklab"]); w.append(c["weight"])
    pts = np.asarray(pts, np.float32); w = np.asarray(w, np.float32)
    k = min(k, len(pts))
    cent, lbl, _ = PAL.kmeans(pts, k, weights=w, seed=0)
    wts = np.array([w[lbl == i].sum() for i in range(len(cent))])
    order = np.argsort(-wts)
    out = []
    for i in order:
        if wts[i] <= 0:
            continue
        c = cent[i]
        if any(color.delta_e(c, np.asarray(o["oklab"])) < merge_de for o in out):
            continue
        lch = color.to_oklch(c)
        out.append({"hex": color.rgb_to_hex(color.oklab_to_rgb(c)), "oklab": [float(x) for x in c], "weight": float(wts[i] / wts.sum()),
                    "L": float(lch[0]), "C": float(lch[1]), "h": float(lch[2])})
    s = sum(o["weight"] for o in out)
    for o in out:
        o["weight"] /= s
    return out


def fit(images, name="estilo", *, mode=None, origin="user", license="desconocida", note="", refine=False, **kw):
    """Aprende una cápsula de una o varias imágenes (rutas, bytes, PIL o arreglos)."""
    descs = [D.describe(im) for im in images]
    cap = fit_from_descriptions(descs, name, mode=mode, origin=origin, license=license, note=note)
    if refine and cap.mode in ("painterly", "smooth", "flat", "cel", "line"):
        from . import refine as R
        R.refine_capsule(cap, images, **kw)
    return cap


# ------------------------------------------------------------------------------------------ combinar estilos
def blend(caps, weights=None, name=None):
    """Mezcla varias cápsulas: paleta unida y reagrupada, parámetros numéricos promediados con pesos, categorías por mayoría ponderada."""
    caps = list(caps)
    w = np.ones(len(caps)) if weights is None else np.asarray(weights, float)
    w = w / w.sum()
    pools = [[{**c, "weight": c["weight"] * wi} for c in cap.palette] for cap, wi in zip(caps, w)]
    palette = _merge_palettes(pools, 10)

    def mix_num(getter):
        vals = [(getter(c), wi) for c, wi in zip(caps, w) if getter(c) is not None]
        if not vals:
            return None
        ws = sum(v[1] for v in vals)
        return float(sum(v[0] * v[1] for v in vals) / ws)

    def vote(getter):
        acc = {}
        for c, wi in zip(caps, w):
            acc[getter(c)] = acc.get(getter(c), 0) + wi
        return max(acc, key=acc.get)

    mode = vote(lambda c: c.mode)
    dnas = [c.dna().to_dict() for c in caps]
    dna = dict(dnas[int(np.argmax(w))])
    for k in ("radius_max", "radius_min", "max_len", "min_len", "curvature", "alpha", "alpha_fine", "threshold", "threshold_fine", "jitter_color", "jitter_angle", "edge_tol", "step", "f_sigma"):
        v = mix_num(lambda c, k=k: c.dna().to_dict().get(k))
        if v is not None:
            dna[k] = v
    dna["n_layers"] = int(round(mix_num(lambda c: c.dna().n_layers)))
    brushes = {}
    for c, wi in zip(caps, w):
        b = c.dna().brush
        for nm, bw in ([(b, 1.0)] if isinstance(b, str) else [(x[0], x[1]) for x in b]):
            brushes[nm] = brushes.get(nm, 0) + wi * bw
    dna["brush"] = [[n, float(v)] for n, v in sorted(brushes.items(), key=lambda t: -t[1])] if len(brushes) > 1 else next(iter(brushes))
    tone = {k: mix_num(lambda c, k=k: c.tone.get(k)) for k in ("light_azimuth_deg", "contrast", "softness", "shadow_hue_shift_deg", "rim", "mean_lightness", "mean_chroma", "value_contrast")}
    tone["bands"] = int(round(mix_num(lambda c: c.tone.get("bands", 0)) or 0))
    tone["light_known"] = any(c.tone.get("light_known") for c in caps)
    schemes = {c.tone.get("scheme", "") for c in caps}
    tone["scheme"] = next(iter(schemes)) if len(schemes) == 1 else "variada"
    _label_tone(tone)
    outlined = sum(wi for c, wi in zip(caps, w) if c.line.get("outlined")) >= 0.5
    line = {"outlined": bool(outlined), "thickness_rel": mix_num(lambda c: c.line.get("thickness_rel")) or 0.02,
            "color": caps[int(np.argmax(w))].line.get("color", "#1f1a24"), "colored": bool(vote(lambda c: bool(c.line.get("colored")))),
            "variation": mix_num(lambda c: c.line.get("variation")) or 0.3}
    pix = {"is_pixel": False}
    if sum(wi for c, wi in zip(caps, w) if c.pixel.get("is_pixel")) >= 0.5:
        src = [c for c in caps if c.pixel.get("is_pixel")][0]
        pix = dict(src.pixel)
    emb = np.sum([np.asarray(c.embedding) * wi for c, wi in zip(caps, w) if c.embedding], axis=0)
    out = StyleCapsule(name=name or " + ".join(c.name for c in caps), mode=mode, palette=palette, paper=caps[int(np.argmax(w))].paper, tone=tone, line=line,
                       stroke={"dna": dna, "stats": caps[int(np.argmax(w))].stroke.get("stats", {})}, shape=caps[int(np.argmax(w))].shape, pixel=pix,
                       embedding=[float(v) for v in emb], sources=[s for c in caps for s in c.sources],
                       fit_report={"blend_of": [{"name": c.name, "id": c.id, "weight": float(wi)} for c, wi in zip(caps, w)]},
                       created=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    return out
