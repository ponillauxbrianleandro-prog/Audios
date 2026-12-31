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
    from kernel_ai.juegos import recetas

    assert r["ok"] and set(r["mecanicas"]) == set(MECANICAS) - set(recetas.EFECTOS), r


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


def test_el_mundo_del_faro_se_elige_solo_si_no_piden_otro_lugar():
    from kernel_ai.juegos import faro
    assert faro.elegir(["una aventura en un faro, de noche"]) == faro.elegir(["que pueda trepar y nadar"]) == faro.ID
    assert faro.elegir(["una aventura en el desierto"]) == faro.elegir(["a game in a snowy forest"]) == ""          # control: no se impone el mar


def test_el_pincel_del_faro_no_corre_los_colores():
    """El pincel general volvía verde el impermeable amarillo: acá se mide que siga amarillo."""
    import numpy as np
    from kernel_ai.juegos import faro
    im = faro.pintar(faro.heroe()[0][1], 192)
    opaco = im[..., :3][im[..., 3] > 0.9]
    amarillo = (opaco[:, 0] > 0.75) & (opaco[:, 1] > 0.55) & (opaco[:, 2] < 0.45)
    assert amarillo.mean() > 0.2
    verde = (opaco[:, 1] > opaco[:, 0] + 0.08) & (opaco[:, 1] > opaco[:, 2] + 0.08)
    assert verde.mean() < 0.03 and np.ptp(im[..., 3]) > 0.9


def test_la_musica_del_faro_da_la_vuelta_sin_salto():
    import numpy as np
    from kernel_ai.juegos import faro
    y = faro.musica(3)
    assert np.abs(y).max() <= 0.75 and np.sqrt(np.mean(y ** 2)) > 0.05
    assert abs(float(y[0] - y[-1])) < 0.08          # el final empalma con el principio


def test_reconoce_lo_que_se_puede_aprender_con_las_palabras_de_la_gente():
    from kernel_ai.juegos import recetas
    assert recetas.reconocer("géiseres y camas elásticas con resortes") == ["trampolin", "viento"]
    assert recetas.reconocer("que use portales y una balsa") == ["portal", "plataforma"]
    assert recetas.reconocer("un bosque tranquilo con un puente") == []                # control


def test_aprender_elige_la_fuerza_que_funciona_con_margen_y_no_inventa(monkeypatch, tmp_path):
    import pytest
    from kernel_ai.juegos import componer, recetas
    monkeypatch.setenv("KERNEL_HOME", str(tmp_path))
    monkeypatch.setattr(componer, "escribir", lambda *a, **k: {})
    ensayo = lambda pasa: (lambda _: {"probado": True, "ensayos": [{"con": {"won": p}, "sin": {"won": False}} for p in pasa]})   # noqa: E731
    with pytest.raises(recetas.NoAprendida):
        recetas.aprender("viento", probar=ensayo([False] * 5))
    with pytest.raises(recetas.NoAprendida):          # pasar también SIN la mecánica no prueba nada
        recetas.aprender("viento", probar=lambda _: {"probado": True, "ensayos": [{"con": {"won": True}, "sin": {"won": True}}] * 5})
    assert recetas.sabida("viento") is None
    assert recetas.aprender("viento", probar=ensayo([False, True, True, True, True]))["valor"] == 2300.0
    assert recetas.sabida("viento")["valor"] == 2300.0 and len(recetas.sabida("viento")["ensayos"]) == 5


@pytest.mark.slow
@pytest.mark.skipif(not godot.find(), reason="sin Godot")
def test_kernel_aprende_las_seis_en_godot(monkeypatch, tmp_path):
    from kernel_ai.juegos import recetas
    monkeypatch.setenv("KERNEL_HOME", str(tmp_path))
    for e in recetas.EFECTOS:
        ficha = recetas.aprender(e)
        assert any(x["con"] and not x["sin"] and x["valor"] == ficha["valor"] for x in ficha["ensayos"]), (e, ficha)
