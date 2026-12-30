"""Operaciones de «Mis personajes» para la aplicación web, el MCP y la cola de trabajos: fichas, imágenes, correcciones, entrenar y ver.

Todo pasa por `character.library.Library` (una por instalación); acá solo se validan los pedidos y se arman las respuestas."""
from __future__ import annotations

import json
import io

from PIL import Image

from ..character import trainer
from ..character.library import KINDS, TYPES, CharacterError, Library
from ..core import jsonio
from ..semantic import orders
from .jobs import JobError
from .workspace import Workspace

QUALITIES = ("rapida", "normal", "exhaustiva")
MODES = ("obra", "estudio")           # «obra»: dibuja algo nuevo desde la ficha de diseño (no copia) · «estudio»: repinta tu imagen mirándola y mide el parecido
FILE_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".webp": "image/webp", ".gif": "image/gif", ".glb": "model/gltf-binary", ".ora": "image/openraster",
              ".bin": "application/octet-stream", ".json": "application/json"}


def library(ws: Workspace) -> Library:
    """La biblioteca de personajes de este espacio de trabajo (se crea una vez: guarda abiertas las bases de cada ficha)."""
    with ws._lock:                       # dos pedidos a la vez no pueden crear dos bibliotecas (cada una con sus bases abiertas)
        lib = getattr(ws, "_characters", None)
        if lib is None:
            lib = ws._characters = Library()
    return lib


def _str(body: dict, key: str, maxlen: int, default: str = "") -> str:
    v = body.get(key, default)
    if v is None:
        v = default
    if not isinstance(v, str) or len(v) > maxlen:
        raise CharacterError(f"«{key}» tiene que ser texto de hasta {maxlen} caracteres")
    return v.strip()


def _body(body) -> dict:
    if not isinstance(body, dict):
        raise CharacterError("el pedido tiene que ser un objeto {campo: valor}")
    return body


# ---------------------------------------------------------------- fichas
def overview(ws: Workspace) -> dict:
    return {"characters": library(ws).headers(), "kinds": KINDS, "types": TYPES, "qualities": QUALITIES}


def create(ws: Workspace, body) -> dict:
    body = _body(body)
    lib = library(ws)
    meta = lib.create(_str(body, "name", 60), kind=_str(body, "kind", 20, "auto") or "auto", type_=_str(body, "type", 10, "auto") or "auto",
                      brief=_str(body, "brief", 4000), source=_str(body, "source", 200))
    return lib.header(meta)


def update(ws: Workspace, cid: str, body) -> dict:
    body = _body(body)
    unknown = set(body) - {"name", "kind", "type", "brief", "source", "main"}
    if unknown:
        raise CharacterError(f"campo desconocido: {', '.join(sorted(unknown))}")
    main = body.get("main")
    if main is not None and (isinstance(main, bool) or not isinstance(main, int)):
        raise CharacterError("la imagen principal es un número")
    lib = library(ws)
    return lib.header(lib.update(cid, **body))


def delete(ws: Workspace, cid: str) -> bool:
    return library(ws).delete(cid)


def _cached_analysis(lib: Library, cid: str, seq: int) -> dict | None:
    f = lib.dir(cid) / "cache" / str(int(seq)) / "analysis.json"
    if not f.exists():
        return None
    try:
        return jsonio.read_json(f)
    except (ValueError, OSError):
        return None


def _view_of(facing: str | None, override=None) -> str:
    """La vista que muestra la interfaz (de frente / de perfil / de espaldas) a partir de hacia dónde mira lo medido; lo que eligió la persona manda."""
    if override in ("front", "side", "back"):
        return override
    return "front" if facing in (None, "front") else "side"


def _cached_seen(lib: Library, cid: str, seq: int) -> dict | None:
    """Lo último que «Obra nueva» vio en esa imagen (si ya la miró): vista, si es personaje y los avisos."""
    f = lib.dir(cid) / "cache" / str(int(seq)) / "see" / "see.json"
    if not f.exists():
        return None
    try:
        d = jsonio.read_json(f)
        o = lib.get(cid)["refs"].get(str(int(seq)), {})
        return {"view": _view_of(d.get("facing"), o.get("view")), "looks": d.get("kind"), "warnings": d.get("warnings", [])}
    except (ValueError, OSError, KeyError):
        return None


