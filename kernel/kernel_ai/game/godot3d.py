"""Exportador Godot del arquetipo «explore3d»: una isla 3D para explorar, con dos presentaciones.

  3d      todo en 3D: terreno con colores de la paleta del estilo, héroe y objetos de mallas simples con sombreado de dibujo animado.
  hybrid  mundo 3D con el arte PINTADO por Kernel: el terreno lleva texturas pintadas con la cápsula; árboles, rocas, matas, enemigos y héroe son carteles pintados.

Los mundos los genera `world3d` (mapa de alturas, colecciones, enemigos por tiempo, ruta del robot) y la plantilla GDScript los arma. La plantilla común (`templates/godot_game`) pone
el menú, la interfaz, el guardado y el sonido; `templates/godot_game_3d` agrega los scripts y shaders 3D encima. El robot de autoprueba juega con la física REAL de Godot (Jolt).
"""
from __future__ import annotations

import json
import shutil
import time
from pathlib import Path

import numpy as np

from ..artistic.capsule import StyleCapsule
from ..core import synth
from . import art, collector, world3d
from .godot_project import (GENERATOR_VERSION, GODOT_FEATURES, IGNORE, TEMPLATE, _lum, _sha, _write_json, build_strings, export_presets, package_name, project_godot, slugify)
from .spec import GameSpec

TEMPLATE_3D = Path(__file__).parent / "templates" / "godot_game_3d"
CONTROLS = ("idle", "straight", "chase", "no_jump", "gate", "stomp")


def golden(lvls: list[dict]) -> dict:
    """Valores calculados por Python que las pruebas unitarias de Godot tienen que reproducir: posición de las babosas y altura del suelo (incluye los bordes del mapa)."""
    enemies = []
    for lvl in lvls[:2]:
        for e in lvl["enemies"][:4]:
            for t in (0.0, 1.7, 5.3, 12.9, 31.4):
                x, z = world3d.enemy_pos(e, t)
                enemies.append({"e": e, "t": t, "x": round(x, 4), "z": round(z, 4)})
    r = np.random.default_rng(5)
    heights = []
    for lvl in lvls:
        h = world3d.heights_of(lvl)
        half = world3d.half_extent(lvl["res"])
        pts = [(float(a), float(b)) for a, b in r.uniform(-half, half, (60, 2))] + [(half, half), (-half, -half), (half, -half), (-half, half), (0.0, 0.0), (half + 3.0, 0.0)]
        for x, z in pts:
            heights.append({"level": lvl["index"], "x": round(x, 3), "z": round(z, 3), "y": round(world3d.height_at(h, x, z), 4)})
    return {"enemy_pos3": enemies, "height_at": heights}


def level_row(lvl: dict) -> dict:
    st = lvl["stats"]
    return {"level": lvl["index"], "name": lvl["name"], "motes": st["motes"], "gems": st["gems"], "hearts": st["hearts"], "slimes": st["slimes"], "trees": st["trees"],
            "rocks": st["rocks"], "route_m": st["route_m"], "extent_m": st["extent"], "time_limit": lvl["time_limit"], "geometry_errors": world3d.check(lvl)}


