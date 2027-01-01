"""Entrenamiento por divisiones (cinco pasos), iluminación distinta, memoria técnica y mejora continua."""
import numpy as np
import pytest

from kernel_ai.academia import division, escalera, iluminacion, mejora, niveles
from kernel_ai.academia.alumno import Alumno
from kernel_ai.academia.cerebro import Cerebro
from kernel_ai.core.errors import UserError
from tests import originales


@pytest.fixture()
def casa(tmp_path, monkeypatch):
    monkeypatch.setenv("KERNEL_HOME", str(tmp_path / "casa"))
    rutas = originales.generar(tmp_path / "originales")
    return tmp_path, {p.stem: p for p in rutas}


def test_cinco_pasos_y_vuelta_atras(casa):
    tmp, ref = casa

    class Olvida(Alumno):
        olvido = True

        def rendir(self, cfg, visor, cu):
            dibujo, hecho = super().rendir(cfg, visor, cu)
            if cfg["n"] == 5 and self.olvido:
                self.olvido = False
                dibujo = dibujo.copy()
                dibujo[:6, :6] = 255 - dibujo[:6, :6]
            return dibujo, hecho

    cer = Cerebro(tmp / "c.json")
    e = escalera.Escalera(ref["pixel_exploradora"], carpeta=tmp / "run", cerebro=cer, alumno=Olvida(cer, ojos=False), ojos=False,
                          pasos=niveles.PASOS_CINCO)
    est = e.correr()
    assert est["estado"] == "aprobado", est.get("motivo")
    vistos = [h["nivel"] for h in est["historia"]]
    assert set(vistos) <= set(niveles.PASOS_CINCO) and vistos[-1] == niveles.FINAL
    falla = next(i for i, h in enumerate(est["historia"]) if not h["verde"])
    assert vistos[falla] == 5 and vistos[falla + 1] <= 5 and vistos.count(5) == 2      # volvió atrás y subió otra vez


def test_los_pasos_terminan_a_ciegas(casa):
    tmp, ref = casa
    with pytest.raises(ValueError):
        escalera.Escalera(ref["pixel_exploradora"], carpeta=tmp / "x", pasos=(1, 2, 5))


def test_division_desconocida(casa):
    with pytest.raises(UserError):
        division.entrenar(casa[1]["pixel_exploradora"], "nada")


def test_memoria_tecnica_se_consulta(casa):
    division.recordar({"corrida": "a", "division": "estilo", "ficha": {"partes": ["pelo", "abrigo"]}})
    division.recordar({"corrida": "b", "division": "personaje", "ficha": {"partes": ["sombrero"]}})
    assert [x["corrida"] for x in division.buscar("abrigo")] == ["a"]
    assert [x["corrida"] for x in division.buscar()] == ["b", "a"]
    assert not division.buscar("dragón")


def test_la_luz_cambia_la_figura_y_depende_de_la_direccion():
    figura = np.zeros((64, 64), bool)
    figura[8:56, 16:48] = True
    fondo = (228, 226, 220)
    img = np.full((64, 64, 3), fondo, np.uint8)
    img[figura] = (120, 100, 90)
    tarde = iluminacion.iluminar(img, figura, "atardecer", fondo)          # luz desde la izquierda
    noche = iluminacion.iluminar(img, figura, "noche", fondo)              # luz desde arriba a la derecha
    assert tarde[32, 18].mean() > tarde[32, 45].mean() + 15
    assert noche[32, 45].mean() > noche[32, 18].mean() + 8
    assert noche[2, 2].mean() < 70 < tarde[2, 2].mean()


def test_mejora_solo_adopta_lo_que_mide_mejor(casa):
    actual = [(10.0, 100), (8.0, 100)]
    assert mejora.es_mejor([(9.0, 100), (7.5, 100)], actual)
    assert mejora.es_mejor([(10.0, 80), (8.0, 90)], actual)
    assert not mejora.es_mejor(actual, actual)
    assert not mejora.es_mejor([(6.0, 100), (8.5, 100)], actual)           # un caso empeora demasiado
    assert not mejora.es_mejor([(9.0, 150), (7.0, 150)], actual)           # gasta demasiado
    antes = mejora.pasadas()
    r = mejora.ronda(variantes=2)
    assert r["casos"] >= 1 and mejora.estado()["rondas"] == 1
    if r["adoptado"]:
        assert mejora.pasadas() != antes and mejora.deshacer()
    assert mejora.pasadas() == antes
    assert not mejora.deshacer()


def test_subir_una_referencia_desde_la_app(casa):
    from kernel_ai.server import academia
    datos = casa[1]["pixel_exploradora"].read_bytes()
    r = academia.subir(datos, "mi foto.png")
    assert academia._referencia(r["referencia"]).read_bytes() == datos
