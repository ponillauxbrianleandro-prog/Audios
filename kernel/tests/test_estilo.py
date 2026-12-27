"""G4 — estilo ≠ personaje: medir estilos, pasar A al de B sin tocar su silueta ni sus proporciones, y los controles negativos."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from kernel_ai.character.replica import build, seer, train
from kernel_ai.style import descriptores as D
from kernel_ai.style import proporciones as P
from kernel_ai.style import transferir as T

REFS = Path(__file__).parent / "fixtures" / "refs_usuario"


def _cargar(nombre):
    u8 = np.asarray(Image.open(REFS / nombre).convert("RGB"))
    model, _, seen = train.fit(u8, seer.see(u8))
    return seen, len(model["strokes"])


@pytest.fixture(scope="module")
def AB():
    a, na = _cargar("img1_pixel_vaquera.jpg")
    b, nb = _cargar("img3_pixel_soldado_logo.jpg")
    return a, b, D.pixel(a, na), D.pixel(b, nb), na, nb


def test_los_dos_estilos_se_miden_y_se_distinguen(AB):
    _, _, da, db, _, _ = AB
    assert da["colores"] > db["colores"] and da["largo_de_rampa"] > db["largo_de_rampa"]
    assert D.distancia(da, db, D.PIXEL_KEYS) > 0.3
    assert D.distancia(da, da, D.PIXEL_KEYS) == 0.0
    top = [r["descriptor"] for r in D.icono(da, db, 4)]
    assert "colores" in top or "largo_de_rampa" in top or "contraste" in top


@pytest.mark.parametrize("de,a", [(0, 1), (1, 0)])
def test_pasar_al_estilo_del_otro_conserva_silueta_y_proporciones_y_acerca(AB, de, a):
    S = [AB[0], AB[1]]
    d = [AB[2], AB[3]]
    n = [AB[4], AB[5]]
    X, Y = S[de], S[a]
    X2, info = T.restilar(X, Y)
    LX, LX2 = D._layer(X), D._layer(X2)
    assert np.array_equal(LX.idx >= 0, LX2.idx >= 0)                                       # la silueta es la misma celda por celda
    pv = P.vector(LX.idx >= 0, X.parts, X.part_names)
    pv2 = P.vector(LX2.idx >= 0, X2.parts, X2.part_names)
    assert P.diferencia(pv, pv2) <= 0.04
    d2 = D.pixel(X2, len(build.build(X2)["strokes"]))
    assert D.distancia(d2, d[a], D.PIXEL_KEYS) < 0.9 * D.distancia(d[de], d[a], D.PIXEL_KEYS), info      # más cerca del estilo de B
    assert D.distancia(d2, d[de], D.PIXEL_KEYS) > 0.05                                      # y de verdad cambió


def test_control_negativo_pasar_A_a_su_propio_estilo_no_cambia_nada(AB):
    a, _, da, _, na, _ = AB
    a2, info = T.restilar(a, a)
    d2 = D.pixel(a2, na)
    assert D.distancia(d2, da, D.PIXEL_KEYS) < 0.08
    assert info["niveles"]["reducido_a"] is None


def test_control_negativo_estirar_la_silueta_si_rompe_la_puerta_de_proporciones(AB):
    a = AB[0]
    L = D._layer(a)
    m = L.idx >= 0
    tall = np.repeat(m, 2, axis=0)                              # el mismo personaje 2× más alto
    pv = P.vector(m, a.parts, a.part_names)
    pv2 = P.vector(tall)
    assert P.diferencia(pv, pv2) > 0.04


def test_aprender_de_muchas_imagenes_es_robusto_a_una_rara():
    base = {"colores": 20.0, "croma": 2.0}
    lista = [dict(base), dict(base), dict(base, colores=21.0), dict(base, colores=400.0)]
    st = D.aprender(lista)
    assert st["imagenes"] == 4 and st["mediana"]["colores"] < 25
