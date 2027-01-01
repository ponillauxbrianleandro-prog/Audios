# Palabras técnicas de arte y dónde buscar más

Son puntos de partida: cada término se investiga, se convierte en efecto dentro de Kernel y se mide. Lo que no sirva se descarta.

## A. 2D realista / pintura digital
valores (value structure), notan, tres valores, bordes perdidos y encontrados (lost and found edges), jerarquía de bordes, imprimación, underpainting, grisalla, veladura (glazing), scumbling, impasto, alla prima, temperatura de color, sombra propia y arrojada, terminador, luz rebotada, oclusión, subsuperficie pintada (halo rojizo en el terminador), acento especular, variación de matiz en la piel (zonas amarilla, roja y azulada del rostro), composición por masas, perspectiva atmosférica, economía de pincelada.

## B. 2D cartoon / anime / cómic
línea de acción, silueta legible, formas primarias/secundarias/terciarias, straights against curves, squash and stretch, grosor de línea variable, línea coloreada (color trace), cel de dos tonos, sombra dura con borde diseñado, kage, brillo de pelo en banda (angel ring), ojo por capas (iris, pupila, reflejo, sombra del párpado), model sheet, hoja de expresiones, smear frames, tramado (screentone), hatching y cross-hatching, paleta limitada, rim light gráfico, fondos pintados contra personaje plano.

## C. 3D realista
PBR metallic/roughness, mapas de albedo/normal/roughness/AO/altura, micronormales de poros, subsurface scattering y transmitancia, capa de humedad (clearcoat / doble lóbulo especular), sudor por máscara de flujo, córnea con refracción, línea lagrimal (tearline), oclusión del ojo, pelo por hebras y hair cards, modelo Marschner, especular anisotrópico, baby hairs, baking de alto a bajo polígono, retopología, densidad de texel, blendshapes / FACS para expresiones, mapas de arrugas, simulación de tela, LOD, GI, SSR, SSAO, niebla volumétrica, trazado de caminos.

## D. 3D estilizado
texturas pintadas a mano, gradient mapping, pintura por posición y curvatura, pinceladas en textura, formas exageradas, bordes biselados grandes, normales editadas a mano (face normals transfer), rampas de luz, fresnel estilizado, contornos por casco invertido, matcap, paletas por zona, vertex paint, trim sheets, atlas, partículas dibujadas.

## E. 2D con 3D (híbrido / NPR)
cel shading con umbral por máscara (ILM/SSS map), contorno por casco invertido y por detección de bordes, ancho de línea por color de vértice, control artístico de normales, luz propia por personaje, animación en pasos (en doses), deformación no uniforme de huesos, pintura proyectada (camera projection), matte painting, filtro Kuwahara, efecto de pincelada en espacio de pantalla, texturas de boiling lines, impact frames, paralaje de capas 2.5D.

## F. Luz, cámara y color
clave/relleno/contraluz, relación de luces, Rembrandt, split, luz práctica, HDRI, temperatura mixta, profundidad de campo, distancia focal, encuadre, regla de mirada, etalonaje, LUT, tonemapping (ACES, AgX), bloom, grano, aberración cromática (con moderación).

## G. Rostro y expresión
unidades de acción FACS (AU1, AU4, AU6, AU12…), asimetría, micromovimiento de ojos (sacadas), parpadeo, dirección de mirada, reflejo ocular (catchlight), humedad de labios, color por zonas, cejas por pelos.

## H. Criaturas (caninos y herbívoros infectados)
anatomía comparada, digitígrado, ciclos de marcha (paso, trote, galope), musculatura superpuesta, pelaje por shells y cards, sarna y calvas, heridas por capas (decals), carne expuesta con SSS, extremidades parasitarias con simulación secundaria, IK de patas, mezcla de animaciones, ragdoll.

## I. Mundo y estructuras
kit modular, trim sheets, decals de desgaste, narrativa ambiental, vertex blending, height blend, scattering procedural, MultiMesh, occlusion culling, probes de reflexión, lectura de siluetas y puntos de referencia, iluminación que guía al jugador.

## J. Supervivencia y disparos
bucle de juego, economía de recursos e inventario, director de tensión y ritmo, cobertura, punto débil, hit reaction, retroceso, cadencia, dispersión, recarga por partes, mejora de armas por módulos, IA con máquina de estados o árbol de comportamiento, manada (flocking, flanqueo), percepción (oído, vista, olfato), guardado, dificultad.

## K. Armas ficticias y sonido
diseño modular (cuerpo, cañón, carga, empuñadura), silueta reconocible, mecanismo visible animado, audio por capas (transitorio, cuerpo, cola, mecánica), variación aleatoria, reverberación por zona, foley, audio posicional, oclusión.

## Dónde seguir buscando
Aparecieron en búsquedas del 01/01/2027:
- Godot, materiales (subsurface, clearcoat, Alpha Hash para pelo): https://docs.godotengine.org/en/latest/tutorials/3d/standard_material_3d.html
- Capcom, trazado de caminos y pelo por hebras en RE Requiem (GDC 2026): https://www.docswell.com/s/CAPCOM_RandD/5DM2NL-gdc2026-implementing-real-time-path-tracing-in-re-engine
- 80 Level sobre RE Engine: https://80.lv/articles/resident-evil-requiem-shows-the-full-potential-of-capcom-re-engine
- Guilty Gear Xrd, aspecto 2D en 3D (GDC 2015): https://www.ggxrd.com/Motomura_Junya_GuiltyGearXrd.pdf y https://gdcvault.com/play/1022031/GuiltyGearXrd-s-Art-Style-The
- MPFB2, personajes para Blender (código GPL; recursos declarados CC0: verificar LICENSE antes): https://github.com/makehumancommunity/mpfb2
- Riot, guía de arte de personajes: https://riotgames.com/en/artedu/character-art · foro Polycount: https://polycount.com

Conocidas, sin chequear en esta tanda (verificar al usarlas): GDC Vault; «Advances in Real-Time Rendering» (advances.realtimerendering.com); blog.selfshadow.com (cursos PBR de SIGGRAPH); iquilezles.org; GPU Gems (developer.nvidia.com); 3D Game Shaders For Beginners (github.com/lettier); gurneyjourney (James Gurney, *Color and Light*); manual de Krita; manual de Blender; ArtStation; Pinterest y Sketchfab (solo para mirar; respetar licencias); listas «awesome-*» de GitHub.
