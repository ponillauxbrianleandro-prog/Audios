"""La puerta de entrada de la app de Android (kernel_ai/android.py), probada en una computadora con el servidor REAL en un hilo (lo mismo que hace KernelService con Chaquopy).

Lo que importa acá: en un teléfono las otras apps también llegan a 127.0.0.1, así que SIN la clave no tiene que pasar NADA; con la clave, todo anda como siempre;
el cierre es ordenado; los datos nuevos no se pisan con un Kernel viejo; el respaldo se puede volver a leer. Cada control de seguridad tiene su control negativo
(una comprobación que no puede fallar no prueba nada)."""
import json
import socket
import threading
import time
import zipfile
from pathlib import Path

import pytest
import uvicorn

from kernel_ai import android
from kernel_ai.server import app as app_mod
from kernel_ai.server.workspace import Workspace
from conftest import make_scene
from test_server import Client, png


@pytest.fixture(autouse=True)
def _entorno_limpio(monkeypatch):
    monkeypatch.setenv("OPENBLAS_NUM_THREADS", "2")          # `_prepare_env` lo fija con setdefault: acá queda acotado a la prueba
    with android._lock:
        android._S.update(state="idle", port=0, error=None, home=None, started=None, token=None, server=None, app=None, ws=None)
    android._stop_requested.clear()


class Arranque:
    """Arranca `android.run` en un hilo, como el servicio de la app."""

    def __init__(self, home, port=0):
        self.home, self.result = Path(home), None
        self.thread = threading.Thread(target=lambda: setattr(self, "result", json.loads(android.run(str(home), port))), daemon=True)
        self.thread.start()

    def esperar(self, estado="ready", timeout=30):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            st = json.loads(android.status())
            if st["state"] == estado or st["state"] == "failed":
                return st
            time.sleep(0.05)
        raise AssertionError(f"no llegó al estado {estado}: {android.status()}")

    def cerrar(self, timeout=15):
        android.stop()
        self.thread.join(timeout)
        assert not self.thread.is_alive(), "el servidor no se cerró"


@pytest.fixture
def app_android(kernel_home):
    a = Arranque(kernel_home)
    st = a.esperar()
    assert st["state"] == "ready", st
    yield a, st
    if a.thread.is_alive():
        a.cerrar()


# ───────────────────────────────────────────────────────────── la clave es obligatoria
def test_sin_clave_no_pasa_nada_y_con_clave_todo_anda(app_android):
    a, st = app_android
    port, token = st["port"], st["token"]
    assert port > 1023 and len(token) >= 20
    sin = Client(port)
    for ruta in ("/api/status", "/api/doctor", "/api/settings", "/api/datasets", "/api/token", "/api/capsules", "/api/jobs", "/ui/js/app.js", "/manifest.webmanifest"):
        code, _, body = sin.get(ruta)
        assert code == 401, f"{ruta} respondió {code} sin clave: {body!r:.120}"
    code, _, _ = sin.get("/")
    assert code == 401
    code, _, _ = sin.req("POST", "/api/shutdown")
    assert code == 401                                                       # tampoco se puede cerrar el servidor de otra persona
    code, _, _ = sin.req("POST", "/api/datasets/default/items", body=b"x", headers={"X-Filename": "a.png"})
    assert code == 401
    mala = Client(port, token="x" * len(token))
    assert mala.get("/api/status")[0] == 401
    con = Client(port, token)
    code, _, d = con.get("/api/status")
    assert code == 200 and d["app"] == "kernel" and d["lan_active"] is False and d["capabilities"]["pintar"] is True       # la red local NO se abre
    code, _, t = con.get("/api/token")
    assert code == 200 and t["token"] == token and "note" not in t
    assert con.get("/ui/js/app.js", raw=True)[0] == 200


def test_la_primera_vez_entra_con_la_clave_en_la_direccion_y_despues_con_la_cookie(app_android):
    _, st = app_android
    c = Client(st["port"])
    code, hdr, _ = c.get(f"/?token={st['token']}", raw=True)
    assert code == 303 and hdr["location"] == "/"
    cookie = hdr["set-cookie"]
    assert cookie.startswith(f"kernel_token={st['token']}") and "httponly" in cookie.lower() and "samesite=strict" in cookie.lower()
    code, _, html = c.get("/", headers={"Cookie": f"kernel_token={st['token']}"}, raw=True)
    assert code == 200 and b"<html" in html.lower()
    assert c.get("/", headers={"Cookie": "kernel_token=otra-cosa"}, raw=True)[0] == 401


def test_escucha_solo_en_loopback_y_rechaza_otro_host(app_android):
    _, st = app_android
    server = android._S["server"]
    assert server.servers[0].sockets[0].getsockname()[0] == "127.0.0.1"
    code, _, _ = Client(st["port"], st["token"]).get("/api/status", host="evil.example")
    assert code == 403                                                       # defensa contra «DNS rebinding»: aun con la clave


