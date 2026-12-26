"""Referencias desde un enlace (lo que pasa al arrastrar o copiar una imagen desde otra pestaña del navegador).

Se prueba contra un servidor http REAL en el equipo (nada de dobles que oculten el comportamiento de red) y, para lo que importa de verdad —que Kernel NO sirva de
puente hacia la red de la persona—, con las direcciones peligrosas de verdad. Como el servidor de prueba vive en 127.0.0.1 (que el cliente rechaza a propósito),
las pruebas de «lo que sí baja» usan `allow_private=True`, un permiso que solo existe en este módulo de pruebas; el camino normal se prueba aparte, sin ese permiso.
Cada comprobación de rechazo tiene su control: con el filtro apagado, la misma dirección SÍ baja (si no, la prueba no probaría nada).
"""
import io
import json
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

import numpy as np
import pytest
from PIL import Image

from kernel_ai.research import webimage
from kernel_ai.research.webimage import LinkError, fetch_image, host_interno, imagen_de_pagina, normalizar
from kernel_ai.server import ops
from kernel_ai.server.workspace import Workspace, WorkspaceError

FIX = Path(__file__).resolve().parent / "fixtures"
JPG = (FIX / "cma_1983.155.jpg").read_bytes()


def _png(color=(200, 40, 40), size=(64, 48)) -> bytes:
    b = io.BytesIO()
    Image.new("RGB", size, color).save(b, "PNG")
    return b.getvalue()


# ───────────────────────────────────────────────────────────── servidor de prueba
class Sitio(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self):
        super().__init__(("127.0.0.1", 0), _Manejador)
        self.visitas: list[str] = []
        self.thread = threading.Thread(target=self.serve_forever, daemon=True)
        self.thread.start()

    @property
    def base(self) -> str:
        return f"http://127.0.0.1:{self.server_address[1]}"

    def cerrar(self):
        self.shutdown()
        self.server_close()


class _Manejador(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):                      # silencio
        pass

    def _enviar(self, status, body=b"", tipo=None, extra=None, largo=None):
        self.send_response(status)
        if tipo:
            self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(body) if largo is None else largo))
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        s: Sitio = self.server
        ruta = urlsplit(self.path).path
        s.visitas.append(ruta)
        b = s.base
        if ruta == "/foto.jpg":
            return self._enviar(200, JPG, "image/jpeg")
        if ruta == "/Vale%20of%20Kashmir.png":
            return self._enviar(200, _png(), "image/png")
        if ruta == "/sin-tipo":
            return self._enviar(200, _png((10, 200, 10)))
        if ruta == "/octeto":
            return self._enviar(200, _png((10, 10, 200)), "application/octet-stream")
        if ruta == "/pagina":
            html = (f'<html><head><title>Una obra &amp; su pintor</title><meta property="og:title" content="Obra de prueba | Museo">'
                    f'<meta content="{b}/foto.jpg?x=1&amp;y=2" property="og:image"></head><body></body></html>')
            return self._enviar(200, html.encode(), "text/html; charset=utf-8")
        if ruta == "/pagina-relativa":
            return self._enviar(200, b"<HTML><HEAD><META NAME='twitter:image' CONTENT='/foto.jpg'></HEAD></HTML>", "text/html")
        if ruta == "/pagina-sin-imagen":
            return self._enviar(200, b"<html><head><title>Nada</title></head><body>hola</body></html>", "text/html")
        if ruta == "/pagina-a-pagina":
            return self._enviar(200, f'<meta property="og:image" content="{b}/pagina-sin-imagen">'.encode(), "text/html")
        if ruta == "/pagina-a-interno":
            return self._enviar(200, b'<meta property="og:image" content="http://169.254.169.254/latest/meta-data/x.png">', "text/html")
        if ruta == "/redir":
            return self._enviar(302, b"", extra={"Location": "/foto.jpg"})
        if ruta == "/redir-bucle":
            return self._enviar(302, b"", extra={"Location": "/redir-bucle"})
        if ruta.startswith("/cadena/"):
            n = int(ruta.rsplit("/", 1)[1])
            return self._enviar(302, b"", extra={"Location": f"/cadena/{n - 1}" if n > 0 else "/foto.jpg"})
        if ruta == "/redir-a-interno":
            return self._enviar(302, b"", extra={"Location": f"http://127.0.0.1:{s.server_address[1]}/secreto.png"})
        if ruta == "/redir-a-file":
            return self._enviar(302, b"", extra={"Location": "file:///etc/passwd"})
        if ruta == "/secreto.png":
            return self._enviar(200, _png((1, 2, 3)), "image/png")
        if ruta == "/svg":
            return self._enviar(200, b"<svg xmlns='http://www.w3.org/2000/svg'/>", "image/svg+xml")
        if ruta == "/svg-disfrazado":
            return self._enviar(200, b"<?xml version='1.0'?><svg xmlns='http://www.w3.org/2000/svg'/>", "application/octet-stream")
        if ruta == "/pdf":
            return self._enviar(200, b"%PDF-1.4", "application/pdf")
        if ruta == "/grande":
            return self._enviar(200, b"\0" * (3 * 1024 * 1024), "image/png")
        if ruta == "/miente-el-largo":
            return self._enviar(200, b"x", "image/png", largo=10 * 1024 * 1024)
        if ruta == "/imagen-falsa":
            return self._enviar(200, b"<html>esto no es una imagen</html>", "image/png")
        if ruta in ("/403", "/404", "/429", "/500"):
            return self._enviar(int(ruta[1:]), b"no", "text/plain")
        if ruta == "/gotea":
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.send_header("Content-Length", str(5 * 1024 * 1024))
            self.end_headers()
            try:
                for _ in range(200):
                    self.wfile.write(b"\0" * 1024)
                    self.wfile.flush()
                    time.sleep(0.1)
            except OSError:
                pass
            return None
        return self._enviar(404, b"no hay", "text/plain")


