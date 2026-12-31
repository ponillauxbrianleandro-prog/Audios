"""Las mecánicas: se entienden del pedido, el diseño es determinista y completo, y en Godot cada tramo se pasa con su mecánica y no sin ella."""
import pytest

from kernel_ai.game import godot
from kernel_ai.juegos import disenar as D
from kernel_ai.juegos.tramos import MECANICAS


@pytest.mark.parametrize("texto,pide", [
    ("La protagonista puede trepar paredes", {"trepar"}), ("can climb ropes and swim", {"trepar", "nadar"}), ("tiene un farol y hace doble salto", {"farol", "doble_salto"}),
    ("No pasa nada de noche", set()), ("Un juego de fantasía", set()),
])
def test_se_entiende_que_mecanicas_pide(texto, pide):
    assert set(D.mecanicas_pedidas([texto])["pedidas"]) == pide


def test_lo_negado_no_entra_ni_como_propuesta():
    d = D.disenar(["Sin puertas y no quiero nadar. Puede trepar."])
    assert {"llave", "nadar"} <= set(d["negadas"]) and not {"llave", "nadar"} & set(d["mecanicas"])


def test_el_diseno_presenta_cada_mecanica_antes_de_combinarla_y_es_determinista():
    d = D.disenar(["Puede planear y usa una llave"])
    assert d == D.disenar(["Puede planear y usa una llave"]) and len(d["mecanicas"]) >= 5 and set(d["mecanicas"]) <= set(MECANICAS)
    vistas = set()
    for n in d["niveles"][:-1]:
        vistas.add(n["presenta"])
        assert {s for s in n["segmentos"] if s in MECANICAS} <= vistas
    assert set(d["mecanicas"]) <= set(d["niveles"][-1]["segmentos"])
    assert all(p not in d["pedidas"] for p in d["propuestas"])


def test_los_niveles_tienen_la_geometria_de_cada_mecanica():
    for niv, plan in zip(D.niveles(D.disenar(["trepar, nadar, farol"])), D.disenar(["trepar, nadar, farol"])["niveles"]):
        assert {s for s in plan["segmentos"] if s in MECANICAS} <= {m["type"] for m in niv["mech"]} and niv["goal"]["x"] > niv["spawn"][0]


@pytest.mark.slow
@pytest.mark.skipif(godot.find() is None, reason="hace falta Godot 4")
def test_en_godot_cada_mecanica_se_pasa_con_ella_y_no_sin_ella(tmp_path):
    from kernel_ai.juegos import probar

    r = probar.probar(probar.proyecto_de_prueba(tmp_path / "p"))
    assert r["ok"] and set(r["mecanicas"]) == set(MECANICAS), r


@pytest.mark.slow
@pytest.mark.skipif(godot.find() is None, reason="hace falta Godot 4")
def test_de_un_pedido_sale_un_juego_que_el_robot_termina_y_la_evidencia_queda_en_el_proyecto():
    from kernel_ai.juegos import crear
    from kernel_ai.lengua import modelo
    from kernel_ai.proyecto.memoria import Proyecto

    p = Proyecto.crear("La farolera", "pedido")
    p.decir("Una chica con un farol. Puede trepar y nadar en la marea.", partir=lambda t: modelo.partir(t, lambda m, e: '{"ideas": []}'))
    r = crear.crear(p, quick=True)
    assert r["pasa"], r
    assert (p.carpeta / r["zip"]).is_file() and "abre_en_godot" in p.leer("manifest")["criterios"]
    assert p.falta(), "exportación, documentación y errores críticos todavía no se verificaron: no puede darse por completado"


def test_rechazar_una_propuesta_la_saca_del_juego():
    antes = D.disenar(["Puede trepar"])
    fuera = antes["propuestas"][0]
    d = D.disenar(["Puede trepar"], rechazadas=[fuera])
    assert fuera not in d["mecanicas"] and "trepar" in d["mecanicas"] and d["semilla"] == antes["semilla"]
