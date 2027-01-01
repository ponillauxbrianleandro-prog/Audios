"""Servidor local de Kernel (Starlette): API REST + eventos en vivo (SSE) + interfaz web estática.

Seguridad (la app corre en la máquina del usuario y maneja sus archivos):
  · por defecto escucha SOLO en 127.0.0.1 y rechaza cualquier `Host` que no sea localhost (defensa contra «DNS rebinding»);
  · los pedidos que cambian algo exigen la cabecera `X-Kernel: 1` (un sitio ajeno no puede enviarla sin un permiso CORS que acá nunca se da) y, si traen `Origin`,
    tiene que ser el mismo sitio;
  · con `--lan` se escucha en la red local y TODO pedido exige la clave (cabecera `Authorization: Bearer`, cookie o `?token=` la primera vez);
  · `require_token` pide esa misma clave SIN abrir la red: es lo que usa la app de Android (otras apps del teléfono también llegan a 127.0.0.1, y sin la clave no pasan);
  · el cliente nunca manda rutas: solo identificadores y números; los archivos de salida se piden por nombre dentro de su proyecto;
  · subidas con tope (Ajustes), JSON con tope, imágenes decodificadas con límite de píxeles; las cápsulas importadas se leen como JSON (nada se ejecuta)."""
from __future__ import annotations

import asyncio
import json
import logging
import mimetypes
import re
import secrets
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit

from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, Response, StreamingResponse
from starlette.routing import Route

from .. import __version__
from ..core import paths
from ..core.errors import UserError
from . import academia, characters, ops, platforms, updates
from .jobs import JobError, Jobs
from .workspace import NAME_RX, Workspace, WorkspaceError

UI_DIR = Path(__file__).resolve().parent.parent / "ui"
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", "[::1]"}
MAX_JSON = 1 * 1024 * 1024
MAX_CAPSULE_JSON = 13 * 1024 * 1024
MAX_CORRECTION_JSON = 8 * 1024 * 1024            # una máscara pintada a mano (PNG en base64)
log = logging.getLogger("kernel")


def _host_only(host: str) -> str:
    host = (host or "").strip().lower()
    if host.startswith("["):
        return host.split("]")[0] + "]"
    return host.rsplit(":", 1)[0] if host.count(":") == 1 else host


def _qint(request, name: str, default: int, lo: int, hi: int) -> int:
    """Entero de la query con tope: un valor que no es número es un error del pedido (400), no un error interno."""
    raw = request.query_params.get(name)
    if raw is None or raw == "":
        return default
    try:
        v = int(raw)
    except ValueError:
        raise UserError(f"«{name}» tiene que ser un número entero") from None
    return max(lo, min(hi, v))


def _json(data, status=200):
    return JSONResponse(data, status_code=status, headers={"Cache-Control": "no-store"})


def _err(message: str, status: int = 400):
    return _json({"error": message}, status)


class Guard:
    """Middleware ASGI puro (no usa BaseHTTPMiddleware para no interferir con las respuestas en streaming)."""

    def __init__(self, app, ws: Workspace, lan: bool, require_token: bool = False):
        self.app, self.ws, self.lan = app, ws, lan
        self.need_token = bool(lan or require_token)       # en `lan` además se acepta cualquier Host; con `require_token` solo el local, pero igual hace falta la clave
        self._token = ws.token() if self.need_token else None

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers = {k.decode("latin1").lower(): v.decode("latin1") for k, v in scope["headers"]}
        host = _host_only(headers.get("host", ""))
        method, path = scope["method"], scope["path"]
        if not self.lan and host not in LOCAL_HOSTS:
            return await self._deny(send, 403, "Host no permitido: esta instancia de Kernel solo responde en localhost.")
        if self.need_token:
            ok, set_cookie = self._authorized(headers, scope)
            if not ok:
                if path == "/" or path.startswith("/ui") or path in ("/manifest.webmanifest", "/sw.js"):
                    return await self._deny(send, 401, "Falta la clave. Abrí la dirección con ?token=… (la ves en Ajustes o con `kernel token` en la PC).")
                return await self._deny(send, 401, "No autorizado.")
            if set_cookie and method == "GET" and path == "/":
                resp = RedirectResponse("/", status_code=303)
                resp.set_cookie("kernel_token", self._token, httponly=True, samesite="strict", max_age=60 * 60 * 24 * 365)
                return await resp(scope, receive, send)
        if method not in ("GET", "HEAD", "OPTIONS") and not (method == "POST" and path == "/share"):       # /share no cambia nada: solo explica (ver share_post)
            if headers.get("x-kernel") != "1":
                return await self._deny(send, 403, "Falta la cabecera X-Kernel.")
            origin = headers.get("origin")
            if origin and urlsplit(origin).netloc.lower() != headers.get("host", "").lower():
                return await self._deny(send, 403, "Origen no permitido.")
        if method == "OPTIONS":   # nunca se conceden permisos CORS
            return await self._deny(send, 405, "Sin CORS.")

        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                h = list(message.get("headers", []))
                h += [(b"x-content-type-options", b"nosniff"), (b"referrer-policy", b"no-referrer"), (b"x-frame-options", b"DENY"),
                      (b"content-security-policy", b"default-src 'self'; img-src 'self' data: blob:; style-src 'self'; script-src 'self'; connect-src 'self'; manifest-src 'self'; worker-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")]
                message["headers"] = h
            await send(message)
        return await self.app(scope, receive, send_wrapper)

    def _authorized(self, headers, scope):
        want = self._token
        same = lambda a, b: secrets.compare_digest(a.encode("utf-8"), b.encode("utf-8"))      # en bytes: con texto no ASCII compare_digest lanzaría TypeError
        auth = headers.get("authorization", "")
        if auth.lower().startswith("bearer ") and same(auth[7:].strip(), want):
            return True, False
        cookie = headers.get("cookie", "")
        for part in cookie.split(";"):
            k, _, v = part.strip().partition("=")
            if k == "kernel_token" and same(v, want):
                return True, False
        q = parse_qs(scope.get("query_string", b"").decode("latin1"))
        if "token" in q and same(q["token"][0], want):
            return True, True
        return False, False

    @staticmethod
    async def _deny(send, status, message):
        await _raw_json(send, status, message)


