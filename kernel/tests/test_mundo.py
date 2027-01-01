"""El mundo realista: recursos libres (sin red incluido), vegetación propia y sonido. No baja nada de internet."""
import json
import wave

import numpy as np

from kernel_ai.juegos import mundo
from kernel_ai.research import recursos
from kernel_ai.research.http import FetchError


def test_sin_red_informa_lo_que_falta_y_no_inventa(monkeypatch, tmp_path):
    monkeypatch.setenv("KERNEL_HOME", str(tmp_path))

    def sin_red(self, url):
        raise FetchError("offline", "sin red")

    monkeypatch.setattr(recursos.Polite, "get", sin_red)
    r = recursos.mundo("dia")
    assert not r["modelos"] and not r["suelos"] and r["cielo"] is None
    assert len(r["faltan"]) == len(recursos.MODELOS) + len(recursos.SUELOS) + 1
    assert not recursos.manifiesto()


def test_un_recurso_no_puede_salir_de_su_carpeta(tmp_path):
    with np.testing.assert_raises(FetchError):
        recursos._seguro(tmp_path, "../afuera.bin")


def test_mundo_propio_cuando_no_se_baja_nada(monkeypatch, tmp_path):
    monkeypatch.setenv("KERNEL_SIN_RECURSOS", "1")
    r = mundo.vestir(tmp_path, ["una isla con bosque"], semilla=3)
    arte = tmp_path / "art" / "mundo"
    cat = json.loads((arte / "catalogo.json").read_text(encoding="utf-8"))
    assert r["modelos"] == 0 and r["propios"] > 0 and r["faltan"]
    for piezas in (v for k, v in cat.items() if k != "_"):
        for p in piezas:
            assert (arte / p["glb"]).stat().st_size > 500
    with wave.open(str(arte / "ambiente.wav")) as w:
        a = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(float)
    assert a.std() > 200                                          # suena
    assert abs(a[0] - a[-1]) < 4000                               # el bucle no salta


def test_dibujo_animado_solo_si_se_pide():
    assert mundo.pide_dibujo_animado(["quiero estilo cartoon"])
    assert not mundo.pide_dibujo_animado(["quiero una isla realista"])
