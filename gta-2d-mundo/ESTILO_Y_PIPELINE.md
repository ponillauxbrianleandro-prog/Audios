> ➜ **Guía completa paso a paso: `GUIA_MAESTRA_VIDEOS_GTA.md`** (incluye el agregado "poligonoso", la ficha de personaje estilo Nico, instalación, errores y backlog).

# ESTILO_Y_PIPELINE v3 — "GTA IV 3D→2D pictórico" (documento-prompt para chats nuevos)

> Pega este archivo al inicio de un chat nuevo (con el repo `gta-2d-mundo/`). Léelo entero antes de tocar nada.
> v1 (skia plano) y v2 (cartoon saturado violeta) están archivadas en `docs_v1/` y **fueron rechazadas**: no repetir esos errores (§1).

## 0. Reglas de oro
1. **Prohibido plano.** El volumen sale de **geometría 3D real** + luz física (Blender `bpy`), no de rellenos 2D. La capa 2D solo añade lo que añade Rockstar.
2. **Se parece a GTA IV, no a un cómic.** GTA IV es **terroso, desaturado, sucio, denso y oscuro** (medido en §2). Cada render debe pasar `compositor/match_refs.py`.
3. **No regeneres desde cero**: todo (ciudad, héroe, props, texturas) son scripts deterministas. Mejóralos.
4. Todo por código, **sin IA generativa**. Al usuario solo se entrega la animación + documentos; el mundo vive en el repo.
5. Nunca entregar sin revisar stills lado a lado con las referencias (`match_refs.py --montage`).

## 1. Qué salió mal antes (para no repetirlo)
- v1: 2D vectorial plano. - v2: paleta saturada violeta/cian (sat≈0.5, sin negros), filtro de repintado que borraba textura, tiendas vacías,
  árboles de esferas lisas, ningún detalle típico de GTA. → v3 corrige con realismo físico + detalle de calle + calibración numérica.

## 2. Ingeniería inversa cuantitativa de las 14 referencias (`refs/`)
| ref | sat | valor | negros | p2–p98 | luz/sombra (R−B) | paleta |
|---|---|---|---|---|---|---|
| 3d_1.jpg | 0.18 | 0.57 | 3% | 1–221 | +11 / +5 | #a6a299 #86827a #5b5558 #cdcfc6 #221f1e |
| 3d_2.jpg | 0.17 | 0.45 | 3% | 19–205 | -0 / -4 | #5b7066 #435249 #7e9286 #afc0b0 #242d2a |
| 3d_3.jpg | 0.23 | 0.16 | 53% | 0–137 | +11 / +0 | #080705 #282520 #77736e #4c4943 #b4ada5 |
| 3d_4.jpg | 0.29 | 0.34 | 16% | 5–192 | +25 / +3 | #837568 #2e2d26 #131312 #534d47 #b1ab9f |
| 3d_5.png | 0.33 | 0.42 | 8% | 14–222 | +10 / -16 | #293845 #9f9883 #171c20 #586673 #c9d7cf |
| 3d_6.jpg | 0.32 | 0.42 | 3% | 20–175 | +15 / +11 | #8a704e #665a43 #a1a895 #22221c #433d2e |
| arte2d_1.jpg | 0.23 | 0.23 | 40% | 0–207 | -6 / -0 | #000204 #17282e #334245 #6f7976 #b2cdbd |
| arte2d_2.jpg | 0.08 | 0.75 | 4% | 17–255 | +0 / +22 | #d4d5d4 #f6f6f6 #b6b0aa #221d19 #6e584c |
| arte2d_3.jpg | 0.13 | 0.32 | 0% | 33–189 | +28 / +1 | #272528 #454140 #63625f #9c8b75 #c4b69c |
| arte2d_4.jpg | 0.13 | 0.57 | 13% | 10–255 | +0 / -2 | #f8fbfa #c0c3c2 #151918 #737573 #40413f |
| arte2d_5.jpg | 0.07 | 0.64 | 6% | 2–255 | +0 / +1 | #939393 #f5f5f5 #c0c0c0 #333936 #0e1213 |
| arte2d_6.jpg | 0.21 | 0.45 | 0% | 28–214 | -14 / -13 | #5e7777 #3f5159 #869691 #22282b #c4d4d0 |
| arte2d_7.jpg | 0.05 | 0.70 | 0% | 54–255 | +0 / +4 | #969696 #f6f6f6 #c8c7c6 #5e6755 #353b37 |
| arte2d_8.jpg | 0.29 | 0.36 | 1% | 26–176 | +50 / +7 | #6a5843 #24221e #42392f #988167 #c1ae96 |

