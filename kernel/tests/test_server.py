"""Servidor local de Kernel: API, seguridad (host, CSRF, clave en red local), referencias numeradas, estilos, proyectos, trabajos y eventos en vivo.
Se prueba con un servidor REAL (uvicorn en un hilo) y clientes http reales: nada de dobles que oculten fallas de red o de cabeceras."""
import http.client
import io
import json
import os
import re
import threading
import time
from urllib.parse import quote

import numpy as np
import pytest
import uvicorn
from PIL import Image

from conftest import make_scene, make_sprite, upscale
from kernel_ai.server import ops
from kernel_ai.server.app import create_app
from kernel_ai.server.jobs import Jobs
from kernel_ai.server.workspace import Workspace, WorkspaceError


def png(arr) -> bytes:
    b = io.BytesIO()
    Image.fromarray((np.clip(arr, 0, 1) * 255 + 0.5).astype(np.uint8)).save(b, "PNG")
    return b.getvalue()


class Client:
    def __init__(self, port, token=None):
        self.port, self.token = port, token

    # El tiempo de espera por pedido solo existe para detectar un servidor COLGADO, no para medir velocidad: hay pedidos que miran la imagen de verdad (p. ej. la corrección
    # «esto sí es del personaje» corre `seeing.see` completo: ≈ 52 s con Python 3.10 y NumPy 1.23 en una PC de desarrollo) y en el corredor de CI más lento que se midió
    # (la suite de Python 3.10 tardó 73 min en vez de 28) ese pedido pasó los 120 s de antes y la prueba cayó con «TimeoutError: timed out» sin que nada estuviera mal.
    def req(self, method, path, *, json_body=None, body=None, headers=None, csrf=True, host=None, timeout=600, raw=False):
        h = dict(headers or {})
        if csrf and method not in ("GET", "HEAD"):
            h.setdefault("X-Kernel", "1")
        if self.token:
            h.setdefault("Authorization", f"Bearer {self.token}")
        if host:
            h["Host"] = host
        data = body
        if json_body is not None:
            data = json.dumps(json_body).encode()
            h["Content-Type"] = "application/json"
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=timeout)
        try:
            c.request(method, path, body=data, headers=h)   # si va "Host" en las cabeceras, http.client no agrega el suyo
            r = c.getresponse()
            content = r.read()
            ctype = r.getheader("Content-Type", "")
            parsed = content if raw or "json" not in ctype else json.loads(content.decode("utf-8"))
            return r.status, dict((k.lower(), v) for k, v in r.getheaders()), parsed
        finally:
            c.close()

    def get(self, path, **kw):
        return self.req("GET", path, **kw)

    def post(self, path, json_body=None, **kw):
        return self.req("POST", path, json_body=json_body if json_body is not None else {}, **kw)

    def wait_job(self, jid, timeout=240):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            st, _, job = self.get(f"/api/jobs/{jid}")
            assert st == 200, job
            if job["status"] in ("done", "failed", "cancelled", "interrupted"):
                return job
            time.sleep(0.2)
        raise TimeoutError(jid)


def _slow(ctx, p):
    """Trabajo de prueba: espera `seconds` revisando la cancelación, como lo hacen los trabajos reales."""
    end = time.monotonic() + float(p.get("seconds", 30))
    while time.monotonic() < end:
        ctx.check()
        ctx.progress(0.5, "esperando…")
        time.sleep(0.02)
    return {"slept": True}


class Running:
    def __init__(self, lan=False, link_fetcher=None):
        self.ws = Workspace()
        self.jobs = Jobs(self.ws, {**ops.RUNNERS, "_slow": _slow})
        self.app = create_app(self.ws, self.jobs, lan=lan, link_fetcher=link_fetcher)
        self.server = uvicorn.Server(uvicorn.Config(self.app, host="127.0.0.1", port=0, log_level="error", lifespan="on"))
        self.thread = threading.Thread(target=self.server.run, daemon=True)
        self.thread.start()
        end = time.monotonic() + 20
        while not self.server.started and time.monotonic() < end:
            time.sleep(0.02)
        assert self.server.started, "el servidor no arrancó"
        self.port = self.server.servers[0].sockets[0].getsockname()[1]

    def stop(self):
        self.server.should_exit = True
        self.thread.join(15)
        self.jobs.close()
        self.ws.close()


@pytest.fixture
def srv():
    r = Running()
    yield r
    r.stop()


@pytest.fixture
def api(srv):
    return Client(srv.port)


def upload(api, arr, ds="default", name="ref.png", **hdr):
    return api.req("POST", f"/api/datasets/{ds}/items", body=png(arr), headers={"X-Filename": name, **hdr})


# ───────────────────────────────────────────────────────────── estado y seguridad
def test_estado_diagnostico_y_ajustes(api):
    st, _, d = api.get("/api/status")
    assert st == 200 and d["app"] == "kernel" and d["capabilities"]["pintar"] is True and d["lan_active"] is False
    st, _, doc = api.get("/api/doctor")
    assert st == 200 and doc["modules"]["numpy"] is True and "workspace" in doc and doc["workspace"]["disk_free_gb"] > 0
    st, _, s = api.get("/api/settings")
    assert s["lang"] == "es" and s["lan"] is False
    st, _, s = api.req("PUT", "/api/settings", json_body={"lang": "en", "theme": "dark"})
    assert st == 200 and s["lang"] == "en" and api.get("/api/settings")[2]["theme"] == "dark"
    for malo in ({"lang": "fr"}, {"port": 80}, {"nada": 1}, {"lan": "si"}, {"max_upload_mb": 0}):
        st, _, e = api.req("PUT", "/api/settings", json_body=malo)
        assert st == 400 and "error" in e, malo


def test_rechaza_hosts_ajenos_y_pedidos_sin_cabecera_o_de_otro_origen(srv, api):
    st, _, e = api.get("/api/status", host="evil.example.com")
    assert st == 403 and "Host" in e["error"]
    st, _, _ = api.get("/api/status", host="localhost")
    assert st == 200
    st, _, e = api.req("PUT", "/api/settings", json_body={"lang": "en"}, csrf=False)
    assert st == 403 and "X-Kernel" in e["error"]
    st, _, e = api.req("PUT", "/api/settings", json_body={"lang": "en"}, headers={"Origin": "https://evil.example.com"})
    assert st == 403 and "Origen" in e["error"]
    st, _, _ = api.req("PUT", "/api/settings", json_body={"lang": "en"}, headers={"Origin": f"http://127.0.0.1:{srv.port}"})
    assert st == 200
    st, _, e = api.req("OPTIONS", "/api/status", csrf=False)
    assert st == 405, "nunca se conceden permisos CORS"
    st, h, _ = api.get("/api/status")
    assert h["x-content-type-options"] == "nosniff" and h["cache-control"] == "no-store" and h["x-frame-options"] == "DENY" and h["referrer-policy"] == "no-referrer"
    csp = [d.strip() for d in h["content-security-policy"].split(";")]
    for d in ("default-src 'self'", "script-src 'self'", "style-src 'self'", "connect-src 'self'", "object-src 'none'", "base-uri 'none'", "form-action 'self'", "frame-ancestors 'none'"):
        assert d in csp, f"falta la directiva {d}"
    assert not any("unsafe-eval" in d or "'unsafe-inline'" in d for d in csp), "ni scripts ni estilos van en línea, y nunca hay eval"


def test_json_enorme_o_roto_se_rechaza_con_mensaje(api):
    st, _, e = api.req("PUT", "/api/settings", body=b"{no es json", headers={"Content-Type": "application/json"})
    assert st == 400 and "JSON" in e["error"]
    st, _, e = api.req("PUT", "/api/settings", body=b'{"lang": "' + b"x" * (2 * 1024 * 1024) + b'"}', headers={"Content-Type": "application/json"})
    assert st == 400 and "grande" in e["error"]


def test_modo_red_local_exige_la_clave(kernel_home):
    r = Running(lan=True)
    try:
        c = Client(r.port)
        st, _, e = c.get("/api/status")
        assert st == 401
        tok = r.ws.token()
        assert len(tok) >= 20
        if os.name != "nt":                      # los permisos POSIX no existen en Windows (ahí la carpeta del usuario es privada por sus ACL)
            assert oct(((r.ws.home / "token").stat().st_mode) & 0o777) == "0o600"
        assert Client(r.port, token="clave-incorrecta").get("/api/status")[0] == 401
        assert Client(r.port, token="ñandú").get("/api/status")[0] == 401, "una clave con caracteres raros es 401, no un error del servidor"
        assert c.get("/api/status", headers={"Cookie": "kernel_token=ñandú"})[0] == 401
        assert c.get("/api/status?token=" + quote("ñandú"))[0] == 401
        assert Client(r.port, token=tok).get("/api/status")[0] == 200
        st, h, _ = c.get(f"/?token={tok}")
        assert st == 303 and "kernel_token=" in h["set-cookie"] and "httponly" in h["set-cookie"].lower() and "samesite=strict" in h["set-cookie"].lower()
        cookie = h["set-cookie"].split(";")[0]
        st, _, _ = c.get("/api/status", headers={"Cookie": cookie})
        assert st == 200
        # sin la clave tampoco se acepta un POST con la cabecera correcta
        assert c.req("PUT", "/api/settings", json_body={"lang": "en"})[0] == 401
    finally:
        r.stop()


