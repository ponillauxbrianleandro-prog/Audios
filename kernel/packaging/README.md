# Empaquetado de Kernel: qué está verificado y qué no

Kernel es un programa de Python (NumPy, SciPy, Pillow + servidor Starlette/Uvicorn). Hay tres maneras de llevarlo a otra máquina. Esta tabla dice, para cada una, **qué se probó de verdad y dónde**; lo que no se pudo probar acá figura como tal.

| Entrega | Estado | Qué se probó (máquina de desarrollo: Linux x86_64, Python 3.13) |
|---|---|---|
| **Ejecutable de Linux** (`build.sh`, carpeta `dist/kernel/`, ≈170 MB) | **Verificado** | 26/26 comprobaciones de `smoke.py --compare-source`: versión, `doctor`, agregar una referencia, aprender un estilo, pintar, armar un juego de Godot 2D y uno de Roblox, el servidor arranca y sirve la interfaz (encabezados de seguridad incluidos), **el modo segundo plano** (`serve --daemon` arranca, contesta, un segundo arranque no lo duplica, `stop` lo cierra y deja de contestar). **La pintura sale idéntica byte a byte** a la del código fuente y los dos juegos traen exactamente los mismos archivos. |
| **Rueda (wheel) de Python** (`wheel_check.sh`, 180 archivos, 1,5 MB) | **Verificado** | Se instala en un entorno nuevo con `pip install "kernel_ai-0.1.0-py3-none-any.whl[server]"` y pasa las mismas 26 comprobaciones contra el `kernel` instalado (no contra el código fuente). |
| **Ejecutable de Windows** (`build.ps1`) | Preparado, **sin verificar** | No hay Windows acá. El flujo `.github/workflows/kernel.yml` lo arma y corre `smoke.py` en `windows-2022`: el resultado de esa primera corrida es lo que lo verifica. |
| **Ejecutable de macOS** (`build.sh`) | Preparado, **sin verificar** | Igual: no hay una Mac; lo arma el flujo en `macos-14`. Sin firma ni notarización (hace falta una cuenta de desarrollador de Apple: es tuya). |
| **Android (Termux)** (`termux/install.sh`) | Preparado, **sin verificar** | Revisado con `bash -n` y shellcheck, **no corrido en un teléfono**. Instala los paquetes de Termux (NumPy, SciPy y Pillow ya compilados) y Kernel con `--no-deps`. |
| **APK propio de Kernel** | No existe | La app en Android es Kernel corriendo en Termux con la interfaz en el navegador. Un APK nativo no está hecho. |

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

* El resultado del flujo de GitHub Actions (nadie lo corrió todavía; lo revisó `actionlint`).
* Windows, macOS y Android: ver la tabla.
* Rendimiento en teléfonos, instalación con permisos restringidos y actualización de una versión vieja a una nueva de un paquete ya instalado (la migración de datos y la actualización sin perder nada sí tienen pruebas: `tests/test_core.py` y `tests/test_cli.py`).
* Firmas de código (Windows Authenticode, macOS notarización, Android): son del dueño de la cuenta; Kernel no incluye claves.
