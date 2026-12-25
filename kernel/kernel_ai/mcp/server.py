"""Servidor MCP de Kernel: para que Claude (o cualquier cliente MCP) se conecte a ESTA instalación y la use, la mejore y la actualice sin tocar los datos de la persona.

Transporte: stdio (JSON-RPC 2.0, un mensaje por línea). Sin dependencias: solo la biblioteca estándar + el propio Kernel.
Se agrega al cliente así (ejemplo para Claude Code):   claude mcp add kernel -- kernel mcp
                                                   o:   claude mcp add kernel -- python -m kernel_ai.mcp.server

Qué expone: las MISMAS operaciones que la interfaz web y la línea de comandos (server/ops.py). Lo lento (aprender, pintar, generar un juego) corre en la
cola de trabajos compartida con la aplicación: la herramienta espera un rato y, si no terminó, devuelve el id para consultar con `kernel_job`.

Lo que NO expone a propósito: borrar referencias, estilos o proyectos. Esas decisiones son de la persona (en la interfaz); acá solo se crea y se lee.
Los datos de la persona no salen de la máquina: ninguna herramienta los manda a un servicio externo (la investigación en línea solo LEE fuentes abiertas)."""
from __future__ import annotations

import base64
import io
import json
import sys
import time
import traceback
from pathlib import Path

from .. import SCHEMA_VERSION, __version__
from ..core import jsonio, paths
from ..core.errors import UserError

PROTOCOL_VERSIONS = ("2025-06-18", "2025-03-26", "2024-11-05")
MAX_IMAGE_BYTES = 25 * 1024 * 1024
MAX_TEXT_BYTES = 13 * 1024 * 1024
DEFAULT_WAIT = 40.0
MAX_WAIT = 600.0

INSTRUCTIONS = """Kernel es una IA local que aprende estilos de arte de imágenes de referencia y los recrea con trazos de pincel, píxeles y 3D (no usa modelos generativos de imagen).
Flujo típico: kernel_status → kernel_add_reference (imágenes numeradas por orden de llegada: «imagen 1», «imagen 2»…) → kernel_fit_style (aprende un estilo) →
kernel_paint (pinta lo que describas), kernel_generate_roblox_game (proyecto Rojo verificado) o kernel_generate_godot_game (proyecto de Godot 2D/3D/híbrido verificado). Las tareas largas devuelven un id: consultalo con kernel_job.
Los datos de la persona viven en ~/.kernel (o KERNEL_HOME) y no se borran al actualizar; antes de cambiar código de Kernel usá kernel_backup, y después kernel_migrate.
No se pueden borrar referencias, estilos ni proyectos desde acá: eso lo decide la persona en la aplicación.
Personajes y escenarios («Mis personajes»): kernel_character_create → kernel_character_add_image (varias, de distintas poses) → kernel_character_train
(acepta pedidos en palabras: «en 3D, brazo de metal, mojado, corriendo») → rehace la imagen desde cero con su procedimiento, otra pose y una animación.
Si la computadora tiene Blender: kernel_character_render hace el render realista del modelo 3D (o pedilo con «render» en el texto del entrenamiento)."""


# ======================================================================================= esquemas
def S(type_, desc="", **kw) -> dict:
    return {"type": type_, "description": desc, **kw}


def obj(props: dict | None = None, required: list | None = None) -> dict:
    return {"type": "object", "properties": props or {}, "required": required or [], "additionalProperties": False}


DS = S("string", "Nombre del conjunto de referencias (por defecto «default»).")
PROJECT = S("string", "Id de un proyecto (p_xxxxxxxx) para guardar la salida en él.")
CAPSULE = S("string", "Id del estilo (cápsula) a usar.")
WAIT = S("number", f"Segundos que esperar el resultado (por defecto {DEFAULT_WAIT:g}); si no termina devuelve el id del trabajo.", minimum=0, maximum=MAX_WAIT)
TOOLS: dict = {}


def tool(name: str, description: str, schema: dict | None = None, *, readonly: bool = False, openworld: bool = False, idempotent: bool = False):
    def deco(fn):
        TOOLS[name] = {"name": name, "description": description, "inputSchema": schema or obj(), "fn": fn,
                       "annotations": {"readOnlyHint": readonly, "destructiveHint": False, "idempotentHint": idempotent or readonly, "openWorldHint": openworld}}
        return fn
    return deco


# ======================================================================================= validación mínima de argumentos
def _validate(args, schema: dict, where="argumentos"):
    if not isinstance(args, dict):
        raise UserError(f"{where}: tiene que ser un objeto")
    props = schema.get("properties", {})
    for k in schema.get("required", []):
        if k not in args:
            raise UserError(f"falta «{k}»")
    for k, v in args.items():
        if k not in props:
            raise UserError(f"argumento desconocido: «{k}» (los que acepta: {', '.join(props) or 'ninguno'})")
        p = props[k]
        t = p.get("type")
        ok = {"string": isinstance(v, str), "integer": isinstance(v, int) and not isinstance(v, bool), "number": isinstance(v, (int, float)) and not isinstance(v, bool),
              "boolean": isinstance(v, bool), "array": isinstance(v, list), "object": isinstance(v, dict), None: True}.get(t, True)
        if not ok:
            raise UserError(f"«{k}» tiene que ser {t}")
        if "enum" in p and v not in p["enum"]:
            raise UserError(f"«{k}» tiene que ser uno de: {', '.join(map(str, p['enum']))}")
        if t in ("integer", "number"):
            if "minimum" in p and v < p["minimum"] or "maximum" in p and v > p["maximum"]:
                raise UserError(f"«{k}» fuera de rango ({p.get('minimum', '-∞')} a {p.get('maximum', '∞')})")


