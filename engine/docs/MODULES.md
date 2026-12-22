# MODULES — módulos del motor y subcomandos del CLI

| Módulo (`engine/core/kengine/`) | Qué hace | Subcomando |
|---|---|---|
| `env.py` | rutas, ejecución de procesos, xvfb, limpieza de ruido de logs | `status`, `ensure` |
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
| `roblox.py` | Rojo build, Lune (leer lugar, pruebas), StyLua, selene | `roblox new|verify` |
| `manifest.py`, `manifests.py` | estados de herramientas y manifiestos derivados | `manifests` |
| `verify.py`, `registry.py`, `checks_*.py` | comprobaciones con evidencia y controles negativos; `QA_REPORT.md` | `verify [--quick] [--only herramienta]` |

Plantillas de proyecto (`engine/project-templates/`): `smoke` (cubo + exportaciones + pruebas), `viewer` (visor GLB), `audio` (buses y ducking), `roblox` (Rojo + Lune), `partview` (dibuja un volcado de piezas de Roblox `kernel-world-dump/1` desde cámaras dadas: lo usa `kernel/tools/game_preview.py`; es una aproximación, no Roblox), `_shared/perf_monitor.gd`.
Biblioteca Blender (`engine/blender/lib/`): `kb.py` (primitivas, UV, rig, render, GLB), `kchar.py` (humanoide modular), `kucu.py` (Ucupaint).
