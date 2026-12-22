# Juegos de Godot que arma Kernel: evidencia medida

Generada con `kernel/tools/godot_evidence.py` (se puede volver a correr: `python kernel/tools/godot_evidence.py demo/kernel-godot`, ≈ 10 min sin GPU).
Tres juegos de muestra pintados con estilos de materiales CC0 de prueba (`kernel/tests/fixtures/SOURCES.md`):

| Muestra | Qué es | Imágenes |
|---|---|---|
| `cma-2d` | plataformas 2D pintado a óleo (Cleveland Museum of Art, CC0) | `cma-2d_menu.png`, `cma-2d_nivel1.png`, `cma-2d_web_*.png` |
| `cma-3d` | isla 3D con sombreado de dibujo animado, misma paleta | `cma-3d_*.png` |
| `kenney-hybrid` | híbrido: base 3D simple + pixel art encima (Kenney Tiny Dungeon, CC0) | `kenney-hybrid_*.png` |

`*_web_inicio.png` / `*_web_despues.png`: capturas de la compilación **web** corriendo en Chromium (menú → «Jugar» con el teclado → nivel jugándose; la segunda captura es unos segundos después, con las teclas apretadas).

`evidence.json` guarda lo medido: verificación con el motor (importar, pruebas unitarias, robot sobre los 4 niveles con sus controles negativos, calibración de color en 3D),
exportación a Linux/Windows/web con tamaños, el **ejecutable de Linux exportado corriendo** (el robot gana el nivel 1 desde el paquete) y el arranque de la versión web en un navegador.
Todo se dibujó por software (sin GPU); los tiempos son una línea base de esta máquina. Los límites están en el propio JSON (`limits`): léelos antes de citar estas cifras.
