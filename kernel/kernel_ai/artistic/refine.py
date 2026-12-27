"""Refinamiento del ADN de pincelada por análisis-por-síntesis.

Idea: la cápsula arranca con un ADN derivado de medidas directas de la referencia (mapeo medido → parámetros). Acá se lo mejora:
se pinta una escena de prueba NEUTRA (la misma que se va a usar después: personaje + props + suelo) con el ADN candidato y se
comparan las estadísticas de textura del resultado (espectro de escalas, planitud, dureza de bordes, grano, tamaño de regiones)
con las de la referencia. Búsqueda por coordenadas (pasos multiplicativos) con presupuesto de evaluaciones.

Honestidad: el objetivo y la validación NO comparten información. Se optimiza con el conjunto de rasgos A en la escena de prueba
«pradera» y se valida con rasgos B (orientación, forma de regiones) en otra escena («aldea»). Si no mejora en lo no visto, el
informe lo dice y se conserva el ADN inicial."""
from __future__ import annotations

import copy
import time

import numpy as np

from ..core import jsonio
from ..evaluation import metrics
from ..render import builders, sdf, world
from ..vision import texture
from ..vision.imageio import fit_side, load_rgb
from . import npr
from .capsule import StyleCapsule
from .painter import PainterDNA

BRUSHES = ["oil_bristle", "flat_bristle", "dry_brush", "gouache", "round_soft", "pencil", "charcoal", "marker"]
# (nombre, mínimo, máximo, escala)
PARAMS = [("radius_max", 0.012, 0.09, "log"), ("radius_min", 0.002, 0.03, "log"), ("max_len", 2.0, 14.0, "log"),
          ("curvature", 0.4, 0.95, "lin"), ("jitter_color", 0.0, 0.04, "lin"), ("threshold", 1.5, 8.0, "log"), ("alpha", 0.5, 1.0, "lin")]


# ------------------------------------------------------------------------------------------ escenas de prueba
def probe(kind, size):
    """-> (Scene, fondo RGB). Dos escenas distintas: una para optimizar y otra para validar."""
    if kind == "meadow":
        hero = sdf.place(builders.humanoid({"pose": "idle", "hair": "short", "outfit": "tunic", "held": "staff"}), s=0.78, dx=0.0, dy=0.1)
        tree = sdf.place(world.prop({"kind": "tree"}), s=0.55, dx=-0.3, dy=0.16)
        bush = sdf.place(world.prop({"kind": "bush"}), s=0.32, dx=0.28, dy=0.3)
        sc = sdf.merge(world.ground(), tree, bush, hero)
        return sc, world.sky(size, size, "#7fc4f0", "#e9f6ff")
    house = sdf.place(world.prop({"kind": "house"}), s=0.6, dx=-0.18, dy=0.14)
    fox = sdf.place(world.creature({"species": "fox"}), s=0.55, dx=0.24, dy=0.3)
    pine = sdf.place(world.prop({"kind": "pine"}), s=0.5, dx=0.36, dy=0.1)
    sc = sdf.merge(world.ground(level=0.78), house, pine, fox)
    return sc, world.sky(size, size, "#c9b6e8", "#fbe9d0")


# ------------------------------------------------------------------------------------------ firma de textura y distancia
def signature(img, side):
    t = texture.analyze(img, None, side=side)
    r = t.get("regions", {})
    return {"spec": [t["scale_spectrum"][k] for k in sorted(t["scale_spectrum"], key=float)], "flat": t["flat_fraction"], "hard": t["edge_hardness"],
            "grain": t["grain"], "aww": r.get("area_weighted_width_rel"), "mw": r.get("median_width_rel"), "aspect": r.get("aspect_median"),
            "coh": t["orientation_coherence"], "ent": t["orientation_entropy"], "hist": t["stroke_orientation_hist"]}


def mean_signature(sigs):
    out = {}
    for k in sigs[0]:
        vals = [s[k] for s in sigs if s[k] is not None]
        out[k] = None if not vals else (np.mean(vals, axis=0).tolist() if isinstance(vals[0], list) else float(np.mean(vals)))
    return out


def _logratio(a, b, scale):
    if a is None or b is None:
        return 0.0
    return float(min(1.0, abs(np.log((a + 1e-3) / (b + 1e-3))) / scale))


def distance(sa, sb, which="A"):
    """Distancia por componentes entre dos firmas (0 = iguales). A = rasgos de optimización; B = rasgos reservados para validar."""
    if which == "A":
        parts = {"espectro_de_escalas": float(np.abs(np.asarray(sa["spec"]) - np.asarray(sb["spec"])).sum()),
                 "planitud": abs(sa["flat"] - sb["flat"]), "dureza_de_bordes": abs(sa["hard"] - sb["hard"]),
                 "grano": 0.5 * _logratio(sa["grain"], sb["grain"], 2.0), "ancho_de_regiones": _logratio(sa["aww"], sb["aww"], 1.5)}
    else:
        parts = {"histograma_de_orientacion": float(metrics.circular_hist_distance(sa["hist"], sb["hist"])),
                 "coherencia": abs(sa["coh"] - sb["coh"]), "entropia": abs(sa["ent"] - sb["ent"]),
                 "aspecto_de_regiones": _logratio(sa["aspect"], sb["aspect"], 1.2), "ancho_mediano": _logratio(sa["mw"], sb["mw"], 1.5)}
    return float(np.mean(list(parts.values()))), parts


