"""Modo PC (Blender): encontrar el programa, seguir su avance, cancelar y contar los errores. Con un «Blender» de mentira (rápido) y, si hay uno de verdad, el
render completo (marcado lento). El guion de la escena corre dentro de Blender: acá no se importa."""
import json
import os
import shutil
import stat
import sys
import time
from pathlib import Path

import pytest

from kernel_ai.pro3d import blender
from test_server import Client, Running

POSIX = os.name == "posix"


def falso(tmp_path: Path, cuerpo: str) -> str:
    """Un ejecutable que hace de Blender: recibe los mismos argumentos (el último es el JSON de parámetros)."""
    f = tmp_path / "blender"
    f.write_text(f"#!{sys.executable}\nimport json, sys, time\nparams = json.load(open(sys.argv[-1]))\n{cuerpo}\n", encoding="utf-8")
    f.chmod(f.stat().st_mode | stat.S_IXUSR)
    return str(f)


def test_el_guion_de_la_escena_viaja_con_el_paquete_y_compila():
    codigo = blender.SCRIPT.read_text(encoding="utf-8")
    compile(codigo, "escena", "exec")
    assert "KERNEL_PROGRESS" in codigo and blender.SCRIPT.suffix == ".bpy"


def test_la_ruta_de_blender_se_puede_indicar(monkeypatch, tmp_path):
    f = tmp_path / "blender"
    f.write_text("x", encoding="utf-8")
    f.chmod(0o755)
    monkeypatch.setenv("KERNEL_BLENDER", str(f))
    assert blender.find() == str(f)


