"""Bloques con palabra clave, todo en uno (100.000 palabras) y el apartado Sistema. El código pegado se lee: no se ejecuta."""
import json

import pytest

from kernel_ai import sistema
from kernel_ai.core.errors import UserError
from kernel_ai.proyecto import bloques, referencias
from kernel_ai.proyecto.memoria import Proyecto


@pytest.fixture()
def juego(tmp_path, monkeypatch):
    monkeypatch.setenv("KERNEL_HOME", str(tmp_path))
    return Proyecto.crear("Prueba", "pedido")


def test_repartir_por_titulos():
    t = "una aventura\nPersonaje: Vera, exploradora\nlleva botas\n## Mecánica\nquiero planear\n[objetos]\nun farol\nMundo: la isla"
    assert [k for k, _ in bloques.repartir(t)] == [None, "personaje", "mecanica", "objetos", "mundo"]
    assert bloques.repartir("El personaje camina por el mundo")[0][0] is None          # una palabra en medio de la frase no es un título


def test_bloque_manda_el_area_y_anota_lo_que_recuperar(juego):
    r = juego.bloque("Vestimenta", "Botas gastadas. Recuperá la capa roja de la imagen 2.")
    assert r["requisitos"] and {x["area"] for x in r["requisitos"]} == {"personaje"}
    assert juego.recuperar()[0]["palabra"] == "vestimenta" and "capa roja" in juego.recuperar()[0]["que"]
    assert referencias.interpretar("Recuperá la capa de la imagen 2.")[0]["tomar"] == "capa"
    juego.corregir_referencia(2, {"tomar": "la capa y el broche"})
    assert juego.leer("referencias")[0]["tomar"] == "la capa y el broche"
    with pytest.raises(ValueError):
        juego.bloque("cualquiera", "x")


def test_todo_en_uno_aguanta_cien_mil_palabras(juego):
    trozo = " ".join(f"La torre {i} tiene una puerta de hierro y un guardián cansado." for i in range(3200))
    texto = f"Mundo:\n{trozo}\nMecánica:\n{trozo.replace('torre', 'palanca')}\nHistoria:\n{trozo.replace('torre', 'carta')}"
    assert len(texto.split()) > 100_000
    r = juego.todo(texto)
    assert [b["palabra"] for b in r["bloques"]] == ["mundo", "mecanica", "historia"] and r["requisitos"] > 1000


def test_el_codigo_pegado_se_entiende_y_no_se_ejecuta(juego, tmp_path):
    marca = tmp_path / "ejecutado"
    codigo = f"extends CharacterBody3D\nfunc _ready():\n\tOS.execute('touch', ['{marca}'])\n\tvar health = 3\n# doble salto y dash, planear\nimport os\nos.system('touch {marca}')\n"
    a = sistema.analizar(codigo)
    assert a["ejecutado"] is False and not marca.exists()
    assert {"doble_salto", "impulso", "planear"} <= set(a["mecanicas"])
    assert "vida" in a["conceptos"] and "ejecuta programas" in a["avisos"]


def test_disenar_y_pasar_al_juego(juego):
    a = sistema.analizar("Quiero un juego con trepar por enredaderas, inventario y tienda. Agregá llaves y puertas.")
    d = sistema.disenar("Torre", [a], recuperar="el planeo")
    assert {"trepar", "llave", "planear"} <= set(d["mecanicas"]) and {"inventario", "economia"} <= set(d["pendientes"])
    assert sistema.leer(d["id"]) == d and sistema.listar()[0]["id"] == d["id"]
    r = sistema.aplicar(d["id"], juego)
    assert r["aplicadas"] and any(x["area"] == "mecanica" for x in juego.leer("requisitos"))
    with pytest.raises(UserError):
        sistema.leer("../x")
    with pytest.raises(UserError):
        sistema.disenar("vacío", [])


def test_buscar_sin_red_lo_dice(monkeypatch):
    from kernel_ai.research.http import FetchError

    class Sin:
        def get(self, *a, **k):
            raise FetchError("offline", "sin red")

    with pytest.raises(UserError):
        sistema.buscar("Celeste", cliente=Sin())


def test_rutas_de_la_app(juego):
    from starlette.testclient import TestClient

    from kernel_ai.server.app import create_app
    h = {"X-Kernel": "1"}
    with TestClient(create_app(), base_url="http://127.0.0.1") as c:
        assert c.get("/api/system").json()["juegos"][0]["titulo"] == "Prueba"
        largo = "La isla tiene un faro viejo. " * 60_000                       # más de 1 MB en un solo pedido
        r = c.post(f"/api/games/{juego.leer('manifest')['id']}/all", json={"text": "Mundo:\n" + largo}, headers=h)
        assert r.status_code == 200, r.text
        assert c.post("/api/system/analizar", json={"text": "salto y dash"}, headers=h).json()["mecanicas"]
        assert c.get("/api/academia/mejora").json()["rondas"] == 0
        assert c.post("/api/academia/mejora", json={"continua": True}, headers=h).json()["continua"] is True
        assert c.get("/api/academia/memoria").json() == {"entradas": []}
