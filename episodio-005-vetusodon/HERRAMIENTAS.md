# Herramientas del documental v2 (Paso 1)

Todo se bajó de PyPI, Hugging Face, Debian, OpenGameArt o `git clone`. **Estado**: «probada» = la corrí y vi salida real; «instalada» = importa sin error pero todavía no la usé a fondo. Nada está simulado. Sin IA generativa de imágenes ni de sonido.

Entornos (todos ignorados por git; se recrean con los scripts indicados):

| Entorno | Python | Para qué | Cómo se recrea |
|---|---|---|---|
| `.venv_render` | 3.13 | motor 2.5D, skia, numba, música (pedalboard, pretty_midi, tinysoundfont, music21), pyroomacoustics, py7zr | (preexistente + `uv pip install …`) |
| `.venv_bpy` | 3.13 | **Blender como módulo (`bpy` 5.3)**, taichi, mitsuba 3, trimesh | `uv pip install bpy taichi mitsuba trimesh …` |
| `.venv_vision` | 3.11 | mediapipe 0.10 + OpenCV contrib + scikit-image/learn + colour-science (caras de referencia, paletas) | `uv pip install mediapipe opencv-contrib-python-headless …` |
| `voice_ai/.venv_vc` | 3.11 | Kokoro (habla base) + **Seed-VC** (conversión de timbre) | preexistente |
| `voice_ai/.venv_eval` | 3.11 | «oídos» por métricas: ECAPA, openSMILE, Audiobox, UTMOSv2, DNSMOS, SQUIM, Parselmouth, WORLD, Whisper, jiwer | `voice_ai/instalar_herramientas_voz.sh eval` |
| `voice_ai/.venv_enh` / `.venv_enh2` | 3.11 | limpieza: Resemble-Enhance (**borrado tras la prueba para liberar disco; se recrea con `… enh`**) / ClearVoice | `… enh` / `… enh2` |
| `voice_ai/.venv_tts` | 3.11 | fuente expresiva alternativa: Chatterbox (**borrado sin usarlo: Kokoro + Praat rindió; se recrea con `… tts`**) | `… tts` |

## 1 · Voz (reconocer, escuchar, entender, humanizar)

| Herramienta | Licencia | Para qué | Estado / medida |
|---|---|---|---|
| Seed-VC (`Plachtaa/seed-vc`, modelo F0 44,1 kHz `…ft_ema_v2`) + RMVPE + BigVGAN 44 kHz | GPL-3.0 (código y pesos) · MIT · MIT | cambia el timbre conservando palabras y ritmo; condicionado por el tono (RMVPE) | **probada**: 13,7 s de habla → 165 s con 16 pasos (~12 s de cómputo por segundo de voz, 4 núcleos) |
| Kit de la voz V2-Y (rama `claude/voz-narradora-rioplatense-0c24k8`: `convertir.py`, `evaluar.py`, `oir*.py`, `unir_exacto.py`, `masterizar.py`, `alinear.py`, metas de 20 narradores) | del repositorio; referencia de timbre `mezcla2.wav` CC BY-SA 4.0 (ver su `ATRIBUCION.md`) | receta exacta de V2-Y y medidas objetivas | **probada** (`voice_ai/traer_kit_voz.sh` lo trae) |
| Kokoro-82M (`em_alex`) | Apache-2.0 | habla base en español con fonemas es-419 + sheísmo | **probada** (13,7 s en ~40 s) |
| Whisper large-v3 (faster-whisper 1.2.1) | MIT | transcribir con tiempos, WER | instalada (modelo bajado) |
| SpeechBrain 1.1.2 (ECAPA-VoxCeleb) | Apache-2.0 | parecido de hablante | **probada**: prueba vs V2-Y = **0,831** (meta ≥ 0,80) |
| Praat-Parselmouth 0.4.7 | GPL-3.0 | tono, pausas, jitter, HNR | **probada** (mediana 113 Hz, rango 13,6 st) |
| PyWorld 0.3.5 (WORLD) | BSD-like | rehacer F0/energía/tempo antes de la conversión | instalada |
| openSMILE 2.6 | licencia de audEERING (uso no comercial/investigación; revisar si se monetiza) | características eGeMAPS (energía, jitter, shimmer) | instalada |
| Audiobox Aesthetics 0.0.4 | CC-BY-4.0 (modelo) | CE/CU/PC/PQ sin referencia | **probada** |
| UTMOSv2 (git) + UTMOS22 | MIT | naturalidad MOS (promediar 8 pasadas: es estocástico) | **probada**: 3,38 |
| DNSMOS (`speechmos`) | MIT | calidad de señal/fondo | **probada**: SIG 3,69 · BAK 4,22 · OVRL 3,50 |
| TorchAudio-SQUIM | BSD-2 | STOI/PESQ/SI-SDR sin referencia | **probada** |
| Resemble-Enhance | MIT | limpieza/restauración | **probada**: SI-SDR 10,6 → 17,4 dB, STOI 0,947 → 0,988, pero UTMOSv2 3,38 → 3,05 (sube limpieza, baja naturalidad: se decide con A/B en la narración real) |
| ClearVoice (MossFormer2 SE 48 k) | Apache-2.0 | reducción de ruido | **probada**: sobre este audio casi no cambia nada (ya estaba limpio) |
| Chatterbox-TTS | MIT | fuente expresiva alternativa (ironía/énfasis) | instalada (pesos se bajan al primer uso) |
| wav2vec2 ES / audEERING edad-género y emoción / Deepfake-V2 | Apache-2.0 / CC BY-NC-SA / s.d. (solo análisis) | alineación CTC, activación 0,45–0,65, edad/género | modelos bajados; edad-género **probada** (hombre 0,999) |

