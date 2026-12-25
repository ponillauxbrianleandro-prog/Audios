# Kernel — guía para Claude (desarrollo y actualización)

Kernel es una IA **local y propia** (sin dependencias de Anthropic) que aprende estilos de arte de imágenes de referencia y los recrea con trazos de pincel,
píxeles y 3D. **No usa difusión ni GAN.** Se usa como aplicación (servidor local + interfaz web: PC, y Android como APK propio —`android/`— o con Termux), por línea de comandos o desde Claude por MCP.

Idioma con la persona: español rioplatense. Resultado **final**, no demo. Lo que no se probó se dice que no se probó.

## 1. Regla de oro: los datos de la persona no se tocan

Todo lo que la persona crea vive **fuera del código**, en `KERNEL_HOME` (por defecto `~/.kernel`):

```
~/.kernel/
  schema.json          {"schema_version": N}  ← versión del formato de estos datos
  settings.json        idioma, tema, red local, puerto, tope de subida…
  token                clave del modo red local (0600; NO viaja en las copias)
  kernel.sqlite        cola de trabajos (estado, avance, resultado, latido)
  datasets/<nombre>/   referencias numeradas por orden de llegada (dataset.sqlite + imágenes)
  capsules/<id>.json   estilos aprendidos («cápsulas»; el id sale del contenido)
  characters/<id>/     «Mis personajes»: character.json, refs/ (imágenes numeradas), cache/ (análisis), runs/<id>/ (resultados y procedimiento)
  projects/<id>/       project.json + outputs/
  models/  runs/       modelos entrenados y corridas de entrenamiento
  cache/ logs/         se pueden borrar sin perder nada
  backups/             copias previas a migraciones y lo «borrado» (nada se borra de verdad): capsulas-borradas/, proyectos-borrados/, personajes-borrados/, imagenes-quitadas/<dataset>-<n°>-<sha8>.png
```

**Antes de cambiar código que toque formatos de datos**, y siempre que actualices Kernel en una máquina con datos:

```bash
kernel backup                    # zip de tus datos (sin la clave de red local ni la caché)
kernel update --pull             # copia previa → git pull --ff-only → migraciones (en un proceso nuevo)
kernel migrate                   # idempotente; hace copia previa por su cuenta si hay algo que migrar
kernel restore COPIA.zip         # vuelca una copia SIN pisar nada de lo que ya existe
```

Por MCP: `kernel_backup`, `kernel_migrate` (no hay herramientas para borrar: eso lo decide la persona en la interfaz).

### Cambiar el formato de los datos (migraciones)

1. Subí `SCHEMA_VERSION` en `kernel_ai/__init__.py`.
2. Escribí la migración en `kernel_ai/core/schema.py` con `@migration(<versión_destino>)`: recibe la carpeta de datos, **solo agrega o transforma, nunca borra**
   datos de la persona, y tiene que ser idempotente.
3. `schema.ensure()` hace una copia completa en `backups/pre-migracion-…` antes de correrla y la **restaura** si la migración falla.
4. Si los datos son más nuevos que el código (`have > want`) no se toca nada y se pide actualizar Kernel.
5. Prueba obligatoria: crear datos con la versión vieja, migrar, comprobar que todo sigue ahí (ver `tests/test_core.py`).
6. Las cápsulas guardan su propia versión de formato: `StyleCapsule.from_text` rechaza lo que no entiende con un mensaje claro en vez de adivinar.

## 2. Empezar

```bash
cd kernel
/opt/kernel-engine/venv/bin/python -m pytest -q -m "not slow"     # el Python del motor trae starlette/uvicorn/torch (engine/requirements.lock.txt y requirements.torch.txt); el Python del sistema NO
/opt/kernel-engine/venv/bin/python -m kernel_ai.cli doctor        # qué puede hacer esta máquina (módulos, Godot, rojo/lune/stylua/selene)
/opt/kernel-engine/venv/bin/python -m kernel_ai.cli serve         # http://127.0.0.1:8765 (solo esta máquina)
```

- Núcleo mínimo (corre también en Termux): `numpy`, `pillow`, `scipy`. Opcionales: `[server]` starlette+uvicorn, `[ml]` torch (**solo para entrenar**; pintar e inferir funciona sin torch con pesos `.npz`),
  `[vision]` opencv + scikit-image, `[mesh]` trimesh.
