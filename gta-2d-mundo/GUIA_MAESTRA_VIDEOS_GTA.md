# GUÍA MAESTRA — Cómo hacer videos de GTA con este estilo (3D real "poligonoso" + repintado 2D calibrado)

> **Para quién es este documento:** para cualquier chat nuevo (o persona) que tenga que producir videos de GTA IV con el estilo que quedó
> aprobado ("está precioso… fuera de juego te quedó perfecto"). Léelo **entero y en orden**. No hace falta contexto previo: todo lo que se
> descargó, instaló, probó y falló en el proyecto está aquí, con comandos exactos.
> **Objetivo del próximo chat: igualar este resultado y, después, superarlo** (ver §13).
> Documentos hermanos: `ESTILO_Y_PIPELINE.md` (resumen + tabla de referencias), `MUNDO_CATALOGO.md` (catálogo del mundo), `tools_report.md` (herramientas), `requirements.txt` (versiones).

---

## 0. PROMPT MAESTRO (copiar y pegar al inicio de un chat nuevo)

```
Vas a producir un video de GTA IV con un estilo propio ya definido en el repo gta-2d-mundo/ (rama ccr-870e09ac-xv6u0r).
Lee primero, en este orden: GUIA_MAESTRA_VIDEOS_GTA.md (completo), ESTILO_Y_PIPELINE.md, MUNDO_CATALOGO.md, tools_report.md.
Reglas innegociables:
1) El estilo es "3D real poligonoso por código en Blender (bpy) + repintado 2D calibrado". NUNCA plano, NUNCA cartoon saturado.
   Debe verse como el 3D de GTA IV (2008): formas robustas, cuadradas y ovaladas, facetadas, sucias, densas, con profundidad enorme,
   y encima el aire del arte oficial (sombra dura, tinta fina, acento de color, grano). Más colorido que el juego sólo en acentos; base terrosa y desaturada.
2) Todo por código. Prohibido generadores de imágenes por IA (Stable Diffusion, Local Dream, etc.) y redes neuronales de "mejora".
3) No regeneres el mundo desde cero: importa los scripts existentes y mejóralos. Los assets son código determinista (seeds).
4) Antes de lanzar un render largo, valida un still: python compositor/match_refs.py still.png --montage montaje.png y compara lado a lado con refs/.
5) Descarta herramientas que dependan de modelado 3D pesado (escultura, MakeHuman/MPFB, kits enormes): tardan y los modelos salen básicos.
   Se modela con primitivas, grafos Skin y generadores procedurales.
6) Al usuario sólo se le entrega la animación (mp4) y los documentos; el mundo se queda en el repo. Revisa frames clave antes de entregar.
Tarea de este video: <DESCRIBE AQUÍ LA ESCENA: personajes, lugar, hora, clima, acción, duración>.
Haz primero el plan, luego una prueba (still), luego el lote de render, luego estilizado, ensamblado y entrega.
```

---

## 1. Qué es este estilo (y qué NO es)

**Fórmula:** `3D real (Blender/Cycles, geometría robusta y facetada, luz física, profundidad)` → `pasadas EXR (color, profundidad, normales, niebla)` →
`compositor 2D por código (OpenCV/numpy) que añade lo que añade Rockstar: sombras duras cálido/frío, tinta fina, pincelada suave, niebla dorada, god-rays, lluvia, grano, calibración de color contra referencias` → `ffmpeg`.

**Por qué funciona:** el volumen y la profundidad vienen de **geometría y luz reales**, no de rellenos 2D. La capa 2D sólo "pinta encima" con criterio medido de las referencias.

**Lo que NO es (errores ya cometidos, no repetir):**
| Intento | Qué salió mal |
|---|---|
| v1: skia 2D puro (vectores, cel-shading) | Se veía **plano** y básico. Sin profundidad real. |
| v2: Blender + filtro agresivo + grade violeta | Paleta saturada (sat≈0.5) violeta/cian, sin negros, filtro que **borraba la textura** (aspecto de cómic), tiendas vacías, árboles de esferas lisas, ningún detalle GTA. |
| **v3 (aprobado)** | 3D real + detalle de calle + calibración numérica contra las refs + pintura 2D ligera. **Este es el punto de partida.** |

**Lo que el usuario pidió (palabras suyas, ordenadas y precisas):**
- "Que parezca el 3D de GTA 4, pero **mejor**, mezclando el arte 2D del juego (colores, épica, composición, dinamismo) con el 3D (composición, formas, realismo, brutalismo, profundidad, cantidad de cosas, dinamismo)."
- "**No te pido que se parezca, te pido que sea mejor.** En el arte nunca hay un 'no se puede': si no puedes, usas el método equivocado."
- "Menos gris que el juego, pero **sin perder su personalidad grisácea**"; formas que se lean mejor; mucho más "lleno de vida".
- "**Prohibido que se vea plano.** La profundidad y la inmensidad se mantienen siempre; no una calle plana que va en dos direcciones."
- Mundo dinámico: basura al viento, polvo, vapor, autos que tocan bocina (muy de vez en cuando, ligeramente lento), peatones, neones, árboles que se mecen.
- Personaje que se mueve "**como si alguien jugara un GTA 4**", y **ropa/accesorios/edificios/escenarios guardados** como assets reutilizables (nunca renderizar un video y perder el mundo).
- **Sin generadores de imágenes con IA.** Todo por código.
- Nueva dirección (último mensaje): hacerlo **más "poligonoso"** (forma más cuadrada/ovalada, aire de 3D de 2008) **sin subir polígonos**, y que el documento explique **todo** para hacer videos de GTA con este estilo y **superarlo**.

---

## 2. DIRECCIÓN DE ARTE "POLIGONOSO GTA IV" (lo nuevo de esta versión)

> "Poligonoso" **no** significa más polígonos. Significa **lenguaje de forma de un 3D de 2008**: volúmenes robustos de silueta cuadrada u ovalada, caras planas visibles,
> bordes duros, poca subdivisión, texturas de resolución limitada con la luz ya "horneada" en el color. Es una **dirección de forma**, no una cifra de polígonos.

