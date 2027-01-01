"""Exportador Godot: arte pintado con la cápsula + niveles generados + sonido procedural + plantilla GDScript = proyecto Godot 4 completo.

Arquetipos:
  platformer2d  plataformas 2D por niveles (carrera, salto variable, enemigos, púas, puntos de control, meta).
  explore3d     exploración en 3D (isla, orbes, baliza); es el arquetipo de las dimensiones «3d» e «híbrido» (ver godot3d.py).

El proyecto sale con un robot de autoprueba (`--selftest`) que juega con la física real de Godot, controles negativos incluidos.
Todo es determinista: misma especificación + misma cápsula + misma semilla = mismos archivos (salvo los PNG, que dependen de la versión de Pillow).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import tempfile
import time
import unicodedata
from pathlib import Path

from ..artistic.capsule import StyleCapsule
from ..core import synth
from . import art, collector, godot, levels
from .spec import GameSpec

TEMPLATE = Path(__file__).parent / "templates" / "godot_game"
GENERATOR_VERSION = 1
GODOT_FEATURES = "4.8"
MODES = ("platformer2d", "explore3d")
# Renderizadores de Godot 4: «auto» elige el que corresponde a cada destino (PC → forward_plus, celulares → mobile, web → gl_compatibility, el único que
# el navegador soporta). gl_compatibility en PC/celular solo se usa si se pide (equipos viejos).
RENDERERS = ("auto", "forward_plus", "mobile", "gl_compatibility")
_FEATURE_NAME = {"forward_plus": "Forward Plus", "mobile": "Mobile", "gl_compatibility": "GL Compatibility"}


def renderer_plan(renderer: str = "auto") -> dict:
    """Método de render por destino: {«desktop», «mobile», «web»}. Se elige por destino y no se fija el más modesto."""
    r = renderer if renderer in RENDERERS else "auto"
    if r == "auto":
        return {"desktop": "forward_plus", "mobile": "mobile", "web": "gl_compatibility"}
    if r == "gl_compatibility":
        return {"desktop": r, "mobile": r, "web": r}
    return {"desktop": r, "mobile": r, "web": "gl_compatibility"}
DIMENSIONS = ("2d", "3d", "hybrid")
EXPORT_PLATFORMS = ("linux", "windows", "macos", "web", "android")
IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", ".godot", "*.uid")


# ============================================================================================ utilidades
_RESERVADOS_WINDOWS = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(10)), *(f"lpt{i}" for i in range(10))}


def slugify(name: str) -> str:
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    if s in _RESERVADOS_WINDOWS:          # «con.x86_64» o la carpeta «con/» no se pueden crear en Windows
        s += "-juego"
    return s or "juego"


def package_name(name: str) -> str:
    seg = re.sub(r"[^a-z0-9]+", "", slugify(name)) or "juego"
    if seg[0].isdigit():
        seg = "g" + seg
    return f"com.kernel.{seg}"


def _sha(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _color(hx: str, a: float = 1.0) -> str:
    h = hx.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return f"Color({r:.4f}, {g:.4f}, {b:.4f}, {a:g})"


# ============================================================================================ textos del juego
def build_strings(spec: GameSpec, theme: dict) -> dict:
    motes_es, motes_en = theme["motes"]
    es = {
        "subtitle": "Un juego pintado con el estilo «{style}»", "play": "Jugar", "continue": "Continuar (nivel {n})", "new_game": "Partida nueva",
        "levels": "Niveles", "options": "Opciones", "quit": "Salir", "credits": "Hecho con Kernel · el arte y el sonido los generó el programa",
        "back": "Volver", "music": "Música", "sfx": "Efectos", "language": "Idioma", "fullscreen": "Pantalla completa",
        "paused": "Pausa", "resume": "Seguir", "restart": "Reiniciar nivel", "to_menu": "Menú principal",
        "level_complete": "¡Nivel completo!", "time_out": "Se acabó el tiempo", "game_over": "¡Ups!", "ending_title": "¡Terminaste el juego!",
        "ending_text": "Recogiste la luz de todas las zonas. Gracias por jugar.",
        "res_motes": motes_es.capitalize() + ": {a}/{b}", "res_gems": "Gemas: {a}/{b}", "res_time": "Tiempo: {t}", "res_score": "Puntaje: {n}",
        "new_record": "¡Récord nuevo!", "next_level": "Siguiente nivel", "retry": "Reintentar", "replay": "Jugar otra vez",
        "hint_keys": "← → para moverte · Espacio para saltar (mantenlo para saltar más alto) · Pisa a los enemigos desde arriba",
        "hint_touch": "Toca los botones para moverte y saltar · Pisa a los enemigos desde arriba",
        "hint_keys3d": "WASD o flechas para moverte · Espacio para saltar · Q/E para girar la cámara · Reúne todos los orbes y llega a la baliza",
        "hint_touch3d": "Mueve con la cruz, salta con el botón · Reúne todos los orbes y llega a la baliza",
        "gem_found": "¡Gema!", "heart_found": "¡Corazón extra!", "checkpoint": "Punto de control", "orb_found": "¡Orbe!", "beacon_locked": "Faltan orbes: {n}",
        "beacon_open": "¡La baliza está lista!",
    }
    en = {
        "subtitle": "A game painted in the «{style}» style", "play": "Play", "continue": "Continue (level {n})", "new_game": "New game",
        "levels": "Levels", "options": "Options", "quit": "Quit", "credits": "Made with Kernel · art and sound generated by the program",
        "back": "Back", "music": "Music", "sfx": "Effects", "language": "Language", "fullscreen": "Fullscreen",
        "paused": "Paused", "resume": "Resume", "restart": "Restart level", "to_menu": "Main menu",
        "level_complete": "Level complete!", "time_out": "Time's up", "game_over": "Oops!", "ending_title": "You finished the game!",
        "ending_text": "You gathered the light of every zone. Thanks for playing.",
        "res_motes": motes_en.capitalize() + ": {a}/{b}", "res_gems": "Gems: {a}/{b}", "res_time": "Time: {t}", "res_score": "Score: {n}",
        "new_record": "New record!", "next_level": "Next level", "retry": "Try again", "replay": "Play again",
        "hint_keys": "← → to move · Space to jump (hold it to jump higher) · Stomp enemies from above",
        "hint_touch": "Tap the buttons to move and jump · Stomp enemies from above",
        "hint_keys3d": "WASD or arrows to move · Space to jump · Q/E to turn the camera · Gather every orb and reach the beacon",
        "hint_touch3d": "Move with the pad, jump with the button · Gather every orb and reach the beacon",
        "gem_found": "Gem!", "heart_found": "Extra heart!", "checkpoint": "Checkpoint", "orb_found": "Orb!", "beacon_locked": "Orbs missing: {n}",
        "beacon_open": "The beacon is ready!",
    }
    return {"es": es, "en": en}


# ============================================================================================ archivos de configuración de Godot
def project_godot(title: str, desc: str, art_info: dict, mode: str, bg_hex: str, version: str = "1.0.0", renderer: str = "auto") -> str:
    pixel = bool(art_info.get("pixel"))
    is3d = mode == "explore3d"
    rp = renderer_plan(renderer)
    rich = rp["desktop"] != "gl_compatibility"          # lo que ofrecen forward_plus y mobile (MSAA 4x, sombras 4096, TAA solo en forward_plus)
    lines = [
        "; Proyecto generado por Kernel. Si lo regenerás, estos archivos se reemplazan; los datos del jugador (user://save.json) no se tocan.",
        "config_version=5", "",
        "[application]", "",
        f'config/name="{title}"', f'config/description="{desc}"', 'run/main_scene="res://main.tscn"',
        f'config/features=PackedStringArray("{GODOT_FEATURES}", "{_FEATURE_NAME[rp["desktop"]]}")', 'config/icon="res://art/icon.png"', f'config/version="{version}"',
        "boot_splash/show_image=false", f"boot_splash/bg_color={_color(bg_hex)}", "run/max_fps=0", "",
        "[autoload]", "", 'Game="*res://scripts/game.gd"', 'Sfx="*res://scripts/sfx.gd"', "",
        "[display]", "", "window/size/viewport_width=1280", "window/size/viewport_height=720", 'window/stretch/mode="canvas_items"', 'window/stretch/aspect="expand"',
        "window/handheld/orientation=0", "window/vsync/vsync_mode=1", "",
        "[input_devices]", "", "pointing/emulate_mouse_from_touch=false", "",
        "[importer_defaults]", "", 'wav={\n"compress/mode": 0,\n"force/max_rate": false\n}', *(['texture={\n"mipmaps/generate": true\n}'] if is3d else []), "",
        "[physics]", "", *(['3d/physics_engine="Jolt Physics"'] if is3d else []), "common/physics_ticks_per_second=60", "common/max_physics_steps_per_frame=8", "common/physics_jitter_fix=0.0", "",
        "[rendering]", "", f'renderer/rendering_method="{rp["desktop"]}"', f'renderer/rendering_method.mobile="{rp["mobile"]}"', f'renderer/rendering_method.web="{rp["web"]}"',
        "textures/vram_compression/import_etc2_astc=true",
        f"textures/canvas_textures/default_texture_filter={0 if pixel else 1}", f"environment/defaults/default_clear_color={_color(bg_hex)}",
    ]
    if is3d:
        lines += ["anti_aliasing/quality/msaa_3d=2" if rich else "anti_aliasing/quality/msaa_3d=1",
                  "lights_and_shadows/directional_shadow/size=4096" if rich else "lights_and_shadows/directional_shadow/size=2048"]
        if rp["desktop"] == "forward_plus":
            lines += ["anti_aliasing/quality/use_taa=true", "anti_aliasing/quality/use_taa.web=false", "anti_aliasing/quality/use_taa.mobile=false"]
        lines += ["", "[shader_globals]", "", 'pisada={\n"type": "vec3",\n"value": Vector3(0, -99, 0)\n}']
    lines.append("")
    return "\n".join(lines)


def _preset(i: int, name: str, platform: str, runnable: bool, options: dict, export_path: str = "") -> str:
    head = [f"[preset.{i}]", "", f'name="{name}"', f'platform="{platform}"', f"runnable={'true' if runnable else 'false'}", "advanced_options=false", "dedicated_server=false",
            'custom_features=""', 'export_filter="all_resources"', 'include_filter=""', 'exclude_filter="tests/*, *.md"', f'export_path="{export_path}"', "patch_list=PackedStringArray()",
            'encryption_include_filters=""', 'encryption_exclude_filters=""', "seed=0", "encrypt_pck=false", "encrypt_directory=false", "script_export_mode=2", "",
            f"[preset.{i}.options]", ""]
    body = []
    for k, v in options.items():
        body.append(f"{k}={json.dumps(v, ensure_ascii=False) if isinstance(v, str) else ('true' if v is True else 'false' if v is False else v)}")
    return "\n".join(head + body) + "\n"


def export_presets(title: str, slug: str, pkg: str, version: str = "1.0.0") -> str:
    """Un preset por destino. Linux y Web se verifican en esta máquina; Windows se exporta si hay plantilla; macOS y Android quedan preparados (necesitan SDK / firma propios)."""
    common = {"custom_template/debug": "", "custom_template/release": ""}
    presets = [
        _preset(0, "Linux", "Linux", True, {**common, "debug/export_console_wrapper": 1, "binary_format/embed_pck": True, "texture_format/s3tc_bptc": True, "texture_format/etc2_astc": False,
                                          "binary_format/architecture": "x86_64"}, f"build/linux/{slug}.x86_64"),
        _preset(1, "Windows", "Windows Desktop", False, {**common, "debug/export_console_wrapper": 1, "binary_format/embed_pck": True, "texture_format/s3tc_bptc": True,
                                                        "texture_format/etc2_astc": False, "binary_format/architecture": "x86_64", "codesign/enable": False,
                                                        "application/modify_resources": False, "application/icon": "", "application/product_name": title, "application/company_name": "",
                                                        "application/file_description": title, "application/file_version": version, "application/product_version": version},
                f"build/windows/{slug}.exe"),
        _preset(2, "macOS", "macOS", False, {**common, "binary_format/architecture": "universal", "application/icon": "", "application/bundle_identifier": pkg, "application/signature": "",
                                            "application/app_category": "Games", "application/short_version": version, "application/version": version, "application/copyright": "",
                                            "codesign/codesign": 0, "notarization/notarization": 0, "texture_format/s3tc_bptc": True, "texture_format/etc2_astc": True},
                f"build/macos/{slug}.zip"),
        _preset(3, "Web", "Web", True, {**common, "variant/extensions_support": False, "variant/thread_support": False, "vram_texture_compression/for_desktop": True,
                                      "vram_texture_compression/for_mobile": False, "html/export_icon": True, "html/custom_html_shell": "", "html/head_include": "",
                                      "html/canvas_resize_policy": 2, "html/focus_canvas_on_start": True, "html/experimental_virtual_keyboard": False,
                                      "progressive_web_app/enabled": False}, f"build/web/index.html"),
        _preset(4, "Android (APK de prueba)", "Android", True, {**common, "gradle_build/use_gradle_build": False, "architectures/arm64-v8a": True, "architectures/armeabi-v7a": False,
                                                            "architectures/x86": False, "architectures/x86_64": False, "version/code": 1, "version/name": version, "package/unique_name": pkg,
                                                            "package/name": title, "package/signed": True, "screen/immersive_mode": True, "screen/support_small": True,
                                                            "screen/support_normal": True, "screen/support_large": True, "screen/support_xlarge": True},
                f"build/android/{slug}.apk"),
        _preset(5, "Android (AAB para Play Store)", "Android", False, {**common, "gradle_build/use_gradle_build": True, "gradle_build/export_format": 1, "gradle_build/min_sdk": "",
                                                                   "gradle_build/target_sdk": "", "architectures/arm64-v8a": True, "architectures/armeabi-v7a": True,
                                                                   "architectures/x86": False, "architectures/x86_64": False, "version/code": 1, "version/name": version,
                                                                   "package/unique_name": pkg, "package/name": title, "package/signed": True, "screen/immersive_mode": True},
                f"build/android/{slug}.aab"),
    ]
    return "\n".join(presets)


# ============================================================================================ el proyecto
def _write_json(path: Path, obj, indent=None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=indent, ensure_ascii=False, separators=(",", ":") if indent is None else None) + "\n", encoding="utf-8")


def _golden(level_dicts: list[dict]) -> dict:
    """Posiciones de enemigos calculadas por Python: la prueba unitaria de Godot comprueba que su fórmula da lo mismo."""
    out = []
    for lvl in level_dicts[:2]:
        for e in lvl["enemies"][:4]:
            for t in (0.0, 1.7, 5.3, 12.9):
                x, y = levels.enemy_pos(e, t)
                out.append({"e": e, "t": t, "x": round(x, 4), "y": round(y, 4)})
    return {"enemy_pos": out}


def export_project(spec: GameSpec, cap: StyleCapsule | None, out_dir, *, mode: str = "platformer2d", dimension: str = "2d", quick: bool = False,
                   progress=None, research: dict | None = None, art_from=None) -> dict:
    """Escribe el proyecto de Godot en `out_dir` (se crea; no se borra nada). Devuelve el informe de lo generado.
    `art_from`: carpeta de un arte ya pintado (con `art/` y `data/art.json`) que se reutiliza en vez de pintar de nuevo (pintar tarda ~2 min)."""
    if mode not in MODES:
        raise ValueError(f"mode: {mode!r} no existe (opciones: {', '.join(MODES)})")
    if dimension not in DIMENSIONS:
        raise ValueError(f"dimension: {dimension!r} no existe (opciones: {', '.join(DIMENSIONS)})")
    if mode == "explore3d":
        from . import godot3d                                                 # import tardío: la parte 3D es opcional
        return godot3d.export_project(spec, cap, out_dir, dimension=dimension, quick=quick, progress=progress, research=research, art_from=art_from)
    out = Path(out_dir)
    if out.exists() and any(out.iterdir()):
        raise FileExistsError(f"{out} ya existe y no está vacío")
    t0 = time.time()
    P = progress or (lambda f, m: None)
    theme = collector.THEMES.get(spec.theme) or collector.THEMES["luz"]
    lang = spec.lang if spec.lang in ("es", "en") else "es"
    zone_names = [z[0][0 if lang == "es" else 1] for z in theme["zones"]]
    slug = slugify(spec.name)
    pkg = package_name(spec.name)
    P(0.02, "Copiando la plantilla…")
    shutil.copytree(TEMPLATE, out, ignore=IGNORE)
    (out / "tests").mkdir(exist_ok=True)
    # ---- arte
    P(0.05, "Pintando el arte con la cápsula…")
    cap = cap or art.default_capsule(spec.palette_entries() or None, name=spec.style_name or "Kernel")
    if art_from:
        src = Path(art_from)
        shutil.copytree(src / "art", out / "art", dirs_exist_ok=True)
        (out / "data").mkdir(exist_ok=True)
        shutil.copyfile(src / "data" / "art.json", out / "data" / "art.json")
        kit = json.loads((out / "data" / "art.json").read_text(encoding="utf-8"))
    else:
        kit = art.build_kit(cap, out, seed=spec.seed, dimension="2d", palette=spec.palette_entries() or None, quick=quick,
                            progress=lambda f, m: P(0.05 + 0.6 * f, m))
    # ---- sonido
    P(0.68, "Componiendo el sonido…")
    mood = "dark" if kit["palette"].get("sky") and _lum(kit["palette"]["sky"]) < 0.35 else "bright"
    snd = synth.write_all(out / "audio", seed=spec.seed, mood=mood)
    # ---- niveles
    P(0.78, "Generando los niveles…")
    tuning = (spec.tuning or {}).get("platformer") or None
    lvls = [levels.build_level(spec.seed, i, lang, zone_names, tuning) for i in range(len(levels.DIFFICULTY))]
    for i, lv in enumerate(lvls, 1):
        _write_json(out / "data" / f"level_{i}.json", lv)
    sims = [levels.simulate(lv, max_seconds=lv["time_limit"] * 1.5) for lv in lvls]
    # ---- datos del juego
    cfg = {"schema": 1, "generator": GENERATOR_VERSION, "mode": "platformer2d", "dimension": "2d", "title": spec.name, "lang": lang, "levels": len(lvls), "zones": zone_names,
           "hearts": 3, "phys": levels.PHYS, "seed": spec.seed, "style": cap.name, "slug": slug}
    _write_json(out / "data" / "game.json", cfg, indent=1)
    _write_json(out / "data" / "strings.json", build_strings(spec, theme), indent=1)
    _write_json(out / "tests" / "golden.json", _golden(lvls))
    bg = kit["palette"].get("sky", "#87a8c8")
    desc = f"{spec.name}: plataformas 2D generado por Kernel (estilo {cap.name})."
    (out / "project.godot").write_text(project_godot(spec.name, desc, kit, "platformer2d", bg, renderer=spec.renderer), encoding="utf-8")
    (out / "export_presets.cfg").write_text(export_presets(spec.name, slug, pkg), encoding="utf-8")
    (out / ".gitignore").write_text(".godot/\nbuild/\n*.import\n.DS_Store\n", encoding="utf-8")
    shutil.copyfile(out / "art" / "icon.png", out / "icon.png")
    (out / "README.md").write_text(readme(spec, cfg, kit, lvls, sims, mode="platformer2d"), encoding="utf-8")
    (out / "DESIGN.md").write_text(design_md(spec, cfg, kit, lvls, sims, research), encoding="utf-8")
    # ---- manifiesto con huellas
    files = sorted(p for p in out.rglob("*") if p.is_file())
    manifest = {"generator": GENERATOR_VERSION, "godot": GODOT_FEATURES, "mode": "platformer2d", "dimension": "2d", "spec": spec.to_dict(), "style": cap.name, "capsule_mode": cap.mode,
                "seconds": round(time.time() - t0, 1), "art_seconds": kit["seconds"], "legibility": kit["legibility"], "sim": [_sim_row(s) for s in sims],
                "files": {p.relative_to(out).as_posix(): {"bytes": p.stat().st_size, "sha256": _sha(p)} for p in files if p.name != "kernel_game.json"}}
    _write_json(out / "kernel_game.json", manifest, indent=1)
    P(1.0, "Listo")
    return {"dir": str(out), "files": len(files) + 1, "bytes": sum(p.stat().st_size for p in files), "title": spec.name, "mode": "platformer2d", "dimension": "2d", "levels": len(lvls),
            "slug": slug, "package": pkg, "style": cap.name, "art_mode": kit["mode"], "sim": [_sim_row(s) for s in sims], "seconds": round(time.time() - t0, 1), "sound": snd}


def _lum(hx: str) -> float:
    h = hx.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _sim_row(s: dict) -> dict:
    return {k: s[k] for k in ("finished", "hits", "motes", "motes_total", "gems", "gems_total", "seconds") if k in s}


# ============================================================================================ documentos
def readme(spec: GameSpec, cfg: dict, kit: dict, lvls: list[dict], sims: list[dict], mode: str) -> str:
    n_lv = len(lvls)
    motes = sum(l["stats"]["motes"] for l in lvls)
    return f"""# {spec.name}

