# Kernel 0.6: dónde quedó (leer esto para retomar)

**Rama: `claude/exciting-hamilton-ib6z2g`** (sigue la de 0.5). Sin PR. Entorno `audios-motor-kernel`.

## Qué leer, en orden
1. Este archivo.
2. **El pedido nuevo (2026-12-30):** `kernel/docs/especificaciones/03_PEDIDO_2026-12-30.md` (palabras textuales) y los textos pegados con él, **enteros**: `04_DOS_MODOS_Y_MEMORIA.md`, `05_SILUETAS_Y_PERSONAJES.md`, `06_PRODUCCION_GRAFICA.md`, `07_ESPEC_MAESTRA_V3.md`, `08_ADENDA_V3_1.md`, `09_DIRECCION_ARTISTICA.md`. Versión en inglés del pedido: `traspaso/kernel-0.6/PEDIDO_EN.md`.
3. El pedido anterior de este mismo trabajo, todavía vigente: `00_PEDIDO.md` (P-01…), `01_MOTOR_CREATIVO.md`, `02_PRODUCCION_VISUAL.md` y el plan aprobado `traspaso/kernel-0.6/PLAN_APROBADO.md`.

## Acordado con el usuario (además de `CLAUDE.md`)
- Modo plan siempre. Respuestas en español rioplatense (dicta por voz). Perfeccionista: final, no demo. Todo de una, sin descartar ni resumir nada.
- «100 %» = **todo en verde** (compuertas del plan); si falta una, no se entrega.
- Salvedad aprobada: no se copian los tres personajes de juegos de terceros de sus capturas; se aprende su **estilo** y se crean originales. «Igual a la referencia» se prueba con originales propios.
- Sus capturas están en el repo (público); su documento 2 pide no subir referencias: si lo pide, se sacan (quedan en el historial).
- APK **una sola vez**, al final, con compuertas, CI verde y huella verificada.

## Hecho en 0.6 (código en `kernel/`)
- **Academia 2D** (`kernel_ai/academia/`): escalera de 8 niveles sin calcar; solo el proceso `visor.py` abre la imagen; el cuaderno acepta instrucciones de dibujo, no píxeles; la final se repite sin la referencia (`sello.py`); cerebro con patrones.
- **3D y 3D+2D desde su propio dibujo** (`academia/tresde/`): 3D+2D de píxel 100,0 % (0 píxeles distintos); pintado en verde en la vista de la referencia. Se cerró la espalda de los abrigos, pero al girar todavía hay defectos (ver abajo).
- **Cuerpo completo** (`cuerpo.py`), **prueba 2** (`prueba2.py`), **cambio de ropa o rasgos** (`vestir.py`), **hoja** (`hoja.py`).
- **Prueba 3** (`animar.py`, `prueba3.py`, `suelo.py`, `kernel_ai/produccion/{sprites,fisica,godot_juego}.py` + GdUnit4 `produccion/godot_prueba/test_personaje.gd`): corrida completa en verde (respirar, saludar, caminar; Godot 10/10; GLB 146 068 triángulos, 163 huesos, 3 animaciones, 8 enchufes; malla con huesos contra los cuadros: media 0,06 cm, p99 1,11 cm).
- **Comando:** `kernel academia {aprender,ver,niveles,cuerpo,3d,hoja,prueba2,vestir,prueba3}` y `kernel ojos {estado,descargar}` (`academia/ordenes.py`).
- **App:** vista «Academia» (`ui/js/views/academia.js`), `server/academia.py`, rutas `/api/academia…`, trabajo `academia`. Se probó en el navegador (PC y 360 px, sin errores ni desborde).
- **Ojos** (`kernel_ai/ojos/`): catálogo con huellas y licencias; modelos en `/opt/kernel-engine/models/ojos` (≈ 1,3 GB, **no viajan** a un contenedor nuevo: `kernel ojos descargar`).

