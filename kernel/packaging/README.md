# Empaquetado de Kernel: qué está verificado y qué no

Kernel es un programa de Python (NumPy, SciPy, Pillow + servidor Starlette/Uvicorn). Hay tres maneras de llevarlo a otra máquina. Esta tabla dice, para cada una, **qué se probó de verdad y dónde**; lo que no se pudo probar figura como tal.

**Dónde bajarlo:** el pre-release fijo [`kernel-latest`](https://github.com/ponillauxbrianleandro-prog/Audios/releases/tag/kernel-latest) (el repositorio es público: no hace falta cuenta). Lo arma y lo prueba solo GitHub Actions (`.github/workflows/kernel.yml`) en cada
subida a la rama de trabajo y a `main`, **se reemplaza en cada compilación** y sus notas traen la tabla de ESA compilación (qué pasó y qué no). Un sistema que no pasa sus pruebas **no se adjunta**. Cada archivo tiene su huella en `SHA256SUMS.txt`.
Para entregarla desde una sesión: `python packaging/ship.py --dispatch` (dispara el flujo, espera, baja lo publicado, **verifica cada SHA-256** y las capturas de la interfaz, y deja todo listo en una carpeta).

Resultados de la corrida de referencia (commit `9ddcaff`, [corrida 51189966945](https://github.com/ponillauxbrianleandro-prog/Audios/actions/runs/51189966945), todo en verde):

| Entrega | Estado | Qué se probó y dónde |
|---|---|---|
| **Ejecutable de Windows** (`build.ps1`, `kernel-windows-x64.zip`, ≈ 61 MB) | **Verificado en una máquina de GitHub** (`windows-2022`), **no en una PC de una persona** | Se arma, se extrae y corre `kernel.exe` desde la carpeta nueva; `smoke.py --compare-source`: **48/48** (los 6 estilos, juegos de Godot y de Roblox, servidor, segundo plano, arranque sin argumentos); interfaz en Chromium: **12/12 pasos, 0 problemas** de consola, política de seguridad o HTTP, con capturas (artefacto `ui-Windows`); pruebas unitarias del código en Windows: 621, **0 fallas**, 16 omitidas con motivo (procesos POSIX, `xvfb`, PyTorch, scripts de shell). Sin firma (SmartScreen avisa). |
| **Ejecutable de Linux** (`build.sh`, `kernel-linux-x64.tar.gz`, ≈ 79 MB) | **Verificado** (`ubuntu-24.04` y la máquina de desarrollo) | Igual que arriba: 48/48 y 12/12. **La pintura sale idéntica byte a byte** a la del código fuente y los juegos traen exactamente los mismos archivos. |
| **Ejecutable de macOS** (`build.sh`, `kernel-macos-arm64.tar.gz`, ≈ 36 MB) | **Verificado en una máquina de GitHub** (`macos-15`, Apple Silicon), no en una Mac de una persona | 48/48 y 12/12. **Solo Apple Silicon con macOS 14 o más nuevo** (lo piden NumPy/SciPy: mínimo medido en los encabezados Mach-O del paquete = 14.0). Las Mac con Intel no están cubiertas. Sin firma ni notarización (hace falta una cuenta de desarrollador de Apple: es tuya). |
| **Rueda (wheel) de Python** (`kernel_ai-0.1.0-py3-none-any.whl`, ≈ 1 MB) | **Verificado** | Se instala en un entorno nuevo (`pip install "kernel_ai-0.1.0-py3-none-any.whl[server]"`) y pasa la prueba de humo contra el `kernel` instalado (no contra el código fuente). |
| **Android: Termux** (`install-termux.sh`) | Verificado **en un contenedor de Termux x86_64**, **no en un teléfono real** | El MISMO `install-termux.sh` que se publica instala la rueda dentro de `termux/termux-docker` (Android x86_64, Python 3.14, NumPy 2.5, SciPy 1.18, Pillow 13) y pasa **32/32** comprobaciones. La interfaz, la instalación de la PWA y «Compartir → Kernel» **no se probaron en Android**. |
| **APK propio de Kernel** | No existe, y no es un descuido | Kernel usa SciPy en ≈ 20 lugares (`ndimage`, `optimize`, `spatial`, `stats`) y Chaquopy (lo que corre Python dentro de un APK) solo trae SciPy 1.8.1 para Python 3.10 y ninguna rueda de SciPy para 3.12/3.13. La app en Android es Kernel en Termux con la interfaz en el navegador, instalable como app web (PWA). |

## Qué lleva y qué no lleva

* **Lleva:** Python, NumPy, SciPy, Pillow, Starlette y Uvicorn, la interfaz web (`ui/`), las plantillas de juegos (Roblox y Godot) y todos los datos que el código necesita.
* **No lleva (a propósito):** PyTorch, OpenCV, scikit-image y trimesh. Con el ejecutable se aprende un estilo con el ajuste clásico, se pinta, se investiga y se arman juegos; **entrenar la red StyleNet necesita PyTorch** (`pip install "kernel-ai[ml]"` en una instalación de Python normal). `kernel doctor` lo dice: en el paquete `entrenar_redes` sale `false`.
* **No lleva Godot, Blender ni Rojo.** Kernel los usa si los encuentra (`KERNEL_GODOT`, `GODOT_BIN`, el `PATH` o `/opt/kernel-engine`). Sin Godot, Kernel igual arma y exporta el proyecto de Godot (un zip) pero **no lo puede verificar ni exportar a ejecutables**, y lo dice en el resultado.
* **Los datos de la persona** viven en `~/.kernel/` (o `KERNEL_HOME`), nunca dentro del paquete: reemplazar el ejecutable o actualizar la rueda no los toca (ver `CLAUDE_DEV.md`).

## Cómo se arma y se prueba

```bash
cd kernel
bash packaging/build.sh /ruta/a/python3.13                      # ejecutable de Linux/macOS → dist/kernel/kernel  (arma en un entorno limpio y corre smoke.py)
bash packaging/wheel_check.sh /ruta/a/python3.13                # rueda → build/wheel/*.whl, instalada en un entorno nuevo y probada
# comparar contra el código fuente (lo que hace que "verificado" signifique "igual que el original"):
python packaging/smoke.py dist/kernel/kernel --compare-source /ruta/a/python/con/kernel
```

`smoke.py` es la prueba: trabaja de verdad (pinta, arma juegos, levanta el servidor) y, con `--compare-source`, repite todo con el código fuente y compara. Lo único que se ignora al comparar son los **tiempos de pared** que el generador anota en `kernel_game.json` y `data/art.json` (cuántos segundos tardó cada sprite): cambian en cada corrida. Todo lo demás (arte, niveles, código, paleta, semilla) tiene que coincidir; la propia prueba comprueba que el comparador ignora un tiempo y **sí ve** un cambio real.

**Controles negativos hechos a mano** (la prueba tiene que poder fallar): (1) con un paquete al que se le sacaron las carpetas `scripts/` de la plantilla de Godot y `ui/js/views/`, `smoke.py` termina en rojo (14/16): «faltan: scripts/game.gd, scripts/p2d/level.gd, scripts/unit_tests.gd» y «los archivos de la interfaz… [200, 200, 404, 200]»; (2) con un `kernel` cuyo `stop` dice «listo» pero no cierra nada, la comprobación de segundo plano falla («dejó de contestar=False») y hay que cerrar a mano el proceso que quedó.

## Qué no cubre esta verificación

* **Ninguna PC, Mac ni teléfono de una persona:** todo corrió en máquinas virtuales de GitHub (y en la de desarrollo). Windows en equipos reales (antivirus, políticas de empresa, rutas muy largas o con caracteres raros), Macs con Intel y teléfonos Android reales quedan sin probar.
* **Android:** la interfaz, la PWA («Instalar app», «Compartir → Kernel») y el arranque automático (`--boot`) no se probaron en un teléfono ni en un emulador; el instalador sí, en un contenedor x86_64.
* **Godot, Blender y Rojo no vienen dentro de la app.** Sin Godot, Kernel arma y exporta el proyecto (un zip) pero no lo puede verificar ni exportar a ejecutables, y lo dice; sin Rojo, el juego de Roblox queda sin verificar y también lo dice (las capturas de la interfaz en Windows y macOS lo muestran así: «sin verificar en esta PC»). Roblox Studio nunca se corrió.
* Rendimiento en teléfonos, instalación con permisos restringidos y actualización de una versión vieja a una nueva de un paquete ya instalado (la migración de datos y la actualización sin perder nada sí tienen pruebas: `tests/test_core.py` y `tests/test_cli.py`).
* **Firmas de código** (Windows Authenticode, macOS notarización, Android): son del dueño de la cuenta; Kernel no incluye claves. Por eso SmartScreen, Gatekeeper y algunos antivirus avisan (`LEEME_PRIMERO.txt` explica cómo seguir).