@pytest.fixture
def sitio():
    s = Sitio()
    yield s
    s.cerrar()


def baja(sitio, ruta, **kw):
    kw.setdefault("allow_private", True)
    return fetch_image(sitio.base + ruta, **kw)


# ───────────────────────────────────────────────────────────── lo que sí baja
def test_baja_una_imagen_directa_con_su_procedencia(sitio):
    r = baja(sitio, "/foto.jpg")
    assert r.data == JPG and r.content_type == "image/jpeg" and r.via == "direct" and r.page_url == "" and r.url == sitio.base + "/foto.jpg"
    assert r.filename == "foto.jpg"


def test_acepta_imagenes_sin_tipo_o_como_octet_stream_y_decide_el_contenido(sitio):
    assert baja(sitio, "/sin-tipo").content_type == ""                      # sin cabecera: no se inventa «text/plain»
    assert baja(sitio, "/octeto").content_type == "application/octet-stream"


def test_el_nombre_del_archivo_sale_del_enlace_y_es_seguro(sitio):
    assert baja(sitio, "/Vale%20of%20Kashmir.png").filename == "Vale of Kashmir.png"
    assert webimage._nombre_de("https://x.org/a/..%2F..%2Fetc%2Fpasswd") == "etc_passwd"               # sin barras ni «..»: no puede escaparse de ninguna carpeta
    assert webimage._nombre_de("https://x.org/") == "imagen-web"


def test_una_pagina_se_resuelve_a_su_imagen_principal_y_guarda_ambas_direcciones(sitio):
    r = baja(sitio, "/pagina")
    assert r.via == "page" and r.data == JPG and r.url == sitio.base + "/foto.jpg?x=1&y=2" and r.page_url == sitio.base + "/pagina"
    assert r.title == "Obra de prueba | Museo"
    assert baja(sitio, "/pagina-relativa").data == JPG                     # <META NAME=… CONTENT='/ruta'> en mayúsculas, comillas simples y ruta relativa


def test_la_pagina_sin_imagen_o_que_apunta_a_otra_pagina_da_un_mensaje_claro(sitio):
    with pytest.raises(LinkError) as e:
        baja(sitio, "/pagina-sin-imagen")
    assert e.value.kind == "no_image_in_page" and "Copiar dirección de la imagen" in str(e.value)
    with pytest.raises(LinkError) as e:
        baja(sitio, "/pagina-a-pagina")
    assert e.value.kind == "not_image"