- Rojo/Lune/StyLua/Selene están en `/opt/kernel-engine/cargo/bin` (no en el PATH por defecto). `ops.doctor` los busca ahí.
- Godot: `kernel_ai/game/godot.py::find()` (variable `KERNEL_GODOT`, `PATH`, `/opt/kernel-engine/godot/current/godot`, rutas típicas de macOS/Windows).
- Las pruebas usan `KERNEL_HOME` temporal (fixture `kernel_home` en `tests/conftest.py`): **nunca** tocan `~/.kernel`.

## 3. Mapa del código (`kernel/kernel_ai/`)

| Paquete | Qué hace |
|---|---|
| `core/` | rutas de datos, migraciones (`schema.py`), JSON atómico, `UserError`, geometría y RNG deterministas |
| `vision/` | paleta OKLab, segmentación clásica, luz, composición, líneas, textura, grilla de píxel-art, multivista |
| `semantic/` | parser es/en (`parser.parse`) → `AssetSpec`; «imagen 3», «la segunda»; constructores de personajes/objetos/entornos. `orders.py`: pedidos sobre un personaje en palabras (tipo, materiales y estados por parte, acción, hora, clima, «render de Blender», errores de tipeo) |
| `character/` | «Mis personajes» (ver 3.2): recorte, esqueleto, reconstrucción trazo por trazo, títere 2D, cuerpo y malla 3D, GLB, escenarios; `trainer.py` orquesta y `library.py` guarda |
| `nn/` | ejecutor ONNX propio en NumPy (`onnxlite.py`) y las dos redes de visión (U²-Netp: protagonista; MoveNet: puntos del cuerpo; Apache-2.0). Solo **miden**. Pesos en `models/` (no van al repo: `tools/fetch_models.py`, huella fijada) |
| `pro3d/` | render realista con Blender (solo PC, el Blender que esté instalado): `blender.py` lo lanza y compone; `blender_scene.bpy` corre dentro de Blender |
| `dataset/` | `Store`: referencias numeradas por llegada, pHash anti-duplicados, procedencia/licencia, splits sin fuga |
| `artistic/` | pinceles, pintor de trazos, línea, NPR, pixel-art (`pixelize` para escenas, `pixelize_image` para repintar una referencia), refinamiento, **cápsula de estilo** (`StyleCapsule`: fit/blend/to_text/from_text) |
| `render/` | SDF + constructores paramétricos (humanoides, criaturas, props) para escenas sin referencia |
| `learning/` | StyleNet (torch → pesos `.npz`, inferencia NumPy), datos sintéticos, tracker de corridas |
| `evaluation/` | métricas (SSIM, PSNR, ΔE, bordes…) y el **benchmark B0** (10 comprobaciones) |
| `game/` | `GameSpec`, juego Roblox «coleccionista» (plantilla Luau en `templates/`), exportador Rojo + `rojo.verify`. **Godot**: `godot_project.py` (entrada: `export_project` → 2D `platformer2d` o 3D/híbrido `explore3d`; `verify` = importar + pruebas unitarias + robot + calibración de color; `export`; `selftest_build` corre el ejecutable exportado), `godot3d.py` + `world3d.py` (isla, física y oráculo del 3D), `art.py` (sprites/tiles/fondos pintados con la cápsula), `levels.py` (2D), `synth.py` en `core/` (sonido procedural); plantillas GDScript en `templates/godot_game` (común + `p2d/`) y `templates/godot_game_3d` (`p3d/` + sombreadores) |
| `research/` | investigación en línea **sin descargar** (cliente cortés: robots.txt, 1 s entre pedidos, UA genérico) |
| `server/` | `workspace` (datos), `jobs` (cola SQLite + latido), `ops` (operaciones compartidas), `characters` (API de personajes), `platforms` (cuestionario), `app` (HTTP+SSE), `importer` (traer estilos de una carpeta o de una rama de git), `updates` (Buscar actualización: compara con `kernel-latest.json`) |
| `cli.py` · `mcp/server.py` · `service.py` | línea de comandos · MCP por stdio · arranque automático (systemd/launchd/Tareas/Termux:Boot) |

**Una sola implementación de cada operación** (`server/ops.py`): la interfaz web, la CLI y el MCP llaman a lo mismo. Si agregás una operación, agregala ahí y exponela en las tres.

### 3.1 Juegos de Godot (2D, 3D, híbrido): cómo se arma y cómo se prueba

