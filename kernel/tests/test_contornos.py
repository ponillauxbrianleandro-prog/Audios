"""Contornos propios (sin OpenCV). El ejecutable y el APK no traen cv2: dibujar no puede depender de él."""
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from kernel_ai.dibujo import contornos as CT


def _anillo():
    yy, xx = np.mgrid[:80, :100]
    r = np.hypot(xx - 50, yy - 40)
    return (r < 30) & (r > 12)


def test_contorno_exterior_y_hueco():
    ext, hueco = CT.contornos(_anillo())
    assert abs(CT.area(ext) - np.pi * 30 ** 2) < 150 and abs(CT.area(hueco) - np.pi * 12.5 ** 2) < 90
    assert (np.abs(np.diff(ext, axis=0)).max(1) == 1).all()                    # seguido: de vecino en vecino
    assert len(CT.contornos(_anillo(), agujeros=False)) == 1


def test_simplificar_un_cuadrado_da_cuatro_lados():
    m = np.zeros((60, 60), bool)
    m[10:50, 12:48] = True
    c = CT.contornos(m)[0]
    p = CT.simplificar(c, 0.02 * CT.perimetro(c))
    assert len(p) == 4 and (CT.rellenar(m.shape, p) == m).all()


def test_coincide_con_opencv_donde_esta():
    cv2 = pytest.importorskip("cv2")
    m = _anillo()
    c = max(cv2.findContours(m.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=cv2.contourArea)
    mio = CT.contornos(m, agujeros=False)[0]
    assert abs(CT.area(mio) - cv2.contourArea(c)) <= 2 and abs(CT.perimetro(mio) - cv2.arcLength(c, True)) <= 3


def test_el_dibujante_se_importa_sin_opencv_ni_torch():
    codigo = ("import sys\n"
              "for n in ('cv2', 'skimage', 'torch', 'trimesh'): sys.modules[n] = None\n"
              "from kernel_ai.dibujo import calidad, compuerta, hoja, modelo, pintor, render\n"
              "from kernel_ai.juegos import crear, mundo, vegetacion\n"
              "from kernel_ai.academia import division, mejora\n")
    r = subprocess.run([sys.executable, "-c", codigo], cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-1500:]


def test_la_copia_para_el_sello_no_hereda_el_solo_lectura(tmp_path):
    """En Windows una copia de solo lectura no se puede borrar: el sello de la Academia fallaba con «acceso denegado»."""
    import os

    from kernel_ai import aislado

    ref = tmp_path / "ref.png"
    ref.write_bytes(b"x")
    ref.chmod(0o444)
    modos = []

    def correr():
        c = tmp_path / "t" / "ref_ref.png"
        if c.is_file():
            modos.append(bool(os.stat(c).st_mode & 0o200))
        return "a"

    aislado.repetir_sin_la_imagen(ref, tmp_path / "t", correr)
    assert modos and all(modos)
