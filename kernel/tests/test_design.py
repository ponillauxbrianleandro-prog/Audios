"""De la investigación al diseño: la tabla de capacidades no puede mentir (módulos y pruebas que cita tienen que existir), el resumen sale de las cifras
agregadas sin nombres de juegos, y el proyecto exportado lleva DESIGN.md solo si hubo investigación."""
import json
import re

import pytest

from kernel_ai.game import design, rojo
from kernel_ai.game.spec import GameSpec


def research(patterns: dict, n=12, combos=None) -> dict:
    """Investigación sintética con la misma forma que `roblox.research(...)`, con nombres de juegos que NO deben aparecer en el resumen."""
    return {"kind": "estimated", "source": "apis públicas de prueba", "queried_at_utc": "2026-01-01T00:00:00Z", "n": n,
            "games": [{"universe_id": 1, "name": "Nombre Secreto de Juego Ajeno", "players": 1000}],
            "aggregate": {"n_games": n, "min_strength": 2, "patterns": patterns, "top_combos": combos or []}}


def rows(**tags):
    return [{"tag": k, "share": v} for k, v in tags.items()]


def test_la_tabla_de_capacidades_apunta_a_modulos_y_pruebas_que_existen():
    assert design.validate_capabilities() == []


def test_control_negativo_una_afirmacion_falsa_se_detecta(monkeypatch):
    falso = dict(design.IMPLEMENTED)
    falso["loop:imaginario"] = ("implemented", "algo", "something", ["ModuloQueNoExiste"], ["prueba_que_no_existe"])
    monkeypatch.setattr(design, "IMPLEMENTED", falso)
    errs = design.validate_capabilities()
    assert any("ModuloQueNoExiste" in e for e in errs) and any("prueba_que_no_existe" in e for e in errs)
    # y una etiqueta que figura como implementada y como no implementada también
    contradictorio = dict(design.NOT_IMPLEMENTED)
    contradictorio["loop:upgrade"] = ("x", "y")
    monkeypatch.setattr(design, "IMPLEMENTED", dict(design.IMPLEMENTED))
    monkeypatch.setattr(design, "NOT_IMPLEMENTED", contradictorio)
    assert any("loop:upgrade" in e for e in design.validate_capabilities())


def test_cada_decision_tiene_estado_y_explicacion_en_ambos_idiomas():
    for tag in list(design.IMPLEMENTED) + list(design.NOT_IMPLEMENTED) + ["genre:terror_inventado"]:
        d = design.decide(tag)
        assert d["status"] in design.STATUS_NAMES
        assert d["es"] and d["en"] and d["es"] != d["en"]
        if d["status"] in ("implemented", "partial"):
            assert d["modules"] and d["tests"], tag
        else:
            assert d["modules"] == [] and d["tests"] == [], tag
    assert design.decide("genre:terror_inventado")["status"] == "out_of_scope"
    assert design.decide("loop:trade")["status"] == "not_implemented"
    assert design.decide("social:friends_coop")["status"] == "partial"
    assert design.decide("loop:hatch_open")["status"] == "implemented"


def test_resumen_pondera_la_cobertura_y_descarta_lo_raro():
    r = research({"loop": rows(hatch_open=0.5, trade=0.3, inventado=0.2, raro=0.01), "social": rows(friends_coop=0.2)})
    b = design.brief(r, min_share=0.03)
    tags = {d["tag"]: d for d in b["decisions"]}
    assert "loop:raro" not in tags, "por debajo del mínimo no entra"
    assert tags["loop:hatch_open"]["status"] == "implemented" and tags["loop:trade"]["status"] == "not_implemented"
    assert tags["loop:inventado"]["status"] == "out_of_scope" and tags["social:friends_coop"]["status"] == "partial"
    # (0.5 completo + 0.2 parcial al 50 %) / (0.5 + 0.3 + 0.2 + 0.2)
    assert b["coverage"] == pytest.approx((0.5 + 0.1) / 1.2, abs=1e-3)
    assert [d["share"] for d in b["decisions"]] == sorted((d["share"] for d in b["decisions"]), reverse=True)
    assert b["kind"] == "estimated" and b["n_games"] == 12


def test_resumen_sin_patrones_no_divide_por_cero():
    b = design.brief(research({}))
    assert b["decisions"] == [] and b["coverage"] == 0.0
    assert "| " in design.markdown(b, "X", "es")