# ───────────────────────────────────────────────────────────── referencias numeradas
def test_referencias_se_numeran_por_orden_de_llegada_sin_duplicar(api):
    a, b = make_scene(96, 0), upscale(make_sprite(3), 3)
    st, _, r1 = upload(api, a, name="primera.png", **{"X-License": "CC0"})
    assert st == 201 and r1["new"] and r1["item"]["seq"] == 1 and r1["item"]["label"] == "imagen 1" and r1["item"]["license"] == "CC0"
    st, _, r2 = upload(api, b, name="segunda.png")
    assert st == 201 and r2["item"]["seq"] == 2
    st, _, again = upload(api, a, name="otra-vez.png")
    assert st == 200 and again["new"] is False and again["item"]["seq"] == 1, "el mismo contenido conserva su número"
    st, _, lst = api.get("/api/datasets/default/items")
    assert [i["seq"] for i in lst["items"]] == [1, 2]
    st, _, d = api.get("/api/datasets")
    assert {"name": "default", "count": 2} in d["datasets"]
    st, _, res = api.get("/api/datasets/default/resolve?text=como%20la%20imagen%202")
    assert res["seq"] == 2
    st, _, res = api.get("/api/datasets/default/resolve?text=la%20primera")
    assert res["seq"] == 1


def test_miniatura_edicion_y_borrado_de_referencias(api, srv):
    upload(api, make_scene(96, 1))
    st, h, thumb = api.get("/api/datasets/default/items/1/image?side=64", raw=True)
    assert st == 200 and h["content-type"] == "image/png"
    assert max(Image.open(io.BytesIO(thumb)).size) <= 64
    st, _, it = api.req("PATCH", "/api/datasets/default/items/1", json_body={"tags": ["estilo", "personaje"], "license": "CC0", "note": "mi nota"})
    assert st == 200 and it["tags"] == ["estilo", "personaje"] and it["note"] == "mi nota"
    _, _, listing = api.get("/api/datasets/default/items")
    assert all("path" not in i for i in listing["items"] + [it]), "la API no cuenta dónde se guarda cada archivo"
    assert api.req("PATCH", "/api/datasets/default/items/1", json_body={"tags": ["x"] * 20})[0] == 400
    assert api.req("PATCH", "/api/datasets/default/items/99", json_body={"note": "x"})[0] in (400, 404)
    assert api.req("DELETE", "/api/datasets/default/items/1")[0] == 200
    assert api.req("DELETE", "/api/datasets/default/items/1")[0] == 404
    assert api.get("/api/datasets/default/items/1/image")[0] in (400, 404)
    saved = list((srv.ws.home / "backups" / "imagenes-quitadas").glob("default-000001-*.png"))
    assert len(saved) == 1 and Image.open(saved[0]).size == (96, 96), "quitar una referencia no la pierde: queda una copia en backups/imagenes-quitadas"
    st, _, again = upload(api, make_scene(96, 1))
    assert again["item"]["seq"] == 2, "el número de una referencia quitada no se reutiliza"


def test_archivos_que_no_son_imagen_vacios_o_enormes_se_rechazan(api, srv):
    st, _, e = api.req("POST", "/api/datasets/default/items", body=b"esto no es una imagen", headers={"X-Filename": "x.png"})
    assert st == 400 and "imagen" in e["error"].lower()
    st, _, e = api.req("POST", "/api/datasets/default/items", body=b"")
    assert st == 400
    api.req("PUT", "/api/settings", json_body={"max_upload_mb": 1})
    st, _, e = api.req("POST", "/api/datasets/default/items", body=b"\0" * (1024 * 1024 + 10))
    assert st == 413 and "1 MB" in e["error"]
    assert api.get("/api/datasets/default/items")[2]["items"] == [], "nada de lo rechazado quedó guardado"
    for malo in ("../etc", "a b", "x" * 41, ".."):
        assert api.req("POST", "/api/datasets", json_body={"name": malo})[0] == 400, malo
    assert api.req("POST", "/api/datasets", json_body={"name": "mis-refs_1"})[0] == 201


# ───────────────────────────────────────────────────────────── estilos
@pytest.fixture
def estilo(api):
    """Un estilo aprendido de dos referencias por la cola de trabajos (el camino real)."""
    upload(api, make_scene(112, 0), name="a.png", **{"X-License": "CC0"})
    upload(api, make_scene(112, 5)[:, ::-1].copy(), name="b.png", **{"X-License": "CC0"})
    st, _, job = api.post("/api/jobs", {"kind": "fit", "params": {"dataset": "default", "seqs": [1, 2], "name": "Mi estilo"}, "title": "Aprender estilo"})
    assert st == 202
    done = api.wait_job(job["id"])
    assert done["status"] == "done", done
    return done["result"]["capsule"]


def test_aprender_un_estilo_de_las_referencias(api, estilo):
    assert estilo["name"] == "Mi estilo" and estilo["mode"] in ("painterly", "smooth", "flat", "cel", "line", "pixel") and len(estilo["palette"]) >= 3 and estilo["n_sources"] == 2
    st, _, lst = api.get("/api/capsules")
    assert [c["id"] for c in lst["capsules"]] == [estilo["id"]]
    st, _, det = api.get(f"/api/capsules/{estilo['id']}")
    assert st == 200 and det["limits"] and det["sources"][0]["license"] == "cc0"
    st, _, job = api.get("/api/jobs?limit=5")
    assert job["jobs"][0]["status"] == "done" and job["jobs"][0]["seconds"] >= 0


def test_exportar_importar_y_mezclar_estilos(api, estilo, srv):
    st, h, txt = api.get(f"/api/capsules/{estilo['id']}/export", raw=True)
    assert st == 200 and "attachment" in h["content-disposition"] and txt.startswith(b"-----BEGIN KERNEL STYLE")
    # el bloque de texto se importa en OTRO espacio de trabajo y da el mismo estilo (mismo id = mismo contenido)
    st, _, j = api.get(f"/api/capsules/{estilo['id']}/export?format=json")
    ws2 = Workspace(home=srv.ws.home.parent / "otro_home")
    try:
        got = ops.capsule_import_text(ws2, j["text"])
        assert got["id"] == estilo["id"] and got["palette"] == estilo["palette"]
    finally:
        ws2.close()
        import os
        os.environ["KERNEL_HOME"] = str(srv.ws.home)
    # importar basura no rompe nada
    for malo in ("hola", "{}", '{"schema": "otra/9"}', "KERNEL-STYLE\n" + "A" * 50):
        st, _, e = api.post("/api/capsules/import", {"text": malo})
        assert st == 400 and "estilo" in e["error"].lower() or "pegá" in e["error"], (malo, e)
    # mezcla
    st, _, c2 = api.post("/api/capsules/import", {"text": j["text"].replace('"name": "Mi estilo"', '"name": "Otro"')})
    assert st == 201
    st, _, mez = api.post("/api/capsules/blend", {"parts": [{"id": estilo["id"], "weight": 2}, {"id": c2["id"], "weight": 1}], "name": "Mezcla"})
    assert st == 201 and mez["name"] == "Mezcla"
    assert api.post("/api/capsules/blend", {"parts": [{"id": estilo["id"]}]})[0] == 400
    assert api.post("/api/capsules/blend", {"parts": [{"id": "../x", "weight": 1}, {"id": estilo["id"]}]})[0] == 400
    # borrar: sale de la lista pero queda una copia en backups/
    assert api.req("DELETE", f"/api/capsules/{mez['id']}")[0] == 200
    assert mez["id"] not in [c["id"] for c in api.get("/api/capsules")[2]["capsules"]]
    assert list((srv.ws.home / "backups" / "capsulas-borradas").glob(f"{mez['id']}-*.json"))


# ───────────────────────────────────────────────────────────── proyectos y pintura
def test_las_salidas_se_piden_solo_por_nombre_simple(srv, api, estilo):
    """La ruta HTTP no deja pasar «/» en el nombre, pero Workspace.output_file no puede depender de eso: se prueba directo."""
    p = srv.ws.project_create("Salidas", capsule=estilo["id"])
    (srv.ws.output_dir(p["id"]) / "bien.png").write_bytes(b"x")
    (srv.ws.output_dir(p["id"]).parent / "secreto.txt").write_text("no salir")
    assert srv.ws.output_file(p["id"], "bien.png").name == "bien.png"
    for malo in ("../secreto.txt", "../project.json", "/etc/passwd", "a/b.png", ".oculto", "", "..", "x\0y.png", None, 5):
        with pytest.raises(WorkspaceError):
            srv.ws.output_file(p["id"], malo)
    assert api.get(f"/api/projects/{p['id']}/outputs/bien.png", raw=True)[0] == 200