def detail(ws: Workspace, cid: str) -> dict:
    lib = library(ws)
    meta = lib.get(cid)
    learned = meta.get("learned", {})
    trained = set(learned.get("refs", []))
    images = []
    for item in lib.refs(cid).items():
        if not item.has_pixels:
            continue
        entry = {"seq": item.seq, "width": item.width, "height": item.height, "name": item.note, "trained": item.seq in trained}
        a = _cached_seen(lib, cid, item.seq) or _cached_analysis(lib, cid, item.seq)
        if a:
            entry.update(view=a.get("view"), looks=a.get("looks", a.get("cut", {}).get("kind")), warnings=a.get("warnings", a.get("cut", {}).get("warnings", [])))
        images.append(entry)
    runs = []
    for r in reversed(meta.get("runs", [])):
        folder = lib.dir(cid) / "runs" / r["id"]
        if (folder / "run.json").exists():
            runs.append(dict(r, cover=next((n for n in ("recon.png", "obra.png") if (folder / n).exists()), None)))
    header = lib.header(meta)
    return dict(header, brief=meta.get("brief", ""), main=meta.get("main"), images=images, runs=runs,
                learned={"style": learned.get("style"), "environment": learned.get("environment"), "poses": len(learned.get("poses", [])),
                         "views": learned.get("views", {}), "refs": sorted(trained)})


# ---------------------------------------------------------------- imágenes
def add_image(ws: Workspace, cid: str, data: bytes, *, filename: str = "", origin: str = "user") -> dict:
    limit = ws.settings()["max_upload_mb"] * 1024 * 1024
    if not data:
        raise CharacterError("el archivo está vacío")
    if len(data) > limit:
        raise CharacterError(f"el archivo pesa más de {ws.settings()['max_upload_mb']} MB (límite configurable en Ajustes)")
    return library(ws).add_image(cid, data, filename=filename[:200], origin=origin[:60] or "user")


VIDEO_MIN_MB = 200                        # un video pesa más que una foto: aunque el límite de imágenes sea chico, esto deja pasar hasta 200 MB (se lee de a pedazos, no se carga entero)


def add_video(ws: Workspace, cid: str, path, *, filename: str = "", want: int = 12) -> dict:
    """Saca cuadros repartidos de un video (o animación) que la persona compartió, descarta los casi idénticos y suma cada uno como una imagen del personaje."""
    from ..research import video

    try:
        res = video.frames_from_file(path, want)
    except video.VideoError as e:
        raise CharacterError(str(e)) from None
    lib = library(ws)
    seqs, news = [], 0
    for i, im in enumerate(res["frames"], 1):
        r = lib.add_image(cid, video.png_bytes(im), filename=f"{str(filename)[:150]} · cuadro {i}", origin="video")
        seqs.append(r["seq"])
        news += 1 if r["new"] else 0
    return {"new": news > 0, "seq": seqs[0], "kind": "video" if res["kind"] == "video" else "animation", "frames": len(res["frames"]), "added": news, "seqs": seqs, "read": res["read"],
            "dropped": res["dropped"], "count": r["count"]}


def remove_image(ws: Workspace, cid: str, seq: int) -> None:
    library(ws).remove_image(cid, seq)


def thumbnail(ws: Workspace, cid: str, seq: int, side: int = 256) -> bytes:
    side = max(32, min(int(side), 2048))
    path = library(ws).ref_path(cid, seq)
    with Image.open(path) as im:
        im = im.convert("RGBA")
        im.thumbnail((side, side), Image.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, "PNG")
    return buf.getvalue()


def analysis(ws: Workspace, cid: str, seq: int) -> dict:
    """Lo que Kernel ve en una imagen (si hace falta, la mira ahora): puntos del esqueleto en fracciones, vista y avisos."""
    lib = library(ws)
    if lib.get(cid).get("kind") == "environment":                      # los escenarios siguen con el análisis de siempre
        a = lib.analysis(cid, seq, trainer.WORK_SIDE["normal"])
        h, w = a.mask.shape
        return {"seq": a.seq, "width": w, "height": h, "view": a.view, "looks": a.cut.get("kind"), "method": a.cut.get("method"),
                "joints": {n: [round(x / w, 5), round(y / h, 5)] for n, (x, y) in a.joints.items()}, "source": a.joints_source,
                "warnings": a.warnings, "score": a.score}
    from ..character import atelier, seeing

    sn = seeing.see(lib, cid, seq, atelier.SIDE["normal"])             # lo MISMO que mira «Obra nueva»: el personaje sin logos, números, íconos ni fondo
    h, w = sn.mask.shape
    o = lib.get(cid)["refs"].get(str(int(seq)), {})
    return {"seq": sn.seq, "width": w, "height": h, "view": _view_of(sn.facing, o.get("view")), "looks": sn.kind, "method": "personaje aislado",
            "joints": {n: [round(x / w, 5), round(y / h, 5)] for n, (x, y) in sn.joints.items()}, "source": sn.joints_source,
            "warnings": sn.warnings, "excluded": [{"id": e["id"], "name": e["name"], "reason": e["reason"]} for e in sn.excluded], "score": None}


