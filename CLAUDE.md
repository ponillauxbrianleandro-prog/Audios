# Audios — motor creativo (engine/) + IA Kernel (kernel/)

Rama de trabajo: `claude/sweet-knuth-32qz5u`. No crear PR si no lo piden. Commits con los trailers que indique el sistema.
Idioma con el usuario: español rioplatense. Es perfeccionista: el resultado tiene que ser **final**, no demo.

## Empezar siempre así (gasta pocos tokens)
1. `engine/bin/engine status` → `core_ready: true` = ya se puede usar Godot, Blender, Python y PyTorch. Rojo/Lune/StyLua/selene vienen YA COMPILADOS en la rama (`engine/vendor/roblox-tools`, paso `roblox` del núcleo: ≈ 1 s con SHA-256 verificado). `pending` lista lo que sigue en segundo plano: el modelo de voz si la red del script de instalación no llegó al CDN (host `us.gcp.cdn.hf.co`) y, solo si esos binarios no se pudieron extraer (otra plataforma o glibc < 2.39), compilarlos (≈ 8–17 min, paso `cargo`); quien los necesita los espera solo (`roblox_*`, reconocimiento de voz, `engine verify`). Si `core_ready` es `false`: `engine/bin/engine ensure --background` y seguir; `engine/bin/engine ensure --wait` bloquea hasta que esté todo (`up_to_date: true`). Desde cero el núcleo tarda ≈ 3 min (pasos en paralelo) y el respaldo de compilar suma entre ≈ 8 y 17 min (medido); con el caché del entorno de la nube el núcleo ya viene puesto (el chat abre en ≈ 8 s).
2. El motor vive FUERA del repo en `/opt/kernel-engine` (Godot 4.8, Blender 4.5 LTS, venv Python; rojo/lune/stylua/selene se extraen de la rama). Se reconstruye con `engine/bootstrap.sh` (versiones y SHA-256 en `engine/versions.lock.json`). **No commitear binarios**, salvo `engine/vendor/roblox-tools/` (excepción pedida por el usuario: ya compilados, 12,4 MiB, reproducibles con `pack.py`; cada versión nueva suma ≈ 13 MB al historial, ver su README).
3. Estado real de cada herramienta: `engine/manifest/TOOL_MANIFEST.json` y `engine/docs/QA_REPORT.md` (los genera `engine verify`). Límites y problemas: `engine/docs/KNOWN_ISSUES.md`. Arquitectura: `engine/docs/SYSTEM_ARCHITECTURE.md`. Módulos: `engine/docs/MODULES.md`.
4. Chats nuevos en la nube: elegir el entorno personal **`audios-motor-kernel`** (red limitada a los hosts del motor; su script de instalación llama a `engine/bootstrap.sh` —y nunca falla: sin motor en la rama avisa y sale bien—, que sin opciones instala el NÚCLEO en paralelo incluidas las herramientas de Roblox y el modelo de voz: la nube guarda en caché el script solo si termina en ≈ 5 min; medido 81–84 s, y el chat siguiente abre en ≈ 6 s con `up_to_date: true`) y esta rama. El hook de inicio (`.claude/hooks/session-start.sh`) completa lo diferido en segundo plano (`engine ensure` = `bootstrap.sh --all`). Medidas y límites: `engine/docs/SYSTEM_ARCHITECTURE.md` (Persistencia) y `KNOWN_ISSUES.md`. Si un host sale rechazado o no resuelve (líneas `[agent-proxy]` o `Could not resolve host` en el log) se pide permitir ese host exacto; no se prueba qué hosts andan ni se saltea la política.

## CLI único: `engine/bin/engine <cmd>`
`godot version|import|check|shot|movie|test|export` · `blender run SCRIPT.py` · `inspect multiview|compare` · `perf PROYECTO` · `audio-qa ARCHIVO` · `sfx|music|voice ...` · `roblox new|verify` · `verify [--quick] [--only X]` · `manifests`.
Sin GPU: render por software (xvfb + llvmpipe; Vulkan = lavapipe). Las cifras de rendimiento son línea base, no requisitos.

## Reglas que no se negocian
- Estados: seleccionado → instalado → integrado → probado → verificado. Solo `engine verify` promueve a *verificado*, con evidencia en `engine/QA/evidence/`. Si algo se omitió o falló, se dice así.
- Código y pesos se licencian por separado. Antes de adoptar un repo ajeno: licencia verificada y `add_repo`; clonar con `GIT_LFS_SKIP_SMUDGE=1 git clone --depth 1`, de a uno, y revisar que no haya nombres con `:`.
- **Nada de IA generativa de imágenes** (difusión/GAN) para arte de producción. Kernel pinta con trazos/píxeles/3D propios.
- Claves (ElevenLabs, Hugging Face): solo con `request_credential`, nunca en el chat ni en el repo. No desactivar TLS ni quitar el proxy.
- La información del usuario es privada: no va a servicios externos (ni en cabeceras, URL o payloads).
- Controles negativos: una comprobación que no puede fallar no prueba nada. Reportar también las métricas malas.

## Cinemática de prueba T1 (`engine/project-templates/timestop`)
Escena «tiempo detenido» (Blender → GLB → Godot, sombreado de dibujo animado, clip por Movie Maker, sonido procedural). Flujo y límites: `engine/project-templates/timestop/README.md`; entregables en `demo/timestop/`; evidencia en `engine/QA/evidence/engine-t1/`; prueba: `engine verify --only timestop-cinematic`. Al codificar vídeo con ffmpeg usar entrada `image2 -framerate N` (el demuxer `concat` + `fps` duplica cuadros) y etiquetar BT.709.

## Kernel (`kernel/`)
IA propia, local, sin dependencias de Anthropic. Aprende estilos en «cápsulas» (paleta, ADN de pincelada, formas, luz) y pinta con su motor de pinceles. App = servidor local + interfaz web (PC y Android/Termux). Para actualizarla sin perder datos del usuario: leer `kernel/CLAUDE_DEV.md` (datos en `~/.kernel/`, migraciones con `schema_version` y copia previa). Al tocar Kernel: `cd kernel && /opt/kernel-engine/venv/bin/python -m pytest -q -m "not slow"` (el Python del sistema no trae scipy). Ejecutable y rueda: `kernel/packaging/README.md` (el ejecutable se arma y se prueba en GitHub Actions en Windows, Linux y macOS Apple Silicon 14+, y Termux en un contenedor x86_64; la descarga pública es el pre-release `kernel-latest`; sin firma, sin APK, nada probado en un teléfono ni en una PC de una persona). `engine verify --only kernel|pytorch` mide Kernel y PyTorch con evidencia. Los estilos se comparten como archivos `*.kernel-style.txt` (botón «Exportar»): `kernel capsule import ARCHIVO | CARPETA | --git URL --ref RAMA --path CARPETA` los trae (solo lee texto; nada se ejecuta).

## Dónde dejar cosas
Evidencia chica (PNG/WAV/JSON) en `engine/QA/evidence/` o `demo/`; temporales en el scratchpad de la sesión; nada de claves ni de archivos >25 MB en git.