# ======================================================================================= contexto compartido
class Ctx:
    """Espacio de trabajo y cola de trabajos (se crean la primera vez que hacen falta)."""

    def __init__(self):
        self._ws = None
        self._jobs = None

    @property
    def ws(self):
        if self._ws is None:
            from ..server.workspace import Workspace
            self._ws = Workspace()
        return self._ws

    @property
    def jobs(self):
        if self._jobs is None:
            from ..server import ops
            from ..server.jobs import Jobs
            self._jobs = Jobs(self.ws, ops.RUNNERS)
            self._jobs.start()
        return self._jobs

    def close(self):
        if self._jobs is not None:
            self._jobs.close()
        if self._ws is not None:
            self._ws.close()


def _png_block(path: Path, side: int = 768) -> dict | None:
    """El resultado como imagen (para que Claude lo VEA), reducido a `side` px."""
    try:
        from PIL import Image
        with Image.open(path) as im:
            im = im.convert("RGBA") if im.mode in ("RGBA", "LA", "P") else im.convert("RGB")
            im.thumbnail((side, side), Image.LANCZOS)
            buf = io.BytesIO()
            im.save(buf, "PNG")
        return {"type": "image", "data": base64.b64encode(buf.getvalue()).decode("ascii"), "mimeType": "image/png"}
    except Exception:   # noqa: BLE001 — la imagen es un extra: si falla, el texto igual sale
        return None


def _text(obj_) -> dict:
    return {"type": "text", "text": obj_ if isinstance(obj_, str) else json.dumps(json.loads(jsonio.dumps(obj_)), indent=1, ensure_ascii=False)}


def _file_of(ws, res: dict, key="file") -> Path | None:
    name = res.get(key)
    if not name:
        return None
    base = ws.output_dir(res["project"]) if res.get("project") else paths.sub("cache")
    f = base / name
    return f if f.is_file() else None


def _run_job(c: Ctx, kind: str, params: dict, wait: float | None, title: str, *, image_key: str | None = None, file_keys=("file",)) -> list:
    job = c.jobs.submit(kind, params, title)
    wait = DEFAULT_WAIT if wait is None else float(wait)
    end = time.monotonic() + wait
    while time.monotonic() < end:
        job = c.jobs.get(job["id"])
        if job["status"] in ("done", "failed", "cancelled", "interrupted"):
            break
        time.sleep(0.15)
    job = c.jobs.get(job["id"])
    if job["status"] == "failed":
        raise UserError(job["error"] or "el trabajo falló")
    if job["status"] != "done":
        return [_text({"job": job["id"], "status": job["status"], "progress": job["progress"], "message": job["message"],
                       "next": "Consultalo con kernel_job (id arriba); sigue corriendo en segundo plano."})]
    res = job["result"] or {}
    out = {"job": job["id"], "status": "done", "seconds": job.get("seconds"), "result": res}
    blocks = []
    for key in file_keys:
        f = _file_of(c.ws, res, key)
        if f:
            out.setdefault("files", {})[key] = str(f)
    if image_key:
        f = _file_of(c.ws, res, image_key)
        img = _png_block(f) if f else None
        if img:
            blocks.append(img)
    return [_text(out)] + blocks


# ======================================================================================= herramientas: estado y datos
@tool("kernel_status", "Estado de esta instalación de Kernel: versión, datos de la persona, qué puede hacer en esta máquina y si la aplicación web está corriendo.", readonly=True)
def t_status(c: Ctx, a):
    from ..server import ops
    from ..cli import _alive, _read_info
    ws = c.ws
    info = _read_info()
    d = ops.doctor(ws)
    return {"kernel": __version__, "schema_version": SCHEMA_VERSION, "home": str(ws.home), "capabilities": d["capabilities"], "modules": d["modules"], "tools": d["tools"],
            "godot": d["godot"], "app_running": bool(info and _alive(info)), "app_url": f"http://127.0.0.1:{info['port']}/" if info and _alive(info) else None,
            "datasets": ws.datasets(), "styles": len(ws.capsules()), "projects": len(ws.projects()), "migration": ws.info().get("migration")}


@tool("kernel_doctor", "Diagnóstico completo de la máquina (hardware, módulos, herramientas de Roblox y Godot).", readonly=True)
def t_doctor(c: Ctx, a):
    from ..server import ops
    return ops.doctor(c.ws)


@tool("kernel_capabilities", "Qué sabe hacer Kernel en esta máquina: cada capacidad con su estado real (anda / anda con límites / no disponible / todavía no se probó / todavía no sé), "
      "con qué método, qué mide y cuándo la usa sola; incluye cómo le fue la última vez a cada fuente de búsqueda. Léelo antes de decidir qué pedirle.", readonly=True)
