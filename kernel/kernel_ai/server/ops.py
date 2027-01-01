"""Operaciones de Kernel: UNA sola implementación que usan la interfaz web (HTTP), la línea de comandos y el servidor MCP.

Operaciones directas (rápidas): referencias, estilos (cápsulas), proyectos, interpretar un pedido, plan de plataforma, diagnóstico.
Trabajos (lentos, corren en la cola de `jobs.py`): aprender un estilo, pintar, repintar una referencia, descomponer una imagen, generar un juego,
investigar en línea, producir todo un proyecto y el diagnóstico B0. Cada trabajo valida sus parámetros y falla con un mensaje claro."""
from __future__ import annotations

import io
import json
import platform as _platform
import shutil
import stat
import sys
import tempfile
import time
import unicodedata
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image

from .. import __version__
from ..artistic import capsule as capsule_mod
from ..artistic import npr, painter, pixelart
from ..artistic.capsule import StyleCapsule
from ..core import jsonio, paths
from ..evaluation import hardware, metrics
from ..game import design, godot_project, rojo
from ..game import godot as godot_mod
from ..game.spec import GameSpec
from ..nn import onnxlite
from ..render import sdf
from ..agent import capabilities as capabilities_mod
from ..research import health as research_health
from ..research import images as research_images_mod
from ..research import roblox as research_roblox_mod
from ..research import sources as research_sources
from ..research import webimage
from ..research.http import FetchError, Polite
from ..semantic import factory, parser
from . import updates
from ..pro3d import blender as blender_mod
from ..vision import describe as describe_mod
from ..vision import imageio, multi
from . import importer, platforms
from .jobs import JobError
from .workspace import ID_RX, NAME_RX, Workspace, WorkspaceError

MODES = ("painterly", "smooth", "flat", "cel", "line", "pixel")
MAX_FIT_IMAGES = 64


# ======================================================================================= ayudas de validación
def _get(p: dict, key: str, default=None):
    return p.get(key, default) if isinstance(p, dict) else default


def _int(p: dict, key: str, lo: int, hi: int, default: int) -> int:
    v = _get(p, key, default)
    if isinstance(v, bool) or not isinstance(v, int) or not lo <= v <= hi:
        raise JobError(f"{key}: tiene que ser un número entero entre {lo} y {hi}")
    return v


def _text(p: dict, key: str, *, required: bool = False, maxlen: int = 2000, default: str = "") -> str:
    v = _get(p, key, default)
    if v is None:
        v = default
    if not isinstance(v, str):
        raise JobError(f"{key}: tiene que ser texto")
    v = v.strip()
    if required and not v:
        raise JobError(f"{key}: falta")
    if len(v) > maxlen:
        raise JobError(f"{key}: demasiado largo (máximo {maxlen} caracteres)")
    return v


def _slug(name: str, fallback="juego") -> str:
    """Nombre de archivo portable: solo a-z, 0-9 y guiones (sin tildes: Windows, Android y las URL no se complican)."""
    name = "".join(c for c in unicodedata.normalize("NFKD", name) if not unicodedata.combining(c))
    out = "".join(c.lower() if (c.isascii() and c.isalnum()) else "-" for c in name).strip("-")
    while "--" in out:
        out = out.replace("--", "-")
    return out[:40] or fallback


# ======================================================================================= referencias
def exists_fn(ds):
    """Para el parser: ¿existe la «imagen N» en este conjunto?"""
    have = {i.seq for i in ds.items()}
    return lambda n: int(n) in have


def item_json(it) -> dict:
    """Ficha de una referencia para la API: sin la ruta interna del archivo (quien llama nunca necesita saber dónde está guardada)."""
    d = it.to_dict()
    d.pop("path", None)
    d["label"] = it.label
    return d


def add_reference(ws: Workspace, dataset: str, data: bytes, *, filename: str = "", origin: str = "user", license: str = "propia", note: str = "", tags=(), url: str = "",
                  author: str = "") -> dict:
    """Agrega una imagen al conjunto (el número lo da el orden de llegada). Devuelve {item, new}: si ya estaba, devuelve la existente con su número."""
    limit = ws.settings()["max_upload_mb"] * 1024 * 1024
    if not data:
        raise WorkspaceError("el archivo está vacío")
    if len(data) > limit:
        raise WorkspaceError(f"el archivo pesa más de {ws.settings()['max_upload_mb']} MB (límite configurable en Ajustes)")
    if not isinstance(license, str) or len(license) > 60 or not isinstance(note, str) or len(note) > 300 or not isinstance(origin, str) or len(origin) > 40:
        raise WorkspaceError("licencia, nota u origen inválidos")
    if not isinstance(url, str) or len(url) > 2048 or not isinstance(author, str) or len(author) > 300:
        raise WorkspaceError("enlace o autor inválidos")
    tags = [str(t)[:30] for t in list(tags)[:12]]
    try:
        item, new = ws.dataset(dataset).add(io.BytesIO(data), origin=origin or "user", url=url, author=author, license=license or "desconocida",
                                            note=note or Path(filename).name[:120], tags=tags)
    except imageio.ImageError as e:
        raise WorkspaceError(f"no se pudo leer la imagen: {e}") from e
    except (OSError, ValueError) as e:
        raise WorkspaceError(f"no es una imagen válida ({type(e).__name__})") from e
    return {"item": item_json(item), "new": new}


def add_reference_from_url(ws: Workspace, dataset: str, url: str, *, license: str = "sin verificar", note: str = "", tags=(), author: str = "", fetch=None) -> dict:
    """Agrega como referencia la imagen de un enlace (o la imagen principal de una página). Se baja en memoria con las reglas de research/webimage.py
    (solo http/https, nada de redes internas, tope de tamaño). La licencia queda «sin verificar» salvo que la persona diga otra: anotarla es cosa suya."""
    limit = ws.settings()["max_upload_mb"] * 1024 * 1024
    try:
        got = (fetch or webimage.fetch_image)(url, max_bytes=limit)
    except webimage.LinkError as e:
        raise WorkspaceError(str(e)) from e
    res = add_reference(ws, dataset, got.data, filename=got.filename, origin="web", license=license, note=(note or got.title or got.filename)[:300], tags=tags,
                        url=(got.page_url or got.url)[:2048], author=author)
    res["source"] = {"url": got.url, "page": got.page_url, "via": got.via, "content_type": got.content_type, "bytes": len(got.data)}
    return res


EXAMPLES_DIR = Path(__file__).resolve().parents[1] / "data" / "examples"


def examples_info() -> dict:
    """Las imágenes de ejemplo que trae Kernel (todas CC0): para probarlo sin salir a buscar nada."""
    return json.loads((EXAMPLES_DIR / "examples.json").read_text(encoding="utf-8"))


