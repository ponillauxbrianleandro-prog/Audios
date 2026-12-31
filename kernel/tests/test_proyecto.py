"""El proyecto persistente: no olvida, no borra al corregir, entiende «imagen N» y no se da por completado sin evidencia."""
import pytest

from kernel_ai.lengua import modelo
from kernel_ai.proyecto import cuestionario as Q
from kernel_ai.proyecto import referencias as R
from kernel_ai.proyecto.memoria import CRITERIOS, Proyecto


def reglas(texto):
    return modelo.partir(texto, lambda m, e: '{"ideas": []}')


def nuevo(**k):
    return Proyecto.crear("Faro", k.get("modo", "guiado"))


def test_el_cuestionario_se_ve_entero_desde_el_principio_en_los_dos_idiomas():
    p = nuevo()
    for lang in ("es", "en"):
        s = p.secciones(lang)
        assert [x["id"] for x in s] == list("ABCDEFGHIJKL") and all(x["titulo"] and x["descripcion"] and x["preparar"] and x["preguntas"] for x in s)
        assert {x["estado"] for x in s} == {"sin_empezar"}


def test_una_respuesta_larga_se_reparte_y_la_produccion_arranca_antes_de_terminar():
    p = nuevo()
    r = p.decir("La protagonista lleva campera roja. Pasa en un bosque de noche. Puede trepar y saltar. Música tranquila.", partir=reglas)
    assert {x["seccion"] for x in r["requisitos"]} >= {"D", "C", "F", "J"}
    assert {t["area"] for t in r["tareas_nuevas"]} >= {"personaje", "entorno", "mecanica", "audio"}
    assert sum(s["estado"] != "sin_empezar" for s in p.secciones()) >= 4 and sum(s["estado"] == "sin_empezar" for s in p.secciones()) >= 6


def test_no_olvida_al_reabrir_ni_duplica_ni_borra_al_corregir():
    p = nuevo()
    a = p.decir("Puede trepar paredes.", partir=reglas)["requisitos"][0]
    p.decir("La lluvia cae de noche.", partir=reglas)
    otro = Proyecto.abrir(p.leer("manifest")["id"])                      # otro proceso, otro chat
    assert [r["id"] for r in otro.leer("requisitos")] == ["REQ-0001", "REQ-0002"] and len(otro.leer("mensajes")) == 2
    assert otro.decir("Puede trepar paredes.", partir=reglas)["requisitos"] == []
    otro.corregir(a["id"], "Puede trepar solo sogas.")
    reqs = otro.leer("requisitos")
    assert reqs[0]["historia"][0]["texto"] == "Puede trepar paredes" and reqs[1]["texto"] == "La lluvia cae de noche"
    otro.volver("P001")
    assert otro.leer("requisitos")[0]["texto"] == "Puede trepar paredes"


@pytest.mark.parametrize("texto,numero,campo,esperado", [
    ("De la imagen 6 solo el frasco, lo vas a usar como objeto que se junta por todo el mapa.", 6, "tomar", "frasco"),
    ("imagen 6 solo el frasco. Lo vas a usar como objeto del mapa.", 6, "uso", "objeto del mapa"),
    ("La imagen 2 usala solo para los colores, no copies al personaje.", 2, "excluir", "personaje"),
    ("From image 4 only the train, without the people.", 4, "excluir", "people"),
    ("Imagen 3: el sombrero.", 3, "tomar", "sombrero"),
])
def test_imagen_n(texto, numero, campo, esperado):
    r = R.interpretar(texto)
    assert len(r) == 1 and r[0]["numero"] == numero and esperado in r[0][campo], r


def test_varias_imagenes_y_una_frase_que_no_es_de_la_imagen():
    r = {x["numero"]: x for x in R.interpretar("Imagen 1 para la silueta, imagen 2 para la ropa. El jefe tiene tres fases.")}
    assert r[1]["aspectos"] == ["silueta"] and r[2]["aspectos"] == ["ropa"] and "fases" not in r[2]["cita"]
    assert R.interpretar("Sin imágenes, solo un juego.") == []


def test_adjuntos_numerados_y_asociados():
    p = nuevo()
    assert p.adjuntar("a.png", b"x")["numero"] == 1 and p.adjuntar("../b.png", b"y")["numero"] == 2
    p.decir("De la imagen 2 solo el frasco.", partir=reglas)
    r = p.leer("referencias")[1]
    assert r["archivo"].startswith("002-") and "/" not in r["archivo"] and r["tomar"] == "frasco"


def test_no_se_completa_sin_evidencia_y_se_reabre():
    p = nuevo(modo="pedido")
    p.decir("Un juego de un faro. Puede prender la luz.", partir=reglas)
    d = p.decidir("agregar mareas", "le da ritmo")
    assert p.falta()
    with pytest.raises(ValueError):
        p.completar()
    t = p.leer("tareas")[0]
    with pytest.raises(ValueError):
        p.avanzar(t["id"], "hecha")                                      # control negativo: sin evidencia no hay «hecha»
    (p.carpeta / "prueba.txt").write_text("ok")
    for x in p.leer("tareas"):
        p.avanzar(x["id"], "hecha", "prueba.txt")
    for c in CRITERIOS:
        p.criterio(c, "prueba.txt")
    assert p.falta() == [f"propuesta sin respuesta: {d['id']}"]
    p.responder_decision(d["id"], False)
    p.completar()
    assert p.leer("manifest")["estado"] == "completado" and (p.carpeta / "entrega-r1.json").is_file()
    p.decir("Ahora también tiene olas.", partir=reglas)
    m = p.leer("manifest")
    assert m["estado"] == "activo" and m["revision"] == 2 and p.falta() and len(p.leer("requisitos")) >= 3


def test_listar_y_rechazar_identificadores_raros():
    p = nuevo()
    assert [m["id"] for m in Proyecto.listar()] == [p.leer("manifest")["id"]]
    with pytest.raises(ValueError):
        Proyecto.abrir("../../etc")
    with pytest.raises(ValueError):
        Q.seccion("Z")


def test_la_app_crea_habla_adjunta_y_corrige(tmp_path):
    from starlette.testclient import TestClient

    from kernel_ai.server.app import create_app

    c = TestClient(create_app(), base_url="http://127.0.0.1")
    h = {"X-Kernel": "1"}
    g = c.post("/api/games", json={"title": "Faro", "mode": "guiado"}, headers=h).json()
    r = c.post(f"/api/games/{g['id']}/say", json={"text": "Puede trepar. De la imagen 1 solo el frasco.", "section": "F"}, headers=h)
    assert r.status_code == 200 and r.json()["requisitos"], r.text
    assert c.post(f"/api/games/{g['id']}/file", content=b"abc", headers={**h, "X-Filename": "f.png"}).status_code == 201
    v = c.get(f"/api/games/{g['id']}?lang=en").json()
    assert len(v["secciones"]) == 12 and v["referencias"][0]["archivo"] and v["referencias"][0]["tomar"] == "frasco"
    assert c.get(f"/api/games/{g['id']}/files/1").content == b"abc"
    assert c.post(f"/api/games/{g['id']}/fix", json={"id": v["requisitos"][0]["id"], "text": None}, headers=h).status_code == 200
    assert c.post(f"/api/games/{g['id']}/complete", json={}, headers=h).status_code == 400
    assert c.get("/api/games/nada").status_code == 400 and c.get(f"/api/games/{g['id']}/files/9").status_code == 404
