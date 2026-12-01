# ESTILO_Y_PIPELINE v2 — "GTA-IV 3D→2D pictórico" (documento-prompt para chats nuevos)

> Pega este archivo al inicio de un chat nuevo (con el repo `gta-2d-mundo/`). Léelo entero antes de tocar nada.
> La v1 (skia 2D puro, plana) quedó archivada en `docs_v1/` y **ya no es el camino**.

## 0. Reglas de oro
1. **No regeneres desde cero.** Personaje, ciudad y props son scripts `bpy` deterministas en `blender/`. Impórtalos y mejóralos.
2. **Todo por código, sin IA generativa** (Stable Diffusion, Local Dream, etc. prohibidos: se ven "IA"). Solo Blender (módulo `bpy`),
   numpy/opencv y ffmpeg. Al usuario solo se le entrega la **animación renderizada** (mp4); el mundo vive en el repo.
3. **Nunca se ve plano**: el volumen sale de geometría 3D real (cámara en perspectiva, luz solar baja, profundidad), y el
   *compositor 2D* añade el lenguaje del arte oficial (tinta, planos de color, sombra fría, calidez, croma).
4. No entregar versiones a medias ni excusas ("se parece"): la meta es **superar** a Rockstar combinando su 3D con su arte 2D.

## 1. Brief del usuario (expandido)
- Estilo avanzado que parezca el 3D de GTA IV (Nico realista, ciudad llena de vida y cosas, **profundidad e inmensidad siempre**:
  no una calle plana en dos direcciones) pero **mejor**, fusionado con el arte 2D oficial (composición épica, tinta, color, formas legibles).
- Menos gris que el juego sin perder su alma grisácea: croma +, acentos teal/ocre/óxido/magenta, sombras frías saturadas, luces cálidas.
- Mundo dinámico: basura al viento, polvo en el aire, autos que tocan bocina (esporádico y lento), peatones, neones que parpadean,
  árboles que se mecen, humo/vapor. Personaje que se mueve **como si alguien jugara GTA IV** (acelera, frena, gira la cabeza, mira vitrinas).
- Separar **mundo** (persistente, se guarda) de **animación** (salida liviana). Documentar para que cualquier chat continúe y mejore.
- Pedido de la primera animación: personaje con chaqueta robusta, jeans, botas, camisa gruesa, cadena dorada, lentes, peinado
  extravagante, caminando y mirando productos de tiendas, ciudad viva alrededor, 10 s.

## 2. Referencias (en `refs/`, 14 imágenes)
3D (`3d_*`): contraluz dorado/bruma (3d_1), puente/grúas/lluvia (3d_2,3d_3), cámara 3ª persona detrás del héroe con calle en fuga
(3d_5,3d_6), Times-Square denso (3d_6). Arte 2D (`arte2d_*`): tinta gruesa en sombra, tres tonos por forma, sombra fría
saturada, rim cálido, paleta oliva/ocre/teal, contrapicado y diagonales, chaquetas bomber con rayas.

## 3. Arquitectura v2
```
blender/common.py    reset(), materiales procedurales (ladrillo, concreto, asfalto, degradé, emisivos), MeshBuilder MB, cielo Nishita
blender/hero.py      Hero: esqueleto FK (assets/character.py::Rig) -> grafos Skin+Subsurf (chaqueta, jeans), cabeza esculpida por código
                     (nariz, brow, mentón, barba por atributo), pelo/jopo con degradé, lentes, cadena, botas, puños. tag= para NPC
blender/city.py      cañón urbano: fachadas con tiendas (vitrinas emisivas, productos, toldos, neón en texto 3D), fachadas opuestas,
                     farolas con luz, árboles, hidrantes, buzón, bolardos, semáforo, autos (taxi/sedán/SUV/furgón), skyline y puente
blender/make_film.py guion v2, cámara 3ª persona con resorte, tráfico, NPC, FX (polvo, papeles); render Cycles -> EXR multicapa
                     (beauty, depth, normal, mist) por frame
compositor/stylize.py repintado 2D (ver §5)  ·  engine/post.py bloom/grade/viñeta/grano  ·  assets/ + world/ = v1 skia (carteles/refs)
```
Ejes: +X marcha, +Y tiendas (izquierda de cámara), +Z arriba. Calle: acera tiendas y∈[-1.2,4], calzada y∈[-10.8,-1.2], fachadas opuestas y=-14.
Hero camina a y=2.35. Escala del rig: 420 px = 1.8 m (S=0.0043).

