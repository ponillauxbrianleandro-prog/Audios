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
| Plano animado (cámara, luz, cabeza, parpadeo) con revisión por cuadro | `pro3d/animacion.py` | `test_animacion.py` |
| Hoja de cuadros, piel de cebolla y capas editables (`.ora`) | `character/hojas.py` | `test_hojas.py` |
| La misma escena en Godot, Forward+ y Mobile | `pro3d/motor.py`, `pro3d/godot/` | `test_motor.py` |
| Pantalla «3D» (desde Producción) y `kernel escena` | `server/escenas.py`, `ui/js/views/scenes.js` | `test_escenas.py` |

## Medidas y cifras malas
* Pose de la referencia realista: error de reproyección ≈ 7–9 px (el peor punto es el hombro tapado, ≈ 24 px).
* **Realista contra la referencia: lejos del 100 %.** Error del jurado 35,8 → 23,8 con 638 miradas; diferencia media 23,7 sobre 255; 22,9 % de los píxeles a 8 niveles o menos; 0,036 % idénticos (`demo/escena/`). Difieren la cara (no se reconoce como la misma persona), el pelo, el revólver, el haz de luz y el grano de la imagen.
* Primer entrenamiento con colores libres: la cifra bajó (32,8 → 22,1) pero la imagen empeoró en partes (cuello rosado, azulejos verdosos). Por eso los colores quedan acotados alrededor de lo observado y el jurado castiga el cambio de tono.
* Vaquera y soldado (0.4): contra el JPEG original difieren en 100 % y 99,8 % de los píxeles (ruido de compresión); el «100 %» de 0.4 es contra la versión limpia.
* Godot Mobile con Vulkan por software: con más de una luz direccional o su sombra la imagen sale negra; se usan focos. No comprobado en un teléfono.
* Tiempos y memoria de Godot son de esta máquina sin GPU.
* La luz y el revelado aprendidos en Cycles **no se trasladan igual a Godot**: ahí se ve más fría y plana (`demo/escena/godot_pc.png`).

## Pendiente (no hecho)
* Cara: mandos suficientes para igualar identidad (hoy 16 rasgos globales).
* Pelo por mechones guiados por el dibujo; revólver con su geometría real; texturas pintadas (UV) en vez de ruido procedural.
* Deudas de 0.4: poses de la imagen pintada a ±18°, 3D de la caballera, bordes y espectro del estilo pintado, perfil 3D por defecto.
* El APK de Android no trae Blender ni Godot: las escenas 3D se hacen en computadora.
* «Buscar actualización» de la app sigue mirando `kernel-latest`; la rama 0.5 publica en `kernel-0.5`.
* De las especificaciones: simulación de tela y pelo, retargeting de animaciones, FX, registro de palabras clave/técnicas y planificador por lenguaje sobre las escenas 3D.
