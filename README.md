# Audios

Repositorio para audios rioplatenses masculinos (`episodio-002-pinguinos/`) y varios trabajos más, independientes entre sí:

| Carpeta | Qué es |
|---|---|
| `engine/` | **Motor de producción creativa** para que Claude haga juegos, video y animación: Godot 4.8, Blender 4.5 LTS sin pantalla, materiales, QA de audio, rendimiento, inspección visual y Rojo/Lune para Roblox. Un solo comando: `engine/bin/engine`. |
| `kernel/` | **Kernel**: una IA local y propia (no depende de Anthropic ni de Claude) que aprende estilos de arte de imágenes de referencia y los recrea **con pinceladas, pinceles de píxel y 3D**. Sin difusión ni GAN. Aplicación para PC y Android, más línea de comandos y MCP. |
| `demo/` | Resultados de las pruebas finales de `engine/` y `kernel/` (abajo). |
| `extra/` | Guía visual y mundo 2D del canal «Extra» (`extra/README.md`; reglas propias en `extra/CLAUDE.md`). |
| `voice_ai/` | Síntesis de voz local con Qwen3-TTS (`voice_ai/README.md`). |
| `video_toolkit/` | Instalador de las skills de Remotion y del claude-code-video-toolkit (al final de este archivo). |

El `CLAUDE.md` de la raíz y todo lo que sigue valen para `engine/`, `kernel/` y `demo/`; `extra/`, `voice_ai/` y `video_toolkit/` tienen sus propias reglas.

## Estado (24/12/2026), sin maquillaje

