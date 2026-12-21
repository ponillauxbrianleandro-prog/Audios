# music — música
Línea base procedural verificada en `core/kengine/music.py`: estilos adventure, calm, tension, battle, chiptune; bucle sin costura; análisis de escala y de pulso.
- `engine music styles` · `engine music render ESTILO SALIDA.wav --seed N --bars 8 --bpm 112 --key C --mode major --loops 2 --lufs -16`
- Control: `engine audio-qa SALIDA.wav --profile music --loop` (genera también `SALIDA.music.json` con tonalidad, tempo y semilla).
- ACE-Step 1.5 (generativa): **diferido**, necesita GPU y ≈10 GB de pesos; ver `docs/AUDIO_MODELS_AUDIT.md`.