Juego de plataformas 2D generado por **Kernel** — arte, niveles y sonido salen del programa; el código es GDScript de Godot {GODOT_FEATURES} y se puede editar a mano.
Estilo visual: **{kit['style']}** (modo {kit['mode']}). {n_lv} niveles ({motes} motas en total), 3 corazones, puntos de control, enemigos que se pisan, púas y gemas.

## Jugar
```
godot --path .                                  # abre y juega (Godot {GODOT_FEATURES}); F5 si abrís el editor
```
Controles: **← →** o **A D** mueven · **Espacio / W / ↑ / Z** saltan (mantenelo para saltar más alto) · **Esc** pausa · mando: stick/cruceta + A · pantalla táctil: botones en pantalla (se muestran solos en Android, iOS y web táctil).
Se guarda solo (`user://save.json`): niveles desbloqueados, mejor puntaje y estrellas.

## Probar sin mirar (el robot juega con la física real)
```
godot --headless --fixed-fps 60 --path . -- --selftest          # un robot juega los {n_lv} niveles; imprime KGAME_SELFTEST {{json}}; sale con 0 si todo anduvo
godot --headless --path . -- --unittest                         # pruebas unitarias (fórmulas, guardado, textos)
godot --path . -- --shot=captura.png --level=2 --run=6          # captura del robot jugando el nivel 2 tras 6 s
godot --path . -- --autoplay --level=3 --touch                  # el robot juega a la vista, con los botones táctiles
```
La autoprueba incluye **controles negativos**: un robot quieto y uno que nunca salta *no* deben terminar el nivel; si lo terminan, la prueba falla.

