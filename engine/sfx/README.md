# sfx — efectos de sonido
Catálogo procedural determinista (13 efectos: coin, jump, hit, explosion, laser, click, whoosh, footstep, powerup, error, ui_confirm, wind_loop, rain_loop) en `core/kengine/sfx.py`.
- `engine sfx list` · `engine sfx render NOMBRE SALIDA.wav --seed N`
- Control de calidad: `engine audio-qa SALIDA.wav --profile sfx|ui` (pico, true-peak, LUFS, silencios, espectro, fase).
- La verificación es numérica, no perceptiva (no hay escucha).