def test_control_negativo_sin_require_token_el_chequeo_si_falla(kernel_home):
    """La misma comprobación de arriba, contra un servidor armado SIN `require_token`, tiene que fallar: si no, la prueba de arriba no probaba nada."""
    ws = Workspace()
    app = app_mod.create_app(ws, lan=False, require_token=False)
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=0, log_level="error"))
    th = threading.Thread(target=server.run, daemon=True)
    th.start()
    end = time.monotonic() + 20
    while not server.started and time.monotonic() < end:
        time.sleep(0.02)
    try:
        code, _, _ = Client(app_mod.bound_port(server)).get("/api/status")
        assert code == 200                                                   # sin la opción, cualquiera pasa: así de simple es lo que la opción evita
        with pytest.raises(AssertionError):
            assert code == 401, "esto es lo que comprueba la prueba real"
    finally:
        server.should_exit = True
        th.join(15)
        ws.close()


# ───────────────────────────────────────────────────────────── ciclo de vida
def test_cierre_ordenado_por_stop_y_por_la_api(kernel_home):
    a = Arranque(kernel_home)
    st = a.esperar()
    assert st["state"] == "ready"
    a.cerrar()
    assert a.result["state"] == "stopped" and a.result["token"] is None
    assert android.stop() is False                                           # ya no hay nada que cerrar

    b = Arranque(kernel_home)                                                # el mismo proceso puede volver a arrancar (el servicio se reabre)
    st = b.esperar()
    assert st["state"] == "ready"
    code, _, d = Client(st["port"], st["token"]).req("POST", "/api/shutdown")      # «Cerrar Kernel» desde la interfaz
    assert code == 200 and d["ok"] is True
    b.thread.join(15)
    assert not b.thread.is_alive() and b.result["state"] == "stopped"


def test_stop_que_llega_durante_el_arranque(kernel_home):
    a = Arranque(kernel_home)
    end = time.monotonic() + 10
    while json.loads(android.status())["state"] == "idle" and time.monotonic() < end:
        time.sleep(0.001)
    assert android.stop() is True                                            # puede llegar en cualquier momento del arranque (antes o después de que exista el servidor): se cumple igual
    a.thread.join(30)
    assert not a.thread.is_alive(), "el cierre pedido durante el arranque se perdió"
    assert a.result["state"] == "stopped", a.result


def test_el_puerto_se_conserva_entre_aperturas_y_el_ocupado_se_cambia(tmp_path):
    home = tmp_path / "h"
    home.mkdir()
    assert android._wanted_port(home, 0) == 0                                # nunca arrancó
    assert android._wanted_port(home, 4321) == 4321                          # el pedido explícito manda
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    ocupado = s.getsockname()[1]
    try:
        (home / android.PORT_FILE).write_text(f"{ocupado}\n")
        assert android._wanted_port(home, 0) == 0                            # el de la vez anterior lo usa otra cosa: que elija el sistema
    finally:
        s.close()
    (home / android.PORT_FILE).write_text(f"{ocupado}\n")
    assert android._wanted_port(home, 0) == ocupado                          # liberado: se vuelve a usar el mismo (la interfaz no «cambia de sitio»)
    for basura in ("", "abc", "99999", "80"):
        (home / android.PORT_FILE).write_text(basura)
        assert android._wanted_port(home, 0) == 0


def test_el_puerto_guardado_se_reusa_aunque_el_servidor_anterior_dejara_conexiones_cerradas(tmp_path):
    """El caso real del teléfono, que mostró la prueba t99 en un emulador (el puerto cambiaba en cada cierre y la interfaz «olvidaba» su tema y su conjunto):
    la interfaz mantiene conexiones abiertas; al cerrar el servidor quedan en TIME_WAIT y un bind() común falla aunque uvicorn SÍ pueda abrir ese puerto."""
    srv = socket.socket()
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    puerto = srv.getsockname()[1]
    cli = socket.create_connection(("127.0.0.1", puerto))
    conn, _ = srv.accept()
    conn.close()                                   # cierra primero el servidor: el TIME_WAIT queda de su lado, en el puerto del servidor
    cli.close()
    srv.close()
    comun = socket.socket()
    try:
        try:
            comun.bind(("127.0.0.1", puerto))
            se_puede_con_bind_comun = True
        except OSError:
            se_puede_con_bind_comun = False
    finally:
        comun.close()
    if se_puede_con_bind_comun:
        pytest.skip("en este sistema un bind() común ya puede abrir un puerto en TIME_WAIT: la prueba no demostraría nada")
    (tmp_path / android.PORT_FILE).write_text(f"{puerto}\n")
    assert android._free(puerto), "el puerto de un servidor recién cerrado tiene que poder volver a usarse"
    assert android._wanted_port(tmp_path, 0) == puerto
    # control negativo: un puerto con un servidor ESCUCHANDO sigue contando como ocupado (SO_REUSEADDR no tiene que dejar pisarlo)
    vivo = socket.socket()
    vivo.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    vivo.bind(("127.0.0.1", 0))
    vivo.listen(1)
    try:
        assert not android._free(vivo.getsockname()[1])
    finally:
        vivo.close()


def test_el_puerto_real_queda_guardado(kernel_home):
    a = Arranque(kernel_home)
    st = a.esperar()
    try:
        assert int((kernel_home / android.PORT_FILE).read_text().strip()) == st["port"]
    finally:
        a.cerrar()