def t_capabilities(c: Ctx, a):
    from ..server import ops
    return ops.capabilities(c.ws)


@tool("kernel_research_probe", "«Probar el buscador»: consulta de verdad cada fuente abierta (Cleveland, Chicago, Openverse, Wikimedia) con una búsqueda corta y anota si anda, "
      "si la fuente no lo permite, si limita los pedidos o si no respondió. No lleva datos de la persona.",
      obj({"sources": S("array", "Fuentes a probar (por defecto todas).", items={"type": "string"}), "wait_seconds": S("number", "Cuánto esperar el resultado.")}), openworld=True)
def t_research_probe(c: Ctx, a):
    params = {"sources": a["sources"]} if a.get("sources") else {}
    return _run_job(c, "research_probe", params, a.get("wait_seconds"), "Probar el buscador", file_keys=())


@tool("kernel_add_reference", "Agrega una imagen de referencia desde un archivo local. Se numera por orden de llegada («imagen 1», «imagen 2»…); si ya estaba, conserva su número.",
      obj({"path": S("string", "Ruta del archivo de imagen en esta máquina."), "dataset": DS, "license": S("string", "Licencia o permiso de la imagen (CC0, propia…)."),
           "origin": S("string", "De dónde salió (user, cleveland…)."), "note": S("string", "Nota corta."), "tags": S("array", "Etiquetas.", items={"type": "string"})}, ["path"]), idempotent=True)
def t_add_reference(c: Ctx, a):
    from ..server import ops
    p = Path(a["path"]).expanduser()
    if not p.is_file():
        raise UserError(f"no existe el archivo {p}")
    if p.stat().st_size > MAX_IMAGE_BYTES:
        raise UserError("el archivo pesa más de 25 MB")
    return ops.add_reference(c.ws, a.get("dataset", "default"), p.read_bytes(), filename=p.name, license=a.get("license", "propia"), origin=a.get("origin", "user"),
                             note=a.get("note", ""), tags=a.get("tags", []))


@tool("kernel_add_reference_url", "Agrega una imagen de referencia desde un enlace http/https (o la imagen principal de una página). Se baja en memoria; no acepta redes internas ni localhost. "
      "La licencia queda «sin verificar» salvo que se indique otra: la procedencia (enlace y autor) se guarda.",
      obj({"url": S("string", "Enlace de la imagen o de la página que la muestra."), "dataset": DS, "license": S("string", "Licencia, si se conoce."), "author": S("string", "Autor, si se conoce."),
           "note": S("string", "Nota corta."), "tags": S("array", "Etiquetas.", items={"type": "string"})}, ["url"]), idempotent=True, openworld=True)
def t_add_reference_url(c: Ctx, a):
    from ..server import ops
    return ops.add_reference_from_url(c.ws, a.get("dataset", "default"), a["url"], license=a.get("license") or "sin verificar", note=a.get("note", ""), tags=a.get("tags", []),
                                      author=a.get("author", ""))


@tool("kernel_add_example_references", "Agrega al conjunto las imágenes de ejemplo que trae Kernel (3 óleos y 1 pixel art, todas CC0) para probarlo sin buscar nada.",
      obj({"dataset": DS}), idempotent=True)
def t_add_examples(c: Ctx, a):
    from ..server import ops
    return ops.add_examples(c.ws, a.get("dataset", "default"))


@tool("kernel_list_references", "Lista las imágenes de referencia (número, tamaño, licencia, origen).", obj({"dataset": DS}), readonly=True)
def t_list_refs(c: Ctx, a):
    return {"dataset": a.get("dataset", "default"), "items": [ops_item(i) for i in c.ws.dataset(a.get("dataset", "default")).items()]}


def ops_item(i) -> dict:
    return {"seq": i.seq, "label": i.label, "size": [i.width, i.height], "license": i.license, "origin": i.origin, "note": i.note, "tags": i.tags, "has_pixels": i.has_pixels}


# ======================================================================================= herramientas: estilos
@tool("kernel_list_styles", "Lista los estilos aprendidos (cápsulas): id, nombre, modo de pintura, paleta.", readonly=True)
def t_list_styles(c: Ctx, a):
    return {"styles": c.ws.capsules()}


@tool("kernel_get_style", "Detalle de un estilo: paleta completa, ADN de pincelada, luz, límites y de qué imágenes salió.", obj({"id": CAPSULE}, ["id"]), readonly=True)
def t_get_style(c: Ctx, a):
    from ..server import ops
    return ops.capsule_detail(c.ws, a["id"])


@tool("kernel_export_style", "Devuelve el estilo como un bloque de texto que se puede pegar o guardar para importarlo en otra instalación.", obj({"id": CAPSULE}, ["id"]), readonly=True)
def t_export_style(c: Ctx, a):
    from ..server import ops
    return ops.capsule_export_text(c.ws, a["id"])


