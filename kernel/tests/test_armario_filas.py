"""Armario por FILAS (Resultado 2, pixel): hitos del cuerpo por filas, proporciones en celdas, cuerpo intacto, novedad, una sola pieza, estilo y sello «sin la imagen».
Cada compuerta tiene su control negativo: una comprobación que no puede fallar no prueba nada."""
from __future__ import annotations

import copy
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from kernel_ai.character.replica import seer
from kernel_ai.style import armario_filas as AF
from kernel_ai.style import cuerpo_filas as CF
from kernel_ai.style import descriptores as D
from kernel_ai.style import resultado2_filas as RF
from kernel_ai.style import vestir as V

REF = Path(__file__).parent / "fixtures" / "refs_usuario"
S_IMG, A_IMG = REF / "img3_pixel_soldado_logo.jpg", REF / "img1_pixel_vaquera.jpg"


def _ver(p):
    return seer.see(np.asarray(Image.open(p).convert("RGB")))


@pytest.fixture(scope="module")
def trio():
    s, v = _ver(S_IMG), _ver(A_IMG)
    b, info = AF.vestir_filas(s)
    return s, v, b, info


def _espejar(seen):
    d = V.seen_a_dict(seen)
    d["idx"] = np.array(d["idx"])[:, ::-1].tolist()
    d["parts"] = np.array(d["parts"])[:, ::-1].tolist()
    return V.seen_de_dict(d)


def test_hitos_por_filas_son_coherentes_en_los_dos_cuerpos(trio):
    s, v, _, _ = trio
    for seen, mira in ((s, -1), (v, -1)):
        c = CF.medir_seen(seen)
        h = c.hitos
        assert h["corona"] < h["menton"] < h["hombro"] <= h["cintura"] < h["entrepierna"] < h["rodilla"] <= h["tobillo"] <= h["suelo"], h
        assert c.mira == mira and c.x0 <= c.eje <= c.x1
    assert CF.medir_seen(_espejar(s)).mira == 1                                   # control: el mismo cuerpo espejado mira para el otro lado
    c = CF.medir_seen(s)
    assert (c.hitos["menton"] - c.hitos["corona"] + 1, c.alto) == (18, 57)        # el soldado: cabeza de 18 filas en 57 (fijado a mano mirando la imagen)


def test_todas_las_compuertas_del_soldado(trio):
    s, v, b, info = trio
    g = RF.compuertas(s, b, info, otros=[v], control_estilo=v)
    for k, val in g.items():
        if isinstance(val, dict) and "ok" in val:
            assert val["ok"], (k, val)
    assert g["ok"]
    assert all(x == 0 for x in g["proporciones_en_celdas"]["diferencia_en_celdas"].values())
    assert max(g["novedad"]["iou_con_cada_uno"]) <= 0.85 and g["novedad"]["paleta_maxima"] <= 0.35
    assert g["cuerpo_intacto"]["agregadas"] > 150 and g["cuerpo_intacto"]["quitadas"] > 40        # la silueta cambió de verdad, no solo el color


def test_control_negativo_proporciones_en_celdas(trio):
    s, _, b, info = trio
    b2 = copy.deepcopy(b)
    L = D._layer(b2)
    top = int(np.nonzero((L.idx >= 0).any(1))[0].min())
    L.idx[top:top + 2, :] = -1                                                      # se le saca la coronilla (2 filas): el cuerpo ya no mide lo mismo
    b2.parts[top:top + 2, :] = -1
    g = RF.compuertas(s, b2, dict(info, mascaras_de_prendas={k: v & (D._layer(b2).idx >= 0) for k, v in info["mascaras_de_prendas"].items()}))
    assert not g["proporciones_en_celdas"]["ok"] and not g["ok"]


def test_control_negativo_cuerpo_movido(trio):
    s, _, b, info = trio
    b2 = copy.deepcopy(b)
    t = b2.part_names.index("torso")
    ys, xs = np.nonzero(b2.parts == t)
    b2.parts[ys[:5], xs[:5]] = b2.part_names.index("leg_l")                       # cinco celdas del torso pasan a ser pierna: el cuerpo se movió
    g = RF.compuertas(s, b2, info)
    assert g["cuerpo_intacto"]["celdas_con_otra_parte"] == 5 and not g["cuerpo_intacto"]["ok"]


