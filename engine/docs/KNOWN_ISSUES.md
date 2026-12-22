# KNOWN_ISSUES — límites reales y problemas conocidos

## Entorno
- **Sin GPU.** Todo el render es por software (Mesa llvmpipe; Vulkan con lavapipe). Las cifras de `PERFORMANCE_REPORT.md` son una línea base comparativa, **no** requisitos de hardware. El entrenamiento de Kernel será de escala chica.
- **Roblox Studio no corre en Linux.** Se verifica con Rojo (construcción), Lune (lectura del lugar + pruebas con simulación del runtime), StyLua y selene. La prueba final dentro de Studio la hace una persona.
- **Exportaciones:** Linux se ejecuta; Web se ejecuta en Chromium; Windows solo se valida la cabecera PE x86_64 (no se ejecuta); Android genera un APK de depuración firmado y `apksigner verify` lo acepta (no se ejecuta). macOS/iOS no se exportan. El SDK de Android es una **capa mínima** (apksigner/zipalign/adb de apt, `sdkmanager` simulado): el AAB para Play Store exige el SDK oficial y aceptar su licencia (decisión del usuario).
- **Godot:** el SHA-256 está fijado por primera descarga (TOFU); el archivo SHA512-SUMS oficial respondió AccessDenied. La descarga de bootstrap coincidió con el hash fijado.
- **Clonar repos ajenos** desde esta red exige que la sesión tenga el repo adjunto (`add_repo`); las descargas de releases/codeload de github.com devuelven 403.
- **Entorno de nube restringido (`audios-motor-kernel`, el que deja el motor listo en los chats nuevos).** Su red es una lista de hosts permitidos. Los arranques en frío reales
  (2026-12-22, clones limpios) encontraron fallas que la simulación local no veía, ya corregidas: PyTorch lo sirve el índice desde `download-r2.pytorch.org` (no permitido) → la rueda se baja
  directo de `download.pytorch.org` y se verifica con su SHA-256; el reconocimiento de voz usaba `huggingface_hub`, que habla el protocolo Xet (`cas-server.xethub.hf.co`, no permitido) → ahora
  el modelo se baja con curl a una revisión fija del repo y se verifica el SHA-256 de cada archivo (`asr.py` lo abre desde `models/whisper-small`); y `engine/vendor/godot-mcp/dist/` lo
  ignoraba el `dist/` global de `.gitignore` (clon limpio sin servidor MCP).
  Hosts que usa la instalación: `downloads.godotengine.org`, `godot-releases.nbg1.your-objectstorage.com`, `download.blender.org`, `extensions.blender.org`, `download.pytorch.org`,
  `huggingface.co`, `us.aws.cdn.hf.co`, `github.com` más los registros de paquetes (PyPI, npm, crates.io, apt). Si un host cambia o falta, el log de `bootstrap.sh` y las líneas
  `[agent-proxy]` dicen cuál; **no se prueba qué hosts andan ni se saltea la política**: se pide permitir el host exacto.
- **El modelo de voz y la fase del script de instalación (host `us.gcp.cdn.hf.co`).** `huggingface.co` redirige el archivo grande (`model.bin`, 484 MB) a un CDN que depende de desde dónde sale la conexión:
  desde la sesión (con proxy) fue `us.aws.cdn.hf.co` (permitido) y desde la fase del script de instalación (sin proxy) fue `us.gcp.cdn.hf.co`, que no resuelve
  (`curl: (6) Could not resolve host: us.gcp.cdn.hf.co`, 5 intentos en 12 s; medido el 2026-12-22). Un diagnóstico anterior lo atribuía a «Python no resuelve nombres»: era este host. Por eso `whisper` es un
  paso **blando**: en el núcleo, si falla, queda en `pending` (no rompe la instalación) y lo completa `engine ensure` ya dentro de la sesión (≈ 20 s) o `asr.py` al usarlo. Para que quede dentro del caché de la nube
  (sin bajarlo en cada chat) hay que permitir `us.gcp.cdn.hf.co` en los hosts del entorno (decisión del usuario; no se probó ni se saltea).