def test_sin_blender_se_dice_como_conseguirlo(monkeypatch, tmp_path):
    for var in ("KERNEL_BLENDER", "BLENDER", "ProgramFiles", "ProgramW6432"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setattr(shutil, "which", lambda name: None)
    monkeypatch.setattr(blender, "ENGINE_PREFIX", tmp_path / "no-hay")
    if Path("/Applications/Blender.app").exists():
        pytest.skip("hay un Blender instalado en la ubicación habitual de macOS")
    assert blender.find() is None
    with pytest.raises(blender.BlenderError, match="blender.org"):
        blender.render_section(tmp_path, {"sections": []})


def test_un_entrenamiento_sin_modelo_3d_no_se_renderiza(tmp_path):
    # la sección de la pose guarda su imagen en «model»: no es un modelo 3D y no alcanza
    solo_2d = {"sections": [{"key": "recon"}, {"key": "pose", "model": "pose_model.png"}]}
    assert blender.model_section(solo_2d) is None
    assert blender.model_section({"sections": [{"key": "model", "model": "model.glb"}] + solo_2d["sections"]})["key"] == "model"
    with pytest.raises(blender.BlenderError, match="modelo 3D"):
        blender.render_section(tmp_path, solo_2d, exe="/bin/true")


@pytest.mark.skipif(not POSIX, reason="el ejecutable de mentira necesita #!")
def test_el_avance_llega_y_un_fallo_se_cuenta(tmp_path):
    exe = falso(tmp_path, "print('KERNEL_PROGRESS 0.5 a mitad', flush=True)\nprint('Error: se rompió algo adentro')\nsys.exit(1)")
    avances = []
    with pytest.raises(blender.BlenderError, match="se rompió algo"):
        blender.execute(exe, {"out": str(tmp_path / "salida")}, progress=lambda f, m: avances.append((f, m)))
    assert avances == [(0.5, "a mitad")]


@pytest.mark.skipif(not POSIX, reason="el ejecutable de mentira necesita #!")
def test_cancelar_corta_el_programa(tmp_path):
    marca = tmp_path / "termino"
    exe = falso(tmp_path, f"time.sleep(30)\nopen({str(marca)!r}, 'w').close()")

    class Cancelado(Exception):
        pass

    def check():
        if time.monotonic() - inicio > 0.5:
            raise Cancelado

    inicio = time.monotonic()
    with pytest.raises(Cancelado):
        blender.execute(exe, {"out": str(tmp_path / "salida")}, check=check)
    assert time.monotonic() - inicio < 10 and not marca.exists()


@pytest.mark.slow
@pytest.mark.skipif(not blender.find(), reason="no hay Blender en esta máquina")
def test_render_de_verdad_de_un_personaje_3d(kernel_home):
    from kernel_ai.character import trainer
    from kernel_ai.character.library import Library
    from test_characters import hero

    lib = Library()
    cid = lib.create("Maniquí 3D", type_="3d")["id"]
    lib.add_image(cid, hero("idle", size=480, outfit="armor", hat="none", hair="long"))
    run = trainer.train(lib, cid, {"quality": "rapida"})
    folder = lib.run_dir(cid, run["id"])
    avances = []
    sec = blender.render_section(folder, run, quality="rapida", progress=lambda f, m: avances.append(f))
    for f in [sec["image"], sec["turntable"], sec["gif"]] + [x["image"] for x in sec["extra"]] + [s["image"] for s in sec["steps"]]:
        assert (folder / f).stat().st_size > 1000, f
    assert avances and avances[-1] == 1.0 and sec["device"]
    assert not (folder / "blender-crudo").exists()
    json.dumps(sec)


def test_el_trabajo_de_render_agrega_la_seccion_una_sola_vez(kernel_home, monkeypatch):
    from kernel_ai.character.library import Library
    from kernel_ai.core import jsonio

    lib = Library()
    cid = lib.create("Maniquí")["id"]
    for rid, secciones in (("r_con_modelo", [{"key": "recon"}, {"key": "model", "model": "model.glb"}]), ("r_solo_2d", [{"key": "pose", "model": "pose.png"}])):
        d = lib.dir(cid) / "runs" / rid
        d.mkdir(parents=True)
        jsonio.write_json(d / "run.json", {"id": rid, "name": "Maniquí", "sections": secciones})
    lib.close()
    llamadas = []

    def falso_render(folder, run, *, quality, progress, check):
        llamadas.append(quality)
        if not blender.model_section(run):
            raise blender.BlenderError("este entrenamiento no tiene un modelo 3D")
        return {"key": "blender", "title": "Render", "image": "blender/frente.png", "steps": [], "seconds": 1.0, "device": "CPU", "quality": quality}

    monkeypatch.setattr(blender, "render_section", falso_render)
    monkeypatch.setattr(blender, "find", lambda: "/usr/bin/blender")
    srv = Running()
    try:
        api = Client(srv.port)
        assert api.get(f"/api/characters/{cid}/runs/r_con_modelo")[2]["can_render"] is True
        assert "can_render" not in api.get(f"/api/characters/{cid}/runs/r_solo_2d")[2]
        for quality in ("normal", "alta"):
            st, _, job = api.post("/api/jobs", {"kind": "blender_render", "params": {"character": cid, "run": "r_con_modelo", "quality": quality}})
            assert st == 202 and api.wait_job(job["id"])["status"] == "done"
        secciones = api.get(f"/api/characters/{cid}/runs/r_con_modelo")[2]["sections"]
        assert [x["key"] for x in secciones] == ["recon", "model", "blender"] and secciones[-1]["quality"] == "alta" and llamadas == ["normal", "alta"]
        st, _, job = api.post("/api/jobs", {"kind": "blender_render", "params": {"character": cid, "run": "r_solo_2d"}})
        job = api.wait_job(job["id"])
        assert job["status"] == "failed" and "modelo 3D" in job["error"]
        st, _, job = api.post("/api/jobs", {"kind": "blender_render", "params": {"character": cid, "run": "r_con_modelo", "quality": "enorme"}})
        assert api.wait_job(job["id"])["status"] == "failed"
    finally:
        srv.stop()