def mask_png(ws: Workspace, cid: str, seq: int) -> bytes:
    lib = library(ws)
    if lib.get(cid).get("kind") == "environment":
        mask = lib.analysis(cid, seq, trainer.WORK_SIDE["normal"]).mask
    else:
        from ..character import atelier, seeing

        mask = seeing.see(lib, cid, seq, atelier.SIDE["normal"]).mask
    buf = io.BytesIO()
    Image.fromarray((mask.clip(0, 1) * 255 + 0.5).astype("uint8")).save(buf, "PNG")
    return buf.getvalue()


def corrections(ws: Workspace, cid: str, seq: int, body) -> dict:
    import base64
    import binascii

    body = _body(body)
    unknown = set(body) - {"view", "joints", "mask_add", "mask_remove", "reset", "include_excluded", "side"}
    if unknown:
        raise CharacterError(f"campo desconocido: {', '.join(sorted(unknown))}")

    def png(key):
        v = body.get(key)
        if v is None:
            return None
        if not isinstance(v, str):
            raise CharacterError(f"«{key}» es un PNG en base64")
        try:
            return base64.b64decode(v.split(",", 1)[-1], validate=True)
        except (binascii.Error, ValueError):
            raise CharacterError(f"«{key}» no es base64 válido") from None

    joints = body.get("joints")
    if joints is not None and not isinstance(joints, dict):
        raise CharacterError("los puntos van como {nombre: [x, y]}")
    mask_add = png("mask_add")
    inc = body.get("include_excluded")
    if inc is not None:                                      # «esto sí es del personaje»: la pieza que Kernel dejó afuera (logo, ícono, objeto) pasa a la máscara
        if isinstance(inc, bool) or not isinstance(inc, int) or not 1 <= inc <= 255:
            raise CharacterError("«include_excluded» es el número de la pieza que quedó afuera")
        from ..character import atelier, seeing

        side = body.get("side", atelier.SIDE["normal"])             # el tamaño con el que se miró en esa corrida: los números de pieza dependen de él
        if isinstance(side, bool) or side not in set(atelier.SIDE.values()):
            raise CharacterError("«side» no es un tamaño de trabajo conocido")
        sn = seeing.see(library(ws), cid, seq, side)
        if not any(e["id"] == inc for e in sn.excluded):
            raise CharacterError("esa pieza ya no está excluida")
        buf = io.BytesIO()
        Image.fromarray(((sn.excluded_ids == inc) * 255).astype("uint8")).save(buf, "PNG")
        mask_add = buf.getvalue()
    return library(ws).set_overrides(cid, seq, view=body.get("view"), joints=joints, mask_add=mask_add,
                                     mask_remove=png("mask_remove"), reset=bool(body.get("reset")))


# ---------------------------------------------------------------- entrenamientos
def run(ws: Workspace, cid: str, rid: str) -> dict:
    """El resultado de un entrenamiento; `can_render` dice si acá se puede hacer el render con Blender (hay modelo 3D y Blender instalado)."""
    from ..pro3d import blender

    data = library(ws).run(cid, rid)
    if blender.model_section(data):
        data["can_render"] = bool(blender.find())
    return data


def run_file(ws: Workspace, cid: str, rid: str, rel: str):
    """(ruta, tipo de contenido) de un archivo de un entrenamiento; solo de los tipos que Kernel genera."""
    path = library(ws).run_file(cid, rid, rel)
    ctype = FILE_TYPES.get(path.suffix.lower())
    if ctype is None:
        raise CharacterError("archivo inexistente")
    return path, ctype


