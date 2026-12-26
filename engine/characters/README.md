# characters — personajes
- Humanoide modular genérico: `blender/lib/kchar.py` (cabeza, torso, extremidades, esqueleto) y `kb.py` (primitivas, UV, rig, GLB). Es una prueba de tubería.
- **Reparto de la prueba T1:** `blender/lib/kfig.py` (figuras de «sopa» de piezas con materiales por rol) + `blender/lib/kcast.py` (espadachina, robot bruto, robot veloz, dron). Scripts: `blender/scripts/t1_hero.py`, `t1_robots.py`. Cada material termina en su **rol** (`Hero_skin`, `Hero_scarf`…): el motor Godot elige sombreado y contorno por rol.
- La calidad artística se itera con hojas de vistas (`engine inspect multiview`, o el modo laboratorio de `project-templates/timestop/render.py`).