### 2.1 Reglas de forma (aplicar a TODO asset)
1. **Cada cosa se resuelve con cajas y óvalos.** Torso = caja con esquinas biseladas; cabeza = óvalo con mandíbula cuadrada; manos = bloques redondeados; autos = cajas biseladas con cabina trapezoidal; árboles = racimos de cartulinas (hojas-tarjeta) sobre ramas cilíndricas.
2. **Siluetas anchas y pesadas** (hombros, cuello, muslos, botas, ruedas). GTA IV no es esbelto: es **robusto y pesado**.
3. **Facetas visibles**: sombreado plano (flat) en cajas y carrocerías; suave sólo donde una forma es realmente redonda (cráneo, ruedas, farolas).
4. **Bordes con bisel pequeño** (1–2 segmentos, ancho 0.02–0.07 m): atrapan luz y dan el "filo" de objeto de juego.
5. **Detalle por textura/decal, no por geometría**: costuras, suciedad, grafiti, carteles, rayas del chándal, remaches → texturas e imágenes con alfa.
6. **Luz "horneada" en el color**: oscurece esquinas y bajos con degradés/AO; las texturas deben ya traer sombra sucia (chorreaduras en fachadas, mugre en el suelo).
7. **Resolución de textura baja a media** (256–1024 px) con interpolación `Closest` en detalles de juego (carteles, pantallas) para el borde "pixel" de 2008; `Linear` en superficies orgánicas.

### 2.2 Perillas de Blender para lograrlo (verificadas en bpy 5.3.0)
| Perilla | Valor "poligonoso" | Valor "liso" (lo que NO queremos) | Cómo se aplica |
|---|---|---|---|
| Subdivisión del grafo Skin (chaqueta/jeans) | **1** | 2 | `ob.modifiers['Subsurf'].levels = 1; .render_levels = 1`. **No usar 0**: el modificador Skin deja puntas/spikes en piernas (verificado en `blender/poly_demo.py`). |
| Sombreado | **plano** | suave | `for p in ob.data.polygons: p.use_smooth = False` (cajas, carrocerías, edificios). Suave sólo en cráneo/ruedas/farolas. |
| Decimate en cabeza | **ratio 0.15–0.25** | sin decimar | `md = head.modifiers.new('dec','DECIMATE'); md.ratio = 0.18` (esfera de 2048 caras → ~381, verificado). Da facetas de cráneo/mandíbula. |
| Bisel | segmentos 1–2, ancho 0.02–0.07 m | sin bisel | `ob.modifiers.new('bev','BEVEL')`: `width`, `segments`. Ya se usa en autos (`city.build_car`). |
| Segmentos de cilindros/esferas | 8–16 | 32–64 | parámetros `seg=` de `MB.cyl/MB.sphere` y `tube_between`. |
| Textura de carteles/pantallas | 256–1024 px, `Closest` | 4k, `Cubic` | `tex_node.interpolation = 'Closest'` (enums válidos: Linear, Closest, Cubic, Smart). |
| Hojas de árbol | **cartulinas** (quads con alfa) | esferas lisas | `blender/detail.py::real_tree` (≈520 quads por árbol). |
| Peso de la silueta | engrosar radios Skin 10–15 % | proporciones realistas finas | `rad = {...}` en `blender/hero.py`. |

**Cómo se ve el cambio:** `python blender/poly_demo.py` genera `out/v2_tests/poligonoso_demo.png` (izquierda liso, derecha poligonoso).
**Regla práctica:** si un asset se ve "redondo y blando", baja segmentos, aplica flat shading, añade bisel y ensancha la silueta. Si se ve "de plástico de juguete", **sube el detalle por textura** (suciedad, costuras, desgaste), no los polígonos.

### 2.3 FICHA DE PERSONAJE — estilo Nico Bellic (referencias `refs/niko_style_1..5`, `refs/3d_4`, `refs/3d_6`, `refs/arte2d_*`)
Se describe el **diseño** (no se copia el personaje): usar para crear *cualquier* protagonista con este aire.
- **Cabeza (óvalo con mandíbula cuadrada):** cráneo ancho y algo achatado arriba; **frente prominente con arco superciliar pesado** que proyecta sombra dura sobre los ojos; **pómulos marcados**; **mejillas ligeramente hundidas**; **mandíbula ancha y angulosa**; **mentón fuerte**; nariz grande y recta; **labios finos**, comisura baja (gesto serio/hosco). Ojos pequeños, mirada intensa.
- **Pelo:** corto, oscuro (castaño), **entradas** (frente alta), poco volumen, peinado hacia adelante. (Para el héroe de este proyecto: jopo extravagante teñido, ver `hero.py`.)
- **Vello facial:** barba de pocos días y bigote corto; piel con **sombra dura**, poros/ruido, tono cálido-oliva con zonas rojizas.
- **Cuello grueso**, **hombros muy anchos**, torso en caja, brazos pesados; **manos grandes** (guantes sin dedos).
- **Ropa:** **chaqueta bomber de cuero marrón**, boxy, con **cuello alto de lana/borrego claro**, puños y cintura acanalados, costuras visibles, **arrugas profundas** en codos y pecho, brillo de cuero (rugosidad ≈0.42 + capa de barniz 0.25); debajo, camiseta o chándal de **rayas blancas**; pantalón oscuro/vaquero con costuras y rodilleras de desgaste; **botas de trabajo** con suela gruesa clara.
- **Postura:** hombros adelantados, peso bajo, cabeza algo hundida entre los hombros; caminar pesado con balanceo de brazos corto.
- **Luz sobre el personaje:** clave cálida lateral/trasera, relleno frío tenue, **rim cálido** en hombro y mejilla; la cara casi siempre con **un lado en sombra dura**.
- **Qué añade el arte oficial 2D:** sombras con borde pintado, colores del cuero más ricos (siena, caoba), un acento de color (guantes, camiseta), contorno de sombra más oscuro y grueso.

**Parámetros de código para llevar `blender/hero.py` hacia este diseño (probar y comparar con las refs):**
```python
# Cabeza: radios (m) y rasgos – hero.py::_build_head
R = Vector((0.100, 0.077, 0.118))            # profundidad, ancho, alto  -> hacer más ANCHO (0.082) y más corto (0.112)
jt = smoothstep(-0.02, -0.11, z); p.y *= (1 - 0.30*jt)   # taper de mandíbula -> bajar a 0.12 para mandíbula CUADRADA
# bultos gaussianos: arco superciliar 0.010 -> 0.016, pómulo 0.009 -> 0.013, mentón 0.016 -> 0.022, mejilla hundida -0.006 -> -0.010
# Cuerpo: rad = {'chest': 0.215 -> 0.245, 'shL/shR': 0.115 -> 0.135, 'neck': 0.10 -> 0.115, 'waist': 0.19 -> 0.215}
# Cuero: leather('jacket', '#4e2e1a'); cuello de lana claro: añadir cilindro 'collar' con material noise_material('#c9b99a','#e8dcc0',scale=80)
# Poligonoso: Subsurf levels=1, flat shading, Decimate cabeza 0.18, bisel 2 seg en cajas
```