def test_sigue_redirecciones_hasta_el_tope_y_no_mas(sitio):
    assert baja(sitio, "/redir").data == JPG
    assert baja(sitio, f"/cadena/{webimage.MAX_REDIRECTS - 1}").data == JPG
    for ruta in ("/redir-bucle", f"/cadena/{webimage.MAX_REDIRECTS + 3}"):
        with pytest.raises(LinkError) as e:
            baja(sitio, ruta)
        assert e.value.kind == "redirects", (ruta, e.value)


# ───────────────────────────────────────────────────────────── lo que no es una imagen / límites
@pytest.mark.parametrize("ruta,tipo,frase", [
    ("/svg", "not_image", "vectorial"), ("/svg-disfrazado", "not_image", "vectorial"), ("/pdf", "not_image", "application/pdf"),
    ("/403", "forbidden", "Guardala desde el navegador"), ("/404", "not_found", "revisá el enlace"), ("/429", "rate_limited", "no se reintenta"), ("/500", "http", "HTTP 500"),
])
def test_los_rechazos_dicen_que_hacer(sitio, ruta, tipo, frase):
    with pytest.raises(LinkError) as e:
        baja(sitio, ruta)
    assert e.value.kind == tipo and frase in str(e.value), str(e.value)


def test_el_tope_de_bytes_corta_mientras_se_baja_y_tambien_por_el_largo_declarado(sitio):
    with pytest.raises(LinkError) as e:
        baja(sitio, "/grande", max_bytes=1024 * 1024)
    assert e.value.kind == "too_large"
    with pytest.raises(LinkError) as e:
        baja(sitio, "/miente-el-largo", max_bytes=1024 * 1024)
    assert e.value.kind == "too_large"
    assert len(baja(sitio, "/grande", max_bytes=4 * 1024 * 1024).data) == 3 * 1024 * 1024        # control: con más tope, baja


def test_un_servidor_que_gotea_datos_se_corta_por_tiempo(sitio):
    t0 = time.monotonic()
    with pytest.raises(LinkError) as e:
        baja(sitio, "/gotea", max_bytes=10 * 1024 * 1024, deadline_s=1.0)
    assert e.value.kind == "timeout" and time.monotonic() - t0 < 6


def test_sin_conexion_el_error_es_de_red_y_no_un_traceback():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    puerto = s.getsockname()[1]
    s.close()                                                                # un puerto donde no escucha nadie
    with pytest.raises(LinkError) as e:
        fetch_image(f"http://127.0.0.1:{puerto}/x.png", allow_private=True)
    assert e.value.kind == "network" and "No pude conectarme" in str(e.value)


# ───────────────────────────────────────────────────────────── seguridad: no ser puente hacia la red de la persona
INTERNAS = ["localhost", "LOCALHOST.", "127.0.0.1", "127.1", "2130706433", "0x7f000001", "0.0.0.0", "10.1.2.3", "172.16.5.4", "192.168.0.1", "169.254.169.254", "100.64.0.1",
            "::1", "[::1]", "fe80::1", "fc00::1", "::ffff:127.0.0.1", "::ffff:10.0.0.1", "224.0.0.1", "impresora.local", "nas.lan", "router.home.arpa", "base.internal", "x.localhost"]
PUBLICAS = ["8.8.8.8", "1.1.1.1", "93.184.216.34", "2606:4700:4700::1111"]


@pytest.mark.parametrize("host", INTERNAS)
def test_los_hosts_internos_se_reconocen_aunque_vengan_disfrazados(host):
    assert host_interno(host), host


@pytest.mark.parametrize("host", PUBLICAS)
def test_los_hosts_publicos_no_se_confunden_con_internos(host):
    assert not host_interno(host), host                                      # control negativo: el filtro no es «todo es interno»


