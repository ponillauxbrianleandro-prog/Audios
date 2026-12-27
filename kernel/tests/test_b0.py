"""B0 (modo quick) como prueba automática: cada comprobación se ejecuta sola y debe pasar con sus controles negativos.
Las comprobaciones 7, 9 y 10 pintan imágenes y entrenan: van marcadas `slow` (pytest -m slow)."""
import json

import pytest

from kernel_ai.evaluation import b0, hardware


def _run(n):
    rep = b0.run("quick", [n])
    c = rep["checks"][0]
    bad = [x for x in c["criteria"] + c["controls"] if not x["ok"]]
    assert c["status"] == "pass", f"B0-{n} {c.get('name')}: {c.get('error') or [(x['name'], x['value']) for x in bad]}"
    assert c["criteria"], "una comprobación sin criterios no prueba nada"
    return c


@pytest.mark.parametrize("n", [1, 2, 3, 4, 5, 6, 8])
def test_b0_quick_check(n):
    c = _run(n)
    if n in (1, 2, 3, 4, 5, 6, 8):
        assert c["controls"], "falta un control negativo / de validez"


@pytest.mark.slow
def test_b0_quick_7():
    _run(7)


@pytest.mark.slow
def test_b0_quick_9_10():
    rep = b0.run("quick", [9, 10])
    assert [c["status"] for c in rep["checks"]] == ["pass", "pass"], [(c["id"], c.get("error"), [x["name"] for x in c["criteria"] + c["controls"] if not x["ok"]]) for c in rep["checks"]]
    assert rep["summary"]["gate"] == "pass"


def test_b0_report_is_strict_json_and_honest(tmp_path):
    rep = b0.run("quick", [1, 6], out=tmp_path)
    txt = (tmp_path / "b0_quick.json").read_text(encoding="utf-8")
    json.loads(txt)                                     # JSON válido (la salida usa allow_nan=False)
    md = (tmp_path / "b0_quick.md").read_text(encoding="utf-8")
    assert "prueba de humo" in md and "Compuerta" in md
    assert rep["summary"]["gate"] == "pass"


def test_b0_an_exception_counts_as_failure(monkeypatch):
    def boom(P, ctx):
        raise RuntimeError("falla simulada")
    monkeypatch.setattr(b0, "CHECKS", [(1, boom)])
    rep = b0.run("quick", [1])
    assert rep["checks"][0]["status"] == "fail" and rep["summary"]["gate"] == "fail"


def test_b0_skip_is_not_a_pass_in_full(monkeypatch):
    def skipper(P, ctx):
        T = b0.Check(1, "x", "y")
        T.skip("no disponible")
        return T
    monkeypatch.setattr(b0, "CHECKS", [(1, skipper)])
    assert b0.run("quick", [1])["summary"]["gate"] == "pass"       # en quick, omitir no rompe
    assert b0.run("full", [1], data=None)["summary"]["gate"] == "fail"   # en full, omitir cuenta como no superado


def test_check_without_criteria_fails():
    T = b0.Check(1, "vacía", "no mide nada")
    assert T.finish()["status"] == "fail"


def test_a_failed_control_fails_the_check():
    T = b0.Check(1, "x", "y")
    T.crit("ok", 1, ">=", 0)
    T.ctrl("el control no se cumple", 0, ">=", 1)
    assert T.finish()["status"] == "fail"


def test_hardware_audit_is_read_only_and_complete():
    a = hardware.audit()
    assert a["tier"] in ("gpu", "cpu_medium", "cpu_small", "inference")
    assert a["cpu"]["logical_cores"] >= 1 and "libs" in a and "training_plan" in a
    json.dumps(a, allow_nan=False)
