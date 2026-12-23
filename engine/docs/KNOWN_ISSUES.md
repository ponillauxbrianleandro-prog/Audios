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
  `huggingface.co`, `us.aws.cdn.hf.co`, `us.gcp.cdn.hf.co` (permitido por el usuario el 2026-12-22, ver abajo), `github.com` más los registros de paquetes (PyPI, npm, crates.io, apt). Si un host cambia o falta, el log de `bootstrap.sh` y las líneas
  `[agent-proxy]` dicen cuál; **no se prueba qué hosts andan ni se saltea la política**: se pide permitir el host exacto.
- **El modelo de voz y el host `us.gcp.cdn.hf.co`.** `huggingface.co` redirige el archivo grande (`model.bin`, 484 MB) a un CDN que depende de desde dónde sale la conexión: desde la sesión (con proxy) fue `us.aws.cdn.hf.co`
  y desde la fase del script de instalación (sin proxy) fue `us.gcp.cdn.hf.co`, que no resolvía mientras no estaba en los hosts del entorno (`curl: (6) Could not resolve host: us.gcp.cdn.hf.co`, 5 intentos en 12 s; medido el
  2026-12-22; un diagnóstico anterior lo atribuía a «Python no resuelve nombres»: era este host). **El usuario permitió ese host el 2026-12-22**, y desde entonces el modelo se baja dentro del script de instalación:
  `whisper` ✔ en 10 s en las dos mediciones de arranque en frío (ver «Caché del entorno») y queda en el caché. `whisper` sigue siendo un paso **blando**: si algún día falla, queda en `pending` y lo completa
  `engine ensure` dentro de la sesión (≈ 20 s) o `asr.py` al usarlo.
- **Caché del entorno de la nube.** El script de instalación solo se guarda en caché si termina en pocos minutos (documentación de Claude Code, «Environment caching»: «≈ 5 min»); vence a los ≈ 2 días y se rehace
  si cambia el script o la lista de hosts. La primera versión tardaba ≈ 16 min (compilar rojo+lune+stylua+selene ≈ 9 min) y nunca se guardó. **Medido el 2026-12-22 con dos sesiones hijas del entorno, ya con el script nuevo,
  el host nuevo y las herramientas de Roblox dentro de la rama:** (1) la que construyó el caché corrió el script en **81–84 s** (núcleo en paralelo: `roblox` 1–2 s, `whisper` 10 s, `blender` 24–32 s, `templates` 81–84 s; el
  registro dice «Saving setup for next time») y al terminar tenía `core_ready: true`, `up_to_date: true`, `pending: []`; (2) la siguiente abrió en **≈ 6 s** (`session_mode: resume-cached`, «Setup script cached from previous run»;
  el runner tardó ≈ 4 s en arrancar Claude Code) con `up_to_date: true`, `pending: []`, nada instalándose en segundo plano, Rojo 7.8.1 / Lune 0.11.2 / StyLua 2.7.0 / selene 0.33.0 y el modelo de voz presentes, y
  `engine verify --no-ensure --only roblox-vendor engine-bootstrap` dio 6 comprobaciones, 0 fallidas, 0 omitidas. Ninguna de las dos tuvo líneas `[agent-proxy]` ni `Could not resolve host`. Antes de este cambio el núcleo tardaba
  177 s dentro del chat y 394–410 s construyendo el caché, y rojo+lune+stylua+selene se compilaban en segundo plano en cada chat nuevo (entre ≈ 8 y 17 min). Lo único diferido que queda es `cargo`: solo corre si los binarios
  de la rama no se pueden usar en esa máquina (otra plataforma o glibc < 2.39). Si un chat nuevo no dice «Setup script cached from previous run» / «Restored saved setup» en su registro de arranque, el caché no se usó (se está
  construyendo, venció o cambió el script o los hosts) y ese primer chat tarda ≈ 1,5 min en abrir (medido). Detalle en `SYSTEM_ARCHITECTURE.md` → Persistencia.
