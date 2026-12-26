# MODULES — módulos del motor y subcomandos del CLI

| Módulo (`engine/core/kengine/`) | Qué hace | Subcomando |
|---|---|---|
| `env.py` | rutas, ejecución de procesos en grupo propio (`run`, `stop_group`), xvfb (`with_xvfb`, `xvfb_servers`), limpieza de ruido de logs | `status`, `ensure` |
| `godot.py` | versión, importar, comprobar script, captura (`shot`), toma con Movie Maker + ffmpeg (`movie`), GdUnit4 (`test`), exportar | `godot ...` |
| `blender.py` | ejecutar scripts headless, informe de GLB (estanqueidad con análisis propio de aristas, UV, huesos, animaciones) | `blender ...` |
| `matmaker.py` | Material Maker por CLI → albedo/normal/ORM | (vía verify) |
| `visual.py` | vistas múltiples (belleza/arcilla/silueta/normales, ortogonal), máscara, IoU, SSIM, bordes, ΔE, hoja de diferencias | `inspect multiview|compare` |
| `perf.py` | ms/cuadro, draw calls, primitivas, memoria por perfil LOW/MEDIUM/HIGH/CINEMATIC, presupuestos, informe Markdown | `perf PROYECTO` |
| `audioqa.py` | pico, true-peak, LUFS, LRA, silencios, espectro, fase, bucle; perfiles voice/music/ambient/sfx/ui; espectrograma PNG | `audio-qa ARCHIVO` |
| `sfx.py` | 13 SFX/ambientes procedurales deterministas | `sfx list|render` |
| `music.py` | música procedural (5 estilos), bucle sin costura, análisis de escala y tempo | `music styles|render` |
| `voice.py`, `asr.py` | perfiles de voz persistentes, edge-tts (verificado) y ElevenLabs (cliente), posproceso a LUFS, ida y vuelta con reconocimiento (WER) | `voice profiles|synth` |
| `dsp.py` | limitador de pico con anticipación (compartido) | — |
| `roblox.py` | Rojo build, Lune (leer lugar, pruebas), StyLua, selene (los busca en `cargo/bin`; los pide a `install.ensure_step`: primero `roblox`, y solo si ese falla, `cargo`) | `roblox new|verify` |
| `checks_vendor.py` + `engine/vendor/roblox-tools/` | los binarios de Rojo, Lune, StyLua y selene **ya compilados** (un `.tar.xz` de 12,4 MiB, MPL-2.0, reproducible con `pack.py`). La comprobación `roblox-vendor` extrae el archivo de verdad, verifica SHA-256 y versiones, revisa la procedencia, los avisos y la evidencia de licencia, y trae 5 controles negativos (archivo adulterado, programas que mienten la versión, otra plataforma, archivo ausente, control del control) y 5 mutantes del paso `roblox` | `verify --only roblox-vendor` |
| `install.py`, `checks_install.py` | estado de la instalación en dos fases (`core_ready`, `pending`, `up_to_date`), «instalar al usarlo» (`ensure_step`) para lo diferido (whisper y, como respaldo, cargo) y sus comprobaciones: planificador de `bootstrap.sh` con pasos de mentira + 10 mutantes | `status`, `ensure [--wait|--background]`, `verify --only engine-bootstrap` |
| `checks_cinematic.py` | comprobaciones de la cinemática «tiempo detenido» (compilación, línea de tiempo, toma fija, desfase del clip, pista sonora, vídeo entregado) | `verify --only timestop-cinematic` |
| `manifest.py`, `manifests.py` | estados de herramientas y manifiestos derivados | `manifests` |
| `verify.py`, `registry.py`, `checks_*.py` | comprobaciones con evidencia y controles negativos; `QA_REPORT.md` | `verify [--quick] [--only herramienta]` |

Plantillas de proyecto (`engine/project-templates/`): `smoke` (cubo + exportaciones + pruebas), `viewer` (visor GLB), `audio` (buses y ducking), `roblox` (Rojo + Lune), `timestop` (cinemática estilizada de la prueba T1: GLB de Blender → sombreado de dibujo animado, escena con línea de tiempo, clip por Movie Maker y pista sonora procedural; ver su README), `partview` (dibuja un volcado de piezas de Roblox `kernel-world-dump/1` desde cámaras dadas: lo usa `kernel/tools/game_preview.py`; es una aproximación, no Roblox), `_shared/perf_monitor.gd`.
Biblioteca Blender (`engine/blender/lib/`): `kb.py` (primitivas, UV, rig, render, GLB), `kchar.py` (humanoide modular), `kucu.py` (Ucupaint), `kfig.py` (figuras de «sopa» de piezas con materiales por rol), `kcast.py` (reparto de personajes: espadachina, robots, dron), `kprop.py` (mobiliario urbano y fachadas). Guiones de la prueba T1: `engine/blender/scripts/t1_hero.py`, `t1_robots.py`, `t1_world.py`.
