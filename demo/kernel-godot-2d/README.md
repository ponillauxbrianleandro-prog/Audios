# Juego 2D generado por Kernel (proyecto de Godot) — evidencia

Capturas reales de Godot 4.8 (render por software, xvfb + llvmpipe) de los dos proyectos que genera `kernel_ai.game.godot_project`
a partir de una cápsula de estilo: `pixel_*` (cápsula de píxel-art) y `painterly_*` (cápsula pictórica, de una pintura de museo).
`selftest_*.json` es el informe del robot jugando los 4 niveles con la física real (`godot --headless --fixed-fps 60 -- --selftest --touch`):
niveles ganados, controles negativos (robot quieto y robot que no salta: no ganan), recorrido de la interfaz y prueba táctil con eventos de pantalla sintéticos
(incluido un toque lejos de los botones que no debe activar nada).

Límites (ver `engine/docs/KNOWN_ISSUES.md`): el robot prueba que los niveles se pueden completar, no que sean divertidos; el equilibrio no se midió con personas.