async def _raw_json(send, status, message):
    body = json.dumps({"error": message}, ensure_ascii=False).encode()
    await send({"type": "http.response.start", "status": status, "headers": [(b"content-type", b"application/json; charset=utf-8"), (b"content-length", str(len(body)).encode()),
                                                                            (b"cache-control", b"no-store")]})
    await send({"type": "http.response.body", "body": body})


MAX_TEXTO_JSON = 12 * 1024 * 1024       # un pedido «todo en uno» de cientos de miles de palabras


async def _body_json(request: Request, limit=MAX_JSON):
    raw = bytearray()
    async for chunk in request.stream():
        raw += chunk
        if len(raw) > limit:
            raise WorkspaceError("el pedido es demasiado grande")
    if not raw:
        return {}
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as e:
        raise WorkspaceError("el cuerpo no es JSON válido") from e
    return data


def create_app(ws: Workspace | None = None, jobs: Jobs | None = None, *, lan: bool = False, require_token: bool = False, link_fetcher=None) -> Starlette:
    """`link_fetcher`: SOLO para pruebas (cómo se baja la imagen de un enlace); por defecto el cliente seguro de research/webimage.py, que rechaza las redes internas.
    `require_token`: exige la clave en todos los pedidos aunque no se escuche en la red local (app de Android: ver kernel_ai/android.py)."""
    ws = ws or Workspace()
    jobs = jobs or Jobs(ws, ops.RUNNERS)

    # ------------------------------------------------------------------ manejo común
    def guarded(fn):
        async def handler(request: Request):
            try:
                return await fn(request)
            except UserError as e:
                return _err(str(e), 400)
            except KeyError as e:
                return _err(str(e).strip("'\""), 404)
            except FileNotFoundError:
                return _err("no existe", 404)
            except Exception as e:   # noqa: BLE001 — nunca se filtra un traceback al navegador
                log.exception("error en %s %s", request.method, request.url.path)
                return _err(f"Error interno ({type(e).__name__}). Está registrado en el log.", 500)
        return handler

    def ds_name(request: Request) -> str:
        name = request.path_params["ds"]
        if not NAME_RX.match(name):
            raise WorkspaceError("nombre de conjunto inválido")
        return name

    # ------------------------------------------------------------------ estado y ajustes
    caps_cache: dict = {}

    async def status(request):
        s = ws.settings()
        if "caps" not in caps_cache:       # el diagnóstico de la máquina no cambia mientras corre el servidor: se calcula una vez
            caps_cache["caps"] = (await run_in_threadpool(ops.doctor))["capabilities"]
        return _json({"app": "kernel", "version": __version__, "schema_version": ws.info()["schema_version"], "lang": s["lang"], "lan": s["lan"], "lan_active": lan,
                      "capabilities": caps_cache["caps"], "jobs_running": len(jobs.list(5, "running")), "time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})

    async def shutdown(request):
        """Cierra el servidor con orden (los trabajos en curso quedan «interrumpidos» y se retoma la cola al volver). Lo usa `kernel stop` y el botón «Cerrar Kernel»."""
        server = getattr(request.app.state, "server", None)
        if server is None:
            return _err("Este servidor no se puede cerrar desde acá.", 501)
        threading.Timer(0.3, lambda: setattr(server, "should_exit", True)).start()
        return _json({"ok": True, "message": "Kernel se está cerrando."})

    async def update_info(request):
        return _json(updates.local())

    async def update_check(request):
        try:
            return _json(await run_in_threadpool(updates.check))
        except updates.UpdateError as e:
            return _err(str(e), 502)

    async def doctor(request):
        return _json(await run_in_threadpool(ops.doctor, ws))

    async def capabilities(request):
        return _json(await run_in_threadpool(ops.capabilities, ws))

    async def settings_get(request):
        return _json(ws.settings())

    async def settings_put(request):
        return _json(ws.update_settings(await _body_json(request)))

    async def token_get(request):
        if lan or require_token:   # ya autenticado por el Guard; en modo local la clave solo hace falta para abrir el acceso desde otro dispositivo
            return _json({"token": ws.token()})
        return _json({"token": ws.token(), "note": "Solo hace falta si activás el acceso por red local."})

    # ------------------------------------------------------------------ plataforma
    async def platform_questions(request):
        lang = request.query_params.get("lang", "es")
        answers = {k: v for k, v in request.query_params.items() if k not in ("lang",)}
        return _json({"questions": platforms.questions(lang, answers)})

    async def platform_plan(request):
        body = await _body_json(request)
        return _json(ops.platform_plan(body.get("answers", {}), body.get("lang", ws.settings()["lang"])))

    # ------------------------------------------------------------------ conjuntos y referencias
    async def datasets_list(request):
        return _json({"datasets": await run_in_threadpool(ws.datasets)})

    async def datasets_create(request):
        name = (await _body_json(request)).get("name", "")
        if not isinstance(name, str) or not NAME_RX.match(name):
            raise WorkspaceError("nombre de conjunto inválido (letras, números, - y _; hasta 40 caracteres)")
        await run_in_threadpool(ws.dataset, name)
        return _json({"name": name, "count": len(ws.dataset(name))}, 201)

    async def items_list(request):
        store = ws.dataset(ds_name(request))
        items = await run_in_threadpool(store.items)
        return _json({"items": [ops.item_json(i) for i in items]})

    async def items_add(request):
        limit = ws.settings()["max_upload_mb"] * 1024 * 1024
        raw = bytearray()
        async for chunk in request.stream():
            raw += chunk
            if len(raw) > limit:
                return _err(f"el archivo pesa más de {ws.settings()['max_upload_mb']} MB (límite configurable en Ajustes)", 413)
        h = request.headers
        from urllib.parse import unquote
        res = await run_in_threadpool(ops.add_reference, ws, ds_name(request), bytes(raw), filename=unquote(h.get("x-filename", "")), origin=unquote(h.get("x-origin", "user")),
                                      license=unquote(h.get("x-license", "propia")), note=unquote(h.get("x-note", "")), tags=[t for t in unquote(h.get("x-tags", "")).split(",") if t.strip()])
        return _json(res, 201 if res["new"] else 200)

    async def items_add_url(request):
        body = await _body_json(request)
        tags = body.get("tags", [])
        if not isinstance(body.get("url"), str) or not isinstance(tags, list) or not all(isinstance(t, str) for t in tags):
            raise WorkspaceError("pasá el enlace en `url` (texto) y las etiquetas, si hay, como lista")
        res = await run_in_threadpool(lambda: ops.add_reference_from_url(
            ws, ds_name(request), body["url"], license=str(body.get("license") or "sin verificar")[:60], note=str(body.get("note") or "")[:300], tags=tags,
            author=str(body.get("author") or "")[:300], fetch=link_fetcher))
        return _json(res, 201 if res["new"] else 200)

    async def share_get(request):
        """`/share?url=…&text=…&title=…` (un marcador o «compartir» sin service worker): se reduce a los enlaces http(s) y se abre la app, que los agrega como referencias."""
        q = request.query_params
        texto = " ".join(q.get(k, "")[:2048] for k in ("url", "text", "title"))
        links = list(dict.fromkeys(re.findall(r"https?://[^\s<>\"']+", texto)))[:20]
        return RedirectResponse("/" + (("?" + urlencode({"share_links": " ".join(links)})) if links else "") + "#/produce", status_code=303)

    async def share_post(request):
        """Un POST /share que llegó al servidor es que el service worker todavía no estaba activo: no se lee nada ni se guarda nada, solo se explica qué hacer."""
        html = ("<!doctype html><html lang=\"es\"><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\"><title>Kernel</title>"
                "<body style=\"font:16px system-ui;margin:2rem auto;max-width:32rem;padding:0 1rem\"><h1>Todavía no se pudo recibir lo compartido</h1>"
                "<p>Para recibir imágenes desde «Compartir», Kernel tiene que estar instalado como app y haberse abierto al menos una vez en este teléfono.</p>"
                "<p><a href=\"/\">Abrir Kernel</a> y después volvé a compartir la imagen. Mientras tanto podés agregarla soltándola en «Referencias» o pegando su enlace.</p></body></html>")
        return HTMLResponse(html, headers={"Cache-Control": "no-store"})

    async def examples_info(request):
        return _json(ops.examples_info())

    async def examples_add(request):
        return _json(await run_in_threadpool(ops.add_examples, ws, ds_name(request)), 201)

    async def item_patch(request):
        return _json(await run_in_threadpool(ops.update_item, ws, ds_name(request), int(request.path_params["seq"]), await _body_json(request)))

    async def item_delete(request):
        ok = await run_in_threadpool(ops.remove_item, ws, ds_name(request), int(request.path_params["seq"]))
        return _json({"removed": ok}, 200 if ok else 404)

    async def item_image(request):
        side = _qint(request, "side", 256, 16, 1024)
        png = await run_in_threadpool(ops.thumbnail, ws, ds_name(request), int(request.path_params["seq"]), side)
        return Response(png, media_type="image/png", headers={"Cache-Control": "private, max-age=3600"})

    async def resolve(request):
        store = ws.dataset(ds_name(request))
        text = request.query_params.get("text", "")[:300]
        seq = await run_in_threadpool(store.resolve, text)
        return _json({"seq": seq})

    # ------------------------------------------------------------------ estilos
    async def capsules_list(request):
        return _json({"capsules": await run_in_threadpool(ws.capsules)})

    async def capsule_get(request):
        return _json(await run_in_threadpool(ops.capsule_detail, ws, request.path_params["cid"]))

    async def capsule_delete(request):
        ok = await run_in_threadpool(ws.capsule_delete, request.path_params["cid"])
        return _json({"removed": ok}, 200 if ok else 404)

    async def capsule_export(request):
        cid = request.path_params["cid"]
        text = await run_in_threadpool(ops.capsule_export_text, ws, cid)
        cap = await run_in_threadpool(ws.capsule_get, cid)
        fname = f"estilo-{ops._slug(cap.name, 'estilo')}.kernel-style.txt"
        if request.query_params.get("format") == "json":
            return _json({"name": cap.name, "text": text})
        return Response(text, media_type="text/plain; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="{fname}"'})

    async def capsule_import(request):
        body = await _body_json(request, MAX_CAPSULE_JSON)
        return _json(await run_in_threadpool(ops.capsule_import_text, ws, body.get("text", "")), 201)

    async def capsule_blend(request):
        body = await _body_json(request)
        return _json(await run_in_threadpool(ops.capsule_blend, ws, body.get("parts"), body.get("name")), 201)

    # ------------------------------------------------------------------ proyectos
    async def projects_list(request):
        return _json({"projects": await run_in_threadpool(ws.projects)})

    async def projects_create(request):
        body = await _body_json(request)
        return _json(await run_in_threadpool(lambda: ws.project_create(body.pop("name", ""), **body)), 201)

    async def project_get(request):
        return _json(await run_in_threadpool(ws.project_get, request.path_params["pid"]))

    async def project_put(request):
        return _json(await run_in_threadpool(ws.project_update, request.path_params["pid"], await _body_json(request)))

    async def project_delete(request):
        ok = await run_in_threadpool(ws.project_delete, request.path_params["pid"])
        return _json({"removed": ok}, 200 if ok else 404)

    async def output_get(request):
        f = await run_in_threadpool(ws.output_file, request.path_params["pid"], request.path_params["name"])
        ctype = mimetypes.guess_type(f.name)[0] or "application/octet-stream"
        inline = ctype.startswith("image/")
        return FileResponse(f, media_type=ctype, headers={"Content-Disposition": f'{"inline" if inline else "attachment"}; filename="{f.name}"', "Cache-Control": "private, max-age=60"})

    # ------------------------------------------------------------------ Academia
    async def academia_memoria(request):
        return _json(await run_in_threadpool(academia.memoria, request.query_params.get("q", "")))

    async def academia_mejora(request):
        cambios = await _body_json(request) if request.method == "POST" else None
        if cambios is not None and not isinstance(cambios, dict):
            raise WorkspaceError("se esperaba un objeto")
        return _json(await run_in_threadpool(academia.mejora_estado, cambios))

    async def academia_list(request):
        return _json(await run_in_threadpool(academia.listar))

    async def academia_get(request):
        return _json(await run_in_threadpool(academia.detalle, request.path_params["corrida"]))

    async def academia_subir(request):
        from urllib.parse import unquote
        limite = ws.settings()["max_upload_mb"] * 1024 * 1024
        datos = bytearray()
        async for chunk in request.stream():
            datos += chunk
            if len(datos) > limite:
                return _err(f"la imagen pesa más de {ws.settings()['max_upload_mb']} MB", 413)
        return _json(await run_in_threadpool(academia.subir, bytes(datos), unquote(request.headers.get("x-filename", ""))), 201)

    async def academia_archivo(request):
        ruta, tipo = await run_in_threadpool(academia.archivo, request.path_params["corrida"], request.path_params["path"])
        adjunto = request.query_params.get("download") == "1" or not tipo.startswith(("image/", "video/", "application/json", "text/"))
        return FileResponse(ruta, media_type=tipo, headers={"Content-Disposition": f'{"attachment" if adjunto else "inline"}; filename="{ruta.name}"',
                                                            "Cache-Control": "private, max-age=60"})

    async def academia_zip(request):
        corrida = request.path_params["corrida"]
        datos = await run_in_threadpool(academia.empaquetar, corrida)
        return Response(datos, media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="{corrida}.zip"'})

    async def words(request):
        from ..lengua import servicio as lengua

        try:
            if request.method == "GET":
                w = request.query_params.get("w")
                return _json(await run_in_threadpool(lengua.consultar, w) if w else await run_in_threadpool(lengua.estado))
            b = await _body_json(request)
            if request.path_params.get("accion") == "correct":
                return _json(await run_in_threadpool(lengua.corregir, b.get("word"), b.get("meaning"), b.get("lang", "es"), b.get("class", "")))
            return _json(await run_in_threadpool(lengua.aprender, b.get("words"), b.get("lang", "es")))
        except ValueError as e:
            return _err(str(e), 400)

    async def juegos_ruta(request):
        from urllib.parse import unquote

        from . import juegos

        gid, accion = request.path_params.get("gid"), request.path_params.get("accion")
        try:
            if gid is None:
                if request.method == "GET":
                    return _json(await run_in_threadpool(juegos.listar))
                return _json(await run_in_threadpool(juegos.crear, await _body_json(request)), 201)
            if "revision" in request.path_params:
                ruta = await run_in_threadpool(juegos.descarga, gid, request.path_params["revision"])
                return FileResponse(ruta, media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="{ruta.name}"'})
            if "imagen" in request.path_params:
                return FileResponse(await run_in_threadpool(juegos.imagen_hoja, gid, request.path_params["imagen"]), media_type="image/png")
            if "numero" in request.path_params:
                ruta, tipo = await run_in_threadpool(juegos.archivo, gid, request.path_params["numero"])
                return FileResponse(ruta, media_type=tipo, headers={"Content-Disposition": f'{"inline" if tipo.startswith("image/") and "svg" not in tipo else "attachment"}; filename="{ruta.name}"'})
            if accion == "file":
                datos = bytearray()
                async for parte in request.stream():
                    datos += parte
                    if len(datos) > 64 * 1024 * 1024:
                        return _err("el archivo pesa más de 64 MB", 413)
                return _json(await run_in_threadpool(juegos.adjuntar, gid, unquote(request.headers.get("x-filename", "archivo")), bytes(datos)), 201)
            if accion:
                return _json(await run_in_threadpool(juegos.actuar, gid, accion, await _body_json(request, MAX_TEXTO_JSON if accion in ("say", "block", "all") else 1024 * 1024)))
            return _json(await run_in_threadpool(juegos.ver, gid, request.query_params.get("lang", "es")))
        except ValueError as e:
            return _err(str(e), 400)

    async def sistema_ruta(request):
        from . import sistema
        if request.method == "GET":
            return _json(await run_in_threadpool(sistema.listar))
        return _json(await run_in_threadpool(sistema.actuar, request.path_params["accion"], await _body_json(request, MAX_TEXTO_JSON)))

    async def parse_req(request):
        body = await _body_json(request)
        return _json(await run_in_threadpool(ops.parse_request, ws, body.get("text", ""), body.get("dataset", "default")))

    # ------------------------------------------------------------------ trabajos y eventos
    async def jobs_list(request):
        return _json({"jobs": await run_in_threadpool(jobs.list, _qint(request, "limit", 50, 1, 200), request.query_params.get("status") or None)})

    async def jobs_submit(request):
        body = await _body_json(request)
        job = await run_in_threadpool(jobs.submit, body.get("kind", ""), body.get("params") or {}, body.get("title", "") or "")
        return _json(job, 202)

    async def job_get(request):
        return _json(await run_in_threadpool(jobs.get, request.path_params["jid"]))

    async def job_cancel(request):
        return _json(await run_in_threadpool(jobs.cancel, request.path_params["jid"]))

    async def events(request):
        q = jobs.subscribe()

        async def gen():
            try:
                yield "retry: 3000\n\n"
                last = time.monotonic()
                while True:
                    try:
                        job = await asyncio.get_running_loop().run_in_executor(None, lambda: q.get(timeout=1.0))
                    except Exception:   # noqa: BLE001 — vacío: sigue esperando y manda un latido cada 15 s
                        if time.monotonic() - last > 15:
                            yield ": latido\n\n"
                            last = time.monotonic()
                        continue
                    last = time.monotonic()
                    slim = {k: v for k, v in job.items() if k not in ("log", "params")}
                    yield f"event: job\ndata: {json.dumps(slim, ensure_ascii=False)}\n\n"
            finally:
                jobs.unsubscribe(q)
        return StreamingResponse(gen(), media_type="text/event-stream", headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})

    # ------------------------------------------------------------------ personajes y escenarios
    async def characters_list(request):
        return _json(await run_in_threadpool(characters.overview, ws))

    async def characters_create(request):
        return _json(await run_in_threadpool(characters.create, ws, await _body_json(request)), 201)

    async def character_get(request):
        return _json(await run_in_threadpool(characters.detail, ws, request.path_params["cid"]))

    async def character_put(request):
        return _json(await run_in_threadpool(characters.update, ws, request.path_params["cid"], await _body_json(request)))

    async def character_delete(request):
        ok = await run_in_threadpool(characters.delete, ws, request.path_params["cid"])
        return _json({"removed": ok}, 200 if ok else 404)

    async def character_image_add(request):
        """Una imagen, o un video/animación compartido (se reconoce por los primeros bytes): todo va a un archivo temporal, no a memoria. Del video se sacan cuadros."""
        import os
        import tempfile

        from ..research import video as video_mod
        from urllib.parse import unquote
        img_limit = ws.settings()["max_upload_mb"] * 1024 * 1024
        vid_limit = max(ws.settings()["max_upload_mb"], characters.VIDEO_MIN_MB) * 1024 * 1024
        fd, tmp = tempfile.mkstemp(prefix="kernel_up_", dir=str(ws.home))
        size = 0
        try:
            with os.fdopen(fd, "wb") as f:
                async for chunk in request.stream():
                    size += len(chunk)
                    if size > vid_limit:
                        return _err(f"el archivo pesa más de {vid_limit // (1024 * 1024)} MB", 413)
                    f.write(chunk)
            h = request.headers
            name = unquote(h.get("x-filename", ""))
            kind = await run_in_threadpool(video_mod.classify_file, tmp)
            if kind:
                res = await run_in_threadpool(lambda: characters.add_video(ws, request.path_params["cid"], tmp, filename=name))
                return _json(res, 201 if res["added"] else 200)
            if size > img_limit:
                return _err(f"el archivo pesa más de {ws.settings()['max_upload_mb']} MB (límite configurable en Ajustes)", 413)
            with open(tmp, "rb") as f:
                raw = f.read()
            res = await run_in_threadpool(lambda: characters.add_image(ws, request.path_params["cid"], raw, filename=name, origin=unquote(h.get("x-origin", "user"))))
            return _json(res, 201 if res["new"] else 200)
        finally:
            try:
                os.unlink(tmp)
            except OSError:
                pass

    async def character_image(request):
        side = _qint(request, "side", 256, 32, 2048)
        png = await run_in_threadpool(characters.thumbnail, ws, request.path_params["cid"], int(request.path_params["seq"]), side)
        return Response(png, media_type="image/png", headers={"Cache-Control": "private, max-age=3600"})

    async def character_image_delete(request):
        await run_in_threadpool(characters.remove_image, ws, request.path_params["cid"], int(request.path_params["seq"]))
        return _json({"removed": True})

    async def character_analysis(request):
        return _json(await run_in_threadpool(characters.analysis, ws, request.path_params["cid"], int(request.path_params["seq"])))

    async def character_mask(request):
        png = await run_in_threadpool(characters.mask_png, ws, request.path_params["cid"], int(request.path_params["seq"]))
        return Response(png, media_type="image/png", headers={"Cache-Control": "no-store"})

    async def character_corrections(request):
        body = await _body_json(request, MAX_CORRECTION_JSON)
        return _json(await run_in_threadpool(characters.corrections, ws, request.path_params["cid"], int(request.path_params["seq"]), body))

    async def character_run(request):
        return _json(await run_in_threadpool(characters.run, ws, request.path_params["cid"], request.path_params["rid"]))

    async def character_run_file(request):
        path, ctype = await run_in_threadpool(characters.run_file, ws, request.path_params["cid"], request.path_params["rid"], request.path_params["path"])
        download = request.query_params.get("download") == "1" or not (ctype.startswith("image/") or ctype == "application/json")
        return FileResponse(path, media_type=ctype, headers={"Content-Disposition": f'{"attachment" if download else "inline"}; filename="{path.name}"',
                                                            "Cache-Control": "private, max-age=3600"})

    async def styles_measured(request):
        return _json(await run_in_threadpool(characters.styles_measured, ws))

    async def character_replica(request):
        return _json(await run_in_threadpool(characters.replica_info, ws, request.path_params["cid"], int(request.path_params["seq"])))

    async def character_replica_file(request):
        path, ctype = await run_in_threadpool(characters.replica_file, ws, request.path_params["cid"], int(request.path_params["seq"]), request.path_params["name"])
        return FileResponse(path, media_type=ctype, headers={"Content-Disposition": f'inline; filename="{path.name}"', "Cache-Control": "no-store"})

    async def order_parse(request):
        return _json(await run_in_threadpool(characters.parse_order, await _body_json(request)))

    async def research_cached(request):
        from ..game import design
        rep = await run_in_threadpool(ops.cached_research, ws)
        if rep is None:
            return _json({"brief": None})
        return _json({"brief": design.brief(rep)})

    async def research_reject(request):
        from ..research import investigate as INV
        body = await _body_json(request)
        url = str(body.get("page_url") or "")[:2000]
        if not url.startswith("https://"):
            return _json({"error": "Falta el enlace (https) del resultado a rechazar."}, 400)
        return _json({"rechazados": len(await run_in_threadpool(INV.rechazar, ws.home, url))})

    async def scenes_list(request):
        from . import escenas
        return _json(await run_in_threadpool(escenas.listar, ws.home))

    async def scene_file(request):
        from . import escenas
        path, ctype = await run_in_threadpool(escenas.archivo, ws.home, request.path_params["run"], request.path_params["name"])
        return FileResponse(path, media_type=ctype, headers={"Content-Disposition": f'inline; filename="{path.name}"', "Cache-Control": "no-store"})

    # ------------------------------------------------------------------ interfaz estática
    async def index(request):
        return FileResponse(UI_DIR / "index.html", media_type="text/html; charset=utf-8", headers={"Cache-Control": "no-cache"})

    async def ui_file(request):
        rel = request.path_params["path"]
        f = (UI_DIR / rel).resolve()
        if UI_DIR.resolve() not in f.parents or not f.is_file():
            return _err("no existe", 404)
        ctype = mimetypes.guess_type(f.name)[0] or "application/octet-stream"
        return FileResponse(f, media_type=ctype, headers={"Cache-Control": "no-cache"})

    async def root_file(request):
        f = UI_DIR / request.url.path.lstrip("/")
        if not f.is_file():
            return _err("no existe", 404)
        return FileResponse(f, media_type=mimetypes.guess_type(f.name)[0] or "application/octet-stream", headers={"Cache-Control": "no-cache"})

    async def report_make(request):
        """«Enviar informe» en la PC: arma el zip (sin tus imágenes ni la clave) en ~/.kernel/reports y devuelve cómo bajarlo."""
        from .. import report
        res = await run_in_threadpool(report.build_in_reports_folder, "PC · " + __import__("platform").platform())
        return _json({"name": res["name"], "bytes": res["bytes"], "entries": res["entries"], "url": f"/api/report/{res['name']}"}, 201)

    async def report_get(request):
        name = request.path_params["name"]
        f = paths.home() / "reports" / name
        if not re.fullmatch(r"informe-\d{8}-\d{6}\.zip", name) or not f.is_file():
            return _err("ese informe no existe", 404)
        return FileResponse(f, media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="{name}"', "Cache-Control": "no-store"})

    G = guarded
    routes = [
        Route("/", index), Route("/ui/{path:path}", ui_file), Route("/manifest.webmanifest", root_file), Route("/sw.js", root_file),
        Route("/api/status", G(status)), Route("/api/doctor", G(doctor)), Route("/api/capabilities", G(capabilities)),
        Route("/api/update", G(update_info), methods=["GET"]), Route("/api/update/check", G(update_check), methods=["POST"]), Route("/api/settings", G(settings_get), methods=["GET"]), Route("/api/settings", G(settings_put), methods=["PUT"]),
        Route("/api/token", G(token_get)), Route("/api/shutdown", G(shutdown), methods=["POST"]),
        Route("/api/report", G(report_make), methods=["POST"]), Route("/api/report/{name}", G(report_get), methods=["GET"]),
        Route("/api/platform/questions", G(platform_questions)), Route("/api/platform/plan", G(platform_plan), methods=["POST"]),
        Route("/api/datasets", G(datasets_list), methods=["GET"]), Route("/api/datasets", G(datasets_create), methods=["POST"]),
        Route("/api/datasets/{ds}/items", G(items_list), methods=["GET"]), Route("/api/datasets/{ds}/items", G(items_add), methods=["POST"]),
        Route("/api/datasets/{ds}/items/url", G(items_add_url), methods=["POST"]), Route("/api/examples", G(examples_info), methods=["GET"]),
        Route("/api/datasets/{ds}/examples", G(examples_add), methods=["POST"]), Route("/share", G(share_get), methods=["GET"]), Route("/share", G(share_post), methods=["POST"]),
        Route("/api/datasets/{ds}/items/{seq:int}", G(item_patch), methods=["PATCH"]), Route("/api/datasets/{ds}/items/{seq:int}", G(item_delete), methods=["DELETE"]),
        Route("/api/datasets/{ds}/items/{seq:int}/image", G(item_image)), Route("/api/datasets/{ds}/resolve", G(resolve)),
        Route("/api/capsules", G(capsules_list)), Route("/api/capsules/import", G(capsule_import), methods=["POST"]), Route("/api/capsules/blend", G(capsule_blend), methods=["POST"]),
        Route("/api/capsules/{cid}", G(capsule_get), methods=["GET"]), Route("/api/capsules/{cid}", G(capsule_delete), methods=["DELETE"]), Route("/api/capsules/{cid}/export", G(capsule_export)),
        Route("/api/projects", G(projects_list), methods=["GET"]), Route("/api/projects", G(projects_create), methods=["POST"]),
        Route("/api/projects/{pid}", G(project_get), methods=["GET"]), Route("/api/projects/{pid}", G(project_put), methods=["PUT"]), Route("/api/projects/{pid}", G(project_delete), methods=["DELETE"]),
        Route("/api/projects/{pid}/outputs/{name}", G(output_get)),
        Route("/api/academia", G(academia_list)), Route("/api/academia/referencia", G(academia_subir), methods=["POST"]),
        Route("/api/academia/memoria", G(academia_memoria)), Route("/api/academia/mejora", G(academia_mejora), methods=["GET", "POST"]),
        Route("/api/academia/{corrida}", G(academia_get)), Route("/api/academia/{corrida}/zip", G(academia_zip)),
        Route("/api/academia/{corrida}/archivo/{path:path}", G(academia_archivo)),
        Route("/api/games", G(juegos_ruta), methods=["GET", "POST"]), Route("/api/games/{gid}", G(juegos_ruta), methods=["GET"]),
        Route("/api/games/{gid}/files/{numero:int}", G(juegos_ruta), methods=["GET"]), Route("/api/games/{gid}/hoja/{imagen}", G(juegos_ruta), methods=["GET"]), Route("/api/games/{gid}/download/{revision:int}", G(juegos_ruta), methods=["GET"]), Route("/api/games/{gid}/{accion}", G(juegos_ruta), methods=["POST"]),
        Route("/api/system", G(sistema_ruta), methods=["GET"]), Route("/api/system/{accion}", G(sistema_ruta), methods=["POST"]),
        Route("/api/parse", G(parse_req), methods=["POST"]), Route("/api/words", G(words), methods=["GET"]),
        Route("/api/words/{accion:str}", G(words), methods=["POST"]), Route("/api/orders", G(order_parse), methods=["POST"]),
        Route("/api/characters", G(characters_list), methods=["GET"]), Route("/api/characters", G(characters_create), methods=["POST"]),
        Route("/api/characters/{cid}", G(character_get), methods=["GET"]), Route("/api/characters/{cid}", G(character_put), methods=["PUT"]),
        Route("/api/characters/{cid}", G(character_delete), methods=["DELETE"]),
        Route("/api/characters/{cid}/images", G(character_image_add), methods=["POST"]),
        Route("/api/characters/{cid}/images/{seq:int}", G(character_image), methods=["GET"]),
        Route("/api/characters/{cid}/images/{seq:int}", G(character_image_delete), methods=["DELETE"]),
        Route("/api/characters/{cid}/images/{seq:int}/analysis", G(character_analysis)),
        Route("/api/characters/{cid}/images/{seq:int}/mask", G(character_mask)),
        Route("/api/styles/measured", G(styles_measured)),
        Route("/api/characters/{cid}/images/{seq:int}/replica", G(character_replica)),
        Route("/api/characters/{cid}/images/{seq:int}/replica/{name}", G(character_replica_file)),
        Route("/api/characters/{cid}/images/{seq:int}/corrections", G(character_corrections), methods=["PUT"]),
        Route("/api/characters/{cid}/runs/{rid}", G(character_run)),
        Route("/api/characters/{cid}/runs/{rid}/files/{path:path}", G(character_run_file)),
        Route("/api/jobs", G(jobs_list), methods=["GET"]), Route("/api/jobs", G(jobs_submit), methods=["POST"]),
        Route("/api/jobs/{jid}", G(job_get), methods=["GET"]), Route("/api/jobs/{jid}/cancel", G(job_cancel), methods=["POST"]),
        Route("/api/events", events), Route("/api/research/roblox", G(research_cached)),
        Route("/api/research/reject", G(research_reject), methods=["POST"]),
        Route("/api/scenes", G(scenes_list)), Route("/api/scenes/files/{run}/{name}", G(scene_file)),
    ]

    @asynccontextmanager
    async def lifespan(app):
        from ..academia.mejora import Continua
        continua = Continua(lambda: bool(jobs.list(1, "running") or jobs.list(1, "queued")))
        jobs.start()
        continua.empezar()
        try:
            yield
        finally:
            continua.parar()
            jobs.stop()

    app = Starlette(routes=routes, lifespan=lifespan)
    app.add_middleware(Guard, ws=ws, lan=lan, require_token=require_token)
    app.state.ws, app.state.jobs, app.state.lan, app.state.require_token = ws, jobs, lan, require_token
    return app


def bound_port(server, default: int = 0) -> int:
    """El puerto en el que escucha de verdad un `uvicorn.Server` ya iniciado (sirve cuando se pidió el 0 y lo elige el sistema)."""
    try:
        return int(server.servers[0].sockets[0].getsockname()[1])
    except (AttributeError, IndexError, OSError, TypeError):
        return default


def serve(host: str | None = None, port: int | None = None, *, lan: bool = False, require_token: bool = False, ws: Workspace | None = None, log_level: str = "warning", on_start=None):
    """Arranca el servidor (bloquea hasta cerrarlo). `on_start(host, port)` se llama cuando ya acepta conexiones (con el puerto real si se pidió el 0)."""
    import uvicorn
    ws = ws or Workspace()
    s = ws.settings()
    port = s["port"] if port is None else port
    host = host or ("0.0.0.0" if lan else "127.0.0.1")
    app = create_app(ws, lan=lan, require_token=require_token)
    logging.basicConfig(filename=str(paths.sub("logs") / "server.log"), level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    server = uvicorn.Server(uvicorn.Config(app, host=host, port=port, log_level=log_level))
    app.state.server = server
    if on_start:
        def _watch():
            while not server.started and not server.should_exit:
                time.sleep(0.05)
            if server.started:
                on_start(host, bound_port(server, port))
        threading.Thread(target=_watch, daemon=True).start()
    server.run()