- **Trabajo `godot_game`** (`ops.run_godot_game`): `dimension` (2d → `platformer2d`; 3d/hybrid → `explore3d`) sale del parámetro o de las respuestas de plataforma del proyecto; si falta **no se inventa** (falla con un mensaje claro; `produce` lo omite y lo dice).
  Escribe el proyecto en una carpeta de trabajo bajo `cache/`, lo verifica (si hay Godot), exporta los formatos pedidos y prueba el ejecutable de Linux, y deja en `outputs/` el zip del proyecto (sin `.godot/` ni `build/`) y un zip por formato exportado.
  `produce` exporta solo lo que una máquina Linux sin SDK puede armar de verdad (`GODOT_AUTO_EXPORTS`): steam → Linux+Windows; otra/web → web; escritorio → Linux+Windows; itch → web+Linux+Windows; Play Store → nada (el AAB necesita el SDK y la llave **de la persona**); macOS queda como preset.
- **Qué prueba cada cosa** (decirlo así, sin inflar): *importa* = Godot carga el proyecto sin errores; *pruebas unitarias* = fórmulas del generador == las del juego, textos es/en, guardado, datos; *robot* = un bot aprieta las mismas teclas que una persona y gana los niveles con la física real
  (más controles negativos: quieto, recto, sin saltar, perseguidor…); *probe* (3D) = el color y la luz que salen en pantalla frente a la paleta; *ejecutable exportado* = el robot gana el nivel 1 **desde el paquete exportado** (Linux). Windows/web se exportan pero **no se ejecutan acá**; macOS/Android quedan preparados.
  Nada de esto prueba que sea divertido, ni el equilibrio con personas, ni el rendimiento en una placa de video real (acá todo es dibujo por software: lavapipe/llvmpipe).
- **Color en el renderizador de compatibilidad de Godot 4.8** (verificado con experimentos y leyendo `drivers/gles3/shaders/scene.glsl`; no es una rareza del dibujo por software): `ALBEDO`/`EMISSION` que escribe un sombreador son **sRGB** (el motor los linealiza después);
  los colores de vértice, las texturas y los `source_color` **no** se convierten; el sol con sombras se dibuja en una pasada **aditiva ya en sRGB** y se suma a la pasada base (suma en espacio gamma) mientras que las luces puntuales suman en lineal.
  Por eso `toon.gdshader`/`terrain.gdshader` no linealizan `COLOR`, calculan la emisión en lineal y llevan `sun_gain` calibrado para la pasada aditiva. **Si tocás sombreadores o luces (`world.gd`: ambiental 0,56, sol 1,0 a −58°), corré `--probe`**:
  `godot_project.probe()` falla si el brillo en pantalla se sale de `PROBE_BOUNDS` y si el escenario (árboles, rocas, matas; mallas y carteles del híbrido) no se «puntea» cerca de la cámara (4 comprobaciones `escenario/…`); hay controles negativos con el motor que re-introducen los errores de color que ya tuvimos y rompen el desvanecido en el sombreador y en los dos materiales.
- **Una plantilla común, dos modos**: los scripts de `templates/godot_game/scripts/*.gd` se compilan en 2D **y** 3D. No pueden nombrar `class_name` de un solo modo ni hacer `preload` de `p2d/`/`p3d/`: usá `load()` (hay una prueba estática; el error real fue `Terrain3D` en `unit_tests.gd`,
  que dejaba la prueba unitaria 2D colgada 5 min). `main.gd::_start_tool` sale con código 3 y `KGAME_FATAL` si un script de prueba no compila.
- GDScript: las lambdas capturan por valor; poné tipos explícitos cuando el valor es Variant; `class_name` no puede chocar con clases nativas; tras agregar/renombrar un `class_name`, `godot --headless --import`.
- Pruebas: rápidas en `tests/test_godot_game.py` y `tests/test_godot_3d.py`; con el motor real (`-m slow`): importar/robot/probe/controles negativos, exportar y correr el ejecutable (con control negativo: paquete sin un nivel → falla),
  el trabajo completo por la API (`tests/test_server.py -k godot`) y el recorrido de la interfaz (`tests/test_ui.py -m slow`).

### 3.2 Mis personajes: entrenar, poses, 3D y escenarios