# ------------------------------------------------------------------------------------------ búsqueda
def _clip_dna(d):
    d = dict(d)
    for name, lo, hi, _ in PARAMS:
        d[name] = float(np.clip(d.get(name, lo), lo, hi))
    d["radius_min"] = float(min(d["radius_min"], d["radius_max"] * 0.6))
    d["min_len"] = float(max(1.5, 0.3 * d["max_len"]))
    d["alpha_fine"] = float(min(d.get("alpha_fine", d["alpha"]), d["alpha"]))
    lay = max(2, int(round(np.log2(d["radius_max"] / d["radius_min"]))) + 1)
    d["n_layers"] = int(np.clip(lay, 2, 6))
    return d


def _with_dna(cap, dna):
    c = copy.copy(cap)
    c.stroke = {**cap.stroke, "dna": dna}
    return c


def _paint_signature(cap, kind, side, time_budget):
    sc, bg = probe(kind, side)
    out = npr.stylize(sc, cap, size=side, bg=bg, painted_bg=True, seed=0, shadow=False, time_budget=time_budget)
    return signature(out.image(), side), out


def refine_capsule(cap: StyleCapsule, images, *, probe_side=224, budget=24, seed=0, time_limit=None, per_eval_seconds=20.0, progress=None):
    """Mejora `cap.stroke['dna']` in situ y devuelve el informe (también queda en cap.fit_report['refine'])."""
    t0 = time.time()
    refs = []
    for im in images:
        rgb, _ = load_rgb(im, max_side=2048)
        refs.append(signature(fit_side(rgb, probe_side), probe_side))
    ref = mean_signature(refs)
    dna0 = _clip_dna(cap.stroke["dna"])
    cache = {}
    evals = [0]

    def objective(dna):
        key = jsonio.digest(dna, 12)
        if key in cache:
            return cache[key]
        sig, _ = _paint_signature(_with_dna(cap, dna), "meadow", probe_side, per_eval_seconds)
        d, parts = distance(sig, ref, "A")
        evals[0] += 1
        cache[key] = (d, parts)
        if progress:
            progress(evals[0], budget, min(v[0] for v in cache.values()))
        return cache[key]

    best, (best_d, best_parts) = dna0, objective(dna0)
    initial = {"distance_A": best_d, "parts_A": best_parts}
    log = [{"eval": 1, "what": "ADN inicial (medido)", "distance_A": round(best_d, 4)}]
    step = 1.45
    stop = lambda: evals[0] >= budget or (time_limit and time.time() - t0 > time_limit)
    sweeps = 0
    while not stop() and sweeps < 4:
        improved = False
        for name, lo, hi, scale in PARAMS + [("brush", None, None, "choice")]:
            if stop():
                break
            cands = []
            if scale == "choice":
                cur = best.get("brush")
                cur = cur if isinstance(cur, str) else (cur[0][0] if cur else "oil_bristle")
                cands = [{**best, "brush": b} for b in BRUSHES if b != cur][: 3 if sweeps else 5]
            else:
                v = best[name]
                for f in ((step, 1 / step) if scale == "log" else ((v + (hi - lo) * 0.12), (v - (hi - lo) * 0.12))):
                    nv = v * f if scale == "log" else f
                    cands.append(_clip_dna({**best, name: float(np.clip(nv, lo, hi))}))
            for c in cands:
                if stop():
                    break
                d, parts = objective(c)
                if d < best_d - 1e-4:
                    log.append({"eval": evals[0], "what": f"{name} → {c.get(name)}", "distance_A": round(d, 4)})
                    best, best_d, best_parts, improved = c, d, parts, True
        sweeps += 1
        step = 1 + (step - 1) * 0.55
        if not improved and sweeps > 1:
            break
    # validación con rasgos y escena NO usados en la optimización
    val = {}
    for tag, dna in (("inicial", dna0), ("refinado", best)):
        sig, _ = _paint_signature(_with_dna(cap, dna), "village", probe_side, per_eval_seconds)
        dA, _ = distance(sig, ref, "A")
        dB, partsB = distance(sig, ref, "B")
        val[tag] = {"distance_A_otra_escena": round(dA, 4), "distance_B_reservada": round(dB, 4), "parts_B": {k: round(v, 4) for k, v in partsB.items()}}
    gain_A = val["inicial"]["distance_A_otra_escena"] - val["refinado"]["distance_A_otra_escena"]
    gain_B = val["inicial"]["distance_B_reservada"] - val["refinado"]["distance_B_reservada"]
    accepted = bool(best is not dna0 and gain_A > 0 and gain_B > -0.01)
    report = {"method": "análisis-por-síntesis (búsqueda por coordenadas)", "evals": evals[0], "probe_side": probe_side,
              "initial": {"distance_A": round(initial["distance_A"], 4), "parts_A": {k: round(v, 4) for k, v in initial["parts_A"].items()}},
              "final": {"distance_A": round(best_d, 4), "parts_A": {k: round(v, 4) for k, v in best_parts.items()}},
              "validation": val, "gain_A_unseen_scene": round(gain_A, 4), "gain_B_reserved_features": round(gain_B, 4),
              "accepted": accepted, "log": log, "seconds": round(time.time() - t0, 1),
              "note": "Se acepta el ADN refinado solo si mejora en una escena distinta y no empeora los rasgos reservados."}
    if accepted:
        cap.stroke = {**cap.stroke, "dna": best}
    else:
        cap.stroke = {**cap.stroke, "dna": dna0}
    cap.fit_report = {**cap.fit_report, "dna_source": ("refinado por análisis-por-síntesis" if accepted else "medido (el refinado no mejoró en lo no visto)"),
                      "refine": report}
    return report