def test_proyectos_validan_sus_campos_y_no_dejan_salir_de_su_carpeta(api, estilo):
    st, _, p = api.post("/api/projects", {"name": "Mi juego", "capsule": estilo["id"], "brief": "un caballero con capa roja"})
    assert st == 201 and p["id"].startswith("p_") and p["capsule"] == estilo["id"]
    for malo in ({"name": ""}, {"name": "x" * 61}, {"name": "ok", "capsule": "../../x"}, {"name": "ok", "nada": 1}, {"name": "ok", "blend": [{"id": "a"}] * 9}, {"name": "ok", "platform": "steam"}):
        assert api.post("/api/projects", malo)[0] == 400, malo
    st, _, up = api.req("PUT", f"/api/projects/{p['id']}", json_body={"brief": "otro texto", "platform": {"platform": "roblox"}})
    assert st == 200 and up["brief"] == "otro texto" and up["platform"]["platform"] == "roblox"
    for nombre in ("../project.json", "..%2Fproject.json", ".oculto", "no-existe.png"):
        assert api.get(f"/api/projects/{p['id']}/outputs/{nombre}")[0] in (400, 404), nombre
    assert api.get("/api/projects/p_inexistente")[0] == 400
    assert api.req("DELETE", f"/api/projects/{p['id']}")[0] == 200
    assert api.get("/api/projects")[2]["projects"] == []


def test_pintar_un_pedido_con_el_estilo_aprendido(api, estilo):
    st, _, p = api.post("/api/projects", {"name": "Pintura", "capsule": estilo["id"]})
    st, _, req = api.post("/api/parse", {"text": "un caballero con capa roja y un zorro en un bosque de noche"})
    assert st == 200 and len(req["assets"]) == 2 and req["env"] and req["env"]["time"] == "night"
    st, _, job = api.post("/api/jobs", {"kind": "paint", "params": {"project": p["id"], "text": "un caballero con capa roja", "size": 160, "seed": 3}})
    done = api.wait_job(job["id"])
    assert done["status"] == "done", done
    res = done["result"]
    st, h, data = api.get(f"/api/projects/{p['id']}/outputs/{res['file']}", raw=True)
    assert st == 200 and h["content-type"] == "image/png"
    im = Image.open(io.BytesIO(data))
    assert im.size == (160, 160)
    arr = np.asarray(im.convert("RGB"), np.float32) / 255
    assert arr.std() > 0.05, "la imagen no puede ser un lienzo liso"
    assert res["style"]["id"] == estilo["id"] and res["request"]["assets"][0]["kind"] == "humanoid"
    # lo pintado queda listado en el proyecto
    assert res["file"] in [o["name"] for o in api.get(f"/api/projects/{p['id']}")[2]["outputs"]]


def test_pintar_sin_estilo_o_con_referencias_inexistentes_falla_con_mensaje(api, estilo):
    st, _, job = api.post("/api/jobs", {"kind": "paint", "params": {"text": "un caballero"}})
    done = api.wait_job(job["id"])
    assert done["status"] == "failed" and "estilo" in done["error"].lower()
    st, _, job = api.post("/api/jobs", {"kind": "paint", "params": {"text": "un caballero con el estilo de la imagen 9", "capsule": estilo["id"]}})
    done = api.wait_job(job["id"])
    assert done["status"] == "failed" and "9" in done["error"]
    for kind, params in (("inexistente", {}), ("paint", {"text": "x" * 4000}), ("fit", {"seqs": [1], "dataset": "../x"}), ("paint", {"text": "hola", "size": 99999})):
        st, _, j = api.post("/api/jobs", {"kind": kind, "params": params})
        if st == 202:
            assert api.wait_job(j["id"])["status"] == "failed", (kind, params)
        else:
            assert st == 400 and "error" in j


def test_el_estilo_aprendido_de_pixel_art_pinta_pixel_art(api):
    upload(api, upscale(make_sprite(2), 6), name="sprite.png", **{"X-License": "CC0"})
    st, _, job = api.post("/api/jobs", {"kind": "fit", "params": {"seqs": [1], "name": "Pixel", "mode": "pixel"}})
    done = api.wait_job(job["id"])
    assert done["status"] == "done" and done["result"]["capsule"]["mode"] == "pixel"
    cid = done["result"]["capsule"]["id"]
    st, _, job = api.post("/api/jobs", {"kind": "paint", "params": {"capsule": cid, "text": "un caballero con capa roja", "size": 192}})
    res = api.wait_job(job["id"])
    assert res["status"] == "done", res
    f = res["result"]["file"]
    assert res["result"]["report"]["mode"] == "pixel" and res["result"]["report"]["colors"] <= 40
    # sin proyecto, la salida queda en la caché del espacio de trabajo
    assert f.startswith("pintura-")


def test_cancelar_un_trabajo_en_espera_y_en_marcha(api):
    st, _, a = api.post("/api/jobs", {"kind": "_slow", "params": {"seconds": 60}})
    st, _, b = api.post("/api/jobs", {"kind": "_slow", "params": {"seconds": 60}})
    end = time.monotonic() + 10
    while api.get(f"/api/jobs/{a['id']}")[2]["status"] != "running":
        assert time.monotonic() < end, "el trabajo A no llegó a correr"
        time.sleep(0.02)
    assert api.get(f"/api/jobs/{b['id']}")[2]["status"] == "queued", "hay un solo trabajador: B espera"
    st, _, cb = api.post(f"/api/jobs/{b['id']}/cancel")
    assert st == 200 and cb["status"] == "cancelled", "lo que espera se cancela al instante"
    t0 = time.monotonic()
    st, _, ca = api.post(f"/api/jobs/{a['id']}/cancel")
    final = api.wait_job(a["id"], 10)
    assert final["status"] == "cancelled" and time.monotonic() - t0 < 5, "lo que corre se detiene en el siguiente punto de control"
    # controles: un trabajo que nadie cancela termina bien, y cancelar uno terminado no lo cambia
    st, _, c = api.post("/api/jobs", {"kind": "_slow", "params": {"seconds": 0.2}})
    assert api.wait_job(c["id"], 20)["status"] == "done"
    assert api.post(f"/api/jobs/{c['id']}/cancel")[2]["status"] == "done"
    assert api.post("/api/jobs/j_nada/cancel")[0] == 400


def test_repintar_con_un_estilo_pixel_da_pixel_art_y_con_uno_pictorico_da_trazos(api, estilo):
    """Repintar respeta la técnica del estilo: pixel art se arma en rejilla con pocos colores, no con trazos suaves (control: el estilo con trazos tiene muchos colores)."""
    from kernel_ai.artistic import capsule as C
    pix = C.fit([upscale(make_sprite(), 6)], "Sprites", mode="pixel")
    st, _, imp = api.post("/api/capsules/import", {"text": pix.to_text()})
    assert st == 201 and imp["mode"] == "pixel"
    st, _, p = api.post("/api/projects", {"name": "Pixel"})

    def side(style, **extra):
        st, _, job = api.post("/api/jobs", {"kind": "repaint", "params": {"project": p["id"], "seq": 1, "size": 128, "seconds": 10, "capsule": style, **extra}})
        done = api.wait_job(job["id"])
        assert done["status"] == "done", done
        _, _, data = api.get(f"/api/projects/{p['id']}/outputs/{done['result']['file']}", raw=True)
        im = Image.open(io.BytesIO(data)).convert("RGB")
        w = (im.size[0] - 8) // 2
        right = np.asarray(im.crop((w + 8, 0, im.size[0], im.size[1])))
        return done["result"], len({tuple(c) for c in right.reshape(-1, 3)})

    res_px, colors_px = side(imp["id"], grid=32)
    assert res_px["style"]["mode"] == "pixel" and res_px["strokes"] is None and res_px["grid"][0] <= 32 and max(res_px["grid"]) == 32
    assert colors_px == res_px["colors"] <= 24, "la imagen repintada tiene exactamente los colores que declara la rejilla"
    assert 0 <= res_px["metrics"]["ssim"] <= 1
    res_br, colors_br = side(estilo["id"])
    assert res_br["strokes"] > 50 and "grid" not in res_br
    assert colors_br > 3 * colors_px, f"el control de trazos tiene que tener muchos más colores ({colors_br} vs {colors_px})"
    st, _, job = api.post("/api/jobs", {"kind": "repaint", "params": {"seq": 1, "capsule": imp["id"], "grid": 9999}})
    bad = api.wait_job(job["id"])
    assert bad["status"] == "failed" and "grid" in bad["error"], bad


def test_repintar_una_referencia_da_lado_a_lado_y_metricas(api, estilo):
    st, _, p = api.post("/api/projects", {"name": "T2", "capsule": estilo["id"]})
    st, _, job = api.post("/api/jobs", {"kind": "repaint", "params": {"project": p["id"], "seq": 1, "size": 128, "seconds": 60}})
    done = api.wait_job(job["id"])
    assert done["status"] == "done", done
    m = done["result"]["metrics"]
    assert set(("psnr_db", "ssim", "delta_e", "edge_f1")) <= set(m) and 0 <= m["ssim"] <= 1 and done["result"]["strokes"] > 50
    st, _, data = api.get(f"/api/projects/{p['id']}/outputs/{done['result']['file']}", raw=True)
    assert Image.open(io.BytesIO(data)).size == (2 * 112 + 8, 112), "original | repintada, cada una al tamaño de la referencia (no se agranda)"


