# Canal de shorts "GTA 4 realista en 2D que parece 3D"

Rama de trabajo: `claude/gta-2d-art-video-channel-dar0ho`. Todo lo reutilizable vive acá.

## Reglas del usuario (no negociables)
1. **Modo plan siempre**: toda tarea nueva empieza en plan mode (explorar → plan → aprobación → ejecutar).
2. **Entregar siempre el resultado final** (MP4 terminado en el repo + enviarlo con `SendUserFile`). El usuario no retoca ni reedita nada.
3. **Todo por código**: sin IA generadora de imágenes, sin modelos 3D descargados. 2D con aspecto 3D (volumen, luz, material). Blender/`bpy` solo como barniz final de luz y solo si el render por código ya pasa el *style gate*; nunca para tapar fallas.
4. **Nada de formas básicas/clip-art**: todo objeto tiene volumen (normales), textura, mugre y luz. Personajes con proporciones realistas y personalidad.
5. **Paleta**: 1–3 colores dominantes que gobiernan la escena (la luz se refleja en los colores locales); los objetos conservan su color propio. Vice City/GTA 6 = rosas, violetas, naranja atardecer.
6. **Idioma**: trabajo interno e investigación en inglés; narración de los videos en **español rioplatense** (voseo, lunfardo, entonación argentina).
7. **Voz**: la grabación humana de referencia solo se *mide*; no se clona ni se reutiliza. La voz generada se humaniza (ritmo, melodía, dinámica, respiración).
8. **Música y texturas originales** (no se usan ripeos de Rockstar ni la canción oficial); las referencias solo se analizan.
9. **Datos de GTA 6**: poco conocidos, no virales, verificados con ≥2 fuentes o evidencia en video; guardar URLs. Nada inventado.
10. Shorts: 9:16, 1080×1920, 30 fps, **40–59 s**, gancho en los primeros 2 s, montaje muy dinámico, subtítulos solo en momentos puntuales.

## Cómo retomar en una sesión nueva
```bash
bash tools/bootstrap.sh          # reinstala TODAS las herramientas y modelos (el contenedor es efímero)
source .venv/bin/activate
cat docs/progress.md             # estado y próximos pasos
```
- `docs/style-bible.md`: estilo visual y cómo lograrlo con código.
- `docs/tools.md`: qué herramienta se usa para qué.
- `engine/`: motor de arte (paint, light, stylize, palette, camera, rig).
- `assets/`: texturas procedurales, personajes, ropa, props, vehículos (todo código/parámetros).
- `audio/`: análisis, pipeline de voz, música, SFX, mezcla.
- `episodios/epNNN-*/`: investigación, guion, storyboard, `build.py`, `final.mp4`.
- `episodio-002-pinguinos/`: intento anterior (histórico, no usar como base).

## Entorno
CPU only (4 núcleos, sin GPU). Red por proxy: PyPI/npm/HuggingFace/Wikipedia OK; `gta.fandom.com` bloqueado (no saltarse bloqueos). Repos de GitHub extra se adjuntan con `add_repo`.
