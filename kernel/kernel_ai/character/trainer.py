"""Entrenamiento de un personaje: mira todas tus imágenes, aprende su estilo y sus poses, lo rehace desde cero con pinceladas, lo muestra en
otra pose con otra cara y lo anima. Todo queda guardado en runs/<id>/ con el procedimiento paso a paso."""
from __future__ import annotations

import math
import struct
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, features

from ..core import jsonio
from . import animate, kinship, materials, poses, puppet as puppet_mod, reconstruct as recon_mod, rig, style as style_mod
from .library import ENGINE, CharacterError, Library

WORK_SIDE = {"rapida": 640, "normal": 896, "exhaustiva": 1024}
DEMO_POSES = ("saltar", "festejar", "atacar", "saludar", "bailar", "correr", "jarra", "señalar", "defender", "agacharse")
ANIMATED = ("caminar", "correr", "saltar", "saludar", "festejar", "atacar", "bailar")
JPEG = {"quality": 88}


def _u8(a):
    return (np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)


def _img(a) -> Image.Image:
    return Image.fromarray(a if a.dtype == np.uint8 else _u8(a))


def _save(im: Image.Image, folder: Path, name: str, max_side: int | None = None) -> str:
    if max_side and max(im.size) > max_side:
        im = im.copy()
        im.thumbnail((max_side, max_side), Image.LANCZOS)
    path = folder / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if name.endswith(".jpg"):
        im.convert("RGB").save(path, **JPEG)
    else:
        im.save(path)
    return name


def _composite(rgb, alpha, bg=(0.96, 0.96, 0.95)):
    a = np.clip(alpha, 0, 1)[..., None]
    return (rgb * a + np.asarray(bg, np.float32) * (1 - a)).astype(np.float32)