def export_project(spec: GameSpec, cap: StyleCapsule | None, out_dir, *, dimension: str = "3d", quick: bool = False, progress=None, research: dict | None = None,
                   art_from=None) -> dict:
    """Escribe el proyecto de Godot 3D en `out_dir` (se crea; no se borra nada). Devuelve el informe de lo generado."""
    if dimension not in ("3d", "hybrid"):
        raise ValueError(f"dimension: {dimension!r} no sirve para explore3d (opciones: 3d, hybrid)")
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
    shutil.copytree(TEMPLATE, out, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".godot", "*.uid", "p2d"))
    shutil.copytree(TEMPLATE_3D, out, ignore=IGNORE, dirs_exist_ok=True)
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
        kit = art.build_kit(cap, out, seed=spec.seed, dimension=dimension, palette=spec.palette_entries() or None, quick=quick, progress=lambda f, m: P(0.05 + 0.6 * f, m))
    if dimension == "hybrid" and not {"meadow", "rock", "sand"} <= set(kit.get("tiles", {})):
        raise ValueError("el arte indicado (art_from) no trae las texturas del terreno del modo híbrido")
    # ---- sonido
    P(0.68, "Componiendo el sonido…")
    mood = "dark" if kit["palette"].get("sky") and _lum(kit["palette"]["sky"]) < 0.35 else "bright"
    snd = synth.write_all(out / "audio", seed=spec.seed, mood=mood)
    # ---- mundos
    P(0.78, "Generando las islas…")
    tuning = (spec.tuning or {}).get("explore3d") or None
    lvls = [world3d.build_level(spec.seed, i, lang, zone_names, tuning) for i in range(len(world3d.DIFFICULTY3D))]
    for i, lv in enumerate(lvls, 1):
        _write_json(out / "data" / f"level_{i}.json", lv)
    rows = [level_row(lv) for lv in lvls]
    bad = [r for r in rows if r["geometry_errors"]]
    if bad:
        raise RuntimeError(f"los mundos generados no pasan la comprobación geométrica: {bad[0]['geometry_errors'][:2]}")
    # ---- datos del juego
    cfg = {"schema": 1, "generator": GENERATOR_VERSION, "mode": "explore3d", "dimension": dimension, "title": spec.name, "lang": lang, "levels": len(lvls), "zones": zone_names,
           "hearts": 3, "phys": world3d.PHYS, "seed": spec.seed, "style": cap.name, "slug": slug, "controls": list(CONTROLS)}
    _write_json(out / "data" / "game.json", cfg, indent=1)
    _write_json(out / "data" / "strings.json", build_strings(spec, theme), indent=1)
    _write_json(out / "tests" / "golden.json", golden(lvls))
    bg = kit["palette"].get("sky", "#87a8c8")
    desc = f"{spec.name}: exploración {'3D' if dimension == '3d' else '3D con arte pintado'} generada por Kernel (estilo {cap.name})."
    (out / "project.godot").write_text(project_godot(spec.name, desc, kit, "explore3d", bg, renderer=spec.renderer), encoding="utf-8")
    (out / "export_presets.cfg").write_text(export_presets(spec.name, slug, pkg), encoding="utf-8")
    (out / ".gitignore").write_text(".godot/\nbuild/\n*.import\n.DS_Store\n", encoding="utf-8")
    shutil.copyfile(out / "art" / "icon.png", out / "icon.png")
    (out / "README.md").write_text(readme(spec, cfg, kit, rows), encoding="utf-8")
    (out / "DESIGN.md").write_text(design_md(spec, cfg, kit, rows, research), encoding="utf-8")
    # ---- manifiesto con huellas
    files = sorted(p for p in out.rglob("*") if p.is_file())
    manifest = {"generator": GENERATOR_VERSION, "godot": GODOT_FEATURES, "mode": "explore3d", "dimension": dimension, "spec": spec.to_dict(), "style": cap.name, "capsule_mode": cap.mode,
                "seconds": round(time.time() - t0, 1), "art_seconds": kit["seconds"], "legibility": kit["legibility"], "levels": rows,
                "files": {p.relative_to(out).as_posix(): {"bytes": p.stat().st_size, "sha256": _sha(p)} for p in files if p.name != "kernel_game.json"}}
    _write_json(out / "kernel_game.json", manifest, indent=1)
    P(1.0, "Listo")
    return {"dir": str(out), "files": len(files) + 1, "bytes": sum(p.stat().st_size for p in files), "title": spec.name, "mode": "explore3d", "dimension": dimension, "levels": len(lvls),
            "slug": slug, "package": pkg, "style": cap.name, "art_mode": kit["mode"], "sim": rows, "seconds": round(time.time() - t0, 1), "sound": snd}