def add_examples(ws: Workspace, dataset: str) -> dict:
    """Agrega al conjunto las imágenes de ejemplo, en orden (primero las pinturas, al final el pixel art). Las que ya estaban conservan su número."""
    store = ws.dataset(dataset)
    out = []
    for it in examples_info()["items"]:
        try:
            item, new = store.add(EXAMPLES_DIR / it["file"], origin="ejemplo", url=it["url"], author=it["author"], license=it["license"], note=it["note"], tags=[it["kind"]])
        except (OSError, ValueError) as e:
            raise WorkspaceError(f"no se pudo agregar el ejemplo {it['file']}: {e}") from e
        out.append({"item": item_json(item), "new": new, "title": it["title"], "kind": it["kind"]})
    return {"items": out, "added": sum(1 for o in out if o["new"]), "already": sum(1 for o in out if not o["new"])}


def thumbnail(ws: Workspace, dataset: str, seq: int, side: int = 256) -> bytes:
    side = max(16, min(int(side), 1024))
    store = ws.dataset(dataset)
    try:
        path = store.path(int(seq))
    except KeyError as e:
        raise WorkspaceError(str(e).strip("'\"")) from e
    except ValueError as e:
        raise WorkspaceError(str(e)) from e
    with Image.open(path) as im:
        im = im.convert("RGBA")
        im.thumbnail((side, side), Image.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, "PNG")
    return buf.getvalue()


def update_item(ws: Workspace, dataset: str, seq: int, patch: dict) -> dict:
    store = ws.dataset(dataset)
    try:
        store.get(int(seq))
    except KeyError as e:
        raise WorkspaceError(str(e).strip("'\"")) from e
    kv = {}
    for k in store.META_FIELDS:
        if k in patch:
            if not isinstance(patch[k], str) or len(patch[k]) > 300:
                raise WorkspaceError(f"{k}: texto de hasta 300 caracteres")
            kv[k] = patch[k].strip()
    unknown = sorted(set(patch) - set(store.META_FIELDS) - {"tags"})
    if unknown:
        raise WorkspaceError(f"campos que no se pueden editar: {', '.join(unknown)}")
    if kv:
        store.update_meta(int(seq), **kv)
    if "tags" in patch:
        if not isinstance(patch["tags"], list) or len(patch["tags"]) > 12 or not all(isinstance(t, str) and len(t) <= 30 for t in patch["tags"]):
            raise WorkspaceError("tags: hasta 12 etiquetas de hasta 30 caracteres")
        store.set_tags(int(seq), patch["tags"])
    return item_json(store.get(int(seq)))


def remove_item(ws: Workspace, dataset: str, seq: int) -> bool:
    """Quita una referencia del conjunto. Su número NO se reutiliza. La imagen no se pierde: antes se copia a backups/imagenes-quitadas/."""
    store = ws.dataset(dataset)
    try:
        it = store.get(int(seq))
    except KeyError:
        return False
    if it.has_pixels:
        dst = paths.sub("backups") / "imagenes-quitadas"
        dst.mkdir(parents=True, exist_ok=True)
        shutil.copy2(store.path(int(seq)), dst / f"{_slug(dataset, 'conjunto')}-{int(seq):06d}-{it.sha256[:8]}.png")
    store.remove(int(seq))
    return True


# ======================================================================================= estilos
def capsule_detail(ws: Workspace, cid: str) -> dict:
    cap = ws.capsule_get(cid)
    d = ws.capsule_header(cap)
    d.update({"tone": cap.tone, "line": cap.line, "stroke": {"dna": cap.stroke.get("dna", {})}, "limits": cap.limits, "fit_report": cap.fit_report, "paper": cap.paper,
              "palette_full": [{"hex": p["hex"], "weight": round(p["weight"], 3)} for p in cap.palette], "sources": [{k: s.get(k) for k in ("origin", "license", "note")} for s in cap.sources]})
    return d


def capsule_export_text(ws: Workspace, cid: str) -> str:
    return ws.capsule_get(cid).to_text()


def capsule_import_text(ws: Workspace, text: str) -> dict:
    """Importa una cápsula desde un bloque de texto pegado o desde el contenido de un archivo (JSON o bloque). Nada se ejecuta: solo se lee JSON."""
    cid = ws.capsule_put(importer.parse_capsule_text(text))
    return ws.capsule_header(ws.capsule_get(cid))


def capsule_import_folder(ws: Workspace, folder: str) -> dict:
    """Importa todos los estilos (`*.kernel-style.txt`) de una carpeta. Ver server/importer.py."""
    return importer.import_folder(ws, folder)


def run_capsule_import_git(ctx, p):
    """Trabajo: trae los estilos de una rama de un repositorio público de git (sin historial, sin checkout). Parámetros: url, ref (opcional), path (opcional)."""
    ctx.check()
    try:
        res = importer.import_git(ctx.ws, _get(p, "url"), _get(p, "ref"), _get(p, "path") or "", progress=ctx.progress)
    except WorkspaceError as e:
        raise JobError(str(e)) from e
    ctx.progress(1.0, "Listo")
    return res


def capsule_blend(ws: Workspace, parts: list, name: str | None = None) -> dict:
    if not isinstance(parts, list) or not 2 <= len(parts) <= 8:
        raise WorkspaceError("para mezclar hacen falta entre 2 y 8 estilos")
    caps, weights = [], []
    for b in parts:
        if not isinstance(b, dict) or not isinstance(b.get("id"), str):
            raise WorkspaceError("cada parte de la mezcla es {id, weight}")
        w = b.get("weight", 1)
        if isinstance(w, bool) or not isinstance(w, (int, float)) or not 0 < w <= 100:
            raise WorkspaceError("el peso de cada estilo tiene que estar entre 0 y 100")
        caps.append(ws.capsule_get(b["id"]))
        weights.append(float(w))
    name = (name or " + ".join(c.name for c in caps))[:60]
    cap = capsule_mod.blend(caps, weights, name=name)
    cid = ws.capsule_put(cap)
    return ws.capsule_header(ws.capsule_get(cid))


def style_from(ws: Workspace, p: dict, req=None) -> StyleCapsule:
    """Estilo a usar: mezcla explícita, cápsula por id, la del proyecto, o aprendida al vuelo de «estilo de la imagen N» del pedido."""
    blend = _get(p, "blend")
    cid = _get(p, "capsule")
    proj = None
    if _get(p, "project"):
        proj = ws.project_get(p["project"])
        blend = blend or proj.get("blend") or None
        cid = cid or proj.get("capsule")
    if blend:
        return capsule_mod.blend([ws.capsule_get(b["id"]) for b in blend], [float(b.get("weight", 1)) for b in blend], name="mezcla")
    if cid:
        return ws.capsule_get(cid)
    if req is not None and req.style_ref:
        ds = ws.dataset(_get(p, "dataset") or (proj or {}).get("dataset") or "default")
        return capsule_mod.fit([ds.path(req.style_ref)], f"estilo de imagen {req.style_ref}", origin="user", license=ds.get(req.style_ref).license or "desconocida")
    raise WorkspaceError("Elegí un estilo (o aprendé uno de tus referencias) antes de pintar.")


