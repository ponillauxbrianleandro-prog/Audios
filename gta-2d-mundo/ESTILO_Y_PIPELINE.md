# ESTILO_Y_PIPELINE — "GTA-IV 2.5D por código" (documento-prompt para chats nuevos)

> Pega este archivo al inicio de un chat nuevo junto con el repo. Léelo entero antes de dibujar nada.

## 0. Regla de oro
**No regeneres desde cero.** El mundo, los personajes y los assets ya existen como código en este repo
(`gta-2d-mundo/`). Tu trabajo es **importarlos, mejorarlos y animarlos**. Cada mejora debe quedar guardada
en `assets/` y reflejada con `python catalog.py` (→ `world_catalog.json`, `MUNDO_CATALOGO.md`).
Al usuario solo se le entrega la **animación renderizada** (mp4 liviano); el mundo se queda en el repo.

## 1. Brief del usuario (expandido y ordenado)
- Estilo 2D avanzado, **generado 100 % por código**, que se vea como el 3D de GTA IV (composición baja y profunda,
  torres densas, niebla, bloom, brutalismo, ladrillo/concreto, farolas, carteles, caos urbano) **pero mejor**:
  mezclar con el arte 2D oficial de GTA IV (tinta, planos pintados, sombras frías, luces cálidas, poses épicas).
- **Menos gris que el juego, sin perder el alma grisácea**: chroma +15 %, acentos teal / ocre / óxido / magenta.
  Las formas deben leerse mejor que en el 3D.
- Nada de "no se puede / se parece": la meta es **superar** a Rockstar combinando 3D + 2D. Nunca entregar versiones a medias.
- Mundo vivo y dinámico: basura al viento, polvo, vapor, palomas, autos que tocan bocina (esporádico y lento),
  neones que parpadean, peatones, semáforos, árboles que se mecen. El personaje se mueve **como si alguien jugara GTA IV**
  (aceleración, paradas, giro de cabeza, mirar vitrinas). **Prohibido que se vea plano.**
- **Prohibido** usar generadores de imagen IA (Stable Diffusion, Local Dream, etc.): se ve "IA". Solo render procedural clásico.
- Separar **mundo** (persistente, en repo) de **animación** (salida). Documentar todo para reutilizar.

## 2. Análisis de las 14 referencias (en `refs/`)
**3D (`refs/3d_1..6`)** — tomar: contraluz con sol bajo y bruma dorada (3d_1), lluvia/humedad y reflejos, líneas de fuga
fuertes y calle en perspectiva (3d_2, 3d_5, 3d_6), estructuras elevadas oxidadas y neón/arcades bajo vigas (3d_3),
densidad de torres con ventanas encendidas, carteles Times-Square, farolas de globo, cámara 3ª persona (3d_6).
**Arte 2D (`refs/arte2d_1..8`)** — tomar: contorno de tinta grueso en sombra y fino en luz, 3 tonos por forma con sombra
fría saturada (violeta/azul), rim light cálido, siluetas heroicas (chaqueta bomber con rayas, chándal, chaleco motero),
paleta ocre-verde oliva-teal, composición diagonal/contrapicado, fondos desaturados y personajes saturados.
**Mejora propia** — más color y legibilidad; luz solar volumétrica; cada objeto con AO de contacto + sombra proyectada.

## 3. Receta visual (valores concretos — `engine/core.py`)
- Luz clave: arriba-izquierda `LIGHT=(-0.58,-0.81)`, cálida `#ffd79a`. Sombra fría `#3a4a8a`, profunda `#4a2f6a`. Tinta `#120d16`.
- `tone(base)` → (luz, medio, sombra, profunda). `cel()` = gradiente de volumen + **media luna de sombra dura** (offset de path
  con `skia.Op` diferencia) + media luna de luz + **rim light** + tinta (2–3 px; ×1.9 en el lado de sombra).
- Materiales: `brick_wall` (variación por ladrillo + mortero), `grime()` (ruido Perlin→alfa; el alfa se hornea en la matriz del
  ColorFilter, NO en el alfa del Paint), `streaks()`, `glow()` aditivo, `cone_light()`.
- Perspectiva atmosférica: capas lejanas con `fog_overlay` (teal-gris); sol bajo con rayos en `world/street.py::build_sky`.
- **Perspectiva 2.5D**: mundo plano 4300 px + homografía (`World.matrix`, k=0.20, horizonte y=400, VP a la derecha). La calle
  "fluye" bajo una cámara oblicua; todo (vectores y capas) se dibuja en coordenadas de mundo dentro de la homografía.