def parse_order(body) -> dict:
    body = _body(body)
    text = _str(body, "text", 500)
    if _str(body, "mode", 10) == "obra":                     # «obra nueva»: lo que entiende el planificador (otro personaje, acción, cambios de ropa/colores)
        from ..agent import planner
        from ..character.mannequin import card as C

        pl = planner.plan(text, C.default_card())
        return {"understood": pl["understood"], "unparsed": pl["unparsed"], "entendidas": pl["entendidas"], "mode": pl["mode"], "notes": pl["notes"], "action": pl["action"], "clip": pl["clip"]}
    return orders.parse(text)


def train_settings(p: dict) -> dict:
    """Parámetros del trabajo «train_character» ya validados -> ajustes para `trainer.train` o `atelier.make`."""
    text = _str(p, "text", 500)
    order = orders.parse(text) if text else {}
    mode = _str(p, "mode", 10) or "obra"
    if mode not in MODES:
        raise JobError("mode: obra (obra nueva) o estudio")
    quality = _str(p, "quality", 12) or order.get("quality") or ("normal" if mode == "obra" else "exhaustiva")
    if quality not in QUALITIES:
        raise JobError("quality: rapida, normal o exhaustiva")
    budget = p.get("budget")
    if budget is not None and (isinstance(budget, bool) or not isinstance(budget, int) or not 5 <= budget <= 7200):
        raise JobError("budget: segundos entre 5 y 7200")
    seed = p.get("seed", 0)
    if isinstance(seed, bool) or not isinstance(seed, int) or not 0 <= seed < 2 ** 31:
        raise JobError("seed: número entero positivo")
    return {"quality": quality, "order": order, "budget": budget, "seed": seed, "character": _str(p, "with_character", 40) or None, "mode": mode, "text": text}


def run_blender(ctx, p: dict) -> dict:
    """Trabajo «blender_render»: el render realista de un entrenamiento que tiene modelo 3D (solo en una computadora con Blender)."""
    from ..core import jsonio
    from ..pro3d import blender

    p = _body(p)
    cid, rid, quality = _str(p, "character", 40), _str(p, "run", 60), _str(p, "quality", 12) or "normal"
    if not cid or not rid:
        raise JobError("faltan el personaje y el entrenamiento")
    if quality not in blender.QUALITY:
        raise JobError("quality: rapida, normal o alta")
    lib = library(ctx.ws)
    meta = lib.get(cid)
    folder = lib.run_dir(cid, rid)
    run = lib.run(cid, rid)
    try:
        section = blender.render_section(folder, run, quality=quality, progress=ctx.progress, check=ctx.check)
    except blender.BlenderError as e:
        raise JobError(str(e)) from None
    run = lib.run(cid, rid)                                   # se relee: el render tarda y no hay que pisar otro cambio
    run["sections"] = [s for s in run["sections"] if s["key"] != "blender"] + [section]
    jsonio.write_json(folder / "run.json", run)
    return {"character": cid, "name": meta["name"], "run": rid, "seconds": section["seconds"], "device": section["device"]}


def _replica_dir(lib, cid: str, seq: int):
    d = lib.dir(cid) / "replica" / str(int(seq))
    d.mkdir(parents=True, exist_ok=True)
    return d


def _regions(value, w: int, h: int):
    """Recuadros de medición opcionales {nombre: [x0, y0, x1, y1]}: ≤ 8, nombre ≤ 40 caracteres, 4 enteros dentro de la imagen; si no, JobError."""
    if value is None:
        return None
    if not isinstance(value, dict) or len(value) > 8:
        raise JobError("regions: hasta 8 recuadros {nombre: [x0, y0, x1, y1]}")
    out = {}
    for k, v in value.items():
        ok = (isinstance(k, str) and 0 < len(k) <= 40 and isinstance(v, (list, tuple)) and len(v) == 4
              and all(isinstance(n, int) and not isinstance(n, bool) for n in v))
        if not ok or not (0 <= v[0] < v[2] <= w and 0 <= v[1] < v[3] <= h):
            raise JobError(f"regions: el recuadro «{str(k)[:40]}» tiene que ser 4 enteros dentro de la imagen ({w}×{h})")
        out[k] = [int(n) for n in v]
    return out


