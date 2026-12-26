# T3 — «Jardín de Luz»: juego de Roblox (Rojo) hecho por Kernel

Todo lo de esta carpeta sale de ejecuciones reales del 2026-12-22. El proyecto Rojo está en `demo/roblox-jardin-de-luz/` (la misma carpeta, comprimida, es `jardin-de-luz-rojo.zip`).

## Qué se pidió y qué se hizo

1. **Investigar los juegos más jugados de Roblox (solo mecánicas).** `kernel research roblox` leyó las APIs públicas de lectura de Roblox (25 juegos de los listados «top», sin descargar nada del juego), etiquetó mecánicas con un léxico y calculó frecuencias. `investigacion_roblox.json` guarda el resumen (sin nombres de juegos, solo patrones).
2. **Diseñar un juego original con eso.** `kernel game --name "Jardín de Luz" --capsule 2fd62b2f59 --seed 7 --lang es` generó el diseño (`demo/roblox-jardin-de-luz/DESIGN.md`: cada patrón frecuente, si se implementó, dónde y qué prueba lo cubre) y el proyecto. La cápsula `2fd62b2f59` es la que Kernel aprendió en T2 (`capsula_usada.kernelstyle.txt`): de ahí sale la paleta del mundo.
3. **Proyecto Rojo + Luau.** 57 archivos: servidor, cliente, módulos compartidos, interfaz, datos, pruebas, `default.project.json`, StyLua y Selene configurados.
4. **Mejores visuales.** Ver «Lo visual» más abajo: hay un antes y un después.

## Qué se verificó (y con qué)

| Qué | Resultado | Evidencia |
|---|---|---|
| `rojo build` (.rbxl) del proyecto generado | ✔ | `verificacion.json` |
| Suite Luau con Lune (lógica, servidor, cliente, contenido, equilibrio, volcado del mundo) | **84/84** | `lune_salida.txt` |
| `stylua --check` / `selene` | ✔ / ✔ | `verificacion.json` |
| Pruebas de mutación de lo visual: 10 roturas deliberadas (color de cristal, pinos, piedras, escala de la cara, volcado) | **10/10 detectadas**, control final sin mutar pasa | `mutaciones_luau_vista.json`, `scripts/luau_mut.py` |
| Pruebas de mutación de la lógica del juego (hecha antes, 43 roturas) | 43/43 detectadas | `../roblox-collector/mutation.json` |
| Pruebas Python del tema (`tests/test_game.py`, 30) y de la vista previa (`tests/test_preview.py`, 37 rápidas + 1 lenta de punta a punta con Lune y Godot) | pasan | `cd kernel && python -m pytest -q` |
| Pruebas de mutación de las cámaras de la vista previa (`tools/game_preview.py`): 16 roturas deliberadas | **16/16 detectadas**. Una solo la ve la prueba lenta (el tamaño de imagen ignora el formato de la vista) y otra estaba mal formulada al principio (tocaba un valor por defecto que nadie usa: mutante equivalente; se rehízo donde sí se usa) | `mutaciones_vista_previa.json`, `scripts/mut_preview2.py` |

## Lo visual: antes y después

* `antes_hoja_vista_previa.jpg` — primera versión (ya con 80/80 pruebas): cielo y fondo color barro, prado amarillo anaranjado, cristales y portales casi blancos, pinos hechos de tres bloques girados, compañeros demasiado chicos en cuadro.
* `hoja_vista_previa.jpg` — versión final. Cambios, todos con prueba:
  * **Color con sentido.** Cada zona suena a lo que es (prado verde, cuevas violeta, cumbres azul hielo, islas cálidas) usando las cuatro rotaciones de matiz de la paleta repartidas de la mejor manera entre las zonas (probado contra las 24 permutaciones) y acercadas un 55 % a su ancla; un piso de saturación para el mundo (la interfaz sigue a la paleta tal cual); cielo luminoso y resplandor cálido aunque la paleta sea gris u olivácea; follaje verde en prado y cumbres con cualquier paleta.
  * **Lo que brilla brilla de su color.** Cristales, dinteles de portales y barandas usan un color de cristal propio por zona (antes usaban el color del texto, pastel, y con material Neon quedaban blancos).
  * **Pinos redondeados de cuatro pisos** en vez de tres bloques girados; **piedras** del color de su suelo (antes parecían agujeros negros contra un suelo iluminado).
  * **Compañeros con cara en todos los tamaños.** Ojos, orejas, alas y colas se escalan con el cuerpo: en los compañeros grandes (raros) los ojos quedaban enterrados y se veían bolas lisas. Hay una prueba que mide que el centro de cada ojo asome del elipsoide del cuerpo.