@tool("kernel_import_style", "Importa estilos desde un bloque de texto (pegado), un archivo, una carpeta con archivos `*.kernel-style.txt` o una rama de un repositorio público de git. "
      "Solo se lee texto/JSON: nada se ejecuta ni se instala. Con carpeta o repositorio devuelve qué entró, qué se salteó y qué falló.",
      obj({"text": S("string", "El bloque de texto del estilo."), "path": S("string", "Ruta de un archivo con el estilo."), "folder": S("string", "Ruta de una carpeta con archivos `*.kernel-style.txt`."),
           "git_url": S("string", "Repositorio público, p. ej. https://github.com/usuario/repositorio (solo https)."), "git_ref": S("string", "Rama o etiqueta (por defecto la principal)."),
           "git_path": S("string", "Carpeta dentro del repositorio donde buscar, p. ej. kernel/styles."), "wait_seconds": WAIT}), idempotent=True)
def t_import_style(c: Ctx, a):
    from ..server import ops
    given = [k for k in ("text", "path", "folder", "git_url") if a.get(k)]
    if len(given) != 1:
        raise UserError("pasá `text`, `path`, `folder` o `git_url` (uno solo)")
    if (a.get("git_ref") or a.get("git_path")) and not a.get("git_url"):
        raise UserError("`git_ref` y `git_path` van junto con `git_url`")
    if a.get("git_url"):
        return _run_job(c, "capsule_import_git", {"url": a["git_url"], "ref": a.get("git_ref"), "path": a.get("git_path") or ""}, a.get("wait_seconds"), "Traer estilos de git")
    if a.get("folder"):
        return ops.capsule_import_folder(c.ws, str(Path(a["folder"]).expanduser()))
    text = a.get("text")
    if a.get("path"):
        p = Path(a["path"]).expanduser()
        if not p.is_file() or p.stat().st_size > MAX_TEXT_BYTES:
            raise UserError("el archivo no existe o pesa más de 13 MB")
        text = p.read_text(encoding="utf-8")
    return ops.capsule_import_text(c.ws, text)


@tool("kernel_blend_styles", "Mezcla entre 2 y 8 estilos con pesos y guarda el resultado como un estilo nuevo.",
      obj({"parts": S("array", "Lista de {id, weight}.", items={"type": "object", "properties": {"id": {"type": "string"}, "weight": {"type": "number"}}, "required": ["id"]}),
           "name": S("string", "Nombre de la mezcla.")}, ["parts"]))
def t_blend(c: Ctx, a):
    from ..server import ops
    return ops.capsule_blend(c.ws, a["parts"], a.get("name"))


@tool("kernel_fit_style", "Aprende un estilo de las imágenes de referencia elegidas (paleta, pincelada, formas, luz). Sin `seqs` usa todas las que tengan píxeles.",
      obj({"dataset": DS, "seqs": S("array", "Números de imagen a usar.", items={"type": "integer"}), "name": S("string", "Nombre del estilo."),
           "mode": S("string", "Forzar el modo de pintura.", enum=["painterly", "smooth", "flat", "cel", "line", "pixel"]), "refine": S("boolean", "Afinar el pincel contra las imágenes (más lento)."),
           "wait_seconds": WAIT}))
def t_fit(c: Ctx, a):
    params = {k: v for k, v in a.items() if k != "wait_seconds"}
    return _run_job(c, "fit", params, a.get("wait_seconds"), "Aprender estilo")


# ======================================================================================= herramientas: pintar
@tool("kernel_parse_request", "Interpreta una descripción («un caballero con capa roja y un zorro en un bosque de noche») y muestra qué entendió y qué no. No pinta.",
      obj({"text": S("string", "La descripción."), "dataset": DS}, ["text"]), readonly=True)
def t_parse(c: Ctx, a):
    from ..server import ops
    return ops.parse_request(c.ws, a["text"], a.get("dataset", "default"))


@tool("kernel_paint", "Pinta lo que describas con un estilo aprendido (trazos, píxeles o 3D propios; sin IA generativa de imágenes). Devuelve la imagen.",
      obj({"text": S("string", "Qué pintar."), "capsule": CAPSULE, "project": PROJECT, "dataset": DS, "size": S("integer", "Lado en píxeles (128–1024).", minimum=128, maximum=1024),
           "seed": S("integer", "Semilla (misma semilla = mismo resultado).", minimum=0), "wait_seconds": WAIT}, ["text"]))
def t_paint(c: Ctx, a):
    params = {k: v for k, v in a.items() if k != "wait_seconds"}
    return _run_job(c, "paint", params, a.get("wait_seconds"), "Pintar", image_key="file")


@tool("kernel_repaint", "Repinta una de las referencias con un estilo y la compara con la original (lado a lado + métricas SSIM, PSNR, ΔE, bordes). Devuelve la imagen.",
      obj({"seq": S("integer", "Número de la imagen.", minimum=1), "capsule": CAPSULE, "project": PROJECT, "dataset": DS, "size": S("integer", "Lado máximo.", minimum=128, maximum=768),
           "seconds": S("integer", "Presupuesto de tiempo de pintura.", minimum=5, maximum=600), "wait_seconds": WAIT}, ["seq"]))
def t_repaint(c: Ctx, a):
    params = {k: v for k, v in a.items() if k != "wait_seconds"}
    return _run_job(c, "repaint", params, a.get("wait_seconds"), "Repintar referencia", image_key="file")


@tool("kernel_decompose", "Descompone una imagen en borradores de iluminación, personaje y entorno (indicando qué se midió y qué se estimó).",
      obj({"seq": S("integer", "Número de la imagen.", minimum=1), "dataset": DS, "wait_seconds": WAIT}, ["seq"]))
