# Estado de Kernel 0.4 «Réplica» (se actualiza en cada puerta)

Plan aprobado: [`PLAN_0.4_REPLICA.md`](PLAN_0.4_REPLICA.md). Reglas y propósito: `CLAUDE.md` (sección «Propósito de Kernel»). Cómo se actualiza Kernel sin perder datos: [`../CLAUDE_DEV.md`](../CLAUDE_DEV.md).

**Última actualización:** 26/12/2026, cierre de la puerta G0 (chat que armó el plan).

## Puertas

| Puerta | Estado | Evidencia / notas |
|---|---|---|
| **G0** Base 0.3 verificada + propósito en `CLAUDE.md` + referencias en la rama + plan y estado + rama empujada con CI verde + chat nuevo | ver «Cierre de G0» al final | — |
| **G1** Sin techos (Godot por destino, capacidades/planificador/UI/docs sin «límites») + «Investigar» obligatorio y visible + arreglo de `vision/pixelgrid` (1:1 vs celdas con JPEG) | pendiente | |
| **G2** Réplica pixel: vaquera y soldado, Resultado 1 | pendiente | |
| **G3** Réplica pintada: realista (personaje; escenario como capa aparte) | pendiente | |
| **G4** Estilo ≠ personaje + Resultado 2 (las 3 imágenes) | pendiente | |
| **G5** Poses, ángulos y animación de la réplica + vistas extra desde la búsqueda | pendiente | |
| **G6** 3D y 3D+2D (cuerpo → ropa → pincel → render Blender/Godot) | pendiente | |
| **G7** App (pantallas), migración, versión 0.4.0, docs, CI de 12 trabajos en verde, informe final y **APK una sola vez al final del último mensaje** | pendiente | |

Cada puerta: pruebas verdes (con controles negativos) → `git fetch origin claude/sweet-knuth-32qz5u && git merge --no-edit FETCH_HEAD` → `git push -u origin claude/sweet-knuth-32qz5u` (reintentos si es de red; **nunca force-push**) → CI verde (`gh api "repos/ponillauxbrianleandro-prog/Audios/actions/runs?branch=claude/sweet-knuth-32qz5u&per_page=5"`; solo `gh api` REST) → mensaje al usuario **con imágenes** (`SendUserFile`, **sin el APK**) con lo hecho, los números (también los malos), la evidencia y lo que sigue → actualizar esta tabla. Cada empuje republica `kernel-latest`: se empuja solo en puertas probadas.

## Lo que el usuario ya decidió (no se vuelve a preguntar)
- Sus 3 imágenes de referencia están en la rama (`kernel/tests/fixtures/refs_usuario/`, repo público, con aviso en su README; las retira si lo pide). Un solo chat nuevo ejecuta el plan, por puertas.
- Resultado 1 = mismo personaje, misma pose, mismo todo, generado desde cero con todo el procedimiento (verifica que mantiene silueta, rasgos **y** estilo, sin recortes ni trampa). Resultado 2 = solo el estilo puesto a prueba con otro personaje (equipo y ropa distintos, **proporciones idénticas** al primero); no hace falta generarlo todo desde cero salvo que lo pida.
- Permiso total para bajar herramientas avanzadas de GitHub o de cualquier plataforma (licencia verificada; código y pesos por separado; `add_repo`; clonado superficial de a uno). Prohibido: poner techos a la IA, al aprendizaje o a Godot/Blender.
- Sigue valiendo: nada de IA generativa de imágenes (difusión/GAN: lo pidió el propio usuario), nada de hacerse pasar por teléfono o navegador ni de empaquetar descargadores (yt-dlp/Snaptube) —se usan APIs abiertas, compartir desde el teléfono y el navegador integrado con su sesión—, claves solo con `request_credential`, información del usuario privada, la app solo escucha en `127.0.0.1`.
- Idioma: español rioplatense. Preferencia permanente: «Siempre mantener activo el modo plan» (plan aprobado ya existe; si una puerta cambia el enfoque, planificar y pedir aprobación antes de implementar).

## Medidas de partida (26/12/2026, código de ese día)
- Vaquera 109×283: arte **1:1, sin cuadrícula** (razón de bordes en cuadrícula entre 1,0 y 1,16 para celdas de 2 a 4 px; con cuadrícula real sale ≥ 2); JPEG con 7.498 colores; paleta de 64 → 95,5 % de píxeles a ΔE < 3 (97,7 % a ΔE < 5); de 16 → 89,9 %. `vision/pixelgrid.detect` devuelve `is_pixel_art: False` (grid_leak 0,376): **hay que arreglarlo** (decisión 1:1 por paleta + dureza de bordes).
- Soldado 293×469: `detect` → `cell_size 6`, `offset [4, 1]`, `grid_support 0,59` (bien); 1.898 colores; paleta de 48 → 94,6 % a ΔE < 3. «29», botella y hexágono «TMF» fuera de la cuadrícula (capa de interfaz).
- Realista 734×408: render con escenario. En 0.2 el modo «Estudio» llegó a SSIM 0,954 con ≈ 20 mil pinceladas (`character/reconstruct.py`, calidad «normal»); 0.3 «Obra nueva» salió «muñeco de plástico» (ver `engine/QA/evidence/` y `docs/AUDITORIA_0.3.md`).