def run_replica(ctx, p: dict) -> dict:
    """Trabajo «replica»: réplica de una imagen del personaje. Pixel art → polígonos sobre la cuadrícula; pintado → pinceladas (con la silueta que dejó la persona o la que midió Kernel).
    Verifica el repintado SIN la imagen y deja la comparación, las etapas, las capas y las medidas (también las malas)."""
    import numpy as np

    from ..character.replica import report
    from ..vision import pixelgrid

    p = _body(p)
    cid = _str(p, "character", 40)
    seq = p.get("seq")
    if not cid or isinstance(seq, bool) or not isinstance(seq, int):
        raise JobError("faltan el personaje y el número de imagen")
    lib = library(ctx.ws)
    meta = lib.get(cid)
    src = lib.ref_path(cid, seq)
    out = _replica_dir(lib, cid, seq)
    with Image.open(src) as im:
        arr = np.asarray(im.convert("RGB"), np.float32) / 255.0
    ctx.progress(0.05, "mirando la imagen")
    det = pixelgrid.detect(arr)
    if det.get("is_pixel_art") and not p.get("painted"):
        ctx.progress(0.15, "arte de píxeles: polígonos sobre la cuadrícula")
        rep = report.replicate(src, out, name="replica")
        kind = "pixel"
    else:
        ctx.progress(0.1, "imagen pintada: pinceladas de lo grande a lo fino")
        mask = _silueta_pintada(lib, cid, seq, arr.shape[:2])
        regions = _regions(p.get("regions"), arr.shape[1], arr.shape[0])
        rep = report.replicate_painted(src, None, out, name="replica", mask=mask, regions=regions, progress=lambda m: ctx.progress(min(0.9, 0.1 + 0.8 * m["pinceladas"] / 200000), m["pasada"]))
        kind = "painted"
    ctx.progress(0.95, "investigando referencias abiertas")
    inv = _investigar_replica(ctx, meta, kind, rep, bool(p.get("por_nombre")))
    try:
        med = out / "replica_medidas.json"
        data = json.loads(med.read_text(encoding="utf-8"))
        data["investigar"] = inv
        jsonio.write_json(med, data)
    except (OSError, ValueError):
        pass
    ctx.progress(0.97, "midiendo su estilo")
    try:
        _guardar_estilo(out, kind, rep, arr)
    except Exception as e:                                   # el estilo es un extra de la réplica: si no se pudo medir, la réplica igual vale
        jsonio.write_json(out / "estilo.json", {"tipo": kind, "descriptores": None, "motivo": str(e)[:200]})
    ctx.progress(0.98, "guardando")
    summary = {"engine": "0.4", "research": inv["status"], "character": cid, "name": meta["name"], "seq": seq, "kind": kind, "all_gates": bool(rep.get("all_gates", rep.get("todas"))), "strokes": rep.get("strokes", rep.get("pinceladas"))}
    jsonio.write_json(out / "resumen.json", summary)
    return summary


def _silueta_pintada(lib, cid: str, seq: int, shape) -> "np.ndarray":
    """Silueta (bool H×W) del personaje de una imagen PINTADA: la que midió Kernel al analizarla, al tamaño de la imagen y sin agujeros internos de < 25 px² (error del recorte, no del personaje)."""
    import numpy as np
    from scipy import ndimage as _ndi

    mask = lib.analysis(cid, seq, 1024).mask
    if mask.shape != tuple(shape):
        m = Image.fromarray((mask * 255).astype("uint8")).resize((shape[1], shape[0]), Image.BILINEAR)
        mask = np.asarray(m) > 127
    else:
        mask = mask > 0.5
    huecos, n_h = _ndi.label(~mask)
    tam = _ndi.sum(~mask, huecos, index=range(1, n_h + 1)) if n_h else []
    for i, t_ in enumerate(tam, 1):
        borde = (huecos == i)
        if t_ < 25 and not (borde[0].any() or borde[-1].any() or borde[:, 0].any() or borde[:, -1].any()):
            mask = mask | borde
    return mask


def _mascara_si_pintada(lib, cid: str, seq: int, out, src):
    """La silueta del personaje si la réplica de esta imagen es PINTADA (`resumen.json` dice «painted»); None si es pixel art o todavía no hay réplica (el 3D por capas mide al personaje con `seer`)."""
    try:
        kind = json.loads((out / "resumen.json").read_text(encoding="utf-8")).get("kind")
    except (OSError, ValueError):
        return None
    if kind != "painted":
        return None
    with Image.open(src) as im:
        w, h = im.size
    return _silueta_pintada(lib, cid, seq, (h, w))


