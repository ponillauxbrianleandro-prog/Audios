# Kernel para Android (APK)

La **misma IA y la misma interfaz web** de Kernel, empaquetadas en una app que se instala como cualquier otra: un APK con **Python 3.10** adentro ([Chaquopy](https://chaquo.com/chaquopy/), MIT) y un `WebView` nativo.
No es una versión recortada para el teléfono: pinta con los pinceles propios, aprende estilos (las 6 técnicas), repinta, arma proyectos de Godot y de Roblox. Lo único que **no** trae es lo que no existe para Android: PyTorch (no entrena la red de estilo), el motor Godot, Rojo/Lune/StyLua/Selene, ffmpeg y git. Esas funciones dicen «no está» en Ajustes → Diagnóstico y no se rompen.

> Estado honesto de cada pieza: ver «Qué se probó y qué no» más abajo. El APK se arma y se prueba en GitHub Actions (`.github/workflows/android.yml`); **no se probó en un teléfono real**.

## Cómo está armada

```
 ┌──────────────── proceso de la app (uno solo) ────────────────┐
 │ PyApplication ── arranca Python (hilo principal de Android)   │
 │                                                               │
 │ KernelService (servicio en primer plano, notificación)        │
 │   └─ hilo «kernel-server» → kernel_ai.android.run()           │
 │        uvicorn en 127.0.0.1:PUERTO (la clave es OBLIGATORIA)  │
 │   └─ hilo «kernel-monitor» → status() cada 1,5 s              │
 │        (wake lock parcial solo mientras hay trabajos)         │
 │                                                               │
 │ MainActivity ── WebView → http://127.0.0.1:PUERTO/            │
 │   puente JS «KernelAndroid»: respaldar, restaurar, registro   │
 │   «Compartir → Kernel», descargas a «Descargas» (MediaStore)  │
 └───────────────────────────────────────────────────────────────┘
```

* **Servidor**: `kernel/kernel_ai/android.py` (entrada de Python) + `server/app.py` con `require_token=True`. Escucha **solo** en `127.0.0.1` y exige la clave en cada pedido (en un teléfono otras apps también llegan a 127.0.0.1). La clave vive en la carpeta privada de la app; la interfaz la recibe una vez en la dirección (`/?token=…`) y el servidor la cambia por una cookie y la saca de la barra.
* **Datos**: `filesDir/kernel` (carpeta privada de la app). Sin permisos de almacenamiento: lo que sale (descargas, respaldos, registro) va a **Descargas** por MediaStore; lo que entra se elige con el selector del sistema.
* **Puerto**: aleatorio la primera vez y se conserva (así la interfaz no pierde lo que recuerda el navegador: tema, conjunto activo…).
* **Sin Internet salvo lo que pidas**: la app declara `INTERNET` solo para las referencias por enlace, la investigación en línea y «Buscar actualización» (Ajustes); no hay telemetría. El tráfico sin cifrar (`http`) está permitido **únicamente** hacia `127.0.0.1`/`localhost` (`network_security_config.xml`).
* **Segundo plano**: mientras hay un trabajo en curso el servicio toma un *wake lock* parcial; la notificación permanente («Kernel está activo») tiene el botón «Cerrar Kernel». En Xiaomi/Redmi hay que dejar la app en **Sin restricciones** de batería (Ajustes → Apps → Kernel → Ahorro de batería) para que el sistema no la cierre con la pantalla apagada.

## Armar el APK

En CI (lo normal): el flujo `android.yml` (lo invoca `kernel.yml`) arma, revisa por dentro, prueba en un emulador y publica en el pre-release `kernel-latest` como `kernel-android.apk` con su SHA-256.

En una máquina propia hace falta: JDK 17, Android SDK (plataforma 35 y build-tools 34+; **aceptar sus términos es tuyo**, acá no se hace por vos), Gradle 8.10+ y Python 3.10 en el `PATH` (o `KERNEL_BUILD_PYTHON=/ruta/a/python3.10`):

```bash
cd kernel/android
gradle assembleRelease assembleAndroidTest      # el APK queda en app/build/outputs/apk/release/
```

El build **copia** `kernel/kernel_ai` a `app/src/main/python/kernel_ai` en cada corrida (esa copia no se versiona) y baja las ruedas de NumPy/SciPy/Pillow para arm64-v8a y x86_64 del índice de Chaquopy. Las versiones fijas están en `requirements-android.txt` (`numpy==1.23.3`, `scipy==1.8.1`: la última SciPy que Chaquopy publica para Python 3.10).

## Firma y actualizaciones

Android solo deja actualizar una app si la nueva está firmada con **la misma llave**. Por defecto el APK se firma con una **llave de depuración fija y pública** (`signing/kernel-debug.p12.b64`, alias y clave `kernel-debug`): así cada versión se instala **encima** de la anterior sin perder datos. Contra: la llave es pública, así que cualquiera podría armar un APK falso «actualización» de Kernel; solo se instalaría si lo aceptás a mano. Para usar **tu** llave, ver `signing/README.md` (secretos del repositorio). Cambiar de llave obliga a desinstalar una vez: antes, **Ajustes → Respaldar mis datos**.

La versión (`versionName`) es la de `kernel_ai/__init__.py` + el commit; el `versionCode` crece con cada compilación.

### Actualizar desde la app

La app **no instala nada por su cuenta y no pide el permiso de instalar aplicaciones** (`REQUEST_INSTALL_PACKAGES`): es justo el permiso que Play Protect y los escáneres de seguridad de los teléfonos marcan como riesgo, y
`packaging/apk_check.py` falla si vuelve. En **Ajustes → Buscar actualización** (`UpdateCheck.java`) la app lee `kernel-latest.json` del pre-release público `kernel-latest` (lo escribe `packaging/release_notes.py` en cada publicación:
versión, commit, fecha y el APK con su tamaño, `versionCode` y SHA-256) y compara el número de versión con el instalado. Si hay una más nueva, muestra la versión y la huella SHA-256 del APK y el botón **«Abrir la descarga»** abre la
página de descargas en el navegador: ahí bajás el APK y la instalación la confirmás vos en Android (con la misma firma se instala encima y los datos quedan). El primer APK con este cambio hay que instalarlo **a mano**.

## Qué se probó y qué no

Probado en CI (si el flujo está en verde para este commit; ver el pre-release `kernel-latest`):

| Qué | Cómo |
|---|---|
| La suite rápida con Python 3.10 + NumPy 1.23.3 + SciPy 1.8.1 + Pillow 11 (las versiones del APK) | trabajo `compat-apk` de `kernel.yml` |
| El APK está firmado (esquema v3, que es lo que arma el plugin de Android con minSdk 29 y `apksigner verify` confirma), trae las dos ABI, NumPy/SciPy/Pillow, la interfaz y los avisos de licencias | `android.yml`, trabajo `build` |
| La app arranca en un emulador x86_64 (Android 14), Python levanta el servidor, el WebView muestra la interfaz, la clave es obligatoria, el servidor no escucha fuera de 127.0.0.1 | `KernelAppTest` (instrumentada) |
| Compartir una imagen desde otra app, descargar a Descargas, respaldar y restaurar, cerrar y volver a abrir | `KernelAppTest` |
| Elegir **varias** imágenes de la galería (la respuesta del selector con `ClipData`), imágenes HEIC, errores de lectura, subir a un personaje | `KernelAppTest` (`t06d`–`t06g`) |
| La app no declara `REQUEST_INSTALL_PACKAGES`; «Buscar actualización» (contra un servidor local) avisa si hay versión nueva, muestra la huella y «Abrir la descarga» lanza la página en el navegador sin bajar ni instalar nada; sin versión nueva dice que estás al día | `KernelAppTest` (`t10`) |
| La API y la interfaz completas (6 estilos, repintar, juegos, y la réplica de la vaquera con su «personaje nuevo», las poses, el 3D por capas con su GLB y los dos sellos «repetido sin la imagen», que en la app corren **en este proceso** porque Chaquopy no puede lanzar otro Python: `--sello-en-proceso`) contra el servidor **real** del emulador, por `adb forward` | `packaging/smoke_api.py` + `tests/ui/ui_smoke.mjs --url` |

**No** probado (y lo que eso significa):

* Nada se probó contra la descarga real de GitHub desde un teléfono (la prueba usa un servidor local y una intención interceptada: no abre el navegador de verdad).
* Un **teléfono real**. El emulador es x86_64 con Android 14: las bibliotecas nativas **arm64** de NumPy/SciPy van en el APK pero en CI no se ejecutan. HyperOS/MIUI (batería, WebView del fabricante) tampoco.
* **Páginas de memoria de 16 KB** (algunos teléfonos con Android 15+): Chaquopy las soporta, pero muchas ruedas viejas no. Si pasa, la pantalla de error lo dice con el tamaño de página (en Termux: `getconf PAGESIZE`).
* Tiempos de arranque y de trabajo **en el teléfono**: solo hay mediciones del emulador (abajo). Un Redmi de última generación debería ir parecido o mejor, pero no está medido.
* Python 3.10 y SciPy 1.8.1 están **fuera de soporte** (sin parches de seguridad). Solo viven dentro de la app y su API exige clave.

## Medido en el emulador de CI (referencia, no una promesa)

Máquina: emulador Android 14 (API 34, x86_64, 4 núcleos, 4 GB de RAM, WebView 113) con KVM en un ejecutor de GitHub. Los números cambian de una corrida a otra; los de cada compilación quedan en los artefactos
`android-emulador` y `ui-Android` y en las notas del pre-release.

| Qué | Dos corridas (1.ª: `e27c261`, 8/10 pruebas; 2.ª: `f7eb54a`, 10/10) |
|---|---|
| APK | ≈ 72 MiB (las dos ABI: arm64-v8a y x86_64) |
| Servidor de Python listo, con datos nuevos | 2,0 s y 3,8 s desde que se abre la app |
| Interfaz cargada en el WebView | 4,2 s y 4,1 s |
| API completa (33 comprobaciones: 6 estilos, pintar, repintar, juegos de Godot 2D y de Roblox, exportar un estilo) | 91 s y 127 s en total; el juego de Godot 2D es lo más lento (54 s y 77 s) |
| Memoria de la app después del trabajo | ≈ 209 MB las dos veces (PSS total; 45,8 y 44,5 MB de montón nativo) |

Las capturas y los números completos de la segunda corrida están en `demo/kernel-app/android/`.

## Lo que mostró la prueba en el emulador (y ya está corregido)

* **Elegir imágenes de la galería no subía nada** (0.1.0): el selector múltiple de Android devuelve las imágenes en `ClipData` y `FileChooserParams.parseResult` solo mira `getData()`; además el `WebView` no tenía `EXTRA_ALLOW_MULTIPLE`.
  Se reprodujo en el emulador antes de arreglarlo (`t06c` fallaba sin el arreglo y pasa con él); ahora la app sube los archivos ella misma (`ImageUploader`) y muestra el avance.
* **El puerto cambiaba en cada cierre.** `kernel_ai.android` guarda el puerto para que la interfaz no «cambie de sitio» (el navegador asocia lo que recuerda —tema, idioma, conjunto activo— al puerto), pero comprobaba si seguía libre con un
  `bind()` común: tras cerrar el servidor, las conexiones que la interfaz mantenía abiertas quedan en `TIME_WAIT` y el puerto parecía ocupado. Ahora se comprueba con `SO_REUSEADDR`, como hace uvicorn
  (`tests/test_android_entry.py`, con su control negativo: el mismo `bind()` común falla en ese estado).
* **Las pruebas instrumentadas tienen que abrir la pantalla en cada prueba:** el corredor de AndroidX cierra las actividades abiertas al empezar cada una. Y la pantalla, después de consumir un «Compartir», conserva el intent de
  arranque desde el ícono (no un `MAIN` pelado): `ActivityScenario` la reconoce por su intent y, si cambia, no ve cuándo se cierra.
