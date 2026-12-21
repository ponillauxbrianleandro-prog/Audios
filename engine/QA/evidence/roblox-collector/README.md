# Evidencia — juego Roblox «coleccionista» (Kernel)

Todo lo de esta carpeta sale de ejecuciones reales sobre un proyecto exportado con `kernel_ai.game.rojo.export_collector` (semilla 7, paleta de 5 colores).

| Archivo | Qué es |
|---|---|
| `verify.json` | `engine roblox verify`: `rojo build` (.rbxl y .rbxlx), lectura del lugar con Lune, 80 pruebas Luau, `stylua --check`, `selene` (0/0/0). |
| `lune_suite.txt` | Salida completa de las 80 pruebas, con las líneas del **modelo** de equilibrio (partidas, zonas, compañeros, sensibilidad, controles negativos). |
| `mutation.json` | Prueba de mutación: 43 roturas deliberadas del código del juego, todas detectadas por la suite. Incluye la historia de las que sobrevivieron al principio y cómo se corrigieron. |
| `research_summary.json` | Investigación de los 40 juegos más jugados (APIs públicas de Roblox, solo mecánicas, sin nombres de juegos) y la decisión tomada con cada patrón. |

## Qué NO prueba
* No es una partida en Roblox Studio (no existe en Linux): la interfaz y el servidor corren contra una **simulación** del runtime.
* El equilibrio está **modelado** con un jugador-robot de tres estilos; no se midió con personas. Los tiempos son «de la misma magnitud», no una promesa.
* La interfaz solo se probó sin errores y con textos correctos; cómo se ve (distribución, tipografía) se juzga mirándola en Studio.
* La prueba de mutación usa las roturas que se me ocurrieron: no demuestra que no haya otros errores.
* La investigación es una estimación por léxico sobre textos públicos; que un patrón sea frecuente no prueba que haga divertido a un juego.