Honestidad: sin oídos reales. La voz se juzga con estas métricas y la escucha final es del autor.

## 2 · Imágenes y frames por código (sin IA de imágenes)

| Herramienta | Licencia | Para qué | Estado / medida |
|---|---|---|---|
| **bpy 5.3 (Blender, Cycles CPU + OpenImageDenoise)** | GPL-3.0 (las imágenes renderizadas son del autor) | mascota 3D, criatura con pelo en hebras, pasadas RGBA+profundidad | **probada**: pelo de 60 000 hebras 640×420 · 32 muestras = 13,3 s; 8 muestras = 3,8 s; 25 000 hebras 320×210 · 8 = 0,68 s; **mascota 360 px · 16 muestras ≈ 1,3 s/cuadro** |
| Taichi 1.7 (CPU) | Apache-2.0 | rasterizador/simulación de hebras para planos abiertos | instalada (núcleo CPU de humo OK) |
| Mitsuba 3.9 | BSD-3 | render alternativo con curvas | instalada |
| trimesh | MIT | mallas procedurales | instalada |
| skia-python 144 | BSD-3 | entorno 2.5D y overlays (ya en uso) | en uso |
| OpenCV 5.1 / scikit-image / scikit-learn | Apache-2.0 / BSD | K-means de paleta de referencias, filtros pictóricos, validadores de color | instaladas |
| colour-science | BSD-3 | OKLab/ΔE para el color script y el validador | instalada |
| MediaPipe 0.10 | Apache-2.0 | puntos faciales de fotos de referencia (solo análisis) para diseñar caricaturas de científicos | instalada |

Render realista 3D: **Cycles (en `bpy`)** + OIDN, usado al final y solo sobre recortes (mascota, criatura); Mitsuba queda de respaldo. El entorno sigue en el motor 2.5D propio.

## 3 · Sonido (varias herramientas en conjunto)

| Herramienta / banco | Licencia | Para qué | Estado |
|---|---|---|---|
| tinysoundfont, pretty_midi, mido, music21, pedalboard, pyroomacoustics | MIT / MIT / MIT / BSD-3 / GPL-3 / MIT | síntesis por SoundFont, partitura, efectos, sala | en uso / instaladas |
| **FluidR3_GM.sf2** (Debian `fluid-soundfont-gm`) | MIT | banco más brillante para cuerdas/piano | **probado** (carga en 0,4 s; tango de 17 s) |
| **MuseScore_General_Full.sf3** | MIT (partes CC0/PD) | banco más completo (acordeones, contrabajo, cuerdas) | **probado** (carga en 4,2 s) |
| GeneralUser-GS.sf2 | permisiva (uso comercial permitido) | banco de la v1 | en uso |
| 33 paquetes **CC0** de OpenGameArt (`sfx/bajar_cc0.py` → `sfx/cc0/`, índice en `sfx/INDEX.json`) | CC0 | pasos, hojas secas, viento, agua, fuego, aves, insectos, animales, impactos | **bajados** (779 audios); cada uno consta en `sfx/INDEX.json` |

Prueba de tango (4 compases, 4 instrumentos): los tres bancos renderizan; centroide espectral GeneralUser 968 Hz · FluidR3 1444 Hz · MuseScore 1308 Hz. Elegir banco por instrumento se hace al componer `tango_v10.py`.

## 4 · Lo que NO está / límites

- Sin GPU: solo CPU de 4 núcleos y 15 GB. Todo el cómputo pesado va reanudable y en segundo plano.
- Freesound y musical-artifacts.com devuelven 403 desde este entorno (no se usaron); Kenney.nl idem.
- openSMILE y las muestras de timbre tienen licencias con condiciones (arriba); se cumplen en `creditos.md`.