* `vista_mundo.png`, `vista_companeros.png`: las dos vistas principales a resolución completa.
* `hoja_arte_conceptual.jpg`: **arte conceptual pintado por Kernel** con los trazos y la paleta aprendidos en T2 (zonas y cinco de los ocho compañeros). Es el único lugar donde aparece la pincelada: en Roblox las piezas son sólidos y lo que se transfiere del estilo es paleta, luz y atmósfera.

### Qué es y qué no es la vista previa

Está dibujada con el motor (Godot 4.8, render por software) **a partir de las piezas reales del proyecto**: `tests/dump_world.luau` corre el juego contra la simulación de Roblox, vuelca cada pieza (forma, tamaño, giro, color, material) y luz, y `kernel/tools/game_preview.py` las dibuja con `engine/project-templates/partview`. **No es una captura de Roblox**: los materiales (Neon, Slate, Grass…), la iluminación y el cielo son una aproximación mía; la interfaz (HUD, paneles) no se dibuja; no hay animación ni avatar. La hoja lo dice en el encabezado.

Método, con una confesión: varios defectos visuales **no** los encontró ninguna prueba sino mirar las imágenes: las islas de los costados cortadas por el borde del cuadro (mi prueba de encuadre usaba cuatro puntos por isla y compartía el mismo punto ciego que el código: ahora el código usa 16 y la prueba 96 puntos, y hay una isla gigante en los casos de prueba), el cristal blanco, los ojos enterrados. Después de cada hallazgo se agregó la prueba y se la verificó con una rotura deliberada.

## Investigación → decisiones (datos del 2026-12-22, 25 juegos)

| Patrón | Frecuencia | Qué hizo el juego |
|---|---|---|
| simulador | 52 % | recoger → vender → mejorar → renacer |
| mascotas / coleccionables | 36 % | 8 especies × 6 rarezas, 32 compañeros, fusión de 3 iguales |
| abrir huevos | 25 % | 4 huevos por zona + huevo de gemas, con garantía y huevo de bienvenida |
| granja pasiva | 21 % | compañeros producen solos; ganancias sin conexión con tope |
| intercambio entre jugadores | 17 % | **no implementado** (riesgo de estafas: necesita confirmación doble y límites) |
| pelea / PvP, rol, shooter, supervivencia | 8–20 % | fuera de lo que este generador produce |
| clanes, construcción libre, compras con Robux | 4–5 % | **no implementado** |

Cobertura de los patrones frecuentes: **55 %** (implementado = 100, parcial = 50). La combinación más frecuente es simulador + mascotas (32 %), que es exactamente lo que se hizo.

## Límites (lo que NO está probado)

* **Nunca se corrió en Roblox Studio** (no existe para Linux). La lógica, el servidor y el cliente corren contra una simulación del runtime con simulaciones de `DataStore`, remotos, etc. Cómo se siente, se ve y rinde en un dispositivo real lo tenés que juzgar vos abriéndolo con Rojo.
* **«Adictivo» no se puede medir acá.** Lo que sí hay: los bucles más repetidos de los juegos top, y un modelo de equilibrio con un jugador-robot de tres estilos (`tests/balance_test.luau`, con controles negativos). Retención y diversión solo se miden con jugadores.
* La investigación es una **estimación por léxico** sobre textos públicos, una foto de un momento.
* No hay intercambio, clanes, construcción libre ni compras con Robux.
* El arte conceptual no tiene dragón, redondo ni estrella (Kernel todavía no tiene constructor de esas formas) y «Islas del Cielo» muestra un campo con nubes (no hay escenario de islas flotantes). Se ven más abstractos que el juego.
* Rendimiento en un celular de gama baja: sin medir (el mundo tiene 580 piezas y cada jugador lleva hasta 6 compañeros de unas 11 piezas cada uno).

## Sobre `scripts/`

Son los guiones tal como se usaron en esta sesión (pintar el arte conceptual, armar la hoja, correr las mutaciones). Tienen rutas absolutas del cuaderno de trabajo de la sesión: sirven de **registro** de cómo se obtuvo cada cosa, no son herramientas del producto (las herramientas son `kernel/tools/game_preview.py` y la CLI de Kernel).

## Reproducir

```bash
cd kernel
KERNEL_HOME=/ruta/vacia python -m kernel_ai.cli capsule import capsula_usada.kernelstyle.txt     # o --text "…" con el bloque pegado
KERNEL_HOME=/ruta/vacia python -m kernel_ai.cli game --name "Jardín de Luz" --capsule 2fd62b2f59 --seed 7 --lang es --out juego.zip
python tools/game_preview.py juego.zip --out vista/            # necesita engine/bin/engine y lune
# en Studio: descomprimir, `rojo serve` y conectar el plugin de Rojo (o `rojo build -o juego.rbxl`)
```