- **Rojo, Lune, StyLua y selene viajan ya compilados dentro de la rama** (excepción pedida por el usuario a «no commitear binarios»; es la única carpeta con binarios). `engine/vendor/roblox-tools/roblox-tools-linux-x86_64.tar.xz`
  (12,4 MiB; Rojo 7.8.1, Lune 0.11.2, StyLua 2.7.0 con Luau, selene 0.33.0; MPL-2.0; SHA-256 fijado en `versions.lock.json`, `SHA256SUMS` y `PROVENANCE.json`). El paso `roblox` de `bootstrap.sh` verifica el SHA-256, extrae a
  `/opt/kernel-engine/cargo/bin` y corre `--version` de cada uno (1–2 s medidos en la nube); es un paso blando: si falla, `cargo` los compila como antes (≈ 8–17 min, en segundo plano). **Límites:** solo Linux x86_64 con glibc ≥ 2.39
  (Rojo y Lune piden 2.39; StyLua y selene, 2.34); sin `strip` (con símbolos, por legibilidad de los errores); **cada versión nueva suma ≈ 13 MB al historial de git** (actualizar poco); aviso de redistribución y texto de la
  MPL-2.0 en la misma carpeta. `engine verify --only roblox-vendor` extrae el archivo de verdad y trae 5 controles negativos (archivo adulterado, programas que mienten la versión, otra plataforma, archivo ausente, el control del control) y
  5 mutantes del paso `roblox`.
- **Chat nuevo en `audios-motor-kernel` sin elegir la rama.** El script del entorno quedó endurecido (aprobado por el usuario el 2026-12-22; el texto completo está en `SYSTEM_ARCHITECTURE.md`): si en el checkout no existe
  `Audios/engine/bootstrap.sh` (una rama sin motor, p. ej. `main` mientras no se fusione la rama) **avisa y sale con código 0** en vez de fallar; si `bootstrap.sh` falla, avisa y también sale con 0 (el hook de inicio completa lo que
  falte). Las tres rutas se probaron localmente con un `bootstrap.sh` de mentira (sin carpeta, uno que falla, uno que anda: código de salida 0 en las tres, también con `bash -e`); en la nube solo corrió la ruta con motor (las dos
  mediciones de arranque en frío). Lo que el script no puede arreglar: en una rama sin `engine/` el chat no trae `CLAUDE.md` ni el comando `engine/bin/engine` aunque `/opt/kernel-engine` esté en el caché. Salida definitiva:
  fusionar la rama a `main` (el PR lo abro a pedido del usuario; lo fusiona la persona).
- **Resultado medido en ese entorno (2026-12-22, `engine verify` completo en un clon limpio, ≈ 19,5 min): 40 comprobaciones, 0 fallidas, 2 omitidas, no falladas:** ElevenLabs real (sin clave: se pide con
  `request_credential`) y la síntesis real de `edge-tts` (`ClientConnectorDNSError: Cannot connect to host speech.platform.bing.com:443`; ese servicio habla por `wss://` y aiohttp solo usa
  `WSS_PROXY`, no `HTTPS_PROXY`, así que ni pasa por el proxy). Un fallo de conexión se omite con el host a la vista; un fallo del servicio, de TLS o del código sigue siendo fallo, y hay un
  control negativo con excepciones reales de aiohttp. Material Maker se clonó bien ahí (`github.com` está en la lista de hosts).
- **Última corrida completa de `engine verify` (2026-12-23 00:13 UTC, en la máquina de desarrollo de esta sesión y no en el entorno de la nube; ≈ 24 min con otras tareas en paralelo): 47 comprobaciones, 0 fallidas,
  1 omitida** (ElevenLabs real: no hay clave). Ahí la síntesis real de `edge-tts` sí conectó (en el entorno `audios-motor-kernel` sigue omitida, por lo de arriba). Incluye `roblox-vendor` (los binarios de la rama,
  con su SHA-256) y la suite rápida de Kernel (625 pasaron, 1 omitida con su motivo). Detalle y evidencia: `engine/docs/QA_REPORT.md` y `engine/QA/evidence/`. Después del resumen, las bibliotecas de CAD (OpenCascade,
  módulo `nanocct`) imprimen avisos «nanobind: leaked …» al cerrar el intérprete: es ruido de esa biblioteca al salir, no una fila del informe.

