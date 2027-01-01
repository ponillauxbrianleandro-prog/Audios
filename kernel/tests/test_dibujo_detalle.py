"""Cara, calzado y detalles del dibujante (sin Blender: se mide la construcción)."""
import numpy as np
import pytest

from kernel_ai.dibujo import cuerpo, detalles, render, ropa
from kernel_ai.dibujo.ficha import desde_texto


@pytest.fixture(scope="module")
def vera():
    f = desde_texto("Vera, exploradora de 31 años, campera verde, botas")
    c = cuerpo.armar(f)
    return c, f, ropa.vestir(c, f)


def test_la_abertura_del_ojo_se_mide_sobre_la_piel(vera):
    c, _f, _p = vera
    for lado in "LR":
        arriba, abajo = render.abertura(c, lado)
        alto = arriba[:, 1] - abajo[:, 1]
        ancho = np.ptp(arriba[:, 0])
        assert alto.min() > -0.02 and 0.03 < alto.max() < ancho * 0.75          # una almendra, no un círculo ni un pliegue suelto
        assert 0.15 < ancho < 0.4


def test_la_expresion_mueve_las_comisuras(vera):
    c, f, _p = vera
    i = cuerpo.A.puntos_de_la_cara(c.a)["comisura_L"]
    alturas = {g: cuerpo.armar({**f, "expresion": g}).V[i][1] for g in ("sonrisa", "neutra", "triste")}
    assert alturas["sonrisa"] > alturas["neutra"] + 0.05 > alturas["triste"] + 0.05
    assert desde_texto("Vera con una sonrisa")["expresion"] == "sonrisa"


def test_las_botas_apoyan_la_planta_y_no_marcan_dedos(vera):
    c, _f, piezas = vera
    for p in (q for q in piezas if q.nombre.startswith("bota")):
        pie = p.V[p.V[:, 1] < c.y["piso"] + 0.05]
        largo = np.ptp(p.V[p.V[:, 1] < c.y["tobillo"]][:, 2])
        assert np.ptp(pie[:, 2]) > 0.85 * largo                                  # apoya de talón a punta, no en puntas de pie


def test_la_campera_lleva_bolsillos_broches_y_cierre(vera):
    c, f, piezas = vera
    nuevas, hilo = detalles.de_campera(c, f, piezas)
    nombres = {p.nombre for p in nuevas}
    assert {"bolsillo derecho", "bolsillo izquierdo", "tapa de bolsillo derecho", "broches", "cierre"} <= nombres and hilo
    assert detalles.de_campera(c, f, [p for p in piezas if p.nombre != "campera"]) == ([], [])
