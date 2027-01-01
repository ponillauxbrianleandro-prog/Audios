"""El medidor de calidad con controles negativos: arruinar la imagen tiene que bajar el puntaje."""
from pathlib import Path

import pytest
from PIL import Image, ImageEnhance, ImageFilter

from kernel_ai.dibujo import calidad

REF = Path(__file__).resolve().parents[1] / "docs" / "referencias" / "1_modelo_3d.jpg"


@pytest.mark.skipif(not REF.is_file(), reason="sin la referencia")
def test_degradar_baja_el_puntaje(tmp_path):
    ref = Image.open(REF).convert("RGB")
    assert calidad.comparar(ref, ref)["puntaje"] == 100.0
    r, g, b = ref.split()
    malas = {"borrosa": ref.filter(ImageFilter.GaussianBlur(5)), "oscura": ImageEnhance.Brightness(ref).enhance(0.45),
             "azulada": Image.merge("RGB", (b, g, r)), "lisa": Image.new("RGB", ref.size, (90, 80, 70))}
    puntos = {k: calidad.comparar(v, ref)["puntaje"] for k, v in malas.items()}
    assert all(p < 95 for p in puntos.values()), puntos
    assert puntos["lisa"] < 60, puntos
    peor = calidad.comparar(ref.filter(ImageFilter.GaussianBlur(12)), ref)["puntaje"]
    assert peor < puntos["borrosa"]
    calidad.lado_a_lado(malas["borrosa"], REF, tmp_path / "x.jpg")
    assert (tmp_path / "x.jpg").is_file()
