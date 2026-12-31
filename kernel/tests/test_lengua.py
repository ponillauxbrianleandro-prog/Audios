"""Diccionario y búsqueda de palabras, con una base chica armada por el mismo constructor desde fuentes de mentira (sin red y sin los 130 MB reales)."""
import gzip
import json

import pytest

from kernel_ai.lengua import aprender as A
from kernel_ai.lengua import clases as C
from kernel_ai.lengua.construir import construir
from kernel_ai.lengua.diccionario import Diccionario
from kernel_ai.research.http import Polite
from kernel_ai.semantic import orders, parser


def _es(word, glosses, pos="noun", tags=None, raw=None, forms=(), trad=(), form_of=None):
    senses = [{"glosses": [g], "tags": tags or [], "raw_tags": raw or []} for g in glosses]
    if form_of:
        senses = [{"glosses": ["forma"], "form_of": [{"word": form_of}]}]
    return {"word": word, "pos": pos, "lang_code": "es", "senses": senses, "forms": [{"form": f} for f in forms],
            "translations": [{"lang_code": "en", "word": t} for t in trad]}


ES = [
    _es("prenda", ["Cosa que se usa para cubrirse."], raw=["Vestimenta"]),
    _es("pantalón", ["Prenda de vestir que cubre de la cintura a los tobillos."], forms=["pantalones"], trad=["pants"]),
    _es("campera", ["Chaqueta de tela o cuero."], tags=["Argentina", "Uruguay"]),
    _es("chaqueta", ["Prenda exterior con mangas."]),
    _es("remera", ["Pluma de las alas de las aves.", "Prenda de vestir para el torso."], forms=["remeras"]),
    _es("zorro", ["(Alopex spp., Vulpes spp.) Nombre genérico de varios mamíferos."]),
    _es("mamífero", ["Animal vertebrado."]),
    _es("guadaña", ["Herramienta para segar a ras de tierra."], trad=["scythe"]),
    _es("tizona", ["Arma blanca de hoja larga."], trad=["sword"]),
    _es("mate", ["Primera persona del subjuntivo de matar."], pos="verb", form_of="matar"),
]


def _wordnet(d):
    d.mkdir()
    syn = {"noun": ["00000001 06 n 01 clothing 0 000 | things that cover the body", "00000002 06 n 01 sweatshirt 0 001 @ 00000001 n 0000 | a warm pullover",
                    "00000003 06 n 01 jar 0 001 @ 00000004 n 0000 | a vessel with a wide mouth", "00000004 06 n 01 container 0 000 | holds things"]}
    for pos in ("noun", "verb", "adj", "adv"):
        filas = syn.get(pos, [])
        (d / f"data.{pos}").write_text("".join(f + "\n" for f in filas), encoding="utf-8")
        idx = [f"{f.split()[4]} n 1 1 @ 1 0 {f.split()[0]}" for f in filas]
        (d / f"index.{pos}").write_text("".join(x + "\n" for x in idx), encoding="utf-8")
        (d / f"{pos}.exc").write_text("", encoding="utf-8")
    return d