def project_style(ws: Workspace, project_id: str) -> StyleCapsule | None:
    """El estilo del proyecto, o None si todavía no eligió ninguno (los juegos usan entonces el estilo por defecto).
    Un estilo elegido que ya no existe (borrado, id mal escrito) es un ERROR: un juego pintado con otro estilo sin avisar sería una mentira."""
    proj = ws.project_get(project_id)
    if not (proj.get("capsule") or proj.get("blend")):
        return None
    try:
        return style_from(ws, {"project": project_id})
    except WorkspaceError as e:
        raise WorkspaceError(f"El estilo elegido para este proyecto no se puede usar ({e}). Elegí otro estilo o aprendé uno nuevo.") from e


# ======================================================================================= interpretar un pedido
def parse_request(ws: Workspace, text: str, dataset: str = "default") -> dict:
    if not isinstance(text, str) or len(text) > 5000:
        raise WorkspaceError("el pedido tiene que ser texto de hasta 5000 caracteres")
    ds = ws.dataset(dataset)
    req = parser.parse(text, resolve=exists_fn(ds))
    return req.to_dict()


# ======================================================================================= plan de plataforma
ROBLOX_TOOLS = ("rojo", "lune", "stylua", "selene")


def platform_plan(answers: dict, lang: str = "es") -> dict:
    try:
        plan = platforms.plan(answers, lang)
    except ValueError as e:
        raise WorkspaceError(str(e)) from e
    en = lang == "en"

    def sin_herramientas(aviso: str, sustituto: str) -> None:
        """El plan promete verificar y exportar: si esta máquina no tiene las herramientas se saca lo que no puede cumplir y se dice antes de que la persona lo descubra."""
        keep = lambda items: [x for x in items if not isinstance(x, platforms.NeedsTools)]     # noqa: E731
        plan["kernel_does"] = keep(plan["kernel_does"]) + [sustituto]
        plan["limits"] = [aviso] + keep(plan["limits"])

    if plan["exporter"] == "godot_project":
        plan["engine_here"] = bool(godot_mod.find())
        plan["verified_here"] = plan["engine_here"]
        if not plan["engine_here"]:
            sin_herramientas("There is no Godot on this machine: Kernel writes the project but cannot verify or export it here (open it with Godot 4.8 on your PC)." if en
                             else "En esta máquina no hay Godot: Kernel escribe el proyecto, pero no lo puede verificar ni exportar acá (abrilo con Godot 4.8 en tu PC).",
                             "With Godot 4.8 installed it also verifies and exports the project; without it, it leaves the project and its export presets ready." if en
                             else "Con Godot 4.8 instalado también lo verifica y lo exporta; sin Godot deja el proyecto y sus presets de exportación listos.")
    elif plan["exporter"] == "roblox_rojo":
        faltan = [n for n in ROBLOX_TOOLS if not rojo.find_tool(n)]
        plan["roblox_tools_missing"] = faltan
        plan["verified_here"] = not faltan
        if faltan:
            sin_herramientas((f"This machine lacks the Roblox tools ({', '.join(faltan)}): Kernel writes the project but cannot build or test it here (install Rojo on your PC; the project's README.md explains it)." if en
                              else f"En esta máquina faltan las herramientas de Roblox ({', '.join(faltan)}): Kernel escribe el proyecto, pero no lo puede construir ni probar acá (instalá Rojo en tu PC; el README.md del proyecto lo explica)."),
                             "With Rojo, Lune, StyLua and selene installed it also builds and tests the project; without them it leaves the project ready." if en
                             else "Con Rojo, Lune, StyLua y selene instalados también lo construye y lo prueba; sin ellas deja el proyecto listo.")
    return plan


# ======================================================================================= diagnóstico
def doctor(ws: Workspace | None = None) -> dict:
    """Qué hay disponible en esta máquina (sin tocar nada). Las herramientas de Roblox y de Godot son opcionales."""
    def have(mod):
        try:
            __import__(mod)
            return True
        except Exception:   # noqa: BLE001
            return False
    tools = {n: rojo.find_tool(n) for n in ("rojo", "lune", "stylua", "selene")}
    tools["blender"] = blender_mod.find()                  # opcional (PC): render realista del personaje
    engine = godot_mod.find()
    out = {"kernel": __version__, "build": updates.local(), "python": sys.version.split()[0], "platform": _platform.platform(), "machine": _platform.machine(),
           "modules": {m: have(m) for m in ("numpy", "PIL", "scipy", "cv2", "skimage", "torch", "trimesh", "starlette", "uvicorn")},
           "tools": {k: bool(v) for k, v in tools.items()}, "godot": bool(engine),
           "redes": {n: onnxlite.available(n) for n in ("u2netp", "movenet_lightning")},         # recorte del personaje y esqueleto (vienen en los paquetes)
           "capabilities": {"pintar": True, "aprender_estilo": True, "entrenar_redes": have("torch"), "juego_roblox": True,
                            "verificar_roblox": all(v for k, v in tools.items() if k != "blender"), "proyecto_godot": True, "verificar_godot": bool(engine), "investigacion_en_linea": True}}
    try:
        out["hardware"] = hardware.audit()
    except Exception as e:   # noqa: BLE001 — el diagnóstico no puede fallar por no poder medir el hardware
        out["hardware"] = {"error": f"{type(e).__name__}: {e}"}
    if ws is not None:
        du = shutil.disk_usage(ws.home)
        out["workspace"] = {**ws.info(), "disk_free_gb": round(du.free / 1e9, 1)}
    return out


# ======================================================================================= trabajos
def _check_dataset_items(ws, ds_name, seqs, need_pixels=True):
    store = ws.dataset(ds_name)
    items = store.items()
    have = {i.seq: i for i in items}
    if seqs in (None, "all"):
        seqs = [i.seq for i in items if i.kind in ("reference", "generated", "synthetic") and i.has_pixels]
    if not isinstance(seqs, list) or not all(isinstance(s, int) and not isinstance(s, bool) for s in seqs):
        raise JobError("seqs: lista de números de imagen")
    if not seqs:
        raise JobError("No hay imágenes para usar: agregá referencias primero.")
    if len(seqs) > MAX_FIT_IMAGES:
        raise JobError(f"hasta {MAX_FIT_IMAGES} imágenes por vez")
    missing = [s for s in seqs if s not in have]
    if missing:
        raise JobError(f"no existen las imágenes {missing} en el conjunto «{ds_name}»")
    if need_pixels:
        gone = [s for s in seqs if not have[s].has_pixels]
        if gone:
            raise JobError(f"las imágenes {gone} son solo de rasgos (no tienen píxeles)")
    return store, [have[s] for s in seqs]


