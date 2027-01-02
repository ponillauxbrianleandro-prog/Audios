"""«La Raíz»: la historia y las especies son coherentes, los sonidos salen, y con Godot el robot termina la partida (y sin balas no)."""
import json

import numpy as np
import pytest

from kernel_ai.juegos import supervivencia as S


def test_se_reconoce_el_pedido():
    assert S.pide_supervivencia(["un juego de supervivencia y disparos contra caninos"])
    assert S.pide_supervivencia(["shooter con perros zombi"])
    assert not S.pide_supervivencia(["un juego de plataformas con una llave"])          # control: no se traga cualquier juego


def test_historia_y_especies_cierran():
    h, e = S.historia("Lena", 11), S.especies()
    for c in h["capitulos"]:
        assert c["inicio"] in h["lugares"] and c["meta"] in h["lugares"]
        assert all(g["especie"] in e and g["en"] in h["lugares"] for g in c["enemigos"])
        assert all(o["en"] in h["lugares"] for o in c["objetos"])
    assert any(e[g["especie"]].get("jefe") for g in h["capitulos"][-1]["enemigos"])
    assert {a["id"] for a in h["armas"]} == {"clavera", "torno", "chispa"}
    assert "{n}" not in json.dumps(h, ensure_ascii=False)


def test_los_sonidos_no_son_silencio_ni_saturan(tmp_path):
    from kernel_ai.core import synth

    nombres = S.sonidos(tmp_path, 3)
    assert {"tiro_clavera", "tiro_torno", "tiro_chispa", "ambiente", "tension", "muere_bestia"} <= set(nombres)
    for n in nombres:
        x = synth.read_wav(tmp_path / f"{n}.wav")
        assert 0.02 < float(np.abs(x).max()) <= 1.0, n


def test_la_protagonista_es_propia_y_adulta():
    from kernel_ai.dibujo.ficha import MINIMO_EDAD

    f = S.protagonista()
    assert f["nombre"] == "Lena" and f["edad"] >= MINIMO_EDAD and f["caracter"]


def test_ninguna_caja_cae_dentro_de_una_casa():
    import re

    gd = (S.PLANTILLAS / "mundo.gd").read_text(encoding="utf-8")
    mx, mz = map(float, re.search(r"CASA_MOLINO := Vector2\(([-\d.]+), ([-\d.]+)\)", gd).groups())
    L = S.LUGARES
    # (centro x, centro z, ancho, fondo) de cada casa, como las arma mundo.gd
    casas = [(*L["refugio"], 5.0, 4.0), (L["molino"][0] + mx, L["molino"][1] + mz, 4.0, 5.0), (L["estacion"][0], L["estacion"][1] + 8.0, 11.0, 6.0)]
    for c in S.historia("Lena", 1)["capitulos"]:
        for o in c["objetos"]:
            x, z = L[o["en"]][0] + o.get("dx", 0), L[o["en"]][1] + o.get("dz", 0)
            for cx, cz, ancho, fondo in casas:
                assert abs(x - cx) > ancho / 2 + 0.5 or abs(z - cz) > fondo / 2 + 0.5, (c["titulo"], o)


@pytest.mark.slow
def test_el_robot_termina_la_partida(tmp_path):
    from kernel_ai.game import godot

    if not godot.find():
        pytest.skip("no hay Godot")
    S.escribir(tmp_path, detalle=0.7)
    v = S.verificar(tmp_path)
    assert v["ok"], json.dumps(v, ensure_ascii=False)[:2000]