## 4. Render (valores exactos)
Blender `bpy 5.3.0`, Python 3.13, **sin GPU**. Cycles CPU, 14 spp, adaptive 0.03, OIDN, bounces 5 (diff 2, gloss 3, trans 2), 960×540 → upscale 1920×1080.
~19 s/frame (4 CPU). Se renderizan 15 fps (151 frames) y se interpola a 30 fps con `ffmpeg minterpolate` (mci). Sol: energía 7, `#ffc98a`, elevación 9°,
azimut 38° (delante-izquierda: contraluz dorado); cielo Nishita fuerza 1.7. Cámara: lente 24 mm, DOF f/5.6 enfocado en el héroe, posición detrás-derecha
a 5.2 m / 2.4 m de altura, spring wn=3, handheld de ~1 cm. Vista: Filmic/AgX en Blender; el EXR sale lineal, la curva filmic se aplica en el compositor.
Pasadas: Image, Depth, Normal, Mist (start 5 m, depth 220 m) vía nodo File Output (multilayer EXR 16 bit).
API Blender 5.x: `scene.compositing_node_group`, `fo.file_output_items`, formato `OPEN_EXR_MULTILAYER`; EEVEE inviable sin GPU (85 s/frame).

## 5. Compositor pictórico (`compositor/stylize.py`)
filmic → `bilateralFilter` + `edgePreservingFilter` (planos pintados) → bandas de luz parciales (6 bandas, mezcla 45 %) → croma ×1.28,
sombras `+(0.02,0.04,0.12)` y luces `+(0.12,0.06,-0.03)` → niebla por mist (`#cdc7b3`, 55 %) → **tinta**: bordes de profundidad (log-depth Sobel) +
normal suavizada, grosor menor con la distancia, color `#140d1f` → upscale cúbico → `engine/post.py::grade` (bloom 0.5, viñeta 0.38, grano 0.012, CA 0.6).

## 6. Herramientas usadas / recomendadas
Usadas: **bpy 5.3**, **OpenEXR**, **opencv-python-headless**, **numpy/scipy**, **opensimplex**, **skia-python** (v1/carteles), **ffmpeg**, Pillow.
Instaladas y verificadas (ver `tools_report.md`): trimesh, manifold3d, pymeshlab, pybullet, moderngl (EGL), taichi, numba, noise, colour-science, shapely.
Recomendadas para subir el nivel: **MPFB2 / MakeHuman** (humanos realistas, requiere añadir el repo), kits CC0 de ciudad (Kenney, Poly Haven vía `add_repo`),
**Freestyle** de Blender para tinta nativa, **cabello por curvas/partículas** (Geometry Nodes), **Geometry Nodes** para fachadas/escaleras de incendio,
volumen atmosférico real en el mundo, **taichi/numba** para acelerar el compositor, **moderngl** para luces por píxel, EEVEE si hay GPU, lluvia/mojado con reflejos.

## 7. Cómo reanudar en un chat nuevo
1. `python -m venv --system-site-packages v && pip install bpy OpenEXR opencv-python-headless numpy scipy opensimplex skia-python pillow` (+ `apt install libegl1 libopengl0`, ffmpeg).
2. Lee `MUNDO_CATALOGO.md` / `world_catalog.json`. 3. Prueba: `python blender/make_film.py --still 3.0 --spp 16` y `python compositor/stylize.py /tmp/frames/f0090_.exr out.png`.
4. Mejora UN asset a la vez (hero → rostro/ropa; city → fachadas), re-renderiza stills, compara con `refs/`. 5. Render por lotes en segundo plano (`--frames A B --fps 15`).
6. `ffmpeg` (ver §8) y commit. Nada se pierde: todo es código.

## 8. Ensamblado
```
python blender/make_film.py --frames 0 150 --fps 15 --spp 14 --out FRAMES
python compositor/stylize.py  (bucle sobre FRAMES/f####_.exr -> out/styled/s####.png; ver render_all.py)
ffmpeg -framerate 15 -i out/styled/s%04d.png -vf "minterpolate=fps=30:mi_mode=mci" -c:v libx264 -crf 22 -pix_fmt yuv420p out/gta_v2_10s.mp4
```

## 9. Checklist anti-plano
Cámara en perspectiva con fuga larga · sol bajo y contraluz · niebla por profundidad · ≥3 planos (primer plano: farola/árbol, medio: héroe+NPC, fondo: skyline+puente) ·
DOF · tinta variable · luz cálida vs sombra fría · vida: peatones, autos, papeles, polvo, neones · héroe con peso (acelera, frena, gira cabeza antes que cuerpo).

## 10. Estado honesto y backlog (prioridad)
1. **Héroe**: modelo procedural aún estilizado (no realista): rostro/manos/ropa muy simples; sin arrugas ni pelo por mechones. Subir con MPFB2 o escultura procedural más fina, shape keys de arrugas, tela con pybullet.
2. **Ciudad**: fachadas modulares correctas pero repetitivas; faltan elevado oxidado, vallas, mugre en suelo, charcos/lluvia, anuncios grandes tipo Times Square, interiores de tiendas con detalle.
3. **Autos**: cajas biseladas; modelar carrocerías reales. 4. **Peatones**: reutilizan el rig del héroe, poca variedad. 5. Bocinas solo visuales (vibración); falta audio.
6. Humo/vapor volumétrico (se quitó el vapor por ruido). 7. Resolución: render 960×540 + upscale; con más tiempo ir a 1920×1080 nativo y más spp.
