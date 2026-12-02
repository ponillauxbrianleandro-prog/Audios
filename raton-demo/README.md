# Ratón de campo comiendo una manzana (video de prueba, 10 s, con tango)
- `raton_demo.mp4` — 1920×1080, 30 fps, 10,0 s, audio AAC (tango sintetizado por código).
- `render_raton/` — código (reutiliza `../zarigueya-demo/render`: common, fur, scene, fx).
  - `mouse.py` rig 3/4 frontal + pelaje + patas con volumen + manzana mordida lógica + migas con física
  - `world.py` mariposa, caracol, mariquita, insectos · `music.py` tango · `main.py` render/encode · `check_overlap.py`
- Render: `python3 render_raton/main.py --out /ruta/frames` y luego `python3 render_raton/music.py tango.wav` y
  `python3 render_raton/main.py --encode /ruta/frames raton_demo.mp4 tango.wav`.
- `frames_muestra/` — fotogramas de muestra.
