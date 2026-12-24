# Imágenes de prueba (todas de dominio público / CC0)

Se usan solo como entradas de las pruebas de Kernel (análisis, aprendizaje de estilo, benchmark B0). Kernel no guarda sus píxeles en las cápsulas.

| Archivo | Obra | Autor / origen | Licencia | Fuente |
|---|---|---|---|---|
| `cma_2014.12.jpg` | *Vale of Kashmir* (1867, óleo sobre lienzo) | Robert S. Duncanson — Cleveland Museum of Art, acc. 2014.12 | CC0 (Open Access) | API de acceso abierto del Cleveland Museum of Art |
| `cma_1984.59.jpg` | *Rocky, Wooded Landscape with a Dell and Weir* (c. 1782–83, óleo sobre lienzo) | Thomas Gainsborough — Cleveland Museum of Art, acc. 1984.59 | CC0 (Open Access) | ídem |
| `cma_1983.155.jpg` | *Prater Landscape* (c. 1831, óleo sobre tabla) | Ferdinand Georg Waldmüller — Cleveland Museum of Art, acc. 1983.155 | CC0 (Open Access) | ídem |
| `kenney_tiny_dungeon.png` | Vista previa del paquete *Tiny Dungeon* (pixel art, celdas de 2×2 px) | Kenney (kenney.nl) | CC0 1.0 | kenney.nl/assets/tiny-dungeon |

Las pinturas se redujeron a un máximo de 900 px de lado (JPEG calidad 90) para mantener liviano el repositorio.
La vista previa de Kenney incluye la insignia «CC0» y el logo de la página (superposiciones con anti-aliasing): sirve justamente de control de robustez.

## research_roblox_aggregate.json
Resumen agregado (sin nombres de juegos) de una consulta real a los listados públicos de Roblox (12 juegos, dic. 2026), recortado de la salida de `kernel research roblox`.
Solo sirve para dibujar la pantalla «Investigación» en la prueba del navegador sin salir a internet. Las etiquetas son una estimación por léxico (ver `limits` en el archivo).

## personaje_original.png
Personaje original (no es de ningún juego ni obra) generado por el renderizador propio de Kernel (`render/builders.humanoid`: armadura, pelo largo, sin sombrero; semilla 3).
Lo usa la prueba de humo de la interfaz para recorrer «Mis personajes» contra el programa empaquetado y la app de Android.