### 2.4 Paletas (medidas de las referencias; ver tabla completa en `ESTILO_Y_PIPELINE.md` §2)
- **Base urbana 3D:** pardo-gris `#a7a39a #8a857b #625f67`, oliva-pardo `#635a44 #8c6c46`, verde-teal sucio `#4d5d54 #687d73`, azul-acero `#212e3a #3b4653`, negros `#0d0e10 #080705`.
- **Cuero/personajes:** siena `#4e2e1a`, caoba `#6a3a22`, cuello lana `#c9b99a`, piel `#c89070`, sombra de piel `#6a3a2e`.
- **Acentos (uno por plano):** amarillo taxi `#f2c21a`, rojo auto `#a8281c`, verde suéter `#5a8a4a`, neón `#ff3d8b/#2ee6d6/#ffd23d`, semáforo.
- **Reglas medidas (3D):** saturación media **0.17–0.33** (objetivo 0.25), valor medio **0.16–0.57** (objetivo 0.40), **3–53 % de negros**, p2≈0–20 y p98≈140–220, luces **cálidas** (R−B +10…+25) y sombras **neutras/frías** (−16…+11).

---

## 3. ENTORNO, LÍMITES Y PRESUPUESTO (medidos)
- Máquina: Linux, **4 CPU, 15 GB RAM, sin GPU**, Python 3.13, ffmpeg 6.1. Disco amplio.
- **Cycles CPU** + OpenImageDenoise: ~9 s (16 spp, escena trivial, 720p) … ~22–26 s/frame en la escena completa a **960×540, 14 spp** → **151 frames ≈ 55–65 min** en segundo plano.
- **EEVEE** funciona pero con GL por software tarda **85 s/frame** → descartado. Si algún día hay GPU: Cycles GPU/OptiX o EEVEE, y se puede subir a 1080p nativo.
- Compositor: ~1–2 s/frame (3 procesos). Ensamblado ffmpeg: segundos.
- Estrategia de tiempo: **15 fps de render + mezcla a 30 fps** (`minterpolate=mi_mode=blend`). `mci` (compensación de movimiento) genera **fantasmas** con cámara rápida → no usarlo.
- Regla: **nunca lanzar un lote de 1 hora sin un still aprobado** (22 s) y la comparación con las refs.

---

## 4. INSTALACIÓN PASO A PASO (desde cero)

### 4.1 Sistema
```bash
sudo apt-get update
sudo apt-get install -y libegl1 libgl1 libopengl0 libfontconfig1 libfreetype6 ffmpeg git
# libopengl0 hace falta para pymeshlab; libegl1 para skia-python; fuentes Inter ya vienen en /usr/share/fonts/opentype/inter (si faltan: apt install fonts-inter)
```
### 4.2 Entorno Python
```bash
python3 -m venv --system-site-packages ~/venv && source ~/venv/bin/activate
pip install --upgrade pip
pip install -r gta-2d-mundo/requirements.txt         # versiones fijadas (bpy 5.3.0, OpenEXR 3.5.5, opencv-contrib 5.1, skia-python 144.1, …)
# IMPORTANTE: tener SOLO una variante de OpenCV. Si hay opencv-python-headless y opencv-contrib a la vez: pip uninstall -y opencv-python-headless && pip install --force-reinstall opencv-contrib-python-headless==5.1.0.95
```
### 4.3 Verificación (smoke tests) — **no avances si alguno falla**
```bash
python gta-2d-mundo/blender/smoke_test.py 1280 720 48     # Cycles + OIDN + pasadas + armature; debe imprimir RENDER_OK y ARMATURE_OK
python - <<'E'
import bpy, cv2, OpenEXR, skia, numpy, scipy
print(bpy.app.version_string, cv2.__version__, hasattr(cv2,'ximgproc'), hasattr(cv2,'xphoto'))   # 5.3.0 5.1.0 True True
E
python gta-2d-mundo/blender/textures.py                    # genera blender/tex/*.png  (28 texturas)
python gta-2d-mundo/blender/poly_demo.py                   # prueba del agregado poligonoso
```
Si `import skia` da `libEGL.so.1`: `apt install libegl1`. Si pymeshlab avisa de plugins Qt: `apt install libopengl0`.

### 4.4 Herramientas: usadas / nuevas / descartadas
| Herramienta | Estado | Para qué / cómo | Versión |
|---|---|---|---|
| **bpy (Blender como módulo)** | **USADA, núcleo** | modelado procedural, materiales, luces, cámara, Cycles, compositor de pasadas | 5.3.0 |
| **OpenEXR** | USADA | leer EXR multicapa (`OpenEXR.File(path).parts`) | 3.5.5 |
| **opencv-contrib-python-headless** | USADA (+contrib NUEVO) | bilateral, Sobel, remap, resize; **contrib**: `ximgproc.guidedFilter` (suavizado que respeta bordes), `ximgproc.anisotropicDiffusion`, `xphoto.oilPainting` (pincelada de óleo; verificados) | 5.1.0.95 |
| numpy / scipy / numba | USADAS | cálculo de máscaras, calibración; numba para acelerar bucles | 2.5.3 / 1.18.1 / 0.68.1 |
| **skia-python** | USADA | **texturas 2D** (carteles, vallas LED, TV, grafitis, hoja con alfa, decals, matrícula) en `blender/textures.py` | 144.1 |
| opensimplex | USADA | viento/ruido determinista (`engine.core.wind`) | 0.4.5.1 |
| ffmpeg | USADA | ensamblado, blend 15→30 fps | 6.1 |
| Pillow | USADA | PNG | 13.0 |
| trimesh, manifold3d, pymeshlab, pybullet | instaladas, **sin uso aún** | booleanas/limpieza de mallas, telas/cuerpos rígidos (ropa con física, objetos que caen) | 5.2.2 / 3.5.5 / 2025.7 / 3.2.7 |
| moderngl (EGL), taichi | instaladas, sin uso | luces/partículas por píxel en CPU/GPU; filtros pictóricos propios (Kuwahara por tallos) | 5.13 / 1.7.4 |
| **Blender Toon BSDF, Cryptomatte, Freestyle, Light Linking, Geometry Nodes** | **NUEVAS (verificadas que existen en 5.3)** | ver §9 y §12 | — |
| kornia, pyvips | disponibles en PyPI, **no probadas** | filtros en tensores; imágenes enormes | 0.9 / 3.2 |
| **MakeHuman / MPFB2 / escultura / kits 3D enormes** | **DESCARTADAS** | dependen de modelado 3D pesado; tardan y los modelos salen básicos (instrucción del usuario). `mpfb` ni existe en PyPI. | — |
| **realesrgan, basicsr, Stable Diffusion, Local Dream, cualquier red generativa o "mejora" neuronal** | **PROHIBIDAS** | se ven "IA"; el usuario las descartó | — |
| EEVEE | descartada (sin GPU) | 85 s/frame | — |