## Exportar
Los ajustes están en `export_presets.cfg` (Linux, Windows, macOS, Web y dos de Android). Hacen falta las plantillas de exportación de Godot {GODOT_FEATURES}.
```
godot --headless --path . --export-release Linux build/linux/{cfg['slug']}.x86_64
godot --headless --path . --export-release Web   build/web/index.html
```
* **Steam**: exportá Windows/Linux/macOS y subí las carpetas con *steamcmd* (necesitás tu cuenta y tu App ID de Steamworks).
* **Google Play**: usá el preset *Android (AAB para Play Store)*; requiere el Android SDK, JDK 17, la plantilla de compilación de Android (Proyecto → Instalar plantilla de compilación de Android) y **tu propia** clave de firma. *No incluimos ni generamos claves.*
* **itch.io / web**: subí la carpeta `build/web` (zip) con «Este archivo se reproduce en el navegador».

## Qué hay adentro
```
data/        game.json (física y ajustes) · level_N.json (niveles) · art.json (arte) · strings.json (es/en)
art/         PNG pintados con la cápsula de estilo (sprites, suelo, fondos, ícono)
audio/       efectos y música en bucle (síntesis propia; ver licencias en DESIGN.md)
scripts/     game.gd, sfx.gd (autoloads) · main.gd · menu.gd · hud.gd · touch.gd · selftest.gd · p2d/ (jugador, nivel, robot, paralaje)
tests/       golden.json (posiciones calculadas por Kernel que verifican las pruebas unitarias)
kernel_game.json  manifiesto: versión del generador, especificación, huellas SHA-256
```

