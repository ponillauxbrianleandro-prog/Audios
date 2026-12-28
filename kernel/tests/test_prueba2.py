"""Prueba 2 (otra pose, cámara, tamaño y dimensión, por nombre o solo por posiciones), cambio de ropa o rasgos y hoja del personaje.

Todo sale de modelos 3D armados con originales propios. Cada control tiene su caso que DEBE fallar. Pruebas largas: `pytest -m slow tests/test_prueba2.py`."""
from __future__ import annotations

import json

import numpy as np
import pytest
from PIL import Image

from kernel_ai.academia import hoja, juez, posar, prueba2, vestir
from kernel_ai.academia.tresde import escena as E
from kernel_ai.academia.tresde import raster as R
from kernel_ai.academia.tresde.construir import bordes_limpios
from kernel_ai.ojos import sesion
from tests import originales
from tests.test_academia3d import _corrida

pytestmark = [pytest.mark.slow,
              pytest.mark.skipif(not all(sesion.disponible(h) for h in ("pose", "silueta_dibujo", "percepcion")), reason="faltan los ojos")]


@pytest.fixture(scope="module")
def modelos(tmp_path_factory):
    """La viajera y el marinero (mismo cuerpo, otra ropa, otro pelo, otros ojos), cada uno armado en 3D desde su propio dibujo."""
    from kernel_ai.academia.tresde import modelar
    base = tmp_path_factory.mktemp("modelos")
    out = {}
    for nombre in ("pintado_viajera", "pintado_marinero"):
        run = _corrida(base / nombre, originales.ORIGINALES[nombre]().px)
        inf = modelar.modelar(run, variantes=("3d2d",), godot=False, giros=False)
        assert inf["variantes"]["3d2d"]["verde"], (nombre, inf["variantes"]["3d2d"]["puertas"])
        out[nombre] = run
    return out


def _posada(esc, pose):
    M = posar.transformaciones(esc, posar.en_radianes(posar.POSES[pose]))
    M[:, :, 3] += posar.al_piso(esc, posar.aplicar(esc, M))
    return posar.relajar(esc, posar.aplicar(esc, M)), M


@pytest.mark.parametrize("pose", ["saludo", "sentado"])
def test_otra_pose_por_nombre_conserva_proporciones_cara_colores_y_piezas(modelos, pose):
    inf = prueba2.prueba2(modelos["pintado_viajera"], pose=pose, giro=-20, dimensiones=("3d2d",))
    assert inf["ok"], (inf["forma"], inf["puertas"], inf["cifras"])
    assert inf["cifras"]["proporciones_max"] <= 0.01 and not inf["vio_resultados_anteriores"]
    assert Image.open(inf["imagenes"]["3d2d"]).size == (240, 420)


def test_solo_con_posiciones_se_reconstruye_la_pose(modelos):
    run = modelos["pintado_viajera"]
    esc = E.cargar(run / "3d" / "escena")
    real, _ = _posada(esc, "caminando")
    cam = posar.camara(real, giro=-25)
    marcas = posar.marcas(real)
    uv, _z = cam.proyectar(np.array(list(marcas.values())))
    posiciones = {n: [round(float(u), 1), round(float(v), 1)] for n, (u, v) in zip(marcas, uv)}
    inf = prueba2.prueba2(run, posiciones=posiciones, giro=-25, dimensiones=("3d2d",), nombre="solo_posiciones")
    assert inf["ok"], (inf["puertas"], inf["cifras"])
    assert inf["cifras"]["posiciones_max_px"] <= 2.0
    mio = np.asarray(Image.open(inf["imagenes"]["3d2d"]).convert("RGB"))
    verdad = R.dibujar(bordes_limpios(real.mallas), cam, ss=3, fondo=prueba2.FONDO)      # la pose real, que la prueba 2 nunca vio
    assert juez._ssim(mio, np.asarray(verdad)[..., :3]) >= 0.9