**Cómo añadir una herramienta nueva:** (1) comprobar que existe (`pip index versions X`), (2) instalarla **con versión fija**, (3) escribir un smoke test mínimo, (4) añadirla a `requirements.txt` y a `tools_report.md`, (5) usarla sólo si mejora un still comparado con las refs. Si una herramienta depende de modelado 3D pesado → descartar.

---

## 5. ESTRUCTURA DEL REPO Y QUÉ HACE CADA ARCHIVO (`gta-2d-mundo/`)
| Archivo | Función |
|---|---|
| `blender/common.py` | `reset()` (Cycles CPU, OIDN, bounces), materiales PBR: `principled`, `brick_material` (ladrillo con mugre), `noise_material` (concreto/asfalto/tela), `wet_asphalt` (charcos por ruido → rugosidad 0.06), `leather`, `gradient_material` (pelo), `image_material` (emisión/alfa con imagen), `emission_material`; **`MB`** (MeshBuilder: cajas/cilindros/esferas por material → 1 objeto por material); `wire_curve`, `catenary`, `sky_world` (Nishita), `add_light_sun` |
| `blender/textures.py` | skia → PNG: letreros (`sign`), vallas LED, TV, grafitis, `leaf`, `streaks`, `plate` (matrícula "LIBERTY CITY"). Se cachean en `blender/tex/` |
| `blender/detail.py` | `uv_quad`, `QB` (lote de quads con UV), `tube_between`, `real_tree` (tronco+ramas+hojas), `utility_poles` (postes con transformadores y cables), `viaduct` (elevado oxidado con remaches), `billboards` (vallas LED), `grafiti_and_decals`, `add_all` |
| `blender/city.py` | cañón urbano: `building_left` (fachada + local hueco + interior), `shopfront`, `interior` (estantes, productos, TVs, maniquíes, fruta, guitarras, sillas), `building_right`, `lamp`, `hydrant`, `trash_bin`, `mailbox`, `bollard`, `traffic_light`, `build_car` (taxi/sedán/SUV/furgón), `set_car`, `build_city` (suelo, líneas, skyline, puente), `CITY_DATA` |
| `blender/hero.py` | clase `Hero`: esqueleto FK (`assets/character.py::Rig`) → grafos **Skin+Subsurf** (chaqueta, jeans), cabeza esculpida por código (`_build_head`), `_build_hair` (jopo con degradé), `_build_glasses`, cadena, guantes, botas; `pose(pose, x, y)`; parámetro `tag` para NPC |
| `blender/make_film.py` | `Film`: construye escena, **guion** (`ctl.SEG`), cámara con resorte (`cam_track`), tráfico (`CARS`), NPC (`NPCS`), FX (polvo, papeles), `render(t, outdir, idx)`; CLI `--still T`, `--frames A B --fps F --spp N --res W H --out DIR` |
| `anim/controller.py` | "jugador virtual": `hero_state(t)` (caminar con aceleración/frenado, giro, mirar vitrina, mirada de reojo), perfiles de velocidad, `SEG` |
| `assets/character.py` | `Rig`: esqueleto 3D FK (piernas con rodilla/pie, brazos, cabeza, yaw/head_yaw/pitch). **Reutilizado** por Blender para posar. (Su dibujo skia pertenece a la v1) |
| `compositor/stylize.py` | repintado v3 (ver §9): `read_frame`, `filmic`, `stylize` |
| `compositor/match_refs.py` | métricas vs refs (`metrics`, `palette`, `report`) + montaje lado a lado |
| `render_all.py` | estiliza todos los EXR de un directorio y ensambla el mp4 (15→30 fps blend) |
| `blender/catalog3d.py` | regenera `MUNDO_CATALOGO.md` y `world_catalog.json` |
| `blender/poly_demo.py` | demo del agregado poligonoso |
| `engine/core.py`, `engine/post.py`, `world/`, `assets/*` (skia) | **v1**: sólo se usan `engine.core` (texto/skia en texturas) y `assets/character.py::Rig`. El resto es histórico |
| `refs/` | 14 refs originales + 14 nuevas (`v3_*`) + 5 de estilo Nico (`niko_style_*`) |
| `out/` | videos y stills livianos (`gta_v3_10s.mp4`, `v2_tests/*`) |

**Ejes y unidades:** +X = avance de la calle, +Y = fachadas con tiendas (izquierda de cámara), +Z = arriba. **Metros.** Acera de tiendas y∈[−1.2, 4.0], calzada y∈[−10.8, −1.2], acera opuesta hasta y=−14. Héroe camina a y=2.35. Escala del rig: 420 px = 1.8 m (`S=0.0043`).

---

## 6. FLUJO COMPLETO PARA UN VIDEO NUEVO (paso a paso)
**Paso 0 – Preparar.** Activar el venv (§4), verificar con el smoke test, `git pull`, leer `MUNDO_CATALOGO.md`.
**Paso 1 – Guion y lista de tomas.** Escribir en texto: duración (p. ej. 10–30 s), lugar, hora, clima, personajes, acción por segundos, cámara por segundos, acentos de color (máx. 1 por plano) y sonido (no se genera audio).
**Paso 2 – Escena.** Copiar `blender/make_film.py` a `blender/film_<nombre>.py` y modificar **sólo** lo necesario: guion/`ctl.SEG` (o `anim/controller.py`), `CARS`, `NPCS`, cámara (`cam_track`), luz (`Film.__init__`), assets nuevos en `city.py/detail.py`.
**Paso 3 – Still de prueba (22 s).**
```bash
python blender/film_<nombre>.py --still 3.0 --spp 12            # -> /tmp/claude-0/frames/f0090_.exr  (nombre = f{frame:04d}_.exr, frame = t*30)
python compositor/stylize.py /tmp/claude-0/frames/f0090_.exr /tmp/s.png
python compositor/stylize.py /tmp/claude-0/frames/f0090_.exr /tmp/raw.png --raw     # sólo tone-map, para ver el 3D sin pintar
python compositor/match_refs.py /tmp/s.png --montage /tmp/montaje.png                # métricas + montaje con refs
```
**Paso 4 – Aprobar el still:** (a) `match_refs` dice "dentro del rango GTA IV"; (b) mirar el montaje; (c) checklist §11. Si falla, corregir **en este orden**: cámara/composición → luz → materiales/detalle → compositor.
**Paso 5 – Lote en segundo plano (≈25 s/frame):**
```bash
nohup python blender/film_<nombre>.py --frames 0 150 --fps 15 --spp 14 --out /tmp/claude-0/frames > /tmp/claude-0/film.log 2>&1 &
# frames = duración_s*15 (10 s -> 0..150). Seguimiento: grep "^frame" /tmp/claude-0/film.log | tail -1
```
Si el contenedor se reinicia, comprobar `pgrep -f make_film` y `ls /tmp/claude-0/frames | wc -l`; **reanudar** con `--frames <último+1> 150` (los EXR ya hechos no se tocan).
**Paso 6 – Estilizar + ensamblar:** `python render_all.py /tmp/claude-0/frames gta_<nombre>.mp4` (estiliza con 3 procesos y llama a ffmpeg: `minterpolate=fps=30:mi_mode=blend`, `-crf 23`, `yuv420p`, `+faststart` → `out/gta_<nombre>.mp4`).
**Paso 7 – Revisión:** extraer 4 frames (`ffmpeg -ss T -i out/x.mp4 -frames:v 1 f.png`), montaje 2×2, `ffprobe` (duración ≈ 9.97–10.0 s, 30 fps, 1920×1080), revisar fantasmas en los primeros segundos y artefactos de carteles.
**Paso 8 – Entrega y persistencia:** `python blender/catalog3d.py`, `git add -A && git commit && git push origin <rama>`; enviar al usuario mp4 + documentos + montaje. **Nunca** entregar sin haber visto los frames.