def _license_of(items) -> str:
    lic = {(i.license or "desconocida").strip().lower() for i in items}
    return next(iter(lic)) if len(lic) == 1 else "mixta: " + ", ".join(sorted(lic))[:80]


def run_fit(ctx, p):
    """Aprende una cápsula de estilo de las referencias elegidas (paso a paso, cancelable)."""
    ds_name = _text(p, "dataset", default="default")
    name = _text(p, "name", default="estilo", maxlen=60) or "estilo"
    mode = _get(p, "mode") or None
    if mode is not None and mode not in MODES:
        raise JobError(f"mode: tiene que ser uno de {', '.join(MODES)}")
    store, items = _check_dataset_items(ctx.ws, ds_name, _get(p, "seqs"))
    n = len(items)
    descs = []
    for i, it in enumerate(items):
        ctx.progress(0.05 + 0.6 * i / n, f"Mirando la {it.label} ({i + 1}/{n})…")
        descs.append(describe_mod.describe(store.path(it.seq)))
    ctx.progress(0.7, "Armando la cápsula de estilo…")
    cap = capsule_mod.fit_from_descriptions(descs, name, mode=mode, origin="user", license=_license_of(items), note=f"{n} imágenes de «{ds_name}»")
    if bool(_get(p, "refine", False)) and cap.mode in ("painterly", "smooth", "flat", "cel", "line"):
        budget = _int(p, "refine_budget", 4, 60, 16)

        def prog(i, total, best):
            ctx.progress(0.72 + 0.26 * min(1.0, i / total), f"Afinando el pincel ({i}/{total}, distancia {best:.3f})…")
        capsule_mod_refine = __import__("kernel_ai.artistic.refine", fromlist=["refine_capsule"])
        capsule_mod_refine.refine_capsule(cap, [store.path(it.seq) for it in items], budget=budget, time_limit=_int(p, "refine_seconds", 10, 900, 120), progress=prog)
    cid = ctx.ws.capsule_put(cap)
    return {"capsule": ctx.ws.capsule_header(cap) | {"id": cid}, "n_images": n}


def _place_layout(req):
    """Reparte los activos del pedido en una sola escena: el principal al centro y más grande, los secundarios a los lados y más chicos."""
    slots = []
    for a in req.assets:
        for k in range(max(1, min(int(a.count or 1), 4))):
            slots.append((a, k))
    slots = slots[:6]
    main_first = sorted(range(len(slots)), key=lambda i: (slots[i][0].role != "main", i))
    n = len(slots)
    xs = np.linspace(-0.3, 0.3, n) if n > 1 else np.array([0.0])
    order = [None] * n
    centre = sorted(range(n), key=lambda i: abs(xs[i]))
    for rank, slot_idx in enumerate(main_first):
        order[centre[rank]] = slot_idx
    layout = []
    for pos in range(n):
        a, k = slots[order[pos]]
        is_main = a.role == "main" and k == 0 and pos == centre[0]
        s = 0.95 if n == 1 else (0.8 if is_main else 0.55)
        layout.append((a, float(xs[pos]), s, 0.0 if is_main or n == 1 else 0.12, k))
    return layout