def t_decompose(c: Ctx, a):
    params = {k: v for k, v in a.items() if k != "wait_seconds"}
    return _run_job(c, "decompose", params, a.get("wait_seconds"), "Descomponer imagen")


# ======================================================================================= herramientas: proyectos y plataforma
@tool("kernel_create_project", "Crea un proyecto (estilo, descripción, plataforma destino) donde se guardan las salidas.",
      obj({"name": S("string", "Nombre del proyecto."), "capsule": CAPSULE, "brief": S("string", "Descripción de lo que se quiere."), "dataset": DS,
           "platform": S("object", "Respuestas del cuestionario de plataforma (platform, dimension, target, lang, has_account)."),
           "spec": S("object", "Especificación del juego (name, seed, lang, palette…).")}, ["name"]))
def t_create_project(c: Ctx, a):
    fields = {k: v for k, v in a.items() if k != "name"}
    return c.ws.project_create(a["name"], **fields)


@tool("kernel_list_projects", "Lista los proyectos.", readonly=True)
def t_list_projects(c: Ctx, a):
    return {"projects": c.ws.projects()}


@tool("kernel_get_project", "Detalle de un proyecto y los archivos que produjo (con su ruta en esta máquina).", obj({"id": PROJECT}, ["id"]), readonly=True)
def t_get_project(c: Ctx, a):
    p = c.ws.project_get(a["id"])
    outs = c.ws.project_outputs(a["id"])
    for o in outs:
        o["path"] = str(c.ws.output_file(a["id"], o["name"]))
    p["outputs"] = outs
    return p


@tool("kernel_platform_plan", "Cuestionario de plataforma: dado dónde se va a publicar (Roblox, Steam, Play Store, otra) dice qué hace Kernel, qué le toca a la persona y qué límites hay.",
      obj({"answers": S("object", "platform (roblox|steam|play_store|other), dimension (2d|3d|hybrid), target (web|desktop|itch), lang, has_account (yes|no)."),
           "lang": S("string", "Idioma de la respuesta.", enum=["es", "en"])}, ["answers"]), readonly=True)
def t_plan(c: Ctx, a):
    from ..server import ops
    return ops.platform_plan(a["answers"], a.get("lang", "es"))


@tool("kernel_generate_roblox_game", "Genera el juego de Roblox «coleccionista» como proyecto Rojo (Luau, UI, datos) con la paleta del estilo, lo verifica con rojo+lune+stylua+selene y lo empaqueta en un zip.",
      obj({"project": PROJECT, "verify": S("boolean", "Verificar con las herramientas reales (por defecto sí; tarda ~1–2 min)."),
           "with_research": S("boolean", "Usar la investigación de Roblox guardada para el documento de diseño."), "spec": S("object", "Cambios a la especificación del juego."), "wait_seconds": WAIT}, ["project"]))
def t_roblox(c: Ctx, a):
    params = {k: v for k, v in a.items() if k != "wait_seconds"}
    return _run_job(c, "roblox_game", params, a.get("wait_seconds"), "Generar juego de Roblox", file_keys=("zip",))


@tool("kernel_generate_godot_game", "Genera el juego como proyecto de Godot 4 (2D, 3D o híbrido) con el arte pintado con el estilo del proyecto, lo verifica con el motor (importa, pruebas unitarias, un robot lo juega con la física real, calibración de color en 3D) y lo empaqueta en un zip. Opcional: exporta ejecutables (Linux, Windows, web…) y corre el de Linux. Los ejecutables quedan como otros zips en las salidas del proyecto.",
      obj({"project": PROJECT, "dimension": S("string", "2d, 3d o hybrid (por defecto, la que se eligió en el cuestionario de plataforma del proyecto).", enum=["2d", "3d", "hybrid"]),
           "verify": S("boolean", "Verificar con Godot (por defecto sí; tarda de 1 a 5 min)."), "quick": S("boolean", "Arte rápido, de borrador (mucho más veloz; para ver el diseño, no para publicar)."),
           "exports": {"type": "array", "items": {"type": "string", "enum": ["linux", "windows", "macos", "web", "android-apk", "android-aab"]}, "description": "Ejecutables a exportar (por defecto ninguno). Android necesita el SDK y la llave de firma de la persona; macOS, su firma."},
           "levels": S("string", "Niveles que juega el robot al verificar, p. ej. «1,2» (por defecto todos)."), "with_research": S("boolean", "Usar la investigación guardada para el documento de diseño."),
           "spec": S("object", "Cambios a la especificación del juego."), "wait_seconds": WAIT}, ["project"]))
def t_godot(c: Ctx, a):
    params = {k: v for k, v in a.items() if k != "wait_seconds"}
    return _run_job(c, "godot_game", params, a.get("wait_seconds"), "Generar juego de Godot", file_keys=("zip",))


@tool("kernel_produce", "«Compilar» un proyecto: pinta lo descrito y genera lo que corresponda a la plataforma elegida; informa lo que omitió y por qué.",
      obj({"project": PROJECT, "size": S("integer", "Lado de la imagen.", minimum=128, maximum=1024), "seed": S("integer", "Semilla.", minimum=0), "verify": S("boolean", "Verificar el juego."),
           "wait_seconds": WAIT}, ["project"]))