---

## 7. BIBLIOTECA DE TOMAS, LUZ, CLIMA Y ESCENAS GTA

### 7.1 Cámaras (parámetros de `cam_track`/`make_film.py`; lente en mm)
| Toma | Posición relativa al sujeto | Objetivo | Lente | Notas |
|---|---|---|---|---|
| **3ª persona GTA (usada)** | detrás-derecha: (−5.0, −4.6, 2.2) | 11 m delante, y−2.0, z 2.3 | 22 | mirar por la calle = **máxima profundidad**; resorte `wn=3`; handheld ~1 cm |
| Mirar vitrina (giro) | acerca (+1.4) y hacia la pared | pared y+0.6 | 22 | interpolada con `f = yaw/76` |
| **Contrapicado "arte oficial"** | cámara a 0.6 m del suelo, a 2.5 m del sujeto | cara/pecho | 35–50 | sujeto grande, cielo al fondo, rim cálido; imitar `arte2d_3/arte2d_7` |
| Sobre el hombro | 0.4 m detrás-derecha, a 1.6 m de altura | lo que mira | 35 | primer plano de hombro desenfocado (DOF f/2.8) |
| Persecución en auto (tras el auto) | (−7, 0, 2.4) | auto | 28 | ruedas con `set_car(..., wheel_rot=-x/0.34)`, faros/luz de freno |
| Plano de auto lateral | (x, −9, 1.2) | auto | 50 | taxi/auto pasando; ideal para bocina visual |
| Plano aéreo/helicóptero | z=40, cabeceo 55° | calle | 28 | skyline y puente al fondo |
DOF: `cam.data.dof.use_dof=True; aperture_fstop=5.6; focus_distance = distancia al sujeto` (ya implementado).

### 7.2 Luz, hora y clima (todo en `Film.__init__`)
| Ambiente | Sol (energía/color/elevación/azimut) | Cielo (Nishita) | Compositor | Notas |
|---|---|---|---|---|
| **Llovizna al atardecer (v3)** | 6 / `#ffb878` / 9° / 38° | strength 1.2 | `rain=1.0`, niebla dorada | asfalto mojado `wet_asphalt(puddle=0.45)` |
| Mediodía soleado sucio | 9 / `#fff0d8` / 55° / 120° | 1.0 | `rain=0` | sombras cortas y duras; subir `target_val` a 0.5 |
| Amanecer brumoso | 4 / `#ffcf9a` / 4° / 20° | 1.3 | niebla ×1.4 | contraluz fuerte, god-rays |
| **Noche con neón** | 0 (sin sol) / luna 0.4 `#9ab4ff` | 0.05 | `target_val=0.22`, bloom ×1.3 | farolas 900 W, neones y faros como única luz; `target_sat` 0.30 |
| Tormenta | 1.5 / gris | 0.6 | `rain=2.0`, viñeta fuerte | relámpagos: luz de área 5 frames |
Lluvia: se dibuja en el compositor (`rain_layer`), con 3 capas de paralaje; **no** es geometría.

### 7.3 Escenas GTA típicas — cómo construirlas con lo que ya existe
> Las piezas marcadas **(nuevo)** no existen aún: crearlas con `MB` (cajas/cilindros) y registrarlas en el catálogo. Las plantillas de abajo son **orientativas y no se probaron en render**; los ejemplos de `CARS`/`NPCS`/cámara sí son los usados en v3.
1. **Caminata por la calle (hecha):** `hero_state(t)`, `NPCS`, `CARS`.
2. **Persecución en auto:** 2–4 autos con `vx` alto (10–14 m/s), `y` en carriles, cámara detrás; ruedas a `-x/0.34`; luces de freno; un "bocinazo" = `bump` de 1.5 cm a 40 Hz + flash de luz de faros. *Policía LCPD (nuevo):* `build_car('sedan', '#1c2a4a')` + barra de luces con dos `MB.box` emisivos (rojo/azul) alternando por frame: `E_('#ff2a2a', 30)` si `int(t*6)%2==0` (cambiar color del material o encender/apagar `point_light`).
3. **Pelea/golpe (nuevo):** dos `Hero` con distinto `tag`; poses de golpe: `arm_R≈70, elbow_R≈70, lean≈12, yaw≈20`; vidrios rotos = 30 `uv_quad` de fragmentos con material de vidrio que salen con gravedad `z = z0 + v t − 4.9 t²`; cámara contrapicada 35 mm; shake de 3 cm.
4. **Tiroteo detrás de cobertura (nuevo):** cobertura = caja de concreto/auto; personaje agachado (`lean≈25`, rodillas flexionadas con `knee_L/knee_R`); arma = `MB.box` oscura + fogonazo emisivo 2 frames + `point_light` naranja 300 W; casquillos pequeños; humo = esferas translúcidas (`principled(alpha=0.1)`).
5. **Taxi/parada:** `CARS` con `vx` → 0 y luz de freno; bocina con `honk=[(t0,t1)]`.
6. **Helicóptero (nuevo):** cuerpo `MB` + hélice (disco con alfa girando a 25 rev/s ⇒ en 15 fps es aliasing: usar 2 aspas con motion blur de Cycles `sc.render.use_motion_blur=True`).
7. **Peatones con paraguas (nuevo):** NPC + cono achatado (`MB.cyl r2=0.05`) sobre la cabeza; clave en refs `3d_2`.
8. **Interiores (callejón, escalera, almacén):** cajas para paredes, luces de techo emisivas + `point_light`; estilo de `arte2d_8/arte2d_9` (luz cenital fría, sombra dura).