## Pruebas (última corrida, 2026-12-30, sobre lo que está en la rama)
- Suite rápida completa, en tandas: **1172 pasan, 2 omitidas** (todo menos lo de abajo, con `-n 2`; incluye el recorrido de la interfaz en un navegador real, ya con 6 secciones).
- Academia, 3D y pruebas 2 y 3: **41/41** (en serie). Réplica: **21/21**.
- Antes fallaban 16: mi `functools` en el pintor (lo rechaza el sello, bien), un video de referencia que estiraba los huesos 4 % (promediaba matrices; ahora suaviza giros) y una prueba de sombra con el personaje fuera de cuadro.
- **No corrí:** pruebas `slow`, `engine verify`, `ui_smoke`, CI ni el APK.

## Defectos a la vista que las compuertas NO detectan (vistos en las imágenes el 2026-12-30, con el código de esta rama)
- **Sentada** (`academia prueba2 CORRIDA --pose sentado --giro -30`): abrigo roto en la cadera y los costados, cinturón partido, manos sueltas de las mangas. Las cinco compuertas dan verde.
- **Al girar** (`3d/giros_3d2d.png`, primera vista): agujero en el abrigo a la altura del hombro (asoma la camisa). En los giros y al caminar las manos se ven separadas de las mangas.
- **Hoja de personaje** (`academia hoja`): de perfil hay un bulto en el pecho y el cinturón sobresale como un aro; de espaldas se repite la abertura delantera del abrigo. Además escribe mal «ñ», «ó» y «·» (la fuente por defecto de Pillow) y corta los rótulos.
- Hacen falta compuertas que los vean (agujeros por vista, mano unida a la manga, cinturón entero, espalda coherente). Con las de hoy, «en verde» no prueba que se vea bien: **las pruebas 2 y 3 todavía no cumplen el 100 %** que pide el usuario.

## Cuidado
- No correr las pruebas de la Academia con `-n 3`: cada una abre procesos propios y se quedó sin memoria (16 errores `EOFError`). En serie.
- `character/replica/paint.py` no puede importar nada fuera de su lista (lo revisa `verify`): un `functools` mío rompió 11 pruebas; ya está sacado.
- `pyproject.toml` ya incluye el material de Blender/Godot de la Academia (antes la rueda salía sin él). GdUnit4 sale de `engine/vendor/`, que no viaja en el paquete.
- Los originales de prueba se generan por código: `cd kernel && python -m tests.originales CARPETA`. Luego `kernel academia aprender ORIGINAL.png`, `… 3d CORRIDA`, `… prueba3 CORRIDA`.

## Falta (del plan aprobado)
1. `MATRIZ.md`: cada sección y punto → módulo → estado → prueba (ahora también para 04–09).
2. Paso `ojos` en `engine/bootstrap.sh` + `versions.lock.json`; dependencias opcionales en `pyproject.toml`.
3. Arreglar los defectos de arriba y volver a mandarle al usuario los clips, la hoja de sprites y las hojas (los actuales se le mandaron el 2026-12-30, avisando los defectos).
4. Sistemas de producción de 01/02 en `kernel_ai/produccion/` (perfiles de calidad, auditoría de equipo, medición, ficha de 14 campos, carpetas, esquemas, identidad, palabras clave, pedido, técnicas, memorias, herramientas, 17 módulos, exportar `.ora`/`.pxo`/`.sifz`, matriz visual, QA, informe de brechas).
5. Escalera 2D en Android.
6. Aprender el estilo de las tres capturas y crear originales en ese estilo.
7. Versión 0.6.0 + `SCHEMA_VERSION` 5 con migración; CI publicando `kernel-0.6` (sin pisar 0.5); `CLAUDE.md`; push final sin `[skip ci]`.

## Choques con el pedido nuevo (ya detectados, resolver en el plan)
- La app tiene la casilla opcional «También 3D realista (Blender)» y el comando `--sin-godot` / `--variantes 3d2d` por defecto: ahora **Godot y lo más potente no son opcionales**; solo lo son los agregados externos pesados para PC, con aviso.
- `07` y `08` nombran Diffusers, ControlNet, IP-Adapter, ComfyUI y LoRA; `CLAUDE.md` prohíbe IA generativa de imágenes para arte de producción y `05`/`06` piden no depender de generar imágenes por prompt. Plantearlo explícitamente al usuario.