- **Recorrido** (`character/trainer.py`): analiza cada imagen (recorte `cutout.py`, esqueleto `rig.py`; todo corregible a mano) → **reconstruye desde cero** la principal con pinceladas anotadas (`reconstruct.py`, % de parecido medido) → arma el cuerpo (títere 2D `puppet.py`, o malla 3D `body3d.py`/`mesh3d.py` + GLB) →
  otra pose y expresión → animación; escenarios en `environment.py` (capas, cámara, hora y clima, meter un personaje). Cada sección guarda sus pasos (y sus trazos) para «Procedimiento».
- **Base compartida** (`kinship.py`): un personaje nuevo con proporciones parecidas a otro ya entrenado (diferencia media ≤ 0,09 en cabeza, torso+piernas, brazos, volumen y pantorrillas) reusa los puntos del esqueleto que corregiste en aquel y el grosor medido en su vista de costado; se avisa en el resultado. No reusa estilo (sale de cada imagen) y no es una red que se reentrena.
- **Límites que hay que decir:** repinta mirando la imagen (no la dibuja de memoria); las poses mueven partes de la imagen y lo tapado se estima (anda mejor con cuerpo entero y fondo limpio); el 3D sale de la silueta (con solo el frente, los costados quedan estimados); no entiende páginas web ni usa IA externa.
- **Blender (PC):** trabajo `blender_render` (`server/characters.py::run_blender`), botón en el resultado 3D, o «render» en el pedido. Calidades `rapida`/`normal`/`alta`; en 4 núcleos de CPU «normal» ≈ 3–4 min.
- **Pruebas:** `tests/test_characters.py`, `test_orders.py`, `test_pro3d.py` (con un «Blender» de mentira; el render de verdad es `-m slow`), recorrido de interfaz en `tests/ui/ui_check.mjs`. **Mirar las imágenes**: varios fallos (torso agujereado en fondos complejos, sombras dobles) solo se vieron mirando.

## 4. Cómo me conecto a Kernel (Claude)

```bash
claude mcp add kernel -- /opt/kernel-engine/venv/bin/python -m kernel_ai.mcp.server     # o:  kernel mcp
```

Herramientas `kernel_*`: `status`, `doctor`, `add_reference`, `list_references`, `fit_style`, `list_styles`, `get_style`, `export_style`, `import_style` (texto pegado, archivo, **carpeta** o **rama de git**), `blend_styles`,
`parse_request`, `paint`, `repaint`, `decompose`, `create_project`, `list_projects`, `get_project`, `platform_plan`, `generate_roblox_game`, `generate_godot_game`, `produce`,
`research_roblox`, `research_images`, `characters`, `character`, `character_create`, `character_add_image`, `character_train`, `character_render` (Blender), `parse_order`,
`job`, `list_jobs`, `cancel_job`, `backup`, `migrate`, `benchmark_b0`.
Lo lento corre en la cola de trabajos (compartida con la aplicación, que puede estar abierta a la vez: los trabajos «laten» y un proceso no da por muerto el trabajo del otro).
`kernel_paint`/`kernel_repaint` devuelven la imagen para **mirarla** — mirala siempre antes de decir que quedó bien.
stdout del MCP es solo protocolo; todo lo demás va a stderr.

## 5. Invariantes de seguridad (hay pruebas que los rompen a propósito: `tests/test_server.py`)

- Escucha **solo en 127.0.0.1**; el encabezado `Host` se valida (anti DNS-rebinding). `--lan` exige clave (Bearer / cookie `kernel_token` httponly+strict / `?token=` una vez).
- Los pedidos que cambian algo exigen `X-Kernel: 1` **y** origen igual al `Host`. `OPTIONS` → 405: no hay CORS, nunca.
- El cliente **nunca manda rutas**: solo nombres simples (`output_file` rechaza `/`, `..`, ocultos). Subidas y JSON con tope de tamaño.
- CSP estricta (`default-src 'self'`, sin `unsafe-inline`), `nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store`.
- Estilos solo por **JSON** (nada se ejecuta al importar). Nada se borra de verdad: estilos y proyectos van a `backups/`.
- **Traer estilos de una rama** (`server/importer.py`; `kernel capsule import --git URL --ref RAMA --path CARPETA`, la herramienta MCP `kernel_import_style` con `git_url`, el trabajo `capsule_import_git` y la tarjeta de Entrenamiento):
  solo repositorios **públicos** por `https` (sin usuario ni clave, solo el puerto 443, nada de máquinas locales/privadas ni nombres numéricos como `127.1`; la comprobación de DNS es razonable, no absoluta).
  `git fetch --depth 1` a un repositorio vacío y temporal, **sin checkout** (no corren ganchos, ni filtros, ni scripts; no se crea ningún archivo del repositorio en el disco), `git ls-tree`/`cat-file` solo de los archivos
  `*.kernel-style.txt|json` / `*.kernelstyle.txt` (tope de 200 archivos y 12 MB cada uno; enlaces simbólicos y submódulos se saltean); `http.followRedirects=false`; lo que falla en un archivo se lista y no frena los demás;
  la carpeta temporal se borra siempre. De una **carpeta** local se leen los mismos nombres (4 niveles, sin carpetas ocultas ni enlaces). Lo que entra se interpreta como JSON/bloque de texto con hash: nada se ejecuta.
