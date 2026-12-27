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
`/opt/kernel-engine` (variable `KERNEL_ENGINE_HOME`): `godot/`, `blender/`, `venv/` (Python 3.13 + paquetes fijados), `cargo/bin` (rojo, lune, stylua, selene: se extraen de `engine/vendor/roblox-tools` de la rama; solo se compilan como respaldo),
`mcp/godot-mcp`, `material-maker/`, `blender-user/` (Ucupaint), `xdg/` (plantillas de exportación, ajustes de Godot, keystore de depuración), `android-sdk/` (capa mínima),
`models/` (reconocimiento de voz), `cache/`, `logs/`. **Nada pesado va a git**: solo código, recetas, manifiestos y evidencia pequeña.

## Persistencia entre chats (decisión híbrida, en dos fases)
1. `engine/bootstrap.sh` + `engine/versions.lock.json` (URLs y SHA-256) reconstruyen todo desde cero, de forma idempotente y verificando cada descarga.
2. **Dos perfiles** (por qué, abajo). Sin opciones instala el **núcleo** en paralelo: Godot 4.8 y sus plantillas de exportación, Blender + Ucupaint, el venv de Python, PyTorch,
   godot-mcp, la capa Android, Material Maker, el modelo de voz (con el host `us.gcp.cdn.hf.co` permitido en el entorno) y **`roblox`: Rojo, Lune, StyLua y selene ya compilados**, que viajan en la rama
   (`engine/vendor/roblox-tools`, un `.tar.xz` de 12,4 MiB; el paso verifica su SHA-256, los extrae y corre `--version`: ≈ 1–2 s). `--all` suma lo **diferido**: `cargo` (compilar los cuatro, solo si `roblox` no pudo
   usar los de la rama: otra plataforma o glibc < 2.39) y los pasos *blandos* que el núcleo dejó pendientes (el modelo de voz si la red de esa fase no llegó al CDN). Los pasos independientes corren a la vez
   (`--jobs N`, por defecto 4) y cada uno espera a los que necesita.
3. `installed.json` registra el núcleo (`lock_hash`) y `pending` (lo diferido que falta). `engine status` muestra `core_ready`, `pending`, `install_running` y `up_to_date`
   (= núcleo con el lock actual **y** nada pendiente). La lógica de estado vive en `kengine/install.py`.
4. Quien necesita un paso diferido lo espera o lo hace solo (`install.ensure_step`): `roblox.py` pide `roblox` (y, si ese falló, `cargo`) y `asr.py` pide `whisper`; `engine verify` completa la instalación antes de medir
   (`--no-ensure` lo evita). Con una instalación en curso se espera (sondeo del cerrojo), no se pisa.
5. Un **entorno personal de Claude Code** (`audios-motor-kernel`: red limitada a una lista de hosts, script de instalación = `bootstrap.sh` sin opciones) y un **hook SessionStart**
   (`engine ensure --background` = `bootstrap.sh --all`) hacen que los chats nuevos arranquen con el núcleo ya puesto y completen lo diferido sin bloquear. El script del entorno (texto exacto, aprobado por el
   usuario el 2026-12-22; solo ASCII, 8 líneas) **no falla nunca**: en una rama sin motor avisa y sale con 0, y si `bootstrap.sh` falla avisa y sale con 0 (el hook completa lo que falte):

   ```bash
   # audios-motor-kernel: installs the creative engine (Godot, Blender, Python + PyTorch) so it is cached with the environment.
   # Rojo, Lune, StyLua and selene come precompiled inside the branch (engine/vendor/roblox-tools), checked by SHA-256.
   # A failure here must never stop a chat from opening: the SessionStart hook (engine ensure) completes whatever is missing.
   if [ -f Audios/engine/bootstrap.sh ]; then
     (cd Audios && bash engine/bootstrap.sh) || echo "audios-motor-kernel: the engine install did not finish; the session hook will complete it"
   else
     echo "audios-motor-kernel: this checkout has no engine/ folder (another branch or repository): the engine is not installed"
   fi
   ```
6. `CLAUDE.md` en la raíz resume el uso en pocas líneas para gastar pocos tokens.

**Por qué dos fases (hallazgo, no suposición).** La documentación de Claude Code (Cloud environments → Environment caching) dice que el script de instalación de un entorno solo se guarda en caché
si termina en «≈ 5 min»; si tarda más, **cada chat nuevo lo repite entero antes de abrirse**. La primera versión instalaba todo en el script y tardaba ≈ 16 min (compilar rojo+lune+stylua+selene = ≈ 9 min):
tres chats de prueba seguidos mostraron «Saving setup for next time» y el script completo cada vez, sin reutilizar nada. El caché es una foto del disco (no guarda procesos), se rehace al cambiar el script
o la lista de hosts y vence a los ≈ 2 días.

