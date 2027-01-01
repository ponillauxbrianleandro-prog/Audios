"""Solo se abre lo que está en la lista de sitios seguros, y el vocabulario cambia el dibujo únicamente cuando tiene un efecto real."""
import json

import pytest

from kernel_ai.core.errors import UserError
from kernel_ai.lengua import glosario as G
from kernel_ai.research import confiables as C
from kernel_ai.research import sources as S
from kernel_ai.research.http import FetchError, Polite


@pytest.mark.parametrize("url", ["https://www.youtube.com/watch?v=x", "https://m.youtube.com/x", "https://ar.pinterest.com/pin/1", "https://docs.godotengine.org/en/stable/"])
def test_los_sitios_conocidos_entran(url):
    assert C.revisar(url)["ok"]


@pytest.mark.parametrize("url", ["https://yutube.com/x", "https://youtube.com.videos-gratis.net/x", "https://youtube-com.net/", "https://xn--youtbe-dya.com/", "https://youtubé.com/",
                                 "http://youtube.com/", "https://user@youtube.com/", "https://youtube.com:8443/", "https://93.184.216.34/", "https://evil.example/?u=youtube.com",
                                 "https://notgithub.com/x", "https://alguien.github.io/x"])
def test_imitaciones_y_desconocidos_no_entran(url):
    assert not C.revisar(url)["ok"]


def _red(pedidos):
    def transporte(url, headers, timeout, max_bytes):
        pedidos.append(url)
        cuerpo = {"items": [{"full_name": "a/b", "html_url": "https://github.com/a/b", "description": "toon", "stargazers_count": 3, "license": {"spdx_id": "MIT"}},
                            {"full_name": "c/d", "html_url": "https://github.com/c/d", "license": None}]}
        return 200, {"content-type": "application/json"}, json.dumps(cuerpo).encode(), False
    return transporte


def test_a_un_sitio_de_afuera_no_se_le_hace_ningun_pedido():
    pedidos = []
    cliente = Polite(transport=_red(pedidos), solo_confiables=True, sleep=lambda *_: None)
    for url in ("https://sitio-cualquiera.net/a", "https://www.instagram.com/p/x"):       # lo segundo es conocido, pero solo para el visor
        with pytest.raises(FetchError) as e:
            cliente.get(url)
        assert e.value.kind == "untrusted"
    assert pedidos == []
    r = S.repositorios(cliente, "toon shader", 2)
    assert [x["usable"] for x in r] == [True, False] and pedidos and all(u.startswith("https://api.github.com/") for u in pedidos)


def test_la_persona_puede_sumar_un_sitio(tmp_path):
    assert not C.revisar("https://mi-foro-de-arte.org/x", tmp_path)["ok"]
    C.agregar(tmp_path, "https://www.mi-foro-de-arte.org/algo")
    r = C.revisar("https://mi-foro-de-arte.org/x", tmp_path)
    assert r["ok"] and r["modo"] == "visor"
    with pytest.raises(UserError):
        C.exigir("https://mi-foro-de-arte.org/x", tmp_path)          # visor: sin pedidos automáticos
    with pytest.raises(UserError):
        C.agregar(tmp_path, "nada")


def test_el_glosario_reconoce_expande_y_solo_cambia_lo_que_puede():
    assert len(G.terminos()) > 200
    assert "worn leather" in G.expandir("quiero cuero gastado y contraluz") and "rim light" in G.expandir("quiero contraluz")
    from kernel_ai.dibujo.ficha import desde_texto
    f = desde_texto("Vera, ojos grandes, pelo rizado, cuero gastado y sakuga, pintado a mano")
    assert f["rasgos"]["ojo_grande"] == 0.8 and f["pelo"]["onda"] == 1.0 and f["desgaste"] == 1.0 and f["acabado"] == "hibrido"
    assert {"termino": "sakuga", "efecto": "solo conocido"} in f["terminos"]
    assert "rasgos" not in desde_texto("Vera") and "acabado" not in desde_texto("Vera")


def test_aprender_anota_con_procedencia_descarta_copias_y_no_repite(tmp_path):
    import io

    import numpy as np
    from PIL import Image

    from kernel_ai.research import aprender as A

    def png(semilla, lado=64):
        b = io.BytesIO()
        Image.fromarray(np.random.default_rng(semilla).integers(0, 255, (8, 8, 3), np.uint8)).resize((lado, lado), Image.NEAREST).save(b, "PNG")
        return b.getvalue()

    assert A.es_copia(A.huella(png(1, 64)), [A.huella(png(1, 256))]) and not A.es_copia(A.huella(png(1)), [A.huella(png(2))])

    def transporte(url, headers, timeout, max_bytes):
        if url.endswith("robots.txt"):
            return 404, {}, b"", False
        if "api.artic.edu" in url:
            datos = [{"id": i, "title": f"Obra {i}", "image_id": f"img{i}", "is_public_domain": True} for i in (1, 2, 3)]
            return 200, {"content-type": "application/json"}, json.dumps({"data": datos, "config": {"iiif_url": "https://www.artic.edu/iiif/2"}}).encode(), False
        if "api.github.com" in url:
            return 200, {"content-type": "application/json"}, b'{"items": []}', False
        return 200, {"content-type": "image/png"}, png(2 if "img3" in url else 1, 64 if "img1" in url else 128), False

    cliente = Polite(transport=transporte, solo_confiables=True, sleep=lambda *_: None)
    r = A.aprender(tmp_path, "quiero cuero gastado", client=cliente, fuentes=("artic",), consultas=1)
    assert [f["titulo"] for f in r["nuevas"]] == ["Obra 1", "Obra 3"] and r["copias_descartadas"] == 1 and r["terminos"] == ["cuero gastado"]
    assert all(f["url"].startswith("https://www.artic.edu/") and f["licencia"] for f in r["nuevas"])
    otra = A.aprender(tmp_path, "quiero cuero gastado", client=cliente, fuentes=("artic",), consultas=1)
    assert otra["en_la_libreta"] == 2 and not [f for f in otra["nuevas"] if f["titulo"] != "Obra 2"]


def test_el_visor_anota_rasgos_sin_guardar_el_cuadro_y_solo_de_sitios_seguros(tmp_path):
    import io

    import numpy as np
    from PIL import Image

    from kernel_ai import android
    from kernel_ai.research import aprender, visor

    def png(a):
        b = io.BytesIO()
        Image.fromarray(a).save(b, "PNG")
        return b.getvalue()

    cuadro = png(np.random.default_rng(3).integers(0, 255, (90, 160, 3), np.uint8))
    url = "https://www.youtube.com/watch?v=abc"
    r = visor.anotar(tmp_path, url, cuadro)
    assert r["nueva"] and r["ficha"]["paleta"] and r["ficha"]["url"] == url
    assert not visor.anotar(tmp_path, url, cuadro)["nueva"]                                          # el mismo cuadro no se anota dos veces
    assert "protegido" in visor.anotar(tmp_path, url, png(np.zeros((90, 160, 3), np.uint8)))["motivo"]
    assert len(aprender.libreta(tmp_path)["fichas"]) == 1 and not list(tmp_path.rglob("*.png"))
    with pytest.raises(Exception):
        visor.anotar(tmp_path, "https://youtube.com.videos-gratis.example/", cuadro)
    assert android.sitio_permitido(url) and not android.sitio_permitido("https://paginarara.example/")