# ============================================================================================ documentos
def readme(spec: GameSpec, cfg: dict, kit: dict, rows: list[dict]) -> str:
    n_lv = len(rows)
    motes = sum(r["motes"] for r in rows)
    kind = "3D con sombreado de dibujo animado" if cfg["dimension"] == "3d" else "3D con el arte pintado por Kernel (terreno con texturas pintadas, carteles para árboles, rocas, enemigos y héroe)"
    return f"""# {spec.name}

Juego de exploración {kind}, generado por **Kernel** — arte, islas y sonido salen del programa; el código es GDScript de Godot {GODOT_FEATURES} y se puede editar a mano.
Estilo visual: **{kit['style']}** (modo {kit['mode']}). {n_lv} islas ({motes} orbes en total), 3 corazones, puntos de control, babosas que patrullan, cristales altos (hay que saltar) y una baliza que se enciende al juntar el 60 % de los orbes.

## Jugar
```
godot --path .                                  # abre y juega (Godot {GODOT_FEATURES}); F5 si abrís el editor
```
Controles: **W A S D** o **flechas** mueven (respecto a la cámara) · **Espacio** salta (mantenelo para saltar más alto) · **Q / E** (o el palo derecho, o arrastrar con el botón derecho) giran la cámara · **Esc** pausa ·
mando: palo izquierdo + A · pantalla táctil: cruz y botón de salto en pantalla, arrastrar con un dedo para girar la cámara (se muestran solos en Android, iOS y web táctil).
Pisar a una babosa desde arriba la derrota; tocarla de costado quita un corazón. Caer al agua cuesta un corazón y reaparece en el último punto de control.
Se guarda solo (`user://save.json`): islas desbloqueadas, mejor puntaje y estrellas.

## Probar sin mirar (el robot juega con la física real)
```
godot --headless --fixed-fps 60 --path . -- --selftest          # un robot juega las {n_lv} islas; imprime KGAME_SELFTEST {{json}}; sale con 0 si todo anduvo
godot --headless --path . -- --unittest                         # pruebas unitarias (fórmulas, guardado, textos)
godot --path . -- --shot=captura.png --level=2 --run=20         # captura del robot jugando la isla 2 tras 20 s (con pantalla o xvfb)
godot --path . -- --shot=mapa.png --level=2 --run=0.5 --aerial=130   # vista aérea
```
La autoprueba incluye **controles negativos**: un robot quieto, uno que va derecho a la baliza ignorando la ruta y uno que nunca salta *no* deben ganar ni tomar cristales; uno que persigue a una babosa *debe* recibir daño;
y dos comprobaciones guionadas (la baliza no abre sin los orbes necesarios; caer sobre una babosa la derrota sin daño).

## Exportar
Los ajustes están en `export_presets.cfg` (Linux, Windows, macOS, Web y dos de Android). Hacen falta las plantillas de exportación de Godot {GODOT_FEATURES}.
```
godot --headless --path . --export-release Linux build/linux/{cfg['slug']}.x86_64
godot --headless --path . --export-release Web   build/web/index.html
```
* **Steam**: exportá Windows/Linux/macOS y subí las carpetas con *steamcmd* (necesitás tu cuenta y tu App ID de Steamworks).
* **Google Play**: usá el preset *Android (AAB para Play Store)*; requiere el Android SDK, JDK 17, la plantilla de compilación de Android y **tu propia** clave de firma. *No incluimos ni generamos claves.*
* **itch.io / web**: subí la carpeta `build/web` (zip) con «Este archivo se reproduce en el navegador». El 3D usa el renderizador de compatibilidad (OpenGL / WebGL 2): corre en equipos modestos y teléfonos.

## Qué hay adentro
```
data/        game.json (física y ajustes) · level_N.json (mapa de alturas, colecciones, enemigos, ruta del robot) · art.json (arte) · strings.json (es/en)
art/         PNG pintados con la cápsula de estilo (íconos, y en el modo híbrido sprites y texturas del terreno)
audio/       efectos y música en bucle (síntesis propia)
shaders/     toon (bandas de luz), outline (contorno), terrain, water, beam
scripts/     game.gd, sfx.gd (autoloads) · main.gd · menu.gd · hud.gd · touch.gd · selftest.gd · p3d/ (nivel, jugador, cámara, robot, terreno, mundo, props)
tests/       golden.json (posiciones y alturas calculadas por Kernel que verifican las pruebas unitarias)
kernel_game.json  manifiesto: versión del generador, especificación, huellas SHA-256
```

## Regenerar sin perder nada
Kernel puede volver a generar este proyecto con otra semilla, otro estilo o más islas. El progreso del jugador vive fuera del proyecto (`user://save.json`, con `schema_version`)
y una versión nueva lo completa sin borrarlo. Si editaste scripts a mano, copiá tus cambios antes de regenerar: los archivos de la plantilla se reemplazan.
"""


