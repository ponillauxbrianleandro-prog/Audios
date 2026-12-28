"""El 3D y el 3D+2D desde una corrida aprobada: solo con el dibujo del alumno (la referencia la tiene el visor, que juzga) y siempre de cuerpo completo.

Necesita los ojos (modelos de visión) y, para la variante con luz física, Blender. Son pruebas largas: `pytest -m slow tests/test_academia3d.py`."""
from __future__ import annotations

import json

import numpy as np
import pytest
from PIL import Image

from kernel_ai.academia.cuaderno import Cuaderno
from kernel_ai.ojos import sesion
from kernel_ai.pro3d import blender
from tests import originales

pytestmark = [pytest.mark.slow,
              pytest.mark.skipif(not all(sesion.disponible(h) for h in ("pose", "silueta_dibujo", "percepcion")), reason="faltan los ojos")]


def _corrida(carpeta, dibujo, referencia=None):
    """Arma una corrida aprobada de la Academia con un dibujo dado (el original propio: la escalera se prueba aparte)."""
    (carpeta / "entrega").mkdir(parents=True)
    (carpeta / "referencia").mkdir()
    Image.fromarray(dibujo).save(carpeta / "entrega" / "resultado.png")
    Image.fromarray(dibujo if referencia is None else referencia).save(carpeta / "referencia" / "original.png")
    (carpeta / "estado.json").write_text(json.dumps({"estado": "aprobado", "modo": "pintado"}), encoding="utf-8")
    cu = Cuaderno((dibujo.shape[1], dibujo.shape[0]), "pintado")
    (carpeta / "cuaderno.json").write_text(json.dumps(cu.a_dict()), encoding="utf-8")
    return carpeta


@pytest.fixture(scope="module")
def viajera():
    return originales.pintado_viajera().px


def test_3d2d_sale_en_verde_con_glb_de_cuerpo_entero(tmp_path, viajera):
    from kernel_ai.academia.tresde import modelar
    inf = modelar.modelar(_corrida(tmp_path / "run", viajera), variantes=("3d2d",), godot=False)
    v = inf["variantes"]["3d2d"]
    assert v["verde"], (v["parecido_pct"], v["puertas"], v["cifras"])
    assert not inf.get("trampa")
    assert (tmp_path / "run" / "3d" / "personaje_3d2d.glb").stat().st_size > 100_000


@pytest.mark.skipif(not blender.find(), reason="sin Blender")
def test_3d_con_luz_fisica_sale_en_verde(tmp_path, viajera):
    from kernel_ai.academia.tresde import modelar
    inf = modelar.modelar(_corrida(tmp_path / "run", viajera), variantes=("3d",), godot=False, giros=False)
    v = inf["variantes"]["3d"]
    assert v["verde"], (v["parecido_pct"], v["puertas"], v["cifras"])


def test_otra_referencia_no_pasa(tmp_path, viajera):
    """Control: el juez no aprueba un modelo que no se parece (aquí, la referencia es el original espejado)."""
    from kernel_ai.academia.tresde import modelar
    inf = modelar.modelar(_corrida(tmp_path / "run", viajera, referencia=viajera[:, ::-1].copy()), variantes=("3d2d",), godot=False, giros=False)
    assert not inf["variantes"]["3d2d"]["verde"]