- Post (`engine/post.py::grade`): bloom 2 radios, curva de contraste, split-tone (sombras azul-violeta / luces ámbar), saturación 1.12,
  aberración cromática radial suave (0.7), viñeta, grano animado. Para video, el grano sube el bitrate: usar crf 24.
- Personaje (`assets/character.py`): **rig 3D proyectado a 2D** (a=adelante, b=arriba, c=derecha, `yaw` giro del cuerpo,
  `head_yaw`). Permite caminar de perfil, dar la espalda a la vitrina y girar 3/4. Piezas ordenadas por Z. Ropa = `CHAR_PARAMS`.

## 4. Pipeline
`python render.py --sheet | --still T | --video` (4 procesos, ≈100 s para 300 frames 1080p; `GTA_SCALE=0.667` → 720p).
Capas: cielo → skyline lejano (paralaje .10) → skyline medio + puente + grúas (.28) → plano de calle en perspectiva
(fachadas, tiendas, acera, calzada) → NPC → héroe → mobiliario → farolas/árboles → vapor/basura → autos (carril lejano, cercano) → cables → polvo → grade.
Todo animado es **función pura de t** (reproducible): `anim/controller.py` (guion del héroe, cámara con resorte crítico, autos, peatones).

## 5. Herramientas (GitHub / PyPI) usadas y recomendadas
Usadas: **skia-python** (rasterizador, paths, `skia.Op`, shaders, blur, homografía), **numpy**, **opencv-python-headless** (bloom/remap),
**opensimplex** (viento), **scipy** (ConvexHull para cabeza/pelo), **ffmpeg** (video), Pillow. Instaladas pero sin uso aún:
pycairo, numba, scikit-image, shapely, svgpathtools, colour-science, imageio-ffmpeg; `bpy` (Blender como módulo) descargable
(solo apoyo: bake de AO/normal-maps o Freestyle para estudiar contornos).
Recomendadas a probar: **moderngl** (+EGL headless, shaders de luz/AO en GPU), **taichi** (partículas/luz volumétrica),
**pyvips**, **vsketch / drawsvg** (trazo estilo plotter), **paper.js / @napi-rs/canvas** (Node), **pycairo** (tinta de grosor variable real),
**numba** (acelerar `grade`), **shapely** (offset de contornos), mapas de normales fake + iluminación 2.5D por píxel (técnica "Sprite Lamp").
Descartadas por el usuario: cualquier generador de imágenes con IA.

## 6. Cómo arrancar en un chat nuevo
1. `pip install skia-python numpy scipy opencv-python-headless opensimplex pillow` (+ `apt install libegl1`), ffmpeg en el sistema.
2. Lee `MUNDO_CATALOGO.md` y `world_catalog.json`. 3. `python render.py --still 3.0` para ver el estado actual.
4. Mejora **un asset a la vez** en `assets/`, re-renderiza stills, itera hasta que no se vea plano. 5. `python catalog.py`. 6. commit.

## 7. Checklist anti-plano
Volumen (gradiente + sombra dura + luz dura + rim) · tinta variable · AO de contacto · sombra proyectada · niebla por profundidad ·
paralaje ≥3 capas · ≥8 animaciones ambientales · luz cálida contra sombra fría · suciedad sin "camuflaje" (grime bajo y fino) ·
personaje con peso (acelera, frena, gira cabeza antes que cuerpo).

## 8. Estado y backlog (honesto)
v1.0: mundo de 6 tiendas, 23 assets, héroe con caminata/giro/mirar, tráfico con bocina visual, NPC, FX. **Por mejorar (prioridad):**
1. Héroe de espalda y cabeza: forma de casco/pelo muy "bloque"; rehacer pelo con mechones individuales y cráneo más expresivo; torso con hombros/caída de tela reales; manos.
2. Árboles: follaje aún "blobs"; hojas individuales y luz traslúcida. 3. Autos: más carrocería (reflejos de entorno, perfil por modelo).
4. Peatones: rig propio simplificado, más variedad. 5. Lluvia/mojado con reflejos (parámetro ya previsto). 6. Sombras de edificios sobre la acera
en tiempo real. 7. Audio (bocinas, ambiente) — no incluido. 8. Normal-maps fake + luces por píxel para profundidad real.
