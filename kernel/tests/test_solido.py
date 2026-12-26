"""G6: cuerpo → ropa → pincel. Cero choques en reposo y en poses (con control negativo), textura completa, GLB válido."""
from __future__ import annotations

import json
import struct
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from kernel_ai.character import gltf, mesh3d
from kernel_ai.character.replica import seer
from kernel_ai.character.solid import capas
from kernel_ai.style import vestir

REF = Path(__file__).parent / "fixtures" / "refs_usuario" / "img1_pixel_vaquera.jpg"
pytestmark = pytest.mark.skipif(not REF.exists(), reason="falta la imagen de referencia")

POSES = {"reposo": {}, "brazo_cruzado": {"upperarm_R": -35, "forearm_R": -70}, "paso": {"thigh_L": 20, "shin_L": -15, "thigh_R": -20, "upperarm_L": 25, "forearm_L": 15},
         "inclinado": {"torso": 12, "head": -8, "upperarm_R": 20}}


@pytest.fixture(scope="module")
def solido():
    a = seer.see(np.asarray(Image.open(REF).convert("RGB")))
    b, _ = vestir.vestir(a)
    m, ex = capas.construir(b)
    return b, m, ex


def test_capas_y_huesos(solido):
    _, m, ex = solido
    nombres = {p.name for p in m.parts}
    assert {"head", "torso", "upperarm_L", "forearm_L", "thigh_L", "shin_L", "upperarm_R", "forearm_R", "thigh_R", "shin_R"} <= nombres
    prendas = {n.split("@")[0] for n in nombres}
    assert {"casco", "chaleco", "mochila", "fusil", "bolsillo", "rodilleras"} <= prendas
    assert all(h in {p.name for p in m.parts} for h in set(m.attach.values()))      # cada prenda cuelga de un hueso que existe
    assert ex["inferidas_bajo_ropa"] > 0                                             # el cuerpo tapado se completa y se dice


def test_reposo_sin_choques(solido):
    _, m, ex = solido
    T = capas.matrices(m, capas.pose_relativa(m, {}), ex)
    r = capas.penetraciones(m, T, ex)
    assert r["atraviesa"] == 0, r                                                      # el cuerpo no asoma por la ropa
    assert r["invade"] <= 40                                                           # la mano apoyada en el casco, como en la imagen: roza unos vértices
    T2, inf = capas.resolver(m, T, ex)                                                 # y el empuje de la tela los saca
    assert inf["restante"] == 0 and not inf["sin_resolver"], inf


@pytest.mark.parametrize("pose", ["brazo_cruzado", "paso", "inclinado"])
def test_el_cuerpo_no_atraviesa_la_ropa_en_ninguna_pose(solido, pose):
    _, m, ex = solido
    T = capas.matrices(m, capas.pose_relativa(m, POSES[pose]), ex)
    assert capas.penetraciones(m, T, ex)["atraviesa"] == 0


def test_resolvedor_deja_sin_choques_el_brazo_cruzado(solido):
    _, m, ex = solido
    T = capas.matrices(m, capas.pose_relativa(m, POSES["brazo_cruzado"]), ex)
    T2, inf = capas.resolver(m, T, ex)
    assert inf["restante"] == 0 and not inf["sin_resolver"]


def test_control_negativo_ropa_hundida_choca(solido):
    b, _, _ = solido
    m2, ex2 = capas.construir(b, espacio=-3.0, grosor=0.0)
    r = capas.penetraciones(m2, capas.matrices(m2, capas.pose_relativa(m2, {}), ex2), ex2)
    assert r["atraviesa"] > 1000


def test_pincel_completo_sin_texels_vacios_ni_blancos(solido):
    _, m, ex = solido
    rep = capas.informe(m, ex)
    assert rep
    for k, v in rep.items():
        if v["texels"]:
            assert v["vacios"] <= 0.02, (k, v)
            assert v["blancos"] == 0.0, (k, v)


def test_render_de_frente_conserva_la_silueta_y_gira(solido):
    b, m, ex = solido
    T = capas.matrices(m, capas.pose_relativa(m, {}), ex)
    _, a0 = mesh3d.render(m, T, size=(109, 283), offset=(0, 0), yaw=0.0, mode="3d2d", supersample=1)
    L = next(l for l in b.layers if l.name == "personaje")
    ref = L.idx >= 0
    inter, union = ((a0 > 0.5) & ref).sum(), ((a0 > 0.5) | ref).sum()
    assert inter / union > 0.85                                                        # la vista de frente es la imagen (la malla se arrima a los bordes)
    _, a90 = mesh3d.render(m, T, size=(109, 283), offset=(0, 0), yaw=90.0, mode="3d2d", supersample=1)
    assert (a90 > 0.5).sum() < 0.6 * (a0 > 0.5).sum()                                  # de costado es más angosto: tiene volumen


def test_glb_valido_con_la_ropa_colgada_de_sus_huesos(solido, tmp_path):
    _, m, _ = solido
    info = gltf.export(m, tmp_path / "x.glb", unlit=True, frames=4, actions=("natural", "caminar"))
    raw = (tmp_path / "x.glb").read_bytes()
    magic, version, total = struct.unpack("<4sII", raw[:12])
    assert magic == b"glTF" and version == 2 and total == len(raw)
    n = struct.unpack("<I", raw[12:16])[0]
    doc = json.loads(raw[20:20 + n])
    nodos = {x["name"]: i for i, x in enumerate(doc["nodes"])}
    assert info["parts"] == len(m.parts) and "casco@head" in nodos
    hijos = doc["nodes"][nodos["head"]].get("children", [])
    assert nodos["casco@head"] in hijos                                                      # el casco es hijo del nodo de la cabeza
