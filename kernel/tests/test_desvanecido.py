import json

import numpy as np
from PIL import Image

from kernel_ai.learning import desvanecido as D


def _render(e):                                   # «escena» de juguete: fondo y un rectángulo
    im = Image.new("RGB", (96, 72), e["fondo"])
    im.paste(Image.new("RGB", (40, 30), e["caja"]["color"]), (int(e["caja"]["x"]), 20))
    return im


PERILLAS = [D.Perilla(f"fondo#{c}", 20, 0, 255) for c in range(3)] + [D.Perilla(f"caja.color#{c}", 20, 0, 255) for c in range(3)] + [D.Perilla("caja.x", 6, 0, 56)]
INICIO = {"fondo": "#808080", "caja": {"color": "#808080", "x": 5}}
META = {"fondo": "#304050", "caja": {"color": "#c0a040", "x": 41}}


def test_aprende_mirando_cada_vez_menos(tmp_path):
    """La curva baja; con la otra referencia (abajo) el mismo entrenamiento se queda lejos."""
    jurado = D.Jurado(_render(META))
    r = D.entrenar(INICIO, PERILLAS, _render, jurado, siempre=200, por_tramo=30, guardar=tmp_path / "p.json")
    assert r["error_final"] < 0.25 * r["error_inicial"]
    errores = [h[2] for h in r["historia"]]
    assert errores == sorted(errores, reverse=True)
    assert r["consultas"] == jurado.consultas
    # con lo aprendido se dibuja sin referencia ni jurado
    final = json.loads((tmp_path / "p.json").read_text(encoding="utf-8"))["escena"]
    assert np.array_equal(np.asarray(_render(final)), np.asarray(_render(r["escena"])))
    assert INICIO == {"fondo": "#808080", "caja": {"color": "#808080", "x": 5}}       # no toca la escena de entrada


def test_una_referencia_sin_relacion_no_se_iguala():
    ruido = Image.fromarray(np.random.default_rng(0).integers(0, 256, (72, 96, 3), np.uint8))
    r = D.entrenar(INICIO, PERILLAS, _render, D.Jurado(ruido), siempre=80, por_tramo=10)
    bueno = D.entrenar(INICIO, PERILLAS, _render, D.Jurado(_render(META)), siempre=80, por_tramo=10)
    assert r["error_final"] > 0.9 * r["error_inicial"] and r["error_final"] > 1.5 * bueno["error_final"]      # medido: 21,5 (no aprende nada) contra 14,1