- **Caché del entorno de la nube.** El script de instalación solo se guarda en caché si termina en pocos minutos (documentación de Claude Code, «Environment caching»: «≈ 5 min»); vence a los ≈ 2 días y se rehace
  si cambia el script o la lista de hosts. La primera versión tardaba ≈ 16 min (compilar rojo+lune+stylua+selene ≈ 9 min) y nunca se guardó: cada chat nuevo la repetía entera. Ahora el script sin opciones instala solo el
  núcleo en paralelo (177 s dentro del chat; 394–410 s en la corrida que construye el caché, que sí se guardó) y un chat abierto después arranca en **8 s** con Godot/Blender/Python/PyTorch listos. Lo diferido
  (cargo, whisper) NO queda en el caché: el hook lo rehace en cada chat nuevo en segundo plano (whisper ≈ 30 s; rojo+lune+stylua+selene entre ≈ 8 y 17 min, según la máquina: se midieron 491 s y 1035 s). Si un chat nuevo no dice «Restored saved setup»
  en su registro de arranque, el caché no se usó (se está construyendo, venció o el script/hosts cambiaron): el primer chat tras eso tarda ≈ 3 min en abrir. Detalle en `SYSTEM_ARCHITECTURE.md` → Persistencia.
- **Chat nuevo en `audios-motor-kernel` sin elegir la rama.** El script del entorno es `(cd Audios && bash engine/bootstrap.sh)`; en `main` ese archivo no existe. Con el caché vigente (≈ 2 días) el script no se vuelve a correr y no pasa nada; con el caché vencido el script sale distinto de cero y, según la documentación de Claude Code («Exit zero»), la sesión puede no arrancar o arrancar sin lo instalado. No se puede cambiar desde acá (el script del entorno lo edita el usuario). Salidas: abrir el chat en la rama, o fusionar la rama a `main` (PR a pedido del usuario). Endurecer el script del entorno sería `(cd Audios && [ -f engine/bootstrap.sh ] && bash engine/bootstrap.sh || true)`, pero eso reconstruye el caché y es decisión del usuario.
- **Resultado medido en ese entorno (2026-12-22, `engine verify` completo en un clon limpio, ≈ 19,5 min): 40 comprobaciones, 0 fallidas, 2 omitidas, no falladas:** ElevenLabs real (sin clave: se pide con
  `request_credential`) y la síntesis real de `edge-tts` (`ClientConnectorDNSError: Cannot connect to host speech.platform.bing.com:443`; ese servicio habla por `wss://` y aiohttp solo usa
  `WSS_PROXY`, no `HTTPS_PROXY`, así que ni pasa por el proxy). Un fallo de conexión se omite con el host a la vista; un fallo del servicio, de TLS o del código sigue siendo fallo, y hay un
  control negativo con excepciones reales de aiohttp. Material Maker se clonó bien ahí (`github.com` está en la lista de hosts).

## Herramientas
- **Material Maker** necesita Vulkan (shaders de cómputo): corre con lavapipe bajo Xvfb. Tenía una carrera upstream (el `RenderingDevice` se crea en un hilo mientras la exportación ya empezó → mapas de normales planos); se corrige con el parche local `engine/patches/material-maker/0001-wait-rendering-device.patch`. Su instalación es **opcional** en `bootstrap.sh`.
- **Ucupaint** solo puede hornear con Blender **con interfaz** (bajo Xvfb), no en `--background`.
- **selene:** `selene generate-roblox-std` falla desde aquí (su cliente TLS no usa la CA del proxy y no se desactiva la verificación). Se usa un estándar mínimo propio (`roblox_min.yml`).
- **Trimesh** `split()` repara agujeros y puede dar «estanco» falso: el motor usa su propio análisis de aristas dirigidas (`blender.shell_stats`).
- **edge-tts** usa un servicio en línea no oficial de Microsoft: puede cambiar o caer. `episodio-002-pinguinos/generar_audio.py` accede a `edge_tts.communicate._SSL_CTX`, que **no existe** en edge-tts 7.4.2 (ahora es `SSL_CTX`): ese script fallaría con la versión instalada en el motor. No se modificó (es del usuario); `kengine.voice` maneja ambos nombres.
- **ElevenLabs:** el cliente solo se probó contra un servidor local simulado; la prueba real queda «omitida» hasta tener `ELEVENLABS_API_KEY` y un `voice_id` (la clave se pide con `request_credential`).
- **ACE-Step 1.5** (música generativa) está diferido: necesita GPU y ≈10 GB de pesos. **Stable Audio Open Small** está bloqueado (acceso restringido en Hugging Face, hace falta token del usuario). La línea base de música/SFX es procedural.

