import numpy as np
from PIL import Image

from kernel_ai.pro3d import animacion as A


def test_el_plano_mueve_camara_luz_y_parpados_sin_tocar_la_identidad():
    e = {"luz": {"principal": 1000, "contra": 500}, "rasgos": {"ojo_grande": 0.5}}
    a, pa = A.cuadro(e, 0.0)
    b, pb = A.cuadro(e, 0.62)
    c, _ = A.cuadro(e, 1.0)
    assert a["orbita_grados"] != c["orbita_grados"] and c["luz"]["principal"] < a["luz"]["principal"]
    assert b["expresion"]["orbicularis03.L"][0] > a["expresion"].get("orbicularis03.L", [0, 0, 0])[0]
    assert pb["head"] != pa["head"] and a["rasgos"] == c["rasgos"] == e["rasgos"] and "expresion" not in e


def test_la_revision_marca_cuadros_vacios_repetidos_y_saltos(tmp_path):
    rng = np.random.default_rng(0)
    base = rng.integers(0, 256, (64, 64, 3)).astype(np.int16)
    cuadros = [np.clip(base + k, 0, 255) for k in range(5)] + [np.clip(base + 90, 0, 255), np.zeros_like(base)]
    cuadros.insert(2, cuadros[1])
    rutas = []
    for i, c in enumerate(cuadros):
        rutas.append(tmp_path / f"{i}.png")
        Image.fromarray(c.astype(np.uint8)).save(rutas[-1])
    r = A.revisar(rutas, [1.0, 1.0, 1.2])
    assert r["repetidos"] == [2] and 6 in r["saltos"] and r["vacios"] == [7] and r["variacion_manos_dm"] == 0.2