## Qué se reutiliza (y dónde mirar primero)
- `character/reconstruct.py`: `reconstruct(target, mask, joints, quality, layer=…)`, `similarity()` (ΔE, % casi iguales, SSIM), `QUALITY` (rapida/normal/exhaustiva), `RecordingCanvas` (anota cada pincelada). Base del pintado por etapas; falta silueta primero, partes, repetir sin la imagen.
- `character/seeing.py` (`see(lib, cid, seq, side)`: imagen, máscara aislada, pixel art, vista; respeta correcciones del usuario), `character/parsing.py` (aislar, partes, clasificar), `character/rig.py` (esqueleto).
- `character/mannequin/guard.py` (`scan_source`, `scan_files`, `generator_files`, `scan_generator`: guarda AST que prohíbe leer imágenes/biblioteca) → adaptar a «el repintado de la réplica no lee imágenes»; `mannequin/{skeleton,poses,secondary}.py` (IK, ciclos, secundarios) → poses y animación de G5; `mannequin/style.py` (estilizador de pixel art).
- `artistic/{brush,painter,pixelart,capsule}.py`, `vision/{pixelgrid,palette,color}.py`, `research/*` (fuentes, salud, imágenes, video), `agent/{capabilities,planner}.py`, `server/{characters,jobs,ops}.py`, `ui/js/views/characters.js` y `ui/js/procedure.js`, `pro3d/{blender.py,blender_scene.bpy}`, `engine/blender/lib/{kb,kchar,kfig}.py`, `engine/project-templates/timestop` (Forward+ ya verificado), `game/godot_project.py` (hoy fija `gl_compatibility`).
- Herramientas del entorno: `engine/bin/engine status` (Godot 4.8, Blender 4.5 LTS, venv `/opt/kernel-engine/venv` con Python 3.13, NumPy 2.x, SciPy 1.18, Pillow 13, **torch CPU**, **onnxruntime**, trimesh). Sin GPU (render por software: xvfb + llvmpipe; Vulkan = lavapipe). El Python del sistema no trae scipy.

## Pruebas y empaquetado
- Antes de tocar Kernel: `cd kernel && /opt/kernel-engine/venv/bin/python -m pytest -q -m "not slow"` (≈ 900 pruebas rápidas). El CI corre además: `tests` (Python 3.10 y 3.13), `tests-windows`, `compat-apk` (Python 3.10 + NumPy 1.23.3 + SciPy 1.8.1 + Pillow 11.0.0: lo mismo que lleva el APK; se repite local con `python -m pip install -r android/requirements-android.txt pytest` en un venv 3.10), `wheel`, `package` (Windows, Linux, macOS), `termux`, `android` (emulador Android 14) y `publicar` (`kernel-latest`).
- **Tiempos del CI (medidos):** con las pruebas de 0.2 (761), `compat-apk` tardó 37 min y `pruebas (Python 3.10)` 36 min; `pruebas (Python 3.13)` 9 min. Con las de 0.3 tardan más (en esta máquina la suite completa con Python 3.13 y el venv del motor lleva ≈ 30 min y con las versiones del APK bastante más), por eso `timeout-minutes` de esos dos trabajos pasó de 45 a 120. Mejora pendiente (no bloquea): `pytest-xdist` (`-n 4`, `--dist loadgroup` para lo que levanta servidor o navegador), validando que las pruebas sean seguras en paralelo; las más lentas son de `tests/test_characters.py` (entrenan de verdad). No se resuelve salteando ni marcando pruebas como `slow`.
- **Código de la app = solo NumPy/SciPy/Pillow compatibles con NumPy 1.23 / SciPy 1.8.** torch y onnxruntime son de PC/CI y siempre con respaldo clásico.
- Migraciones: `schema_version` en `kernel_ai/core/schema.py` con `@migration(n)` y copia previa; `SCHEMA_VERSION = 2` hoy; subirla si la réplica cambia lo guardado en `~/.kernel/`.
- `.ps1` en ASCII puro. No commitear `kernel/dist/`, `kernel/build/`, `kernel_ai.egg-info`, `ui-shots`. Nada > 25 MB en git. Evidencia chica en `demo/replica/` y `engine/QA/evidence/`.
- Las referencias del usuario **no entran** en rueda, ejecutable ni APK (`tests/test_refs_usuario.py`, `packaging/apk_check.py`). Las pruebas que las usen deben saltearse si faltan (`pytest.skip`).
- Android: no hay SDK ni emulador acá (los compila y prueba el CI); en Java solo se puede revisar sintaxis con `javac`. El APK se firma con la llave pública de depuración del repo (alias y clave `kernel-debug`, huella SHA-256 `d37036aed9af612ed59db75c1358e1049a8d80371f0314429d172fba545bfa70`): **no cambiarla**, para que se instale encima.

