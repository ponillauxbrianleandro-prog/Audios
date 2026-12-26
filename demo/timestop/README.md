# demo/timestop — prueba T1 del motor («tiempo detenido»)

- `timestop_still_1080p.png` — imagen detenida (render 4K reducido a 1080p).
- `timestop_clip.mp4` — clip de 8,6 s, 1080p30, con sonido procedural (11 MB).

Hecho solo con el motor (Blender → GLB → Godot/Movie Maker → ffmpeg), sin IA de imágenes. Render por software (sin GPU); sonido analizado numéricamente, no escuchado.
Cómo se regenera, qué se midió y los límites: `engine/QA/evidence/engine-t1/README.md` y `engine/project-templates/timestop/README.md`.
Comprobación automática: `engine/bin/engine verify --only timestop-cinematic`.
