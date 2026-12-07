# Herramientas instaladas y para qué se usan

Todo se reinstala con `bash tools/bootstrap.sh` (venv `.venv`; motores de voz en `.venv-tts*`). Versiones fijadas en `requirements-lock.txt`. `source tools/env.sh` activa el entorno.

| Área | Herramienta | Uso |
|---|---|---|
| Render | `skia-python` (CPU) | Pintura vectorial con AA, trazados, degradés, filtros. OJO: el formato nativo es BGRA; pedir RGBA con `ImageInfo`. Necesita el stub `tools/shim/egl_stub.c` (lo crea bootstrap) |
| Render | `numpy` + `numba` + `scipy` | Pasadas por píxel: normales por SDF, luz 2.5D, AO, sombras, GI barato |
| Render | `opencv-contrib` (`xphoto`, `edgePreservingFilter`, `stylization`) | Aspecto pictórico, bordes, bloom |
| Render | `opensimplex`, `shapely`, `svgpathtools` | Ruido fBm, geometría, curvas |
| Análisis de imagen | `scikit-image`, `scikit-learn`, `colour-science`, `lpips`, `open_clip_torch` | Paleta/tono dominante, ΔE, SSIM, similitud de estilo (CLIP/LPIPS) |
| Video | `ffmpeg` (libx264, lut3d, sidechaincompress, loudnorm, rubberband) | Mux, color, mezcla final |
| Escuchar | `faster-whisper` + `silero-vad` | Transcribir con tiempos por palabra, VAD |
| Medir voz | `praat-parselmouth`, `pyworld`, `torchcrepe`, `librosa`, `pyloudnorm` | F0, jitter/shimmer/HNR, formantes, LUFS/LRA |
| Modificar voz | `pyworld` (WORLD), Praat/PSOLA, `pedalboard`, `noisereduce`, ffmpeg `rubberband` | Remodelar F0/duración, EQ, compresión, reverb, limpieza |
| Generar voz | `coqui-tts` (XTTS-v2) y candidatos F5-TTS/Kokoro/piper en venvs propios | Habla nueva con timbre de la voz generada de referencia |
| Música | `pretty_midi`, `mido`, `tinysoundfont`, `pedalboard`, numpy | Composición MIDI, render con SoundFont, síntesis y efectos |
| Estudiar canciones | `librosa`, `demucs` (stems), APIs iTunes/Deezer (previews de 30 s) | Tempo, tonalidad, instrumentación |
| Investigación | `yt-dlp`, `youtube-transcript-api`, `musicbrainzngs`, `pyacoustid`, WebSearch | Fuentes, subtítulos, metadatos |
| Final opcional | `bpy` (Blender como módulo) | Solo luz/volumétricos al final, si ya pasa el style gate |

## Notas de entorno
- Sin GPU, 4 núcleos. PyTorch solo CPU (`download.pytorch.org/whl/cpu`); `torchvision` debe venir del mismo índice.
- `setuptools<81` (pyworld usa `pkg_resources`). `tinysoundfont` se instala `--no-deps` (pyaudio no compila).
- Bloqueados por la red: `gta.fandom.com`, Shazam, Genius, `web.archive.org`. No se evaden.