REPLICA_FILES = ("replica_comparacion.png", "replica_etapas.png", "replica_replica.png", "replica_capa_escenario.png", "replica_capa_personaje.png", "replica_medidas.json",
                 "nuevo_comparacion.png", "nuevo_medidas.json", "replica_poses.png", "replica_poses.json", "replica_poses_hoja.png", "replica_poses_cebolla.png", "replica_poses.ora", "solido_vistas.png", "solido_medidas.json", "solido.glb", "solido_pbr.glb")


def _investigar_replica(ctx, meta: dict, kind: str, rep: dict, por_nombre: bool) -> dict:
    from ..character import replica_research

    return replica_research.investigar(meta.get("name", ""), rep, kind=kind, por_nombre=por_nombre, check=ctx.check)


def _guardar_estilo(out, kind: str, rep: dict, arr) -> None:
    """Deja `estilo.json` con los descriptores de estilo medidos de la imagen (colores, rampas, luz, contorno… en pixel art; pincelada, borde y luz en una pintada)."""
    import numpy as np

    from ..character.replica import seer
    from ..style import descriptores as D

    if kind == "painted":
        desc = rep.get("estilo")
    else:
        desc = D.pixel(seer.see((np.clip(arr, 0, 1) * 255 + 0.5).astype(np.uint8)))
    jsonio.write_json(out / "estilo.json", {"tipo": kind, "descriptores": {k: float(v) for k, v in (desc or {}).items() if isinstance(v, (int, float))} or None})


def styles_measured(ws: Workspace) -> dict:
    """Galería de estilos medidos en las réplicas de la persona: por imagen, sus descriptores y «qué lo hace icónico» (los que más lo separan de los otros estilos de su mismo tipo; con uno solo, no hay contra qué comparar y se dice)."""
    from ..style import descriptores as D

    lib = library(ws)
    items = []
    for meta in lib.headers():
        for f in sorted((lib.dir(meta["id"]) / "replica").glob("*/estilo.json")) if (lib.dir(meta["id"]) / "replica").is_dir() else []:
            try:
                e = json.loads(f.read_text(encoding="utf-8"))
            except ValueError:
                continue
            if e.get("descriptores"):
                items.append({"character": meta["id"], "name": meta["name"], "seq": int(f.parent.name), "tipo": e["tipo"], "descriptores": e["descriptores"]})
    for it in items:
        otros = [o for o in items if o is not it and o["tipo"] == it["tipo"]]
        it["iconico"] = []
        it["comparado_con"] = [f"{o['name']} · imagen {o['seq']}" for o in otros]
        if otros:
            comunes = [k for k in it["descriptores"] if all(k in o["descriptores"] for o in otros)]
            medio = {k: float(sum(o["descriptores"][k] for o in otros) / len(otros)) for k in comunes}
            it["iconico"] = D.icono({k: it["descriptores"][k] for k in comunes}, medio)
    return {"estilos": items, "nota": None if len(items) > 1 else "Con una sola imagen medida no hay contra qué comparar para decir qué lo hace icónico: hacé la réplica de otra."}


def run_replica_extra(ctx, p: dict) -> dict:
    """Trabajo «replica_extra»: lo que se hace con la réplica de una imagen. `modo`: «nuevo» (el mismo cuerpo con equipo nuevo, silueta nueva pintada con SU estilo medido), «poses» (otras poses y un ciclo de
    animación deformando los trazos del modelo) o «solido» (cuerpo → ropa → pincel en 3D, con choques medidos y GLB)."""
    import tempfile

    from ..character.replica import extras
    from ..style import resultado2

    p = _body(p)
    cid = _str(p, "character", 40)
    seq = p.get("seq")
    modo = p.get("modo")
    if not cid or isinstance(seq, bool) or not isinstance(seq, int) or modo not in ("nuevo", "poses", "solido"):
        raise JobError("faltan el personaje, el número de imagen y el modo (nuevo, poses o solido)")
    lib = library(ctx.ws)
    meta = lib.get(cid)
    src = lib.ref_path(cid, seq)
    out = _replica_dir(lib, cid, seq)
    ctx.progress(0.05, "preparando")
    with tempfile.TemporaryDirectory(prefix="kernel-extra-") as tmp:
        if modo == "nuevo":
            res = resultado2.vestir_imagen(src, out, tmp)
        elif modo == "poses":
            modelo = next((out / n for n in ("replica.replica.json", "replica.replica.json.gz") if (out / n).is_file()), None)
            if modelo is None:
                raise JobError("primero hacé la réplica de esta imagen: las poses deforman sus trazos")
            res = extras.poses(modelo, out, progreso=lambda f, m: ctx.progress(0.1 + 0.85 * f, m))
        else:
            res = extras.solido(src, out, tmp, blender=bool(p.get("blender")), progreso=lambda f, m: ctx.progress(0.1 + 0.85 * f, m), mask=_mascara_si_pintada(lib, cid, seq, out, src))
    ctx.progress(0.98, "guardando")
    summary = {"engine": "0.4", "character": cid, "name": meta["name"], "seq": seq, "modo": modo, "hecho": bool(res.get("hecho", True)), "motivo": res.get("motivo")}
    jsonio.write_json(out / f"resumen_{modo}.json", summary)
    return summary