def test_datos_de_una_version_mas_nueva_no_se_tocan(kernel_home):
    kernel_home.mkdir(parents=True)
    (kernel_home / "schema.json").write_text(json.dumps({"schema_version": 999}))
    antes = {p.name: p.read_bytes() for p in kernel_home.iterdir()}
    a = Arranque(kernel_home)
    st = a.esperar("failed")
    a.thread.join(15)
    assert st["state"] == "failed" and "versión más nueva" in st["error"], st
    assert {p.name: p.read_bytes() for p in kernel_home.iterdir() if p.is_file()} == {k: v for k, v in antes.items()}     # ni un archivo cambió
    assert st["token"] is None                                               # fallado: no se entrega la clave


def test_no_arranca_dos_veces(app_android):
    a, st = app_android
    otra = json.loads(android.run(str(a.home)))                              # un segundo `run` (el servicio reabierto) no crea otro servidor
    assert otra["state"] == "ready" and otra["port"] == st["port"]


# ───────────────────────────────────────────────────────────── trabajos en curso (para el wake lock)
def test_status_cuenta_los_trabajos_en_curso(app_android):
    a, st = app_android
    assert json.loads(android.status())["busy"] == 0
    jobs = android._S["app"].state.jobs
    gate = threading.Event()

    def _espera(ctx, p):
        gate.wait(20)
        return {"ok": True}
    jobs.runners["_espera"] = _espera
    code, _, j = Client(st["port"], st["token"]).post("/api/jobs", {"kind": "_espera", "params": {}})
    assert code in (200, 201, 202), j
    try:
        end = time.monotonic() + 15
        while json.loads(android.status())["busy"] != 1 and time.monotonic() < end:
            time.sleep(0.05)
        assert json.loads(android.status())["busy"] == 1
    finally:
        gate.set()
    end = time.monotonic() + 15
    while json.loads(android.status())["busy"] != 0 and time.monotonic() < end:
        time.sleep(0.05)
    assert json.loads(android.status())["busy"] == 0


# ───────────────────────────────────────────────────────────── respaldo, restauración y registro
def _con_datos(client):
    code, _, r = client.req("POST", "/api/datasets/default/items", body=png(make_scene(96)), headers={"X-Filename": "escena.png", "X-License": "propia"})
    assert code == 201, r
    return r


def test_respaldo_y_restauracion_en_otra_instalacion(app_android, tmp_path, monkeypatch):
    a, st = app_android
    c = Client(st["port"], st["token"])
    item = _con_datos(c)
    out = json.loads(android.backup(str(tmp_path / "salida")))
    z = Path(out["path"])
    assert z.is_file() and out["size"] == z.stat().st_size and out["name"].startswith("kernel-datos-") and out["name"].endswith(".zip")
    with zipfile.ZipFile(z) as zz:
        names = zz.namelist()
    assert "BACKUP.json" in names and not any(n == "token" or n.startswith(("logs/", "cache/")) for n in names)       # sin la clave, sin registros ni caché
    a.cerrar()

    otra = tmp_path / "otra_instalacion"                                     # un teléfono nuevo: carpeta de datos vacía
    monkeypatch.setenv("KERNEL_HOME", str(otra))
    ws = Workspace(otra)
    res = json.loads(android.restore(str(z)))
    ws.close()
    assert res.get("restored", 0) > 0 and "error" not in res, res
    assert any(p.is_file() for p in otra.rglob("*") if "datasets" in p.parts), "las referencias no volvieron"
    again = json.loads(android.restore(str(z)))                               # volver a restaurar no pisa nada
    assert again["restored"] == 0 and again["kept_existing"] >= res["restored"] and item["new"] is True


def test_restaurar_algo_que_no_es_un_respaldo_da_un_error_claro(tmp_path, kernel_home):
    Workspace(kernel_home).close()
    casi = tmp_path / "casi.zip"
    with zipfile.ZipFile(casi, "w") as z:
        z.writestr("hola.txt", "no soy un respaldo")
    r = json.loads(android.restore(str(casi)))
    assert "error" in r and "respaldo" in r["error"].lower()
    roto = tmp_path / "roto.zip"
    roto.write_bytes(b"esto no es un zip")
    r = json.loads(android.restore(str(roto)))
    assert "error" in r and "respaldo" in r["error"].lower()
    r = json.loads(android.restore(str(tmp_path / "no_existe.zip")))
    assert "error" in r
    assert not (kernel_home / "hola.txt").exists()


def test_el_registro_nunca_trae_la_clave(app_android):
    a, st = app_android
    log = a.home / "logs" / "server.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text(f"2026 INFO algo\n2026 INFO url con clave ?token={st['token']} fin\n", encoding="utf-8")
    texto = android.log_text("Redmi de prueba · Android 14")
    assert "Redmi de prueba" in texto and "Kernel " in texto and "algo" in texto
    assert st["token"] not in texto and "<clave>" in texto
    log.unlink()
    assert "todavía no hay registro" in android.log_text()