def t_produce(c: Ctx, a):
    params = {k: v for k, v in a.items() if k != "wait_seconds"}
    return _run_job(c, "produce", params, a.get("wait_seconds"), "Producir proyecto", file_keys=())


# ======================================================================================= herramientas: investigación
@tool("kernel_research_roblox", "Investiga los juegos más jugados de Roblox y resume SOLO mecánicas agregadas (familias, bucles, economía); no copia ningún juego. Consulta fuentes públicas.",
      obj({"n": S("integer", "Cuántos juegos mirar (10–60).", minimum=10, maximum=60), "wait_seconds": WAIT}), openworld=True)
def t_research_roblox(c: Ctx, a):
    params = {k: v for k, v in a.items() if k != "wait_seconds"}
    return _run_job(c, "research_roblox", params, a.get("wait_seconds"), "Investigar Roblox", file_keys=())


@tool("kernel_research_images", "Busca imágenes de arte en fuentes abiertas y las analiza EN MEMORIA (no guarda los píxeles: solo rasgos, autor, licencia y enlace).",
      obj({"query": S("string", "Qué buscar."), "sources": S("array", "cleveland, artic, openverse, wikimedia.", items={"type": "string"}), "n": S("integer", "Cuántas.", minimum=1, maximum=12),
           "store_in": S("string", "Guardar los rasgos en este conjunto."), "public_domain_only": S("boolean", "Solo dominio público (por defecto sí)."), "wait_seconds": WAIT}, ["query"]), openworld=True)
def t_research_images(c: Ctx, a):
    params = {k: v for k, v in a.items() if k != "wait_seconds"}
    return _run_job(c, "research_images", params, a.get("wait_seconds"), "Investigar imágenes", file_keys=())


# ======================================================================================= herramientas: personajes y escenarios
CID = S("string", "Id del personaje o escenario (c_… o e_…, ver kernel_characters).")


@tool("kernel_characters", "Lista los personajes y escenarios de la persona (cuántas imágenes tiene cada uno y su último entrenamiento).", readonly=True)
def t_characters(c: Ctx, a):
    from ..server import characters
    return characters.overview(c.ws)


@tool("kernel_character", "Ficha de un personaje o escenario: imágenes, lo aprendido y sus entrenamientos.", obj({"character": CID}, ["character"]), readonly=True)
def t_character(c: Ctx, a):
    from ..server import characters
    return characters.detail(c.ws, a["character"])


@tool("kernel_character_create", "Crea un personaje o escenario (vacío): después agregale imágenes y entrenalo.",
      obj({"name": S("string", "Nombre (hasta 60 caracteres)."), "kind": S("string", "auto, character (personaje) o environment (escenario).", enum=["auto", "character", "environment"]),
           "type": S("string", "Cómo dibujarlo.", enum=["auto", "2d", "3d2d", "3d"]), "brief": S("string", "Descripción o notas.")}, ["name"]))
def t_character_create(c: Ctx, a):
    from ..server import characters
    return characters.create(c.ws, dict(a))


@tool("kernel_character_add_image", "Agrega a un personaje o escenario una imagen de un archivo de esta máquina (se numeran en orden; repetir la misma no la duplica).",
      obj({"character": CID, "path": S("string", "Ruta del archivo de imagen.")}, ["character", "path"]), idempotent=True)
def t_character_add_image(c: Ctx, a):
    from ..server import characters
    p = Path(a["path"]).expanduser()
    if not p.is_file():
        raise UserError(f"no existe el archivo {p}")
    if p.stat().st_size > MAX_IMAGE_BYTES:
        raise UserError("el archivo pesa más de 25 MB")
    return characters.add_image(c.ws, a["character"], p.read_bytes(), filename=p.name, origin="mcp")


@tool("kernel_character_train", "Trabaja con un personaje o escenario. Modo «obra» (el predeterminado): mide tus imágenes UNA vez (ficha de diseño) y dibuja una obra nueva desde cero "
      "—otra pose, animación, variantes o un personaje nuevo del mismo estilo— sin copiar ni recortar tu imagen; el pedido en palabras puede ser «otro personaje», «que corra», «pelo rojo». "
      "Modo «estudio»: repinta tu imagen mirándola y mide el parecido (sirve para entrenar el pincel). "
      "Puede tardar minutos: si no termina en wait_seconds, devuelve el id del trabajo.",
      obj({"character": CID, "text": S("string", "Pedido en palabras (opcional): otro personaje, acción, cambios de ropa o colores; en «estudio»: tipo, materiales, estados, hora, clima…"),
           "mode": S("string", "obra (predeterminado) o estudio.", enum=["obra", "estudio"]),
           "quality": S("string", "rapida, normal o exhaustiva (por defecto: normal en «obra», exhaustiva en «estudio»).", enum=["rapida", "normal", "exhaustiva"]),
           "budget": S("integer", "Segundos de pintura como máximo (5–7200).", minimum=5, maximum=7200),
           "with_character": S("string", "Para escenarios: id de un personaje ya entrenado para ponerlo adentro."), "wait_seconds": WAIT}, ["character"]))
