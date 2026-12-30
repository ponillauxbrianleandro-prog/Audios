"""Prueba 3: el modelo se rearma desde cero y se anima con control cuadro por cuadro.

Cada control tiene su caso que DEBE fallar (deformado, pie que patina, parpadeo, ropa atravesada, brazo dentro del cuerpo, estilo que no es).
Pruebas largas: `pytest -m slow tests/test_prueba3.py`."""
from __future__ import annotations

import numpy as np
import pytest
from PIL import Image

from kernel_ai.academia import animar, posar, prueba2, suelo
from kernel_ai.academia.tresde import escena as E
from kernel_ai.academia.tresde import raster as R
from kernel_ai.ojos import sesion
from tests import originales
from tests.test_academia3d import _corrida

pytestmark = [pytest.mark.slow,
              pytest.mark.skipif(not all(sesion.disponible(h) for h in ("pose", "silueta_dibujo", "percepcion")), reason="faltan los ojos")]


@pytest.fixture(scope="module")
def viajera(tmp_path_factory):
    from kernel_ai.academia.tresde import modelar
    run = _corrida(tmp_path_factory.mktemp("p3") / "viajera", originales.pintado_viajera().px)
    inf = modelar.modelar(run, variantes=("3d2d",), godot=False, giros=False)
    assert inf["variantes"]["3d2d"]["verde"], inf["variantes"]["3d2d"]["puertas"]
    return E.cargar(run / "3d" / "escena")


@pytest.fixture(scope="module")
def saludo(viajera):
    """Un saludo corto: escenas posadas, cámara fija, cuadros pintados chicos."""
    seq = animar.cuadros_de(viajera, "saludar", 0.5)
    escenas = animar.posados(viajera, seq)
    cams = animar.camaras_de(viajera, escenas)
    sombra = suelo.preparar(viajera)
    imgs = animar.dibujar_cuadros(viajera, escenas, cams, ss=2, sombra=sombra)
    return escenas, cams, imgs


def _control(esc, escenas, cams, imgs, **k):
    return animar.controlar(esc, escenas, cams, imgs, **k)


def test_el_saludo_pasa_todos_los_controles(viajera, saludo):
    r = _control(viajera, *saludo)
    assert r["ok"], (r["puertas"], r["fallas"][:6])
    assert r["peor"]["proporciones"] <= 0.01 and r["peor"]["patina_px"] <= 2.0


def test_una_pierna_estirada_en_un_cuadro_se_detecta(viajera, saludo):
    escenas, cams, imgs = saludo
    mala = escenas[5]
    assert any(m.nombre.startswith("pantalón") for m in mala.mallas)
    mallas = [R.Malla(m.V * [1.0, 2.0, 1.0], m.F, m.UV, m.tex, m.nombre, m.extra) if m.nombre.startswith("pantalón") else m for m in mala.mallas]
    rotas = list(escenas)
    rotas[5] = posar.Escena(mala.cam, mallas, mala.huesos, mala.informe)
    r = _control(viajera, rotas, cams, imgs)
    assert not r["puertas"]["deformacion"] and any(f["cuadro"] == 5 for f in r["fallas"] if f["que"] == "deformacion")


def test_un_brazo_mas_largo_se_detecta_en_las_proporciones(viajera, saludo):
    escenas, cams, imgs = saludo
    mala = escenas[7]
    i = mala.huesos["nombres"].index("wrist.R")
    cabeza = mala.huesos["cabeza"].copy()
    cabeza[i] = cabeza[i] + [0.6, 0.0, 0.0]
    rotas = list(escenas)
    rotas[7] = posar.Escena(mala.cam, mala.mallas, {**mala.huesos, "cabeza": cabeza}, mala.informe)
    assert not _control(viajera, rotas, cams, imgs)["puertas"]["proporciones"]


def test_un_pie_que_patina_se_detecta(viajera):
    quieto = {"pose": {}, "raiz": (0.0, 0.0, 0.0)}
    corrido = {"pose": {}, "raiz": (0.5, 0.0, 0.0)}                       # los dos pies apoyados se corren sobre el piso
    escenas = animar.posados(viajera, [quieto, corrido])
    cams = animar.camaras_de(viajera, escenas, seguir=False)
    imgs = animar.dibujar_cuadros(viajera, escenas, cams, ss=1)
    r = _control(viajera, escenas, cams, imgs)
    assert not r["puertas"]["pie_patina"] and r["peor"]["patina_px"] > 2.0


def test_un_parpadeo_de_color_se_detecta(viajera, saludo):
    escenas, cams, imgs = saludo
    rotos = list(imgs)
    rotos[6] = np.clip(imgs[6] * [0.55, 0.8, 1.3], 0, 255).astype(np.uint8)
    r = _control(viajera, escenas, cams, rotos)
    assert not r["puertas"]["parpadeo"] and any(f["cuadro"] in (6, 7) for f in r["fallas"] if f["que"] == "parpadeo")


