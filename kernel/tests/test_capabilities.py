"""Registro de capacidades: estados que salen de sondas reales (con controles en los dos sentidos), salud de las fuentes de búsqueda y bitácora de cada corrida."""
import json

import pytest

from kernel_ai.agent import capabilities as C
from kernel_ai.research import health as H


def _rows(home, **kw):
    return {r["id"]: r for r in C.status(home, **kw)["capabilities"]}


def test_cada_capacidad_esta_completa_y_los_ids_no_se_repiten():
    caps = C.all_caps()
    ids = [c.id for c in caps]
    assert len(ids) == len(set(ids)) and len(ids) >= 25
    for c in caps:
        assert c.area in C.AREAS, c.id
        for campo in ("title", "does", "how", "where", "measures", "when"):
            assert getattr(c, campo).strip(), (c.id, campo)
        assert set(c.needs) | set(c.optional) <= set(C.PROBES), (c.id, "usa una sonda que no existe")
    assert {c.area for c in caps} == set(C.AREAS), "todas las áreas tienen al menos una capacidad"


def test_un_id_de_sonda_inventado_no_pasa_la_comprobacion_control_negativo():
    malo = C.Capability("x.y", "ver", "t", "d", "h", "w", "m", "c", needs=("no_existe",))
    assert not set(malo.needs) <= set(C.PROBES), "la comprobación de la prueba anterior tiene que poder fallar"


def test_el_estado_sale_de_las_sondas_de_esta_maquina(tmp_path, monkeypatch):
    from kernel_ai.pro3d import blender
    monkeypatch.setattr(blender, "find", lambda: None)
    r = _rows(tmp_path)["draw.blender"]
    assert r["state"] == "unavailable" and "Blender" in r["why"]
    monkeypatch.setattr(blender, "find", lambda: "/usr/bin/blender")
    assert _rows(tmp_path)["draw.blender"]["state"] == "ready", "con la herramienta presente anda (control en el otro sentido)"


def test_sin_la_red_de_analisis_anda_con_limites_y_con_ella_sin_limites(tmp_path, monkeypatch):
    from kernel_ai.nn import onnxlite
    monkeypatch.setattr(onnxlite, "available", lambda name: False)
    r = _rows(tmp_path)["see.person"]
    assert r["state"] == "limited" and "reglas de color" in r["why"]
    monkeypatch.setattr(onnxlite, "available", lambda name: True)
    assert _rows(tmp_path)["see.person"]["state"] == "ready"


def test_lo_que_todavia_no_sabe_hacer_se_dice(tmp_path):
    rows = _rows(tmp_path)
    nye = [i for i, r in rows.items() if r["state"] == "not_yet"]
    assert nye and all(rows[i]["why"] for i in nye), "lo que no se sabe hacer figura con su motivo, no desaparece"


def test_la_salud_de_las_fuentes_define_el_estado_de_cada_buscador(tmp_path):
    rows = _rows(tmp_path)
    assert all(rows[f"research.{s}"]["state"] == "untested" for s in C.SOURCES), "sin pruebas, ninguna fuente figura como que anda"
    H.record(tmp_path, "cleveland", ok=True, n=2, now=1_800_000_000)
    H.record(tmp_path, "openverse", ok=False, kind="robots", detail="robots.txt no permite esta ruta", now=1_800_000_000)
    H.record(tmp_path, "wikimedia", ok=False, kind="rate_limited", detail="HTTP 429", now=1_800_000_000)
    rows = _rows(tmp_path)
    assert rows["research.cleveland"]["state"] == "ready" and "2027" in rows["research.cleveland"]["why"]
    assert rows["research.openverse"]["state"] == "unavailable" and "no lo permite" in rows["research.openverse"]["why"]
    assert rows["research.wikimedia"]["state"] == "unavailable" and "limita" in rows["research.wikimedia"]["why"]
    assert rows["research.artic"]["state"] == "untested"
    H.record(tmp_path, "cleveland", ok=False, kind="network", detail="sin conexión", now=1_800_000_100)
    assert _rows(tmp_path)["research.cleveland"]["state"] == "unavailable", "la última consulta manda: si hoy falla, ya no figura como que anda"


