# voice — voces
Código en `core/kengine/voice.py` y `asr.py`; perfiles persistentes en `audio/voice/profiles/*.json` (esquema `audio/voice/profile.schema.json`).
- `engine voice profiles` · `engine voice synth PERFIL "texto" SALIDA.wav [--provider edge-tts|elevenlabs] [--asr]`
- edge-tts: **verificado** (servicio en línea no oficial; puede cambiar). ElevenLabs: cliente probado solo contra un servidor local simulado; la prueba real queda **omitida** hasta tener `ELEVENLABS_API_KEY` (se pide con `request_credential`) y un `voice_id`.
- `--asr` hace el viaje de ida y vuelta con reconocimiento de voz (faster-whisper `small`) y reporta WER.
