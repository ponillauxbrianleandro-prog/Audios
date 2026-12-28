"""Cuerpo completo: desde una referencia cortada se completa el personaje sin tocar lo que se veía, con controles de coherencia que fallan cuando
tienen que fallar, y lo aprendido de un personaje entero mejora las proporciones del siguiente. No usa los modelos grandes: los puntos son los del
original propio (geometría conocida)."""
from __future__ import annotations

import numpy as np
import pytest

from kernel_ai.academia import cuerpo
from kernel_ai.academia.cerebro import Cerebro
from tests import originales

# puntos del original "pintado_viajera" (i = izquierda del personaje = derecha de la imagen)
PUNTOS = {"ojo_i": (140.0, 78.0, 0.9), "ojo_d": (119.0, 78.0, 0.9), "nariz": (129.0, 88.0, 0.9), "cara_8": (129.0, 104.0, 0.9),
          "hombro_i": (161.0, 134.0, 0.9), "hombro_d": (97.0, 134.0, 0.9), "codo_i": (174.0, 180.0, 0.9), "codo_d": (83.0, 182.0, 0.9),
          "muneca_i": (182.0, 224.0, 0.9), "muneca_d": (70.0, 228.0, 0.9), "cadera_i": (149.0, 232.0, 0.8), "cadera_d": (109.0, 232.0, 0.8),
          "rodilla_i": (144.0, 300.0, 0.8), "rodilla_d": (114.0, 300.0, 0.8), "tobillo_i": (142.0, 358.0, 0.8), "tobillo_d": (114.0, 358.0, 0.8)}


@pytest.fixture(scope="module")
def viajera():
    o = originales.pintado_viajera()
    return o.px, o.capa >= 0


def _obs(img, figura, hasta):
    puntos = {n: v for n, v in PUNTOS.items() if v[1] < hasta}
    return {"figura": figura[:hasta], "puntos": puntos, "partes": [], "luz": None}


@pytest.fixture(scope="module")
def completado(viajera):
    img, figura = viajera
    return img[:232], cuerpo.completar(img[:232], obs=_obs(img, figura, 232), buscar=False, ojos=False)


def test_sabe_hasta_donde_ve(viajera):
    img, figura = viajera
    assert cuerpo.recorte(figura, PUNTOS)["nivel"] == "completo"
    assert cuerpo.recorte(figura[:232], _obs(img, figura, 232)["puntos"])["recortado"]
    assert cuerpo.recorte(figura[:150], _obs(img, figura, 150)["puntos"])["nivel"] == "pecho"


def test_completa_sin_tocar_lo_visto_y_todo_coherente(completado):
    cortada, res = completado
    x0, _, w, h = res["ventana"]
    assert res["imagen"].shape[0] > h + 100                                      # bajó hasta los pies
    assert np.array_equal(res["imagen"][:h, x0:x0 + w], cortada)                  # lo observado queda byte a byte
    assert res["controles"]["ok"], res["controles"]
    assert res["atuendo"]["abajo"]["inferido"] and res["atuendo"]["abajo"]["alternativas"]
    assert res["figura"][-60:].any() and res["cuaderno"] is not None


def test_se_puede_cambiar_lo_inferido(viajera):
    img, figura = viajera
    res = cuerpo.completar(img[:232], obs=_obs(img, figura, 232), buscar=False, ojos=False, elecciones={"abajo": "falda", "calzado": "zapatos"})
    assert res["atuendo"]["abajo"]["prenda"] == "falda" and res["atuendo"]["calzado"]["prenda"] == "zapatos"
    assert any(c["nombre"] == "falda" for c in res["capas"])


def test_los_controles_fallan_cuando_corresponde(completado):
    cortada, res = completado
    x0, _, w, h = res["ventana"]
    args = dict(ventana=res["ventana"], figura=res["figura"][:h, x0:x0 + w], capas=res["capas"], prop=res["proporciones"], atuendo=res["atuendo"],
                luz=np.array([0.0, 1.0, 1.0]))
    inf = res["figura"].copy()
    inf[:h] = False
    tocada = res["imagen"].copy()
    tocada[20, x0 + 20] = 255 - tocada[20, x0 + 20]
    assert not cuerpo.controlar(tocada, cortada, figura_inf=inf, **args)["controles"]["observado_intacto"]["ok"]
    volando = np.zeros_like(inf)
    volando[:-40] = inf[40:]                                                      # los pies 40 px arriba del piso
    assert not cuerpo.controlar(res["imagen"], cortada, figura_inf=volando, **args)["controles"]["apoyo"]["ok"]


def test_aprende_las_proporciones_de_un_personaje_entero(viajera, tmp_path):
    img, figura = viajera
    real_piso = float(np.nonzero(figura.any(1))[0].max())
    entero = cuerpo.proporciones(figura, PUNTOS, nivel="completo")
    sin = cuerpo.proporciones(figura[:232], _obs(img, figura, 232)["puntos"])
    cer = Cerebro(tmp_path / "cerebro.json")
    assert cer.proporciones_para(entero["cabeza_relativa"]) is None
    assert cer.aprender_proporciones("a", entero["cabeza_relativa"], entero["piernas_en_hombros"], entero["torso_en_hombros"])
    assert not cer.aprender_proporciones("a", 1.0, 1.0, 1.0)                        # la misma imagen no cuenta dos veces
    ap = Cerebro(tmp_path / "cerebro.json").proporciones_para(sin["cabeza_relativa"])      # quedó guardado
    con = cuerpo.proporciones(figura[:232], _obs(img, figura, 232)["puntos"], piernas=ap["piernas"], torso=ap["torso"])
    assert abs(con["piso_y"] - real_piso) < abs(sin["piso_y"] - real_piso)
    assert abs(con["piso_y"] - real_piso) <= 6