* **Motor:** `engine/bin/engine verify` mide cada herramienta con evidencia. Última corrida completa (2026-12-23 00:13 UTC, ≈ 24 min): **47 comprobaciones, 0 fallidas, 1 omitida** (ElevenLabs real: no hay clave). Detalle por herramienta y evidencia: `engine/docs/QA_REPORT.md`. «Verificado» solo lo promueve ese comando.
* **Kernel (código):** la suite rápida son 692 pruebas: en CI (Linux, sin Node, PyTorch ni ffmpeg) 685 pasan, 7 se omiten (cada una declara su motivo) y ninguna falla, con Python 3.10 y 3.13 y también con las versiones viejas que lleva el APK (Python 3.10, NumPy 1.23.3, SciPy 1.8.1); las lentas de Godot 3D/híbrido pasaron con el motor real en la entrega anterior y no se repitieron con el cambio de Android. Los juegos de Godot (2D, 3D, híbrido) se prueban además con el motor real: importa, pasa sus pruebas unitarias, un robot los juega con la física real, y en 3D se mide el color y la luz que salen en pantalla y el desvanecido del escenario cerca de la cámara (todo con controles negativos que tienen que fallar). Las pruebas de mutación de `kernel/docs/MUTATIONS.md` son de la entrega anterior (78 de 79 daños detectados) y no se repitieron.
* **Kernel (la aplicación para PC y Android):** la arma y la prueba GitHub Actions en cada subida: Windows, Linux y macOS (Apple Silicon, macOS 14 o más nuevo) pasan 48/48 comprobaciones del programa ya extraído y 12/12 pasos de la interfaz en un navegador real; la rueda de Python se instala en un entorno limpio; el instalador de Android con Termux pasa 32/32 dentro de un contenedor x86_64; las 692 pruebas unitarias corren también en Windows (0 fallas, 19 omitidas con su motivo); y el **APK de Android** (`kernel-android.apk`: Chaquopy con Python 3.10, NumPy 1.23.3 y SciPy 1.8.1) se arma, se revisa por dentro (42/42: firma, las dos ABI, bibliotecas nativas, interfaz, permisos y «Compartir») y se prueba **dentro de un emulador de Android 14 (x86_64, con KVM) de GitHub**: 10/10 pruebas de la app (clave obligatoria, solo escucha en `127.0.0.1`, la interfaz carga en el WebView, compartir una imagen la agrega como referencia, descargas, respaldar y restaurar, cerrar y reabrir con el mismo puerto y la misma clave), 33/33 por la API (6 estilos, pintar, repintar, juegos de Godot 2D y de Roblox) y 12/12 pasos de la interfaz. Última corrida de la rama: [51496934990](https://github.com/ponillauxbrianleandro-prog/Audios/actions/runs/51496934990) sobre `731110c`, los 12 trabajos en verde y sin reintentos (el emulador repitió 10/10, 33/33 y 12/12; la anterior, sobre `f7eb54a`, dio lo mismo). En las corridas del PR el trabajo de macOS a veces no consigue máquina de GitHub y se cancela a los 15 minutos sin ejecutar nada: se reintenta ese trabajo (no se saltea ninguna prueba) y la corrida de la rama sí lo ejecuta. Capturas y medidas del emulador: `demo/kernel-app/android/`; cifras y enlaces: `kernel/packaging/README.md`. Todo eso corrió en máquinas virtuales de GitHub: **no se probó en la computadora ni en el teléfono de una persona**.
* **Lo que NO se pudo verificar:** una PC con Windows, una Mac (menos una con Intel) ni un teléfono Android de verdad (el APK corrió en un emulador x86_64: ahí se probó la app, la interfaz y «Compartir → Kernel», pero **no** en un Redmi real, con su procesador arm64, HyperOS ni su política de batería; las bibliotecas arm64 van dentro y se revisan, no se ejecutan); las firmas de código (por eso Windows y macOS avisan al abrir el programa; el APK lleva una llave de depuración **pública** del repositorio: permite actualizar encima de la versión anterior, no es una identidad; Play Protect puede avisar al instalarlo); Roblox Studio (en Linux no corre: el juego se verifica con `rojo build`, Lune, StyLua y Selene y con una simulación de Roblox); la exportación de Godot a Android y macOS; cualquier medición con GPU (no hay: los tiempos son una línea base por software) y la red neuronal de estilo con datos reales (se entrenó con datos sintéticos). **Calidad:** la pintura al óleo de Kernel sale reconocible pero con aspecto de muñeco (medidas y ejemplos en `engine/docs/KNOWN_ISSUES.md`, «Calidad»). Límites completos: `engine/docs/KNOWN_ISSUES.md`.

## Las tres pruebas finales

| Prueba | Dónde ver el resultado |
|---|---|
| **T1** — solo el motor: escena de «tiempo detenido» (Blender → Godot → ffmpeg) | `demo/timestop/` (imagen 1080p y clip de 8,6 s con sonido procedural); medidas en `engine/QA/evidence/engine-t1/` |
| **T2** — Kernel aprende un estilo al azar y lo aplica a un sujeto nuevo | `engine/QA/evidence/kernel-t2/T2_INFORME.md` (con las métricas buenas y las malas) |
| **T3** — Kernel investiga juegos de Roblox y arma uno original como proyecto Rojo | `demo/roblox-jardin-de-luz/` (`README.md` dice cómo abrirlo en Studio) |

Además: proyectos de Godot 2D/3D/híbrido generados por Kernel y probados con el motor en `demo/kernel-godot/` y `demo/kernel-godot-2d/`, y el recorrido de la app con referencias reales de internet (capturas del juego y medidas) en `demo/kernel-app/`.

## Descargar la app

El repositorio es público: la última compilación que pasó sus pruebas está en el pre-release fijo **[`kernel-latest`](https://github.com/ponillauxbrianleandro-prog/Audios/releases/tag/kernel-latest)** (se renueva en cada subida a la rama de trabajo y a `main`; sus notas dicen qué se probó y qué no en ESA compilación, y `SHA256SUMS.txt` trae la huella de cada archivo).

| Sistema | Archivo | Cómo abrirlo |
|---|---|---|
| Windows 10/11 (64 bits) | `kernel-windows-x64.zip` | Extraé el zip COMPLETO y abrí `kernel\kernel.exe` (doble clic). SmartScreen avisa porque no está firmado: «Más información → Ejecutar de todas formas». |
| Linux x86_64 | `kernel-linux-x64.tar.gz` | `tar -xzf kernel-linux-x64.tar.gz && ./kernel/kernel` |
| macOS 14+ (solo Apple Silicon) | `kernel-macos-arm64.tar.gz` | Descomprimir y `./kernel/kernel`; la primera vez: `xattr -dr com.apple.quarantine kernel` (Gatekeeper). |
| Android 10 o más nuevo (Redmi y otros) | `kernel-android.apk` | Bajalo con Chrome en el teléfono y abrilo: Android pide permitir «Instalar apps desconocidas» a Chrome (o a tu gestor de archivos) una sola vez; Play Protect puede avisar porque la app no viene de Play Store. Abrí «Kernel»: la primera vez Python se prepara (en el emulador tardó unos 4 s; en un teléfono real no se midió). En Xiaomi: Ajustes → Apps → Administrar apps → Kernel → Ahorro de batería → «Sin restricciones», y activá «Inicio automático». Para actualizar, instalá el APK nuevo encima: misma firma y número de versión mayor, así que Android debería conservar tus datos (esa actualización no se probó); antes podés usar «Respaldar mis datos» (en Ajustes), que los guarda en Descargas. |
| Android (alternativa con Termux) | `install-termux.sh` | En Termux: `pkg install -y curl && curl -fsSL https://github.com/ponillauxbrianleandro-prog/Audios/releases/download/kernel-latest/install-termux.sh \| bash`; después `kernel serve --open` y, en Chrome, «Instalar app». |
| Python (cualquier sistema) | `kernel_ai-0.1.0-py3-none-any.whl` | `pip install "kernel_ai-0.1.0-py3-none-any.whl[server]"` y `kernel serve --open` |

Cada archivo trae `LEEME_PRIMERO.txt` (avisos, primeros pasos, dónde quedan tus datos, cómo actualizar). Godot, Blender y Rojo **no** vienen dentro de la app: sin Godot, Kernel arma y exporta el proyecto del juego (un zip) pero no lo puede verificar ni exportar a ejecutables, y lo dice.
Para que una sesión de Claude te entregue los archivos: `python kernel/packaging/ship.py --dispatch` (dispara el flujo, espera, baja lo publicado, verifica cada SHA-256 y deja todo en una carpeta).

## Usar Kernel desde el código

```bash
pip install "./kernel[server]"      # núcleo + servidor (PyTorch solo hace falta para ENTRENAR la red de estilo)
kernel serve --open                 # http://127.0.0.1:8765, solo esta máquina; «Producción» y «Entrenamiento» en la interfaz
kernel doctor                       # qué puede hacer esta máquina
```

* Referencias desde el navegador: soltar o pegar imágenes, arrastrar una imagen desde otra pestaña, pegar su enlace («Agregar desde un enlace») o, en la pestaña Investigación, **«Agregar como referencia»** en cada obra encontrada (Cleveland y el Art Institute of Chicago contestan; Openverse y Wikimedia Commons prohíben las consultas automáticas en su `robots.txt` y Kernel lo respeta: ahí se pega el enlace de la obra, que queda con licencia «sin verificar»).
* Android: hay un **APK propio** (`kernel-android.apk`; probado en un emulador de Android 14, **no en un teléfono real**; no trae PyTorch, Godot, Rojo ni ffmpeg, y el diagnóstico de la app lo dice) y, como alternativa, Kernel en Termux con la interfaz en el navegador (la instalación se probó en un contenedor de Termux x86_64, **tampoco en un teléfono**).
* Tus datos viven en `~/.kernel/` (o `KERNEL_HOME`), fuera del código: actualizar Kernel no los toca (`kernel backup`, `kernel update`, `kernel migrate`).
* Los estilos aprendidos se comparten como archivos `*.kernel-style.txt` (botón «Exportar»); `kernel capsule import` los trae desde un archivo, una carpeta o una rama de git.
* Más: `kernel/README.md`, `kernel/packaging/README.md` (qué está verificado y qué no al empaquetar) y `kernel/CLAUDE_DEV.md` (cómo actualizarlo sin perder datos).

## Chats nuevos de Claude Code en la nube

El motor (Godot, Blender, Python, PyTorch) vive fuera del repo (`/opt/kernel-engine`) y se reconstruye con `engine/bootstrap.sh`. La única excepción pedida es `engine/vendor/roblox-tools/`: Rojo, Lune, StyLua y selene **ya compilados** (12,4 MiB, MPL-2.0, SHA-256 verificado al extraerlos; solo Linux x86_64 con glibc ≥ 2.39: en otra plataforma los compila `cargo`, entre 8 y 17 minutos). Para que un chat nuevo arranque con todo puesto:

1. Elegir el entorno personal **`audios-motor-kernel`** y una rama que traiga `engine/`: `claude/sweet-knuth-32qz5u`, o `main` una vez fusionado el PR (lo revisás y lo fusionás vos). Una rama sin `engine/` no trae el comando ni `CLAUDE.md`.
2. **Primera vez (arma el caché del entorno): 81–84 s** (medido en la nube: el script instala todo en paralelo, también las herramientas de Roblox —≈ 1 s— y el modelo de voz). **Los chats siguientes abren en ≈ 6 s** con `engine/bin/engine status` en `up_to_date: true`, sin nada pendiente en segundo plano. El host `us.gcp.cdn.hf.co` (modelo de voz) ya está permitido en el entorno.
3. El script de instalación del entorno **nunca falla**: si la rama no trae `engine/` (otra rama u otro repositorio) avisa y sale bien. Un chat que parte de una rama sin `engine/` (por ejemplo `main` antes de fusionar) no trae `engine/`, `kernel/` ni `CLAUDE.md`: con el caché vigente las herramientas están instaladas en `/opt/kernel-engine`, pero el chat no trae el comando que las maneja. Se arregla eligiendo la rama o fusionándola a `main`.
4. **Hooks de inicio** (`.claude/settings.json` registra los dos y corren en paralelo): `.claude/hooks/engine-ensure.sh` es el del motor (no bloquea; con todo al día termina en ≈ 0,1 s) y `.claude/hooks/session-start.sh` es el de la voz y el video (Qwen3-TTS y el video toolkit, de otro trabajo del repo: no se tocó). Este último **bloquea el inicio mientras instala** (hasta 20 minutos, según su `timeout`) y **no se midió en el entorno `audios-motor-kernel`**: las mediciones de 81–84 s y ≈ 6 s de arriba son de la rama antes de traer `main`, solo con el hook del motor.
5. El motivo del diseño y las mediciones: `engine/docs/SYSTEM_ARCHITECTURE.md` (Persistencia) y `engine/docs/KNOWN_ISSUES.md`.

Lo único opcional que depende de vos: una clave de ElevenLabs (se pide con `request_credential`, nunca por el chat) para verificar la voz real.

## Herramientas de video en cualquier sesión

Las sesiones de este repo instalan solas las skills de Remotion, el
[claude-code-video-toolkit](https://github.com/digitalsamba/claude-code-video-toolkit)
(`/video`, `/setup`, etc.) y el marketplace `anthropics/skills`.

Para tenerlas en una sesión de otro repo, pegá esto en el chat:

> Ejecutá: `curl -fsSL https://raw.githubusercontent.com/ponillauxbrianleandro-prog/Audios/main/video_toolkit/install_global.sh | bash`
