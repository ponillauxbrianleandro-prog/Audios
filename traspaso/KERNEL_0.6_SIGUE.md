# Kernel 0.6, continuación (31/12/2026) — leé esto primero

Rama `claude/exciting-hamilton-ib6z2g`. Sin PR. Commits intermedios `[skip ci]`; el push sin eso publica `kernel-0.6`. El APK una sola vez, al final, con CI verde y huella comprobada. Español rioplatense. **El usuario quiere modo plan siempre.** Este chat empieza en modo plan.

## Qué leer
1. Este archivo.
2. `kernel/docs/especificaciones/12_PEDIDO_2026-12-31.md` (el pedido vigente, con sus palabras).
3. `kernel/docs/referencias/ESTILO.md` y la imagen `1_modelo_3d.jpg`.
4. Los textos `10_DIRECTIVA_RECONSTRUCCION.md` y `11_DIRECTIVA_II_CUERPO_Y_REFERENCIAS.md` (nuevos, ≈ 47 y 51 mil caracteres: por tramos). 00 a 09 ya estaban; `docs/MATRIZ.md` los lista punto por punto (10 y 11 todavía **no** están en la matriz).
5. `traspaso/KERNEL_0.6.md` para el detalle anterior.

## Lo que el usuario rechazó
El arte de «El último faro» (`kernel/kernel_ai/juegos/faro.py`): lo escribí a mano con elipses y cápsulas, por fuera del motor de personajes. Las formas geométricas como arte final quedan **prohibidas**. Tampoco quiere que el juego lo arme quien programa con guiones propios («no utilices tu sistema de combinación de juegos»): lo tiene que producir la app, mejorada.

## Orden de trabajo (aprobado)
1. Compuerta permanente en la app que rechace personajes armados con elipses, cápsulas, cilindros o conos. Control negativo: la Luma de `faro.py` tiene que salir rechazada. Las figuras solo como construcción interna.
2. Sacar `faro.pintar` del camino del juego. El arte sale de `kernel_ai/academia/` (capas, `posar.py`, `vestir.py`), `character/` y `pro3d/` (Blender), pedido desde la app.
3. Siluetas por capas: exterior (la sombra completa, cada mechón) → internas (cuerpo, pelo, ropa, rostro) → color → textura y detalle. Compuerta de contorno por capa; si falla, se vuelve a la capa donde nació el error. Lo mismo para guiar el 3D.
4. **Primera entrega:** hoja de cuerpo entero de la protagonista original adulta (frente, tres cuartos, perfil, espalda, siluetas). El usuario la aprueba antes de modelar; la silueta se exige exacta contra esa hoja.
5. Modelo 3D (técnica 1), híbrido (técnica 2) y 2D (técnica 3).
6. Juego 3D con 2D producido por la app en Godot, con capturas y video.
7. Defectos anotados de las pruebas 2 y 3: abrigo roto al sentarse, agujero en el hombro al girar, manos sueltas; hoja con bulto de perfil/anillo del cinturón, espalda que repite la abertura, ñ/ó/· rotos, rótulos cortados. Hoy pasan en verde: cada uno con compuerta que falle antes del arreglo.
8. El resto: textos 10 y 11 (investigación visual con sus herramientas, referencias en bloques y agrupadas con texto asociado, categorías, facciones, dos modos, instaladores sin ZIP), entrenamiento en tres dominios, Godot embebido en Android, versión 0.6.0, CI.

## Decisiones vigentes del usuario
- Modelo de lenguaje local de código abierto, solo texto, en PC: sí.
- IA generativa de imágenes (Diffusers, ControlNet, IP-Adapter, ComfyUI, LoRA): **sigue prohibida**.
- No copiar personajes de juegos de terceros: se aprende el estilo y se crean originales.
- Godot y lo más potente, siempre; opcionales solo sistemas externos pesados de PC.

## Estado real (hasta el commit 2b96048)
- Hecho: diccionario de fábrica es/en (`lengua/`), modelo local (`lengua/modelo.py`), proyecto persistente y dos modos (`proyecto/`), juegos en Godot (`juegos/`), sin `--sin-godot` ni casillas de borrador/3D realista, la app abre en Juego, seis mecánicas que aprende la fuerza probando en Godot (`juegos/recetas.py`; efectos y palabras escritos a mano).
- Última batería completa: 1253 pasan, 4 omitidas, 1 falló (migración, ya corregida). **No** se repitió tras `faro.py` y `recetas.py`. Las dos pruebas de navegador pasaron antes del último cambio de `game.js`.
- Sin verificar: búsqueda en vivo en Wiktionary (CI con `KERNEL_VIVO=1`), compilación de `llama-server` en CI, `ui_smoke` remoto, `ui_real_refs`, Android, CI.
- En un contenedor nuevo: el hook baja los modelos de ojos a `/opt/kernel-engine/models/ojos`; el modelo de lenguaje (`/opt/kernel-engine/models/lm`, ≈ 2,5 GB) hay que bajarlo de nuevo (`kernel modelo descargar`).