### 7.4 Cómo animar bien ("como si alguien jugara GTA")
- Velocidades: caminar 1.0–1.4 m/s con aceleración 0.45 s y frenado 0.55 s (`_walk_profile`), cabeza gira **antes** que el cuerpo, paradas con respiración (`breath`), peso lateral (`sway`), mano al mentón/bolsillo (`arm_R/elbow_R`).
- La cámara **sigue con retraso** (resorte crítico `wn≈3`) y se aleja un poco al correr.
- Vida alrededor: ≥8 elementos animados (peatones, autos, papeles, polvo, neones parpadeando, árboles mecidos, semáforo, humo/vapor, lluvia, palomas).
- Bocinas: **esporádicas y lentas**; mostrar con vibración y destello, no con ritmo rápido.

---

## 8. CÓMO AGREGAR O MEJORAR ASSETS
**Reglas:** todo asset es **función determinista** (`seed`), con materiales cacheados por nombre, y se **registra** en `CITY_DATA` o en el catálogo; si no queda en el repo, no existe.
**Plantilla mínima de un prop (patrón real de `city.py`):**
```python
def vending(mb, M, x, y):                       # mb = MB('props'); M = city_materials()
    mb.box(M_('#7a2a2a', 0.5, 0.2), (x, y, 0.95), (0.8, 0.7, 1.9))          # cuerpo
    mb.box(E_('#9ad8ff', 3.0), (x - 0.0, y - 0.36, 1.3), (0.55, 0.02, 0.9))  # pantalla luminosa
    city.CITY_DATA['props'].append(('vending', x, y))
# llamar dentro de build_city y terminar con mb.finish(smooth=False)
```
**Con imagen (cartel/valla/grafiti):** generar PNG en `textures.py` (skia: `sign()`, `led_screen()`, `graffiti()`) → `image_material(name, path, emission=3.0)` → `uv_quad(name, centro, ancho, alto, mat, rot)` (los quads **necesitan UV**; `MB.box` **no** tiene UV, por eso las imágenes van en `uv_quad`/`QB`).
**Fachada nueva:** `building_left/right` con `pal` (`PALS`) y altura; ventanas con marco/dintel/alféizar, escaleras de incendio, tanque de agua, cornisa con dentículos.
**Tienda nueva:** añadir un tipo en `SHOPS`, productos en `product()`, decoración en `interior()`, cartel en `textures.make_all()` y `detail.sign_for()`.
**Auto nuevo:** añadir en `CAR_SPECS` (L, W, H, color, cab) y detalles en `build_car` (faros emisivos, matrícula, taxi con tablero de cuadros). Para más "poligonoso": bisel 2 seg + `smooth=False`.
**Árbol:** `detail.real_tree(x, y, seed)`; para otoño cambiar `leaf` a otra textura (`textures.leaf`).
**Personaje nuevo:** instanciar `Hero(params, tag='npcN_')` con `jacket/jeans/shirt/skin/hair_*`; si es un protagonista distinto, ajustar radios (§2.3) y `leather()`/`noise_material()`.
**Poses:** `Rig.setup(pose, 0, 0)` acepta `yaw, head_yaw, head_pitch, phase, amp, lean, shoulder_twist, bob, sway, stance_w, arm_R/L, elbow_R/L, abd_R/L, knee_R/L, breath, hem_flare`.
**Texturas:** si una textura ya existe en `blender/tex/` no se regenera; borrar el PNG para forzarlo.
**Cables/postes:** `utility_poles(M, xs, y)`; cable individual `wire_curve(name, catenary(a, b, sag), radio, mat)`.

---

## 9. COMPOSITOR (`compositor/stylize.py`) — parámetro por parámetro
Entrada: EXR multicapa con `beauty` (RGBA half), `depth` (V), `normal` (XYZ), `mist` (V). Orden de operaciones y perillas:
| # | Operación | Valor actual | Para más "3D" | Para más "2D pintado" |
|---|---|---|---|---|
| 1 | filmic (Hable) | exposición 1.0 | — | — |
| 2 | pincelada: `bilateralFilter(5,16,3)` mezclada | 55 % | bajar a 30 % | subir a 80 % o usar `cv2.xphoto.oilPainting(img,5,1)` / `ximgproc.guidedFilter` |
| 3 | sombras duras pintadas (máscara de luminancia suavizada σ=2.2, umbral 0.30, borde duro) | oscurece 20 % + tinte frío | umbral 0.25 | umbral 0.38, oscurecer 30 % (sombra de arte oficial) |
| 4 | desaturación + temperatura | ×0.78; luces `+(0.030,0.012,−0.018)`, sombras frías | ×0.9 | ×0.65 + un acento por plano |
| 5 | niebla dorada por `mist` | `#a89e85`, 60 % | 40 % | 75 % |
| 6 | god-rays radiales desde el sol | 6 pasos, 0.55 | 0.3 | 0.8 |
| 7 | tinta fina (Sobel de log-profundidad) | alfa ≤0.40, solo siluetas | 0.15 | 0.6 + engrosar con `dilate` |
| 8 | **calibración automática**: gamma→valor medio 0.40; croma→sat 0.25 | `target_val`, `target_sat` | — | — |
| 9 | toe de negros | `(x−0.035)/0.965` | — | más negros: 0.06 |
| 10 | lluvia (3 capas paralaje) | `rain=1.0` | 0 | 1.5 |
| 11 | bloom 2 radios, viñeta 0.55, grano 0.018 | — | grano 0.01 | grano 0.03 |
**Calibración:** `python compositor/match_refs.py frame.png`. Rangos de aceptación (de las 6 refs 3D ± 15 %): sat 0.17–0.33 · val 0.16–0.57 · negros ≥3 % · p2 ≤ 20 · p98 140–220 · luz más cálida que sombra.
**Pasadas extra para mejorar (verificadas que existen en bpy 5.3; aún no integradas):**
- **Cryptomatte** (`view_layer.use_pass_cryptomatte_object=True`): máscara por objeto → **acentos de color** selectivos (p. ej. saturar sólo el taxi o la chaqueta, desaturar el resto) como en el arte oficial.
- **AO/Shadow** (`use_pass_ambient_occlusion`, `use_pass_shadow`): sombras pintadas más limpias que la máscara por luminancia.
- **Diffuse color** (`use_pass_diffuse_color`): albedo para "planos de color" sin ruido de iluminación.
- **Freestyle** (`scene.render.use_freestyle=True; vl.freestyle_settings.linesets.new('L')`): tinta nativa por borde/crease/contorno (ojo: en pruebas aparecía "strokes set empty" si no hay geometría adecuada).
- **Toon BSDF** (`ShaderNodeBsdfToon`): bandas de luz directamente en el material para personajes (cel parcial).
- **Light Linking** (`object.light_linking`): luces de tienda que sólo iluminan su interior → menos ruido y más control.
- **Pointiness/desgaste** (Geometry > `Pointiness` en Cycles): bordes gastados de metal/ladrillo.
- **Depth of Field** y **motion blur** (`sc.render.use_motion_blur`) para dinamismo en persecuciones.

