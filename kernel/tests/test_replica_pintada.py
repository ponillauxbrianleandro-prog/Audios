"""G3 — réplica pintada (realista): silueta medida, pinceladas de lo grande a lo fino, escenario como capa aparte, verificación sin la imagen. Con controles negativos."""
from __future__ import annotations

import gzip
import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from kernel_ai.character.replica import model as M
from kernel_ai.character.replica import paint, partes, pintado, silueta, verify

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
    assert 40000 < info["area"] < 50000
    assert mask[65, 362] or mask[70, 364]                       # el cañón del revólver está adentro
    assert not mask[200, 100] and mask[300, 460]                 # la pared no, el vestido sí
    # los tramos que la auditoría vio mal, uno por uno (x, y de la imagen de 734×408)
    assert not mask[220, 350] and mask[220, 385]                 # pared a la izquierda de la manga: afuera; la manga: adentro
    assert not mask[245, 410] and not mask[275, 395]             # hueco entre la manga y el torso y debajo de la manga: fondo
    assert not mask[330, 395] and mask[330, 410]                 # ventana a la izquierda del torso: afuera; el torso: adentro
    assert not mask[160, 512] and mask[160, 504]                 # pared a la derecha del hombro
    assert mask[355, 531] and not mask[355, 538]                 # franja clara del costado del vestido: adentro hasta su borde
    assert mask[82, 405] and mask[85, 463]                       # las dos orejas
    assert mask[18, 440] and not mask[8, 440] and not mask[40, 385]   # arriba del pelo y a su izquierda
    # el boceto es solo una guía: el contorno medido se aparta de él (no es el boceto pegado)
    assert info["iou_con_boceto"] < 0.97


@pytest.mark.skipif(silueta.grabcut(np.zeros((8, 8, 3), np.uint8), {"ellipses": [[4, 4, 2, 2]]}) is None, reason="la segunda estimación usa OpenCV (solo PC y CI)")
def test_la_silueta_se_mide_contra_una_segunda_estimacion_y_el_control_negativo_falla(mundo):
    u8, sk, mask, _ = mundo
    r = silueta.medir(u8, sk, mask)
    assert r["disponible"] and r["revisada"]["media_px"] <= pintado.GOALS["silueta_distancia_media_px"]
    assert r["revisada"]["pct_a_1_5px"] >= pintado.GOALS["silueta_pct_a_1_5px"]
    assert not r["defectos_de_la_mascara"] and not r["sin_revisar_lista"]
    assert r["sin_revisar"]["media_px"] > 5 * r["revisada"]["media_px"]      # sin lo revisado mirando, las dos estimaciones están lejos: se informa, no se esconde
    # control negativo: la misma máscara corrida 8 px NO pasa (hay desacuerdos grandes que nadie revisó)
    bad = np.roll(mask, 8, axis=1)
    rb = silueta.medir(u8, sk, bad)
    assert rb["sin_revisar_lista"] or rb["defectos_de_la_mascara"] or rb["revisada"]["media_px"] > pintado.GOALS["silueta_distancia_media_px"]


@pytest.mark.skipif(silueta.grabcut(np.zeros((8, 8, 3), np.uint8), {"ellipses": [[4, 4, 2, 2]]}) is None, reason="la segunda estimación usa OpenCV (solo PC y CI)")
def test_la_segunda_estimacion_no_depende_del_azar_previo(mundo):
    import cv2

    u8, sk, _, _ = mundo
    cv2.setRNGSeed(5)
    a = silueta.grabcut(u8, sk)
    cv2.setRNGSeed(42)
    assert np.array_equal(a, silueta.grabcut(u8, sk))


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


def test_el_gancho_de_auditoria_descubre_al_que_abre_la_imagen_con_una_ruta_armada_al_correr(recorte):
    """El escaneo de sintaxis no ve una ruta armada en tiempo de ejecución, y si el tramposo tira lo que leyó los tres repintados dan lo mismo: solo lo ve el gancho."""
    img, m, model, _, path = recorte
    honesto = verify.verify(model, path)
    assert honesto["ok"] and honesto["archivos_ajenos_abiertos"] == []
    src = verify.cheat_abre_y_tira((verify.HERE / "paint.py").read_text(encoding="utf-8"))
    bad = verify.verify(model, path, sources={"paint.py": src})
    assert not bad["scan"] and bad["same"], bad                    # pasa el escaneo y los tres repintados coinciden con el normal…
    assert bad["archivos_ajenos_abiertos"] and not bad["ok"]       # …pero el gancho vio que abrió archivos que no son el repintador


def test_las_partes_cubren_toda_la_silueta_sin_pisarse_y_se_guardan_como_regiones(mundo):
    u8, sk, mask, _ = mundo
    P = partes.particion(sk, mask)
    assert list(P) == ["manos", "revolver", "cuello_y_broche", "cara", "pelo_y_orejas", "cuello", "manga_izquierda", "manga_derecha", "vestido"]
    assert sum(int(v.sum()) for v in P.values()) == int(mask.sum())                       # cubren todo…
    assert np.logical_or.reduce(list(P.values())).sum() == mask.sum()
    tot = np.zeros(mask.shape, int)
    for v in P.values():
        tot += v
    assert tot.max() == 1                                                                 # …sin pisarse
    assert P["pelo_y_orejas"][30, 440] and P["cara"][70, 440] and P["manos"][140, 385] and P["revolver"][60, 360] and P["vestido"][350, 480]
    model = {"size": [u8.shape[1], u8.shape[0]], "parts": partes.block(P, u8), "strokes": []}
    lab, names = partes.label_map(model)
    for i, n in enumerate(names):
        assert np.array_equal(lab == i, P[n]), n                                          # la región guardada (anillos) repinta exactamente la parte
    brush = lambda x, y: {"t": "brush", "l": "personaje", "st": "detalle", "p": [x * 4, y * 4, x * 4, y * 4, x * 4, y * 4], "w": 10, "k": 0}   # noqa: E731
    model["strokes"] = [brush(440, 70), brush(440, 30), brush(480, 350), brush(100, 100)]    # cara, pelo, vestido, y una que cae afuera (va a la parte más cercana)
    idx = partes.assign(model)
    assert [names[i] for i in idx[:3]] == ["cara", "pelo_y_orejas", "vestido"] and idx[3] >= 0


def test_el_escenario_es_una_capa_aparte_que_se_ve_sin_el_personaje(recorte):
    img, m, model, _, _ = recorte
    lay = paint.paint_layers_painted(model)
    esc, a_esc = lay["escenario"]
    per, a_per = lay["personaje"]
    assert a_esc.min() == 1.0 and 0.1 < (a_per > 0.5).mean() < 0.95
    assert np.array_equal(a_per > 0.5, pintado.with_fringe(img, m))   # el recorte del personaje es exactamente su silueta medida + el borde que el antialias mezcló
    assert (m & ~(a_per > 0.5)).sum() == 0                       # y nunca le falta un píxel de la medida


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
