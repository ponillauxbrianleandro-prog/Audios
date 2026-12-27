"""«Buscar actualización»: lo publicado en `kernel-latest` contra lo que está corriendo, sin salir a internet (se le pasa la respuesta)."""
import io
import json
import urllib.error

import pytest

from kernel_ai.server import updates
from test_server import Client, Running


def publicado(commit="f" * 40, date="2027-01-02T03:04:05Z", **extra):
    return json.dumps(dict({"schema": 1, "version": "0.3.0", "commit": commit, "date": date}, **extra)).encode()


def sellado(monkeypatch, tmp_path, commit="a" * 40, date="2026-12-24T00:00:00Z"):
    f = tmp_path / "build.json"
    f.write_text(json.dumps({"commit": commit, "date": date}), encoding="utf-8")
    monkeypatch.setattr(updates, "STAMP", f)


def test_una_compilacion_mas_nueva_se_ofrece_y_la_misma_no(monkeypatch, tmp_path):
    sellado(monkeypatch, tmp_path)
    assert updates.check(lambda url: publicado())["available"] is True
    assert updates.check(lambda url: publicado(commit="a" * 40))["available"] is False, "el mismo commit no es una novedad"
    assert updates.check(lambda url: publicado(date="2026-12-01T00:00:00Z"))["available"] is False, "algo publicado ANTES de esta compilación no es más nuevo"
    assert updates.check(lambda url: publicado())["page"].endswith("/releases/tag/kernel-latest")


def test_desde_el_codigo_fuente_no_se_puede_saber_y_se_dice(monkeypatch, tmp_path):
    monkeypatch.setattr(updates, "STAMP", tmp_path / "no-existe.json")
    r = updates.check(lambda url: publicado())
    assert r["available"] is None and r["current"]["commit"] is None


@pytest.mark.parametrize("respuesta", [b"<html>404</html>", json.dumps({"schema": 2, "commit": "a" * 40}).encode(), json.dumps({"schema": 1, "commit": "../../x"}).encode(), b"[]", b"\xff\xfe"])
def test_una_respuesta_rara_es_un_error_claro(respuesta):
    with pytest.raises(updates.UpdateError):
        updates.check(lambda url: respuesta)


def test_sin_red_o_sin_publicacion_es_un_error_claro():
    def sin_red(url):
        raise urllib.error.URLError("sin conexión")

    def no_hay(url):
        raise urllib.error.HTTPError(url, 404, "Not Found", {}, io.BytesIO(b""))

    with pytest.raises(updates.UpdateError, match="conexión"):
        updates.check(sin_red)
    with pytest.raises(updates.UpdateError, match="todavía no hay"):
        updates.check(no_hay)


def test_la_api_dice_la_version_y_la_busqueda_pide_la_cabecera_de_cambios(monkeypatch):
    llamadas = []
    monkeypatch.setattr(updates, "download", lambda url: llamadas.append(url) or publicado())
    srv = Running()
    try:
        c = Client(srv.port)
        st, _, body = c.get("/api/update")
        assert st == 200 and body["version"] and llamadas == []
        st, _, _ = c.post("/api/update/check", csrf=False)
        assert st == 403 and llamadas == [], "sin X-Kernel no sale a internet"
        st, _, body = c.post("/api/update/check")
        assert st == 200 and body["latest"]["version"] == "0.3.0" and llamadas == [updates.INFO_URL]
        st, _, d = c.get("/api/doctor")
        assert st == 200 and set(d["build"]) == {"version", "commit", "date"}
    finally:
        srv.stop()
