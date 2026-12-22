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

## Persistencia entre chats (decisión híbrida, en dos fases)
1. `engine/bootstrap.sh` + `engine/versions.lock.json` (URLs y SHA-256) reconstruyen todo desde cero, de forma idempotente y verificando cada descarga.
2. **Dos perfiles** (por qué, abajo). Sin opciones instala el **núcleo** en paralelo: Godot 4.8 y sus plantillas de exportación, Blender + Ucupaint, el venv de Python, PyTorch,
   godot-mcp, la capa Android, Material Maker y, si la red de esa fase llega al CDN, el modelo de voz. `--all` suma lo **diferido**: compilar rojo/lune/stylua/selene (cargo) y
   los pasos *blandos* que el núcleo dejó pendientes (el modelo de voz). Los pasos independientes corren a la vez (`--jobs N`, por defecto 4) y cada uno espera a los que necesita.
3. `installed.json` registra el núcleo (`lock_hash`) y `pending` (lo diferido que falta). `engine status` muestra `core_ready`, `pending`, `install_running` y `up_to_date`
   (= núcleo con el lock actual **y** nada pendiente). La lógica de estado vive en `kengine/install.py`.
4. Quien necesita un paso diferido lo espera o lo hace solo (`install.ensure_step`): `roblox.py` pide `cargo` y `asr.py` pide `whisper`; `engine verify` completa la instalación antes de medir
   (`--no-ensure` lo evita). Con una instalación en curso se espera (sondeo del cerrojo), no se pisa.
5. Un **entorno personal de Claude Code** (`audios-motor-kernel`: red limitada a una lista de hosts, script de instalación = `bootstrap.sh` sin opciones) y un **hook SessionStart**
   (`engine ensure --background` = `bootstrap.sh --all`) hacen que los chats nuevos arranquen con el núcleo ya puesto y completen lo diferido sin bloquear.
6. `CLAUDE.md` en la raíz resume el uso en pocas líneas para gastar pocos tokens.

**Por qué dos fases (hallazgo, no suposición).** La documentación de Claude Code (Cloud environments → Environment caching) dice que el script de instalación de un entorno solo se guarda en caché
si termina en ≈ 5 min; si tarda más, **cada chat nuevo lo repite entero antes de abrirse**. La primera versión instalaba todo en el script y tardaba ≈ 16 min (compilar rojo+lune+stylua+selene = ≈ 9 min):
se observó en tres chats de prueba seguidos, todos con «Running setup script» completo. El caché es una foto del disco (no guarda procesos), se rehace al cambiar el script o la lista de hosts y vence
a los ≈ 2 días. Por eso el script (sin opciones) hace solo el núcleo y el resto lo completa el hook en segundo plano, que no entra en el caché pero tampoco bloquea el inicio.

## Modelo de verdad (estados)
`selected → installed → integrated → tested → verified`, más `deferred`, `blocked`, `rejected`. Solo `engine verify` promueve a `verified`, y únicamente con la batería completa
sin fallos ni omisiones. Una comprobación que devuelve «omitida» (p. ej. falta una clave) deja la herramienta en `tested`. Los controles negativos (entradas rotas a propósito)
deben ser detectados: una prueba que no puede fallar no prueba nada.

## Límites que el diseño asume
Sin GPU (render por software); sin Roblox Studio (Linux); exportaciones Windows/Android/macOS no ejecutadas aquí; claves de terceros ausentes; ver `KNOWN_ISSUES.md`.