def replica_info(ws: Workspace, cid: str, seq: int) -> dict:
    """Lo último que se hizo de réplica con esa imagen (o {"done": False})."""
    import json as _json

    lib = library(ws)
    lib.get(cid)
    d = lib.dir(cid) / "replica" / str(int(seq))
    med = d / "replica_medidas.json"
    if not med.is_file():
        return {"done": False}
    data = _json.loads(med.read_text(encoding="utf-8"))
    data.pop("history", None)
    data["done"] = True
    data["files"] = [f for f in REPLICA_FILES if (d / f).is_file()]
    for modo, f in (("nuevo", "nuevo_medidas.json"), ("poses", "replica_poses.json"), ("solido", "solido_medidas.json")):
        if (d / f).is_file():
            try:
                x = _json.loads((d / f).read_text(encoding="utf-8"))
                data[modo] = {k: v for k, v in x.items() if k in ("hecho", "ok", "motivo", "iou_frente_vs_2d", "pose_cero_identica", "cuadros", "inferidas_bajo_ropa", "texturas_incompletas")}
                if modo == "nuevo" and isinstance(x.get("sello_sin_la_imagen"), dict) and x["sello_sin_la_imagen"].get("modo"):
                    data[modo]["sello_modo"] = x["sello_sin_la_imagen"]["modo"]                # «proceso aparte» o «en este proceso»: la interfaz lo dice (el segundo es una garantía más débil)
            except ValueError:
                pass
    return data


def replica_file(ws: Workspace, cid: str, seq: int, name: str):
    if name not in REPLICA_FILES:
        raise CharacterError("archivo inexistente")
    path = library(ws).dir(cid) / "replica" / str(int(seq)) / name
    if not path.is_file():
        raise CharacterError("archivo inexistente")
    return path, ("application/json" if name.endswith(".json") else "model/gltf-binary" if name.endswith(".glb") else "image/png")


def run_train(ctx, p: dict) -> dict:
    """Trabajo «train_character»: entrena (modo «estudio») o hace una obra nueva (modo «obra»), informa el avance y devuelve qué quedó."""
    p = _body(p)
    cid = _str(p, "character", 40)
    if not cid:
        raise JobError("falta el personaje")
    settings = train_settings(p)
    lib = library(ctx.ws)
    meta = lib.get(cid)
    if settings["character"]:
        lib.get(settings["character"])
    if settings["mode"] == "obra" and meta.get("kind") != "environment":
        from ..character import atelier

        done = atelier.make(lib, cid, {"quality": settings["quality"], "text": settings["text"], "seed": settings["seed"]}, progress=ctx.progress, check=ctx.check)
        return {"character": cid, "name": meta["name"], "run": done["id"], "type": "obra", "mode": done.get("mode"), "seconds": done.get("seconds"), "pct": None,
                "sections": [s["key"] for s in done["sections"]], "warnings": done.get("warnings", []), "base": None}
    done = trainer.train(lib, cid, settings, progress=ctx.progress, check=ctx.check)
    recon = next((s for s in done["sections"] if s["key"].endswith("recon")), None)
    return {"character": cid, "name": meta["name"], "run": done["id"], "type": done["type"], "seconds": done.get("seconds"),
            "pct": (recon or {}).get("metrics", {}).get("pct"), "sections": [s["key"] for s in done["sections"]],
            "warnings": done.get("warnings", []), "base": done.get("base")}