## Regenerar sin perder nada
Kernel puede volver a generar este proyecto con otra semilla, otro estilo o más niveles. El progreso del jugador vive fuera del proyecto (`user://save.json`, con `schema_version`)
y una versión nueva lo completa sin borrarlo. Si editaste scripts a mano, copiá tus cambios antes de regenerar: los archivos de la plantilla se reemplazan.
"""


def design_md(spec: GameSpec, cfg: dict, kit: dict, lvls: list[dict], sims: list[dict], research: dict | None) -> str:
    rows = []
    for l, s in zip(lvls, sims):
        st = l["stats"]
        rows.append(f"| {l['index']} | {l['name']} | {int(l['width'] // 64)} | {st['walkers']}/{st['flyers']}/{st['spikes']} | {st['platforms']} | {st['motes']} | {st['gems']} | {l['time_limit']} s | "
                    f"{'sí' if s['finished'] else 'NO'} ({s['motes']}/{s['motes_total']}) |")
    leg = ", ".join(f"{k}: contraste {v['contrast_oklab']}{' (con borde)' if v['rim'] else ''}" for k, v in kit["legibility"].items())
    mech = ""
    if research:
        mech = "\n## Investigación aplicada\nEste proyecto se diseñó con el resumen de juegos populares de Kernel (solo mecánicas, nada de arte ni nombres); ver `kernel_game.json`.\n"
    return f"""# Diseño — {spec.name}

