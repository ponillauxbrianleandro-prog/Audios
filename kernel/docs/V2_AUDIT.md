# Auditoría de lo que hay (07 §2 A) — 2026-12-30, rama `claude/exciting-hamilton-ib6z2g`

## Qué hace hoy
- App local (servidor Starlette + interfaz web; APK propio con Chaquopy). Aprende estilos en cápsulas, pinta con pinceles propios, rehace personajes (`character/`, `style/`, `academia/`), 3D y 3D+2D (`pro3d/`, `academia/tresde/`), animación y prueba de Godot (`produccion/`).
- Crea juegos de **un solo arquetipo** (`game/spec.py`: `ARCHETYPES = ("collector",)`), exporta Godot y Roblox.
- Investiga imágenes y referencias en línea (`research/`). Desde 0.6 busca además palabras (`lengua/`).

## Fallas verificadas
| Falla | Evidencia | Estado |
|---|---|---|
| Sin las dos redes de visión (fuera de git) fallan ~50 pruebas en un contenedor nuevo | `engine verify` 2026-12-30: 27 fallas, 22 errores | corregida (el arranque las baja) |
| Palabras comunes ignoradas («No entendí… no se usan») | `semantic/lexicon.py` corto | corregida (`lengua/`) |
| Una palabra real podía cambiarse por otra parecida | `fix_typos` | corregida, con prueba |
| Sentada, al girar y en la hoja: abrigo roto, manos sueltas, rótulos mal | `traspaso/KERNEL_0.6.md` | **abierta**; las compuertas actuales no lo detectan |
| Godot y 3D realista salteables (`--sin-godot`, casillas) | `academia/ordenes.py`, `ui/js/views/` | abierta |
| Nombres confusos Pintar / Repintar / Crear todo (07 §3) | `ui/js/views/produce.js` | abierta |

## Mapa
`cli` · `server` (API y trabajos) · `ui` (web) · `agent` (autopiloto) · `semantic` (pedidos) · `lengua` (diccionario) · `research` · `dataset`/`learning`/`evaluation` · `style`/`artistic`/`render` · `character`/`vision`/`nn`/`ojos` · `academia` · `pro3d` (Blender) · `produccion` · `game` · `mcp` · `core` (rutas, esquema, perfiles). Motor de desarrollo aparte en `engine/`.

## Límites conocidos
Sin GPU (render por software); sin teléfono real; APK sin PyTorch, Godot, Rojo ni ffmpeg; ejecutables sin firma; no hay aún memoria de proyecto persistente ni modelo de lenguaje.