- Los datos de la persona no salen de la máquina. La investigación solo **lee** fuentes abiertas con un User-Agent genérico (`KernelResearch/0.1 …`), sin datos de la persona.
- Claves (ElevenLabs, Hugging Face, Open Cloud): solo por `request_credential`, nunca en el chat ni en el repo.

## 6. Pruebas y evidencia

- `pytest -m "not slow"` es la suite diaria. `-m slow` agrega el ajuste real con refinamiento y la verificación con las herramientas reales de Roblox.
- **Interfaz en un navegador real**: `tests/test_ui.py` levanta el servidor de verdad (con red simulada para la investigación) y corre `tests/ui/ui_check.mjs` (Playwright, Node): ≈ 47 pasos en escritorio, celular (Pixel 7), pantalla sin conexión y pantalla de clave;
  falla ante cualquier error de consola, violación de CSP, página rota o pedido HTTP ≥ 400 que no se haya provocado a propósito, y mide accesibilidad (nombres, `alt`, ids únicos, puntos de referencia, objetivos táctiles ≥ 24 px).
  Se omite sola si no hay `node`/`playwright`. `KERNEL_UI_SHOTS=carpeta` conserva las capturas para mirarlas (hay que **mirarlas**: la prueba no juzga si algo quedó lindo).
- Las pruebas **estáticas** de la interfaz (`tests/test_ui_static.py`: claves es/en, construcciones peligrosas, CSP/manifiesto/iconos, contraste WCAG AA) corren sin navegador.
- **Controles negativos**: una prueba que no puede fallar no prueba nada. Las garantías de seguridad y de datos se comprobaron con **mutaciones** (romper una protección en una copia y ver que la suite lo detecta);
  el resultado está en `kernel/docs/MUTATIONS.md`.
- **B0** (`python -m kernel_ai.evaluation.b0 --mode quick|full`): 10 comprobaciones con criterios fijados antes de medir. Informe honesto en `kernel/docs/B0_REPORT.md` (incluye la corrida que falló y por qué).
- **Vista previa de un juego de Roblox** (`kernel/tools/game_preview.py JUEGO.zip --out carpeta`): `tests/dump_world.luau` corre el juego contra la simulación y vuelca cada pieza y luz; el motor (`engine/project-templates/partview`, Godot por software) las dibuja
  en 8 vistas (mundo aéreo, isla central, 4 zonas, niveles y galería de compañeros) y arma una hoja rotulada «NO es una captura de Roblox». Hay que **mirar la hoja** después de tocar colores, props o compañeros: dos de los errores
  visuales de T3 (islas cortadas por el borde, ojos enterrados en los compañeros grandes) no los vio ninguna prueba hasta que se miró la imagen. Las cámaras se calculan del propio volcado y se prueban con un proyector independiente
  (`tests/test_preview.py`, con mutaciones). Los volcados nuevos tienen que mantener `format: kernel-world-dump/1` (o subir la versión y el visor).