## Bucle de juego
Avanzar a la derecha → saltar brechas y plataformas → pisar o esquivar enemigos → recoger motas (puntaje y estrellas) → llegar a la meta antes de que se acabe el tiempo.
Tres corazones; al caer o perder todos se reaparece en el último punto de control (cuesta un corazón). Estrellas: 1 por terminar, 2 con ≥75 % de motas, 3 con ≥95 %.

## Niveles (generados con la semilla {spec.seed})
| # | Zona | Casillas | Caminantes/Voladores/Púas | Plataformas | Motas | Gemas | Tiempo | Robot simulado |
|---|------|---------:|---------------------------|------------:|------:|------:|-------:|----------------|
{chr(10).join(rows)}

El generador calcula cada salto con la física real del juego (`phys` en `data/game.json`): las brechas y las cadenas de plataformas son siempre alcanzables, los arcos de motas siguen la trayectoria
verdadera del salto y los voladores flotan a 156 px del suelo (se puede pasar por debajo; saltar contra ellos duele). Los enemigos se mueven por tiempo (`x = x0 + pingpong(fase + vel·t)`), así
el simulador de Kernel y Godot coinciden.

## Física (px, s)
`gravedad {levels.PHYS['gravity']:g}` · `carrera {levels.PHYS['run_speed']:g}` · `salto {levels.PHYS['jump_v']:g}` (soltar corta a {levels.PHYS['jump_cut']:g}) · `coyote {levels.PHYS['coyote']:g}` · `búfer de salto {levels.PHYS['buffer']:g}` · colisionador {levels.PHYS['w']:g}×{levels.PHYS['h']:g}.

## Arte
Pintado por el motor de pinceles de Kernel con la cápsula **{kit['style']}** ({kit['mode']}); no hay imágenes de IA generativa ni arte ajeno. Legibilidad (contraste del personaje con el entorno, OKLab): {leg}.
Si el contraste es bajo se agrega un borde de «pegatina» al personaje: la legibilidad manda sobre el estilo.

## Sonido
Efectos y música sintetizados por Kernel (NumPy, determinista, sin muestras de terceros). Licencia: la del proyecto que los use; no hay material con derechos de autor ajeno.

