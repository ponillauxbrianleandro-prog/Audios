"""Los ojos (modelos de visión): catálogo con huellas y licencias, rechazo de archivos alterados y aciertos medidos sobre un original propio."""
from __future__ import annotations

import numpy as np
import pytest

from kernel_ai.core.errors import UserError
from kernel_ai.ojos import catalogo, sesion
from tests import originales

NECESITA = ("persona", "pose", "recorte", "nombrar", "profundidad", "silueta_dibujo", "parecido", "texto", "percepcion")


def _hay(*herramientas):
    return all(sesion.disponible(h) for h in (herramientas or NECESITA))


def test_catalogo_con_huella_tamano_y_licencias():
    for nombre, e in catalogo.CATALOGO.items():
        assert e["files"], nombre
        for f in e["files"]:
            assert len(f["sha256"]) == 64 and f["size"] > 0 and f["url"].startswith("https://"), (nombre, f["name"])
            assert "/resolve/main/" not in f["url"], "los archivos van fijados a una revisión"
        assert e["code_license"] and e["weights_license"]
        junto = (e["code_license"] + e["weights_license"]).lower()
        assert "-nc" not in junto and "noncommercial" not in junto and "research only" not in junto
    assert {m["name"] for m in catalogo.manifiesto()} == set(catalogo.CATALOGO)


def test_un_archivo_alterado_no_se_usa(tmp_path, monkeypatch):
    monkeypatch.setenv("KERNEL_OJOS_DIR", str(tmp_path))
    d = tmp_path / "parecido"
    d.mkdir()
    (d / "dinov2_small_q.onnx").write_bytes(b"no soy un modelo" * 100)
    assert catalogo.verificar("parecido") == {"dinov2_small_q.onnx": "huella distinta"}
    sesion.liberar()
    with pytest.raises(UserError, match="no pasa la verificación|onnxruntime"):
        sesion.sesion("parecido")


def test_falta_el_modelo_se_dice(tmp_path, monkeypatch):
    monkeypatch.setenv("KERNEL_OJOS_DIR", str(tmp_path))
    sesion.liberar()
    with pytest.raises(UserError, match="falta el modelo|onnxruntime"):
        sesion.sesion("pose")


def test_el_original_de_pixel_art_es_determinista():
    a, b = originales.pixel_exploradora(), originales.pixel_exploradora()
    assert np.array_equal(a.px, b.px) and np.array_equal(a.capa, b.capa)


@pytest.mark.skipif(not _hay("percepcion"), reason="sin los pesos de la medida perceptual")
def test_lpips_cero_si_es_igual_y_crece_con_el_ruido():
    pytest.importorskip("torch")
    from kernel_ai.ojos import percepcion
    im = originales.pixel_exploradora().px
    ruido = np.clip(im.astype(int) + np.random.default_rng(0).integers(-25, 26, im.shape), 0, 255).astype(np.uint8)
    poco = np.clip(im.astype(int) + np.random.default_rng(0).integers(-4, 5, im.shape), 0, 255).astype(np.uint8)
    assert percepcion.lpips(im, im.copy()) == 0.0
    assert 0.0 < percepcion.lpips(im, poco) < percepcion.lpips(im, ruido)


@pytest.mark.skipif(not _hay(), reason="sin los modelos grandes de visión (kernel ojos descargar)")
def test_mirar_reconoce_las_partes_del_original():
    from kernel_ai.ojos import mirar
    c = originales.pixel_exploradora()
    v = mirar.mirar(c.px)
    verdad = c.capa >= 0
    iou = (v["silueta"] & verdad).sum() / (v["silueta"] | verdad).sum()
    assert iou > 0.9, iou
    assert {"face", "hat", "boots", "vest", "lantern"} <= set(v["partes"]), list(v["partes"])
    cara = c.capa == c.partes.index("cara")
    m = v["partes"]["face"]["mascara"]
    assert (m & cara).sum() / cara.sum() > 0.7
    ys, xs = np.nonzero(cara)
    nx, ny, _ = v["puntos"]["nariz"]
    assert abs(nx - xs.mean()) < 6 and abs(ny - ys.mean()) < 9
    assert v["faltan"] == []