## Calidad (qué NO se mide)
- AUDIO_QA es análisis numérico: **no hay escucha perceptiva**. El reconocimiento de voz (WER) valida inteligibilidad, no belleza.
- Las métricas visuales (IoU, SSIM, bordes, ΔE) no sustituyen mirar la imagen; por eso el flujo genera hojas de vistas.
- El personaje demo de `engine/blender/lib/kchar.py` es deliberadamente simple (prueba de tubería); la calidad artística de la prueba T1 se itera aparte.
- Los presupuestos de rendimiento son convenciones de diseño, no mediciones en dispositivos reales.

## Cinemática T1 («tiempo detenido»)
- **Render por software:** el clip 1080p30 de 8,6 s tarda ≈ 7 min (≈ 1,4 s por fotograma) con Forward+ sobre lavapipe; la imagen fija en 4K, ≈ 30 s. Es una línea base de esta VM, no un requisito.
- **Activos procedurales de pocos polígonos** con sombreado de dibujo animado: estilización deliberada; no es modelado/esculpido a mano ni fotorrealismo. No se usó ninguna IA generativa de imágenes.
- **Contorno por casco invertido:** sobre cintas finas y planas (bufanda, faldón del abrigo) produce bloques oscuros enormes; esos roles (`scarf`, `scarf2`, `cloth`) usan `toon_cloth` sin contorno. Con `--height` el argumento `--outline` se ignora (el grosor sale de la altura de imagen).
- **Movie Maker:** el PNG *k* muestra la llamada `_process` *k+1* y los efectos temporales (SSAO, niebla volumétrica) no están asentados en el fotograma 0; `record_clip.py` graba `--warm` fotogramas extra y los descarta.
- **El renderizador sin pantalla (`--headless`) no devuelve transformaciones de MultiMesh:** la comprobación de línea de tiempo usa estado expuesto (`rain_clock`, `sparks_visible`…) en vez de leer instancias.
- **Banda sonora:** procedural (sin muestras ni modelos), verificada con AUDIO_QA y por instante del impacto; **nadie la escuchó**. Espectro cargado hacia graves (sub −3,9 dB / agudos −14,7 dB relativos).
- **Maestro 4K** (15 MB por imagen) solo vive en el espacio temporal de la sesión; en el repo va la copia 1080p y el clip ≤ 25 MB.

## Juegos de Godot que arma Kernel (2D, 3D, híbrido: `kernel/kernel_ai/game/godot_project.py`)
- **Todo se verificó con dibujo por software** (llvmpipe/lavapipe, sin GPU). La calibración de color y luz del 3D (`--probe`: brillo en pantalla frente a la paleta, con controles negativos) se hizo así; las cuentas del renderizador de compatibilidad no dependen del hardware, pero **nunca se vio en una placa de video real**.
- **Color en Godot 4.8 (Compatibility/GLES3):** `ALBEDO`/`EMISSION` de un sombreador son sRGB; los colores de vértice, las texturas y los `source_color` no se convierten; el sol con sombras se dibuja en una pasada aditiva que se suma en espacio gamma. Los sombreadores `toon`/`terrain` y el `sun_gain` están calibrados para esa pasada: sin sombras (otra configuración) la imagen se vería distinta. Quedan astillas finas de «acné» de sombra en el terreno lejano.
- **El robot prueba que los niveles se pueden TERMINAR** con la física real (y que quieto, recto, sin saltar o con otra velocidad no alcanza); **no** prueba que sea divertido, ni el equilibrio con personas, ni el rendimiento en teléfonos o placas reales.
- **Qué se ejecuta de verdad:** el ejecutable de Linux exportado (el robot gana el nivel 1 desde el paquete) y la compilación web en Chromium (menú → nivel → imagen que cambia al jugar, solo en las pruebas lentas, no en la aplicación). **Windows se exporta pero no se ejecuta; macOS y Android quedan como presets** (el APK/AAB necesita el SDK de Android, que la persona acepte sus licencias y su propia llave de firma: los presets no llevan ninguna).
- **Arte 3D:** los personajes son primitivas (la capa del héroe es una caja); la nube del híbrido es una aproximación; el arte del híbrido es pintura a mano sobre una base 3D simple, no modelado. La interfaz está pensada en horizontal (el preset de Android la fuerza); en vertical, en un navegador de teléfono, queda chica.
- **Plantilla común, dos modos:** los scripts compartidos se compilan en 2D y en 3D; nombrar una clase de un solo modo (o `preload` de `p2d/`/`p3d/`) rompe el otro. Un script que no compila antes dejaba `--unittest` colgado 5 min; ahora `main.gd` sale con código 3 en menos de un segundo (y hay prueba estática y con el motor).
