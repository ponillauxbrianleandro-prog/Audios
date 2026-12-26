"""G3 — réplica pintada (realista): silueta medida, pinceladas de lo grande a lo fino, escenario como capa aparte, verificación sin la imagen. Con controles negativos."""
from __future__ import annotations

import gzip
import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from kernel_ai.character.replica import model as M
from kernel_ai.character.replica import paint, pintado, silueta, verify

REFS = Path(__file__).parent / "fixtures" / "refs_usuario"
REF = REFS / "img2_realista_revolver.jpg"
SKETCH = REFS / "img2_realista_revolver.boceto.json"
DEMO = Path(__file__).resolve().parents[2] / "demo" / "replica"
CROP = (slice(5, 105), slice(380, 480))                      # y, x: la cara y el pelo


@pytest.fixture(scope="module")
def mundo():
    u8 = np.asarray(Image.open(REF).convert("RGB"))
    sk = json.loads(SKETCH.read_text(encoding="utf-8"))
    mask, info = silueta.refine(u8, sk)
    return u8, sk, mask, info


@pytest.fixture(scope="module")
def recorte(mundo, tmp_path_factory):
    u8, sk, mask, _ = mundo
    img, m = np.ascontiguousarray(u8[CROP]), np.ascontiguousarray(mask[CROP])
    path = tmp_path_factory.mktemp("rec") / "recorte.png"
    Image.fromarray(img).save(path)
    model, hist = pintado.fit(img, m)
    return img, m, model, hist, path


def test_la_silueta_se_mide_con_el_boceto_y_los_colores(mundo):
    u8, sk, mask, info = mundo
    assert 40000 < info["area"] < 55000
    assert mask[65, 362] or mask[70, 364]                       # el cañón del revólver está adentro
    assert not mask[200, 100] and mask[300, 460]                 # la pared no, el vestido sí
    # el boceto es solo una guía: el contorno medido se aparta de él (no es el boceto pegado)
    assert info["iou_con_boceto"] < 0.97


def test_control_negativo_una_mascara_corrida_baja_la_puerta_de_silueta(mundo):
    _, _, mask, _ = mundo
    bad = np.roll(mask, 8, axis=1)
    iou = float((bad & mask).sum() / (bad | mask).sum())
    assert iou < pintado.GOALS["silueta_iou"]
    assert (mask & mask).sum() / (mask | mask).sum() >= pintado.GOALS["silueta_iou"]


def test_el_recorte_se_pinta_de_grande_a_fino_y_llega_a_las_metas(recorte):
    img, m, model, hist, _ = recorte
    out = paint.repaint(model)
    final = pintado.measure(out, img, m)
    assert final["personaje"]["ssim"] >= 0.95 and final["personaje"]["de_mean"] <= 1.5 and final["personaje"]["textura"] >= 0.8, final
    # la curva baja el error: cada etapa mejora o iguala a la anterior
    ss = [h["personaje"]["ssim"] for h in hist]
    assert ss[-1] > ss[0] + 0.3 and ss[-1] >= max(ss) - 1e-9
    stages = {s["st"] for s in model["strokes"] if s["t"] == "brush"}
    assert stages == {"partes", "volumen", "detalle"}
    assert [l["name"] for l in model["layers"]] == ["escenario", "personaje"]


def test_el_modelo_pintado_es_texto_de_numeros_sin_bitmaps(recorte):
    _, _, model, _, _ = recorte
    v = M.validate(model, pixel_art=False)
    assert v["ok"], v["problems"]
    assert {s["t"] for s in model["strokes"]} == {"poly", "brush"}
    txt = M.dumps(model)
    assert "base64" not in txt and "data:image" not in txt
    assert M.digest(M.loads(txt)) == M.digest(model)
    assert np.array_equal(paint.repaint(M.loads(txt)), paint.repaint(model))       # guardar y leer no cambia ni un byte del repintado
    bad = dict(model, blob="data:image/png;base64,AAAA")
    assert not M.validate(bad, pixel_art=False)["ok"]


def test_verificado_sin_la_imagen_y_el_tramposo_se_descubre(recorte):
    img, m, model, _, path = recorte
    ok = verify.verify(model, path)
    assert ok["ok"] and len(set(ok["runs"].values())) == 1
    for src in (verify.CHEAT_LEE_ARCHIVO, verify.CHEAT_SIN_IMPORTS_PROHIBIDOS):
        bad = verify.verify(model, path, sources={"paint.py": src})
        assert not bad["ok"] and bad["scan"]


def test_el_escenario_es_una_capa_aparte_que_se_ve_sin_el_personaje(recorte):
    img, m, model, _, _ = recorte
    lay = paint.paint_layers_painted(model)
    esc, a_esc = lay["escenario"]
    per, a_per = lay["personaje"]
    assert a_esc.min() == 1.0 and 0.1 < (a_per > 0.5).mean() < 0.95
    assert np.array_equal(a_per > 0.5, m)                        # el recorte del personaje es exactamente su silueta medida


def test_el_modelo_de_demo_guardado_repinta_igual_que_lo_verificado():
    med = json.loads((DEMO / "img2_realista_medidas.json").read_text(encoding="utf-8"))
    with gzip.open(DEMO / "img2_realista.replica.json.gz", "rt", encoding="utf-8") as f:
        model = M.loads(f.read())
    assert M.digest(model) == med["model_sha256"]
    assert M.validate(model, pixel_art=False)["ok"]
    assert med["todas"], med["metas_cumplidas"]
    assert med["verify"]["ok"]
    img = paint.repaint(model)
    import hashlib
    assert hashlib.sha256(img.tobytes()).hexdigest() == med["verify"]["runs"]["presente"].split()[0]
