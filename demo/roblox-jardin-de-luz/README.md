# Jardín de Luz

Juego de Roblox generado por **Kernel** (arquetipo *coleccionista*: recoger → vender → mejorar → abrir huevos → fusionar → renacer).
4 zonas, 32 compañeros, 5 huevos, misiones diarias, premio diario, códigos, lluvia de estrellas con baliza cooperativa y ganancias sin conexión.

`DESIGN.md` resume la investigación de juegos populares (solo mecánicas) y qué se implementó, qué no y por qué.

## Abrirlo
```
rojo build -o game.rbxl      # o:  rojo serve   y conectar el plugin de Rojo desde Studio
```
Abrí `game.rbxl` en Roblox Studio. Para que el progreso se guarde: Game Settings → Security → *Enable Studio Access to API Services*
(sin eso, en Studio el progreso vive solo en memoria; en un servidor real usa DataStore con bloqueo de sesión).

## Pruebas (sin Studio)
```
lune run tests/run           # lógica, servidor simulado, interfaz simulada, contenido y equilibrio
stylua --check .             # formato
selene .                     # lint
```
La lógica (economía, huevos con garantía, fusión, renacer, misiones, códigos, eventos) está en `src/shared` y se prueba como código puro;
`src/server/Game.luau` orquesta con dependencias inyectadas; `Main.server.luau`, `World.luau` y los scripts de cliente solo cablean servicios reales
y se prueban contra una SIMULACIÓN del runtime. **Nada de esto sustituye jugar el lugar dentro de Studio.**

## Qué es de Kernel y qué no
* `src/shared/{Content,Theme,Strings,AssetIds}.luau` están GENERADOS (semilla 7, paleta de 5 colores de la cápsula «Hitchcock (al azar)»). Regeneralos con Kernel, no los edites a mano.
* El resto es la plantilla del arquetipo: no depende de ninguna IA ni de Anthropic.
* Los compañeros, el mundo y la interfaz son procedurales (partes y formas de Roblox); no hay imágenes generadas por IA.

## Límites conocidos
* El equilibrio (cuánto tarda cada hito) está MODELADO con un jugador simulado; no está medido con personas.
* Los códigos canjeables y los textos son de ejemplo: cambialos antes de publicar.
* Íconos pintados (opcional): subilos con tu clave de Open Cloud y pegá los ids en `src/shared/AssetIds.luau`; sin ids el juego usa sus recursos procedurales.
