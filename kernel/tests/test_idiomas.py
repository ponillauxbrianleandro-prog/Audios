"""Buscador por idiomas: primero el idioma del pedido y la frase tal cual; los otros, aparte y marcados. Red falsa, con controles negativos."""
import json

from kernel_ai.research import idiomas as I
from kernel_ai.research import investigate as INV
from test_investigar import _openverse, _png
from test_research import client
from test_server import api, srv  # noqa: F401 — servidor de verdad en un puerto libre


def test_detecta_el_idioma_y_dice_como():
    assert I.detectar("quiero una vaquera con el abrigo verde")["lang"] == "es"
    assert I.detectar("I want a cowgirl with a green coat", "es")["lang"] == "en"
    assert I.detectar("Војник са шлемом")["lang"] == "sr"
    # control negativo: sin palabras reconocibles no adivina, usa la configuración y lo dice
    assert I.detectar("xqzt 123", "en") == {"lang": "en", "como": "configuración"}


def test_traduce_solo_lo_que_conoce_y_declara_el_resto():
    t = I.traducir("soldado con máscara de gas y poncho", "es", "en")
    assert t["q"] == "soldier gas mask" and t["sin_traducir"] == ["poncho"]
    assert I.traducir("zzz qqq", "es", "en")["q"] == "", "no inventa una consulta"


def test_la_primera_consulta_es_la_frase_en_su_idioma_y_las_otras_van_aparte():
    qs = INV.queries_for(kind="pixel", card={"hat": {"kind": "cowboy"}}, text="vaquera con chaleco", lang="es")
    assert qs[0]["q"] == "vaquera con chaleco" and qs[0]["lang"] == "es" and qs[0]["pasada"] == "idioma del pedido"
    propias = [q for q in qs if q["pasada"] == "idioma del pedido"]
    otras = [q for q in qs if q["pasada"] == "otro idioma"]
    assert all(q["lang"] == "es" for q in propias) and any("sombrero" in q["q"] for q in propias)
    assert otras and all(q["lang"] != "es" for q in otras) and any(q["q"] == "cowgirl vest" for q in otras)
    assert qs.index(otras[0]) > qs.index(propias[-1]), "no se mezclan"


def test_pedido_en_ingles_no_se_traduce_primero():
    qs = INV.queries_for(kind="painted", text="a soldier with a helmet", lang="es")
    assert qs[0]["q"] == "a soldier with a helmet" and qs[0]["lang"] == "en"
    assert any(q["lang"] == "es" and q["q"] == "soldado casco" for q in qs)


def test_informe_registra_idioma_fecha_tipo_de_fuente_y_orden(tmp_path):
    c, _, _ = client({"https://api.openverse.org/v1/images/": (200, {"content-type": "application/json"}, _openverse(["Paisaje", "Vaquera con chaleco"])),
                      "https://img.ejemplo.org/": (200, {"content-type": "image/png"}, _png())})
    inv = INV.investigate(tmp_path, INV.queries_for(text="vaquera con chaleco", lang="es"), client=c, sources=("openverse",))
    f = inv["findings"][0]
    assert f["title"] == "Vaquera con chaleco" and f["relevance"] > inv["findings"][-1]["relevance"], "lo que coincide con lo pedido va primero"
    assert f["query_lang"] == "es" and f["source_type"] == "comunidad" and len(f["accessed"]) == 10
    assert all({"q", "lang", "pasada", "accessed"} <= set(r) for r in inv["queries"])


def test_un_resultado_rechazado_no_vuelve(tmp_path):
    rutas = {"https://api.openverse.org/v1/images/": (200, {"content-type": "application/json"}, _openverse(["Vaquera A", "Vaquera B"])),
             "https://img.ejemplo.org/": (200, {"content-type": "image/png"}, _png())}
    q = [{"q": "vaquera", "why": "t", "lang": "es", "pasada": "idioma del pedido"}]
    antes = INV.investigate(tmp_path, q, client=client(rutas)[0], sources=("openverse",))
    mala = antes["findings"][0]["page_url"]
    INV.rechazar(tmp_path, mala)
    despues = INV.investigate(tmp_path, q, client=client(rutas)[0], sources=("openverse",))
    assert mala not in [f["page_url"] for f in despues["findings"]] and despues["n_findings"] == antes["n_findings"] - 1 and despues["rechazados_omitidos"] == 1


def test_investigar_no_alimenta_el_entrenamiento(tmp_path):
    """Las imágenes de la red se miden en memoria: en la carpeta de datos no queda ninguna imagen ni referencia nueva."""
    c, _, _ = client({"https://api.openverse.org/v1/images/": (200, {"content-type": "application/json"}, _openverse(["Vaquera"])),
                      "https://img.ejemplo.org/": (200, {"content-type": "image/png"}, _png())})
    INV.investigate(tmp_path, INV.queries_for(text="vaquera"), client=c, sources=("openverse",))
    archivos = [p for p in tmp_path.rglob("*") if p.is_file()]
    assert not [p for p in archivos if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".db", ".sqlite")], archivos
    assert json.dumps(INV.cargar_rechazados(tmp_path)) == "[]"


def test_la_api_rechaza_un_enlace_y_no_otra_cosa(api):
    st, _, r = api.post("/api/research/reject", {"page_url": "https://ejemplo.org/mala"})
    assert st == 200 and r["rechazados"] == 1
    st, _, _ = api.post("/api/research/reject", {"page_url": "javascript:alert(1)"})
    assert st == 400
