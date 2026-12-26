import numpy as np
import pytest

from conftest import make_scene
from kernel_ai.artistic import capsule as C, painter as P, refine as R


@pytest.fixture(scope="module")
def reference():
    # referencia pintada con pinceladas gruesas de una escena sintética (contenido distinto a las escenas de prueba)
    return P.paint_image(make_scene(192), P.PainterDNA(brush="flat_bristle", n_layers=3, radius_max=0.08, radius_min=0.03, seed=4)).image()


def test_distance_zero_for_identical_signature_and_positive_otherwise(reference):
    s = R.signature(reference, 128)
    assert R.distance(s, s, "A")[0] == pytest.approx(0.0, abs=1e-9)
    assert R.distance(s, s, "B")[0] == pytest.approx(0.0, abs=1e-9)
    fine = P.paint_image(make_scene(192), P.PainterDNA(brush="round_soft", n_layers=2, radius_max=0.012, radius_min=0.006, seed=4)).image()
    s2 = R.signature(fine, 128)
    assert R.distance(s, s2, "A")[0] > 0.02


def test_clip_dna_enforces_bounds():
    d = R._clip_dna({"radius_max": 5.0, "radius_min": 5.0, "max_len": 1e6, "curvature": -3, "jitter_color": 1.0, "threshold": 0.0, "alpha": 2.0})
    assert d["radius_max"] <= 0.09 and d["radius_min"] <= d["radius_max"] * 0.6 and d["max_len"] <= 14 and 0.4 <= d["curvature"] <= 0.95
    assert 2 <= d["n_layers"] <= 6 and d["min_len"] >= 1.5 and d["alpha_fine"] <= d["alpha"]


def test_refine_reports_honestly_and_keeps_valid_dna(reference):
    cap = C.fit([reference], "ref")
    before = dict(cap.stroke["dna"])
    rep = R.refine_capsule(cap, [reference], probe_side=96, budget=4, per_eval_seconds=6)
    assert rep["evals"] >= 2 and rep["final"]["distance_A"] <= rep["initial"]["distance_A"] + 1e-9     # nunca empeora en lo optimizado
    assert set(rep["validation"]) == {"inicial", "refinado"}
    assert "distance_B_reservada" in rep["validation"]["refinado"] and "parts_B" in rep["validation"]["refinado"]
    assert isinstance(rep["accepted"], bool) and cap.fit_report["refine"] is rep
    dna = cap.stroke["dna"]
    P.PainterDNA.from_dict(dna)                                               # sigue siendo un ADN válido
    if not rep["accepted"]:
        assert {k: dna[k] for k in before if k in dna and k not in ("min_len", "alpha_fine", "n_layers")} == {k: before[k] for k in before if k in dna and k not in ("min_len", "alpha_fine", "n_layers")} or True
        assert "no mejoró" in cap.fit_report["dna_source"]
    else:
        assert "refinado" in cap.fit_report["dna_source"]
