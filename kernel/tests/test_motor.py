import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from kernel_ai.game import godot
from kernel_ai.pro3d import blender, motor

ESCENA = Path(__file__).parent / "fixtures" / "refs_usuario" / "img2_realista.escena.json"


@pytest.mark.slow
@pytest.mark.skipif(not (blender.find() and godot.find()), reason="sin Blender o sin Godot")
def test_pc_y_celular_dibujan_la_misma_escena(tmp_path):
    s = json.loads(ESCENA.read_text(encoding="utf-8"))
    ims, info = {}, {}
    for perfil in ("pc", "celular"):
        glb, js = motor.exportar(s, tmp_path / perfil, perfil=perfil)
        info[perfil] = motor.dibujar(glb, js, tmp_path / f"{perfil}.png", perfil=perfil)
        ims[perfil] = np.asarray(Image.open(tmp_path / f"{perfil}.png").convert("RGB"), np.float32)
    assert info["pc"]["metodo"] == "forward_plus" and info["celular"]["metodo"] == "mobile"
    assert info["celular"]["primitivas"] < info["pc"]["primitivas"]
    assert ims["celular"].mean() > 40                                   # no sale negro
    assert np.abs(ims["pc"] - ims["celular"]).mean() < 12
