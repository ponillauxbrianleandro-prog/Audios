# INSTALL_LOG — cómo se ensambló y cómo se usa cada herramienta

> Generado por `engine manifests` desde `manifest/TOOL_MANIFEST.json`. Receta reproducible: `engine/bootstrap.sh` (versiones y SHA-256 en `engine/versions.lock.json`).

| Herramienta | Estado | Versión | Licencia | Rol | Notas (cómo se instaló / se usa / límites) |
|---|---|---|---|---|---|
| audio-qa | verified |  |  | AUDIO_QA_ENGINE | Análisis numérico real; sin escucha perceptiva. |
| blender | verified | 4.5.18 LTS | GPL-2.0-or-later (herramienta, proceso aparte) | Producción 3D headless | SHA-256 verificado contra blender.org. |
| cad | verified |  | Apache-2.0 | CAD paramétrico (build123d o CadQuery) | Elegido sobre CadQuery (menos dependencias: sin VTK). Verificado con volumen analítico exacto. |
| edge-tts | verified | 7.4.2 | LGPL-3.0-only AND MIT (metadatos del paquete); se usa como biblioteca instalada por pip, sin modificarla | Voz de respaldo (ya usada en el repo) | El nombre del contexto SSL cambió (SSL_CTX en 7.4.2; el script del episodio 002 usa _SSL_CTX y fallaría con esta versión: aviso aparte). |
| engine-bootstrap | verified |  | propia | Instalación reproducible en dos fases: núcleo en paralelo (entra en el caché del entorno de la nube) + pasos diferidos (cargo, whisper) en segundo plano o al usarlos | Planificador con dependencias y --jobs; perfiles núcleo / --all; installed.json con `pending`; engine status/ensure/verify al tanto; install.ensure_step para quien necesita un paso diferido. Probado con pasos de mentira (dependencias, solapamiento, perfiles, fallos, repetición) y 8 mutantes del script, todos detectados. La medición real en la nube (tiempo del script de instalación y reutilización del caché) está en SYSTEM_ARCHITECTURE.md → Persistencia. |
| gdunit4 | verified | 7.0.0 | MIT | Pruebas automatizadas de Godot | v7.0.0 (master) declara Godot 4.7, 4.7.1 y 4.8.dev7; probar con 4.8-stable. |
| godot | verified | 4.8-stable | MIT | Motor principal (juego, render, Movie Maker, export) | Sin SHA oficial accesible (SUMS 403): pin por primera descarga HTTPS oficial (TOFU). Render por software: xvfb + opengl3 (llvmpipe). |
| godot-audio | verified |  | propia | Plantilla de buses de audio + ducking por sidechain + gestor |  |
| godot-export-templates | verified | 4.8.stable | MIT | Plantillas de exportación 4.8 | Subconjunto extraído: Linux/Windows x86_64, Web, Android (apk+source), macOS. Linux se ejecuta; Web corre en Chromium; Windows (PE) y Android (APK firmado) verificados SIN ejecutarse. iOS/visionOS no incluidos. SHA-256 de la descarga registrado (TOFU: godotengine.org no publica un SHA512-SUMS alcanzable). |
| godot-mcp-fulviuus | verified | 2.0.2 | MIT | MCP de Godot (principal elegido) | MIT + NOTICE (código vendored de tugcantopaloglu/godot-mcp, MIT, que extiende Coding-Solo/godot-mcp, MIT). Apunta a Godot 4.7: probar con 4.8. GODOT_MCP_ADVANCED=0 deja 28 herramientas. |
| kernel | verified | 0.1.0 | código propio (todos los derechos reservados hasta que la persona dueña decida otra); usa NumPy, SciPy y Pillow (BSD-3-Clause), Starlette y Uvicorn (BSD-3-Clause) | IA local de estilos (pinceles, píxeles, 3D) + aplicación: servidor, interfaz web, CLI, MCP + exportadores de juegos (Roblox/Rojo y Godot 2D/3D/híbrido) | Vive en kernel/ (guía para actualizarlo sin perder datos: kernel/CLAUDE_DEV.md; empaquetado: kernel/packaging/README.md). La batería de `engine verify --only kernel` es larga (≈15 min): suite rápida, rueda en un entorno limpio y un juego de Godot 2D con el motor real. NO verificado acá: Windows, macOS, Android/Termux, GPU real. |
| lune | verified | 0.11.2 | MPL-2.0 (crates.io) | Runtime Luau independiente: lee lugares .rbxl y ejecuta pruebas de scripts con simulación | Instalado con cargo. roblox.deserializePlace lee el binario construido por Rojo; luau.load con environment simulado prueba scripts de servidor fuera de Roblox. Es una simulación, no Roblox. |
| material-maker | verified | 1.8-dev @8ab66fa760e2 | MIT | Texturas procedurales (CLI headless) | Usa shaders de cómputo: NO corre con GL Compatibility; necesita Vulkan (aquí lavapipe por software, ~3 s por material de 256 px). Copia fija en /opt/kernel-engine/material-maker (commit 8ab66fa7). Requiere el parche local engine/patches/material-maker/0001-wait-rendering-device.patch (carrera upstream: el RenderingDevice se crea en un hilo y la exportación CLI arranca antes; sin el parche 5 de 6 corridas daban normales planas). Con el parche: 8/8 corridas idénticas y 3 repeticiones byte a byte en el check. |
| music-procedural | verified |  | código propio (sin muestras ni modelos de terceros) | Música de juego en bucle (línea base procedural, sin modelos) | 5 estilos (adventure, calm, tension, battle, chiptune): progresión de acordes, bajo, arpegio, melodía y batería sintetizadas; determinista por semilla; bucle sin costura (cola plegada sobre el inicio: error −62.8 dB vs −22.4 dB sin plegar). Verificado con AUDIO_QA (perfil music), pertenencia a la escala, periodicidad en el tempo y controles negativos. NO se evaluó la escucha: la calidad musical percibida la juzga una persona. |
| performance-engine | verified |  | código propio sobre Godot (MIT) | Rendimiento: ms/cuadro, draw calls, primitivas, memoria por perfil LOW/MEDIUM/HIGH/CINEMATIC; presupuestos | Monitor inyectado por override.cfg temporal (no modifica el proyecto). Cifras de ESTA VM con render por software (llvmpipe): línea base comparativa, no requisitos de hardware. CINEMATIC/LOW ≈ 6.6x con 10 copias; 1→36 copias: primitivas ×51, draw calls ×41. Presupuestos de diseño orientativos (no medidos en hardware real). |
| pytorch | verified | 2.16.0+cpu | BSD-3-Clause (PyTorch). La rueda agrega componentes de terceros: License-Expression del paquete = Apache-2.0 AND Apache-2.0 WITH LLVM-exception AND BSD-2-Clause AND BSD-3-Clause AND BSL-1.0 AND ISC AND MIT AND Zlib | Entrenamiento CPU | Solo para ENTRENAR la red de estilo de Kernel (StyleNet) y sus pruebas lentas: pintar, ajustar estilos y armar juegos funcionan sin él (el paquete ejecutable de Kernel no lo lleva). La rueda +cpu sale del índice de PyTorch (en PyPI hay la de CUDA, varios GB). El paso `torch` de bootstrap.sh la baja DIRECTO de download.pytorch.org con el SHA-256 de versions.lock.json (el índice la entrega desde download-r2.pytorch.org, un host que el entorno restringido de la nube no dejaba pasar: así falló el primer arranque en frío) y el resto de engine/requirements.torch.txt sale de PyPI. |
| retopo | verified |  | GPL (parte de Blender, proceso aparte) | Retopología (Instant Meshes vs Quadriflow) | Instant Meshes diferido: exige compilar con GUI/OpenGL y no aporta frente a Quadriflow para este flujo. |
| rojo | verified | 7.8.1 | MPL-2.0 (crates.io) | Construye proyectos Roblox (.rbxl/.rbxlx) desde archivos .luau | Instalado con cargo (--locked). Probado: build binario y XML de la plantilla, error con $path inexistente. No sincroniza con Studio (no hay Studio en Linux). |
| rojo-lune | verified |  |  |  |  |
| selene | verified | 0.33.0 | MPL-2.0 (Cargo.toml) | Linter Luau/Lua | cargo install --locked. `selene generate-roblox-std` falla aquí (su cliente TLS no usa la CA del proxy, y no se desactiva la verificación): se usa un estándar mínimo propio roblox_min.yml (base luau + globales de Roblox como 'any'). Detecta variables sin usar y globales inexistentes (control negativo). |
| sfx-procedural | verified |  | propia | SFX y ambientes procedurales |  |
| stylua | verified | 2.7.0 | MPL-2.0 (Cargo.toml) | Formateador Luau | cargo install --locked --features luau. Control negativo: detecta código mal formateado. |
| timestop-cinematic | verified |  | propia (código); sin modelos ni muestras de terceros | Cinemática estilizada (Blender→GLB→Godot): personajes con rig, escena «tiempo detenido», cámara, FX, clip y pista sonora procedural | Render por software (lavapipe): números de esta VM, no requisitos. Las pruebas miden estructura/tiempo/determinismo; la calidad artística se juzga mirando evidencia (engine/QA/evidence/engine-t1/). |
| trimesh | verified | 5.2.5 | MIT | Validación de mallas | OJO: Trimesh.split() rellena agujeros (da falsos positivos de estanqueidad); el motor usa su propio análisis de aristas dirigidas (blender.shell_stats). |
| ucupaint | verified | 3.0.2 | GPL-3.0-or-later | Pintura por capas en Blender | Blender >= 4.2.0, sin máximo. Se usa como proceso/add-on aparte. |
| visual-inspect | verified |  | código propio sobre Godot (MIT), NumPy/SciPy/scikit-image (BSD) | Inspección visual: vistas múltiples (belleza/arcilla/silueta/normales), IoU, SSIM, bordes, ΔE | Cámara ortogonal: izquierda = espejo exacto de derecha (IoU 0.989 en el personaje demo); frente≠lado (0.50) como control. Métricas validadas con señales conocidas (idéntica, desplazada, teñida). Una métrica no sustituye mirar la hoja de vistas; foreground_mask espera fondo uniforme. |
| voice-profiles | verified |  | propia | Perfiles de voz persistentes (JSON + esquema) |  |
| android-sdk-minimal | tested |  | Apache-2.0 (paquetes de Ubuntu) | Firma/alineado de APK sin el SDK oficial | apksigner y zipalign de Ubuntu + estructura mínima de SDK falsa + keystore de depuración local. Suficiente para APK de depuración. NO sirve para AAB/Play Store (requiere Gradle + SDK oficial: aceptar la licencia del SDK de Android es decisión del usuario). |
| elevenlabs | tested |  | Servicio comercial de terceros: términos del proveedor; el cliente es código propio (requests, Apache-2.0) | Voces originales (proveedor elegido) | Cliente y perfiles listos; probado SOLO contra un servidor local simulado. La API real queda sin verificar hasta recibir ELEVENLABS_API_KEY y voice_id. |
| faster-whisper | tested | 1.2.1 | MIT (código y modelo Systran/faster-whisper-small) | ASR local para ida y vuelta de inteligibilidad (QA) | Solo como medición objetiva (WER); no evalúa naturalidad. Decodificación propia: se evita PyAV (versión incompatible). |
| lavapipe | tested | Mesa 25.2.8 / Vulkan 1.4.318 | MIT (Mesa) | Vulkan por software (mesa-vulkan-drivers) para Forward+ y Material Maker | apt: mesa-vulkan-drivers libvulkan1 vulkan-tools. Godot Forward+ por software ~11 s para 6 cuadros de 800x600 (frente a 0,8 s en GL Compatibility). |
| numpy | tested |  | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 |  |  |
| scikit-image | tested |  | BSD-3-Clause (texto de LICENSE del paquete) | Imagen | Usado y verificado de hecho por visual-inspect (SSIM, bordes, CIELAB). |
| scipy | tested |  | BSD-3-Clause (texto de LICENSE del paquete) | Ciencia numérica | Usado y verificado de hecho por AUDIO_QA, SFX, música, métricas visuales. |
| xvfb-mesa | tested |  | X11/MIT (Xvfb) y MIT (Mesa); paquetes de apt, uso como procesos del sistema | Pantalla virtual + OpenGL por software | Requiere en apt: libegl1 libegl-mesa0 libopengl0 (Blender aborta sin libEGL), mesa-vulkan-drivers libvulkan1 (Forward+). |
| ffmpeg | installed | 6.1.1 | GPL (la compilación de Ubuntu usa --enable-gpl); se invoca solo como proceso externo, sin enlazar ni redistribuir | Video/audio | Del sistema. |
| opencv | installed |  | Apache-2.0 (rueda opencv-python-headless 5.1.0.95; la rueda incluye FFmpeg bajo LGPL) | Visión clásica | opencv-python-headless en el venv del motor. Kernel lo usa de forma opcional (contornos en pixel art, segmentación y forma) y sus pruebas lo ejercitan cuando está; no tiene comprobación propia en `engine verify`. |
| stable-audio-open-small | blocked |  | Stability AI Community License | SFX/ambiente | Con puerta en Hugging Face: requiere token y aceptación de licencia del usuario. Ver AUDIO_MODELS_AUDIT.md. |
| ace-step-1.5 | deferred |  | MIT (tarjeta del modelo) | Música original | Ver engine/docs/AUDIO_MODELS_AUDIT.md: ≈10 GB, sin GPU no se probó. |
| aim | deferred |  |  | Seguimiento visual |  |
| blender-mcp-ahujasid | deferred |  | GPL (archivo LICENSE de 674 líneas) | MCP de Blender (alternativa) | Copyleft: solo como herramienta aparte; no se vendoriza. |
| colmap | deferred |  |  | SfM/MVS | Denso requiere CUDA. |
| cvat | deferred |  |  | Anotación | Requiere daemon de Docker (no disponible). |
| dialogue-manager | deferred |  |  | Diálogo ramificado | Decisión de diseño sin instalar ni probar: complemento GDScript (MIT) para diálogos; ninguna de las pruebas T1–T3 lo necesita. Se integrará (con prueba GdUnit4) cuando un juego generado requiera diálogos ramificados. |
| dinov2 | deferred |  |  | Profesor visual opcional | Descarga bajo demanda tras verificar licencia de pesos. |
| dvc | deferred |  |  | Versionado de datos | Manifiestos hash propios. |
| fiftyone | deferred |  |  | Inspección de datasets |  |
| florence-2 | deferred |  |  | Visión-lenguaje |  |
| godot-mcp-slangwald | deferred |  | MIT | MCP de Godot (alternativa) | Python, apunta a Godot 4.6, editor+juego por TCP. Comparado por README. |
| godot-mcp-sods2 | deferred |  | MIT | MCP de Godot (alternativa) | 84 herramientas, Node, integración con editor en vivo. Comparado por README. |
| grounding-dino | deferred |  |  | Detección por texto |  |
| krita | deferred |  |  | Ilustración | Sin API de trazos automatizable; el motor de pinceles propio de Kernel cubre el caso. |
| ldtk | deferred |  |  | Niveles (LDtk) | Decisión de diseño sin instalar ni probar: editor de niveles con interfaz gráfica; Kernel genera sus propios niveles en JSON/escenas. Se evaluará solo si un juego necesita importar niveles externos. |
| limboai | deferred |  |  | Árboles de comportamiento / máquinas de estado | Decisión de diseño sin instalar ni probar: extensión nativa (MIT) con binarios por plataforma: las versiones compiladas viven en releases de GitHub (403 desde aquí) y compilarla es costoso. Las plantillas del motor usan máquinas de estados en GDScript. |
| llama-cpp | deferred |  |  | LLM local opcional | Sin modelo por defecto. |
| mlflow | deferred |  |  | Seguimiento de experimentos | Tracker propio liviano (JSONL+SQLite) con exportador MLflow. |
| nerfstudio | deferred |  |  | Reconstrucción neuronal | CUDA. |
| open-clip | deferred |  |  | Imagen-texto opcional |  |
| open3d | deferred |  |  | Geometría 3D |  |
| openscad | deferred |  |  | CSG por script |  |
| paddleocr | deferred |  |  | OCR |  |
| pixelorama | deferred |  |  | Editor de pixel-art (Godot) | Decisión de diseño sin instalar ni probar: aplicación de pixel art con interfaz gráfica sin API de automatización fiable; Kernel usa su propio motor de pinceles de píxel. |
| sam2 | deferred |  |  | Segmentación opcional |  |
| sverchok | deferred |  |  | Nodos procedurales en Blender | Sin valor en headless. |
| tiled | deferred |  |  | Niveles (Tiled) | Decisión de diseño sin instalar ni probar: editor de mapas con interfaz gráfica; Godot ya importa TileMap por código. Sin necesidad en T1–T3. |
| accelerate | rejected |  |  | Entrenamiento distribuido | Innecesario en CPU; entrenador propio. |
| aseprite | rejected |  |  | Editor de pixel-art | EULA: binarios no redistribuibles; se usa Pixelorama/LibreSprite o el pintor propio de Kernel. |
| blender-mcp-tamerkarakan | rejected |  | NONE | MCP de Blender (candidato) | README: 'No formal release license has been selected yet.' Experimental, v0.1.0. No se integra ni redistribuye; la capa Python headless propia es la vía principal. |
| crm | rejected |  |  | Imagen a 3D |  |
| godot-mcp-orebron | rejected |  | NONE | MCP de Godot (candidato inicial) | El módulo (commit ff65bf18f128, 2026-12-10) no trae LICENSE ni la menciona en el README: todos los derechos reservados. No se integra ni redistribuye. |
| hunyuan3d-2.1 | rejected |  |  | Imagen a 3D | Generativo, requiere GPU; licencia Tencent Community con restricciones territoriales. |
| libresprite | rejected |  |  | Editor de pixel-art | Decisión de diseño sin instalar ni probar: editor gráfico GPL sin API para generar arte por programa; no encaja con la automatización. El pintor de píxeles de Kernel lo reemplaza. |
| lightning | rejected |  |  | Bucles de entrenamiento | Entrenador propio: menos dependencias, portable a Android. |
| stable-fast-3d | rejected |  |  | Imagen a 3D | Generativo; pesos con licencia comunitaria de Stability. |
| tripo-sr | rejected |  |  | Imagen a 3D | Generativo y sin GPU; contradice la regla de arte sin IA generativa. |
| zero123plus | rejected |  |  | Multivista generativa |  |