---

## 10. RENDIMIENTO Y SOLUCIÓN DE ERRORES (todo lo que ya pasó, con la solución)

### 10.1 Rendimiento
- Resolución: **960×540 + escalado cúbico a 1080p** (el compositor suaviza el ruido). Con más tiempo: `--res 1920 1080` (≈4× más lento).
- `--spp 14` + `adaptive_threshold 0.03` + **OIDN**. Más spp sólo si hay ruido en sombras/interiores. Bajar `max_bounces` a 4 si hace falta velocidad.
- **Instanciar/fusionar:** `MB` fusiona cajas por material en un solo objeto (cientos de objetos → decenas). Evitar miles de objetos sueltos; las hojas van en un solo mesh (`QB`).
- Luces: cada `point_light/area_light` cuesta. Mantener < ~150 en vista; usar **Light Linking** o apagar luces fuera de cámara; `use_light_tree=True` (existe en 5.3).
- Lote en segundo plano con `nohup … &` y seguimiento por log; frames independientes (se puede **reanudar** o repartir rangos en 2 procesos si hay más CPU).
- Memoria: la escena completa cabe en 15 GB sin problema.

### 10.2 Errores reales y soluciones
| Síntoma | Causa | Solución |
|---|---|---|
| `enum "OPEN_EXR_MULTILAYER" not found` en `render.image_settings.file_format` | en Blender 5 el multilayer sólo existe en el nodo File Output | para el nodo: `fo.format.file_format='OPEN_EXR_MULTILAYER'` |
| `Scene has no attribute 'node_tree'` | API del compositor cambió | `ng=bpy.data.node_groups.new('comp','CompositorNodeTree'); sc.compositing_node_group=ng`; nodos con `ng.nodes.new(...)`, enlaces `ng.links.new(...)` |
| `file_slots`/`base_path` no existen | File Output 5.x | `fo.directory=...; fo.file_name='f0001_'`; salidas: `fo.file_output_items.new('RGBA','beauty')` (tipos `RGBA`/`FLOAT`/`VECTOR`); enlazar por nombre `ng.links.new(rl.outputs['Depth'], fo.inputs['depth'])` |
| `'ShaderNodeTexSky' … no attribute 'dust_density'` | atributo inexistente en 5.3 | ignorar (try/except en `sky_world`); `air_density` sí existe |
| `material.blend_method` falla | quitado en 5.x | proteger con `if hasattr(m,'blend_method')`; el alfa de Principled ya recorta en Cycles |
| `view_transform` solo 'NONE'/falta Filmic en headless | no hay OCIO completo | tone-map en el compositor (`filmic()` de `stylize.py`) |
| EXR: `p.name` es método; canales `depth.V`, `normal.X/Y/Z`, `mist.V` | OpenEXR 3.5 | usar `p.name()` si es *callable*; ver `read_frame` |
| Skia: colores rojo↔azul invertidos en PNG | `toarray()` devuelve BGRA | `toarray(colorType=skia.kRGBA_8888_ColorType)` (ya en `surf_to_np`) |
| Skia: `grime(amount)` no cambia la intensidad | el alfa del `Paint` no escala la salida del `ColorFilter` | hornear `amount` en la matriz del filtro (hecho en `engine.core.grime`) |
| `'str' object is not callable` en `textures.sign` | el parámetro `text` ocultaba la función `text()` | parámetro renombrado a `label` |
| Skin modifier: la chaqueta termina "corta" / aletas azules bajo el dobladillo | el Skin **no extiende** más allá del vértice raíz | añadir un vértice `hem` por debajo del `waist` (ya hecho) |
| Skin con Subsurf 0: pinchos en piernas | ramas sin suavizar | usar Subsurf **1** + flat shading (§2.2) |
| Interiores de tienda invisibles/oscuros | el interior estaba **dentro** de la caja de ladrillo | fachada superior arranca en z=4.4; local = cavidad con fondo y paredes (`shopfront`), luz puntual dentro |
| Letreros con texto 3D salían **al revés** | rotación de la curva de texto | usar texturas de letrero en `uv_quad` (`textures.sign`) |
| El héroe queda tapado por un NPC | NPC entre cámara y héroe | NPC en y=3.0–3.4 (entre héroe y pared) o fuera de cuadro |
| Un árbol/poste tapa al héroe | pasa delante en el plano de cámara | mover el árbol en x o subir la copa; planificar posiciones frente al guion |
| Fantasmas al inicio del video | `minterpolate mi_mode=mci` con cámara rápida | `mi_mode=blend` (ya en `render_all.py`) |
| `EGL_BAD_MATCH`, `Vulkan 1.1 unavailable`, `CUEW initialization failed`, `strokes set empty` | avisos de GPU/Freestyle sin GPU | **inofensivos**; el render termina |
| Vapor (esferas con alfa) sale como ruido | alfa 0.1 en Cycles con pocas muestras | quitado; usar niebla del compositor o volumen real (backlog) |
| Contenedor reiniciado a mitad del render | el worker se reinicia | el proceso `make_film` puede seguir vivo; comprobar `pgrep` y contar EXR; si murió, reanudar con `--frames N 150` |

---