## Herramientas
- **Material Maker** necesita Vulkan (shaders de cómputo): corre con lavapipe bajo Xvfb. Tenía una carrera upstream (el `RenderingDevice` se crea en un hilo mientras la exportación ya empezó → mapas de normales planos); se corrige con el parche local `engine/patches/material-maker/0001-wait-rendering-device.patch`. Su instalación es **opcional** en `bootstrap.sh`.
- **`xvfb-run` dejaba un servidor Xvfb huérfano por cada corrida de `engine verify` (corregido).** Lo causaba el cierre del servidor MCP de Godot (`terminate()` mataba solo al envoltorio `xvfb-run`, no al servidor de pantalla que lanzó) y, en teoría, cualquier plazo vencido de `subprocess.run`. Se encontró contando procesos después de una corrida completa (4 servidores sueltos tras 4 corridas); ahora `env.run`, el cliente MCP y el lanzador de Godot de Kernel corren en su propio grupo de procesos y lo detienen entero (SIGTERM, 3 s de gracia, SIGKILL). Comprobación `godot` «xvfb-run no deja servidores Xvfb huérfanos…» (con control negativo: el método anterior SÍ los deja) y `kernel/tests/test_godot_run.py`. Un `SIGKILL` directo a Xvfb sigue dejando su candado `/tmp/.X<n>-lock` y su socket (los borra el propio servidor solo con SIGTERM): la primera versión de la corrección esperaba solo al líder del grupo y mataba a Xvfb en pleno cierre, lo que se vio contando candados después de una corrida completa y se corrigió esperando a todo el grupo. Medido después de la corrección: tras una corrida completa de `engine verify` quedan 0 servidores Xvfb, 0 candados, 0 sockets y 0 carpetas temporales de xvfb-run (antes: un servidor por corrida).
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
- **Pintura de Kernel, medida en un recorrido real con referencias del navegador** (ejecutable de Linux, 22 dic 2026; 4 óleos del Cleveland Museum of Art y 3 imágenes de OpenGameArt traídas desde la pestaña Investigación y por enlace):
  «un caballero con capa roja y espada en un bosque de noche» sale **reconocible (figura, capa, espada, bosque, noche) pero con aspecto de muñeco y paleta apagada** con el estilo pictórico (59 s a 256 px, sin GPU); con el estilo de píxel sale un caballero limpio en 0,9 s.
  Repintar una referencia con su propio estilo: óleo (Florencia, Thomas Cole) SSIM 0,856, PSNR 31,1 dB, bordes F1 0,95, distancia de color 0,045, 14 248 trazos; píxel (OpenGameArt) SSIM 0,769, PSNR 17,3 dB, bordes F1 0,93 y
  **distancia de color 0,452 (mala)**: el estilo trae una sola paleta de 10 colores para sus 3 imágenes, no la de cada una. Son métricas, no un juicio de calidad: hay que mirar las imágenes (las capturas del recorrido se entregaron en el chat).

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
- **Cámara y escenario (corregido y medido):** el recorrido real mostró que, al acercarse a un árbol, la cámara en tercera persona quedaba pegada a su copa y un cartel gigante tapaba el cuadro y al personaje (el colisionador de los árboles es solo el tronco).
  Ahora árboles, rocas y matas (mallas del 3D y carteles del híbrido) se «puntean» —descartan píxeles con una trama fija, sin transparencia— entre 1,5 y 4,5 m de la cámara. `--probe` lo mide con el motor y dibujo real (cerca desaparece, lejos se ve y un control sin desvanecido
  se ve; con controles negativos que lo rompen en el sombreador y en el material). **Límite:** actúa por distancia a la cámara, no por «lo que tapa al personaje»: un árbol a 5 m todavía puede taparlo un momento.
