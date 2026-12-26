"""G2 — réplica pixel: el modelo (polígonos y colores, sin píxeles) repinta la referencia, y se verifica SIN la imagen. Cada comprobación tiene su control negativo."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from kernel_ai.character.replica import model as M
from kernel_ai.character.replica import paint, report, seer, vector, verify

REFS = Path(__file__).parent / "fixtures" / "refs_usuario"
VAQUERA = REFS / "img1_pixel_vaquera.jpg"
SOLDADO = REFS / "img3_pixel_soldado_logo.jpg"


@pytest.fixture(scope="module")
def vaquera(tmp_path_factory):
    return report.replicate(VAQUERA, tmp_path_factory.mktemp("rep_vaquera"), name="vaquera")


@pytest.fixture(scope="module")
def soldado(tmp_path_factory):
    return report.replicate(SOLDADO, tmp_path_factory.mktemp("rep_soldado"), name="soldado")


def test_vectorizar_celdas_es_exacto_con_huecos_y_esquinas():
    rng = np.random.default_rng(3)
    for _ in range(120):
        m = rng.random((rng.integers(2, 18), rng.integers(2, 18))) < rng.choice([0.2, 0.5, 0.8])
        rings = vector.rings_of(m)
        assert np.array_equal(vector.fill_rings(rings, m.shape[1], m.shape[0]), m)


def test_vaquera_pasa_todas_las_puertas(vaquera):
    assert vaquera["all_gates"], vaquera["gates"]
    f = vaquera["final"]
    assert f["raw_de5_pct"] >= 97.0 and f["silhouette_iou"] >= 0.999 and f["one_cell_ratio"] <= 0.08
    assert vaquera["verify"]["ok"] and vaquera["verify"]["same"]


def test_soldado_separa_las_tres_capas_y_pasa_las_puertas(soldado):
    assert soldado["all_gates"], soldado["gates"]
    assert soldado["grid"]["personaje"]["cell"] == 6            # la cuadrícula del personaje es de 6 px, no la del escenario ni la de la interfaz
    assert soldado["grid"]["interfaz"]["cell"] == 1


def test_el_modelo_no_trae_pixeles_y_los_trazos_son_poligonos(vaquera, tmp_path_factory):
    img = np.asarray(Image.open(VAQUERA).convert("RGB"))
    seen = seer.see(img)
    from kernel_ai.character.replica import build
    mdl = build.build(seen)
    v = M.validate(mdl)
    assert {s["t"] for s in mdl["strokes"]} == {"poly"}
    assert {s["st"] for s in mdl["strokes"]} == set(M.STAGES)
    assert "base64" not in M.dumps(mdl)
    assert v["stats"]["json_bytes"] < 600_000


def test_control_negativo_un_modelo_de_puntos_sueltos_se_rechaza():
    img = np.asarray(Image.open(VAQUERA).convert("RGB"))
    seen = seer.see(img)
    L = next(l for l in seen.layers if l.name == "personaje")
    strokes = [{"t": "dot", "l": "personaje", "st": "detalle", "c": int(L.idx[y, x]), "x": int(x + L.gx0), "y": int(y + L.gy0), "a": 1, "z": 0, "o": i}
               for i, (y, x) in enumerate(zip(*np.nonzero(L.idx >= 0)))]
    mdl = {"version": 1, "size": list(seen.size), "bg": seen.bg_hex, "palette": seen.palette, "layers": [{"name": "personaje", "z": 1, "cell": 1, "offset": [0, 0], "kind": "pixel"}], "strokes": strokes}
    v = M.validate(mdl)
    assert not v["ok"] and any("sola celda" in p for p in v["problems"])
    bitmap = dict(mdl, strokes=[], blob="data:image/png;base64,AAAA")
    assert not M.validate(bitmap)["ok"]


def test_verificar_sin_la_imagen_da_los_mismos_bytes_borrada_o_con_basura(vaquera):
    runs = vaquera["verify"]["runs"]
    assert set(runs) == {"presente", "borrada", "basura"} and len(set(runs.values())) == 1 and not runs["presente"].startswith("ERROR")


@pytest.mark.parametrize("src", [verify.CHEAT_LEE_ARCHIVO, verify.CHEAT_SIN_IMPORTS_PROHIBIDOS])
def test_control_negativo_un_repintador_que_lee_la_imagen_se_descubre(src, tmp_path):
    rep = report.replicate(VAQUERA, tmp_path, name="v")
    mdl = json.loads((tmp_path / "v.replica.json").read_text())
    ok = verify.verify(mdl, VAQUERA)
    assert ok["ok"]
    bad = verify.verify(mdl, VAQUERA, sources={"paint.py": src})
    assert not bad["ok"]
    assert bad["scan"], "el árbol de sintaxis tiene que marcarlo"
    assert len(set(bad["runs"].values())) > 1 or not bad["same"], "y la prueba de bytes también"


def test_el_repintado_es_determinista_y_solo_usa_numpy():
    assert verify.scan_painter() == []
    src = (Path(paint.__file__)).read_text(encoding="utf-8")
    assert "PIL" not in src and "scipy" not in src and "open(" not in src


def _domino(model):
    """El mismo resultado de píxeles, pero cada región troceada en trazos de 2 celdas (un bitmap disfrazado que pasa la cuenta de trazos de una celda)."""
    from kernel_ai.character.replica import vector
    lays = paint.paint_layers(model)
    strokes = []
    o = 0
    for L in model["layers"]:
        idx = lays[L["name"]]
        gx0, gy0, gw, gh, *_ = paint.lattice(L, model["size"])
        for y in range(idx.shape[0]):
            x = 0
            while x < idx.shape[1]:
                if idx[y, x] < 0:
                    x += 1
                    continue
                e = x
                while e + 1 < idx.shape[1] and idx[y, e + 1] == idx[y, x]:
                    e += 1
                n = e - x + 1
                pieces = [2] * (n // 2)
                if n % 2:
                    if pieces:
                        pieces[-1] = 3
                    else:
                        pieces = [1]
                px = x
                for ln in pieces:
                    m = np.zeros(idx.shape, bool)
                    m[y, px:px + ln] = True
                    rings = [[[int(qx) + gx0, int(qy) + gy0] for qx, qy in r] for r in vector.rings_of(m)]
                    strokes.append({"t": "poly", "l": L["name"], "st": "detalle", "c": int(idx[y, x]), "r": rings, "a": ln, "p": "x", "z": 0, "o": o})
                    o += 1
                    px += ln
                x = e + 1
    return dict(model, strokes=strokes)


def test_visible_por_tamano_de_trazo_en_las_dos_referencias_y_el_control_del_domino(vaquera):
    """Auditoría: lo que se VE no puede estar hecho de trazos chicos. Las dos réplicas pasan; el «dominó» (mismos píxeles, trazos de 2 celdas) tiene que fallar."""
    img = np.asarray(Image.open(VAQUERA).convert("RGB"))
    seen = seer.see(img)
    from kernel_ai.character.replica import build, train
    mdl, _, _ = train.fit(img, seen)
    vis = M.visible_stats(mdl)
    assert not M.visible_ok(vis), vis
    assert vis["le2"] <= 0.15 and vis["le4"] <= 0.30
    dom = _domino(mdl)
    assert np.array_equal(paint.repaint(dom), paint.repaint(mdl))                    # igual de píxel a píxel
    assert M.validate(dom)["stats"]["one_cell_ratio"] < 0.2                          # la vieja cuenta de trazos de una celda apenas lo nota (solo los sueltos)…
    bad = M.visible_ok(M.visible_stats(dom))
    assert bad and any("le2" in b for b in bad)                                       # …pero la medida de lo visible lo descubre


def test_la_orden_replica_de_la_linea_de_comandos_funciona_y_deja_las_pruebas(tmp_path, capsys):
    from kernel_ai import cli
    rc = cli.main(["replica", str(VAQUERA), "--out", str(tmp_path / "rep"), "--name", "vaq"])
    out = capsys.readouterr().out
    assert rc == 0 and "Réplica pixel" in out and "✗" not in out
    assert (tmp_path / "rep" / "vaq.replica.json").is_file() and (tmp_path / "rep" / "vaq_comparacion.png").is_file()
    assert cli.main(["replica", str(tmp_path / "no_existe.png")]) != 0
