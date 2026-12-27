"""Servidor MCP de Kernel: protocolo JSON-RPC, herramientas y un recorrido completo por stdio con un proceso real."""
import base64
import io
import json
import os
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest
from PIL import Image

from conftest import make_scene
from kernel_ai.mcp import server as mcp

FIX = Path(__file__).parent / "fixtures"


def rpc(method, params=None, id_=1):
    return {"jsonrpc": "2.0", "id": id_, "method": method, **({"params": params} if params is not None else {})}


def test_protocolo_inicializacion_ping_y_errores(kernel_home):
    c = mcp.Ctx()
    try:
        r = mcp.handle(rpc("initialize", {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}}), c)
        assert r["result"]["protocolVersion"] == "2025-03-26" and r["result"]["serverInfo"]["name"] == "kernel" and "instructions" in r["result"] and "tools" in r["result"]["capabilities"]
        r = mcp.handle(rpc("initialize", {"protocolVersion": "1999-01-01"}), c)
        assert r["result"]["protocolVersion"] == mcp.PROTOCOL_VERSIONS[0], "una versión desconocida se contesta con la más nueva que se soporta"
        assert mcp.handle({"jsonrpc": "2.0", "method": "notifications/initialized"}, c) is None, "las notificaciones no se contestan"
        assert mcp.handle(rpc("ping"), c)["result"] == {}
        assert mcp.handle(rpc("no/existe"), c)["error"]["code"] == -32601
        assert mcp.handle({"jsonrpc": "1.0", "id": 3, "method": "ping"}, c)["error"]["code"] == -32600
        assert mcp.handle(rpc("tools/call", {"name": "kernel_inexistente", "arguments": {}}), c)["error"]["code"] == -32602
        assert mcp.handle(rpc("tools/call", {"name": "kernel_status", "arguments": []}), c)["error"]["code"] == -32602
        assert mcp.handle(rpc("resources/list"), c)["result"] == {"resources": []}
    finally:
        c.close()


def test_catalogo_de_herramientas_es_coherente_y_no_ofrece_borrar(kernel_home):
    c = mcp.Ctx()
    try:
        tools = mcp.handle(rpc("tools/list"), c)["result"]["tools"]
    finally:
        c.close()
    names = [t["name"] for t in tools]
    assert len(names) == len(set(names)) >= 20 and all(n.startswith("kernel_") for n in names)
    for t in tools:
        sch = t["inputSchema"]
        assert t["description"].strip() and sch["type"] == "object" and sch["additionalProperties"] is False
        assert set(sch["required"]) <= set(sch["properties"]), t["name"]
        assert all("type" in p for p in sch["properties"].values()), t["name"]
        assert set(t["annotations"]) == {"readOnlyHint", "destructiveHint", "idempotentHint", "openWorldHint"} and t["annotations"]["destructiveHint"] is False
    assert {"kernel_generate_roblox_game", "kernel_generate_godot_game"} <= set(names)
    godot = next(t for t in tools if t["name"] == "kernel_generate_godot_game")["inputSchema"]["properties"]
    assert godot["dimension"]["enum"] == ["2d", "3d", "hybrid"] and godot["exports"]["items"]["enum"] == ["linux", "windows", "macos", "web", "android-apk", "android-aab"]
    assert not [n for n in names if any(w in n for w in ("delete", "remove", "erase", "wipe"))], "borrar datos de la persona no se ofrece por MCP"
    ro = {t["name"] for t in tools if t["annotations"]["readOnlyHint"]}
    assert {"kernel_status", "kernel_list_styles", "kernel_parse_request", "kernel_job", "kernel_capabilities"} <= ro and "kernel_paint" not in ro and "kernel_fit_style" not in ro
    assert {t["name"] for t in tools if t["annotations"]["openWorldHint"]} == {"kernel_research_roblox", "kernel_research_images", "kernel_research_probe", "kernel_add_reference_url"}, \
        "solo la investigación (incluida «probar el buscador») y bajar una imagen de un enlace salen a internet"
    assert {"kernel_add_reference_url", "kernel_add_example_references"} <= set(names)


def test_argumentos_invalidos_vuelven_como_error_de_la_herramienta(kernel_home):
    c = mcp.Ctx()
    try:
        def call(name, args):
            return mcp.handle(rpc("tools/call", {"name": name, "arguments": args}), c)["result"]
        for name, args, frag in (("kernel_paint", {}, "falta «text»"), ("kernel_paint", {"text": 5}, "tiene que ser string"), ("kernel_paint", {"text": "x", "size": 99999}, "fuera de rango"),
                                 ("kernel_paint", {"text": "x", "tamano": 1}, "desconocido"), ("kernel_fit_style", {"mode": "óleo"}, "uno de"), ("kernel_get_style", {"id": "../../x"}, ""),
                                 ("kernel_add_reference", {"path": "/no/existe.png"}, "no existe"), ("kernel_add_reference_url", {"url": "http://127.0.0.1:1/x.png"}, "no baja nada"),
                                 ("kernel_add_reference_url", {}, "falta «url»"), ("kernel_import_style", {}, "uno solo"), ("kernel_blend_styles", {"parts": [{"id": "a"}]}, "entre 2 y 8")):
            r = call(name, args)
            assert r["isError"] is True and r["content"][0]["type"] == "text" and frag in r["content"][0]["text"], (name, args, r)
        r = call("kernel_paint", {"text": "un caballero", "wait_seconds": 30})
        assert r["isError"] is True and "estilo" in r["content"][0]["text"].lower(), "sin estilo, pintar falla con un mensaje claro"
    finally:
        c.close()


