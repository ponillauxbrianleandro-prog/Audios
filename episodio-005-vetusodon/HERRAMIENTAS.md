# Herramientas del documental v3 (rehacer completo)

«Probada» = la corrí en esta sesión y vi una salida real. «Instalada» = importa sin error pero no la usé a fondo. Nada está simulado. Sin IA generativa de imágenes ni de sonido.
Solo CPU (4 núcleos, 15 GB); disco muy justo (≈ 3,5 GB libres): por eso los planos intermedios van a crf 22.

## Entornos (ignorados por git)

| Entorno | Para qué | Paquetes clave (probados) |
|---|---|---|
| `.venv_render` (Python 3.13) | motor de pintura por código, hotel, intro, mezcla | skia-python, numba, OpenCV, scikit-image, colour-science, pedalboard, tinysoundfont, pretty_midi, music21, pyloudnorm |
| `voice_ai/.venv_ears` | «oídos»: tempo/pulso, etiquetas de audio, altura | madmom (tempo, pulsos, tiempos fuertes), panns_inference + CNN14 (AudioSet), basic-pitch, librosa, torchcrepe, Parselmouth, pyloudnorm |
| `voice_ai/.venv_tts2` | narración | Chatterbox multilingüe (clona el timbre de V2-Y), faster-whisper (WER por línea), Parselmouth |
| `voice_ai/.venv_eval` | métricas de voz heredadas | SpeechBrain (ECAPA), Whisper, Parselmouth |
| `voice_ai/.venv_vc`, `.venv_enh2` | **obsoletos** (Seed-VC y ClearVoice de la v2; ya no se usan) | — |

## «Oídos» (medir → corregir → repetir)

| Herramienta | Qué mide | Resultado de la prueba |
|---|---|---|
| `voice_ai/critico_voz.py` (Parselmouth + welch) | HNR, F0, jitter/shimmer, centroide, bandas, cresta, recorte | V2-Y (referencia): HNR 4,2 dB, centroide 644 Hz. La v2 entregada: HNR 2,0 dB, centroide 750–1100 Hz → causa medida del «pollo en la garganta»; el saturador `tanh` de `humanizar_v3.py` ya no se usa |
| `voice_ai/generar_narracion_v6.py` | bucle por línea: genera → Whisper (WER) + crítico → hasta 4 intentos → se queda con el mejor; escribe `narracion_v6/metricas.json` | en curso (todas las líneas, todos los intentos) |
| `musica/critico_musica.py` | tempo/regularidad/compás (madmom), etiquetas AudioSet (Accordion, Music, Noise, Buzz…), centroide, planitud >4 kHz, cresta | tango v11: tempo 122 BPM, «Accordion» 0,94 (Tango Accordion MuseScore) / 0,92 (FluidR3). El sintetizador propio de lengüetas (`musica/reed.py`) sacó «Accordion» ≈ 0 (el etiquetador lo lee como sintetizador) y por eso **no** es el solista |
| `render/validar_reglas.py` | plano ≤ 4 s (la intro: cada uno de sus 13 cortes), evento nuevo ≤ 2 s, nadie «solo camina» > 5 s, duración ≥ 21:00 | OK sobre `planos.json` |
| `render/validar_color.py`, `comparar_referencias.py` | gris/blanco/negro, matiz dominante por escena, parecido con las referencias | heredados de la v2 |

## Imagen por código (el arte NO sale de Blender)

| Pieza | Cómo | Medida |
|---|---|---|
| Escena 3D con cámara real | `render/pintura/escena.py` + `tomas_nuevas.py`: proyección por cuadro, orden de pintor por bandas de profundidad con niebla, desenfoque de profundidad | ≈ 2 s por cuadro 1080p por núcleo en un plano medio (planos de primerísimo plano con 40 mil+ hebras, más) |
| Flora viva | `flora.py`: tallos, hojas, nervaduras, viento como campo, oscilación propia por hoja, apartarse al paso del animal | verificada con hojas de contacto de fotogramas (revisión mía, «Puerta B») |
| Animal con pelo | `fauna.py`, `pelo.py`: esqueleto + masas + hebras individuales con inercia | cada hebra tiene fase, largo y rigidez propios |
| Locomoción y comportamientos | `locomocion.py`, `comportamientos.py` (olfatear, comer, cavar, beber, rascarse, bostezar, mirar a cámara, alerta…) con eventos para el foley | exportados a `render/eventos_motor.json` |
| Hotel de científicos | `hotel.py`: habitaciones a pantalla completa, bustos 3D de las caras aprobadas, brazos y manos | — |
| Intro de ráfaga | `intro_libro.py`: 13 cortes en ≈ 17 s con las cifras clave, colores del libro | — |
| Etalonaje | `color_script.py`: rampas OKLab por escena, sin gris/blanco/negro; versión numba (0,27 s por cuadro en lugar de 1 s) | diferencia con la de referencia: media < 1/255, p99 ≈ 5 niveles |
| Desenfoques | `pintura/raster.py::gauss`: gaussiano sobre versión reducida cuando sigma ≥ 5 | 10–60× más rápido, mismo aspecto |

## Música y sonido

| Herramienta | Uso |
|---|---|
| tinysoundfont + SoundFonts (GeneralUser-GS, FluidR3_GM, MuseScore_General_Full) | acordeón de tango (MuseScore 0,94 y FluidR3 0,92 según PANNs), bajo, piano, cuerdas |
| `musica/tango_v11.py` | 16 secciones a 122 BPM: marcato («yumba»), síncopa 3-3-2, percusión, bandoneón al frente |
| `render/mezcla_v13.py` | voz −16 LUFS; música ducked bajo la voz; ambientes por escena; foley sincronizado con los apoyos del motor; limitador transparente (sin `tanh`) |
| `sfx/` (OpenGameArt CC0, 779 audios, índice en `sfx/INDEX.json`) | pasos, hojas, viento, agua, insectos |

## Lo que no está o no se pudo

- Sin GPU. Muestras reales de instrumentos de VCSL/VSCO2 no se obtuvieron (el acceso de red está limitado al repositorio del proyecto): se usaron los SoundFonts ya instalados.
- No hay oídos ni ojos humanos: voz, música y ritmo se juzgan con instrumentos (arriba) y la escucha final es del autor.
- openSMILE y algunas muestras tienen licencias con condiciones; constan en `creditos.md`.