def test_control_negativo_pieza_flotante_y_solo_recoloreado(trio):
    s, _, b, info = trio
    b2 = copy.deepcopy(b)
    L = D._layer(b2)
    L.idx[L.idx.shape[0] - 3, 1] = 0                                              # una celda suelta lejos del personaje
    b2.parts[L.idx.shape[0] - 3, 1] = 0
    g = RF.compuertas(s, b2, info)
    assert g["una_pieza"]["componentes"] == 2 and not g["una_pieza"]["ok"]
    rec = V.solo_recoloreado(s)                                                    # el mismo dibujo con otros colores no pasa la novedad
    assert not RF.compuertas(s, rec, {"mascaras_de_prendas": {}})["novedad"]["ok"]


def test_estilo_mas_cerca_que_un_control_de_otro_estilo(trio):
    s, v, b, info = trio
    da = D.pixel(s)
    d_b = D.distancia(da, D.pixel(b))
    assert d_b < 0.6 * D.distancia(da, D.pixel(v))                                # más cerca de A que la vaquera (otro estilo, de otra mano) por un margen: 0,18 contra 0,43
    assert d_b < D.distancia(da, D.pixel(RF._control_de_otro_estilo(b)))           # y que el mismo personaje con la paleta girada y recargada (control más flojo: solo cambia luz y color: 0,26)


def test_el_estilo_se_toma_de_lo_medido_en_a(trio):
    s, _, b, info = trio
    aj = info["ajuste_de_estilo"]
    assert aj["despues"]["colores"] <= aj["objetivos"]["colores"] <= 1.5 * D.pixel(s)["colores"] + 1       # A pinta con 16 colores; el nuevo con ≤ 24 (no con 60)
    assert aj["despues"]["contraste"] <= aj["antes"]["contraste"]


def test_el_espejo_da_el_mismo_personaje_espejado(trio):
    s, _, b, _ = trio
    bf, _ = AF.vestir_filas(_espejar(s))
    assert V.firma(_espejar(bf)) == V.firma(b)


def test_ida_y_vuelta_del_modelo_de_a(trio):
    s, _, b, _ = trio
    b2, _ = AF.vestir_filas(V.seen_de_dict(V.seen_a_dict(s)))
    assert V.firma(b2) == V.firma(b)


def test_limite_medido_la_vaquera_no_pasa_y_las_compuertas_lo_dicen(trio):
    """LÍMITE honesto: los hitos salen de las etiquetas de parte de `seer`. En la vaquera (brazo levantado hasta el sombrero, «cabeza» de 60 filas) el mentón cae en la fila 79 y la receta del
    soldado (de pie, arma al frente) no sirve: queda mal a ojo. Esto fija que las compuertas lo MARCAN (control negativo con una salida real): proporciones de hombros ✗ y cuerpo movido ✗."""
    s, v, _, _ = trio
    b, info = AF.vestir_filas(v)
    g = RF.compuertas(v, b, info, otros=[s], control_estilo=s)
    assert not g["ok"] and not g["proporciones_en_celdas"]["ok"] and not g["cuerpo_intacto"]["ok"]
    assert g["proporciones_en_celdas"]["diferencia_en_celdas"]["hombros_ancho"] >= 4
    assert g["una_pieza"]["ok"] and g["novedad"]["paleta_maxima"] <= 0.35             # lo que sí se cumple: una pieza y paleta nueva


@pytest.mark.slow
def test_sello_sin_la_imagen_y_atrapa_al_tramposo(trio, tmp_path):
    s, _, _, _ = trio
    r = RF.sellar_filas(s, S_IMG, tmp_path / "ok")
    assert r["ok"] and r["igual_en_las_tres"] and not r["archivos_de_imagen_abiertos"] and not r["hallazgos_ast"], r
    c = RF.controles_del_sello(s, S_IMG, tmp_path / "ctl")
    assert c["ok"], c