@pytest.mark.parametrize("url", ["http://127.0.0.1:9/x.png", "http://localhost/x.png", "http://[::1]/x.png", "http://0.0.0.0/x.png", "http://169.254.169.254/latest/meta-data/",
                                 "http://192.168.0.1/admin.png", "http://10.0.0.5:8080/x.png", "http://2130706433/x.png", "http://127.1/x.png", "http://[::ffff:127.0.0.1]/x.png"])
def test_el_camino_normal_no_baja_nada_de_redes_internas(url):
    with pytest.raises(LinkError) as e:
        fetch_image(url)
    assert e.value.kind == "internal_host" and "red" in str(e.value)


def test_control_con_el_filtro_apagado_la_misma_direccion_si_baja(sitio):
    with pytest.raises(LinkError) as e:
        fetch_image(sitio.base + "/foto.jpg")                                # 127.0.0.1: rechazada y SIN tocar el servidor
    assert e.value.kind == "internal_host" and sitio.visitas == []
    assert fetch_image(sitio.base + "/foto.jpg", allow_private=True).data == JPG and sitio.visitas == ["/foto.jpg"]


@pytest.mark.parametrize("url,tipo", [("file:///etc/passwd", "scheme"), ("ftp://ejemplo.org/x.png", "scheme"), ("javascript:alert(1)", "scheme"), ("data:image/png;base64,AAAA", "scheme"),
                                      ("//ejemplo.org/x.png", "scheme"), ("ejemplo.org/x.png", "scheme"), ("", "url"), ("   ", "url"), ("https://", "url"),
                                      ("https://usuario:clave@ejemplo.org/x.png", "url"), ("https://usuario@ejemplo.org/x.png", "url"), ("https://ejemplo.org:99999/x.png", "url"),
                                      ("https://ejemplo.org/a b.png", "url"), ("https://ejemplo.org/x\r\nHost: otro", "url"), ("https://ejemplo.org/" + "a" * 3000, "url")])
def test_las_direcciones_invalidas_se_rechazan_antes_de_salir_a_la_red(url, tipo):
    with pytest.raises(LinkError) as e:
        fetch_image(url)
    assert e.value.kind == tipo, (url[:60], e.value.kind, str(e.value))


def test_una_redireccion_a_un_host_interno_se_corta_y_nunca_se_pide(sitio, monkeypatch):
    # el primer salto parece público (se simula con el filtro) y redirige a 127.0.0.1: el segundo salto es el que tiene que frenarse
    real = webimage.host_interno
    monkeypatch.setattr(webimage, "host_interno", lambda h: False if h == "localhost" else real(h))
    puerto = sitio.server_address[1]
    with pytest.raises(LinkError) as e:
        fetch_image(f"http://localhost:{puerto}/redir-a-interno")
    assert e.value.kind == "internal_host" and "/secreto.png" not in sitio.visitas, "se pidió el destino interno"
    # control: con el filtro apagado la misma redirección SÍ se sigue (si no, la prueba no probaría nada)
    r = fetch_image(f"http://localhost:{puerto}/redir-a-interno", allow_private=True)
    assert r.data == _png((1, 2, 3)) and "/secreto.png" in sitio.visitas


def test_una_redireccion_a_file_o_la_imagen_principal_apuntando_adentro_se_rechazan(sitio, monkeypatch):
    real = webimage.host_interno
    monkeypatch.setattr(webimage, "host_interno", lambda h: False if h == "localhost" else real(h))
    puerto = sitio.server_address[1]
    with pytest.raises(LinkError):
        fetch_image(f"http://localhost:{puerto}/redir-a-file")
    with pytest.raises(LinkError) as e:                                      # la página declara una imagen en 169.254.169.254 (metadatos de la nube)
        fetch_image(f"http://localhost:{puerto}/pagina-a-interno")
    assert e.value.kind == "internal_host"


def test_la_direccion_se_normaliza_sin_cambiar_a_donde_apunta():
    assert normalizar("  HTTPS://Ejemplo.COM:8443/a/b.png?x=1&y=2#parte ") == "https://ejemplo.com:8443/a/b.png?x=1&y=2"
    assert normalizar("https://ejemplo.com/café.png") == "https://ejemplo.com/caf%C3%A9.png"
    assert normalizar("https://ejemplo.com/ya%20codificado.png") == "https://ejemplo.com/ya%20codificado.png"
    assert normalizar("https://ñandú.com/x.png") == "https://" + "ñandú.com".encode("idna").decode() + "/x.png"
    assert normalizar("http://[2606:4700:4700::1111]:8080/x") == "http://[2606:4700:4700::1111]:8080/x"
    assert normalizar("https://ejemplo.com") == "https://ejemplo.com/"