# ───────────────────────────────────────────────────────────── eventos en vivo y reinicios
def test_eventos_en_vivo_cuentan_el_avance_de_un_trabajo(srv, api, estilo):
    c = http.client.HTTPConnection("127.0.0.1", srv.port, timeout=60)
    c.request("GET", "/api/events", headers={"Accept": "text/event-stream"})
    r = c.getresponse()
    assert r.status == 200 and r.getheader("Content-Type").startswith("text/event-stream")
    st, _, job = api.post("/api/jobs", {"kind": "decompose", "params": {"seq": 1}})
    seen, buf = [], b""
    end = time.monotonic() + 90
    while time.monotonic() < end:
        line = r.readline()
        buf += line
        if line.startswith(b"data:"):
            ev = json.loads(line[5:].decode())
            if ev["id"] == job["id"]:
                seen.append(ev["status"])
                if ev["status"] in ("done", "failed"):
                    break
    c.close()
    assert seen and seen[-1] == "done", (seen, buf[-300:])
    assert "queued" in seen or "running" in seen


def test_un_trabajo_que_corria_al_cerrarse_figura_como_interrumpido(kernel_home):
    ws = Workspace()
    j1 = Jobs(ws, ops.RUNNERS)
    j1._db.execute("INSERT INTO jobs(id,kind,title,params,status,created,started) VALUES('j_viejo','paint','x','{}','running',?,?)", (time.time(), time.time()))
    j1._db.execute("INSERT INTO jobs(id,kind,title,params,status,created) VALUES('j_espera','paint','x','{}','queued',?)", (time.time(),))
    j1._db.commit()
    j1.close()
    j2 = Jobs(ws, ops.RUNNERS)
    try:
        assert j2.get("j_viejo")["status"] == "interrupted" and "cerró" in j2.get("j_viejo")["message"]
        assert j2.get("j_espera")["status"] == "queued", "lo que esperaba sigue esperando"
    finally:
        j2.close()
        ws.close()


def _fake_net(extra=None):
    """Red falsa para la investigación (los tests no salen a internet): una búsqueda de Cleveland con 3 obras y sus imágenes."""
    import types
    from kernel_ai.research.http import Polite
    img = png(make_scene(96, 0))
    art = lambda i, lic="CC0": {"id": i, "title": f"Paisaje {i}", "creators": [{"description": "Ana Pintora (1850)"}], "url": f"https://museo.test/obra/{i}", "share_license_status": lic,
                                "creation_date": "1880", "images": {"web": {"url": f"https://img.museo.test/{i}.png", "width": 96, "height": 96}}}
    routes = {"https://openaccess-api.clevelandart.org/api/artworks/": (200, {"Content-Type": "application/json"}, json.dumps({"data": [art(1), art(2), art(3, "Copyrighted")]}).encode()),
              "https://img.museo.test/1.png": (200, {"Content-Type": "image/png"}, img), "https://img.museo.test/2.png": (404, {}, b""),
              "https://img.museo.test/3.png": (200, {"Content-Type": "image/png"}, img), **(extra or {})}
    calls = []

    def transport(url, headers, timeout, max_bytes):
        calls.append((url, dict(headers)))
        for pre in sorted(routes, key=len, reverse=True):
            if url.startswith(pre):
                st, hd, body = routes[pre]
                return st, {k.lower(): v for k, v in hd.items()}, body[:max_bytes], len(body) > max_bytes
        return 404, {}, b"", False
    return Polite(transport=transport, sleep=lambda s: None, min_delay=0.0), calls


def test_investigacion_de_imagenes_analiza_en_memoria_y_no_guarda_pixeles(srv, api, monkeypatch):
    client, calls = _fake_net()
    monkeypatch.setattr(ops, "_polite", lambda: client)
    _, _, job = api.post("/api/jobs", {"kind": "research_images", "params": {"query": "paisaje", "n": 4, "sources": ["cleveland"], "store_in": "investigacion"}})
    done = api.wait_job(job["id"])
    assert done["status"] == "done", done
    res = done["result"]
    ok = [r for r in res["results"] if "error" not in r]
    bad = [r for r in res["results"] if "error" in r]
    assert [r["title"] for r in ok] == ["Paisaje 1"] and ok[0]["license"] == "CC0" and ok[0]["creator"].startswith("Ana Pintora") and ok[0]["page_url"] == "https://museo.test/obra/1"
    assert len(ok[0]["palette"]) >= 3 and all(re.fullmatch(r"#[0-9a-f]{6}", c) for c in ok[0]["palette"]) and ok[0]["style_guess"] and ok[0]["style_guess_kind"] == "estimated"
    assert [b["title"] for b in bad] == ["Paisaje 2"] and bad[0]["error"], "la imagen que no se pudo bajar se informa como error de esa fila, no tumba la búsqueda"
    assert all(r["title"] != "Paisaje 3" for r in res["results"]), "una obra con licencia que no es de dominio público NI se consulta (control del filtro)"
    assert not any("/3.png" in u for u, _ in calls)
    assert res["pixels_saved"] is False and ok[0]["stored_as"] == "imagen 1"
    # lo guardado son rasgos + procedencia; no hay píxeles
    st, _, items = api.get("/api/datasets/investigacion/items")
    it = items["items"][0]
    assert it["has_pixels"] is False and it["license"] == "CC0" and it["url"] == "https://museo.test/obra/1" and it["author"].startswith("Ana Pintora")
    st, _, _ = api.get("/api/datasets/investigacion/items/1/image")
    assert st in (404, 409, 400), "una referencia solo de rasgos no tiene imagen que servir"
    assert not list((srv.ws.home / "datasets" / "investigacion").glob("*.png")) and not list((srv.ws.home / "cache").rglob("*.png"))
    assert all(h.get("User-Agent", "").startswith("KernelResearch/") and "@" not in h.get("User-Agent", "") for _, h in calls), "User-Agent genérico, sin datos de la persona"


def test_investigacion_con_una_fuente_caida_informa_y_sigue(srv, api, monkeypatch):
    client, _ = _fake_net({"https://api.artic.edu/": (503, {}, b"")})
    monkeypatch.setattr(ops, "_polite", lambda: client)
    _, _, job = api.post("/api/jobs", {"kind": "research_images", "params": {"query": "paisaje", "n": 3, "sources": ["artic", "cleveland"]}})
    done = api.wait_job(job["id"])
    assert done["status"] == "done" and "artic" in done["result"]["errors"] and any(r.get("title") == "Paisaje 1" for r in done["result"]["results"])
    _, _, job = api.post("/api/jobs", {"kind": "research_images", "params": {"query": "x", "sources": ["pinterest"]}})
    bad = api.wait_job(job["id"])
    assert bad["status"] == "failed" and "cleveland" in bad["error"], "una fuente desconocida (Pinterest) se rechaza con un mensaje claro"


def test_parametros_numericos_mal_formados_son_error_del_pedido_no_error_interno(api):
    upload(api, make_scene(64, 0), name="a.png")
    for path in ("/api/datasets/default/items/1/image?side=abc", "/api/jobs?limit=muchos", "/api/datasets/default/items/1/image?side=1e3"):
        st, _, body = api.get(path)
        assert st == 400 and "número entero" in body["error"], (path, st, body)
    st, _, body = api.get("/api/datasets/default/items/1/image?side=99999999", raw=True)
    assert st == 200 and Image.open(io.BytesIO(body)).size[0] <= 64, "el tope de tamaño no agranda la imagen"
    st, _, body = api.get("/api/jobs?limit=-5")
    assert st == 200


def test_cerrar_kernel_desde_la_interfaz_solo_con_pedido_legitimo(srv, api):
    """«Cerrar Kernel»: cierra con orden, pero ningún sitio ajeno ni pedido sin la cabecera puede apagarlo."""
    srv.app.state.server = srv.server
    st, _, d = api.req("POST", "/api/shutdown", csrf=False)
    assert st == 403 and srv.thread.is_alive(), "sin la cabecera X-Kernel no se cierra"
    st, _, d = api.req("POST", "/api/shutdown", headers={"Origin": "https://sitio-ajeno.example"})
    assert st == 403 and srv.thread.is_alive(), "desde otro origen tampoco"
    st, _, d = api.req("GET", "/api/shutdown")
    assert st in (404, 405) and srv.thread.is_alive(), "un GET (un enlace, una imagen) nunca cierra nada"
    st, _, d = api.req("POST", "/api/shutdown")
    assert st == 200 and d["ok"] is True
    srv.thread.join(10)
    assert not srv.thread.is_alive(), "el servidor se cerró de verdad"


def test_cerrar_sin_objeto_servidor_dice_que_no_puede(api):
    st, _, d = api.req("POST", "/api/shutdown")
    assert st == 501 and "no se puede cerrar" in d["error"]


