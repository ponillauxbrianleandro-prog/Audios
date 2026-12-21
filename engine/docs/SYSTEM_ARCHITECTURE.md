# SYSTEM_ARCHITECTURE — Motor de producción creativa (engine/)

## Idea central
`engine/` es una **caja de herramientas verificable** que Claude (y más adelante Kernel) maneja por un único CLI: `engine/bin/engine`.
No hay motores duplicados: cada capacidad (render, QA de audio, rendimiento, Roblox…) vive en **un** módulo de `engine/core/kengine/` y se prueba con
comprobaciones propias que dejan evidencia en `engine/QA/evidence/`.

```
 Claude / Kernel ──► engine/bin/engine (CLI) ──► kengine.* (Python) ──► procesos externos
                                                  ├─ godot.py     Godot 4.8 (xvfb + Mesa llvmpipe / lavapipe), Movie Maker, GdUnit4, export
                                                  ├─ blender.py   Blender 4.5 LTS headless (+ Ucupaint bajo xvfb), validación GLB con Trimesh
                                                  ├─ matmaker.py  Material Maker CLI (Vulkan por software, parche local 0001)
                                                  ├─ audioqa/sfx/music/voice/asr.py   AUDIO_QA, SFX y música procedurales, voz (edge-tts / ElevenLabs), ASR
                                                  ├─ visual.py    vistas múltiples, IoU/SSIM/bordes/ΔE      perf.py   rendimiento por perfil
                                                  └─ roblox.py    Rojo + Lune + StyLua + selene
```

## Prefijo de instalación (fuera del repo, reconstruible)
`/opt/kernel-engine` (variable `KERNEL_ENGINE_HOME`): `godot/`, `blender/`, `venv/` (Python 3.13 + paquetes fijados), `cargo/bin` (rojo, lune, stylua, selene),
`mcp/godot-mcp`, `material-maker/`, `blender-user/` (Ucupaint), `xdg/` (plantillas de exportación, ajustes de Godot, keystore de depuración), `android-sdk/` (capa mínima),
`models/` (reconocimiento de voz), `cache/`, `logs/`. **Nada pesado va a git**: solo código, recetas, manifiestos y evidencia pequeña.

## Persistencia entre chats (decisión híbrida)
1. `engine/bootstrap.sh` + `engine/versions.lock.json` (URLs y SHA-256) reconstruyen todo desde cero, de forma idempotente.
2. `engine ensure` compara el hash del lock con `installed.json`: si coincide no hace nada; si no, instala (en segundo plano con `--background`).
3. Un hook SessionStart y un entorno personal con script de instalación (aprobación del usuario) hacen que los chats nuevos arranquen con todo listo.
4. `CLAUDE.md` en la raíz resume el uso en pocas líneas para gastar pocos tokens.

## Modelo de verdad (estados)
`selected → installed → integrated → tested → verified`, más `deferred`, `blocked`, `rejected`. Solo `engine verify` promueve a `verified`, y únicamente con la batería completa
sin fallos ni omisiones. Una comprobación que devuelve «omitida» (p. ej. falta una clave) deja la herramienta en `tested`. Los controles negativos (entradas rotas a propósito)
deben ser detectados: una prueba que no puede fallar no prueba nada.

## Límites que el diseño asume
Sin GPU (render por software); sin Roblox Studio (Linux); exportaciones Windows/Android/macOS no ejecutadas aquí; claves de terceros ausentes; ver `KNOWN_ISSUES.md`.