**Reglas derivadas** (3D): saturación media **0.17–0.33** (objetivo 0.25) · valor medio **0.16–0.57** (objetivo 0.40) · **3–53 % píxeles casi negros** ·
p2≈0–20, p98≈140–220 · luces **cálidas** (R−B +10…+25) y sombras **neutras/ligeramente frías** (−16…+11) · paleta de **grises pardos, oliva, teal sucio, azul acero y negros**.
**Arte oficial**: casi monocromo + **un acento** (rojo/amarillo/verde), cielos blancos, siluetas oscuras, sombra dura con borde pintado, rim cálido, contrapicado, personajes más saturados que el fondo.
**Detalles de calle que siempre aparecen**: asfalto agrietado/parchado, doble línea amarilla, charcos y mojado con reflejos, llovizna, niebla en capas, sol bajo con halo, puentes/vigas elevadas oxidadas con remaches,
postes de madera con cables y transformadores, grúas, torres con miles de ventanas, vallas LED tipo Times Square, carteles (también en cirílico), toldos, escaleras de incendio, tanques de agua, ladrillo manchado,
grafiti, hidrantes, bolardos, semáforos, autos sucios con placa "LIBERTY CITY", peatones, árboles con ramas reales. **Personajes**: cuero marrón, tela mate, guantes sin dedos, barba corta, arrugas profundas, sombra dura en la cara.

## 3. Arquitectura (v3)
```
blender/common.py    reset(), materiales PBR (ladrillo/concreto/asfalto MOJADO con charcos/cuero/degradé/emisivos/imagen), MeshBuilder MB, cables, cielo Nishita
blender/textures.py  texturas skia -> blender/tex/*.png: letreros (EN/cirílico), vallas LED, pantallas TV, grafitis, hoja con alfa, chorreaduras, matrícula
blender/detail.py    árboles reales (tronco+ramas+520 hojas con alfa), postes+cables, viaducto elevado oxidado con remaches, vallas LED, grafitis, decals, letreros
blender/city.py      cañón urbano: fachadas con locales HUECOS (interior real), tiendas llenas (estantes, productos, TV con imagen, maniquíes, fruta, guitarras, sillas),
                     toldos, farolas con luz, hidrantes, buzón, bolardos, semáforo, autos (taxi/sedán/SUV/furgón), skyline y puente
blender/hero.py     Héroe: esqueleto FK (assets/character.py::Rig) -> Skin+Subsurf (chaqueta de CUERO, jeans), cabeza esculpida por código, jopo teñido, lentes, cadena, guantes, botas
blender/make_film.py guion, cámara 3ª persona (22 mm, DOF), tráfico, NPC, FX; render Cycles -> EXR multicapa (beauty, depth, normal, mist)
compositor/stylize.py v3 repintado calibrado · compositor/match_refs.py métricas vs refs · render_all.py ensamblado · blender/catalog3d.py catálogo
```
Ejes: +X marcha, +Y tiendas, +Z arriba (m). Calle: acera tiendas y∈[-1.2,4] · calzada y∈[-10.8,-1.2] · opuesta y=-14. Ground floor de tiendas: cavidad real (y 3.7→6.0).