class ws_db:
    """Acceso directo a la base de la cola, solo para limpiar en las pruebas."""
    def __init__(self, jobs):
        self.jobs = jobs

    def __enter__(self):
        self.jobs._lock.acquire()
        self.jobs._db.__enter__()
        return self.jobs._db

    def __exit__(self, *exc):
        try:
            return self.jobs._db.__exit__(*exc)
        finally:
            self.jobs._lock.release()


def test_dos_procesos_comparten_la_cola_sin_pisarse(kernel_home, monkeypatch):
    """La app en segundo plano y el MCP de Claude abren la MISMA base: uno no puede dar por muerto el trabajo del otro mientras late."""
    from kernel_ai.server import jobs as jm
    monkeypatch.setattr(jm, "HEARTBEAT_SEC", 0.1)
    monkeypatch.setattr(jm, "STALE_SEC", 2.5)          # 25 veces el latido: una máquina cargada puede demorar un hilo medio segundo sin que esto sea un falso «se cayó»
    ws = Workspace()
    j1 = Jobs(ws, {"_slow": _slow})
    j1.start()
    j2 = None
    try:
        a = j1.submit("_slow", {"seconds": 30})
        end = time.monotonic() + 10
        while j1.get(a["id"])["status"] != "running":
            assert time.monotonic() < end
            time.sleep(0.02)
        j2 = Jobs(ws, {"_slow": _slow})          # «el otro proceso» arranca y revisa la base
        j2.start()
        time.sleep(5.5)                           # más del doble del plazo: si el trabajo no latiera, j2 ya lo habría dado por muerto
        assert j2.get(a["id"])["status"] == "running" and j1.get(a["id"])["status"] == "running"
        j1._beat_stop.set()                       # control negativo: el proceso 1 «se cae» (deja de latir sin terminar)
        end = time.monotonic() + 30
        while True:
            visto = j2.get(a["id"])                    # estado y aviso de UNA sola lectura: dos lecturas seguidas dejaban un hueco para que el hilo vivo de j1 cambiara el aviso
            if visto["status"] == "interrupted":
                break
            assert time.monotonic() < end, "un trabajo que dejó de latir tiene que quedar interrumpido"
            time.sleep(0.05)
        assert "cerró" in visto["message"], visto["message"]
    finally:
        if a:
            with ws_db(j1) as db:                          # se pide la cancelación por la base: el trabajo (ya «interrumpido» para j2) termina enseguida
                db.execute("UPDATE jobs SET cancel=1 WHERE id=?", (a["id"],))
        for j in (j1, j2):
            if j is not None:
                j.close()
        ws.close()


def test_un_trabajo_dado_por_muerto_no_pisa_el_aviso_con_su_avance(kernel_home, monkeypatch):
    """Si otro proceso ya marcó «interrumpido» un trabajo (dejó de latir) pero su hilo sigue vivo, el avance que ese hilo sigue informando no puede reescribir el aviso
    ni el progreso. Antes los pisaba cada cuarto de segundo y la prueba de dos procesos fallaba de vez en cuando («esperando…» en vez de «se cerró»)."""
    from kernel_ai.server import jobs as jm
    monkeypatch.setattr(jm, "HEARTBEAT_SEC", 1000.0)       # sin hilo de latidos: esta prueba decide cuándo «se cae» el proceso (nada depende de dormir)
    seguir, avanzo, terminar = threading.Event(), threading.Event(), threading.Event()

    def _retenido(ctx, p):
        seguir.wait(15)
        ctx._last_push = 0.0                               # que el avance se escriba ya y no espere el cuarto de segundo de regulación
        ctx.progress(0.5, "avance de un trabajo dado por muerto")
        avanzo.set()
        terminar.wait(15)
        return {"ok": True}

    ws = Workspace()
    jobs = Jobs(ws, {"_retenido": _retenido})
    jobs.start()
    try:
        a = jobs.submit("_retenido", {})
        end = time.monotonic() + 10
        while jobs.get(a["id"])["status"] != "running":
            assert time.monotonic() < end
            time.sleep(0.02)
        with ws_db(jobs) as db:                            # «el otro proceso» ve un último latido viejo…
            db.execute("UPDATE jobs SET heartbeat=? WHERE id=?", (time.time() - jm.STALE_SEC - 5, a["id"]))
        assert jobs._recover_stale() == 1                  # …y lo da por muerto con el barrido de verdad
        antes = jobs.get(a["id"])
        assert antes["status"] == "interrupted" and "cerró" in antes["message"], antes
        seguir.set()
        assert avanzo.wait(15), "el trabajo no llegó a informar su avance"
        despues = jobs.get(a["id"])
        assert despues["status"] == "interrupted", despues
        assert despues["message"] == antes["message"], f"el avance pisó el aviso: {despues['message']!r}"
        assert despues["progress"] == antes["progress"], "el avance cambió el progreso de un trabajo ya interrumpido"
        assert despues["log"] == antes["log"], "el avance reescribió el registro de un trabajo ya interrumpido"
    finally:
        terminar.set()
        seguir.set()
        jobs.close()
        ws.close()


def test_el_avance_de_un_trabajo_que_corre_sigue_escribiendose(kernel_home, monkeypatch):
    """Control de la prueba de arriba: mientras el trabajo figura «corriendo» su avance SÍ se guarda (si no, la condición nueva lo habría silenciado)."""
    from kernel_ai.server import jobs as jm
    monkeypatch.setattr(jm, "HEARTBEAT_SEC", 1000.0)
    avanzo, terminar = threading.Event(), threading.Event()

    def _avanza(ctx, p):
        ctx._last_push = 0.0
        ctx.progress(0.5, "mitad del camino")
        avanzo.set()
        terminar.wait(15)
        return {"ok": True}

    ws = Workspace()
    jobs = Jobs(ws, {"_avanza": _avanza})
    jobs.start()
    try:
        a = jobs.submit("_avanza", {})
        assert avanzo.wait(15), "el trabajo no llegó a informar su avance"
        vivo = jobs.get(a["id"])
        assert vivo["status"] == "running" and vivo["message"] == "mitad del camino" and vivo["progress"] == 0.5, vivo
    finally:
        terminar.set()
        jobs.close()
        ws.close()


def test_ventana_de_cola_llena_se_informa(kernel_home, monkeypatch):
    from kernel_ai.server import jobs as jm
    monkeypatch.setattr(jm, "MAX_QUEUE", 3)
    ws = Workspace()
    j = Jobs(ws, ops.RUNNERS)   # sin start(): nadie consume la cola
    try:
        for _ in range(3):
            j.submit("decompose", {"seq": 1})
        with pytest.raises(jm.JobError, match="cola"):
            j.submit("decompose", {"seq": 1})
        with pytest.raises(jm.JobError, match="desconocido"):
            j.submit("no_existe", {})
    finally:
        j.close()
        ws.close()


# ───────────────────────────────────────────────────────────── plataforma y juego
def test_cuestionario_de_plataforma_y_plan(api):
    st, _, q = api.get("/api/platform/questions?lang=es&platform=other")
    assert [x["id"] for x in q["questions"]] == ["platform", "dimension", "target", "lang", "has_account"]
    st, _, q = api.get("/api/platform/questions?lang=en&platform=roblox")
    assert "dimension" not in [x["id"] for x in q["questions"]] and q["questions"][0]["text"].startswith("Where")
    st, _, plan = api.post("/api/platform/plan", {"answers": {"platform": "roblox", "lang": "es"}, "lang": "es"})
    assert st == 200 and plan["exporter"] == "roblox_rojo" and plan["exporter_status"] == "verified" and plan["ready"] and plan["you_do"] and plan["limits"]
    st, _, plan = api.post("/api/platform/plan", {"answers": {"platform": "play_store", "dimension": "hybrid", "has_account": "no"}})
    assert plan["targets"] == ["android_aab"] and "cuenta" in plan["you_do"][0] and any("SDK" in x for x in plan["you_do"])
    for malo in ({}, {"platform": "xbox"}, {"platform": "steam"}, {"platform": "other", "dimension": "2d"}, {"platform": "steam", "dimension": "4d"}):
        st, _, e = api.post("/api/platform/plan", {"answers": malo})
        assert st == 400 and e["error"], malo


def test_las_preguntas_obligatorias_son_exactamente_las_que_el_plan_exige(api):
    """La interfaz usa `required` para no pedir un plan imposible: tiene que coincidir con lo que el servidor exige de verdad, plataforma por plataforma."""
    for platform in ("roblox", "steam", "play_store", "other"):
        _, _, q = api.get(f"/api/platform/questions?lang=es&platform={platform}")
        qs = q["questions"]
        full = {x["id"]: x["options"][0]["value"] for x in qs}
        full["platform"] = platform        # la primera opción de «plataforma» es siempre Roblox: sin esto solo se probaría Roblox cuatro veces
        assert api.post("/api/platform/plan", {"answers": full})[0] == 200, platform
        required = [x["id"] for x in qs if x["required"]]
        spec = {"roblox": {"platform"}, "steam": {"platform", "dimension"}, "play_store": {"platform", "dimension"}, "other": {"platform", "dimension", "target"}}
        assert set(required) == spec[platform], f"{platform}: lo obligatorio es lo que el plan necesita para no inventar (plataforma, tipo de juego y, en «otra», el formato de entrega): {required}"
        for rid in required:
            partial = {k: v for k, v in full.items() if k != rid}
            assert api.post("/api/platform/plan", {"answers": partial})[0] == 400, f"{platform}: sin «{rid}» el plan tiene que rechazarse"
        for x in qs:
            if not x["required"]:
                partial = {k: v for k, v in full.items() if k != x["id"]}
                assert api.post("/api/platform/plan", {"answers": partial})[0] == 200, f"{platform}: «{x['id']}» no es obligatoria"


