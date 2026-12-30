"""Taller «Obra nueva»: de tus imágenes a un personaje dibujado DESDE CERO, otra pose, animación, variantes y personajes nuevos.

Cómo se garantiza que no es un recorte: el dibujo lo hace `mannequin.render(ficha, pose, vista)`, que no recibe NINGUNA imagen. Lo único que sale de tu
imagen es la FICHA DE DISEÑO (números, palabras de una lista y colores: ≤ 8 KB, ver `mannequin/card.py`). Las únicas piezas que leen imágenes son
`seeing`, `fit` y `parsing`; este módulo las usa para medir y después no vuelve a tocar ninguna imagen (salvo para mostrarte el «antes»).

Qué hace una corrida (todo queda en `runs/<id>/` con el procedimiento):
  1 Ver · 2 Estilo · 3 Plan · 4 Obra (pintada pincelada por pincelada) · 5 Animación · 6 Variantes / personaje nuevo · 7 Informe honesto."""
from __future__ import annotations

import hashlib
import json
import math
import time
import unicodedata
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont, features
from scipy import ndimage as ndi

from ..agent import capabilities as CAP
from ..agent import planner
from ..artistic import pixelart as PX
from ..core import jsonio
from . import mannequin as M
from . import animate, reconstruct as recon_mod, seeing, trainer as T
from .library import ENGINE, CharacterError, Library
from .mannequin import audit, card as C, invent, paint as P, style as ST

F = np.float32
ATELIER_VERSION = 1
SIDE = {"rapida": 640, "normal": 768, "exhaustiva": 896}              # tamaño con el que se mira la imagen
PAINT_H = {"rapida": 640, "normal": 880, "exhaustiva": 1120}          # alto del cuadro pintado (px): la cara necesita ~100 px de alto para tener ojos, cejas y boca
PAINT_CAP = {"rapida": 150.0, "normal": 420.0, "exhaustiva": 1200.0}   # segundos: TOPE de seguridad del repintado (no una meta). Con el tope tan por encima de lo que tarda, el resultado
#                                                                         no depende de la velocidad del aparato (mismo dibujo en la PC y en el teléfono); si alguna vez se alcanza, el informe lo dice
N_FRAMES = {"rapida": {"pixel": 12, "painted": 12}, "normal": {"pixel": 16, "painted": 16}, "exhaustiva": {"pixel": 24, "painted": 24}}   # cuadros por ciclo
N_VARIANTS = {"rapida": 3, "normal": 5, "exhaustiva": 6}
FPS = {"pixel": 12, "painted": 15}
SHOW_PX = 640                                                          # los pixel art se muestran agrandados sin suavizar hasta ~esto
MODULES_THAT_READ_IMAGES = ("seeing", "fit", "parsing")


# ------------------------------------------------------------------------------------------------------------------ utilidades
def _u8(a):
    return (np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)


def _ascii(text: str) -> str:
    """Los textos DENTRO de las imágenes van sin tildes (la fuente incorporada no las trae); los textos de la interfaz sí las llevan."""
    t = unicodedata.normalize("NFD", str(text))
    return "".join(ch for ch in t if unicodedata.category(ch) != "Mn").replace("ñ", "n").replace("Ñ", "N").replace("¿", "").replace("¡", "").replace("«", '"').replace("»", '"')


def _font(size: int = 12):
    try:
        return ImageFont.load_default(size=size)
    except (TypeError, OSError, AttributeError):
        return ImageFont.load_default()


def _over(rgb: np.ndarray, alpha: np.ndarray, bg) -> np.ndarray:
    a = np.clip(alpha, 0, 1)[..., None]
    return (rgb * a + np.asarray(bg, F) * (1 - a)).astype(F)


def card_image(card: dict, w: int = 560) -> Image.Image:
    """La ficha de diseño como muestras de color y palabras: es TODO lo que el generador sabe del personaje."""
    rows = [("Piel", card["skin"]), ("Pelo", card["hair"]["color"]), ("Sombrero", card["hat"]["color"] if card["hat"]["kind"] != "none" else None),
            ("Ropa de arriba", card["top"]["color"]), ("Ropa de abajo", card["bottom"]["color"] if card["bottom"]["kind"] != "none" else None),
            ("Calzado", card["feet"]["color"]), ("Manos", card["hands"]["color"] if card["hands"]["kind"] != "bare" else None),
            ("Cinturón", card["belt"]["color"] if card["belt"]["on"] else None), ("Ojos", card["face"]["eye_color"])]
    words = [f"Pelo: {card['hair']['style']}", f"Sombrero: {card['hat']['kind']}", f"Arriba: {card['top']['kind']} · manga {card['top']['sleeve']} · largo {card['top']['hem']}",
             f"Abajo: {card['bottom']['kind']}", f"Calzado: {card['feet']['kind']}", f"Manos: {card['hands']['kind']}",
             "Equipo: " + (", ".join(g["kind"] for g in card["gear"]) or "nada"), f"Cuerpo: {card['body']['heads']:.1f} cabezas de alto · hombros {card['body']['shoulders']:.2f} · "
             f"cintura {card['body']['waist']:.2f} · caderas {card['body']['hips']:.2f}", f"Expresión: {card['face']['expr']}"]
    h = 30 + 26 * len(rows) + 18 * (len(words) + 1) + 20
    im = Image.new("RGB", (w, h), (244, 243, 240))
    d = ImageDraw.Draw(im)
    fnt = _font(12)
    d.text((12, 8), _ascii(f"Ficha de diseño · {card['name']} · {len(json.dumps(card, ensure_ascii=False).encode())} bytes (sin píxeles)"), fill=(30, 30, 40), font=fnt)
    y = 30
    for label, hexc in rows:
        d.text((12, y + 4), _ascii(label), fill=(60, 60, 70), font=fnt)
        if hexc:
            d.rectangle([140, y, 230, y + 20], fill=hexc, outline=(60, 60, 60))
            d.text((240, y + 4), hexc, fill=(90, 90, 100), font=fnt)
        else:
            d.text((144, y + 4), "-", fill=(120, 120, 130), font=fnt)
        y += 26
    y += 6
    for line in words:
        d.text((12, y), _ascii(line), fill=(40, 40, 50), font=fnt)
        y += 18
    return im