def test_salud_archivo_roto_o_ausente_es_nunca_probado_y_no_tira_la_pantalla(tmp_path):
    (tmp_path / H.FILE).write_text("{ esto no es json", encoding="utf-8")
    assert H.load(tmp_path) == {}
    assert C.status(tmp_path)["summary"]["untested"] >= 4
    (tmp_path / H.FILE).write_text(json.dumps(["no", "es", "un", "dict"]), encoding="utf-8")
    assert H.load(tmp_path) == {}


def test_la_salud_no_guarda_consultas_ni_datos_de_la_persona(tmp_path):
    H.record(tmp_path, "artic", ok=True, n=3, now=1_800_000_000)
    txt = (tmp_path / H.FILE).read_text(encoding="utf-8")
    assert set(json.loads(txt)["artic"]) == {"state", "kind", "detail", "results", "at", "ts"}


def test_una_sonda_que_revienta_es_no_esta_no_un_error(monkeypatch, tmp_path):
    def mala(ctx):
        raise RuntimeError("boom")
    monkeypatch.setitem(C.PROBES, "ffmpeg", mala)
    p = C.probe_all()
    assert p["ffmpeg"]["ok"] is False and "RuntimeError" in p["ffmpeg"]["detail"]
    assert C.status(tmp_path)["capabilities"], "la pantalla se arma igual"


def test_recomendar_depende_de_lo_que_llega_y_solo_usa_ids_que_existen():
    una = C.recommend(n_images=1, kind="pixel")
    varias = C.recommend(n_images=4, kind="pixel")
    assert "style.gallery" in varias and "style.gallery" not in una, "la galería solo si hay más de una imagen (control en los dos sentidos)"
    assert "draw.pixel" in una and "draw.painted" not in una
    assert "draw.painted" in C.recommend(kind="painted") and "draw.pixel" not in C.recommend(kind="painted")
    assert "invent.new" in C.recommend(wants_new=True) and "invent.same" not in C.recommend(wants_new=True)
    assert "invent.words" in C.recommend(text="pelo rojo") and "invent.same" in C.recommend(text="")
    assert "move.from_video" in C.recommend(has_video=True) and "move.from_video" not in una
    assert "research.cleveland" in C.recommend(wants_search=True)
    for ids in (una, varias, C.recommend(has_video=True, wants_search=True, wants_new=True)):
        assert all(i in C.BY_ID for i in ids) and len(ids) == len(set(ids))
    assert una[0] == "see.person" and una.index("see.card") < una.index("draw.mannequin"), "primero mira, después dibuja"


def test_la_bitacora_compara_lo_planeado_con_lo_usado():
    led = C.Ledger(planned=["see.person", "draw.mannequin", "move.clips"])
    led.use("see.person", "descartó el logo")
    led.use("draw.mannequin")
    led.fail("move.clips", "sin cuadros")
    rep = led.report()
    assert [u["id"] for u in rep["used"]] == ["see.person", "draw.mannequin"]
    assert rep["not_used"] == [{"id": "move.clips", "title": C.BY_ID["move.clips"].title, "why": "sin cuadros"}]
    led2 = C.Ledger(planned=["see.person"])
    assert led2.report()["not_used"][0]["why"] == "no hizo falta en esta corrida"
    with pytest.raises(KeyError):
        led.use("inventado.x")


def test_sin_techos_ni_limites_en_estados_y_filas(tmp_path):
    """G1: ningún estado ni fila habla de «límites» o «todavía no sé»: dicen qué mide y cuál es la próxima mejora."""
    from kernel_ai.agent import capabilities as C
    for lab in C.STATE_LABEL.values():
        assert "límite" not in lab and "no sé" not in lab, lab
    rows = list(_rows(tmp_path).values())
    assert rows and all("next" in r and "limit" not in r for r in rows)
    assert any(r["next"] for r in rows), "alguna capacidad dice cuál es su próxima mejora"
    # control negativo: el chequeo detecta un texto con techo
    assert "límite" in "anda con límites"