def test_generar_el_juego_de_roblox_desde_un_proyecto(api, estilo):
    st, _, p = api.post("/api/projects", {"name": "Jardín Prueba", "capsule": estilo["id"], "platform": {"platform": "roblox", "lang": "es"}, "spec": {"seed": 11}})
    st, _, job = api.post("/api/jobs", {"kind": "roblox_game", "params": {"project": p["id"], "verify": False}})
    done = api.wait_job(job["id"], 300)
    assert done["status"] == "done", done
    res = done["result"]
    assert res["zip"].isascii() and res["zip"] == "juego-jardin-prueba-rojo.zip", "los nombres de archivo salen sin tildes"
    st, h, data = api.get(f"/api/projects/{p['id']}/outputs/{quote(res['zip'])}", raw=True)
    assert st == 200 and "attachment" in h["content-disposition"]
    import zipfile
    z = zipfile.ZipFile(io.BytesIO(data))
    names = set(z.namelist())
    root = res["zip"].removesuffix("-rojo.zip")
    assert f"{root}/default.project.json" in names and f"{root}/src/shared/Content.luau" in names and f"{root}/tests/run.luau" in names
    assert not any(n.endswith((".rbxl", ".rbxlx")) for n in names)
    meta = json.loads(z.read(f"{root}/kernel-game.json"))
    assert meta["spec"]["seed"] == 11 and meta["spec"]["palette"], "la paleta sale del estilo del proyecto"
    assert res["verification"] is None and res["with_research"] is False


def test_producir_un_proyecto_completo_y_decir_lo_que_se_omitio(api, estilo):
    """Si falta una respuesta del cuestionario (2D, 3D o híbrido), «producir» no la inventa: pinta lo que puede y dice qué omitió y por qué."""
    st, _, p = api.post("/api/projects", {"name": "Completo", "capsule": estilo["id"], "brief": "un zorro", "platform": {"platform": "steam"}})
    st, _, job = api.post("/api/jobs", {"kind": "produce", "params": {"project": p["id"], "size": 128, "verify": False}})
    done = api.wait_job(job["id"], 300)
    assert done["status"] == "done", done
    res = done["result"]
    assert [s["step"] for s in res["steps"]] == ["paint"] and res["skipped"][0]["step"] == "godot_project", "lo no disponible se informa, no se finge"
    assert "2D, 3D" in res["skipped"][0]["reason"]
    assert res["files"][0].endswith(".png")


# ───────────────────────────────────────────────────────────── juego de Godot (2D, 3D, híbrido): el trabajo, «producir», el plan
class FalsoGodot:
    """Doble del generador y del motor para probar el TRABAJO (parámetros, empaquetado, informes) sin pintar el arte ni abrir Godot.
    Lo que sí corre con el motor de verdad está en las pruebas lentas de abajo y en tests/test_godot_game.py / test_godot_3d.py."""
    def __init__(self, monkeypatch, export_ok=True, run_ok=True, engine=True):
        self.calls, self.exports = [], []
        from kernel_ai.game import godot as godot_mod, godot_project
        monkeypatch.setattr(godot_project, "export_project", self.export_project)
        monkeypatch.setattr(godot_project, "export", self.export)
        monkeypatch.setattr(godot_project, "selftest_build", self.selftest_build)
        monkeypatch.setattr(godot_mod, "find", lambda: "/falso/godot" if engine else None)
        monkeypatch.setattr(godot_project, "verify", self.verify)
        self.export_ok, self.run_ok, self.engine = export_ok, run_ok, engine

    def export_project(self, spec, cap, out_dir, *, mode, dimension, quick=False, progress=None, research=None, art_from=None):
        from pathlib import Path
        out = Path(out_dir)
        for rel, data in (("project.godot", "config_version=5\n"), ("data/game.json", json.dumps({"slug": "falso", "mode": mode})), (".godot/imported/x.bin", "cache"),
                          ("build/linux/viejo.bin", "no va"), ("art/icon.png", "png")):
            (out / rel).parent.mkdir(parents=True, exist_ok=True)
            (out / rel).write_text(data)
        self.calls.append({"mode": mode, "dimension": dimension, "quick": quick, "palette": spec.palette_entries(), "cap": getattr(cap, "name", None), "research": research is not None})
        if progress:
            progress(0.5, "pintando…")
        return {"title": spec.name, "files": 4, "levels": 4, "mode": mode, "dimension": dimension}

    def verify(self, project_dir, *, progress=None, levels_arg=None, **kw):
        self.verified = {"dir": str(project_dir), "levels": levels_arg}
        if not self.engine:
            return {"godot": None, "steps": {"godot": {"status": "omitido", "why": "No hay Godot en esta máquina"}}, "ok": None}
        return {"godot": "4.8.falso", "steps": {"import": {"status": "pasó"}, "selftest": {"status": "pasó", "report": {"summary": {"levels": 4, "levels_won": 4}}}}, "ok": True}

    def export(self, project_dir, platform, **kw):
        from pathlib import Path
        self.exports.append(platform)
        if not self.export_ok:
            return {"status": "falló", "tail": "no hay plantilla de exportación", "seconds": 0.1}
        rel = {"linux": "linux/falso.x86_64", "windows": "windows/falso.exe", "web": "web/index.html"}[platform]
        f = Path(project_dir) / "build" / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(b"binario " * 100)
        f.chmod(0o755)
        return {"status": "pasó", "seconds": 0.1, "output": f"build/{rel}", "bytes": f.stat().st_size, "files": [f.name]}

    def selftest_build(self, project_dir, platform="linux", *, levels="1", **kw):
        if platform != "linux":
            return {"status": "omitido", "why": "no se puede ejecutar acá"}
        return {"status": "pasó" if self.run_ok else "falló", "levels": levels}


def _proyecto_godot(api, estilo, **plat):
    st, _, p = api.post("/api/projects", {"name": "Jardín Prueba", "capsule": estilo["id"], "platform": {"lang": "es", **plat}, "spec": {"seed": 11}})
    assert st in (200, 201), p
    return p


def _job(api, kind, params, timeout=120):
    st, _, job = api.post("/api/jobs", {"kind": kind, "params": params})
    assert st == 202, job
    return api.wait_job(job["id"], timeout)


def test_el_juego_de_godot_usa_el_modo_y_la_dimension_del_proyecto_y_empaqueta_sin_basura(api, estilo, monkeypatch):
    falso = FalsoGodot(monkeypatch)
    import zipfile
    for dim, modo in (("2d", "platformer2d"), ("3d", "explore3d"), ("hybrid", "explore3d")):
        p = _proyecto_godot(api, estilo, platform="steam", dimension=dim)
        done = _job(api, "godot_game", {"project": p["id"], "verify": False, "quick": True})
        assert done["status"] == "done", done
        res = done["result"]
        assert falso.calls[-1]["mode"] == modo and falso.calls[-1]["dimension"] == dim and falso.calls[-1]["quick"] is True
        assert res["zip"] == f"juego-jardin-prueba-godot-{dim}.zip" and res["zip"].isascii(), "los nombres de archivo salen sin tildes"
        assert res["verification"] is None and res["builds"] == [] and res["dimension"] == dim and res["mode"] == modo
        st, h, data = api.get(f"/api/projects/{p['id']}/outputs/{quote(res['zip'])}", raw=True)
        assert st == 200 and "attachment" in h["content-disposition"]
        names = set(zipfile.ZipFile(io.BytesIO(data)).namelist())
        root = res["zip"].removesuffix(".zip")
        assert {f"{root}/project.godot", f"{root}/data/game.json", f"{root}/art/icon.png"} <= names
        assert not [n for n in names if "/.godot/" in n or "/build/" in n], "el caché de importación y las compilaciones viejas no viajan en el zip del proyecto"
        assert res["files"] == len(names)
    assert falso.calls[-1]["palette"] and falso.calls[-1]["cap"], "la paleta y el estilo salen del proyecto"
    assert not list((api_home := __import__("kernel_ai.core.paths", fromlist=["x"]).sub("cache")).glob("godot-obra-*")), "no quedan carpetas de trabajo"