def t_character_train(c: Ctx, a):
    from ..server import characters
    params = {k: v for k, v in a.items() if k != "wait_seconds"}
    blocks = _run_job(c, "train_character", params, a.get("wait_seconds"), f"Entrenar {a['character']}", file_keys=())
    out = json.loads(blocks[0]["text"])
    res = out.get("result") or {}
    if res.get("run"):
        lib = characters.library(c.ws)
        folder = lib.run_dir(res["character"], res["run"])
        names = ["original.png", "recon.png", "pose.png", "anim.webp", "anim.gif", "env_recon.png", "env_pose.png", "model.glb", "blender/frente.png",
                 "obra.png", "obra_vs_original.png", "variants.png", "new.png", "new_vs_original.png", "report.json"]
        names += sorted(f.name for f in folder.glob("anim_*.webp"))[:4]
        out["files"] = {n: str(folder / n) for n in names if (folder / n).is_file()}
        shown = ("recon.png", "pose.png") if res.get("type") != "obra" else ("obra_vs_original.png", "variants.png")
        blocks = [_text(out)] + [b for b in (_png_block(folder / n) for n in shown) if b]
    return blocks


@tool("kernel_character_render", "Render realista con Blender de un entrenamiento que tiene modelo 3D (solo si esta computadora tiene Blender): luces de estudio, "
      "varias vistas, una vuelta de cámara y los pasos.", obj({"character": CID, "run": S("string", "Id del entrenamiento (r_…)."),
      "quality": S("string", "rapida, normal (por defecto) o alta.", enum=["rapida", "normal", "alta"]), "wait_seconds": WAIT}, ["character", "run"]))
def t_character_render(c: Ctx, a):
    from ..server import characters
    params = {k: v for k, v in a.items() if k != "wait_seconds"}
    blocks = _run_job(c, "blender_render", params, a.get("wait_seconds"), f"Render con Blender {a['run']}", file_keys=())
    out = json.loads(blocks[0]["text"])
    res = out.get("result") or {}
    if res.get("run"):
        folder = characters.library(c.ws).run_dir(res["character"], res["run"]) / "blender"
        out["files"] = {n: str(folder / n) for n in ("frente.png", "tres_cuartos.png", "pose.png", "espalda.png", "vuelta.webp", "vuelta.gif") if (folder / n).is_file()}
        blocks = [_text(out)] + [b for b in (_png_block(folder / "frente.png"),) if b]
    return blocks


@tool("kernel_parse_order", "Muestra qué entiende Kernel de un pedido sobre un personaje o escenario (tipo, materiales, estados, acción, hora, clima).",
      obj({"text": S("string", "El pedido.")}, ["text"]), readonly=True)
def t_parse_order(c: Ctx, a):
    from ..server import characters
    return characters.parse_order({"text": a["text"]})


# ======================================================================================= herramientas: trabajos
@tool("kernel_job", "Estado, avance y resultado de un trabajo (también los que se lanzaron desde la aplicación web).", obj({"id": S("string", "Id del trabajo (j_…)."), "wait_seconds": WAIT}, ["id"]), readonly=True)
def t_job(c: Ctx, a):
    end = time.monotonic() + float(a.get("wait_seconds") or 0)
    while True:
        job = c.jobs.get(a["id"])
        if job["status"] in ("done", "failed", "cancelled", "interrupted") or time.monotonic() >= end:
            break
        time.sleep(0.2)
    job.pop("params", None)
    job["log"] = job.get("log", [])[-12:]
    return job


@tool("kernel_list_jobs", "Últimos trabajos (en cola, en marcha y terminados).", obj({"limit": S("integer", "Cuántos (1–50).", minimum=1, maximum=50)}), readonly=True)
def t_list_jobs(c: Ctx, a):
    jobs = c.jobs.list(int(a.get("limit", 15)))
    for j in jobs:
        j.pop("params", None)
        j.pop("log", None)
        j.pop("result", None)
    return {"jobs": jobs}


@tool("kernel_cancel_job", "Cancela un trabajo en espera o en marcha (cooperativo: se detiene en el próximo punto de control).", obj({"id": S("string", "Id del trabajo.")}, ["id"]))
def t_cancel(c: Ctx, a):
    j = c.jobs.cancel(a["id"])
    return {"id": j["id"], "status": j["status"], "message": j["message"]}


# ======================================================================================= herramientas: mantenimiento y actualización
@tool("kernel_backup", "Copia (zip) de los datos de la persona: referencias, estilos, proyectos, modelos y ajustes. Hacela SIEMPRE antes de cambiar el código de Kernel.",
      obj({"out": S("string", "Ruta del zip (por defecto en backups/ de los datos).")}))
def t_backup(c: Ctx, a):
    from ..cli import make_backup
    f = make_backup(Path(a["out"]).expanduser() if a.get("out") else None)
    return {"backup": str(f), "mb": round(f.stat().st_size / 1e6, 2), "incluye": "referencias, estilos, proyectos, modelos, ajustes", "no_incluye": "clave de red local, caché, registros"}


@tool("kernel_migrate", "Deja los datos de la persona en la versión de este código (con copia previa automática). Correla después de actualizar Kernel. Idempotente.")
def t_migrate(c: Ctx, a):
    from ..core import schema
    return schema.ensure()