## Pendientes heredados de 0.3 (no bloquean G1)
- Color del pelo plano: usa la media del grupo (olivo oscuro en la vaquera); usar un percentil claro cuando hay un solo grupo de pelo.
- `kernel/tools/acceptance.py` está escrito pero **sin correr**: llevarlo a «Resultado 1 / Resultado 2» por imagen (G2–G4).
- `game/art.py` sigue usando `render/builders.py::humanoid` (muñecos tipo Playmobil): pasa al armario y a la réplica (G4/G6).
- Mover un video a una animación propia (hoy se estudia, no se copia el movimiento); MP4 en Android.
- `character/cutout.py` (≈ línea 201) todavía avisa «El fondo tiene mucho detalle…» (se lee como rechazo): reescribir sin rechazar (G1).
- El modo «Obra nueva» (maniquí) queda como apoyo: la identidad pasa a la réplica (G2–G4); mientras tanto sigue visible en la interfaz.

## Cierre de G0
- **26/12/2026.** Chat que armó el plan: `session_01RnS8JwpQmx5y8RRSj99JC6`. Chat que ejecuta G1–G7: «Kernel 0.4 Réplica», `session_01RnS8Jxm2A2j3xhLjAaRDAL` (misma rama y mismo entorno). Desde que el chat nuevo empieza, solo él empuja a la rama.
- **Base empujada:** `c7b50ba` (0.3 cerrada + referencias del usuario + propósito en `CLAUDE.md` + plan y estado). Antes: suite rápida completa con Python 3.13 (≈ 1000 pruebas) en verde salvo una falla real del recorrido de la interfaz de Android (la huella SHA-256 de 64 caracteres desbordaba el celular: corregida con control negativo) y recorrido en navegador real en verde.
- **CI de `c7b50ba`** (corridas de push y de PR): verde en la rueda, en el armado y la revisión interna del APK (con la regla nueva contra las referencias de terceros), en los ejecutables de Linux, Windows y macOS (con su prueba de interfaz) y en Termux en la corrida del push. Rojo:
  1. **Emulador Android 14, prueba instrumentada `t10`:** `PackageManager.canRequestPackageInstalls()` tira `SecurityException` («Need to declare android.permission.REQUEST_INSTALL_PACKAGES to call this api») cuando la app **no** declara ese permiso: es el propio Android confirmando que no lo declara. La prueba esperaba un `false` limpio; ahora toma la excepción como «no puede instalar» y sigue exigiendo que el permiso no esté declarado (`getPackageInfo(..., GET_PERMISSIONS)`). Las otras 17 pruebas instrumentadas, el humo por API (34/34) y la interfaz en Chromium contra la app (17/17) pasaron.
  2. **Termux, solo en la corrida del PR:** el instalador de Termux eligió un espejo de paquetes a medio sincronizar (`File has unexpected size (599491 != 597519). Mirror sync in progress?`), antes de llegar a Kernel; en la corrida del push, con otro espejo, pasó. Si vuelve a pasar, endurecer `install-termux.sh`/el trabajo con un reintento que cambie de espejo.
- **CI de `d6c83b7`** (el arreglo anterior), dos rojos más, también de las pruebas y no de la app:
  3. **Emulador, `t10` otra vez, ahora en su segunda parte:** ya aceptada la `SecurityException`, la prueba sigue con «sin versión nueva: solo avisa que está al día» y esperaba el botón «Buscar actualización» con la tarjeta todavía en «hay una versión nueva», que no ofrece volver a buscar (el estado de la tarjeta vive mientras la app está abierta, a propósito). La prueba deja la tarjeta como al abrir la app por el mismo camino por el que Java le avisa su estado (`window.__kernelUpdate({state:'idle'})`) y busca de verdad. Arreglado en `0f83506`.
  4. **Windows (informativa), `tests/test_smoke_api.py` — falla al azar:** la clave de la app es `secrets.token_urlsafe(24)` (base64 «url-safe»); 1 de cada 64 empieza con `-` y `argparse` la tomaba por una opción (`argument --token: expected one argument`, código 2, sin resumen). Le pasa a cualquier corrida: la prueba de este archivo en cada sistema y el humo por API del emulador (`emulator-run.sh`). Arreglo: `packaging/smoke_api.py` arma `--token=CLAVE` (`_argv`) y una prueba con claves `-x_y-z`, `--doble` y `-h` que **falla sin el arreglo** (control negativo reproducido: código 2 con el mismo mensaje) y pasa con él.
- **Se confirma en el CI del commit de arreglo** (anotar acá el resultado final): `pruebas (Python 3.10)` y `compat-apk` (la suite de 0.3 nunca se había corrido completa con NumPy 1.23 / SciPy 1.8; en la máquina de desarrollo tardan más de una hora, en el CI 35–65 min), `pruebas (Python 3.13)`, Windows (informativa) y el emulador con `t10` corregida.
- Nota: la corrida local de la suite con las versiones del APK se cortó a medias (en la máquina de desarrollo tarda demasiado: ≈ 14 % en 35 minutos); el CI es el que decide.
