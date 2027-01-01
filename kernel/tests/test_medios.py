"""Pinceles de MyPaint traducidos y medios pictóricos: cada uno deja una marca distinta."""
import itertools

import numpy as np

from kernel_ai.artistic import myb
from kernel_ai.dibujo import medios
from kernel_ai.dibujo.ficha import desde_texto


def test_cada_pincel_se_lee_y_es_distinto():
    specs = {p.stem: myb.cargar(p.stem)[0] for p in myb.CARPETA.glob("*.myb")}
    assert len(specs) >= 7
    for a, b in itertools.combinations(specs, 2):
        assert specs[a] != specs[b], (a, b)
    assert specs["charcoal"].grain > specs["brush"].grain and specs["wet_knife"].mix > 0 == specs["pencil"].mix
    assert (myb.CARPETA / "LICENCIA.txt").read_text(encoding="utf-8").count("CC0")


def _figura():
    m = np.zeros((90, 70), bool)
    m[12:80, 15:55] = True
    im = np.full((90, 70, 3), 0.7, np.float32)
    im[m] = (0.45, 0.25, 0.2)
    im[45:80, 15:55] = (0.12, 0.18, 0.1)
    return im, m


def test_cada_medio_repinta_distinto_y_sin_medio_no_toca_nada():
    im, m = _figura()
    out = {x: medios.repintar(im, m, x, 1.0, 1) for x in medios.MEDIOS}
    assert medios.repintar(im, m, None) is im
    for a, b in itertools.combinations(out, 2):
        assert np.abs(out[a] - out[b]).mean() > 0.01, (a, b)
    assert np.array_equal(out["óleo"], medios.repintar(im, m, "óleo", 1.0, 1))       # determinista
    for x in ("carbonilla", "lápiz", "tinta"):                                         # valor: lo oscuro queda más oscuro
        assert out[x][50:75, 20:50].mean() < out[x][15:40, 20:50].mean() < out[x][:8].mean()


def test_el_pedido_elige_el_medio():
    assert desde_texto("Vera al óleo")["medio"] == "óleo" and desde_texto("Vera a la acuarela")["acabado"] == "2d"
    assert not desde_texto("Vera").get("medio")
