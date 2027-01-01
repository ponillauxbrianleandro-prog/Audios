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
