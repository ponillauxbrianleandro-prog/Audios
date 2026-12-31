import json
from pathlib import Path

import pytest

from kernel_ai.core import perfiles as P
from kernel_ai.core import schema
from kernel_ai.core.errors import UserError

REFS = Path(__file__).parent / "fixtures" / "refs_usuario"


def _escena():
    return json.loads((REFS / "img2_realista.escena.json").read_text(encoding="utf-8"))


def _perfiles():
    return P.separar(_escena(), "realista", "Realista", [P.referencia(REFS / "img2_realista_revolver.jpg")])


def test_separar_y_componer_devuelve_la_misma_escena():
    s = _perfiles()
    assert P.componer(s["toma"], *[s[t] for t in P.TIPOS]) == _escena()
    assert "luz" in s["estilo"]["atributos"] and "luz" not in s["personaje"]["atributos"]
    assert "material.vestido" in s["prenda"]["atributos"] and "material.piel" in s["personaje"]["atributos"]


def test_un_dato_de_otro_tipo_o_sin_referencia_se_rechaza():
    s = _perfiles()
    mezclado = json.loads(json.dumps(s["estilo"]))
    mezclado["atributos"]["rasgos"] = s["personaje"]["atributos"]["rasgos"]
    with pytest.raises(UserError, match="no es de un perfil de estilo"):
        P.validar(mezclado)
    with pytest.raises(UserError, match="no apunta"):
        P.nuevo("estilo", "x", "x", [], {"luz": {"valor": 1, "evidencia": "observado", "fuente": "0" * 64}})
    with pytest.raises(UserError, match="No sé"):
        P.separar({"cosa_rara": 1}, "x", "x", [])


def test_las_versiones_no_se_pisan(tmp_path):
    s = _perfiles()
    v1 = P.guardar(tmp_path, s["personaje"])
    otro = json.loads(json.dumps(s["personaje"]))
    otro["atributos"]["linea_del_pelo"] = {"valor": 0.8, "evidencia": "inferido"}
    v2 = P.guardar(tmp_path, otro)
    assert (v1["version"], v2["version"]) == (1, 2)
    assert "linea_del_pelo" not in P.leer(tmp_path, "personaje", "realista", 1)["atributos"]
    assert P.listar(tmp_path)[0]["versiones"] == 2
    with pytest.raises(UserError):
        P.leer(tmp_path, "personaje", "../x")


def test_una_imagen_de_la_web_no_es_material_de_entrenamiento():
    assert P.referencia(REFS / "img2_realista_revolver.jpg", origen="web", licencia="CC BY 4.0")["entrenable"] is False


def test_la_migracion_4_no_toca_los_datos_de_antes(tmp_path, monkeypatch):
    monkeypatch.setenv("KERNEL_HOME", str(tmp_path))
    (tmp_path / "projects").mkdir()
    (tmp_path / "projects" / "mio.json").write_text('{"a": 1}')
    (tmp_path / "schema.json").write_text('{"schema_version": 3}')
    info = schema.ensure()
    assert info["from"] == 3 and info["to"] == schema.current() >= 4 and info["backup"]
    assert (tmp_path / "projects" / "mio.json").read_text() == '{"a": 1}' and (tmp_path / "profiles").is_dir()


def test_reentrenar_no_corre_los_colores_observados():
    """El margen de cada color se mide desde lo observado: partir de un valor ya aprendido no amplía el rango."""
    from kernel_ai.pro3d import entrenar as E

    material = {k: "#808080" for k in E.COLORES}
    escena = {"material": dict(material)}
    antes = {p.ruta: (p.minimo, p.maximo) for p in E.perillas(escena)}
    escena["material"] = {k: "#9c9c9c" for k in material}              # como queda después de entrenar
    despues = {p.ruta: (p.minimo, p.maximo) for p in E.perillas(escena)}
    assert antes["material.piel#0"] == despues["material.piel#0"] == (128 - E.MARGEN, 128 + E.MARGEN)
