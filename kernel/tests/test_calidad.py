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


@pytest.mark.skipif(not REF.is_file(), reason="sin la referencia")
def test_la_vara_exigente_tiene_controles_negativos():
    ref = Image.open(REF).convert("RGB")
    igual = calidad.parecido(ref, ref)
    assert igual["parecido"] == 100.0, igual["partes"]
    espejo = calidad.parecido(ref.transpose(Image.FLIP_LEFT_RIGHT), ref)
    corrida = calidad.parecido(ref.transform(ref.size, Image.AFFINE, (1, 0, -45, 0, 1, -30)), ref)
    lisa = calidad.parecido(Image.new("RGB", ref.size, (90, 80, 70)), ref)
    assert lisa["parecido"] < corrida["parecido"] < 90, (lisa["partes"], corrida["partes"])
    assert lisa["parecido"] < espejo["parecido"] < 90, espejo["partes"]


def test_el_ajuste_de_rasgos_recupera_una_cara_conocida():
    """Con puntos generados por una ficha conocida (cabeza girada, boca baja) el ajuste tiene que volver a ponerlos donde iban."""
    import numpy as np

    from kernel_ai.dibujo import ajuste, ficha

    base = ficha.desde_texto("mujer adulta")
    real = {**base, "au": {"AU15": 0.7}, "huesos": {"neck01": [0.1, 0.0, 0.0], "head": [0.05, 0.1, 0.12]}}
    P, ojo_y = ajuste._puntos(real, ajuste.A.cargar())
    puntos = ajuste.proyectar(P, ajuste._vista({"giro": 9.0, "elevacion": 8.0, "k": 210.0, "cx": 0.2, "baja": 0.6}, ojo_y, (720, 900)))
    cara = np.zeros((68, 2))
    for (i, _), p in zip(ajuste.PARES, puntos):
        cara[list(i) if isinstance(i, tuple) else [i]] = p
    r = ajuste.ajustar(base, cara, (720, 900))
    assert r["error_relativo"] < 0.03, r["error_relativo"]
    assert abs(r["ficha"]["huesos"]["head"][2] - 0.12) < 0.05                # la inclinación se recupera
    quieto = ajuste._puntos(base, ajuste.A.cargar())[0]
    sin_ajuste = ajuste.proyectar(quieto, ajuste._vista({"giro": 6.0, "elevacion": 5.0, "k": 176.0, "cx": 0.0, "baja": 0.4}, ojo_y, (720, 900)))
    assert np.linalg.norm(sin_ajuste - puntos, axis=1).mean() > 5 * r["error_px"]          # control negativo: sin ajustar está lejos


def test_la_mejora_solo_se_queda_con_lo_que_sube(tmp_path, monkeypatch):
    from kernel_ai.dibujo import ficha, mejorar

    base = ficha.desde_texto("mujer adulta")
    # una vara de juguete: premia una raya del pelo cerca de 0,5 (y nada más)
    monkeypatch.setattr(mejorar, "_medir", lambda f, *a: {"parecido": 90 - 40 * abs(f["pelo"].get("raya", 0.28) - 0.5)})
    e = mejorar.mejorar(base, None, tmp_path, minutos=1, renders=200)
    assert e["parecido"] > e["inicial"] and abs(e["ficha"]["pelo"]["raya"] - 0.5) < 0.12
    assert all(c["despues"] > c["antes"] for c in e["cambios"])
    assert {c["que"].split()[0] for c in e["cambios"]} == {"raya"}                # lo que no mide mejor no se adopta


def test_la_mejora_propia_prueba_las_tecnicas_del_recetario():
    from kernel_ai.dibujo import mejorar as M
    nombres = [d["es"] for d in M.tecnicas()]
    assert "reflejo en los ojos" in nombres
    todas = [que for i in range(M.parametros()) for que, _ in M.variaciones({"pelo": {"raiz": "#201008"}}, i)]
    assert "técnica: reflejo en los ojos" in todas
    # control: si la ficha ya la tiene puesta no gasta un render en probarla de nuevo
    puesta = [que for i in range(M.parametros()) for que, _ in M.variaciones({"brillo_ojos": 1.0, "pelo": {"raiz": "#201008"}}, i)]
    assert "técnica: reflejo en los ojos" not in puesta
