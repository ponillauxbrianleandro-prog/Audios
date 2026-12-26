"""Resultado 2 (pixel): A re-vestida. Proporciones, novedad (con control negativo), sello «sin la imagen» (con trampas que tienen que fallar)."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from kernel_ai.character.replica import seer
from kernel_ai.style import descriptores as D
from kernel_ai.style import vestir

REF = Path(__file__).parent / "fixtures" / "refs_usuario"
A_IMG, S_IMG = REF / "img1_pixel_vaquera.jpg", REF / "img3_pixel_soldado_logo.jpg"


@pytest.fixture(scope="module")
def trio():
    a = seer.see(np.asarray(Image.open(A_IMG).convert("RGB")))
    s = seer.see(np.asarray(Image.open(S_IMG).convert("RGB")))
    b, info = vestir.vestir(a)
    return a, s, b, info


def test_proporciones_dentro_de_4_por_ciento(trio):
    a, _, b, _ = trio
    p = vestir.proporciones(a, b)
    assert p["ok"], p["diferencia_relativa"]
    # control negativo: un personaje con la cabeza al doble NO pasa
    b2 = vestir.copy.deepcopy(b)
    L = D._layer(b2)
    L.idx[20:40, :] = -1
    b2.parts[20:40, :] = -1
    assert not vestir.proporciones(a, b2)["ok"]


def test_novedad_y_control_negativo(trio):
    a, s, b, _ = trio
    n = vestir.novedad(b, [a, s])
    assert n["ok"], n
    assert max(n["iou_con_cada_original"]) <= 0.85
    c = vestir.novedad(vestir.solo_recoloreado(a), [a, s])               # A solo recoloreada: misma forma, mismas partes
    assert not c["ok"] and not c["ok_forma"] and not c["ok_partes"]
    assert c["iou_con_cada_original"][0] == pytest.approx(1.0)


def test_silueta_nueva_no_es_la_de_a(trio):
    a, _, b, info = trio
    assert info["piezas"]["casco"] > 500 and info["piezas"]["fusil"] > 400 and info["piezas"]["mochila"] > 800
    ma, mb = D._layer(a).idx >= 0, D._layer(b).idx >= 0
    assert (mb & ~ma).sum() > 1500 and (ma & ~mb).sum() > 150            # celdas nuevas y celdas que ya no están


def test_estilo_de_a_se_conserva(trio):
    a, s, b, _ = trio
    da, db, ds = D.pixel(a), D.pixel(b), D.pixel(s)
    assert D.distancia(da, db) < 0.3                                       # parecido a A
    assert D.distancia(da, db) < D.distancia(db, ds)                       # y más a A que al soldado
    assert db["colores"] <= 46                                             # A usa 38 colores: no 120
    assert db["contorno_luz"] > 0 and da["contorno_luz"] > 0               # contorno claro como el de A


def test_sello_sin_la_imagen(trio, tmp_path):
    a, _, b, _ = trio
    r = vestir.sellar(a, A_IMG, tmp_path / "ok")
    assert r["ok"], r
    assert r["firmas"]["presente"] == vestir.firma(b)
    assert not r["archivos_de_imagen_abiertos"] and not r["hallazgos_ast"]


def test_sello_atrapa_al_tramposo(trio, tmp_path):
    a, _, _, _ = trio
    abre = "def _t():\n    return open('ref_x.jpg', 'rb').read()\n"
    assert vestir.sellar(a, A_IMG, tmp_path / "ast", fuente_extra=abre)["hallazgos_ast"]
    lee = "_o = vestir\ndef vestir(a, *, semilla=7):\n    import numpy as _n\n    try:\n        _n.loadtxt('ref_" + A_IMG.name + "', max_rows=1)\n    except Exception:\n        pass\n    return _o(a, semilla=semilla)\n"
    r = vestir.sellar(a, A_IMG, tmp_path / "hook", fuente_extra=lee)
    assert not r["ok"] and r["archivos_de_imagen_abiertos"]


def test_ida_y_vuelta_del_modelo_de_a(trio):
    a, _, b, _ = trio
    b2, _ = vestir.vestir(vestir.seen_de_dict(vestir.seen_a_dict(a)))
    assert vestir.firma(b) == vestir.firma(b2)