## 4. Receta de render (valores exactos)
`bpy 5.3.0`, Python 3.13, **sin GPU**: Cycles CPU, 14 spp, adaptive 0.03, OIDN, bounces 5; 960×540 → 1920×1080. ~22 s/frame; se renderizan 15 fps (151 frames) y se mezcla a 30 fps (`minterpolate=blend`).
Sol `#ffb878` energía 6, elevación 9°, azimut 38° (delante-izquierda, contraluz dorado); cielo Nishita 1.2. Cámara: 22 mm, f/5.6 enfocada al héroe, detrás-derecha a 4.6 m y 2.2 m de altura mirando por la calle (profundidad máxima), spring wn=3.
Asfalto mojado: rugosidad 0.06 en charcos (ruido escala 0.35, umbral 0.45) / 0.70 seco. Pasadas: Image, Depth, Normal, Mist (5→225 m). API Blender 5.x: `scene.compositing_node_group`, `file_output_items`, `OPEN_EXR_MULTILAYER`. EEVEE inviable sin GPU.

## 5. Compositor v3 (`compositor/stylize.py`) — "lo que añade Rockstar"
filmic → pincelada suave (bilateral 5/16/3, mezcla 55 %, conserva textura) → **sombras duras pintadas** (máscara de luminancia suavizada, borde duro, tinte frío) → desaturación ×0.78 + luces cálidas/sombras frías (sin violeta) →
niebla dorada por mist (`#a89e85`, 60 %) → **god-rays** radiales desde el sol → tinta fina (≤0.4) solo en siluetas de profundidad → **calibración automática** de gamma (valor medio 0.40) y croma (sat 0.25) → toe de negros →
llovizna con paralaje → bloom → viñeta 0.55 → grano 0.018. Validación: `python compositor/match_refs.py frame.png --montage out.png`.

## 6. Herramientas
Usadas: bpy 5.3, OpenEXR, opencv, numpy/scipy, skia-python (texturas), opensimplex, ffmpeg, Pillow. Instaladas/verificadas: trimesh, manifold3d, pymeshlab, pybullet, moderngl, taichi, numba.
Siguientes: **MPFB2/MakeHuman** (humanos realistas, requiere `add_repo`), kits CC0 de ciudad/props (Poly Haven, Kenney), Geometry Nodes (fachadas, cabello por curvas), volumen atmosférico real, EEVEE/GPU, Freestyle, telas con pybullet.

## 7. Reanudar en un chat nuevo
1. `pip install bpy OpenEXR opencv-python-headless numpy scipy opensimplex skia-python pillow` (+ `apt install libegl1 libopengl0`, ffmpeg). 2. Lee `MUNDO_CATALOGO.md`. 3. `python blender/textures.py`.
4. `python blender/make_film.py --still 3.0 --spp 12` → `python compositor/stylize.py /tmp/claude-0/frames/f0090_.exr out.png` → `python compositor/match_refs.py out.png --montage m.png`.
5. Mejora UN asset, re-renderiza stills, compara con `refs/`. 6. Lote: `--frames 0 150 --fps 15 --spp 14` en segundo plano; `python render_all.py FRAMES gta_v3_10s.mp4`.

## 8. Checklist anti-plano / anti-cómic
sat 0.17–0.33 · negros ≥3 % · luces cálidas/sombras frías · cámara baja con fuga larga · ≥4 planos (poste/árbol primer plano, héroe/NPC, tráfico, skyline) · reflejos en mojado · niebla por capas · tiendas con productos visibles ·
árboles con hojas y ramas · cables/postes/viaducto · carteles reales · peatones y autos vivos · lluvia · héroe con peso.

## 9. Estado honesto y backlog
1. **Héroe** aún estilizado (formas simples): rostro/manos/ropa lejos de Nico. Solución: MPFB2 + cabello por curvas + arrugas por shape keys. 2. **Autos** = cajas biseladas; faltan carrocerías reales y suciedad.
3. **Fachadas** modulares repetitivas; faltan elevado con tren, andamios, vallas, kioscos, anuncios gigantes, interiores aún más densos. 4. Vapor volumétrico y humo reales. 5. Resolución nativa 1080p y más spp (ruido). 6. Audio (bocinas) no incluido.