def test_el_buscador_de_imagen_de_pagina_lee_solo_etiquetas_y_ordena_por_prioridad():
    html = ('<meta name="twitter:image" content="/tw.jpg"><meta property="og:image" content="/og.jpg"><meta property="og:image:secure_url" content="https://cdn.x.org/seguro.jpg">'
            '<link rel="image_src" href="/viejo.jpg"><script>var og = "<meta property=og:image content=/trampa.jpg>"</script>')
    assert imagen_de_pagina(html, "https://x.org/p")[0] == "https://cdn.x.org/seguro.jpg"
    assert imagen_de_pagina('<meta name="twitter:image" content="/tw.jpg"><link rel=image_src href=/viejo.jpg>', "https://x.org/a/p")[0] == "https://x.org/tw.jpg"
    assert imagen_de_pagina('<link rel="image_src" href="v.jpg">', "https://x.org/a/p")[0] == "https://x.org/a/v.jpg"
    assert imagen_de_pagina('<meta property="og:image" content="data:image/png;base64,AAAA">', "https://x.org/")[0] is None
    assert imagen_de_pagina("<html>nada</html>", "https://x.org/") == (None, "")
    assert imagen_de_pagina("<title> Un  título \n largo </title>", "https://x.org/")[1] == "Un título largo"


# ───────────────────────────────────────────────────────────── operación (ops) y archivo de datos
def _ws():
    return Workspace()


def test_ops_agrega_la_referencia_con_su_procedencia_y_licencia_sin_verificar(sitio):
    ws = _ws()
    try:
        r = ops.add_reference_from_url(ws, "default", sitio.base + "/pagina", fetch=lambda u, max_bytes: fetch_image(u, max_bytes=max_bytes, allow_private=True))
        assert r["new"] and r["item"]["label"] == "imagen 1"
        it = ws.dataset("default").get(1)
        assert (it.origin, it.license, it.url, it.note) == ("web", "sin verificar", sitio.base + "/pagina", "Obra de prueba | Museo")    # la página, no solo el archivo
        assert r["source"]["via"] == "page" and r["source"]["url"].endswith("/foto.jpg?x=1&y=2")
        again = ops.add_reference_from_url(ws, "default", sitio.base + "/foto.jpg", license="CC0", author="Pintor", fetch=lambda u, max_bytes: fetch_image(u, max_bytes=max_bytes, allow_private=True))
        assert not again["new"] and again["item"]["label"] == "imagen 1", "el mismo contenido conserva su número"
        nueva = ops.add_reference_from_url(ws, "default", sitio.base + "/sin-tipo", license="CC0", author="Otra persona", fetch=lambda u, max_bytes: fetch_image(u, max_bytes=max_bytes, allow_private=True))
        assert nueva["new"] and nueva["item"]["label"] == "imagen 2"
        it2 = ws.dataset("default").get(2)
        assert (it2.license, it2.author, it2.origin) == ("CC0", "Otra persona", "web")
    finally:
        ws.close()


def test_ops_traduce_los_errores_de_red_a_errores_de_usuario_y_no_guarda_nada(sitio):
    ws = _ws()
    try:
        fetch = lambda u, max_bytes: fetch_image(u, max_bytes=max_bytes, allow_private=True)
        for ruta, frase in (("/404", "No encontré"), ("/pdf", "no es una imagen"), ("/imagen-falsa", "no se pudo leer la imagen")):
            with pytest.raises(WorkspaceError) as e:
                ops.add_reference_from_url(ws, "default", sitio.base + ruta, fetch=fetch)
            assert frase in str(e.value), (ruta, str(e.value))
        with pytest.raises(WorkspaceError):
            ops.add_reference_from_url(ws, "default", "http://127.0.0.1:1/x.png")             # el camino normal: sin allow_private
        assert ws.dataset("default").items() == [], "un enlace que falla no deja medio guardada una imagen"
    finally:
        ws.close()