def test_los_controles_de_la_prueba_2_detectan_defectos(modelos):
    """Controles negativos: estirada, con una pieza de otro color o con una pieza perdida, la prueba no aprueba."""
    esc = E.cargar(modelos["pintado_viajera"] / "3d" / "escena")
    buena, M = _posada(esc, "saludo")
    cam = posar.camara(buena, tam=esc.cam.size)
    assert prueba2.comprobar(esc, buena, M, cam)["ok"]

    def cambiada(nombre, f):
        assert any(m.nombre.startswith(nombre) for m in buena.mallas), (nombre, [m.nombre for m in buena.mallas])
        mallas = [f(m) if m.nombre.startswith(nombre) else m for m in buena.mallas]
        return posar.Escena(buena.cam, mallas, buena.huesos, buena.informe)

    estirada = cambiada("pantalón", lambda m: R.Malla(m.V * [1.0, 2.5, 1.0], m.F, m.UV, m.tex, m.nombre, m.extra))
    r = prueba2.comprobar(esc, estirada, M, cam)
    assert not r["ok"] and not r["puertas"]["deformacion"]

    def azul(m):
        tex = m.tex.copy()
        tex[..., :3] = (40, 60, 200)
        return R.Malla(m.V, m.F, m.UV, tex, m.nombre, m.extra)

    r = prueba2.comprobar(esc, cambiada("pañuelo", azul), M, cam)
    assert not r["puertas"]["colores"]
    sin_cinturon = cambiada("cinturón", lambda m: R.Malla(m.V, m.F[:0], m.UV, m.tex, m.nombre, m.extra))
    r = prueba2.comprobar(esc, sin_cinturon, M, cam)
    assert not r["puertas"]["piezas"]


def test_vestir_con_la_ropa_de_otro_en_verde_y_sin_huecos(modelos, tmp_path):
    r = vestir.vestir(modelos["pintado_viajera"], modelos["pintado_marinero"], que=("ropa",), nombre="de_marinero", dimensiones=("3d2d",))
    assert r["ok"], (r["puertas"], r["cifras"])
    assert r["cifras"]["cara_de2000"] <= 2.0 and r["cifras"]["cabeza_entera"] >= 0.97
    img = np.asarray(Image.open(r["imagenes"]["3d2d"]).convert("RGB")).astype(int)
    azul = (img[..., 2] > img[..., 0] + 30) & (img[..., 2] > 60)                 # el suéter del marinero
    assert azul[150:250, 80:160].mean() > 0.3


def test_vestir_con_ropa_incompleta_no_pasa(modelos, monkeypatch):
    """Control: si la ropa prestada llega sin pantalones, la puerta de huecos falla (se mide antes de rellenar)."""
    real = vestir._sobre_el_cuerpo

    def sin_pantalones(*a):
        mallas, error, escala = real(*a)
        return [m for m in mallas if m.extra.get("clase") != "pierna"], error, escala

    monkeypatch.setattr(vestir, "_sobre_el_cuerpo", sin_pantalones)
    r = vestir.vestir(modelos["pintado_viajera"], modelos["pintado_marinero"], que=("ropa",), nombre="incompleto", dimensiones=("3d2d",))
    assert not r["puertas"]["sin_huecos"] and not r["ok"]


def test_la_hoja_del_personaje_guarda_vistas_proporciones_y_perfiles(modelos, tmp_path):
    r = hoja.hoja(modelos["pintado_viajera"], nombre="viajera", home=tmp_path / "kh")
    carpeta = modelos["pintado_viajera"] / "hoja"
    datos = json.loads((carpeta / "hoja.json").read_text(encoding="utf-8"))
    assert Image.open(carpeta / "hoja.png").width > 800
    assert 5.5 < datos["proporciones"]["alto_en_cabezas"] < 9.0
    clases = {p["clase"] for p in datos["piezas"]}
    assert {"cara", "torso", "pierna", "calzado", "mano", "bufanda"} <= clases, clases
    assert r["perfiles"]["personaje"]["version"] >= 1 and r["perfiles"]["prenda"]["version"] >= 1
