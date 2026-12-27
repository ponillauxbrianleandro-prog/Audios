import pytest

from kernel_ai.core.errors import UserError
from kernel_ai.server import escenas
from kernel_ai.server.ops import RUNNERS


def test_la_lista_trae_las_escenas_y_dice_que_herramientas_hay(tmp_path):
    d = escenas.listar(tmp_path)
    assert {"bano_realista", "bano_explorador"} <= {s["name"] for s in d["scenes"]}
    assert set(d["tools"]) == {"blender", "godot", "ffmpeg"} and d["runs"] == [] and d["profiles"] == []
    assert "escena" in RUNNERS


def test_no_se_sale_de_su_carpeta(tmp_path):
    (tmp_path / "runs" / "escenas" / "a").mkdir(parents=True)
    (tmp_path / "secreto.png").write_bytes(b"x")
    for run, nombre in (("..", "secreto.png"), ("a", "../../../secreto.png"), ("a", "x.sh")):
        with pytest.raises(UserError):
            escenas.archivo(tmp_path, run, nombre)
    with pytest.raises(UserError):
        escenas.cargar("../x")


def test_sin_blender_se_dice(tmp_path, monkeypatch):
    monkeypatch.setattr(escenas, "herramientas", lambda: {"blender": False, "godot": False, "ffmpeg": False})
    with pytest.raises(UserError, match="necesita Blender"):
        escenas.correr(tmp_path, "bano_realista", "render")


@pytest.mark.slow
def test_entrenar_deja_perfiles_y_el_resultado_se_puede_pedir(tmp_path):
    if not escenas.herramientas()["blender"]:
        pytest.skip("sin Blender")
    from pathlib import Path
    ref = Path(__file__).parent / "fixtures" / "refs_usuario" / "img2_realista_revolver.jpg"
    r = escenas.correr(tmp_path, "bano_realista", "entrenar", referencia=ref, siempre=3, por_tramo=1, run="prueba")
    assert r["error_final"] <= r["error_inicial"] and set(r["perfiles"]) == {"estilo", "personaje", "prenda", "escenario"}
    assert escenas.archivo(tmp_path, "prueba", "final.png")[1] == "image/png"
    assert len(escenas.listar(tmp_path)["profiles"]) == 4