def test_el_estado_dice_la_verdad_de_una_instalacion_vacia(kernel_home):
    c = mcp.Ctx()
    try:
        st = json.loads(mcp.handle(rpc("tools/call", {"name": "kernel_status", "arguments": {}}), c)["result"]["content"][0]["text"])
    finally:
        c.close()
    assert st["styles"] == 0 and st["projects"] == 0 and st["app_running"] is False and Path(st["home"]) == Path(os.environ["KERNEL_HOME"])
    assert st["capabilities"]["pintar"] is True and "schema_version" in st


# ───────────────────────────────────────────────────────────── recorrido real por stdio (proceso aparte)
class Stdio:
    def __init__(self, env):
        self.p = subprocess.Popen([sys.executable, "-m", "kernel_ai.mcp.server"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace", bufsize=1, env=env,
                                  cwd=str(Path(__file__).resolve().parent.parent))
        self.q: queue.Queue = queue.Queue()
        self.raw: list[str] = []
        self.err: list[str] = []
        threading.Thread(target=self._read, daemon=True).start()
        threading.Thread(target=lambda: self.err.extend(self.p.stderr), daemon=True).start()      # stderr se vacía siempre: en Windows un pipe lleno (4 KB) deja al servidor trabado
        self.n = 0

    def _read(self):
        for line in self.p.stdout:
            self.raw.append(line)
            self.q.put(line)

    def call(self, method, params=None, timeout=180):
        self.n += 1
        self.p.stdin.write(json.dumps(rpc(method, params, self.n)) + "\n")
        self.p.stdin.flush()
        end = time.monotonic() + timeout
        while True:
            line = self.q.get(timeout=max(0.1, end - time.monotonic()))
            m = json.loads(line)
            if m.get("id") == self.n:
                return m

    def tool(self, name, args=None, timeout=180):
        r = self.call("tools/call", {"name": name, "arguments": args or {}}, timeout)
        assert "result" in r, r
        return r["result"]

    def close(self):
        try:
            self.p.stdin.close()
            self.p.wait(20)
        except Exception:   # noqa: BLE001
            self.p.kill()


def data(res):
    return json.loads(res["content"][0]["text"])


def test_recorrido_completo_por_stdio_aprender_pintar_y_mirar_el_resultado(kernel_home):
    env = {**os.environ, "KERNEL_HOME": os.environ["KERNEL_HOME"], "PYTHONPATH": str(Path(__file__).resolve().parent.parent)}
    cli = Stdio(env)
    try:
        init = cli.call("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "prueba", "version": "0"}})
        assert init["result"]["serverInfo"]["name"] == "kernel"
        cli.p.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
        cli.p.stdin.flush()
        # 1) referencias numeradas por orden de llegada
        a = cli.tool("kernel_add_reference", {"path": str(FIX / "cma_1983.155.jpg"), "license": "CC0", "origin": "cleveland"})
        b = cli.tool("kernel_add_reference", {"path": str(FIX / "cma_1984.59.jpg"), "license": "CC0"})
        again = cli.tool("kernel_add_reference", {"path": str(FIX / "cma_1983.155.jpg")})
        assert (data(a)["item"]["seq"], data(b)["item"]["seq"], data(again)["item"]["seq"], data(again)["new"]) == (1, 2, 1, False)
        assert [i["label"] for i in data(cli.tool("kernel_list_references"))["items"]] == ["imagen 1", "imagen 2"]
        # 2) aprender un estilo (cola compartida: espera hasta 120 s)
        fit = data(cli.tool("kernel_fit_style", {"name": "Óleo del museo", "wait_seconds": 120}))
        assert fit["status"] == "done"
        cap = fit["result"]["capsule"]
        assert cap["name"] == "Óleo del museo" and fit["result"]["n_images"] == 2
        assert [c["id"] for c in data(cli.tool("kernel_list_styles"))["styles"]] == [cap["id"]]
        # 3) interpretar y pintar: el resultado vuelve como IMAGEN para que se pueda mirar
        parsed = data(cli.tool("kernel_parse_request", {"text": "un caballero con capa roja y un zorro en un bosque de noche"}))
        assert len(parsed["assets"]) == 2 and parsed["env"]["time"] == "night"
        res = cli.tool("kernel_paint", {"text": "un caballero con capa roja y un zorro en un bosque de noche", "capsule": cap["id"], "size": 192, "seed": 4, "wait_seconds": 120})
        assert res["isError"] is False
        kinds = [x["type"] for x in res["content"]]
        assert kinds == ["text", "image"], kinds
        info = data(res)
        png = Image.open(io.BytesIO(base64.b64decode(res["content"][1]["data"])))
        assert png.size == (192, 192) and Path(info["files"]["file"]).is_file()
        assert Image.open(info["files"]["file"]).size == (192, 192)
        # 4) sin estilo, pintar FALLA con un mensaje claro (control negativo)
        no_style = cli.tool("kernel_paint", {"text": "un caballero", "wait_seconds": 60})
        assert no_style["isError"] is True and "estilo" in no_style["content"][0]["text"].lower()
        # 5) el estilo exportado se puede volver a importar y da el mismo id
        txt = cli.tool("kernel_export_style", {"id": cap["id"]})["content"][0]["text"]
        assert txt.startswith("-----BEGIN KERNEL STYLE")
        assert data(cli.tool("kernel_import_style", {"text": txt}))["id"] == cap["id"]
        # 6) copia de seguridad antes de «actualizar» + migración idempotente
        bk = data(cli.tool("kernel_backup"))
        assert Path(bk["backup"]).is_file() and bk["mb"] > 0
        mig = data(cli.tool("kernel_migrate"))
        assert mig["from"] == mig["to"]
        # 7) lo que el proceso escribió en stdout es SOLO protocolo (cada línea es JSON-RPC válido)
        for line in cli.raw:
            m = json.loads(line)
            assert m.get("jsonrpc") == "2.0"
    finally:
        cli.close()


def test_el_canal_del_protocolo_va_en_utf8_y_con_saltos_de_linea_simples_aunque_la_consola_sea_cp1252(kernel_home):
    """En Windows los pipes usan cp1252 y «\\r\\n»: una respuesta con «→» tiraba UnicodeEncodeError y el servidor moría sin avisarle al cliente (la prueba de stdio se quedaba
    esperando). Ahora el protocolo va en UTF-8 y una línea por mensaje terminada en «\\n», sea cual sea la página de códigos de la consola."""
    code = ("from kernel_ai.mcp import server as m\n"
            "m.TOOLS['kernel_status']['fn'] = lambda c, a: {'texto': 'listo → ✔ ñandú «ok»'}\n"
            "raise SystemExit(m.main())\n")
    env = {**os.environ, "KERNEL_HOME": os.environ["KERNEL_HOME"], "PYTHONPATH": str(Path(__file__).resolve().parent.parent), "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"}
    msgs = [rpc("initialize", {"protocolVersion": "2025-06-18"}, 1), rpc("tools/call", {"name": "kernel_status", "arguments": {}}, 2)]
    entrada = ("\n".join(json.dumps(m, ensure_ascii=False) for m in msgs) + "\n").encode("utf-8")
    r = subprocess.run([sys.executable, "-c", code], input=entrada, capture_output=True, env=env, timeout=120, cwd=str(Path(__file__).resolve().parent.parent))
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")
    salida = r.stdout.decode("utf-8")
    assert "listo → ✔ ñandú «ok»" in json.loads(salida.splitlines()[1])["result"]["content"][0]["text"]
    assert b"\r\n" not in r.stdout and len(salida.splitlines()) == 2


def test_un_print_suelto_dentro_de_una_herramienta_no_ensucia_el_canal_del_protocolo(kernel_home):
    """stdout es SOLO del protocolo. Si una biblioteca o una herramienta imprime, eso va a stderr y el cliente MCP no se rompe."""
    code = ("from kernel_ai.mcp import server as m\n"
            "def ruidosa(c, a):\n"
            "    print('RUIDO EN STDOUT que romperia el protocolo')\n"
            "    return {'ok': True}\n"
            "m.TOOLS['kernel_status']['fn'] = ruidosa\n"
            "raise SystemExit(m.main())\n")
    env = {**os.environ, "KERNEL_HOME": os.environ["KERNEL_HOME"], "PYTHONPATH": str(Path(__file__).resolve().parent.parent)}
    msgs = [rpc("initialize", {"protocolVersion": "2025-06-18"}, 1), rpc("tools/call", {"name": "kernel_status", "arguments": {}}, 2), rpc("ping", None, 3)]
    r = subprocess.run([sys.executable, "-c", code], input="\n".join(json.dumps(m) for m in msgs) + "\n", capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=120,
                       cwd=str(Path(__file__).resolve().parent.parent))
    lines = [l for l in r.stdout.splitlines() if l.strip()]
    assert len(lines) == 3, r.stdout
    for l in lines:
        assert json.loads(l)["jsonrpc"] == "2.0", l            # cada línea de stdout es una respuesta válida
    assert "RUIDO EN STDOUT" in r.stderr and "RUIDO EN STDOUT" not in r.stdout
    assert json.loads(lines[1])["result"]["isError"] is False