def test_los_ejemplos_son_cuatro_imagenes_reales_cc0_con_su_fuente_y_conservan_sus_numeros():
    ws = _ws()
    try:
        info = ops.examples_info()
        assert [i["kind"] for i in info["items"]] == ["óleo", "óleo", "óleo", "pixel art"] and all(i["license"] == "CC0" and i["url"].startswith("https://") for i in info["items"])
        r = ops.add_examples(ws, "default")
        assert (r["added"], r["already"]) == (4, 0) and [o["item"]["label"] for o in r["items"]] == ["imagen 1", "imagen 2", "imagen 3", "imagen 4"]
        it = ws.dataset("default").get(4)
        assert (it.origin, it.license, it.author) == ("ejemplo", "CC0", "Kenney") and it.url == "https://kenney.nl/assets/tiny-dungeon"
        for n in (1, 2, 3, 4):                                                                          # son imágenes de verdad, con tamaño y variación
            with Image.open(ws.dataset("default").path(n)) as im:
                assert min(im.size) >= 300 and len({tuple(c) for c in np.asarray(im.convert("RGB").resize((32, 32))).reshape(-1, 3)}) > 40
        again = ops.add_examples(ws, "default")
        assert (again["added"], again["already"]) == (0, 4), "agregarlas dos veces no duplica ni renumera"
    finally:
        ws.close()


def test_los_ejemplos_viajan_en_el_paquete():
    assert '"data/examples/*"' in (Path(__file__).resolve().parents[1] / "pyproject.toml").read_text(encoding="utf-8")       # sin tomllib: tiene que andar también en Python 3.10
    assert {p.name for p in ops.EXAMPLES_DIR.iterdir()} >= {"examples.json", *[i["file"] for i in ops.examples_info()["items"]]}


# ───────────────────────────────────────────────────────────── API HTTP, línea de comandos y MCP
def _servidor(link_fetcher=None):
    from test_server import Client, Running
    r = Running(link_fetcher=link_fetcher)
    return r, Client(r.port)


def test_la_api_agrega_por_enlace_y_los_errores_vuelven_como_json_claro(sitio):
    srv, c = _servidor(lambda u, max_bytes: fetch_image(u, max_bytes=max_bytes, allow_private=True))
    try:
        st, _, r = c.post("/api/datasets/default/items/url", {"url": sitio.base + "/foto.jpg", "license": "CC0", "author": "Ana"})
        assert st == 201 and r["new"] and r["item"]["label"] == "imagen 1" and r["source"]["via"] == "direct", r
        st, _, r = c.post("/api/datasets/default/items/url", {"url": sitio.base + "/pagina"})
        assert st == 200 and not r["new"] and r["item"]["label"] == "imagen 1" and r["source"]["via"] == "page", "la misma imagen por otro camino conserva su número"
        st, _, r = c.post("/api/datasets/default/items/url", {"url": sitio.base + "/sin-tipo"})
        assert st == 201 and r["item"]["label"] == "imagen 2"
        st, _, items = c.get("/api/datasets/default/items")
        assert [(i["origin"], i["license"]) for i in items["items"]] == [("web", "CC0"), ("web", "sin verificar")] and items["items"][0]["author"] == "Ana"
        for body, frase in (({"url": sitio.base + "/404"}, "No encontré"), ({"url": sitio.base + "/pdf"}, "no es una imagen"), ({"url": "ftp://x.org/a.png"}, "http o https"),
                            ({"url": 5}, "pasá el enlace"), ({}, "pasá el enlace"), ({"url": sitio.base + "/foto.jpg", "tags": "x"}, "pasá el enlace")):
            st, _, r = c.post("/api/datasets/default/items/url", body)
            assert st == 400 and frase in r["error"], (body, st, r)
        assert c.post("/api/datasets/default/items/url", {"url": sitio.base + "/foto.jpg"}, csrf=False)[0] == 403, "sin X-Kernel no se acepta (CSRF)"
        st, _, r = c.post("/api/datasets/../items/url", {"url": sitio.base + "/foto.jpg"})
        assert st in (400, 404)
    finally:
        srv.stop()


