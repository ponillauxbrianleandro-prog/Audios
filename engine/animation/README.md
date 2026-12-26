# animation — animación
Rigs y clips se crean en Blender (`blender/lib/kb.py`, `kfig.py`), se exportan a GLB y se reproducen en Godot (`project-templates/viewer`, argumentos `--anim` y `--t`; `project-templates/timestop` con clip «act» + `hero_keys.json` para efectos que siguen a la mano/espada).
La cámara, la luz y los efectos de la cinemática T1 se animan por código con una función pura `update(estado, t)` (determinista: mismo *t* = mismo fotograma). Para 2D: marionetas cutout (previsto en Kernel).