# ---------------------------------------------------------------------------------------------- dibujos del procedimiento
def skeleton_image(base: np.ndarray, joints: dict, dim: float = 0.55, sources: dict | None = None) -> Image.Image:
    im = _img(base * dim + (1 - dim)).convert("RGB")
    d = ImageDraw.Draw(im)
    w = max(2, int(max(im.size) / 180))
    cols = {"L": (228, 88, 66), "R": (52, 120, 214), "": (40, 40, 48)}
    for name, (a, b) in rig.BONES.items():
        side = name[-1] if name.endswith(("_L", "_R")) else ""
        d.line([tuple(joints[a]), tuple(joints[b])], fill=cols[side], width=w)
    for name, p in joints.items():
        r = w * 1.6
        d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=(255, 255, 255), outline=(30, 30, 40), width=max(1, w // 2))
    return im


def cutout_image(rgb, mask) -> Image.Image:
    h, w = mask.shape
    cell = max(8, max(h, w) // 40)
    yy, xx = np.mgrid[0:h, 0:w]
    checker = np.where((((yy // cell) + (xx // cell)) % 2)[..., None] == 0, 0.86, 0.95).astype(np.float32)
    m = np.clip(mask, 0, 1)[..., None]
    out = rgb * m + checker * (1 - m)
    im = _img(out)
    edge = (mask > 0.5) ^ _erode(mask > 0.5)
    arr = np.array(im)
    arr[edge] = (236, 64, 122)
    return Image.fromarray(arr)


def _erode(m):
    from scipy import ndimage as ndi

    return ndi.binary_erosion(m, iterations=max(1, int(max(m.shape) / 500)))


def parts_sheet(puppet, textures=None) -> Image.Image:
    """Piezas separadas, ubicadas donde estaban pero abiertas, como un muñeco desarmado."""
    W, H = puppet.width, puppet.height
    body = rig.body_height(puppet.joints)
    pad = int(body * 0.22)
    canvas = Image.new("RGBA", (W + 2 * pad, H + 2 * pad), (246, 245, 241, 255))
    spread = {"head": (0, -1.0), "torso": (0, 0), "back": (0.0, -0.4), "upperarm_L": (-0.8, -0.1), "forearm_L": (-1.0, 0.25),
              "upperarm_R": (0.8, -0.1), "forearm_R": (1.0, 0.25), "thigh_L": (-0.4, 0.45), "shin_L": (-0.55, 0.85),
              "thigh_R": (0.4, 0.45), "shin_R": (0.55, 0.85)}
    for part in sorted(puppet.parts, key=lambda p: p.z):
        img = (textures or {}).get(part.name, part.image)
        dx, dy = spread.get(part.name, (0, 0))
        x = int(part.origin[0] + pad + dx * pad * 0.85)
        y = int(part.origin[1] + pad + dy * pad * 0.75)
        canvas.alpha_composite(img, (max(0, x), max(0, y)))
    return canvas.convert("RGB")


# ---------------------------------------------------------------------------------------------- guardado de pinceladas
STAGES = ["", "fondo", "boceto", "colores base", "volumen", "detalles", "corrección"]


def save_strokes(path: Path, strokes: list, width: int, height: int, checkpoints: list):
    """Formato KST1: uint32 largo del encabezado, encabezado JSON (completado hasta múltiplo de 4) y float32: por pincelada
    [etapa, punta, r, g, b, alfa, w0, w1, n, x1, y1, …]."""
    brushes: list = []
    index = {}
    body = []
    for stage, s in strokes:
        key = jsonio.dumps(s.brush) if isinstance(s.brush, dict) else str(s.brush)
        if key not in index:
            index[key] = len(brushes)
            brushes.append(s.brush)
        body.extend((stage, index[key], *s.color[:3], s.alpha, s.w0, s.w1, len(s.pts)))
        for x, y in s.pts:
            body.extend((x, y))
    head = jsonio.dumps({"format": "KST1", "width": width, "height": height, "count": len(strokes), "brushes": brushes,
                         "stages": STAGES, "checkpoints": checkpoints}).encode("utf-8")
    head += b" " * (-(4 + len(head)) % 4)
    with open(path, "wb") as fh:
        fh.write(struct.pack("<I", len(head)))
        fh.write(head)
        fh.write(np.asarray(body, np.float32).tobytes())


def _save_reconstruction(rec, folder: Path, prefix: str, max_frames: int = 48) -> dict:
    """Pasos, fotos intermedias y todas las pinceladas de una reconstrucción."""
    steps = []
    for i, st in enumerate(rec.steps):
        steps.append({"title": st.title, "detail": st.detail, "strokes": st.strokes,
                      "image": _save(Image.fromarray(st.image), folder, f"steps/{prefix}_{i:02d}.jpg", 1024)})
    n = len(rec.frames)
    idx = np.unique(np.linspace(0, n - 1, min(n, max_frames)).round().astype(int))
    frames = [{"stroke": int(rec.frame_at[i]), "image": _save(Image.fromarray(rec.frames[i]), folder, f"frames/{prefix}_{k:03d}.jpg", 1024)}
              for k, i in enumerate(idx)]
    h, w = rec.result.shape[:2]
    save_strokes(folder / f"{prefix}_strokes.bin", rec.strokes, w, h, frames)
    return {"steps": steps, "frames": frames, "strokes": f"{prefix}_strokes.bin", "total_strokes": len(rec.strokes),
            "seconds": round(rec.seconds, 1)}


# ---------------------------------------------------------------------------------------------- el «cuerpo» 2D
class Body2D:
    """Títere 2D: todo lo que sabe hacer un cuerpo (otra pose, otra cara, animaciones). El 3D implementa lo mismo (ver body3d.py)."""
    kind = "2d"

    def __init__(self, analysis, order: dict):
        self.puppet = materials.apply_softness(analysis.puppet, order.get("materials"))
        self.face = analysis.face
        self.order = order
        self.base = materials.textures(self.puppet, materials=order.get("materials"), states=order.get("states"), face=self.face)

    def textures(self, expr: str):
        if expr in (None, "neutral"):
            return self.base
        return materials.textures(self.puppet, materials=self.order.get("materials"), states=self.order.get("states"), face=self.face,
                                  expr=expr)

    def box(self, pose_list=()):
        """El lienzo para esas poses (siempre con lugar para brazos en alto y saltos)."""
        return animate.fit_box(self.puppet, pose_list)

    def layer(self, pose_deg: dict, expr: str):
        """Solo el personaje (RGBA sin fondo ni sombra) y sus puntos, para ponerlo en otra escena."""
        x0, y0, x1, y1 = self.box([pose_deg])
        pose = poses.to_puppet_pose(self.puppet, pose_deg)
        img = puppet_mod.render(self.puppet, pose, size=(x1 - x0, y1 - y0), offset=(-x0, -y0), textures=self.textures(expr))
        T = puppet_mod.transforms(self.puppet, pose)
        J = {k: (v[0] - x0, v[1] - y0) for k, v in puppet_mod.joints_posed(self.puppet, T).items()}
        return img, J

    def render(self, pose_deg: dict, expr: str, background):
        """-> (PIL RGB compuesta con sombra, máscara float del personaje, puntos en coordenadas de la salida)."""
        box = self.box([pose_deg])
        x0, y0, x1, y1 = box
        tex = self.textures(expr)
        pose = poses.to_puppet_pose(self.puppet, pose_deg)
        layer = puppet_mod.render(self.puppet, pose, size=(x1 - x0, y1 - y0), offset=(-x0, -y0), textures=tex)
        image = animate.frame(self.puppet, pose_deg, box=box, textures=tex, background=background)
        T = puppet_mod.transforms(self.puppet, pose)
        J = {k: (v[0] - x0, v[1] - y0) for k, v in puppet_mod.joints_posed(self.puppet, T).items()}
        return image, np.asarray(layer.getchannel("A"), np.float32) / 255.0, J

    def animation(self, action: str, background, *, frames: int = 24, check=None, progress=None) -> list:
        blink = self.textures("cerrados")
        return animate.render_action(self.puppet, action, frames=frames, textures=self.base, background=background, blink=blink,
                                     check=check, progress=progress)

    def skeleton(self, pose_deg: dict) -> Image.Image:
        pose = poses.to_puppet_pose(self.puppet, pose_deg)
        T = puppet_mod.transforms(self.puppet, pose)
        x0, y0, x1, y1 = self.box([pose_deg])
        J = {k: (v[0] - x0, v[1] - y0) for k, v in puppet_mod.joints_posed(self.puppet, T).items()}
        base = np.ones((y1 - y0, x1 - x0, 3), np.float32) * 0.96
        return skeleton_image(base, J, dim=1.0)


def load_body(lib: Library, cid: str, order: dict, *, check=None):
    """El cuerpo de un personaje ya entrenado (2D o 3D) para usarlo en otra escena. -> (cuerpo, análisis principal)."""
    meta = lib.get(cid)
    if meta.get("kind") == "environment":
        raise CharacterError("eso es un escenario, no un personaje")
    last = meta["runs"][-1] if meta.get("runs") else None
    side = WORK_SIDE.get((last or {}).get("quality"), WORK_SIDE["normal"])
    seqs = [it.seq for it in lib.refs(cid).items() if it.has_pixels]
    analyses = {}
    for seq in seqs:
        if check:
            check()
        try:
            analyses[seq] = lib.analysis(cid, seq, side, check=check)
        except CharacterError:
            pass
    if not analyses:
        raise CharacterError(f"«{meta['name']}» todavía no tiene una imagen con un protagonista claro")
    main_seq = choose_main(analyses, meta.get("main"))
    main = analyses[main_seq]
    shared = meta.get("learned", {}).get("shared") or {}              # la base prestada con la que se entrenó: el mismo cuerpo en la escena
    main, used = kinship.transfer(main, shared.get("fixes") or {})
    if used:
        analyses[main_seq] = main
    kind = (last or {}).get("type") or decide_type(meta, order, None)
    if kind in ("3d", "3d2d"):
        from . import body3d

        art = None
        if kind == "3d2d" and last:
            f = lib.dir(cid) / "runs" / last["id"] / "recon.png"
            if f.exists():
                h, w = main.mask.shape
                art = np.asarray(Image.open(f).convert("RGB").resize((w, h), Image.LANCZOS), np.float32) / 255.0
        return body3d.Body3D(analyses, main_seq, order, realistic=(kind == "3d"), art=art, check=check, profile=shared.get("side")), main
    return Body2D(main, order), main


# ---------------------------------------------------------------------------------------------- elecciones
def choose_main(analyses: dict, preferred) -> int:
    if preferred and preferred in analyses:
        return preferred
    return max(analyses, key=lambda s: (analyses[s].score, -s))


def pick_demo_pose(main_pose: dict, order: dict, turn: int) -> tuple[str, dict]:
    if order.get("pose") and order["pose"] in poses.POSES:
        return order["pose"], poses.POSES[order["pose"]]
    if order.get("action") and order["action"] in ANIMATED:
        t = {"caminar": 0.2, "correr": 0.2, "saltar": 0.55, "saludar": 0.1, "festejar": 0.3, "atacar": 0.6, "bailar": 0.15}[order["action"]]
        return order["action"], poses.action_pose(order["action"], t)
    ranked = sorted(DEMO_POSES, key=lambda n: -poses.distance(main_pose, poses.POSES[n]))
    name = ranked[turn % 4]
    return name, poses.POSES[name]


def pick_expression(order: dict, pose: dict) -> str:
    expr = order.get("expression") or pose.get("expr") or "feliz"
    return "feliz" if expr == "neutral" else expr


def decide_type(meta: dict, order: dict, style: dict | None) -> str:
    wanted = order.get("type") or meta.get("type") or "auto"
    if wanted != "auto":
        return wanted
    if style and style.get("mode") == "smooth" and (style.get("proportions") or {}).get("head_ratio", 1) < 0.17:
        return "3d"                                   # imágenes realistas: se trabaja en 3D
    return "2d"


def backdrop(rgb, mask, size) -> Image.Image:
    """Fondo para las imágenes nuevas: el color liso original o un estudio con piso si el original era complejo."""
    w, h = size
    outside = mask < 0.5
    if outside.mean() > 0.05 and float(np.std(rgb[outside], axis=0).mean()) < 0.06:
        col = np.median(rgb[outside], axis=0)
        return _img(np.ones((h, w, 3), np.float32) * col.astype(np.float32))
    base = np.median(rgb[outside], axis=0) if outside.mean() > 0.05 else np.array([0.8, 0.82, 0.86])
    base = 0.55 * base + 0.45 * np.array([0.86, 0.87, 0.9])
    yy = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    xx = np.linspace(-1, 1, w, dtype=np.float32)[None, :, None]
    wall = base * (1.08 - 0.18 * yy) * (1 - 0.08 * xx ** 2)
    floor_y = 0.82
    floor = base * (0.78 + 0.25 * (yy - floor_y)) * (1 - 0.05 * xx ** 2)
    k = np.clip((yy - floor_y) * 60, 0, 1)
    return _img(np.clip(wall * (1 - k) + floor * k, 0, 1).astype(np.float32))


# ---------------------------------------------------------------------------------------------- entrenamiento
def train(lib: Library, cid: str, settings: dict | None = None, *, progress=None, check=None) -> dict:
    s = dict(settings or {})
    quality = s.get("quality") or "exhaustiva"
    if quality not in recon_mod.QUALITY:
        raise CharacterError("la calidad es rapida, normal o exhaustiva")
    order = dict(s.get("order") or {})
    budget = s.get("budget")
    meta = lib.get(cid)
    t0 = time.time()
    timings: dict = {}
    both = order.get("kind") == "both" and meta.get("kind") != "environment"
    share = 0.6 if both else 1.0                              # con «personaje y escenario», el personaje usa la primera parte de la barra

    def tick(frac, message):
        if check:
            check()
        if progress:
            progress(frac * share, message)

    def mark(name, since):
        timings[name] = round(time.time() - since, 1)

    store = lib.refs(cid)
    seqs = [it.seq for it in store.items() if it.has_pixels]
    if not seqs:
        raise CharacterError("agregá al menos una imagen antes de entrenar")
    if meta.get("kind") == "auto" and order.get("kind") == "environment":
        meta = lib.update(cid, kind="environment")
    if meta.get("kind") == "environment":
        from . import environment

        return environment.train(lib, cid, s, progress=progress, check=check)

    # 1. mirar todas las imágenes (las ya vistas salen del análisis guardado)
    side = WORK_SIDE[quality]
    analyses, errors = {}, {}
    t = time.time()
    known = set(meta.get("learned", {}).get("refs", []))
    for i, seq in enumerate(seqs):
        tick(0.02 + 0.13 * i / len(seqs), f"Mirando la imagen {i + 1} de {len(seqs)}…")
        try:
            analyses[seq] = lib.analysis(cid, seq, side, check=check)
        except CharacterError as e:
            errors[seq] = str(e)
    mark("analisis", t)
    kinds = [a.cut.get("kind") for a in analyses.values()] + ["environment"] * len(errors)
    if meta.get("kind") == "auto":
        # la decisión personaje/escenario es la de «ver» (forma de la figura + red de poses), la misma que usa la obra nueva: un fondo con detalle no vuelve escenario a un personaje
        from . import seeing

        kinds = []
        for seq, a in analyses.items():
            try:
                kinds.append(seeing.see(lib, cid, seq, side, check=check).kind)
            except CharacterError:
                kinds.append(a.cut.get("kind"))
        kinds += ["environment"] * len(errors)
        meta = lib.update(cid, kind="environment" if kinds.count("environment") > len(kinds) / 2 else "character")
    if meta["kind"] == "environment":
        from . import environment

        return environment.train(lib, cid, s, progress=progress, check=check)
    if not analyses:
        raise CharacterError("en ninguna imagen encontré un protagonista claro. " + next(iter(errors.values()), ""))

    main_seq = choose_main(analyses, meta.get("main"))
    main = analyses[main_seq]
    base = kinship.find(lib, cid, main)                       # ¿hay un personaje ya entrenado con la misma clase de cuerpo?
    reused: list[str] = []
    if base:
        main, used = kinship.transfer(main, base.get("fixes") or {})
        if used:
            analyses[main_seq] = main
            reused.append(f"tus {len(used)} puntos corregidos del esqueleto" if len(used) > 1 else "tu punto corregido del esqueleto")
    rid, folder = lib.new_run(cid)
    warnings = list(main.warnings)
    warnings += [f"imagen {k}: {v}" for k, v in errors.items()]
    if main.view != "front":
        warnings.append("la imagen principal no está de frente: las poses salen mejor con una de frente y cuerpo entero")

    # 2. aprender: estilo, poses y vistas
    t = time.time()
    tick(0.16, "Reconociendo el estilo…")
    ordered = [analyses[main_seq]] + [a for k, a in analyses.items() if k != main_seq]
    style = style_mod.analyze([(a.rgb, a.mask, a.joints) for a in ordered], name=meta["name"], source=meta.get("source", ""))
    learned_poses = [dict(poses.pose_from_joints(a.joints), seq=k, view=a.view) for k, a in analyses.items() if k != main_seq]
    views = {str(k): a.view for k, a in analyses.items()}
    new_refs = sorted(set(analyses) - known)
    mark("estilo", t)
    kind3d = decide_type(meta, order, style)

    sections = []
    H, W = main.mask.shape
    target = _composite(main.rgb, main.alpha)
    _save(_img(target), folder, "original.png")

    # 3. rehacerlo desde cero
    t = time.time()
    tick(0.18, "Pintando tu imagen desde cero…")

    def prog(lo, hi, prefix):
        return lambda frac, label: tick(lo + (hi - lo) * frac, f"{prefix}: {label}…")

    seed = int(s.get("seed") or 0)
    body = model_section = layer = None
    if kind3d != "3d":
        rec = recon_mod.reconstruct(target, main.mask, joints=main.joints, quality=quality, budget=budget, seed=seed,
                                    progress=prog(0.18, 0.5, "Pintando desde cero"), check=check)
    if kind3d in ("3d", "3d2d"):
        from . import body3d

        tick(0.5 if kind3d == "3d2d" else 0.2, "Armando el modelo 3D…")
        borrowed = base.get("side") if base and not any(a.view == "side" for a in analyses.values()) else None
        if borrowed:
            reused.append("el grosor medido en su vista de costado")
        body = body3d.Body3D(analyses, main_seq, order, realistic=(kind3d == "3d"), art=None if kind3d == "3d" else rec.result, check=check,
                             profile=borrowed)
        lo = 0.52 if kind3d == "3d2d" else 0.22
        model_section = body.save_model(folder, target, progress=lambda f, label: tick(lo + 0.06 * f, f"Modelo 3D: {label}…"), check=check)
    if kind3d == "3d":
        # la imagen idéntica sale del modelo: fondo pintado, el render 3D encima y después los retoques
        rgb3, alpha3 = body.front_view()
        layer = {"rgb": rgb3, "alpha": alpha3, "title": "Modelo 3D en tu pose", "detail": "El modelo renderizado de frente, en la misma pose."}
        rec = recon_mod.reconstruct(target, main.mask, joints=main.joints, quality=quality, budget=(budget * 0.6 if budget else None),
                                    seed=seed, progress=prog(0.3, 0.55, "Retocando hasta que sea igual"), check=check, layer=layer)
    else:
        body = body or Body2D(main, order)
    mark("reconstruccion", t)
    recon_steps = [
        {"title": "Recorte del protagonista", "detail": f"Separé al personaje del fondo ({main.cut['method']}).",
         "image": _save(cutout_image(main.rgb, main.mask), folder, "steps/cut.jpg", 1024), "strokes": 0},
        {"title": "Esqueleto", "detail": "Encontré las articulaciones (podés corregirlas arrastrando los puntos).",
         "image": _save(skeleton_image(target, main.joints), folder, "steps/skeleton.jpg", 1024), "strokes": 0},
    ]
    if kind3d == "3d":
        recon_steps += [dict(st) for st in model_section["steps"][1:4]]      # malla, texturas, vista de frente
    data = _save_reconstruction(rec, folder, "recon")
    data["steps"] = recon_steps + data["steps"]
    title = {"3d": "Tu imagen, rehecha en 3D desde cero", "3d2d": "Tu imagen, pintada desde cero"}.get(kind3d, "Tu imagen, rehecha desde cero")
    sections.append({"key": "recon", "title": title, "image": _save(_img(rec.result), folder, "recon.png"),
                     "compare": "original.png", "metrics": rec.metrics, **data})
    if model_section:
        sections.append(model_section)

    # 4. otra pose, otra cara
    t = time.time()
    tick(0.57, "Armando las piezas para la pose nueva…")
    turn = len(meta.get("runs", []))
    main_pose = poses.pose_from_joints(main.joints)
    pose_name, pose_deg = pick_demo_pose(main_pose, order, turn)
    expr = pick_expression(order, pose_deg)
    pose_deg = dict(pose_deg, expr=expr)
    box = body.box([pose_deg])
    size = (box[2] - box[0], box[3] - box[1])
    stage_bg = backdrop(main.rgb, main.mask, size)
    render, render_mask, render_joints = body.render(pose_deg, expr, stage_bg)
    if max(render.size) > side:
        k = side / max(render.size)
        new_size = (round(render.width * k), round(render.height * k))
        render = render.resize(new_size, Image.LANCZOS)
        render_mask = np.asarray(_img(render_mask).resize(new_size, Image.BILINEAR), np.float32) / 255.0
        render_joints = {n: (x * k, y * k) for n, (x, y) in render_joints.items()}
    pose_target = np.asarray(render, np.float32) / 255.0
    lower = {"exhaustiva": "normal", "normal": "rapida", "rapida": "rapida"}[quality]
    rec2 = recon_mod.reconstruct(pose_target, render_mask, joints=render_joints, quality=lower,
                                 budget=(budget * 0.6 if budget else None), seed=11, progress=prog(0.6, 0.82, "Pintando la pose nueva"),
                                 check=check)
    data2 = _save_reconstruction(rec2, folder, "pose")
    pose_intro = [
        {"title": f"Pose elegida: {pose_name}", "detail": "El esqueleto se acomoda en la pose nueva respetando el largo de cada hueso.",
         "image": _save(body.skeleton(pose_deg), folder, "steps/pose_skeleton.jpg", 1024), "strokes": 0},
    ]
    detail = ("Cada pieza son píxeles de tu imagen; lo tapado se completa con lo que la rodea." if kind3d == "2d" else
              "Las piezas del modelo, listas para moverse en 3D.")
    pose_intro.append({"title": "Piezas del personaje", "detail": detail,
                       "image": _save(parts_sheet(body.puppet, body.textures(expr)), folder, "steps/parts.jpg", 1024), "strokes": 0})
    pose_intro.append({"title": f"Cara: {expr}", "detail": "Piezas colocadas en la pose, con la expresión nueva: este es el modelo que se pinta.",
                       "image": _save(render, folder, "pose_model.png"), "strokes": 0})
    data2["steps"] = pose_intro + data2["steps"]
    sections.append({"key": "pose", "title": f"Otra pose, otra cara ({pose_name}, {expr})", "image": _save(_img(rec2.result), folder, "pose.png"),
                     "model": "pose_model.png", "metrics": rec2.metrics, "pose": pose_name, "expression": expr, **data2})
    mark("pose", t)

    # 5. animación
    t = time.time()
    action = order.get("action") if order.get("action") in ANIMATED else ("festejar" if pose_name == "saltar" else "saltar")
    n_frames = 24
    frames = body.animation(action, stage_bg, frames=n_frames, check=check,
                            progress=lambda f: tick(0.83 + 0.13 * f, f"Animando ({action})…"))
    info = animate.save(frames, folder, "anim") if features.check("webp") else _save_gif(frames, folder, "anim")
    keys = []
    for k, at in enumerate((0.0, 0.25, 0.5, 0.75)):
        keys.append({"title": f"Cuadro clave {k + 1}", "detail": "Pose del esqueleto en este momento de la acción.",
                     "image": _save(body.skeleton(poses.action_pose(action, at)), folder, f"steps/key_{k}.jpg", 640), "strokes": 0})
    keys.append({"title": "Movimiento de lo blando", "detail": "Pelo y ropa suelta siguen al cuerpo con retraso, como un resorte; lo rígido no.",
                 "image": _save(animate.filmstrip(frames), folder, "anim_strip.jpg", 1600), "strokes": 0})
    image_name = info.get("webp") or info.get("gif")
    sections.append({"key": "anim", "title": f"Animación: {action}", "image": image_name, "gif": info.get("gif"), "action": action,
                     "frames_count": len(frames), "fps": info["fps"], "steps": keys})
    mark("animacion", t)

    # 6. «personaje y escenario»: con la misma imagen, ahora el lugar (sin el personaje) y el personaje adentro
    env_learned = None
    if both:
        from . import environment

        t = time.time()
        env_sections, env_learned, env_warnings = environment.build(
            lib, cid, folder, s, turn=turn, check=check, remove_character=True, body=body, prefix="env_",
            progress=(lambda f, m: progress(f, m)) if progress else None, span=(share, 0.985))
        for sec in env_sections:
            sec["title"] = "Escenario · " + sec["title"]
        sections += env_sections
        warnings += env_warnings
        mark("escenario", t)

    # 7. guardar lo aprendido
    if progress:
        progress(0.99, "Guardando lo aprendido…")
    learned = {"refs": sorted(analyses), "new_refs": new_refs, "poses": learned_poses, "views": views,
               "style": {k: style[k] for k in ("mode", "components", "summary", "title", "tags", "palette", "proportions")},
               "base": kinship.describe(analyses, main_seq)}
    shared = {"id": base["id"], "name": base["name"], "reused": reused, "side": base.get("side"), "fixes": base.get("fixes")} if base and reused else None
    if shared:
        learned["shared"] = shared
    if env_learned:
        learned["environment"] = env_learned
    jsonio.write_json(folder / "style_capsule.json", style["capsule"])
    if order.get("blender"):
        _blender(folder, sections, warnings, quality=quality, tick=tick, check=check)
    run = {"schema": 1, "engine": ENGINE, "id": rid, "character": cid, "name": meta["name"], "created": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "type": body.kind, "quality": quality, "main": main_seq, "refs": sorted(analyses), "new_refs": new_refs,
           "learned_poses": len(learned_poses), "views": views, "style": learned["style"], "understood": order.get("understood", []),
           "warnings": warnings, "seconds": round(time.time() - t0, 1), "timings": timings, "sections": sections}
    if shared:
        run["base"] = {k: shared[k] for k in ("id", "name", "reused")}
    jsonio.write_json(folder / "run.json", run)

    def apply(m):
        m["learned"] = learned
        m["runs"].append({"id": rid, "engine": ENGINE, "created": run["created"], "quality": quality, "type": body.kind,
                          "pct": sections_metric(run, "recon")})
        del m["runs"][:-30]

    lib.modify(cid, apply)
    if progress:
        progress(1.0, "Listo")
    return run


def _blender(folder: Path, sections: list, warnings: list, *, quality: str, tick, check) -> None:
    """El render realista que se pidió con palabras («render», «con Blender»). Si no se puede, el entrenamiento igual queda y se dice por qué."""
    from ..pro3d import blender

    exe = blender.find()
    model = blender.model_section({"sections": sections})
    if not exe or not model:
        warnings.append("No hice el render con Blender: " + (blender.MISSING if not exe else "hace falta un modelo 3D (entrenalo en 3D o 3D + 2D)") + ".")
        return
    try:
        sections.append(blender.render_section(folder, {"sections": sections}, quality="rapida" if quality == "rapida" else "normal", exe=exe,
                                               progress=lambda f, m: tick(0.97 + 0.029 * f, f"Render con Blender: {m}…"), check=check))
    except blender.BlenderError as e:
        warnings.append(f"No pude hacer el render con Blender: {e}")


def sections_metric(run: dict, key: str):
    for s in run["sections"]:
        if s["key"] == key and "metrics" in s:
            return s["metrics"].get("pct")
    return None


def _save_gif(frames, folder, name):
    ms = int(1000 / animate.FPS)
    pal = frames[len(frames) // 2].convert("P", palette=Image.ADAPTIVE, colors=255)
    seq = [f.quantize(palette=pal, dither=Image.FLOYDSTEINBERG) for f in frames]
    seq[0].save(folder / f"{name}.gif", save_all=True, append_images=seq[1:], duration=ms, loop=0, disposal=1)
    return {"gif": f"{name}.gif", "frames": len(frames), "fps": animate.FPS}