**Medido en la nube después del rediseño (2026-12-22, entorno `audios-motor-kernel`, 4 vCPU / 16 GB, 3 chats de prueba desde la rama):**

| Qué | Resultado |
|---|---|
| Script de instalación (núcleo) dentro del chat | 177 s (apt 16, godot 7, blender 34, plantillas 120, venv 129, torch 19, material-maker 48; en paralelo) |
| Corrida que construye el caché (otra máquina, en paralelo al primer chat) | 394 s; el paso `venv` tardó 367 s («Prepared 99 packages in 6m 05s»: descarga fría desde PyPI; en un chat posterior fueron 9 s) |
| Caché guardado | 16:56:55 (`setup_script_duration_ms: 410678`) → **un script de 6,8 min SÍ se guardó**; el de 16 min no. El umbral real está entre ambos (la doc dice «≈ 5 min»): conviene que el núcleo siga corto |
| Chat abierto con el caché ya construido | **8 s** hasta estar listo («Restored saved setup», `session_mode: resume-cached`, «Setup script cached from previous run»); `engine status` → `core_ready: true`, `pending: [cargo, whisper]` |
| Lo diferido, hecho por el hook en segundo plano | whisper 23–34 s; rojo+lune+stylua+selene **491 s** (commit `58a86ba`: todos los núcleos, `CARGO_BUILD_JOBS` = `nproc`, `nice 10`) y **1035 s** (commit `b596a9a`: 3 trabajos; = rojo 316 + lune 455 + stylua 120 + selene 144). Las dos son 4 vCPU, pero la configuración era distinta: no se aisló cuánto de la diferencia es del cambio y cuánto de la máquina o de la carga del chat |
| Punta a punta desde el caché (chat abierto con el commit `58a86ba`) | abre en 6 s → el hook completa whisper y cargo → `engine verify --only rojo-lune pytorch engine-bootstrap` (que espera la instalación): **6 comprobaciones, 0 fallidas**, `up_to_date: true` a los 11 min |
| Chats abiertos antes de que el caché estuviera construido | repiten el script (≈ 3 min): ocurre en el primero (y en los que arrancan mientras se construye) tras cambiar el script, los hosts o a los ≈ 2 días |

**Medido después de poner las herramientas de Roblox dentro de la rama y permitir `us.gcp.cdn.hf.co` (2026-12-22, entorno `audios-motor-kernel`, dos sesiones hijas desde la rama, commit `9ddcaff`):**

| Qué | Resultado |
|---|---|
| Sesión que construye el caché (el script corre dentro del chat; el registro dice «Saving setup for next time») | **81–84 s** en total («tiempo total de esta corrida», núcleo, 4 en paralelo): venv 7–11, apt 11–13, torch 9–12, **roblox 1–2**, godot 7, android 1, godot-mcp 3, blender 24–32, ucupaint 4, **whisper 10**, material-maker 30–35, plantillas 81–84. Al terminar: `core_ready: true`, `up_to_date: true`, `pending: []` |
| Sesión siguiente, con el caché | **abre en ≈ 6 s** (`session_mode: resume-cached`, «Setup script cached from previous run»; Claude Code arrancó ≈ 4 s después del runner). `up_to_date: true`, `pending: []`, nada instalándose en segundo plano; Rojo 7.8.1, Lune 0.11.2, StyLua 2.7.0, selene 0.33.0 y el modelo de voz presentes |
| `engine verify --no-ensure --only roblox-vendor engine-bootstrap` en esa sesión | 6 comprobaciones, 0 fallidas, 0 omitidas |
| Líneas `[agent-proxy]` o `Could not resolve host` | ninguna en las dos sesiones |

Con esto desaparecen los 8–17 min de compilar en cada chat y la espera por el modelo de voz: lo único diferido que queda es `cargo`, como respaldo. Lo que NO queda en el caché es lo que se baja o se instala **después** de abrir
el chat (por ejemplo, si un chat usa `engine ensure` y algo falta); quien lo necesita (`roblox_*`, reconocimiento de voz) lo espera con `install.ensure_step`. Las mediciones de la tabla anterior (antes de este cambio) se
dejan como historia: muestran por qué el script tiene que ser corto.

## Modelo de verdad (estados)
`selected → installed → integrated → tested → verified`, más `deferred`, `blocked`, `rejected`. Solo `engine verify` promueve a `verified`, y únicamente con la batería completa
sin fallos ni omisiones. Una comprobación que devuelve «omitida» (p. ej. falta una clave) deja la herramienta en `tested`. Los controles negativos (entradas rotas a propósito)
deben ser detectados: una prueba que no puede fallar no prueba nada.

## Límites que el diseño asume
Sin GPU (render por software); sin Roblox Studio (Linux); exportaciones Windows/Android/macOS no ejecutadas aquí; claves de terceros ausentes; ver `KNOWN_ISSUES.md`.