def paint_request(ws: Workspace, req, cap: StyleCapsule, *, size: int, seed: int, grid: int | None = None, ctx=None):
    """Pinta un pedido ya interpretado. -> (PIL.Image, informe). Si hay entorno, se pinta primero como fondo con el mismo estilo."""
    if not req.assets and not req.env:
        raise WorkspaceError("No entendí qué pintar: describí un personaje, una criatura, un objeto o un lugar.")
    if cap.mode == "pixel":
        if not req.assets:
            raise WorkspaceError("En estilo pixel art hace falta al menos un personaje u objeto.")
        parts = []
        layout = _place_layout(req)
        for i, (a, dx, s, dy, k) in enumerate(layout):
            parts.append(sdf.place(factory.build_scene(a, seed + i), s=s, dx=dx, dy=dy))
        scene = sdf.merge(*parts)
        art = pixelart.pixelize(scene, cap, pixelart.spec_from_capsule(cap, grid=grid))
        rgb, alpha = art.rgba(scale=max(1, size // max(art.size)))
        arr = np.dstack([np.clip(rgb * 255 + 0.5, 0, 255), alpha * 255]).astype(np.uint8)
        return Image.fromarray(arr, "RGBA"), {"mode": "pixel", "grid": list(art.size), "colors": art.used_colors()}
    bg_img = None
    rep: dict = {"mode": cap.mode, "assets": [a.name or a.kind for a in req.assets]}
    if req.env:
        if ctx:
            ctx.progress(0.2, "Pintando el lugar…")
        env_scene, sky = factory.build_env(req.env, size, seed)
        env_out = npr.stylize(env_scene, cap, size=size, bg=sky, painted_bg=cap.mode in ("painterly", "smooth"), seed=seed, shadow=False,
                              broken=0.55 * npr.texture_richness(cap))             # el follaje y el suelo piden más color roto que los personajes
        bg_img = env_out.image()
        rep["env_strokes"] = env_out.report.get("n_strokes")
    if req.assets:
        if ctx:
            ctx.progress(0.5, "Pintando los personajes…")
        parts = [sdf.place(factory.build_scene(a, seed + i), s=s, dx=dx, dy=dy + (0.1 if req.env else 0.0)) for i, (a, dx, s, dy, k) in enumerate(_place_layout(req))]
        out = npr.stylize(sdf.merge(*parts), cap, size=size, bg=bg_img, painted_bg=False if bg_img is not None else None, seed=seed, shadow=True)
        img = out.image()
        rep.update({"subject_strokes": out.report.get("subject_strokes"), "n_strokes": out.report.get("n_strokes"), "seconds": out.report.get("seconds")})
    else:
        img = bg_img
    arr = np.clip(np.asarray(img) * 255 + 0.5, 0, 255).astype(np.uint8)
    return Image.fromarray(arr), rep


def _save_png(ws: Workspace, project: str | None, name: str, image: Image.Image) -> str:
    d = ws.output_dir(project) if project else paths.sub("cache")
    f = d / name
    image.save(f, "PNG")
    return f.name


def run_paint(ctx, p):
    ws = ctx.ws
    text = _text(p, "text", required=True, maxlen=3000)
    size = _int(p, "size", 128, 1024, 384)
    seed = _int(p, "seed", 0, 2**31 - 1, 0)
    ds = ws.dataset(_text(p, "dataset", default="default"))
    req = parser.parse(text, resolve=exists_fn(ds))
    if req.unresolved_refs:
        raise JobError(f"No encuentro estas referencias en el conjunto: {', '.join(map(str, req.unresolved_refs))}")
    cap = style_from(ws, p, req)
    ctx.progress(0.1, f"Estilo «{cap.name}» ({cap.mode}).")
    img, rep = paint_request(ws, req, cap, size=size, seed=seed, grid=_get(p, "grid"), ctx=ctx)
    project = _get(p, "project") or None
    fname = _save_png(ws, project, f"pintura-{_slug(cap.name, 'estilo')}-{seed}-{int(time.time()) % 100000}.png", img) if project else None
    if not project:
        buf = paths.sub("cache") / f"pintura-{int(time.time())}.png"
        img.save(buf, "PNG")
        fname = buf.name
    return {"file": fname, "project": project, "size": list(img.size), "report": rep, "request": req.to_dict(), "style": {"id": cap.id, "name": cap.name, "mode": cap.mode}}


def run_repaint(ctx, p):
    """Repinta una referencia con el estilo elegido usando trazos propios y la compara contra la original (lado a lado + métricas)."""
    ws = ctx.ws
    ds = ws.dataset(_text(p, "dataset", default="default"))
    seq = _int(p, "seq", 1, 10**9, 1)
    size = _int(p, "size", 128, 768, 320)
    try:
        item = ds.get(seq)
    except KeyError as e:
        raise JobError(str(e).strip("'\"")) from e
    if not item.has_pixels:
        raise JobError(f"la {item.label} es solo de rasgos")
    cap = style_from(ws, p)
    ctx.progress(0.1, f"Preparando la {item.label}…")
    rgb, alpha = ds.load(seq)
    img = rgb * alpha[..., None] + (1 - alpha[..., None])
    from ..vision.imageio import fit_side
    target = fit_side(img.astype(np.float32), size)
    extra: dict = {}
    if cap.mode == "pixel":
        # pixel art no se pinta con trazos: se reduce a la rejilla del estilo y se cuantiza a sus rampas (cada paso queda en el registro)
        ctx.progress(0.3, "Pasando a pixel art…")
        grid = _int(p, "grid", 16, 256, int(np.clip((cap.pixel or {}).get("grid_w") or 64, 32, 128)))
        art = pixelart.pixelize_image(target, cap, pixelart.spec_from_capsule(cap, grid=grid))
        rgb_small, _ = art.rgba()
        th, tw = target.shape[:2]
        up = Image.fromarray(np.clip(rgb_small * 255 + 0.5, 0, 255).astype(np.uint8)).resize((tw, th), Image.NEAREST)
        result = np.asarray(up, np.float32) / 255.0
        n_strokes = None
        extra = {"grid": list(art.size), "colors": art.used_colors()}
    else:
        dna = cap.dna()
        dna.seed = _int(p, "seed", 0, 2**31 - 1, 0)
        ctx.progress(0.2, "Pintando con trazos…")
        out = painter.paint_image(target, dna, progress=lambda *a: ctx.check(), time_budget=_int(p, "seconds", 5, 600, 120))
        result = out.image()
        n_strokes = len(out.strokes)
    ctx.progress(0.9, "Comparando con la original…")
    rep = metrics.compare_images(target, result)
    side = Image.new("RGB", (target.shape[1] * 2 + 8, target.shape[0]), (255, 255, 255))
    side.paste(Image.fromarray(np.clip(target * 255 + 0.5, 0, 255).astype(np.uint8)), (0, 0))
    side.paste(Image.fromarray(np.clip(result * 255 + 0.5, 0, 255).astype(np.uint8)), (target.shape[1] + 8, 0))
    project = _get(p, "project") or None
    fname = _save_png(ws, project, f"lado-a-lado-imagen{seq}-{int(time.time()) % 100000}.png", side) if project else None
    if not project:
        f = paths.sub("cache") / f"lado-a-lado-{seq}-{int(time.time())}.png"
        side.save(f, "PNG")
        fname = f.name
    return {"file": fname, "project": project, "metrics": json.loads(jsonio.dumps(rep)),
            "strokes": n_strokes, "style": {"id": cap.id, "name": cap.name, "mode": cap.mode}, **extra}


def run_decompose(ctx, p):
    """Una imagen → borradores de iluminación, personaje y entorno (con lo que se midió y lo que se estimó)."""
    ws = ctx.ws
    ds = ws.dataset(_text(p, "dataset", default="default"))
    seq = _int(p, "seq", 1, 10**9, 1)
    try:
        path = ds.path(seq)
    except (KeyError, ValueError) as e:
        raise JobError(str(e).strip("'\"")) from e
    ctx.progress(0.2, f"Analizando la imagen {seq}…")
    dec = multi.decompose(path)
    asset = multi.to_asset_spec(dec)
    env = multi.to_env_spec(dec)
    return {"decomposition": json.loads(jsonio.dumps(dec)), "asset": asset.to_dict() if asset else None, "env": env.to_dict() if env else None}


# ------------------------------------------------------------------ juegos
def spec_for_project(ws: Workspace, project: dict, p: dict | None = None) -> GameSpec:
    """GameSpec de un proyecto: nombre, idioma y semilla del proyecto; paleta del estilo elegido."""
    p = p or {}
    base = dict(project.get("spec") or {})
    base.update({k: v for k, v in (_get(p, "spec") or {}).items()})
    cap = project_style(ws, project["id"])
    if "palette" not in base and cap is not None:
        base["palette"] = [c["hex"] for c in cap.palette[:5]]
        base.setdefault("style_name", cap.name)
    base.setdefault("name", project["name"])
    base.setdefault("lang", (project.get("platform") or {}).get("lang", "es"))
    base.setdefault("seed", 7)
    try:
        spec = GameSpec.from_dict(base)
    except TypeError as e:
        raise JobError(f"spec inválida: {e}") from e
    errs = spec.validate()
    if errs:
        raise JobError("La especificación del juego no es válida: " + "; ".join(errs))
    return spec


def cached_research(ws: Workspace) -> dict | None:
    f = paths.sub("cache") / "research_roblox.json"
    if f.exists():
        try:
            return jsonio.read_json(f)
        except (ValueError, OSError):
            return None
    return None


def run_roblox_game(ctx, p):
    """Genera el proyecto Rojo del juego «coleccionista», lo verifica si están las herramientas, y lo empaqueta en un zip descargable."""
    ws = ctx.ws
    project = ws.project_get(_text(p, "project", required=True, maxlen=40))
    spec = spec_for_project(ws, project, p)
    research = cached_research(ws) if _get(p, "with_research", True) else None
    out_dir = ws.output_dir(project["id"]) / f"juego-{_slug(spec.name)}"
    if out_dir.exists():
        shutil.rmtree(out_dir)
    ctx.progress(0.1, "Escribiendo el proyecto…")
    rep = rojo.export_collector(spec, out_dir, research=research)
    verification = None
    if bool(_get(p, "verify", True)):
        ctx.progress(0.4, "Verificando (rojo, lune, stylua, selene)…")
        verification = rojo.verify(out_dir, progress=lambda m: ctx.progress(None, m))
    ctx.progress(0.9, "Empaquetando…")
    zname = f"{out_dir.name}-rojo.zip"
    zpath = ws.output_dir(project["id"]) / zname
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(out_dir.rglob("*")):
            if f.is_file() and f.suffix not in (".rbxl", ".rbxlx") and f.name != "sourcemap.json":
                z.write(f, f"{out_dir.name}/{f.relative_to(out_dir).as_posix()}")
    shutil.rmtree(out_dir)
    return {"zip": zname, "project": project["id"], "files": rep["files"], "title": rep["title"], "format": rep["format"], "verification": verification, "with_research": research is not None}


GODOT_EXPORT_LABELS = {"linux": "Linux", "windows": "Windows", "macos": "macOS", "web": "Web", "android-apk": "Android (APK de prueba)", "android-aab": "Android (AAB)"}
# Lo que `producir` exporta solo, según el formato de entrega elegido: solo lo que una máquina Linux sin SDK puede armar de verdad.
# macOS (hay que firmar y notarizar con la cuenta de la persona) y Android (necesita el SDK y su llave de firma) quedan como preset preparado.
GODOT_AUTO_EXPORTS = {"steam": ("linux", "windows"), "play_store": (), "other": {"web": ("web",), "desktop": ("linux", "windows"), "itch": ("web", "linux", "windows")}}


def godot_auto_exports(platform_answers: dict) -> list[str]:
    pl = platform_answers.get("platform")
    v = GODOT_AUTO_EXPORTS.get(pl, ())
    if isinstance(v, dict):
        v = v.get(platform_answers.get("target"), ())
    return list(v)


EJECUTABLES = (".x86_64", ".arm64", ".sh", ".appimage", ".command")


def _zip_add(z: zipfile.ZipFile, f: Path, arcname: str) -> None:
    """Agrega un archivo conservando el bit de ejecución. Windows no lo guarda en el disco: ahí se marcan por nombre los ejecutables que Godot exporta para Linux y macOS
    (si no, quien baja el zip en Linux tendría que hacerles chmod +x a mano)."""
    info = zipfile.ZipInfo.from_file(f, arcname)
    info.compress_type = zipfile.ZIP_DEFLATED
    if f.name.lower().endswith(EJECUTABLES):
        info.external_attr = (stat.S_IFREG | 0o755) << 16
    with open(f, "rb") as src, z.open(info, "w") as dst:
        shutil.copyfileobj(src, dst, 1 << 20)


def _zip_tree(zpath: Path, root: Path, arc_root: str, skip=lambda rel: False) -> int:
    """Zip de una carpeta (conserva el bit de ejecución). Devuelve la cantidad de archivos."""
    n = 0
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(root.rglob("*")):
            rel = f.relative_to(root).as_posix()
            if f.is_file() and not skip(rel):
                _zip_add(z, f, f"{arc_root}/{rel}")
                n += 1
    return n


def run_godot_game(ctx, p):
    """Genera el proyecto de Godot del juego (2D, 3D o híbrido) con el arte pintado con el estilo del proyecto, lo verifica con el motor si está
    (importa, pruebas unitarias, un robot lo juega con la física real, calibración de color en 3D) y lo empaqueta en un zip. Opcional: exporta ejecutables y prueba el de Linux."""
    ws = ctx.ws
    project = ws.project_get(_text(p, "project", required=True, maxlen=40))
    pid = project["id"]
    plat = project.get("platform") or {}
    dimension = _text(p, "dimension", maxlen=10) or str(plat.get("dimension") or "")
    if dimension not in godot_project.DIMENSIONS:
        raise JobError("Falta elegir 2D, 3D o híbrido: respondé el cuestionario de plataforma o pasá «dimension» (2d, 3d o hybrid).")
    mode = "platformer2d" if dimension == "2d" else "explore3d"
    exports = _get(p, "exports")
    if exports is None:
        exports = []
    if not isinstance(exports, (list, tuple)) or not all(isinstance(x, str) for x in exports):
        raise JobError("exports: tiene que ser una lista de formatos")
    bad = [x for x in exports if x not in godot_project.EXPORT_TARGETS]
    if bad:
        raise JobError(f"exports: formato desconocido {bad[0]!r} (opciones: {', '.join(godot_project.EXPORT_TARGETS)})")
    exports = list(dict.fromkeys(exports))
    levels = _text(p, "levels", maxlen=20) or None
    if levels is not None and not all(x.strip().isdigit() for x in levels.split(",")):
        raise JobError("levels: números de nivel separados por comas, p. ej. 1,2")
    quick = bool(_get(p, "quick", False))
    do_verify = bool(_get(p, "verify", True))
    spec = spec_for_project(ws, project, p)
    cap = project_style(ws, pid)
    research = cached_research(ws) if _get(p, "with_research", True) else None
    base = f"juego-{_slug(spec.name)}-godot-{dimension}"
    cache = paths.sub("cache")
    for old in cache.glob("godot-obra-*"):                 # restos de un trabajo que se cortó (cerraron el servidor a la mitad)
        if old.is_dir() and time.time() - old.stat().st_mtime > 6 * 3600:
            shutil.rmtree(old, ignore_errors=True)
    work = Path(tempfile.mkdtemp(prefix="godot-obra-", dir=cache))
    try:
        out_dir = work / base
        ctx.progress(0.02, "Armando el proyecto de Godot…")
        rep = godot_project.export_project(spec, cap, out_dir, mode=mode, dimension=dimension, quick=quick, research=research, progress=lambda f, m: ctx.progress(0.02 + 0.5 * f, m))
        verification = None
        if do_verify:
            ctx.progress(0.55, "Verificando con Godot…")
            verification = godot_project.verify(out_dir, progress=lambda m: ctx.progress(None, m), levels_arg=levels)
        builds = []
        for i, target in enumerate(exports):
            ctx.progress(0.75 + 0.15 * i / max(1, len(exports)), f"Exportando {GODOT_EXPORT_LABELS.get(target, target)}…")
            r = godot_project.export(out_dir, target)
            b = {"target": target, "label": GODOT_EXPORT_LABELS.get(target, target), "status": r["status"], "bytes": r.get("bytes"), "seconds": r.get("seconds"), "tail": r.get("tail", ""), "run": None}
            if r["status"] == "pasó":
                ctx.progress(None, f"Probando el ejecutable de {b['label']}…")
                b["run"] = godot_project.selftest_build(out_dir, target, levels=(levels or "1").split(",")[0]) if do_verify else {"status": "omitido", "why": "Pediste no verificar."}
                bdir = out_dir / "build" / godot_project.EXPORT_TARGETS[target][1].split("/")[0]
                bzip = work / f"{base}-{target}.zip"
                _zip_tree(bzip, bdir, f"{base}-{target}")
                shutil.move(str(bzip), str(ws.output_dir(pid) / bzip.name))
                b["zip"] = bzip.name
            builds.append(b)
        ctx.progress(0.93, "Empaquetando…")
        zname = f"{base}.zip"
        zpath = work / zname
        nfiles = _zip_tree(zpath, out_dir, base, skip=lambda rel: rel.startswith((".godot/", "build/")))
        shutil.move(str(zpath), str(ws.output_dir(pid) / zname))
        return {"zip": zname, "project": pid, "mode": mode, "dimension": dimension, "title": rep["title"], "files": nfiles, "levels": rep["levels"], "bytes": (ws.output_dir(pid) / zname).stat().st_size,
                "quick": quick, "verification": verification, "builds": builds, "with_research": research is not None}
    finally:
        shutil.rmtree(work, ignore_errors=True)


# ------------------------------------------------------------------ investigación
def _polite(home=None) -> Polite:
    return Polite(solo_confiables=True, home=home)


def run_learn(ctx, p):
    """«Aprender una técnica»: términos del glosario, búsqueda en fuentes seguras y GitHub, y fichas con su procedencia."""
    from ..research import aprender

    def avance(f, m):
        ctx.check()
        ctx.progress(f, m)

    return aprender.aprender(ctx.ws.home, _text(p, "text", required=True, maxlen=200), check=ctx.check, progress=avance)


def run_research_roblox(ctx, p):
    n = _int(p, "n", 10, 60, 40)
    ctx.progress(0.1, "Consultando los listados públicos de Roblox…")
    try:
        rep = research_roblox_mod.research(_polite(), n=n)
    except FetchError as e:
        raise JobError(f"No se pudo consultar Roblox ({e.kind}). Probá más tarde; no se insiste para no sobrecargar el servicio.") from e
    rep["queried_at_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    jsonio.write_json(paths.sub("cache") / "research_roblox.json", rep)
    brief = design.brief(rep)
    return {"brief": brief, "n": rep["n"]}


def run_research_images(ctx, p):
    """Busca imágenes en fuentes abiertas y las analiza EN MEMORIA: no se guardan los píxeles, solo los rasgos y la procedencia."""
    query = _text(p, "query", required=True, maxlen=120)
    srcs = _get(p, "sources") or ["cleveland", "artic"]
    if not isinstance(srcs, list) or not srcs or not all(s in research_sources.ADAPTERS for s in srcs):
        raise JobError("sources: lista con " + ", ".join(research_sources.ADAPTERS))
    n = _int(p, "n", 1, 12, 4)
    store_in = _get(p, "store_in")
    client = _polite()
    ctx.progress(0.1, f"Buscando «{query}»…")
    cands, errors = research_sources.search(client, query, tuple(srcs), n, public_domain_only=bool(_get(p, "public_domain_only", True)))
    _note_health(ctx.ws, srcs, errors, cands)
    results = []
    for i, c in enumerate(cands[:n]):
        ctx.progress(0.2 + 0.7 * i / max(1, n), f"Analizando {i + 1}/{min(n, len(cands))}…")
        try:
            analysis = research_images_mod.analyze_image_url(client, c.image_url, source=c.provenance(), compact=True)
        except FetchError as e:
            results.append({"title": c.title, "creator": c.creator, "license": c.license, "page_url": c.page_url, "source": c.source, "error": f"{e.kind}"})
            continue
        feat = analysis["features"]                         # solo rasgos derivados (sin píxeles) + la procedencia en analysis["source"]
        row = {"title": c.title, "creator": c.creator, "license": c.license, "page_url": c.page_url, "source": c.source,
               "palette": [x["hex"] for x in feat["palette"][:6]], "style_guess": feat["style_guess"]["label"], "style_guess_kind": feat["style_guess"]["kind"],
               "shading": feat["lighting"].get("shading_style"), "pixel_art": bool((feat.get("pixel_art") or {}).get("is_pixel_art")), "outlined": bool((feat.get("lines") or {}).get("outlined"))}
        if store_in:
            it = ws_dataset_add_features(ctx.ws, store_in, {**feat, "provenance": analysis["source"]}, c)
            row["stored_as"] = it.label
        results.append(row)
    return {"query": query, "results": results, "errors": errors, "sources": list(srcs), "stored": bool(store_in), "pixels_saved": False,
            "note": "Las imágenes se analizaron en memoria; no se guardó ningún píxel, solo rasgos y la procedencia (autor, licencia, enlace)."}


def _note_health(ws, srcs, errors, cands) -> None:
    """Anota qué pasó con cada fuente (para «Qué sabe hacer Kernel»). Si no se puede escribir, la búsqueda sigue igual."""
    try:
        research_health.record_search(ws.home, srcs, errors, cands)
    except Exception:   # noqa: BLE001 — la salud es un dato de cortesía
        pass


PROBE_QUERY = "portrait"             # una palabra neutra: la prueba no lleva ningún dato de la persona


def run_research_probe(ctx, p):
    """«Probar el buscador»: consulta DE VERDAD cada fuente con una búsqueda corta y anota qué pasó (anda, la fuente no lo permite, limita los pedidos, no respondió)."""
    srcs = _get(p, "sources") or list(capabilities_mod.SOURCES)
    if not isinstance(srcs, list) or not srcs or not all(s in research_sources.ADAPTERS for s in srcs):
        raise JobError("sources: lista con " + ", ".join(research_sources.ADAPTERS))
    client = _polite()
    for i, s in enumerate(srcs):
        ctx.progress(0.05 + 0.9 * i / len(srcs), f"Probando {s}…")
        cands, errors = research_sources.search(client, PROBE_QUERY, (s,), 2, public_domain_only=False)
        _note_health(ctx.ws, (s,), errors, cands)
    return {"sources": research_health.summary(ctx.ws.home, tuple(srcs)), "query": PROBE_QUERY,
            "note": "Es una consulta real, con identificación honesta y pocos pedidos; lo que anda hoy puede no andar mañana."}


def capabilities(ws: Workspace | None = None) -> dict:
    """Lo que Kernel sabe hacer en ESTA máquina (sondas reales) y cómo le fue la última vez a cada fuente de búsqueda."""
    return capabilities_mod.status(ws.home if ws is not None else None)


def ws_dataset_add_features(ws: Workspace, name: str, desc: dict, cand):
    if not NAME_RX.match(name):
        raise JobError("nombre de conjunto inválido")
    return ws.dataset(name).add_features_only(desc, url=cand.page_url, author=cand.creator, license=cand.license, origin="research", note=cand.title[:120], tags=["research"])


# ------------------------------------------------------------------ todo junto
def run_produce(ctx, p):
    """«Compilar»: toma el proyecto (referencias, estilo, descripción, plataforma) y produce lo que corresponde, paso a paso."""
    ws = ctx.ws
    pid = _text(p, "project", required=True, maxlen=40)
    project = ws.project_get(pid)
    plat = project.get("platform") or {}
    steps, files, skipped = [], [], []
    if project.get("brief", "").strip():
        ctx.progress(0.05, "Pintando lo que describiste…")
        res = run_paint(ctx, {"project": pid, "text": project["brief"], "dataset": project.get("dataset", "default"), "size": _int(p, "size", 128, 1024, 384), "seed": _int(p, "seed", 0, 2**31 - 1, 0)})
        steps.append({"step": "paint", **{k: res[k] for k in ("file", "size")}})
        files.append(res["file"])
    else:
        skipped.append({"step": "paint", "reason": "el proyecto no tiene descripción"})
    if plat.get("platform") == "roblox":
        ctx.progress(0.4, "Generando el juego de Roblox…")
        res = run_roblox_game(ctx, {"project": pid, "verify": bool(_get(p, "verify", True))})
        steps.append({"step": "roblox_game", "zip": res["zip"], "verified": bool(res["verification"] and res["verification"].get("ok"))})
        files.append(res["zip"])
    elif plat.get("platform") and not plat.get("dimension"):
        skipped.append({"step": "godot_project", "reason": "no elegiste 2D, 3D o híbrido (respondé el cuestionario de plataforma)"})
    elif plat.get("platform"):
        ctx.progress(0.4, "Generando el proyecto de Godot…")
        res = run_godot_game(ctx, {"project": pid, "verify": bool(_get(p, "verify", True)), "quick": bool(_get(p, "quick", False)), "exports": godot_auto_exports(plat)})
        v = res["verification"]
        steps.append({"step": "godot_project", "zip": res["zip"], "dimension": res["dimension"], "verified": (v or {}).get("ok"),     # True / False / None (no se verificó: sin Godot o pediste no verificar)
                      "builds": [{k: b.get(k) for k in ("target", "label", "status", "zip")} | {"run": (b.get("run") or {}).get("status")} for b in res["builds"]]})
        files.append(res["zip"])
        files += [b["zip"] for b in res["builds"] if b.get("zip")]
    else:
        skipped.append({"step": "platform", "reason": "no elegiste plataforma (respondé el cuestionario)"})
    return {"project": pid, "steps": steps, "files": files, "skipped": skipped}


def run_b0(ctx, p):
    """Diagnóstico B0 (prueba de humo rápida de las 10 comprobaciones). No sustituye la corrida `full`."""
    from ..evaluation import b0
    rep = b0.run("quick", None, log=lambda s: ctx.progress(None, s))
    return {"gate": rep["summary"]["gate"], "summary": rep["summary"], "checks": [{"id": c["id"], "name": c.get("name"), "status": c["status"], "seconds": c.get("seconds")} for c in rep["checks"]]}


def run_train_character(ctx, p):
    """Entrenar un personaje o escenario (ver server/characters.py)."""
    from . import characters

    return characters.run_train(ctx, p)


def run_blender_render(ctx, p):
    """Render realista con Blender de un entrenamiento con modelo 3D (ver server/characters.py)."""
    from . import characters

    return characters.run_blender(ctx, p)


def run_replica(ctx, p):
    """Réplica de una imagen de un personaje (ver server/characters.py)."""
    from . import characters

    return characters.run_replica(ctx, p)


def run_replica_extra(ctx, p):
    from . import characters
    return characters.run_replica_extra(ctx, p)


def run_escena(ctx, p):
    """Escenas 3D: render, Godot, plano animado y entrenamiento (ver server/escenas.py)."""
    from . import escenas
    return escenas.run_job(ctx, p)


def run_game_create(ctx, p):
    """El juego de un proyecto (juegos/crear.py): diseñar, escribir en Godot, jugarlo con el robot y anotar la evidencia."""
    from ..juegos import crear
    from ..proyecto.memoria import Proyecto

    res = crear.crear(Proyecto.abrir(str(p.get("game") or "")), progress=ctx.progress, quick=bool(p.get("quick")))
    return {"game": p.get("game"), "levels": res["niveles"], "mechanics": res["mecanicas"], "tested": res["probado"], "passed": res["pasa"], "zip": res["zip"]}


def run_academia(ctx, p):
    """La Academia: aprender sin calcar, cuerpo completo, 3D, pruebas 2 y 3 (ver server/academia.py)."""
    from . import academia
    return academia.run_job(ctx, p)


def run_dibujar(ctx, p):
    """La hoja del protagonista de un proyecto de juego: lo que dice el pedido del proyecto y lo que se escriba ahora."""
    from ..dibujo import hoja
    from ..proyecto.memoria import Proyecto
    proyecto = Proyecto.abrir(_text(p, "game", required=True))
    pedido = [r.get("texto", "") for r in proyecto.leer("requisitos") if r.get("area") == "personaje"]
    texto = ". ".join(pedido + [_text(p, "text", maxlen=3000, default="")]).strip(". ")

    def avance(f, m):
        ctx.check()
        ctx.progress(f, m)

    r = hoja.producir(texto, proyecto.carpeta / "hoja", progress=avance, acabado=_text(p, "finish", maxlen=10, default="auto"))
    return {"game": p["game"], "nombre": r["ficha"]["nombre"], "archivos": r["archivos"]}


def run_techniques(ctx, p):
    """«Consultar el recetario»: términos por palabra; cada uno con lo que es, si cambia el dibujo y dónde leer más."""
    from ..lengua import glosario
    hallados = glosario.buscar(_text(p, "text", maxlen=100), con_efecto=bool(_get(p, "only_effect", False)))
    enlaces = glosario.fuentes()
    return {"total": len(glosario.terminos()), "with_effect": sum(1 for d in glosario.terminos() if d["efecto"]), "found": len(hallados),
            "terms": [{**d, "fuente": enlaces.get(d["es"])} for d in hallados[:_int(p, "n", 1, 2000, 60)]]}


RUNNERS = {"techniques": run_techniques, "learn": run_learn, "dibujar": run_dibujar, "game_create": run_game_create, "academia": run_academia, "escena": run_escena, "replica": run_replica, "replica_extra": run_replica_extra, "blender_render": run_blender_render, "train_character": run_train_character, "capsule_import_git": run_capsule_import_git, "fit": run_fit, "paint": run_paint, "repaint": run_repaint, "decompose": run_decompose, "roblox_game": run_roblox_game, "godot_game": run_godot_game, "research_roblox": run_research_roblox,
           "research_images": run_research_images, "research_probe": run_research_probe, "produce": run_produce, "b0": run_b0}