class Look:
    """Cómo se dibuja: pixel art (cuadrícula, rampas de 3 tonos, contorno) o pintado (suave + pinceladas)."""

    def __init__(self, kind: str, ppu: float, bg, quality: str, spec: dict | None = None):
        self.kind, self.ppu, self.bg, self.quality = kind, float(ppu), tuple(bg), quality
        self.ssaa = 6 if kind == "pixel" else 1
        self.spec = dict(spec or {})
        self.cam: dict | None = None
        self.W = self.H = 0
        self.ramps = None

    def fit_camera(self, card: dict, poses: list, yaw: float, pad: float = 0.06, extra: tuple = ()):
        """Una cámara fija que abarca TODAS las poses (así el personaje no salta de lugar ni se corta un brazo o un arma). `extra`: [(ficha, pose)] de otros
        personajes que van a usar la misma cámara (el original y el nuevo se ven del mismo tamaño)."""
        x0 = y0 = 1e9
        x1 = y1 = -1e9
        ppu_m, W_m, H_m, cx_m, cy_m = 150.0, 480, 300, 0.0, 0.5
        for cd, pose in [(card, p) for p in poses] + list(extra):
            r = M.render(cd, pose, yaw=float(pose.get("_yaw", yaw)), px=H_m, width=W_m, cam={"ppu": ppu_m, "cx": cx_m, "cy": cy_m}, faces=False, ground_shadow=False)
            ys, xs = np.nonzero(r["mask"] > 0.5)
            if not len(xs):
                continue
            x0, x1 = min(x0, (xs.min() - W_m / 2) / ppu_m + cx_m), max(x1, (xs.max() + 1 - W_m / 2) / ppu_m + cx_m)
            y1, y0 = max(y1, cy_m - (ys.min() - H_m / 2) / ppu_m), min(y0, cy_m - (ys.max() + 1 - H_m / 2) / ppu_m)
        bw, bh = x1 - x0, y1 - y0
        x0, x1, y0, y1 = x0 - pad * bh, x1 + pad * bh, y0 - pad * bh * 0.6, y1 + pad * bh * 0.6
        self.cam = {"cx": (x0 + x1) / 2, "cy": (y0 + y1) / 2}
        self.H = int(math.ceil((y1 - y0) * self.ppu))
        self.W = int(math.ceil((x1 - x0) * self.ppu))
        return self

    # un cuadro
    def render(self, card: dict, pose: dict, yaw: float):
        k = self.ssaa
        cam = {"ppu": self.ppu * k, **self.cam}
        return M.render(card, pose, yaw=yaw, px=self.H * k, width=self.W * k, cam=cam, texture=self.kind == "painted")

    def make_ramps(self, card: dict, yaw: float):
        """Las rampas de color de este personaje se arman UNA vez (de vistas de cuerpo entero) y se comparten entre cuadros: la paleta no parpadea y
        ningún color (ojos brillantes, hebilla, arma) se pierde porque una pose lo tape."""
        spec = PX.PixelSpec(grid=max(self.H, self.W), **self.spec)
        px = int(self.ppu * self.ssaa * 1.1)
        views = [("idle", 0.0, {}), ("idle", 90.0, {}), ("idle", yaw, {}), ("aim", yaw, {})]
        if any(k in planner.RANGED for k in planner.held_kinds(card)):                    # el color del fogonazo también necesita su rampa
            views.append(("aim", yaw, {"fx": {"muzzle": 1.0}}))
        outs = [M.render(card, {**M.poses.pose(pn, 0.0, card), **extra}, yaw=yy, px=px, faces=True) for pn, yy, extra in views]
        h = min(o["mask"].shape[0] for o in outs)
        w = min(o["mask"].shape[1] for o in outs)
        albedo = np.concatenate([o["albedo"][:h, :w] for o in outs], 0)
        mask = np.concatenate([(o["mask"][:h, :w] > 0.5).astype(F) for o in outs], 0)
        feat = np.zeros(mask.shape, F)
        for j, o in enumerate(outs):
            rl = o["role"][:h, :w]
            for nm in ST.FEATURE_ROLES:
                if nm in o["roles"]:
                    feat[j * h:(j + 1) * h][(o["mask"][:h, :w] > 0.5) & (rl == o["roles"].index(nm))] = 1.0
        bases = PX.dominant_bases(albedo, mask, PX.n_bases_for(spec), boost=1.0 + 25.0 * feat)
        self.ramps = PX.ramps_from_bases(bases, spec)
        return self.ramps

    def frame(self, card: dict, pose: dict, yaw: float, *, painted_filter: bool = True) -> dict:
        """-> {"rgb": cuadro compuesto sobre el telón (float), "alpha", "art" (pixel) , "r" (render)}"""
        r = self.render(card, pose, yaw)
        if self.kind == "pixel":
            art = ST.pixelize_render(r, grid_h=self.H, ssaa=self.ssaa, spec_over=self.spec, ramps=self.ramps)
            rgb, a = art.rgba(1)
            return {"rgb": _over(rgb, a, self.bg), "alpha": a, "art": art, "r": r}
        rgb, m = P.smooth_render(r)
        if painted_filter:
            rgb = P.painterly(rgb, m, keep=P.skin_keep(r))
        return {"rgb": _over(rgb, m, self.bg), "alpha": m, "art": None, "r": r}

    def show(self, im: np.ndarray) -> Image.Image:
        """Para mostrar: el pixel art se agranda SIN suavizar."""
        if self.kind == "pixel":
            k = max(1, int(SHOW_PX // max(im.shape[:2])))
            im = np.repeat(np.repeat(im, k, 0), k, 1)
        return Image.fromarray(_u8(im))


# ------------------------------------------------------------------------------------------------------------------ pose
def yaw_for(pose_name: str, seen_yaw: float) -> float:
    s = -1.0 if seen_yaw <= 0 else 1.0
    if pose_name in ("walk", "run"):
        return s * 72.0
    if pose_name in ("aim", "shoot", "ready"):                                         # con un arma de fuego se la ve de tres cuartos casi de perfil: el caño, las dos manos en la empuñadura y el fogonazo se leen
        return s * max(45.0, min(60.0, abs(seen_yaw) + 15.0 if abs(seen_yaw) > 15 else 50.0))
    if abs(seen_yaw) < 12:
        return s * 25.0                                  # un leve tres cuartos se lee mejor que de frente
    return float(np.clip(seen_yaw, -40, 40))


def pose_at(card: dict, name: str, t: float | None = None) -> dict:
    return M.poses.pose(name, planner.KEY_T.get(name, 0.3) if t is None else t, card)


def pose_reason(name: str, deg: float, n: int, table: dict) -> str:
    """Por qué esa pose (para el procedimiento y el informe): lo que midió el crítico y lo que descartó."""
    t = table.get(name, {})
    others = ", ".join(f"{k} ({v['score']:.2f})" for k, v in sorted(table.items(), key=lambda kv: -kv[1]["score"]) if k != name)
    txt = (f"Se aparta {deg}° de la pose de tu imagen (media sobre {n} segmentos de brazos y piernas) y se lee bien: legibilidad {t.get('read', 0):.2f} "
           f"(se ven la cara, las manos, los pies y lo que lleva en la mano).")
    if t.get("notes"):
        txt += " Ojo: " + "; ".join(t["notes"]) + "."
    return txt + (f" Descarté: {others}." if others else "")


STILL_SKIP = ("run", "jump", "dance", "celebrate")                      # poses de «en pleno movimiento»: sirven de animación, mal de foto fija (salvo que las pidas)


def choose_pose(card: dict, seen, *, exclude=()) -> tuple[str, float, int, dict]:
    """La pose NUEVA para el cuadro fijo: distinta de la de la imagen (≥ 35° de diferencia media si se puede) y LEGIBLE: se ven la cara, las dos manos, los pies y lo
    que lleva en la mano. Una pose que se aparta mucho pero deja una mano o el arma escondidas pierde contra una que se lee bien.
    -> (nombre, grados de diferencia media, segmentos comparados, tabla {pose: {"deg", "read", "score"}})."""
    src = P.pose_vector({k: v for k, v in seen.joints.items() if v is not None})
    ref = audit.part_areas(M.render(card, pose_at(card, "idle"), yaw=0.0, px=240, faces=False, ground_shadow=False))
    table, n_seg = {}, 0
    for name in planner.candidate_poses(card):
        if name in exclude or name in STILL_SKIP:
            continue
        r = M.render(card, pose_at(card, name), yaw=yaw_for(name, seen.yaw), px=240, faces=True, ground_shadow=False)
        d, n = P.pose_distance(src, P.pose_vector(P.joints2d(r)))
        rd = audit.readability(r, ref)
        n_seg = max(n_seg, n)
        far = min(1.0, d / 45.0) - 0.25 * max(0.0, (d - 90.0) / 60.0)           # más distinta es mejor hasta ~45°; pasada de 90° ya es una pose extrema
        # quien lleva un arma de fuego se dibuja listo para usarla: agacharse con el arma a un costado casi nunca se lee bien (la mano y el arma se esconden)
        armed = any(k in planner.RANGED for k in planner.held_kinds(card))
        prior = ({"ready": 0.06, "aim": 0.05, "shoot": 0.04} if armed else
                 {"wave": 0.06, "idle": 0.05, "walk": 0.03, "crouch": -0.12, "sit": -0.12, "punch": -0.06}).get(name, 0.0)       # una hoja de personaje no se hace agachado ni sentado
        table[name] = {"deg": round(float(d), 1), "n": n, "read": rd["score"], "notes": rd["notes"], "score": round(float(0.6 * rd["score"] + 0.4 * far + prior), 3)}
    if not table:                                                                  # todo excluido: la menos mala de las que había
        return choose_pose(card, seen, exclude=())
    best = max(table, key=lambda k: (table[k]["score"], table[k]["deg"]))
    return best, table[best]["deg"], table[best]["n"], table


# ------------------------------------------------------------------------------------------------------------------ guardado
def _save_anim(frames: list, folder: Path, name: str, fps: int, lossless: bool) -> dict:
    folder.mkdir(parents=True, exist_ok=True)
    ms = int(1000 / fps)
    info = {"frames": len(frames), "fps": fps}
    if features.check("webp"):
        frames[0].save(folder / f"{name}.webp", save_all=True, append_images=frames[1:], duration=ms, loop=0, lossless=lossless, quality=88, method=4)
        info["webp"] = f"{name}.webp"
    pal = frames[len(frames) // 2].convert("P", palette=Image.ADAPTIVE, colors=255)
    seq = [f.quantize(palette=pal, dither=Image.NONE if lossless else Image.FLOYDSTEINBERG) for f in frames]
    seq[0].save(folder / f"{name}.gif", save_all=True, append_images=seq[1:], duration=ms, loop=0, disposal=1)
    info["gif"] = f"{name}.gif"
    return info


def _label(im: Image.Image, text: str, min_w: int = 300) -> Image.Image:
    w = max(im.width, min_w)
    out = Image.new("RGB", (w, im.height + 20), (30, 30, 34))
    out.paste(im, ((w - im.width) // 2, 20))
    ImageDraw.Draw(out).text((5, 3), _ascii(text)[:80], fill=(235, 235, 235), font=_font(12))
    return out


def _sheet(cells: list, cols: int = 3, pad: int = 6, bg=(22, 22, 26)) -> Image.Image:
    w = max(c.width for c in cells)
    h = max(c.height for c in cells)
    rows = (len(cells) + cols - 1) // cols
    sh = Image.new("RGB", (cols * (w + pad) + pad, rows * (h + pad) + pad), bg)
    for i, c in enumerate(cells):
        sh.paste(c, (pad + (i % cols) * (w + pad), pad + (i // cols) * (h + pad)))
    return sh


def _style_info(seen, seens) -> dict:
    pix = [s.pixel for s in seens if s.pixel.get("is_pixel")]
    kind = "pixel" if pix and len(pix) >= len(seens) / 2 else "painted"
    pal = []
    for s in seens:
        for c in s.palette:
            if c not in pal:
                pal.append(c)
    return {"kind": kind, "native_h": float(np.median([p["native_h"] for p in pix])) if pix else None, "block": float(np.median([p["block"] for p in pix])) if pix else None,
            "palette": pal[:12]}


# ------------------------------------------------------------------------------------------------------------------ la corrida
def make(lib: Library, cid: str, settings: dict | None = None, *, progress=None, check=None) -> dict:
    s = dict(settings or {})
    quality = s.get("quality") or "normal"
    if quality not in recon_mod.QUALITY:
        raise CharacterError("la calidad es rapida, normal o exhaustiva")
    text = (s.get("text") or "").strip()
    meta = lib.get(cid)
    t0 = time.time()
    timings: dict = {}
    warnings: list = []
    sections: list = []
    led = CAP.Ledger()                              # qué capacidades de verdad se usaron en esta corrida (se compara con lo planeado)

    def tick(frac, message):
        if check:
            check()
        if progress:
            progress(min(0.99, frac), message)

    def mark(name, since):
        timings[name] = round(time.time() - since, 1)

    seqs = [it.seq for it in lib.refs(cid).items() if it.has_pixels]
    if not seqs:
        raise CharacterError("agregá al menos una imagen antes de empezar")
    rid, folder = lib.new_run(cid)

    # ───────────────────────────────────────────────────────────────────────── 1 · VER
    t = time.time()
    seens, errors = [], {}
    for i, seq in enumerate(seqs):
        tick(0.02 + 0.14 * i / len(seqs), f"Mirando la imagen {i + 1} de {len(seqs)}…")
        try:
            sn = seeing.see(lib, cid, seq, SIDE[quality], check=check)
        except CharacterError as e:
            errors[seq] = str(e)
            continue
        if sn.kind == "environment" and meta.get("kind") != "environment":
            sn.warnings.append("No encontré una figura de personaje en esta imagen (parece un lugar), así que la salteé. Si sí hay un personaje, elegí «Personaje» en Opciones de la ficha; "
                               "para lugares usá un «Escenario».")
            errors[seq] = sn.warnings[-1]
            continue
        seens.append(sn)
    mark("ver", t)
    if not seens:
        raise CharacterError("no encontré ningún personaje en tus imágenes. " + next(iter(errors.values()), ""))
    for k, v in errors.items():
        warnings.append(f"imagen {k}: {v}")
    n_exc = sum(len(sn.excluded) for sn in seens)
    led.use("see.person", f"{len(seens)} imagen(es); {n_exc} zona(s) descartada(s) por no ser del personaje (logos, números, íconos, fondo)")
    led.use("see.pose", "esqueleto medido en cada imagen; lo que no se veía quedó marcado como inferido")
    led.use("see.card", "una ficha de diseño por imagen")
    main = max(seens, key=lambda x: (not x.partial.get("legs"), not x.partial.get("feet"), x.height_px))
    for sn in seens:
        warnings += [w for w in sn.warnings if w not in warnings]
    T._save(Image.fromarray(_u8(main.rgb)), folder, "original.png", 1024)
    see_steps = []
    for sn in seens:
        tag = f"{sn.seq}"
        see_steps.append({"title": f"Imagen {tag}: qué es el personaje y qué no", "detail": " ".join(x["texto"] for x in sn.steps[:4]) or "Aislé al personaje del fondo.",
                          "image": T._save(seeing.isolation_image(sn), folder, f"steps/see_{tag}_isolation.jpg", 1024), "strokes": 0})
        see_steps.append({"title": f"Imagen {tag}: partes del cuerpo", "detail": next((x["texto"] for x in sn.steps if "partes" in x["texto"] or "Dividí" in x["texto"]), "Repartí el cuerpo en partes."),
                          "image": T._save(seeing.parts_image(sn), folder, f"steps/see_{tag}_parts.jpg", 1024), "strokes": 0})
        see_steps.append({"title": f"Imagen {tag}: ficha de diseño medida", "detail": next((x["texto"] for x in sn.steps if "ficha" in x["texto"].lower()), "Medí colores, prendas y proporciones."),
                          "image": T._save(card_image(C.normalize(sn.card)), folder, f"steps/see_{tag}_card.png"), "strokes": 0})
    sections.append({"key": "see", "title": f"Cómo vi {'tu imagen' if len(seens) == 1 else 'tus imágenes'}", "image": T._save(seeing.isolation_image(main), folder, "see.jpg", 1024),
                     "steps": see_steps, "excluded": [{"name": e["name"], "reason": e["reason"], "id": e["id"], "seq": main.seq, "side": SIDE[quality]} for e in main.excluded]})

    # ───────────────────────────────────────────────────────────────────────── 2 · ESTILO
    t = time.time()
    tick(0.18, "Reconociendo el estilo…")
    info = _style_info(main, seens)
    nf = N_FRAMES[quality][info["kind"]]
    card0 = C.normalize(main.card)
    bg = tuple(main.bg_color)
    if info["kind"] == "pixel":
        native = float(info["native_h"] or 72.0)
        ppu = float(np.clip(native / (1.06 if card0["hat"]["kind"] != "none" else 1.0), 40.0, 160.0))
        look = Look("pixel", ppu, bg, quality, {"n_colors": 72, "ramp_len": 3, "dither": 0.0, "outline": "outer", "outline_colored": True,
                                               "inner_lines": ppu >= 60, "hue_shift": 14.0})
        style_text = (f"Es pixel art: cada píxel del dibujo mide ≈ {info['block']:.1f} px de tu imagen y el personaje tiene ≈ {native:.0f} píxeles de alto. "
                      f"Voy a dibujar con esa cuadrícula, rampas de 3 tonos por color y contorno.")
    else:
        look = Look("painted", PAINT_H[quality] / 1.1, bg, quality)
        style_text = "Es un dibujo/render con sombreado suave: lo pinto por capas con pinceles (boceto, colores base, volumen, detalles), con la luz y las proporciones de la ficha."
    palette_img = P.palette_strip(info["palette"] or card0["skin"] and [card0["skin"]])
    sections.append({"key": "style", "title": f"Estilo: {'pixel art' if info['kind'] == 'pixel' else 'pintado'}", "image": T._save(palette_img, folder, "style_palette.png"),
                     "steps": [{"title": "Lo que medí del estilo", "detail": style_text, "image": T._save(palette_img, folder, "steps/style_palette.png"), "strokes": 0}],
                     "style": {"kind": info["kind"], "native_h": info["native_h"], "block": info["block"], "palette": info["palette"]}})
    mark("estilo", t)
    led.use("style.learn", style_text[:140])

    # ───────────────────────────────────────────────────────────────────────── 3 · PLAN
    pl = planner.plan(text, card0, n_images=len(seens), style_kind=info["kind"])
    led.planned = CAP.recommend(n_images=len(seens), text=text, kind=info["kind"], wants_new=pl["mode"] == "otro")
    led.use("agent.plan", "; ".join(pl["decisions"])[:160])
    working = card0
    new_decisions: list = []
    if pl["mode"] == "cambios":
        working, ok, bad = invent.apply_request(card0, text)
        pl["unparsed"] = [u for u in pl["unparsed"] if u in bad]
    elif pl["mode"] == "otro":
        working, new_decisions = invent.new_character(card0, main.palette, seed=int(s.get("seed") or 0) + len(meta.get("runs", [])) + 1)
    sections.append({"key": "plan", "title": "Qué decidí hacer y por qué", "lines": pl["decisions"] + pl["notes"] + new_decisions,
                     "understood": pl["understood"], "unparsed": pl["unparsed"], "entendidas": pl.get("entendidas", [])})
    warnings += pl["notes"]
    # ───────────────────────────────────────────────────────────────────────── 3b · INVESTIGAR (obligatorio y visible en cada corrida)
    t = time.time()
    tick(0.20, "Investigando referencias abiertas…")
    from ..core import paths as _paths
    from ..research import investigate as INV
    try:
        inv = INV.investigate(_paths.home(), INV.queries_for(kind=info["kind"], card=card0, name=meta.get("name", ""), text=text, by_name=bool(s.get("research_by_name", True)), lang=str(s.get("lang") or "es")),
                              own_palette=[c for c in (info.get("palette") or []) if isinstance(c, str) and c.startswith("#")][:8], check=check)
    except Exception as e:   # noqa: BLE001 — investigar nunca tira la corrida: queda dicho qué pasó
        inv = {"status": "error", "queries": [], "sources": [], "findings": [], "n_findings": 0, "lines": [f"La investigación falló ({type(e).__name__}); la anoto y sigo con lo que ya sé."], "pixels_saved": False}
    sections.append({"key": "research", "title": "Investigar: lo que busqué y encontré", "lines": inv["lines"], "research": inv})
    mark("investigar", t)
    led.use("research.investigate", f"{inv['n_findings'] if 'n_findings' in inv else 0} hallazgo(s) · estado {inv['status']}")

    # ───────────────────────────────────────────────────────────────────────── 4 · OBRA (el personaje original, de nuevo, en otra pose)
    t = time.time()
    tick(0.22, "Eligiendo la pose nueva…")
    if pl["clip"]:
        pose_name, pose_deg, pose_n, pose_table = pl["clip"], None, 0, {}
    else:
        pose_name, pose_deg, pose_n, pose_table = choose_pose(card0, main)
    yaw = yaw_for(pose_name, main.yaw)
    action = pl["action"] or ("run" if pose_name == "walk" else "walk")
    second = ("shoot" if any(k in planner.RANGED for k in planner.held_kinds(card0)) else "wave") if not pl["action"] else None
    action_poses = M.poses.clip(action, nf, card0)
    second_poses = M.poses.clip(second, nf, card0) if second and second != action else None
    # vuelta completa (hoja de personaje): cuerpo y ropa se arman en 3D, así que la espalda sale de las mismas piezas; lo que no se ve en tu imagen queda «inferido» por reglas
    third = "turn" if (not pl["action"] and quality != "rapida") else None
    third_poses = M.poses.clip(third, nf, card0) if third else None
    still_pose = pose_at(card0, pose_name)
    # el personaje nuevo (o con cambios) elige SU pose: sin arma no se queda «apuntando» con las manos vacías, y con una escopeta nueva no queda «quieto»
    new_pose_name, new_pose_why = pose_name, ""
    if pl["mode"] != "mismo" and not pl["clip"]:
        armed0, armed1 = (any(k in planner.RANGED for k in planner.held_kinds(c)) for c in (card0, working))
        if armed0 != armed1 or pose_name not in planner.candidate_poses(working):
            new_pose_name = choose_pose(working, main)[0]
            new_pose_why = (f"El personaje {'nuevo ' if pl['mode'] == 'otro' else ''}{'no lleva' if armed0 and not armed1 else 'lleva'} un arma de fuego: "
                            f"su pose es «{M.poses.label(new_pose_name)}», no la del original.")
    # la cámara del cuadro quieto se ajusta a SU pose (para que el personaje se vea grande); cada animación tiene su cámara, ajustada a todos sus cuadros
    extra = ((working, pose_at(working, new_pose_name)),) if pl["mode"] != "mismo" else ()
    look.fit_camera(card0, [still_pose], yaw, extra=extra)
    if info["kind"] == "pixel":
        look.make_ramps(card0, yaw)
    tick(0.26, "Armando el personaje desde la ficha…")
    fr = look.frame(card0, still_pose, yaw)
    r = fr["r"]
    seed = int(s.get("seed") or 0)
    steps = [{"title": "Ficha de diseño (lo único que sé del personaje)", "detail": f"{len(json.dumps(card0, ensure_ascii=False).encode())} bytes de colores, prendas y proporciones. "
              "Sin píxeles de tu imagen: de acá en adelante no vuelvo a mirarla.", "image": T._save(card_image(card0), folder, "steps/card.png"), "strokes": 0},
             {"title": f"Pose elegida: {pose_name}", "detail": (pose_reason(pose_name, pose_deg, pose_n, pose_table) if pose_deg is not None else "La pediste vos. ") +
                                                             " El esqueleto respeta el largo de cada hueso.", "image": T._save(P.skeleton_image(r), folder, "steps/skeleton.jpg", 1024), "strokes": 0},
             {"title": "Volúmenes", "detail": "Cuerpo, ropa, pelo y equipo como formas 3D con una luz gris: así se bloquea el cuerpo antes de darle color.",
              "image": T._save(look.show(_over(P.volume_image(r), r["mask"], (0.93, 0.93, 0.92))), folder, "steps/volumes.jpg", 1024), "strokes": 0},
             {"title": "Colores base", "detail": "Cada pieza con su color de la ficha, sin luz.", "image": T._save(look.show(_over(P.flat_colors(r), r["mask"], (0.93, 0.93, 0.92))), folder, "steps/flat.jpg", 1024), "strokes": 0}]
    obra: dict
    if info["kind"] == "pixel":
        strokes, stage_counts = P.pixel_strokes(fr["art"], bg=look.bg)
        W, H = fr["art"].size
        total = len(strokes)
        stage_end = {}
        for i, (st, _) in enumerate(strokes):
            stage_end[st] = i + 1
        titles = {1: ("Fondo", "Una pasada ancha con el color del telón."), 3: ("Colores base", "Cada pieza con el tono medio de su color, por filas de píxeles."),
                  4: ("Volumen y sombras", "Las sombras y las luces sobre ese tono medio."), 5: ("Contorno y detalles", "Contorno de 1 px, líneas entre piezas y rasgos.")}
        for st, (ttl, det) in titles.items():
            if st not in stage_end:
                continue
            img, cov = P.replay_pixel_strokes(strokes, W, H, bg=look.bg, upto=stage_end[st])
            steps.append({"title": ttl, "detail": det, "image": T._save(look.show(img), folder, f"steps/obra_{st}.png"),
                          "strokes": sum(c["strokes"] for c in stage_counts if c["stage"] == st)})
        checkpoints = []
        for k, n in enumerate(np.unique(np.linspace(1, total, min(total, 48)).round().astype(int))):
            img, _ = P.replay_pixel_strokes(strokes, W, H, bg=look.bg, upto=int(n))
            checkpoints.append({"stroke": int(n), "image": T._save(look.show(img), folder, f"frames/obra_{k:03d}.png")})
        T.save_strokes(folder / "obra_strokes.bin", strokes, W, H, checkpoints)
        final_rgb = fr["rgb"]
        rep, _ = P.replay_pixel_strokes(strokes, W, H, bg=look.bg)
        paint_exact = bool(np.abs(rep - final_rgb).max() * 255 < 0.51)
        obra = {"steps": steps, "frames": checkpoints, "strokes": "obra_strokes.bin", "total_strokes": total, "seconds": round(time.time() - t, 1),
                "metrics": {"strokes": total, "strokes_exact_sum": paint_exact, "grid": [W, H]}}
    else:
        tick(0.3, "Pintando la obra…")
        target = fr["rgb"]
        rec = recon_mod.reconstruct(target, r["mask"], joints=P.joints2d(r), quality=quality, seed=seed, budget=PAINT_CAP[quality],
                                    progress=lambda f, label: tick(0.3 + 0.28 * f, f"Pintando: {label}…"), check=check)
        data = T._save_reconstruction(rec, folder, "obra")
        data["steps"] = steps + data["steps"]
        final_rgb = rec.result
        capped = bool(rec.seconds >= PAINT_CAP[quality] * 0.98)
        if capped:
            warnings.append(f"El repintado llegó al tope de {PAINT_CAP[quality]:.0f} s de este aparato antes de terminar: la obra puede tener menos detalle fino que en una máquina más rápida.")
        obra = {**data, "metrics": {"strokes": data["total_strokes"], "target": "render del maniquí (no tu imagen)", "capped": capped}}
    mark("obra", t)
    led.use("draw.mannequin", "el generador recibió la ficha y la pose, nunca la imagen")
    led.use("draw.pixel" if info["kind"] == "pixel" else "draw.painted", f"{obra['metrics'].get('strokes')} pinceladas")
    T._save(look.show(final_rgb), folder, "obra.png")
    sections.append({"key": "obra", "title": f"Obra nueva: {card0['name']} en pose «{pose_name}»", "image": "obra.png", "model": None, **{k: v for k, v in obra.items() if k != "model"},
                     "pose": pose_name, "yaw": yaw})
    # lo original al lado (solo para mirar: el generador no lo usó)
    cmp_img = _sheet([_label(Image.fromarray(_u8(main.rgb)).resize((int(main.rgb.shape[1] * 380 / main.rgb.shape[0]), 380), Image.NEAREST if info["kind"] == "pixel" else Image.LANCZOS), "tu imagen (no se usó para dibujar)"),
                      _label(look.show(final_rgb).resize((int(look.show(final_rgb).width * 380 / look.show(final_rgb).height), 380), Image.NEAREST if info["kind"] == "pixel" else Image.LANCZOS), "obra nueva")], cols=2)
    T._save(cmp_img, folder, "obra_vs_original.png")
    sections[-1]["sheet"] = "obra_vs_original.png"

    # ───────────────────────────────────────────────────────────────────────── 5 · ANIMACIÓN
    t = time.time()
    anim_sections = []
    clips = [(action, action_poses)] + ([(second, second_poses)] if second_poses else []) + ([(third, third_poses)] if third_poses else [])
    audits = {}
    for ci, (cname, cposes) in enumerate(clips):
        tick(0.6 + 0.12 * ci / max(1, len(clips)), f"Animando ({M.poses.label(cname)})…")
        ya = yaw_for(cname, main.yaw)
        cl_look = look
        if cname in ("walk", "run", "shoot", "turn") or abs(ya - yaw) > 1:
            cl_look = Look(look.kind, look.ppu, look.bg, quality, look.spec).fit_camera(card0, cposes, ya)        # cada clip, con su cámara (el fogonazo y el giro no se cortan)
            if info["kind"] == "pixel":
                cl_look.ramps = look.ramps
        rgb_frames, rigs, masks = [], [], []
        for i, ps in enumerate(cposes):
            if check:
                check()
            f = cl_look.frame(card0, ps, float(ps.get("_yaw", ya)))
            rgb_frames.append(f["rgb"])
            rigs.append(f["r"]["rig"])
            masks.append(audit.body_mask(f["r"]))
        pil = [cl_look.show(x) for x in rgb_frames]
        inf = _save_anim(pil, folder, f"anim_{cname}", M.poses.clip_fps(cname, len(pil)), lossless=info["kind"] == "pixel")
        strip = animate.filmstrip(pil, cols=min(8, len(pil)))
        keys = [{"title": f"Cuadro {i + 1} de {len(pil)}", "detail": "Pose del esqueleto en este momento; el largo de los huesos no cambia.",
                 "image": T._save(P.skeleton_image(M.render(card0, cposes[i], yaw=float(cposes[i].get("_yaw", ya)), px=cl_look.H * cl_look.ssaa, width=cl_look.W * cl_look.ssaa,
                                                            cam={"ppu": cl_look.ppu * cl_look.ssaa, **cl_look.cam}, faces=False, ground_shadow=False)),
                                  folder, f"steps/anim_{cname}_key{i}.jpg", 640), "strokes": 0} for i in (0, len(pil) // 4, len(pil) // 2, 3 * len(pil) // 4)]
        keys.append({"title": "Todos los cuadros", "detail": "Cada cuadro se dibuja entero desde la ficha y la pose; nada se recorta ni se mueve de otro dibujo.",
                     "image": T._save(strip, folder, f"anim_{cname}_strip.png" if info["kind"] == "pixel" else f"anim_{cname}_strip.jpg", 1600), "strokes": 0})
        audits[cname] = audit.clip_report(cname, rigs, masks, card0)
        anim_sections.append({"key": "anim" if ci == 0 else f"anim{ci + 1}", "title": f"Animación: {M.poses.label(cname)}", "image": inf.get("webp") or inf.get("gif"), "gif": inf.get("gif"),
                              "action": cname, "frames_count": inf["frames"], "fps": inf["fps"], "steps": keys, "audit": audits[cname]})
    sections += anim_sections
    mark("animacion", t)
    led.use("move.clips", ", ".join(M.poses.label(c) for c in audits))
    led.use("move.secondary", "pelo con resortes, parpadeo" + (", fogonazo del arma" if "shoot" in audits else ""))
    led.use("agent.critic", f"{len(audits)} animación(es) medidas: largo de huesos, piezas sueltas, alcance de las manos al arma")

    # ───────────────────────────────────────────────────────────────────────── 6 · VARIANTES / PERSONAJE NUEVO / CAMBIOS
    t = time.time()
    tick(0.74, "Variantes…")
    extra_info: dict = {}
    base_still = pose_at(card0, pose_name)

    def sprite_of(cd, pose, ya=None, *, ramps_from=None):
        lk = look
        if info["kind"] == "pixel":
            lk = Look("pixel", look.ppu, look.bg, quality, look.spec)
            lk.cam, lk.H, lk.W = look.cam, look.H, look.W
            lk.make_ramps(cd, ya if ya is not None else yaw)
        f = lk.frame(cd, pose, yaw if ya is None else ya)
        return lk.show(f["rgb"]), f

    if pl["mode"] == "mismo":
        vs = invent.variants(card0, min(pl["variants"], N_VARIANTS[quality]) if quality == "rapida" else max(pl["variants"], N_VARIANTS[quality]), seed=seed + 7)
        cells, vsteps, vlist = [], [], []
        for i, v in enumerate(vs):
            if check:
                check()
            im, f = sprite_of(v["card"], pose_at(v["card"], pose_name))
            name = T._save(im, folder, f"variants/v{i}.png")
            cells.append(_label(im, f"{v['name']}"))
            vlist.append({"name": v["name"], "image": name, "changes": v["changes"], "identity_intact": invent.identity_intact(card0, v["card"]),
                          "card_bytes": len(json.dumps(v["card"], ensure_ascii=False).encode())})
            vsteps.append({"title": v["name"], "detail": "; ".join(v["changes"]) + (". La cara, la piel y el cuerpo siguen siendo los mismos." if vlist[-1]["identity_intact"] else ". ¡Atención: cambió la identidad!"),
                           "image": name, "strokes": 0})
        T._save(_sheet(cells, cols=min(3, len(cells))), folder, "variants.png")
        sections.append({"key": "variants", "title": f"{len(vs)} variantes del mismo personaje", "image": "variants.png", "variants": vlist, "steps": vsteps})
        extra_info["variants"] = vlist
        led.use("invent.same", "mismo personaje, otra pose: la cara y el cuerpo no cambian")
        led.use("invent.variants", f"{len(vs)} variantes")
    elif pl["mode"] == "cambios":
        im_old, _ = sprite_of(card0, base_still)
        im_new, f2 = sprite_of(working, pose_at(working, new_pose_name))
        T._save(im_new, folder, "edit.png")
        T._save(_sheet([_label(im_old, "antes"), _label(im_new, "después")], cols=2), folder, "edit_compare.png")
        nov = invent.novelty(card0, working)
        sections.append({"key": "edit", "title": "Con tus cambios", "image": "edit.png", "sheet": "edit_compare.png",
                         "steps": [{"title": "Cambios aplicados a la ficha", "detail": "; ".join(pl["understood"]) + (". " if pl["understood"] else "") +
                                    ("La cara, la piel y el cuerpo no cambian: no los pediste." if invent.identity_intact(card0, working) else "Cambió la identidad porque lo pediste.") +
                                    (" " + new_pose_why if new_pose_why else ""),
                                    "image": "edit_compare.png", "strokes": 0}], "novelty": nov})
        extra_info["edit"] = nov
        led.use("invent.words", text[:120])
    else:  # otro personaje
        tick(0.78, "Pintando el personaje nuevo…")
        nov_ok, nov = invent.is_novel(card0, working)
        w_pose = pose_at(working, new_pose_name)
        im_new, f2 = sprite_of(working, w_pose)
        im_old, _ = sprite_of(card0, base_still)
        T._save(im_new, folder, "new.png")
        T._save(_sheet([_label(im_old, "original (rehecho desde la ficha)"), _label(im_new, "personaje nuevo, mismo estilo")], cols=2), folder, "new_vs_original.png")
        nsteps = [{"title": "Decisiones de diseño", "detail": " ".join(new_decisions + ([new_pose_why] if new_pose_why else [])), "image": T._save(card_image(working), folder, "steps/new_card.png"), "strokes": 0},
                  {"title": "Comparación con el original", "detail": f"Guarda de novedad: {nov['n_attrs']} prendas/equipo distintos, color medio {nov['color_delta_mean']} de distancia, cara {nov['face_delta']}, cuerpo {nov['body_delta']} → "
                   + ("pasa" if nov_ok else "NO pasa"), "image": "new_vs_original.png", "strokes": 0}]
        sections.append({"key": "new", "title": f"Personaje nuevo: {working['name']}", "image": "new.png", "sheet": "new_vs_original.png", "steps": nsteps, "novelty": nov, "novel": nov_ok,
                         "decisions": new_decisions})
        extra_info["new"] = {**nov, "novel": nov_ok, "card_digest": C.digest(working)}
        led.use("invent.new", "diseño nuevo en el mismo estilo; guarda de novedad: " + ("pasó" if nov_ok else "no pasó"))
        if not nov_ok:
            warnings.append("El personaje nuevo no pasó todas las guardas de novedad; mirá la comparación.")
        # su propia animación corta en el mismo estilo
        ya = yaw_for(action, main.yaw)
        new_poses = M.poses.clip(action, nf, working)
        lk = Look(look.kind, look.ppu, look.bg, quality, look.spec).fit_camera(working, new_poses, ya)
        if info["kind"] == "pixel":
            lk.make_ramps(working, ya)
        pil = [lk.show(lk.frame(working, ps, float(ps.get("_yaw", ya)))["rgb"]) for ps in new_poses]
        inf = _save_anim(pil, folder, "anim_new", M.poses.clip_fps(action, len(pil)), lossless=info["kind"] == "pixel")
        sections.append({"key": "anim_new", "title": f"Animación del personaje nuevo: {M.poses.label(action)}", "image": inf.get("webp") or inf.get("gif"), "gif": inf.get("gif"), "action": action,
                         "frames_count": inf["frames"], "fps": inf["fps"], "steps": [{"title": "Todos los cuadros", "detail": "Dibujados desde la ficha nueva.",
                                                                                      "image": T._save(animate.filmstrip(pil, cols=min(8, len(pil))), folder, "anim_new_strip.png", 1600), "strokes": 0}]})
    # el resto de las imágenes: cada personaje, de nuevo
    if len(seens) > 1:
        cells = []
        for sn in seens:
            if sn is main:
                continue
            c2 = C.normalize(sn.card)
            pn, _, _, _ = choose_pose(c2, sn)
            lk = Look(look.kind, look.ppu, tuple(sn.bg_color), quality, look.spec).fit_camera(c2, [pose_at(c2, pn)], yaw_for(pn, sn.yaw))
            if info["kind"] == "pixel":
                lk.make_ramps(c2, yaw_for(pn, sn.yaw))
            im = lk.show(lk.frame(c2, pose_at(c2, pn), yaw_for(pn, sn.yaw))["rgb"])
            cells.append(_label(im, f"imagen {sn.seq} rehecha ({pn})"))
        if cells:
            led.use("style.gallery", f"{len(seens)} imágenes: un solo estilo y un dibujo rehecho por personaje")
            sections.append({"key": "gallery", "title": "Los demás personajes, rehechos desde cero", "image": T._save(_sheet(cells, cols=3), folder, "gallery.png")})
    mark("variantes", t)

    # ───────────────────────────────────────────────────────────────────────── 7 · INFORME
    card_bytes = len(json.dumps(working if pl["mode"] != "mismo" else card0, ensure_ascii=False).encode())
    report = {
        "generator_saw_image": False,
        "generator_inputs": {"card_digest": C.digest(card0), "card_bytes": len(json.dumps(card0, ensure_ascii=False).encode()), "pose": pose_name, "yaw": yaw, "style": info["kind"]},
        "modules_that_read_images": list(MODULES_THAT_READ_IMAGES),
        "pose_difference_deg": pose_deg, "pose_segments_compared": pose_n, "pose_table": pose_table,
        "paint": {"strokes": obra["metrics"].get("strokes"), "exact_sum": obra["metrics"].get("strokes_exact_sum"), "seconds": obra.get("seconds"),
                  "capped": obra["metrics"].get("capped", False)},
        "audits": audits, "extra": extra_info,
        "timings": {**timings, "total": round(time.time() - t0, 1)},
        "cannot_represent": ["texturas finas de tela y piel", "insignias o logos con forma exacta", "detalles que estaban tapados en la imagen (los completé con reglas de vestuario)"],
    }
    lines = [f"El dibujo salió de una ficha de {report['generator_inputs']['card_bytes']} bytes (huella {report['generator_inputs']['card_digest']}), la pose «{pose_name}» y la vista {yaw:.0f}°: el generador no recibió ninguna imagen.",
             f"Pinceladas: {report['paint']['strokes']}" + (" (suman exactamente el dibujo final)" if report['paint']['exact_sum'] else "") + f" · tiempo total {report['timings']['total']} s."]
    if pose_deg is not None:
        lines.append(f"La pose nueva difiere {pose_deg}° de la de tu imagen (media sobre {pose_n} segmentos).")
    for cname, a in audits.items():
        slide = f", el pie de apoyo se desliza {a['foot_slide_pct']} % de la altura" if a.get("foot_slide_pct") is not None else ""
        lines.append(f"Animación «{cname}»: el largo de los huesos varía {a['bone_dev_pct']} %{slide}; el dibujo tiene {a['components_max']} pieza(s) conectada(s) como máximo.")
    lines.append("Todavía no iguala la referencia (próxima mejora, se mide y se sigue entrenando): " + "; ".join(report["cannot_represent"]) + ".")
    report["capabilities"] = led.report()
    used = report["capabilities"]["used"]
    lines.append(f"Capacidades que usé en esta corrida ({len(used)}): " + "; ".join(u["title"] for u in used) + ".")
    if report["capabilities"]["not_used"]:
        lines.append("Planeadas y no usadas: " + "; ".join(f"{u['title']} ({u['why']})" for u in report["capabilities"]["not_used"]) + ".")
    sections.append({"key": "report", "title": "Informe de la corrida", "lines": lines, "report": report})

    # ───────────────────────────────────────────────────────────────────────── guardar
    if progress:
        progress(0.99, "Guardando…")
    jsonio.write_json(folder / "card.json", card0)
    jsonio.write_json(folder / "report.json", {"lines": lines, "report": report, "warnings": list(dict.fromkeys(warnings)), "understood": pl["understood"], "text": text,
                                               "version": ATELIER_VERSION})
    if pl["mode"] != "mismo":
        jsonio.write_json(folder / "card_new.json", working)
    cap = {"mode": info["kind"], "components": [style_text], "summary": style_text, "title": "pixel art" if info["kind"] == "pixel" else "pintado",
           "tags": [info["kind"]], "palette": info["palette"], "proportions": card0["body"]}
    run = {"schema": 2, "engine": ENGINE, "kind": "obra", "id": rid, "character": cid, "name": meta["name"], "created": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "type": "obra",
           "quality": quality, "main": main.seq, "refs": [x.seq for x in seens], "new_refs": [], "learned_poses": 0, "views": {}, "style": cap,
           "understood": pl["understood"], "warnings": list(dict.fromkeys(warnings)), "seconds": round(time.time() - t0, 1), "timings": timings,
           "mode": pl["mode"], "sections": sections, "text": text, "atelier_version": ATELIER_VERSION, "pixel": info["kind"] == "pixel"}
    jsonio.write_json(folder / "run.json", run)

    def apply(m):
        m["learned"] = {"refs": [x.seq for x in seens], "new_refs": [], "poses": [], "views": {}, "style": cap, "card": card0, "base": {}}
        m["runs"].append({"id": rid, "engine": ENGINE, "created": run["created"], "quality": quality, "type": "obra", "pct": None})
        del m["runs"][:-30]

    lib.modify(cid, apply)
    if progress:
        progress(1.0, "Listo")
    return run
