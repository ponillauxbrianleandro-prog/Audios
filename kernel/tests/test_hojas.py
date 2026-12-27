import zipfile

import numpy as np
from PIL import Image

from kernel_ai.character import hojas


def _cuadro(x):
    a = np.zeros((20, 30, 3), np.uint8) + 200
    a[5:10, x:x + 4] = 0
    return a


def test_hoja_cebolla_y_capas(tmp_path):
    cs = [_cuadro(2), _cuadro(10), _cuadro(20)]
    assert hojas.hoja(cs).size == (60, 40)
    c = np.asarray(hojas.cebolla(cs, 1))[..., :3].astype(int)
    assert c[7, 3, 0] > c[7, 3, 2] and c[7, 21, 2] > c[7, 21, 0] and (c[0, 0] == 200).all()      # rojo lo de antes, azul lo que sigue, el fondo quieto
    assert np.array_equal(np.asarray(hojas.cebolla([cs[1]] * 3, 1))[..., :3], cs[1])              # sin movimiento no pinta nada
    files = hojas.exportar(cs, tmp_path, "x")
    with zipfile.ZipFile(tmp_path / "x.ora") as z:
        assert z.namelist()[0] == "mimetype" and z.read("mimetype") == b"image/openraster" and z.read("stack.xml").count(b"<layer ") == 3
        capa = np.asarray(Image.open(z.open("data/0002.png")).convert("RGB"))
    assert np.array_equal(capa, cs[2]) and len(files) == 3