## 11. CONTROL DE CALIDAD (no entregar sin pasarlo)
**Métrico (automático):** `match_refs.py` → "dentro del rango GTA IV".
**Visual (montaje 2×2 con 4 instantes + lado a lado con `refs/3d_*`):**
- [ ] **Profundidad:** ≥4 planos (poste/árbol de primer plano, héroe+NPC, tráfico, skyline/puente), fuga larga, niebla por capas, DOF.
- [ ] **No plano / no cómic:** se ve textura (ladrillo, asfalto, cuero), reflejos en mojado, sombras duras con borde pintado, tinta fina.
- [ ] **Aire GTA IV:** desaturado/terroso, negros presentes, contraluz dorado o noche con neón, cables/postes/elevado, carteles reales (inglés/cirílico), grafiti, autos sucios con placa "LIBERTY CITY".
- [ ] **Poligonoso:** formas robustas, cuadradas/ovaladas, facetas visibles, bisel, cartulinas en árboles.
- [ ] **Vida:** peatones, autos, papeles, polvo, neones, árboles, semáforo, lluvia; bocinas esporádicas y lentas.
- [ ] **Personaje:** peso al caminar, cabeza gira antes que el cuerpo, ropa de cuero con arrugas, accesorios (cadena, lentes, guantes, jopo).
- [ ] **Técnico:** `ffprobe` 1920×1080, 30 fps, duración pedida; sin fantasmas ni letreros invertidos; tamaño razonable (~10–20 MB por 10 s).
**Honestidad:** si algo no llega (p. ej. realismo facial), decirlo al usuario con el límite concreto (§13); nunca excusarse con "es difícil": diagnosticar el método y cambiarlo.

---

## 12. NUEVAS FORMAS DE DISEÑAR (siguientes mejoras, cómo hacerlas)
1. **Más poligonoso en autos:** perfiles extruidos: crear la silueta lateral como polilínea (x,z) y extruir en y con `bmesh.ops.extrude_face_region`; bisel 2 seg; flat shading; cabina como prisma trapezoidal; faros como cajas emisivas; **ruedas de 12 segmentos**. Texturas de suciedad con `image_material` (alfa).
2. **Fachadas con Geometry Nodes (verificado que existen):** nodo de grupo `GeometryNodeTree` que repite ventanas/balcones/escaleras con *Instance on Points* y variación por *Random Value*; así se generan 100 edificios únicos sin miles de objetos.
3. **Cabello por curvas** (Geometry Nodes, `Curve to Mesh` con perfil plano) o *cards* con alfa; más mechones y volumen para el jopo; para pelo corto estilo Nico, un casco con textura de "rapado" + cejas gruesas.
4. **Arrugas de cuero:** *shape keys* o `Displace` modifier con textura de ruido controlada por el ángulo del codo; añadir brillo especular en pliegues (coat 0.25–0.4).
5. **Cryptomatte → acentos de color** (ver §9) para imitar el arte oficial (un acento por plano).
6. **Volumen atmosférico real:** `Principled Volume` en un cubo de niebla bajo (densidad 0.01–0.03) con luz de sol → god-rays físicos. Costoso en CPU: probar a 480p primero.
7. **Humo/vapor:** `Smoke` con Mantaflow no se probó; alternativa barata: planos con textura de humo (alfa) animados.
8. **Lluvia sobre superficies:** gotas/anillos en charcos como decals animados (skia) y salpicaduras en `uv_quad`.
9. **Simulación de tela/objetos:** `pybullet` ya instalado (caída de papeles, bolsas, casquillos); exportar posiciones por frame a Blender.
10. **Compositor GPU/rápido:** `numba` para el bucle de god-rays/lluvia; `taichi` para filtros pictóricos propios (Kuwahara anisotrópico). **No probados.**
11. **Texto/pantallas animadas:** secuencia de PNG como textura (cambiar `image.filepath` por frame) para pantallas LED que cambian.
12. **Reutilizar el mundo en otras ciudades de GTA:** parametrizar `PALS`, `SHOPS`, `LAYOUT`, `LAMPS`, `TREES` en un JSON por barrio (`world_catalog.json` ya los exporta).

---

## 13. BACKLOG PARA **SUPERAR** ESTE RESULTADO (en orden de impacto)
1. **Héroe más Nico:** aplicar §2.3 (cráneo cuadrado, ceja pesada, mandíbula ancha, cuello/hombros gruesos, cuero con cuello de lana); *poligonoso* nivel 1; pelo corto; barba; comparar con `refs/niko_style_*` y `3d_4/3d_6`.
2. **Autos reales** (perfil extruido, bisel, suciedad, matrícula `plate.png`, retrovisores, luces con vidrio).
3. **Mundo aún más denso:** más tipos de edificio, elevado con tren, andamios, vallas de obra, contenedores, kioscos, cabinas, bancos de piedra, rejas, bocas de metro, grúas y barcos al fondo, Times-Square (muchas vallas LED grandes), más peatones con paraguas.
4. **Mojado y lluvia físicos** (reflejos de neón, anillos de gotas, salpicaduras), niebla volumétrica.
5. **Acentos por Cryptomatte** y sombras con AO/Shadow pass.
6. **Resolución nativa 1080p y más spp** (si hay GPU: Cycles GPU/OptiX; entonces bajar tiempos 10×).
7. **Audio** (bocinas, lluvia, ciudad) — no está incluido; el usuario no lo pidió aún.
8. **Variedad de escenas:** persecución, pelea, tiroteo, interiores, noche con neón, mediodía sucio (§7.3).
9. **Catálogo vivo:** tras cada video, `python blender/catalog3d.py` + commit; añadir miniaturas por asset.

### Qué requeriría más tiempo o GPU (honestidad)
Rostro fotorealista de un personaje real sin modelos humanos existentes; humo/fuego volumétrico de calidad; 4K; escenas de multitudes grandes; todo lo que dependa de **modelado 3D manual** (descartado a propósito).

---

## 14. REFERENCIA RÁPIDA DE COMANDOS
```bash
source ~/venv/bin/activate && cd gta-2d-mundo
python blender/textures.py                                   # texturas (se cachean)
python blender/poly_demo.py                                  # demo poligonoso
python blender/make_film.py --still 3.0 --spp 12             # still t=3.0 s  -> /tmp/claude-0/frames/f0090_.exr
python compositor/stylize.py IN.exr OUT.png [--raw]          # repintar / ver 3D crudo
python compositor/match_refs.py OUT.png --montage M.png      # métricas + montaje con refs
nohup python blender/make_film.py --frames 0 150 --fps 15 --spp 14 --out /tmp/claude-0/frames > film.log 2>&1 &
python render_all.py /tmp/claude-0/frames gta_nuevo.mp4      # estiliza + ffmpeg -> out/gta_nuevo.mp4
python blender/catalog3d.py                                  # catálogo del mundo
```
**Datos clave de la v3:** 10 s · 1920×1080 · 30 fps (render 15 fps, blend) · 960×540 @14 spp · 151 frames · ≈25 s/frame · 17.8 MB · métricas medidas: sat 0.27, val 0.33, negros 9 %, p2 15, p98 185.

*Fin de la guía. Si algo de aquí no basta para reproducir o mejorar el resultado, el chat debe completarlo en este mismo archivo antes de terminar.*
