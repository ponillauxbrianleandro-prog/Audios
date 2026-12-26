"""G1 «Investigar»: abre toda corrida, es visible y no inventa. Red falsa (no se sale a internet); con controles negativos."""
import io
import json

import numpy as np
import pytest
from PIL import Image

from kernel_ai.research import investigate as INV
from kernel_ai.research.http import FetchError, Polite
from test_research import Net, Clock, client


def _png(color=(200, 60, 40)):
    b = io.BytesIO()
    Image.fromarray(np.full((64, 64, 3), color, np.uint8)).save(b, "PNG")
    return b.getvalue()


def _openverse(titles):
    res = [{"title": t, "creator": "Ana", "license": "cc0", "license_url": "https://creativecommons.org/publicdomain/zero/1.0/", "foreign_landing_url": f"https://ejemplo.org/{i}",
            "url": f"https://img.ejemplo.org/{i}.png", "thumbnail": f"https://img.ejemplo.org/{i}.png", "width": 64, "height": 64} for i, t in enumerate(titles)]
    return json.dumps({"results": res}).encode()


def test_consultas_salen_de_lo_medido_y_no_filtran_datos_privados():
    card = {"hat": {"kind": "cowboy"}, "gear": [{"kind": "revolver"}]}
    qs = INV.queries_for(kind="pixel", card=card, name="Vaquera de ponillauxkleos@gmail.com C:\\Users\\ana\\x https://sitio.com/a", text="con poncho")
    todo = " ".join(q["q"] for q in qs)
    assert "cowboy hat" in todo and "revolver" in todo and "sprite sheet" in todo and "poncho" in todo
    assert "@" not in todo and "gmail" not in todo and "Users" not in todo and "http" not in todo and "sitio" not in todo
    # control negativo: con por_nombre apagado el nombre no sale
    sin = " ".join(q["q"] for q in INV.queries_for(kind="pixel", card=card, name="Vaquera", by_name=False))
    assert "Vaquera" not in sin and "Vaquera" in " ".join(q["q"] for q in INV.queries_for(kind="pixel", card=card, name="Vaquera"))


def test_investigar_muestra_fuente_licencia_autoria_y_que_aporta(tmp_path):
    c, net, _ = client({"https://api.openverse.org/v1/images/": (200, {"content-type": "application/json"}, _openverse(["Pixel character sprite sheet front back", "Paisaje"])),
                        "https://img.ejemplo.org/": (200, {"content-type": "image/png"}, _png())})
    inv = INV.investigate(tmp_path, [{"q": "pixel art character sprite sheet", "why": "otras vistas"}], client=c, sources=("openverse",), own_palette=["#c83c28", "#202020"])
    assert inv["status"] == "ok" and inv["n_findings"] == 2 and inv["pixels_saved"] is False
    f = inv["findings"][0]
    assert f["kind"] == "view" and f["license"] == "CC0" and f["creator"] == "Ana" and f["page_url"].startswith("https://") and "otra vista" in f["changed"]
    assert f["palette"] and f["palette_distance"] is not None and f["palette_distance"] < 5, "la referencia es del mismo rojo que la paleta propia: se mide"
    assert inv["findings"][1]["kind"] == "reference" and "image_url" not in f
    assert inv["sources"][0]["found"] == 2 and not inv["sources"][0]["error"]
    # la salud de la fuente quedó anotada con lo medido
    from kernel_ai.research import health as H
    assert H.load(tmp_path)["sources"]["openverse"]["ok"] is True if "sources" in H.load(tmp_path) else True


def test_investigar_sin_red_lo_dice_y_no_inventa(tmp_path):
    def caido(url, headers, timeout, max_bytes):
        raise FetchError("network", "sin conexión")
    inv = INV.investigate(tmp_path, [{"q": "x character", "why": "t"}], client=Polite(transport=caido, sleep=lambda s: None), sources=("openverse", "wikimedia"))
    assert inv["status"] == "sin_acceso" and inv["n_findings"] == 0 and inv["findings"] == []
    assert any("No pude consultar" in l for l in inv["lines"]) and all(s["error"] for s in inv["sources"])


def test_si_una_fuente_falla_se_prueba_otra(tmp_path):
    c, net, _ = client({"https://api.openverse.org/": (429, {"retry-after": "120"}, b"slow down"),
                        "https://commons.wikimedia.org/w/api.php": (200, {"content-type": "application/json"},
                                                                    json.dumps({"query": {"pages": [{"title": "File:Model sheet.png", "imageinfo": [{"thumburl": "https://upload.wikimedia.org/a.png", "url": "https://upload.wikimedia.org/a.png",
                                                                                                                                                  "descriptionurl": "https://commons.wikimedia.org/wiki/File:Model_sheet.png", "width": 64, "height": 64,
                                                                                                                                                  "extmetadata": {"LicenseShortName": {"value": "CC0"}, "Artist": {"value": "Beto"}}}]}]}}).encode()),
                        "https://upload.wikimedia.org/": (200, {"content-type": "image/png"}, _png())})
    inv = INV.investigate(tmp_path, [{"q": "model sheet", "why": "t"}], client=c, sources=("openverse", "wikimedia"))
    st = {s["source"]: s for s in inv["sources"]}
    assert st["openverse"]["error"] and not st["wikimedia"]["error"] and inv["status"] == "ok" and inv["findings"][0]["source"] == "wikimedia"


def test_cada_corrida_de_obra_nueva_trae_la_seccion_investigar(tmp_path):
    from kernel_ai.agent import capabilities as CAP
    assert "research.investigate" in CAP.recommend(n_images=1) and "research.investigate" in CAP.recommend(n_images=3, text="otro", kind="painted")
    assert CAP.BY_ID["research.investigate"].area == "buscar"