## Qué prueba la autoprueba (y qué no)
Prueba que **los niveles se pueden terminar con la física real de Godot** (un robot aprieta las mismas teclas que una persona), que los controles negativos fallan como deben, que el menú/HUD/pausa/resultado se
construyen y que los botones táctiles activan sus acciones. **No prueba que sea divertido**, ni el equilibrio con personas reales, ni el rendimiento en teléfonos.
{mech}"""


# ============================================================================================ verificación con Godot
def _xvfb_tmpdirs(pgid: int) -> set:
    """Carpetas temporales de `xvfb-run` (`/tmp/xvfb-run.XXXX`, con la credencial de pantalla) de los servidores Xvfb del grupo de procesos `pgid`. Solo Linux (usa /proc);
    vacío donde no hay /proc. Misma lógica que engine/core/kengine/env.py: Kernel no importa nada del motor."""
    found = set()
    try:
        names = [e.name for e in os.scandir("/proc") if e.name.isdigit()]
    except OSError:
        return found
    for n in names:
        try:
            if int(Path("/proc", n, "stat").read_text(errors="replace").rsplit(")", 1)[1].split()[2]) != pgid:     # tras «pid (nombre)»: estado, ppid, grupo
                continue
            argv = [a.decode(errors="replace") for a in Path("/proc", n, "cmdline").read_bytes().split(b"\0") if a]
        except (OSError, ValueError, IndexError):
            continue
        if argv and Path(argv[0]).name == "Xvfb" and "-auth" in argv[:-1]:
            d = Path(argv[argv.index("-auth") + 1]).parent
            if d.name.startswith("xvfb-run."):
                found.add(d)
    return found


def _stop_group(p: subprocess.Popen, grace: float = 3.0) -> None:
    """Detiene a `p` y a todo su grupo de procesos (se lanzó con start_new_session): SIGTERM, `grace` s de gracia y SIGKILL; borra la carpeta temporal de los Xvfb que
    haya matado. En Windows, mata solo a `p`."""
    if os.name != "posix":
        p.kill()
        return
    tmpdirs = _xvfb_tmpdirs(p.pid)
    try:
        os.killpg(p.pid, signal.SIGTERM)
    except ProcessLookupError:                    # ya no queda nadie
        pass
    else:
        # La gracia espera a TODO el grupo, no solo al líder: con SIGTERM `xvfb-run` muere al instante pero Xvfb necesita unos milisegundos para borrar su socket y su
        # candado /tmp/.X<n>-lock; un SIGKILL inmediato los dejaba huérfanos.
        deadline = time.monotonic() + grace
        while time.monotonic() < deadline:
            p.poll()                              # recoge al líder: un zombi todavía cuenta como miembro del grupo
            try:
                os.killpg(p.pid, 0)
            except ProcessLookupError:
                break
            except PermissionError:
                pass
            time.sleep(0.05)
        try:
            os.killpg(p.pid, signal.SIGKILL)      # solo lo que no hizo caso en `grace` segundos
        except ProcessLookupError:
            pass
    try:
        p.wait(timeout=5)
    except subprocess.TimeoutExpired:
        pass
    for d in tmpdirs:
        shutil.rmtree(d, ignore_errors=True)


def _run(cmd, cwd, timeout, env=None):
    """Corre `cmd` con plazo. Vive en su propio grupo de procesos: al vencer el plazo se detiene el grupo entero, no solo el envoltorio (con `xvfb-run` delante,
    matar solo al envoltorio dejaba el servidor Xvfb huérfano para siempre)."""
    t0 = time.time()
    p = subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace", env=env, start_new_session=(os.name == "posix"))
    try:
        out, err = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        _stop_group(p)
        try:
            out, err = p.communicate(timeout=5)
        except subprocess.TimeoutExpired:         # un nieto escapó del grupo y retiene las tuberías: no se espera más
            out, err = "", ""
        return {"rc": None, "out": out or "", "err": "timeout", "seconds": round(time.time() - t0, 1), "timeout": True}
    except BaseException:                         # Ctrl+C u otra interrupción: no se deja nada corriendo
        _stop_group(p)
        raise
    return {"rc": p.returncode, "out": out, "err": err, "seconds": round(time.time() - t0, 1), "timeout": False}


def _engine_env() -> dict:
    """Variables para que Godot encuentre las plantillas de exportación del motor de Kernel (si existen)."""
    env = dict(os.environ)
    xdg = godot.ENGINE_PREFIX / "xdg"
    if (xdg / "data").is_dir():
        env.setdefault("XDG_DATA_HOME", str(xdg / "data"))
        env.setdefault("XDG_CONFIG_HOME", str(xdg / "config"))
        env.setdefault("XDG_CACHE_HOME", str(xdg / "cache"))
    return env


def verify(project_dir, *, progress=None, selftest: bool = True, exports: tuple[str, ...] = (), timeout: int = 1500, levels_arg: str | None = None, probe_colors: bool = True) -> dict:
    """Verifica el proyecto con Godot (si está): importa, pruebas unitarias, autoprueba del robot, calibración de color (3D) y, opcional, exportaciones.
    Cada paso dice si pasó, falló u se omitió y por qué."""
    P = progress or (lambda m: None)
    pd = Path(project_dir)
    exe = godot.find()
    rep: dict = {"godot": godot.version(exe) if exe else None, "steps": {}}
    if not exe:
        rep["steps"]["godot"] = {"status": "omitido", "why": "No hay Godot en esta máquina: el proyecto está escrito pero no se pudo ejecutar."}
        rep["ok"] = None
        return rep
    env = _engine_env()
    P("Importando recursos…")
    r = _run([exe, "--headless", "--path", str(pd), "--import"], pd, 600, env)
    errs = [l for l in (r["out"] + r["err"]).splitlines() if "ERROR" in l or "SCRIPT ERROR" in l or "Parse Error" in l]
    rep["steps"]["import"] = {"status": "pasó" if r["rc"] == 0 and not errs else "falló", "seconds": r["seconds"], "errors": errs[:12]}
    P("Pruebas unitarias…")
    r = _run([exe, "--headless", "--path", str(pd), "--", "--unittest"], pd, 300, env)
    m = re.search(r"KGAME_UNITTEST (\{.*\})", r["out"])
    ut = json.loads(m.group(1)) if m else None
    rep["steps"]["unittest"] = {"status": "pasó" if r["rc"] == 0 and ut and ut.get("ok") else "falló", "seconds": r["seconds"], "report": ut, "tail": (r["out"] + r["err"])[-600:] if not (ut and ut.get("ok")) else ""}
    if selftest:
        P("El robot juega los niveles con la física real…")
        cmd = [exe, "--headless", "--fixed-fps", "60", "--path", str(pd), "--", "--selftest", "--touch"] + ([f"--levels={levels_arg}"] if levels_arg else [])
        r = _run(cmd, pd, timeout, env)
        m = re.search(r"KGAME_SELFTEST (\{.*\})", r["out"])
        st = json.loads(m.group(1)) if m else None
        rep["steps"]["selftest"] = {"status": "pasó" if r["rc"] == 0 and st and st.get("ok") else "falló", "seconds": r["seconds"], "report": st,
                                    "tail": "" if st else (r["out"] + r["err"])[-800:]}
    if probe_colors and _project_mode(pd) == "explore3d":
        P("Calibrando color y luz contra la paleta…")
        rep["steps"]["probe"] = probe(pd, env=env)
    for plat in exports:
        P(f"Exportando {plat}…")
        rep["steps"][f"export_{plat}"] = export(pd, plat, env=env)
    rep["ok"] = all(s["status"] == "pasó" for s in rep["steps"].values() if s["status"] != "omitido")
    return rep


def _project_mode(pd: Path) -> str:
    try:
        return str(json.loads((pd / "data" / "game.json").read_text(encoding="utf-8")).get("mode", ""))
    except (OSError, ValueError):
        return ""


# Calibración de color y luz (solo 3D): razón entre el brillo (luma sRGB) que sale en pantalla y el de la paleta (hierba).
# El renderizador de compatibilidad de Godot suma el sol con sombras en otra pasada y ya en sRGB, y espera ALBEDO en sRGB: si los sombreadores
# vuelven a linealizar el color o cambian las energías de las luces, estas razones se salen de rango (ver docs en godot_game_3d/shaders).
PROBE_BOUNDS = {"terrain": {"lit": (0.85, 1.2), "shadow": (0.55, 0.9)}, "toon": {"lit": (1.0, 1.35), "shadow": (0.55, 0.9)}}
PROBE_MIN_SUN_GAIN = 1.15       # la zona soleada es al menos un 15 % más clara que la sombra
PROBE_FADE_SEEN = 0.15          # un cartel dibujado se distingue del fondo al menos así (0–1)
PROBE_FADE_GONE = 0.03          # uno descartado por el desvanecido se confunde con el fondo (a lo sumo esto)


def _luma(c) -> float:
    return 0.2126 * float(c[0]) + 0.7152 * float(c[1]) + 0.0722 * float(c[2])


def probe_checks(rep: dict) -> list[dict]:
    """Aplica los límites a lo medido por `--probe` (KGAME_PROBE). Cada comprobación: nombre, razón medida, rango y si cumple."""
    pal = _luma(rep["palette"])
    checks = []
    for kind, zones in PROBE_BOUNDS.items():
        got = rep.get(kind) or {}
        for zone, (lo, hi) in zones.items():
            ratio = _luma(got[zone]) / pal if (zone in got and pal > 0) else None
            checks.append({"name": f"{kind}/{zone}", "ratio": None if ratio is None else round(ratio, 3), "min": lo, "max": hi, "ok": ratio is not None and lo <= ratio <= hi})
        if "lit" in got and "shadow" in got and _luma(got["shadow"]) > 0:
            gain = _luma(got["lit"]) / _luma(got["shadow"])
            checks.append({"name": f"{kind}/sol_vs_sombra", "ratio": round(gain, 3), "min": PROBE_MIN_SUN_GAIN, "max": None, "ok": gain >= PROBE_MIN_SUN_GAIN})
    # Desvanecido del escenario cerca de la cámara: si falta lo medido, la comprobación falla (no se salta en silencio).
    fade = rep.get("fade") or {}
    near, far, plain, sprite = (fade.get(k) for k in ("near", "far", "plain", "sprite"))
    checks.append({"name": "escenario/cerca_desaparece", "ratio": near, "min": None, "max": PROBE_FADE_GONE, "ok": near is not None and near <= PROBE_FADE_GONE})
    checks.append({"name": "escenario/lejos_se_ve", "ratio": far, "min": PROBE_FADE_SEEN, "max": None, "ok": far is not None and far >= PROBE_FADE_SEEN})
    checks.append({"name": "escenario/control_sin_desvanecido_se_ve", "ratio": plain, "min": PROBE_FADE_SEEN, "max": None, "ok": plain is not None and plain >= PROBE_FADE_SEEN})
    checks.append({"name": "escenario/cartel_cerca_desaparece", "ratio": sprite, "min": None, "max": PROBE_FADE_GONE, "ok": sprite is not None and sprite <= PROBE_FADE_GONE})
    return checks


def _project_renderers(pd: Path) -> list[str]:
    """Métodos de render del proyecto que se miden: el de PC y, si es otro, el de celulares (web queda afuera: es solo Compatibilidad y se mide con el de PC si coincide)."""
    try:
        txt = (pd / "project.godot").read_text(encoding="utf-8")
    except OSError:
        return ["gl_compatibility"]
    out = []
    for key in ("renderer/rendering_method", "renderer/rendering_method.mobile"):
        m = re.search(rf'^{re.escape(key)}="(\w+)"', txt, re.M)
        if m and m.group(1) in ("forward_plus", "mobile", "gl_compatibility") and m.group(1) not in out:
            out.append(m.group(1))
    return out or ["gl_compatibility"]


def _probe_one(exe, pd: Path, method: str, env, timeout: int) -> dict:
    """Una calibración con el renderizador `method` (Compatibilidad dibuja con OpenGL; Forward+ y Mobile con Vulkan: sin GPU, lavapipe)."""
    xv = shutil.which("xvfb-run")
    driver = "opengl3" if method == "gl_compatibility" else "vulkan"
    with tempfile.TemporaryDirectory() as td:
        png = Path(td) / "probe.png"
        base = [exe, "--path", str(pd), "--rendering-method", method, "--rendering-driver", driver, "--resolution", "1280x720", "--fixed-fps", "60", "--", f"--probe={png}"]
        cmd = base if os.environ.get("DISPLAY") else [xv, "-a", "-s", "-screen 0 1280x720x24", *base]
        r = _run(cmd, pd, timeout, env or _engine_env())
        m = re.search(r"KGAME_PROBE (\{.*\})", r["out"])
        if not m:
            if driver == "vulkan" and not re.search(r"Vulkan \d", r["out"] + r["err"]):
                return {"status": "omitido", "renderer": method, "seconds": r["seconds"], "why": f"Sin Vulkan en esta máquina (ni lavapipe): no se pudo medir {method}", "tail": (r["out"] + r["err"])[-400:]}
            return {"status": "falló", "renderer": method, "seconds": r["seconds"], "why": "El proyecto no devolvió la calibración", "tail": (r["out"] + r["err"])[-600:]}
        rep = json.loads(m.group(1))
        checks = probe_checks(rep)
        ok = all(c["ok"] for c in checks)
        return {"status": "pasó" if ok else "falló", "renderer": method, "seconds": r["seconds"], "report": rep, "checks": checks,
                "tail": "" if ok else json.dumps([c for c in checks if not c["ok"]], ensure_ascii=False)}


def probe(project_dir, *, env=None, timeout: int = 240, renderers: list | None = None) -> dict:
    """Corre `--probe` del proyecto 3D con el motor real, con CADA renderizador que usa el proyecto (PC y celulares), y verifica que el color que sale en pantalla sea fiel a la paleta.
    Necesita pantalla: usa xvfb-run si no hay DISPLAY. Estado: falló si alguno falló; pasó si alguno pasó y ninguno falló; omitido si no se pudo medir ninguno."""
    pd = Path(project_dir)
    exe = godot.find()
    if not exe:
        return {"status": "omitido", "why": "No hay Godot"}
    if _project_mode(pd) != "explore3d":
        return {"status": "omitido", "why": "La calibración de color es solo del modo 3D"}
    if not os.environ.get("DISPLAY") and not shutil.which("xvfb-run"):
        return {"status": "omitido", "why": "No hay pantalla (DISPLAY) ni xvfb-run: la calibración necesita dibujar de verdad"}
    parts = [_probe_one(exe, pd, m, env, timeout) for m in (renderers or _project_renderers(pd))]
    st = "falló" if any(x["status"] == "falló" for x in parts) else ("pasó" if any(x["status"] == "pasó" for x in parts) else "omitido")
    first = next((x for x in parts if x["status"] != "omitido"), parts[0])
    return {"status": st, "seconds": round(sum(x["seconds"] for x in parts), 1), "renderers": {x["renderer"]: x for x in parts}, "report": first.get("report"), "checks": first.get("checks"),
            "tail": " | ".join(f"{x['renderer']}: {x['tail']}" for x in parts if x.get("tail")), "why": " | ".join(x["why"] for x in parts if x.get("why"))}


EXPORT_TARGETS = {"linux": ("Linux", "linux/{slug}.x86_64"), "windows": ("Windows", "windows/{slug}.exe"), "macos": ("macOS", "macos/{slug}.zip"), "web": ("Web", "web/index.html"),
                  "android-apk": ("Android (APK de prueba)", "android/{slug}.apk"), "android-aab": ("Android (AAB para Play Store)", "android/{slug}.aab")}


def export(project_dir, platform: str, *, env=None, timeout: int = 900) -> dict:
    """Exporta con Godot (`--export-release`). Devuelve estado, archivos y tamaño. Sin plantillas/SDK el estado es «falló» con la causa tal cual la dijo Godot."""
    pd = Path(project_dir)
    exe = godot.find()
    if not exe:
        return {"status": "omitido", "why": "No hay Godot"}
    if platform not in EXPORT_TARGETS:
        return {"status": "falló", "why": f"destino desconocido {platform!r}"}
    preset, rel = EXPORT_TARGETS[platform]
    slug = json.loads((pd / "data" / "game.json").read_text(encoding="utf-8")).get("slug", "juego")
    out = pd / "build" / rel.format(slug=slug)
    out.parent.mkdir(parents=True, exist_ok=True)
    r = _run([exe, "--headless", "--path", str(pd), "--export-release", preset, str(out)], pd, timeout, env or _engine_env())
    files = sorted(p for p in out.parent.iterdir() if p.is_file()) if out.parent.exists() else []
    ok = r["rc"] == 0 and out.exists() and out.stat().st_size > 0
    return {"status": "pasó" if ok else "falló", "seconds": r["seconds"], "output": out.relative_to(pd).as_posix(), "bytes": sum(p.stat().st_size for p in files),
            "files": [p.name for p in files][:8], "tail": "" if ok else (r["out"] + r["err"])[-700:]}


def selftest_build(project_dir, platform: str = "linux", *, levels: str = "1", timeout: int = 600, env=None) -> dict:
    """Corre el ejecutable YA EXPORTADO (no el editor) con el robot: prueba que el paquete lleva todo lo que el juego necesita (datos, arte, sonido, sombreadores)
    y que arranca sin el proyecto abierto. Solo se puede hacer con el formato que esta máquina sabe ejecutar (Linux); los demás no se prueban y se dice."""
    pd = Path(project_dir)
    if platform != "linux":
        return {"status": "omitido", "why": f"Esta máquina no puede ejecutar el formato {platform}: se exportó, pero no se probó."}
    slug = json.loads((pd / "data" / "game.json").read_text(encoding="utf-8")).get("slug", "juego")
    exe = pd / "build" / EXPORT_TARGETS["linux"][1].format(slug=slug)
    if not exe.is_file():
        return {"status": "falló", "why": f"No está el ejecutable exportado ({exe.relative_to(pd).as_posix()})."}
    r = _run([str(exe), "--headless", "--fixed-fps", "60", "--", "--selftest", "--touch", f"--levels={levels}"], exe.parent, timeout, env or _engine_env())
    m = re.search(r"KGAME_SELFTEST (\{.*\})", r["out"])
    st = json.loads(m.group(1)) if m else None
    ok = bool(r["rc"] == 0 and st and st.get("ok"))
    return {"status": "pasó" if ok else "falló", "seconds": r["seconds"], "levels": levels, "summary": (st or {}).get("summary"), "tail": "" if st else (r["out"] + r["err"])[-600:]}