def test_un_estilo_elegido_que_ya_no_existe_es_un_error_y_sin_estilo_se_usa_el_de_siempre(api, estilo, monkeypatch):
    """Antes el juego salía con el estilo por defecto sin avisar. Control: un proyecto SIN estilo sigue funcionando (es el caso del estilo por defecto)."""
    falso = FalsoGodot(monkeypatch)
    p = _proyecto_godot(api, estilo, platform="steam", dimension="2d")
    st, _, _ = api.req("PUT", f"/api/projects/{p['id']}", json_body={"capsule": "0123456789"})          # un id bien formado de un estilo que no existe
    assert st == 200
    for kind in ("godot_game", "roblox_game"):
        done = _job(api, kind, {"project": p["id"], "verify": False})
        assert done["status"] == "failed" and "no existe el estilo 0123456789" in done["error"] and "Elegí otro estilo" in done["error"], (kind, done)
    assert not falso.calls, "no se pintó nada con otro estilo"
    st, _, _ = api.req("PUT", f"/api/projects/{p['id']}", json_body={"capsule": None})
    done = _job(api, "godot_game", {"project": p["id"], "verify": False})
    assert done["status"] == "done" and falso.calls[-1]["cap"] is None, "sin estilo elegido se usa el de siempre"


def test_el_trabajo_de_godot_pide_lo_que_falta_y_rechaza_lo_invalido(api, estilo, monkeypatch):
    FalsoGodot(monkeypatch)
    sin = _proyecto_godot(api, estilo, platform="steam")
    done = _job(api, "godot_game", {"project": sin["id"], "verify": False})
    assert done["status"] == "failed" and "2D, 3D" in done["error"], "sin respuesta del cuestionario no se inventa la dimensión"
    done = _job(api, "godot_game", {"project": sin["id"], "dimension": "2d", "verify": False})
    assert done["status"] == "done", "el parámetro reemplaza la respuesta que falta"
    ok = _proyecto_godot(api, estilo, platform="steam", dimension="2d")
    for params, texto in (({"dimension": "4d"}, "2D, 3D"), ({"exports": ["xbox"]}, "formato desconocido"), ({"exports": "linux"}, "lista"), ({"levels": "uno"}, "números de nivel"), ({"levels": "1;rm"}, "números de nivel")):
        done = _job(api, "godot_game", {"project": ok["id"], "verify": False, **params})
        assert done["status"] == "failed" and texto in done["error"], (params, done["error"])
    done = _job(api, "godot_game", {"project": "p_noexiste"})
    assert done["status"] == "failed"


def test_los_ejecutables_se_exportan_se_prueban_y_cada_uno_llega_en_su_zip(api, estilo, monkeypatch):
    falso = FalsoGodot(monkeypatch)
    import zipfile
    p = _proyecto_godot(api, estilo, platform="other", dimension="3d", target="itch")
    done = _job(api, "godot_game", {"project": p["id"], "verify": True, "levels": "2,3", "exports": ["linux", "windows", "web", "linux"]})
    assert done["status"] == "done", done
    res = done["result"]
    assert falso.exports == ["linux", "windows", "web"], "sin repetidos y en el orden pedido"
    assert falso.verified["levels"] == "2,3" and res["verification"]["ok"] is True
    assert [b["target"] for b in res["builds"]] == ["linux", "windows", "web"] and all(b["status"] == "pasó" and b["zip"].endswith(f"-{b['target']}.zip") for b in res["builds"])
    runs = {b["target"]: (b["run"] or {}).get("status") for b in res["builds"]}
    assert runs == {"linux": "pasó", "windows": "omitido", "web": "omitido"}, "solo se prueba lo que esta máquina puede ejecutar; lo demás se dice que no se ejecutó"
    st, _, data = api.get(f"/api/projects/{p['id']}/outputs/{quote(res['builds'][0]['zip'])}", raw=True)
    z = zipfile.ZipFile(io.BytesIO(data))
    info = z.getinfo(f"{res['builds'][0]['zip'].removesuffix('.zip')}/falso.x86_64")
    assert (info.external_attr >> 16) & 0o111, "el ejecutable conserva el permiso de ejecución"
    assert not [n for n in z.namelist() if n.endswith("project.godot")], "el zip de un formato lleva solo ese formato"
    # si el ejecutable no pasa la prueba, el informe lo dice (no se esconde)
    falso.run_ok = False
    done = _job(api, "godot_game", {"project": p["id"], "verify": True, "exports": ["linux"]})
    assert done["status"] == "done" and done["result"]["builds"][0]["run"]["status"] == "falló"
    # y una exportación que falla no deja un zip fingido
    falso.export_ok = False
    done = _job(api, "godot_game", {"project": p["id"], "verify": False, "exports": ["web"]})
    b = done["result"]["builds"][0]
    assert done["status"] == "done" and b["status"] == "falló" and "plantilla" in b["tail"] and "zip" not in b and b["run"] is None


def test_sin_godot_el_proyecto_se_escribe_y_se_dice_que_no_se_pudo_verificar(api, estilo, monkeypatch):
    FalsoGodot(monkeypatch, engine=False)
    p = _proyecto_godot(api, estilo, platform="play_store", dimension="hybrid")
    done = _job(api, "godot_game", {"project": p["id"]})
    assert done["status"] == "done" and done["result"]["verification"]["ok"] is None and "No hay Godot" in done["result"]["verification"]["steps"]["godot"]["why"]
    st, _, plan = api.post("/api/platform/plan", {"answers": {"platform": "play_store", "dimension": "hybrid"}, "lang": "es"})
    assert plan["engine_here"] is False and "no hay Godot" in plan["limits"][0], "el plan avisa antes de prometer lo que esta máquina no puede hacer"
    st, _, plan = api.post("/api/platform/plan", {"answers": {"platform": "steam", "dimension": "2d"}, "lang": "en"})
    assert "no Godot" in plan["limits"][0] or "There is no Godot" in plan["limits"][0]


def test_el_plan_con_godot_no_pide_disculpas(api, monkeypatch):
    FalsoGodot(monkeypatch, engine=True)
    st, _, plan = api.post("/api/platform/plan", {"answers": {"platform": "steam", "dimension": "3d"}, "lang": "es"})
    assert plan["engine_here"] is True and plan["exporter"] == "godot_project" and plan["exporter_status"] == "verified" and plan["ready"]
    assert not any("no hay Godot" in x for x in plan["limits"]) and any("robot" in x for x in plan["limits"]), "dice lo que el robot prueba y lo que no"
    st, _, rb = api.post("/api/platform/plan", {"answers": {"platform": "roblox"}, "lang": "es"})
    assert "engine_here" not in rb


def _roblox_con(monkeypatch, presentes):
    """Hace que `find_tool` solo encuentre las herramientas de Roblox indicadas (el resto «no está instalado»)."""
    from kernel_ai.game import rojo
    monkeypatch.setattr(rojo, "find_tool", lambda name: f"/falso/{name}" if name in presentes else None)


def test_el_plan_de_roblox_dice_la_verdad_segun_las_herramientas_de_esta_maquina(api, monkeypatch):
    """La app instalada en una PC sin Rojo/Lune no puede prometer «lo verifica»: el plan lo saca y avisa. Con las herramientas, lo promete. Los dos lados se comprueban."""
    pedido = {"answers": {"platform": "roblox"}, "lang": "es"}
    _roblox_con(monkeypatch, {"rojo", "lune", "stylua", "selene"})
    st, _, con = api.post("/api/platform/plan", pedido)
    assert con["verified_here"] is True and con["roblox_tools_missing"] == []
    assert any("Lo verifica" in x for x in con["kernel_does"]) and not any("faltan las herramientas" in x for x in con["limits"])
    _roblox_con(monkeypatch, {"rojo"})
    st, _, sin = api.post("/api/platform/plan", pedido)
    assert sin["verified_here"] is False and sin["roblox_tools_missing"] == ["lune", "stylua", "selene"]
    assert "lune, stylua, selene" in sin["limits"][0] and not any("Lo verifica" in x for x in sin["kernel_does"]), "no promete verificar lo que no puede"
    assert sin["kernel_does"][-1].startswith("Con Rojo, Lune"), "dice qué haría con las herramientas"
    assert sin["exporter_status"] == "verified" and sin["ready"], "sigue pudiendo escribir el proyecto"
    st, _, en = api.post("/api/platform/plan", {"answers": {"platform": "roblox"}, "lang": "en"})
    assert en["limits"][0].startswith("This machine lacks the Roblox tools") and not any("Verifies it" in x for x in en["kernel_does"])
    for plan in (con, sin):
        assert not any("Linux" in x and "Studio" in x for x in plan["you_do"]), "Studio no se menciona como cosa de Linux: la app corre también en Windows y macOS"


def test_el_plan_de_godot_sin_motor_no_promete_verificar_ni_exportar(api, monkeypatch):
    FalsoGodot(monkeypatch, engine=False)
    st, _, sin = api.post("/api/platform/plan", {"answers": {"platform": "steam", "dimension": "2d"}, "lang": "es"})
    assert sin["verified_here"] is False and "no hay Godot" in sin["limits"][0]
    assert not any(x.startswith(("Lo verifica", "Exporta")) for x in sin["kernel_does"]) and not any("robot" in x for x in sin["limits"][1:])
    assert sin["kernel_does"][-1].startswith("Con Godot 4.8 instalado")
    FalsoGodot(monkeypatch, engine=True)
    st, _, con = api.post("/api/platform/plan", {"answers": {"platform": "steam", "dimension": "2d"}, "lang": "es"})
    assert con["verified_here"] is True and any(x.startswith("Lo verifica") for x in con["kernel_does"]) and any(x.startswith("Exporta") for x in con["kernel_does"])