@pytest.fixture(scope="module")
def base(tmp_path_factory):
    d = tmp_path_factory.mktemp("lengua")
    with gzip.open(d / "es.gz", "wt", encoding="utf-8") as f:
        f.write("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in ES))
    en = [{"word": "hoodie", "pos": "noun", "senses": [{"glosses": ["A sweatshirt with a hood."]}], "translations": [{"lang_code": "es", "word": "buzo"}],
           "forms": [{"form": "hoodies", "tags": ["plural"]}]},
          {"word": "zzyzx", "pos": "noun", "senses": [{"glosses": ["Nothing translated."]}]}]
    with gzip.open(d / "en.gz", "wt", encoding="utf-8") as f:
        f.write("".join(json.dumps(x) + "\n" for x in en))
    out = d / "lengua.sqlite"
    construir(out, d / "es.gz", _wordnet(d / "wn"), d / "en.gz")
    return out


@pytest.fixture
def dic(base, monkeypatch):
    monkeypatch.setenv("KERNEL_LENGUA", str(base))
    return Diccionario()


def test_clase_por_genero_y_por_cadena(dic):
    assert dic.elegir("pantalón").clase == "ropa"
    assert dic.elegir("campera").clase == "ropa"                     # chaqueta → prenda
    assert dic.elegir("zorro").clase == "animal"                     # los nombres científicos no tapan el género
    assert dic.elegir("remera").clase == "ropa"                      # la acepción de ropa gana a la de pluma
    assert dic.elegir("hoodies", lang="en").clase == "ropa"
    assert dic.buscar("zzyzx") == []                                 # sin traducción al español no entra


def test_plurales_acentos_y_region(dic):
    assert dic.elegir("pantalones").palabra == "pantalón"
    assert dic.elegir("pantalon").palabra == "pantalón"
    assert "Argentina" in dic.elegir("campera").region
    assert C.clave("año") == "año" != C.clave("ano")


def test_sin_base_no_rompe_ni_inventa(tmp_path):
    d = Diccionario(base=tmp_path / "no-hay.sqlite")
    assert d.estado()["base"] is False and d.buscar("pantalón") == [] and not d.existe("pantalón")


def test_correccion_manda_y_el_proyecto_no_se_filtra(dic):
    dic.corregir("campera", "es", "Abrigo de mi tío.", clase="ropa")
    assert dic.elegir("campera").glosa == "Abrigo de mi tío."
    dic.guardar("florpitz", "es", "Arma inventada.", clase="arma", proyecto="p1")
    assert dic.elegir("florpitz", proyecto="p1").clase == "arma" and dic.elegir("florpitz") is None
    with pytest.raises(ValueError):
        dic.guardar("x", "es", "  ")


def test_el_pedido_no_pierde_ni_cambia_palabras(dic):
    r = parser.parse("un personaje con pantalón azul, una campera y un blorfo")
    assert r.assets[0].colors.get("pants")
    assert "campera" in [e["palabra"] for e in r.entendidas] and "blorfo" in r.unparsed and "campera" not in r.unparsed
    assert not r.corrected
    # «tizona» no está en el vocabulario del motor, pero el diccionario dice que es un arma que en inglés es «sword»
    r = parser.parse("un personaje con tizona")
    assert r.assets[0].params.get("held") == "sword" and ("tizona", "sword") in r.equivalencias


def test_una_palabra_real_no_se_corrige_como_tipeo(dic, monkeypatch):
    assert parser.fix_typos("campera")[1] == []
    o = orders.parse("con guadaña")
    assert [e["palabra"] for e in o["entendidas"]] == ["guadaña"] and not o["unparsed"]


def _http(respuestas, pedidos):
    def transporte(url, headers, timeout, max_bytes):
        pedidos.append(url)
        for clave, (st, cuerpo) in respuestas.items():
            if clave in url:
                return st, {"content-type": "application/json"}, cuerpo, False
        return 404, {}, b"", False
    return Polite(transport=transporte, sleep=lambda s: None)


def _pagina(texto):
    return 200, json.dumps({"query": {"pages": {"1": {"extract": texto}}}}).encode()


WIKT = "== Español ==\n=== Etimología ===\nDe algo.\n==== Sustantivo femenino ====\n1 Indumentaria\nPrenda de lana que se abre por delante.\n== Inglés ==\n"


def test_aprende_de_la_red_y_lo_recuerda(dic):
    pedidos = []
    http = _http({"es.wiktionary.org": _pagina(WIKT)}, pedidos)
    r = A.aprender("saquito", "es", dic, http=http)
    assert r.encontrada and r.clase == "ropa" and r.alcance == "general" and r.fuente.startswith("https://es.wiktionary.org/")
    assert Diccionario().elegir("saquito").clase == "ropa"                 # quedó guardado para la próxima


@pytest.mark.parametrize("respuesta,motivo", [((429, b""), "limite"), ((200, b'{"query":{"pages":{"-1":{}}}}'), "no_figura")])
def test_si_no_se_encuentra_no_se_inventa(dic, respuesta, motivo):
    r = A.aprender("blorfo", "es", dic, http=_http({"/w/api.php": respuesta}, []))
    assert not r.encontrada and r.motivo == motivo and r.glosa == "" and dic.buscar("blorfo") == []


def test_la_app_consulta_aprende_y_recibe_correcciones(dic):
    from kernel_ai.lengua import servicio

    assert servicio.estado()["base"] and servicio.consultar("campera")["acepciones"]
    http = _http({"es.wiktionary.org": _pagina(WIKT)}, [])
    assert servicio.aprender(["saquito"], http=http)["resultados"][0]["encontrada"]
    assert servicio.corregir("blorfo", "un tambor de juguete")["acepciones"][0]["origen"] == "correccion"
    with pytest.raises(ValueError):
        servicio.consultar("../etc")


@pytest.mark.skipif(not __import__("os").environ.get("KERNEL_VIVO"), reason="sale a internet: correr con KERNEL_VIVO=1 (CI)")
@pytest.mark.parametrize("palabra,lang", [("pollera", "es"), ("hoodie", "en")])
def test_en_vivo_se_lee_una_definicion_real(palabra, lang):
    r = A.buscar_en_linea(palabra, lang, Polite(min_delay=2.0))
    if r.motivo == "limite":
        pytest.skip("el sitio pidió esperar: no se pudo comprobar la lectura")
    assert r.encontrada and len(r.glosa) > 20 and "wiktionary" in r.fuente, r
