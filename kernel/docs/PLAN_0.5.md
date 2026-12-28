# Kernel 0.5: estado y brechas

Base: `claude/sweet-knuth-32qz5u` (`1744d3c`). Rama: `claude/exciting-hamilton-ib6z2g`. No es una app nueva: amplía Kernel.

## Regla de entrega acordada
El APK se entrega solo con **coincidencia del 100 %** con las referencias. Esa puerta **no está cumplida** (cifras abajo).

## Hecho en 0.5
| Pieza | Dónde | Comprobación |
|---|---|---|
| Buscador: primero en el idioma del pedido, otros idiomas aparte, rechazo de resultados | `research/idiomas.py`, `research/investigate.py` | `test_idiomas.py` |
| 3D sobre cuerpo anatómico CC0 con pose ajustada a puntos observados y 16 rasgos graduables | `pro3d/{anatomia,realista}.py`, `escena_realista.bpy` | `test_anatomia.py` |
| Entrenamiento con referencia decreciente (siempre → cada 3/6/12 → nunca) | `learning/desvanecido.py`, `pro3d/entrenar.py` | `test_desvanecido.py` |
| Perfiles separados de estilo, personaje, ropa y escenario, con versiones y procedencia (datos v4) | `core/perfiles.py` | `test_perfiles.py` |
| Otro personaje, ropa y equipo con el mismo estilo | `pro3d/escenas/bano_explorador.json` | — |
| Cara ajustada a 24 puntos observados (rasgos, gesto y giro de cabeza); pelo, cejas y revólver construidos desde sus contornos observados | `pro3d/anatomia.py` (`ajustar_cara`), claves `puntos_cara`, `pelo_obs`, `revolver.piezas` | `test_anatomia.py` (control negativo con puntos permutados) |
| Luz y manchas observadas pintadas sobre la pared en 3D; el entrenamiento mueve las luces | `pintura_pared`, `pro3d/entrenar.py` | — |
| Plano animado (cámara, luz, cabeza, parpadeo) con revisión por cuadro | `pro3d/animacion.py` | `test_animacion.py` |
| Hoja de cuadros, piel de cebolla y capas editables (`.ora`) | `character/hojas.py` | `test_hojas.py` |
| La misma escena en Godot, Forward+ y Mobile | `pro3d/motor.py`, `pro3d/godot/` | `test_motor.py` |
| Pantalla «3D» (desde Producción) y `kernel escena` | `server/escenas.py`, `ui/js/views/scenes.js` | `test_escenas.py` |

## Medidas y cifras malas
* Pose de la referencia realista: error de reproyección ≈ 7–9 px (el peor punto es el hombro tapado, ≈ 24 px).
* **Realista contra la referencia: lejos del 100 %.** Diferencia media 23,7 → **17,7** sobre 255; píxeles a 8 niveles o menos 22,9 % → **30,3 %**; idénticos 0,036 % → 0,16 %; error del jurado 23,8 → 17,4 (`demo/escena/`). Sigue difiriendo: la cara (se parece más, pero no es la misma persona: ojos chicos y apagados, piel sin la suavidad del original), el pelo (sin el brillo ni el mechón suelto), la mano no envuelve las cachas, el vestido sin costuras ni pliegues, el grano de la imagen.
* La franja de luz y las chorreaduras son **pintura observada** (polígonos), no iluminación simulada.
* Un número de error más bajo no garantiza que se vea mejor: la ronda intermedia bajó a 18,8 con la piel casi blanca, porque el margen de color se medía desde el valor ya aprendido (corregido; ahora desde lo observado).
* Primer entrenamiento con colores libres: la cifra bajó (32,8 → 22,1) pero la imagen empeoró en partes (cuello rosado, azulejos verdosos). Por eso los colores quedan acotados alrededor de lo observado y el jurado castiga el cambio de tono.
* La segunda estimación de la silueta (GrabCut, 0.4) dependía del azar: con 2 de 8 semillas aparecía un desacuerdo chico sin revisar (64 px en la punta del cañón o 27 px en el borde del vestido). La semilla ahora es fija, o sea que la medida es reproducible, no que esos píxeles estén revisados.
* Vaquera y soldado (0.4): contra el JPEG original difieren en 100 % y 99,8 % de los píxeles (ruido de compresión); el «100 %» de 0.4 es contra la versión limpia.
* Godot Mobile con Vulkan por software: con más de una luz direccional o su sombra la imagen sale negra; se usan focos. No comprobado en un teléfono.
* Tiempos y memoria de Godot son de esta máquina sin GPU.
* La luz aprendida en Cycles **no se traslada igual a Godot**: ahí se ve plana, sin la franja ni las chorreaduras (son materiales de Blender que el GLB no lleva) y el revólver toma un tinte rosado (`demo/escena/godot_pc.png`).

## Pendiente (no hecho)
* Cara: más rasgos locales y textura de piel pintada (UV) para igualar identidad.
* Ropa desde sus contornos y pliegues observados; mano cerrada sobre el objeto; texturas pintadas en vez de ruido procedural.
* Llevar a Godot la pintura de pared y la luz aprendida.
* Deudas de 0.4: poses de la imagen pintada a ±18°, 3D de la caballera, bordes y espectro del estilo pintado, perfil 3D por defecto.
* El APK de Android no trae Blender ni Godot: las escenas 3D se hacen en computadora.
* «Buscar actualización» de la app sigue mirando `kernel-latest`; la rama 0.5 publica en `kernel-0.5`.
* De las especificaciones: simulación de tela y pelo, retargeting de animaciones, FX, registro de palabras clave/técnicas y planificador por lenguaje sobre las escenas 3D.