def test_producir_arma_el_juego_de_godot_con_los_formatos_de_la_plataforma(api, estilo, monkeypatch):
    falso = FalsoGodot(monkeypatch)
    casos = [({"platform": "steam", "dimension": "2d"}, ["linux", "windows"]), ({"platform": "play_store", "dimension": "3d"}, []),
             ({"platform": "other", "dimension": "hybrid", "target": "web"}, ["web"]), ({"platform": "other", "dimension": "2d", "target": "desktop"}, ["linux", "windows"]),
             ({"platform": "other", "dimension": "2d", "target": "itch"}, ["web", "linux", "windows"])]
    for plat, esperados in casos:
        falso.exports.clear()
        p = _proyecto_godot(api, estilo, **plat)
        done = _job(api, "produce", {"project": p["id"], "verify": True, "quick": True})
        assert done["status"] == "done", (plat, done)
        res = done["result"]
        paso = next(s for s in res["steps"] if s["step"] == "godot_project")
        assert falso.exports == esperados, plat
        assert paso["verified"] is True and paso["dimension"] == plat["dimension"] and [b["target"] for b in paso["builds"]] == esperados
        assert not res["skipped"] or all(s["step"] != "godot_project" for s in res["skipped"])
        assert paso["zip"] in res["files"] and all(b["zip"] in res["files"] for b in paso["builds"])
        assert all(b["run"] == ("pasó" if b["target"] == "linux" else "omitido") for b in paso["builds"])
    # macOS y Android no se arman solos: necesitan la firma y el SDK de la persona (quedan como preset preparado)
    assert not {"macos", "android-apk", "android-aab"} & {t for _, e in casos for t in e}


def test_las_capacidades_de_godot_salen_del_motor_que_hay(api, monkeypatch):
    FalsoGodot(monkeypatch, engine=False)
    st, _, d = api.get("/api/doctor")
    assert d["capabilities"]["proyecto_godot"] is True and d["capabilities"]["verificar_godot"] is False and d["godot"] is False
    FalsoGodot(monkeypatch, engine=True)
    st, _, d = api.get("/api/doctor")
    assert d["capabilities"]["verificar_godot"] is True and d["godot"] is True


@pytest.mark.slow
def test_el_juego_de_godot_2d_se_verifica_exporta_y_se_corre_con_el_motor_real(api, estilo):
    from kernel_ai.game import godot
    if not godot.find():
        pytest.skip("no hay Godot en esta máquina")
    import zipfile
    p = _proyecto_godot(api, estilo, platform="steam", dimension="2d")
    done = _job(api, "godot_game", {"project": p["id"], "quick": True, "levels": "1", "exports": ["linux"], "with_research": False}, timeout=900)
    assert done["status"] == "done", done
    res = done["result"]
    v = res["verification"]
    assert v["ok"] is True and {k: s["status"] for k, s in v["steps"].items()} == {"import": "pasó", "unittest": "pasó", "selftest": "pasó"}, v
    assert v["steps"]["selftest"]["report"]["summary"]["levels_won"] == 1
    b = res["builds"][0]
    assert b["status"] == "pasó" and b["run"]["status"] == "pasó" and b["run"]["summary"]["levels_won"] == 1, b
    st, _, data = api.get(f"/api/projects/{p['id']}/outputs/{quote(res['zip'])}", raw=True)
    z = zipfile.ZipFile(io.BytesIO(data))
    root = res["zip"].removesuffix(".zip")
    man = json.loads(z.read(f"{root}/kernel_game.json"))
    import hashlib
    for rel, meta in list(man["files"].items())[:25]:
        assert hashlib.sha256(z.read(f"{root}/{rel}")).hexdigest() == meta["sha256"], rel
    assert not [n for n in z.namelist() if "/.godot/" in n or "/build/" in n]
    st, _, data = api.get(f"/api/projects/{p['id']}/outputs/{quote(b['zip'])}", raw=True)
    bz = zipfile.ZipFile(io.BytesIO(data))
    exe = [i for i in bz.infolist() if i.filename.endswith(".x86_64")]
    assert len(exe) == 1 and exe[0].file_size > 10_000_000 and (exe[0].external_attr >> 16) & 0o111


@pytest.mark.slow
def test_el_juego_de_godot_hibrido_se_verifica_con_el_motor_real_incluida_la_calibracion_de_color(api, estilo):
    import os
    import shutil
    from kernel_ai.game import godot
    if not godot.find():
        pytest.skip("no hay Godot en esta máquina")
    p = _proyecto_godot(api, estilo, platform="other", dimension="hybrid", target="web")
    done = _job(api, "godot_game", {"project": p["id"], "quick": True, "levels": "1", "exports": ["web"], "with_research": False}, timeout=900)
    assert done["status"] == "done", done
    res = done["result"]
    v = res["verification"]
    hay_pantalla = bool(os.environ.get("DISPLAY") or shutil.which("xvfb-run"))
    assert v["ok"] is True and {k: s["status"] for k, s in v["steps"].items()} == {"import": "pasó", "unittest": "pasó", "selftest": "pasó", "probe": "pasó" if hay_pantalla else "omitido"}, v
    assert res["mode"] == "explore3d" and res["dimension"] == "hybrid"
    b = res["builds"][0]
    assert b["target"] == "web" and b["status"] == "pasó" and b["run"]["status"] == "omitido", "la exportación web se arma; no se ejecuta acá"


@pytest.mark.slow
def test_el_juego_generado_se_verifica_con_las_herramientas_reales(api, estilo):
    from kernel_ai.game import rojo
    if not all(rojo.find_tool(t) for t in ("rojo", "lune", "stylua", "selene")):
        pytest.skip("faltan herramientas de Roblox")
    st, _, p = api.post("/api/projects", {"name": "Verificado", "capsule": estilo["id"], "platform": {"platform": "roblox"}})
    st, _, job = api.post("/api/jobs", {"kind": "roblox_game", "params": {"project": p["id"], "verify": True}})
    done = api.wait_job(job["id"], 900)
    assert done["status"] == "done", done
    v = done["result"]["verification"]
    assert v["ok"] is True and v["tests"]["passed"] >= 80 and v["tests"]["failed"] == 0 and v["format"]["ok"] and v["lint"]["ok"] and v["build"]["ok"]


def test_capacidades_en_la_api_y_probar_el_buscador_anota_la_salud_de_cada_fuente(srv, api, monkeypatch):
    st, _, d = api.get("/api/capabilities")
    assert st == 200 and d["summary"]["ready"] >= 10 and d["areas"] and d["probes"]["core"]["ok"]
    fuentes = {c["id"]: c for c in d["capabilities"] if c["id"] in ("research.cleveland", "research.artic", "research.openverse", "research.wikimedia")}
    assert len(fuentes) == 4 and all(c["state"] == "untested" for c in fuentes.values()), "sin consultar, ninguna fuente figura como que anda"
    client, calls = _fake_net({"https://api.artic.edu/": (503, {}, b"")})
    monkeypatch.setattr(ops, "_polite", lambda: client)
    _, _, job = api.post("/api/jobs", {"kind": "research_probe", "params": {"sources": ["cleveland", "artic"]}})
    done = api.wait_job(job["id"])
    assert done["status"] == "done", done
    assert done["result"]["sources"]["cleveland"]["state"] == "ok"
    assert done["result"]["sources"]["artic"]["state"] == "blocked", "con el robots.txt de la fuente caído (503) Kernel NO sigue: se asume «no permitido» (regla documentada en http.py)"
    assert all(h.get("User-Agent", "").startswith("KernelResearch/") and "@" not in h.get("User-Agent", "") for _, h in calls)
    _, _, d = api.get("/api/capabilities")
    rows = {c["id"]: c for c in d["capabilities"]}
    assert rows["research.cleveland"]["state"] == "ready" and rows["research.artic"]["state"] == "unavailable"
    assert rows["research.openverse"]["state"] == "untested" and rows["research.wikimedia"]["state"] == "untested", "lo que no se probó sigue sin probar (control)"
    _, _, job = api.post("/api/jobs", {"kind": "research_probe", "params": {"sources": ["pinterest"]}})
    assert api.wait_job(job["id"])["status"] == "failed"


def test_una_busqueda_comun_tambien_anota_la_salud(srv, api, monkeypatch):
    client, _ = _fake_net({"https://api.artic.edu/": (503, {}, b"")})
    monkeypatch.setattr(ops, "_polite", lambda: client)
    _, _, job = api.post("/api/jobs", {"kind": "research_images", "params": {"query": "paisaje", "n": 2, "sources": ["artic", "cleveland"]}})
    assert api.wait_job(job["id"])["status"] == "done"
    _, _, d = api.get("/api/capabilities")
    rows = {c["id"]: c for c in d["capabilities"]}
    assert rows["research.cleveland"]["state"] == "ready" and rows["research.artic"]["state"] == "unavailable"