def test_la_api_normal_no_baja_nada_de_la_red_interna_y_no_toca_el_servidor(sitio):
    srv, c = _servidor()                                                       # sin inyección: el cliente seguro de verdad
    try:
        for url in (sitio.base + "/foto.jpg", "http://localhost:1/x.png", "http://169.254.169.254/latest/meta-data/", "http://[::1]:1/x.png"):
            st, _, r = c.post("/api/datasets/default/items/url", {"url": url})
            assert st == 400 and "red" in r["error"] and "Por seguridad" in r["error"], (url, st, r)
        assert sitio.visitas == [] and c.get("/api/datasets/default/items")[2]["items"] == []
    finally:
        srv.stop()


def test_la_api_ofrece_y_agrega_los_ejemplos():
    srv, c = _servidor()
    try:
        st, _, info = c.get("/api/examples")
        assert st == 200 and len(info["items"]) == 4
        st, _, r = c.post("/api/datasets/default/examples")
        assert st == 201 and r["added"] == 4 and r["already"] == 0 and r["items"][3]["kind"] == "pixel art"
        st, _, r = c.post("/api/datasets/default/examples")
        assert st == 201 and r["added"] == 0 and r["already"] == 4
        assert c.post("/api/datasets/default/examples", csrf=False)[0] == 403
        assert [i["label"] for i in c.get("/api/datasets/default/items")[2]["items"]] == ["imagen 1", "imagen 2", "imagen 3", "imagen 4"]
        st, hd, png = c.get("/api/datasets/default/items/4/image?side=128", raw=True)
        assert st == 200 and hd["content-type"] == "image/png" and png[:8] == b"\x89PNG\r\n\x1a\n"
    finally:
        srv.stop()


def test_compartir_get_se_reduce_a_enlaces_y_el_post_sin_service_worker_solo_explica():
    from urllib.parse import parse_qs
    srv, c = _servidor()
    try:
        st, hd, _ = c.get("/share?url=https%3A%2F%2Fx.org%2Fa.png&text=mira%20esto%20https%3A%2F%2Fy.org%2Fb.jpg%20javascript%3Aalert(1)&title=hola")
        q = parse_qs(urlsplit(hd["location"]).query)
        assert st == 303 and urlsplit(hd["location"]).fragment == "/produce" and q["share_links"][0].split() == ["https://x.org/a.png", "https://y.org/b.jpg"], hd
        st, hd, _ = c.get("/share?text=javascript:alert(1)&title=nada")
        assert st == 303 and hd["location"] == "/#/produce", "sin enlaces http(s) no se pasa nada a la app"
        st, hd, body = c.req("POST", "/share", body=b"--x\r\n", csrf=False, headers={"Content-Type": "multipart/form-data; boundary=x"})
        assert st == 200 and "text/html" in hd["content-type"] and b"instalado como app" in body, "sin service worker se explica qué hacer"
        assert c.post("/api/datasets", {"name": "zz"}, csrf=False)[0] == 403, "el resto de los POST siguen exigiendo X-Kernel (control)"
        assert c.get("/api/datasets/default/items")[2]["items"] == [], "el POST /share no guardó nada"
    finally:
        srv.stop()


def test_el_manifiesto_declara_compartir_y_el_service_worker_lo_atiende():
    ui = Path(__file__).resolve().parents[1] / "kernel_ai" / "ui"
    mf = json.loads((ui / "manifest.webmanifest").read_text(encoding="utf-8"))
    st = mf["share_target"]
    assert st["action"] == "/share" and st["method"] == "POST" and st["enctype"] == "multipart/form-data"
    assert st["params"]["files"] == [{"name": "image", "accept": ["image/*"]}] and {"title", "text", "url"} <= set(st["params"])
    sw = (ui / "sw.js").read_text(encoding="utf-8")
    assert 'pathname === "/share"' in sw and 'form.getAll("image")' in sw and "share_files" in sw