def test_el_resumen_no_filtra_nombres_de_juegos_ajenos():
    r = research({"loop": rows(hatch_open=0.5)})
    b = design.brief(r)
    assert "Nombre Secreto" not in json.dumps(b, ensure_ascii=False)
    for lang in ("es", "en"):
        assert "Nombre Secreto" not in design.markdown(b, "Mi Juego", lang)


@pytest.mark.parametrize("lang", ["es", "en"])
def test_markdown_completo_y_sin_marcas_sin_resolver(lang):
    r = research({"genre": rows(simulator=0.5, pets_collect=0.3, roleplay=0.2), "loop": rows(hatch_open=0.2, trade=0.1)}, combos=[{"tags": ["genre:simulator", "genre:pets_collect"], "share": 0.25}])
    b = design.brief(r)
    md = design.markdown(b, "Jardín de Luz", lang)
    assert md.startswith("# Jardín de Luz")
    for d in b["decisions"]:
        assert d["tag"] in md
    assert "{" not in md and "}" not in md
    assert not re.search(r"\b(None|nan|inf)\b", md), "valores rotos en el texto"
    # tabla bien formada: todas las filas con las mismas columnas
    tabla = [ln for ln in md.splitlines() if ln.startswith("|")]
    assert len(tabla) == len(b["decisions"]) + 2 and len({ln.count("|") for ln in tabla}) == 1
    assert (design.ORIGINALITY_ES if lang == "es" else design.ORIGINALITY_EN) in md
    for limite in b["limits"][lang]:
        assert limite in md
    assert ("estimación" if lang == "es" else "estimate") in md


def test_el_markdown_en_espanol_y_en_ingles_difieren_en_el_texto_pero_no_en_los_datos():
    b = design.brief(research({"loop": rows(hatch_open=0.5)}))
    es, en = design.markdown(b, "J", "es"), design.markdown(b, "J", "en")
    assert es != en and "loop:hatch_open" in es and "loop:hatch_open" in en and "50 %" in es and "50 %" in en


# ───────────────────────────────────────────────────────────── exportador
def spec(**kw):
    base = dict(name="Jardín de Luz", seed=7, palette=["#e0a85a", "#3b2f55", "#f6ecd0", "#7ab8a0", "#c0553a"], style_name="prueba")
    base.update(kw)
    return GameSpec(**base)


def test_exportar_con_investigacion_agrega_diseno_y_huellas(tmp_path):
    r = research({"genre": rows(simulator=0.5), "loop": rows(hatch_open=0.2)})
    rep = rojo.export_collector(spec(), tmp_path / "con_investigacion", format=False, research=r)
    out = tmp_path / "con_investigacion"
    assert (out / "DESIGN.md").read_text(encoding="utf-8").startswith("# Jardín de Luz")
    summary = json.loads((out / "docs" / "research_summary.json").read_text(encoding="utf-8"))
    assert summary["n_games"] == 12 and "Nombre Secreto" not in json.dumps(summary)
    meta = json.loads((out / "kernel-game.json").read_text(encoding="utf-8"))
    assert "DESIGN.md" in meta["files"] and "docs/research_summary.json" in meta["files"]
    assert "DESIGN.md" in (out / "README.md").read_text(encoding="utf-8")
    assert rep["files"] == len([p for p in out.rglob("*") if p.is_file()])


def test_exportar_sin_investigacion_no_deja_diseno_ni_lo_menciona(tmp_path):
    rojo.export_collector(spec(), tmp_path / "sin_investigacion", format=False)
    out = tmp_path / "sin_investigacion"
    assert not (out / "DESIGN.md").exists() and not (out / "docs").exists()
    assert "DESIGN.md" not in (out / "README.md").read_text(encoding="utf-8")


def test_exportar_con_la_misma_investigacion_es_identico(tmp_path):
    r = research({"loop": rows(hatch_open=0.5, upgrade=0.1)})
    a = rojo.export_collector(spec(), tmp_path / "a", format=False, research=r)
    b = rojo.export_collector(spec(), tmp_path / "b", format=False, research=r)
    ha = json.loads((tmp_path / "a" / "kernel-game.json").read_text(encoding="utf-8"))["files"]
    hb = json.loads((tmp_path / "b" / "kernel-game.json").read_text(encoding="utf-8"))["files"]
    assert ha == hb and a["files"] == b["files"]


def test_diseno_en_ingles_para_un_juego_en_ingles(tmp_path):
    r = research({"loop": rows(hatch_open=0.5)})
    rojo.export_collector(spec(lang="en", name="Skyward Glow"), tmp_path / "en", format=False, research=r)
    md = (tmp_path / "en" / "DESIGN.md").read_text(encoding="utf-8")
    assert "design from research" in md and "What is original" in md