def test_las_piernas_atravesando_la_ropa_se_detectan(viajera, monkeypatch):
    seq = animar.cuadros_de(viajera, "caminar", 1.2)[::4]
    buenas = animar.posados(viajera, seq)
    cams = animar.camaras_de(viajera, buenas)
    r = _control(viajera, buenas, cams, animar.dibujar_cuadros(viajera, buenas, cams, ss=1))
    assert r["puertas"]["ropa_atravesada"] and r["peor"]["ropa_atravesada"] <= 0.01, r["peor"]
    monkeypatch.setattr(posar, "respetar_capas", lambda ref, mallas, **k: mallas)      # sin la corrección de capas
    rotas = animar.posados(viajera, seq)
    r = _control(viajera, rotas, cams, animar.dibujar_cuadros(viajera, rotas, cams, ss=1))
    assert not r["puertas"]["ropa_atravesada"] and r["peor"]["ropa_atravesada"] > 0.05


def test_un_brazo_metido_en_el_cuerpo_se_detecta(viajera, saludo):
    escenas, cams, imgs = saludo
    mala = escenas[3]
    marcas = posar.marcas(mala)
    centro = 0.25 * (marcas["hombro_i"] + marcas["hombro_d"] + marcas["cadera_i"] + marcas["cadera_d"])
    cabeza = mala.huesos["cabeza"].copy()
    cabeza[mala.huesos["nombres"].index("wrist.L")] = centro
    rotas = list(escenas)
    rotas[3] = posar.Escena(mala.cam, mala.mallas, {**mala.huesos, "cabeza": cabeza}, mala.informe)
    assert not _control(viajera, rotas, cams, imgs)["puertas"]["atraviesa"]


def test_la_sombra_acompana_a_los_pies(viajera):
    info = suelo.preparar(viajera)
    assert info["fuerza"] > 0.1, "la referencia tiene sombra de contacto y hay que encontrarla"
    quieta = animar.posados(viajera, [{"pose": {}, "raiz": (0.0, 0.0, 0.0)}])[0]
    lejos = animar.posados(viajera, [{"pose": {}, "raiz": (3.0, 0.0, 0.0)}])[0]
    cam = posar.camara(viajera, tam=viajera.cam.size)
    for p in (quieta, lejos):
        img, buf = suelo.dibujar(p.mallas, cam, info, p, ss=1, fondo=prueba2.FONDO)
        sin = R.dibujar(suelo.poner(info, p.mallas), cam, ss=1, fondo=prueba2.FONDO)
        oscuro = (sin.astype(int) - img.astype(int)).sum(-1) > 15
        assert oscuro.any()
        centro_sombra = np.nonzero(oscuro)[1].mean()
        pies = np.array([posar.marcas(p)["tobillo_i"], posar.marcas(p)["tobillo_d"]])
        xs = cam.proyectar(pies)[0][:, 0]
        assert 0 <= xs.min() and xs.max() < cam.size[0], "los pies tienen que verse para medir la sombra"
        centro_pies = xs.mean()
        assert abs(centro_sombra - centro_pies) < 0.08 * cam.size[0], (centro_sombra, centro_pies)


def test_reconoce_cada_estilo_y_no_confunde(viajera, saludo):
    escenas, cams, imgs = saludo
    assert animar.reconocer_estilo(imgs)["estilo"] == "natural"
    assert animar.reconocer_estilo(animar.sostener_cuadros(imgs, 2))["estilo"] == "anime"
    assert animar.reconocer_estilo(animar.sostener_cuadros(imgs, 3))["estilo"] == "anime_3"
    assert animar.reconocer_estilo(animar.sostener_cuadros(imgs, 6))["estilo"] == "pose_a_pose"
    con_brillos = [animar.brillos_en(x, p, c, k) for k, (x, p, c) in enumerate(zip(imgs, escenas, cams))]
    assert animar.reconocer_estilo(con_brillos)["estilo"] == "cartoon"


def test_cartoon_se_aplasta_y_vuelve_a_su_forma(viajera):
    f = animar.factores_cartoon(36, animar.ESTILOS["cartoon"]["aplastar"])
    assert max(f) > 1.02 and min(f) < 0.95 and abs(f[-1] - 1) <= 0.02
    seq = animar.cuadros_de(viajera, "respirar", 0.5)
    escenas = [animar._aplastar(p, f[k]) for k, p in enumerate(animar.posados(viajera, seq))]
    cams = animar.camaras_de(viajera, escenas)
    imgs = animar.dibujar_cuadros(viajera, escenas, cams, ss=1)
    r = _control(viajera, escenas, cams, imgs, aplastes=f[:len(escenas)])
    assert r["puertas"].get("cartoon_vuelve_a_su_forma") is False                 # cortada a la mitad: todavía no volvió
    r = _control(viajera, escenas, cams, imgs, aplastes=f[:len(escenas) - 1] + [1.0])
    assert r["puertas"]["cartoon_vuelve_a_su_forma"]


def test_un_video_de_referencia_solo_dice_como_moverse(viajera, saludo, tmp_path):
    escenas, cams, imgs = saludo
    carpeta = tmp_path / "video"
    carpeta.mkdir()
    for k, x in enumerate(imgs):
        Image.fromarray(x).save(carpeta / f"{k:03d}.png")
    seq = animar.movimiento_de_video(viajera, animar.leer_video(carpeta))
    assert len(seq) == len(imgs)
    escenas2 = animar.posados(viajera, seq)
    cam = viajera.cam
    subida = max(posar.marcas(p)["muneca_d"][1] for p in escenas2) - posar.marcas(viajera)["muneca_d"][1]
    assert subida > 2.0, "el saludo del video levanta la mano"
    for p in escenas2:
        assert prueba2._proporciones(viajera, p)["max"] <= 0.01            # sus proporciones no cambian