- **Tiempos de «Producir todo» medidos** (4 vCPU, sin GPU, recorrido real): Roblox 61 s; Godot 2D con exportación a Linux y Windows 148 s; Godot 3D 89 s; híbrido con exportación web 509 s (la web es lo más lento).
- **Arte 3D:** los personajes son primitivas (la capa del héroe es una caja); la nube del híbrido es una aproximación; el arte del híbrido es pintura a mano sobre una base 3D simple, no modelado. La interfaz está pensada en horizontal (el preset de Android la fuerza); en vertical, en un navegador de teléfono, queda chica.
- **Plantilla común, dos modos:** los scripts compartidos se compilan en 2D y en 3D; nombrar una clase de un solo modo (o `preload` de `p2d/`/`p3d/`) rompe el otro. Un script que no compila antes dejaba `--unittest` colgado 5 min; ahora `main.gd` sale con código 3 en menos de un segundo (y hay prueba estática y con el motor).

## La aplicación Kernel: entrega y plataformas (`kernel/packaging/`)
- **Dónde se verificó cada sistema:** en máquinas de GitHub Actions, no en computadoras de personas: `windows-2022`, `ubuntu-24.04`, `macos-15` (Apple Silicon) y, para Android, un contenedor `termux/termux-docker` x86_64. Lo que
  se probó en cada compilación (el archivo se extrae y corre, la prueba de humo con comparación contra el código fuente, la interfaz en Chromium, las pruebas unitarias en Windows) queda en las notas de la publicación `kernel-latest` y
  se resume, con cifras, en `kernel/packaging/README.md`. Un sistema que no pasa **no se adjunta**.
- **Sin firma de código.** Windows (SmartScreen), macOS (Gatekeeper) y algunos antivirus van a avisar; firmar exige un certificado de la persona (no se genera ni se incluye). `LEEME_PRIMERO.txt`, dentro de cada archivo, explica cómo seguir.
- **macOS:** solo Apple Silicon con macOS 14 o más nuevo (es lo que piden las bibliotecas numéricas que lleva dentro: mínimo medido en los encabezados Mach-O del paquete = 14.0; el resto, 11.0). Las Mac con Intel no están cubiertas.
- **Android:** no hay APK. Kernel usa SciPy en ≈ 20 lugares y Chaquopy (lo que corre Python dentro de un APK) no trae una rueda de SciPy para Python 3.12/3.13. La app corre en Termux con la interfaz en el navegador y se instala como
  app web (PWA). Termux se probó en un contenedor Linux x86_64 (Python 3.14, NumPy 2.5, SciPy 1.18, Pillow 13): **no en un teléfono real (ARM)**, y ahí no se probó la interfaz, la instalación de la PWA ni «Compartir → Kernel»
  (el endpoint `/share` y el service worker sí, con el navegador de escritorio).
- **Pruebas unitarias en Windows:** informativas (no frenan la publicación). Última medida: 621 pruebas, 0 fallas, 16 omitidas con su motivo declarado (grupos de procesos POSIX, `xvfb`, PyTorch ausente, programas de prueba que son scripts de shell).
  Antes de arreglar lo que mostró la primera corrida real en Windows fallaban 24 (rutas con `\` en los manifiestos, carpetas temporales de `git` de solo lectura, nombres reservados, direcciones como `127.1`, etc.).
- **Investigación en fuentes abiertas:** Cleveland y el Art Institute of Chicago contestan. **Openverse y Wikimedia Commons prohíben en su `robots.txt` las consultas automáticas a sus API** (Openverse: `/v1/images/`; Wikimedia: `/w/`)
  y Kernel trata el `robots.txt` como obligatorio: la pestaña Investigación lo dice con palabras (por fuente, sin ocultar lo que sí se encontró) y la salida es pegar el enlace de la obra en «Agregar desde un enlace». Lo agregado por
  enlace queda con licencia **«sin verificar»**: Kernel no la lee de la página, la declara la persona.
- **Enlaces (referencias desde el navegador):** el filtro de direcciones internas (`localhost`, redes privadas, formas raras de IPv4 como `127.1`, `2130706433`, `0x7f000001`) resuelve el nombre y revisa todas sus direcciones, pero la
  conexión vuelve a resolverlo: un DNS malicioso que cambie su respuesta entre las dos consultas («DNS rebinding») podría esquivarlo. El riesgo es bajo en una app local (es un GET y se descarta lo que no sea una imagen válida), pero
  **no está mitigado** (haría falta conectar a la dirección ya revisada).
