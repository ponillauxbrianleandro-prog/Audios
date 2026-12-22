# Kernel con referencias reales del navegador: capturas y medidas (22/12/2026)

Recorrido de una persona, hecho con el **ejecutable de Linux armado** (el mismo código que los de Windows y macOS), en un navegador real (Chromium con Playwright, escritorio 1280×800 y celular 390×844) y **saliendo a internet de verdad**: nada sintético. El guion es `kernel/tests/ui/ui_real_refs.mjs` (manual: depende de que los museos contesten; no corre en la integración continua).

Camino: pestaña **Investigación** (Museo de Arte de Cleveland y Art Institute of Chicago, obras de dominio público) → «Agregar como referencia» → pixel art de OpenGameArt pegando el enlace de cada página en «Agregar desde un enlace» → aprender un estilo pictórico (4 óleos) y uno de píxel (3 imágenes) → pintar un sujeto nuevo → repintar una referencia y compararla → «Producir todo» para Roblox, Godot 2D, Godot 3D y Godot híbrido. Resultado: 22 de 22 pasos bien, 0 errores de página ni de política de seguridad; el único aviso de consola es un 400 esperado (el enlace de prueba a una página sin imagen).

| Archivo | Qué muestra |
|---|---|
| `01-investigacion-oleos-reales.jpg` | Investigación: óleos de paisaje de Cleveland y Chicago con su licencia (CC0) y su análisis de estilo. |
| `02-referencias-numeradas.jpg` | Los óleos ya agregados como «imagen 1…4», con licencia y autor. |
| `03-fuentes-que-no-permiten-consultas.jpg` | Openverse y Wikimedia Commons prohíben las consultas automáticas en su `robots.txt`: Kernel lo respeta, lo dice por fuente y manda a «Agregar desde un enlace» (no muestra «No se encontró nada», porque ninguna fuente llegó a contestar). |
| `juego-2d-nivel-2.jpg` | Godot 2D (Steam): el robot jugando el nivel 2 con el arte pintado con el estilo de píxel aprendido. Captura real del juego en el motor (`--shot`), con dibujo por software. |
| `juego-3d-antes-del-arreglo-de-camara.jpg` / `…despues…` | Godot 3D, mismo instante del mismo nivel. **Antes**, un pino pegado a la cámara tapaba medio cuadro; **después**, el escenario cercano se «puntea» y se ve el camino. |
| `juego-hibrido-antes-del-arreglo-de-camara.jpg` / `…despues…` | Godot híbrido, mismo instante. **Antes**, la cámara quedaba dentro de la copa de un árbol (un cartel gigante tapaba todo); **después**, el cartel se «puntea» y se ve al personaje. |
| `ui-real-refs.json` | Lo que midió el recorrido: obras encontradas con su licencia y autor, referencias guardadas, estilos, métricas de repintado, juegos producidos y sus tiempos. |

## Medidas del recorrido (también en `ui-real-refs.json`)

* Repintar una referencia con su propio estilo: óleo (Florencia, Thomas Cole) SSIM 0,856 · PSNR 31,1 dB · bordes F1 0,95 · distancia de color 0,045 · 14 248 trazos. Píxel (OpenGameArt) SSIM 0,769 · PSNR 17,3 dB · bordes F1 0,93 · **distancia de color 0,452 (mala)**: el estilo trae una sola paleta de 10 colores para sus 3 imágenes.
* «Producir todo» (4 vCPU, sin GPU): Roblox 61 s · Godot 2D con exportación a Linux y Windows 148 s · Godot 3D 89 s · híbrido con exportación web 509 s. Todos «verificados con Godot: importa, pasa sus pruebas y un robot lo juega con la física real» (Roblox: con pruebas simuladas, no es Roblox Studio).
* La pintura al óleo de un sujeto nuevo («un caballero con capa roja y espada en un bosque de noche», 59 s a 256 px) sale reconocible pero con aspecto de muñeco y paleta apagada; en píxel sale un caballero limpio en 0,9 s. Ver `engine/docs/KNOWN_ISSUES.md` («Calidad»).

## Lo que este recorrido NO prueba

* Que anden en una computadora o un teléfono de una persona: corrió en esta máquina de desarrollo (Linux, sin GPU). Windows, macOS y Termux se prueban en GitHub Actions (`kernel/packaging/README.md`).
* Las licencias de las páginas de OpenGameArt: los enlaces agregados quedan como «sin verificar», y por eso las capturas donde se ven sus miniaturas (el resto del recorrido: estilos aprendidos, pinturas, repintados y juegos) se entregaron por el chat y **no** están en el repositorio.
* Que los juegos sean divertidos o estén equilibrados con personas: el robot solo prueba que los niveles se pueden terminar.