def design_md(spec: GameSpec, cfg: dict, kit: dict, rows: list[dict], research: dict | None) -> str:
    P = world3d.PHYS
    table = "\n".join(f"| {r['level']} | {r['name']} | {r['extent_m']:.0f} m | {r['slimes']} | {r['trees']}/{r['rocks']} | {r['motes']} | {r['gems']} | {r['hearts']} | {r['route_m']:.0f} m | {r['time_limit']} s |" for r in rows)
    leg = ", ".join(f"{k}: contraste {v['contrast_oklab']}{' (con borde)' if v['rim'] else ''}" for k, v in kit["legibility"].items())
    mech = ""
    if research:
        mech = "\n## Investigación aplicada\nEste proyecto se diseñó con el resumen de juegos populares de Kernel (solo mecánicas, nada de arte ni nombres); ver `kernel_game.json`.\n"
    return f"""# Diseño — {spec.name}

## Bucle de juego
Explorar la isla → juntar orbes de luz (a lo largo de un camino y en anillos escondidos) → saltar a los cristales altos → pisar o esquivar babosas → encender la baliza (≥ {int(world3d.GOAL_NEED * 100)} % de los orbes) y tocarla.
Tres corazones; al caer al agua o perder todos se reaparece en el último punto de control (cuesta un corazón). Estrellas: 1 por terminar, 2 con ≥75 % de orbes, 3 con ≥95 %.

## Islas (generadas con la semilla {spec.seed})
| # | Zona | Tamaño | Babosas | Árboles/Rocas | Orbes | Cristales | Corazones | Ruta del robot | Tiempo |
|---|------|-------:|--------:|--------------:|------:|----------:|----------:|---------------:|-------:|
{table}

Cada isla sale de un mapa de alturas (ruido de valor + colinas + crestas + meseta de salida) y se comprueba **geométricamente** antes de guardarse: todas las colecciones están en tierra firme y fuera de los
obstáculos; la ruta del robot pasa a menos de 0,8 radios de cada orbe, cristal y corazón sin pisar agua ni chocar con árboles o rocas; los cristales cuelgan sobre suelo llano (alguien parado cerca no puede tomarlos sin
saltar); las babosas patrullan sobre tierra; el tiempo alcanza para la ruta (×1,5 como mínimo). El suelo se muestrea con los MISMOS dos triángulos por celda que dibuja y colisiona Godot, y las babosas
se mueven por tiempo (`x = cx + r·cos(fase + w·t)`), así Kernel y Godot coinciden (las pruebas unitarias lo comparan con valores calculados por Python).

## Física (m, s)
`gravedad {P['gravity']:g}` · `velocidad {P['speed']:g}` · `salto {P['jump_v']:g}` (altura ≈ {P['jump_v'] ** 2 / (2 * P['gravity']):.1f} m; soltar corta a {P['jump_cut']:g}) · `coyote {P['coyote']:g}` · `búfer de salto {P['buffer']:g}` · cápsula {P['r']:g}×{P['h']:g} · pendiente máxima {P['floor_angle']:g}°.
Los cristales flotan a {world3d.GEM_LIFT:g} m del suelo (el punto de contacto del cuerpo está a {world3d.CORE_Y:g} m de los pies: hay que saltar), los orbes a {world3d.MOTE_LIFT:g} m.

## Arte
{"Modo 3D: mallas simples (esferas, cilindros, conos, cápsulas) con sombreado de dibujo animado de bandas y contorno, coloreadas con la paleta de la cápsula" if cfg["dimension"] == "3d" else "Modo híbrido: terreno con texturas pintadas por el motor de pinceles de Kernel, y carteles pintados (héroe, enemigos, árboles, rocas, matas, objetos) que giran hacia la cámara"} **{kit['style']}** ({kit['mode']}).
No hay imágenes de IA generativa ni arte ajeno. Legibilidad (contraste del personaje con el entorno, OKLab): {leg}.

## Sonido
Efectos y música sintetizados por Kernel (NumPy, determinista, sin muestras de terceros).

## Qué prueba la autoprueba (y qué no)
Prueba que **las islas se pueden terminar con la física real de Godot (Jolt)** siguiendo la ruta con las mismas teclas que una persona, que los controles negativos fallan como deben, que las reglas de la baliza y del pisotón
se cumplen, y que el menú, la interfaz y los botones táctiles funcionan. **No prueba que sea divertido**, ni el equilibrio con personas reales, ni el rendimiento en teléfonos, ni cómo se ve en una GPU real
(las capturas se hicieron con render por software).
{mech}"""