@tool("kernel_benchmark_b0", "Prueba de humo rápida del benchmark B0 (10 comprobaciones de visión y aprendizaje). La compuerta real es `kernel b0 --mode full`.",
      obj({"wait_seconds": WAIT}))
def t_b0(c: Ctx, a):
    return _run_job(c, "b0", {}, a.get("wait_seconds", 200), "Benchmark B0 (rápido)", file_keys=())


# ======================================================================================= protocolo JSON-RPC
def _result(id_, result):
    return {"jsonrpc": "2.0", "id": id_, "result": result}


def _error(id_, code: int, message: str, data=None):
    e = {"code": code, "message": message}
    if data is not None:
        e["data"] = data
    return {"jsonrpc": "2.0", "id": id_, "error": e}


def call_tool(c: Ctx, name: str, args) -> dict:
    """-> resultado MCP de tools/call. Los errores del uso (argumentos, estilo faltante…) vuelven como isError, no como error de protocolo."""
    t = TOOLS.get(name)
    if t is None:
        raise KeyError(name)
    try:
        _validate(args if args is not None else {}, t["inputSchema"])
        out = t["fn"](c, args or {})
        content = out if isinstance(out, list) else [_text(out)]
        return {"content": content, "isError": False}
    except UserError as e:
        return {"content": [_text(str(e))], "isError": True}
    except KeyError as e:
        return {"content": [_text(str(e).strip("'\""))], "isError": True}
    except OSError as e:
        return {"content": [_text(f"{e.strerror or e}: {e.filename}" if e.filename else str(e))], "isError": True}
    except Exception as e:   # noqa: BLE001 — una herramienta que falla no tira el servidor
        print(traceback.format_exc(), file=sys.stderr, flush=True)
        return {"content": [_text(f"Falló {name}: {type(e).__name__}: {e}")], "isError": True}


def handle(msg: dict, c: Ctx) -> dict | None:
    """Un mensaje JSON-RPC → respuesta (o None si era una notificación)."""
    if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0" or not isinstance(msg.get("method"), str):
        return _error(msg.get("id") if isinstance(msg, dict) else None, -32600, "Pedido inválido")
    method, id_, params = msg["method"], msg.get("id"), msg.get("params") or {}
    is_note = "id" not in msg
    if method == "initialize":
        want = params.get("protocolVersion")
        return _result(id_, {"protocolVersion": want if want in PROTOCOL_VERSIONS else PROTOCOL_VERSIONS[0], "capabilities": {"tools": {"listChanged": False}},
                             "serverInfo": {"name": "kernel", "title": "Kernel (IA de arte local)", "version": __version__}, "instructions": INSTRUCTIONS})
    if method.startswith("notifications/") or is_note:
        return None
    if method == "ping":
        return _result(id_, {})
    if method == "tools/list":
        return _result(id_, {"tools": [{k: v for k, v in t.items() if k != "fn"} for t in TOOLS.values()]})
    if method == "tools/call":
        name = params.get("name")
        if name not in TOOLS:
            return _error(id_, -32602, f"herramienta desconocida: {name}")
        if "arguments" in params and not isinstance(params["arguments"], dict):
            return _error(id_, -32602, "arguments tiene que ser un objeto")
        return _result(id_, call_tool(c, name, params.get("arguments") or {}))
    if method in ("resources/list", "resources/templates/list"):
        return _result(id_, {"resources": []} if method == "resources/list" else {"resourceTemplates": []})
    if method == "prompts/list":
        return _result(id_, {"prompts": []})
    return _error(id_, -32601, f"método no soportado: {method}")


def _utf8_stdio() -> None:
    r"""El protocolo va en UTF-8, una línea JSON por mensaje terminada en «\n». Sin esto, en Windows (pipes en cp1252 y «\r\n») un «→» en una respuesta tira UnicodeEncodeError
    y el servidor se muere sin avisarle al cliente."""
    for stream, kw in ((sys.stdin, {"encoding": "utf-8", "errors": "replace"}), (sys.stdout, {"encoding": "utf-8", "newline": "\n"}), (sys.stderr, {"encoding": "utf-8", "errors": "replace"})):
        try:
            stream.reconfigure(**kw)
        except (AttributeError, ValueError):
            pass


def serve(stdin=None, stdout=None) -> int:
    """Bucle principal. stdout queda reservado al protocolo: todo lo demás va a stderr."""
    if stdin is None and stdout is None:
        _utf8_stdio()
    stdin = stdin or sys.stdin
    out = stdout or sys.stdout
    if stdout is None:
        sys.stdout = sys.stderr           # ningún print suelto puede ensuciar el canal del protocolo
    c = Ctx()

    def send(m):
        out.write(json.dumps(m, ensure_ascii=False, separators=(",", ":")) + "\n")
        out.flush()

    try:
        for line in stdin:
            line = line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except ValueError:
                send(_error(None, -32700, "JSON inválido"))
                continue
            if isinstance(msg, list):         # lotes (versión 2025-03-26 del protocolo)
                replies = [r for r in (handle(m, c) for m in msg) if r is not None]
                if replies:
                    send(replies)
                continue
            r = handle(msg, c)
            if r is not None:
                send(r)
    finally:
        c.close()
    return 0


def main() -> int:
    return serve()


if __name__ == "__main__":
    sys.exit(main())