- **Empaquetado** (`kernel/packaging/`; qué se probó en cada plataforma: `packaging/README.md`): `bash packaging/build.sh PYTHON` arma el ejecutable (PyInstaller, en un entorno limpio) y lo prueba; `bash packaging/wheel_check.sh PYTHON --compare-source PYTHON` arma la rueda, la instala en un entorno nuevo y la prueba. Los dos terminan en `packaging/smoke.py`, que **trabaja de verdad** (agrega una referencia, aprende, pinta, arma un juego de Godot y uno de Roblox, levanta el servidor, prueba el segundo plano con `serve --daemon`/`stop`) y compara con el código fuente: la pintura tiene que salir idéntica byte a byte y los juegos con los mismos archivos (solo se ignoran los tiempos de pared anotados en `kernel_game.json` y `data/art.json`). **Si agregás un archivo que no es `.py`** (plantilla, interfaz, modelo) declaralo en `pyproject.toml` (`package-data`): el código fuente anda aunque a la rueda le falte el archivo, y esa diferencia solo la ve esta prueba.
- `engine verify --only kernel` (≈15 min, no entra en `--quick`) corre la suite rápida, la rueda en un entorno limpio y un juego de Godot 2D con el motor real; deja la evidencia en `engine/QA/evidence/kernel/`. `engine verify --only pytorch` mide PyTorch CPU (aprende, es reproducible, y con lr=0 no aprende).
- Verificado ≠ instalado: el estado de cada herramienta del motor lo fija solo `engine verify`.

## 7. Límites que hay que repetir cuando corresponda

- Sin GPU en esta VM: el entrenamiento es de escala chica (128 px, minutos). StyleNet se entrenó con escenas **sintéticas** del propio pintor; no demuestra generalización a arte real.
- Roblox Studio no corre en Linux: el juego se verifica con `rojo build` + pruebas en Lune con mocks + `stylua`/`selene`; la prueba final dentro de Studio es de la persona. Las vistas previas **no** son capturas de Roblox.
- **Dónde se verificó cada sistema** (detalle con cifras y el número de corrida: `packaging/README.md`): el flujo `.github/workflows/kernel.yml` corre en cada subida a la rama de trabajo y a `main`. Ejecutable de **Windows** (`windows-2022`), **Linux** (`ubuntu-24.04`) y **macOS** (`macos-15`, Apple Silicon: solo macOS 14 o más nuevo; Intel no está cubierto): se extrae, corre `smoke.py --compare-source` (48 comprobaciones) y la interfaz en Chromium (`tests/ui/ui_smoke.mjs`, 12 pasos, con capturas). La rueda se instala en un entorno limpio. **Termux** se prueba con el mismo `install-termux.sh` que se publica, dentro de un contenedor x86_64 (32 comprobaciones). Las pruebas unitarias también corren en Windows (informativas). Lo publicado queda en el pre-release `kernel-latest` (se renueva en cada compilación; solo se adjunta lo que pasó). **Nada se probó en una PC, una Mac o un teléfono de una persona**: son máquinas virtuales de GitHub (y un contenedor); sin firma de código (SmartScreen/Gatekeeper avisan); el **APK** (`android/`, Chaquopy con Python 3.10 porque SciPy solo existe ahí; ver `android/README.md`) se arma, se revisa por dentro (`packaging/apk_check.py`) y se prueba **en un emulador Android 14 x86_64** (pruebas instrumentadas de la app, API 33 comprobaciones e interfaz 12 pasos contra su servidor real; `android/ci/emulator-run.sh`), **no en un teléfono**, y solo se adjunta si pasa todo; la PWA de Termux y «Compartir → Kernel» desde Chrome no se probaron en Android. Los generadores de arranque automático (`kernel service`) de Windows y macOS están probados solo con su texto/estructura, no encendiendo el equipo.
- Exportar un AAB para Play Store necesita el SDK de Android y que **la persona** acepte sus licencias; la llave de firma es **de la persona** (los presets no llevan ninguna).
- Juegos de Godot: el robot prueba que los niveles se **pueden terminar** con la física real; no mide diversión, equilibrio con personas ni rendimiento en teléfonos o placas de video reales. El color y la luz del 3D se calibraron con dibujo por software (el diseño del renderizador de compatibilidad no depende del hardware, pero no se vio en una GPU).
- Traer estilos de una rama: solo repositorios públicos por https (no ssh ni repositorios privados: para esos, bajar el archivo y usar «Importar archivo»), hace falta `git` instalado, y detrás de un proxy de empresa que
  resuelve los nombres por su cuenta la comprobación de direcciones privadas la hace el proxy. Probado con repositorios locales reales en la suite y **una vez contra GitHub de verdad** (`engine/QA/evidence/kernel-import-git/`).
- Pinterest: sus condiciones y su `robots.txt` no permiten análisis automático; Kernel usa fuentes abiertas (Cleveland, Art Institute of Chicago, Openverse, Wikimedia) o imágenes que la persona le da.
