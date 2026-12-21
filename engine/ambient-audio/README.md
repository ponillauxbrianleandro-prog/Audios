# ambient-audio — ambientes
Los ambientes (`wind_loop`, `rain_loop`) son procedurales y viven en `core/kengine/sfx.py`.
- Generar: `engine sfx render wind_loop SALIDA.wav --seed 1`
- Medir (incluye costura del bucle): `engine audio-qa SALIDA.wav --profile ambient --loop`
- Estado: procedural **verificado**. Stable Audio Open Small (ambientes generativos): **bloqueado** (pesos con acceso restringido en Hugging Face; hace falta token del usuario). Ver `docs/AUDIO_MODELS_AUDIT.md`.
