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

## Sesión v12 · mascota 3D, voz profesional y tango con muestras reales

Cada fila: **probada** = la corrí y vi la salida real (`herramientas_prueba.py`, resultado en `herramientas_prueba.json`). Obtención de terceros solo por `git clone` (la API, los zip y los *releases* de GitHub dan 403 desde este entorno); PyPI, HuggingFace y apt sí responden.

| Herramienta | Para qué | Estado y salida real |
|---|---|---|
| **Blender 5.3 (`bpy`, PyPI) + Cycles CPU + OIDN** | mascota «libro gordo» (`render/personajes/mascota_3d.py`) | **probada**: 3 vistas del boceto, andar, ladrido, parpadeo; ≈ 8–12 s por sprite de 1100×1040 a 24 muestras en 3–4 hilos |
| `render/pintura/libro_fotos.py` (OpenCV) | fotos reales del libro → textura (homografía, sin fondo, sin iluminación, mapa metálico y relieve) | **probada**: portada, contraportada y canto de hojas usados como textura directa |
| `pedalboard` 0.9.26 | pasa-altos, estantes, picos, compresor, convolución | **probada**. **Su `Limiter` NO sirve** como limitador final: sube 5,2 dB de ganancia de compensación y deja pico real +0,77 dBTP → se reemplazó por `voice_ai/dsp_pro.py::limitador` (pico real con sobremuestreo ×4; medido ≤ −1,5 dBTP) |
| `voice_ai/dsp_pro.py` (propio) | limitador de pico real, de-esser de banda dividida, LUFS, bandas, centroide | **probada** en voz y en tango: 0 recortes |
| Parselmouth | F0, HNR, jitter, shimmer | **probada** (F0 95 Hz, HNR 5,0 dB en la muestra v6) |
| pyloudnorm | LUFS BS.1770 | **probada** |
| MoSQITo (`mosqito`) | sonoridad y agudeza (sharpness DIN 45692) | **probada** (agudeza 1,43 en la referencia tanguera) |
| madmom | tempo, pulsos, compás | **FALLÓ al principio** (la 0.16.1 de PyPI da `ImportError: MutableSequence` en Python 3.11); se instaló la rama principal desde GitHub (`git clone`, 0.17.dev0) → **probada**: 122,4 BPM sobre el tango v11 |
| PANNs CNN14 | etiquetas AudioSet | **probada** (≈ 5 min la primera vez: baja el checkpoint) |
| `audiobox_aesthetics` | CE/CU/PC/PQ | **FALLÓ al principio** (`TorchCodec required`); se le pasan tensores en memoria → **probada** |
| faster-whisper + jiwer | error de palabras | **probada** (small, int8, es) |
| SpeechMOS / UTMOS (`git clone`) | naturalidad de voz | **probada**: da 1,28 a la voz sintética de la muestra v6 y 3,4 al episodio 002 → es un medidor de cuán «humana» suena, y la v6 sale baja |
| **sfizz** (`git clone` + cmake; `ext/sfizz/build/library/bin/sfizz_render`) | SFZ + MIDI → WAV | **probada** y usada en el tango v12 |
| fluidsynth + SF3 | SoundFonts (MuseScore General, FluidR3, GeneralUser GS) | **probada**: bandoneón/acordeón |
| **Splendid Grand Piano** (`git clone`, dominio público) | piano | **probada**: stem del tango |
| **Karoryfer Meatbass** (`git clone`, CC0) | contrabajo pizzicato y arco | **probada**: stems del tango |
| **VSCO-2-CE** (`git clone`, CC0) | violines, violonchelos, violín solo | **probada**, pero **no trae archivos SFZ**: `musica/sfz_vsco.py` los genera por código (`musica/sfz/*.sfz`). Sus muestras salen 17–20 dB más bajas que el piano: se compensa por ganancia en el master |
| `musica/tango_v12.py` + `musica/master_tango.py` (propios) | composición escrita (11 secciones, 148 compases, ≈ 5 min) + master medido | ver «Tango v12» abajo |
| `musica/mezcla_demo.py` (propio) | voz + tango con ducking y control de inteligibilidad | medido: música 16,0 dB bajo la voz, −16,0 LUFS, 0 recortes |

### Voz (`voice_ai/cadena_voz.py`)
Intervención mínima, decidida con medidas (comparación a igual sonoridad): HPF 40 Hz, estantes/picos solo si el perfil se aparta de V2-Y, compresor leve 2:1, sin sala, sin saturación, limitador de pico real. **Qué mejora:** nivel (−16 LUFS), pico real (la muestra v6 entraba a +1,05 dBTP con recortes → sale a −1,5 dBTP sin ellos) y consistencia. **Qué NO mejora:** la naturalidad. Los modelos dan casi igual antes/después (UTMOS 1,281 → 1,265; audiobox PQ 6,65 → 6,50) y el HNR global baja (3,75 → 1,97 dB; el HNR medido solo en tramos sonoros baja menos, 4,51 → 3,74). Con más procesado esos números empeoraban, por eso se dejó la cadena corta. Whisper transcribe igual (diferencia 1,2 %).

### Tango v12 (`musica/tango_v12.py`, `musica/master_tango.py`)
Forma: Intro 4 · A 16 · A′ 16 · B 16 · B′ 16 · C 16 · C′ 16 · A″ 16 · Puente 8 · A‴ 16 · Coda 8 = 148 compases, re menor / fa mayor / re mayor, 122 BPM con rubato (el último compás de cada frase respira; ritardando en la coda). Temas escritos a mano (motivo 3-3-2 que vuelve transformado, pregunta y respuesta, sucesiones), contramelodías y acompañamiento marcato en 4 con 3-3-2 en el piano. Fuelle: SoundFont (MuseScore General «Accordion» 70 % + «Tango Accordion» 30 %), con fuelle por CC11 y arrastres por *pitch-bend*. Registro bajado una octava en el tema C y nunca doblado hacia arriba (para que no sea agudo).
Master (sin saturación): pasa-bajos 4,2–6,2 kHz por instrumento, pico −2,5/−3 dB a 3 kHz en fuelle y violines, estantes, sala por convolución con IR propia (generada por código: no hay IR libre en VSCO-2-CE), compresor de bus 1,8:1, 2 vueltas medir→corregir contra la referencia (solo > 4 kHz), −18,5 LUFS, limitador de pico real.
**Compuertas medidas** (informe `musica/tango_v12_informe.json`): 0 recortes; pico real −6,1 dBTP; ruido/zumbido/distorsión/estática en PANNs < 0,001; tempo estable (madmom 120 BPM, regularidad 0,02, compás de 4); agudeza mosqito 1,33 ≤ 1,41 de la referencia; centroide 1584 Hz < 1803 de la referencia; energía > 6 kHz igual a la de la referencia (0,0025); audiobox CE 7,71 (ref 7,73), CU 7,99 (7,85), PQ 8,05 (7,85), PC 5,08 (5,53 → arreglo menos denso). **No alcanzado:** la referencia del autor es un tango de orquesta de cuerdas (PANNs: «Violin» 0,78, «Accordion» 0,0006); el mío es de fuelle (PANNs: «Accordion» 0,35, «Violin» 0,16). No imita ese timbre.

## Sesión v13 · ronda 2 · «ojos» y «oídos» nuevos, voz del autor, tango v13, color por composición
**Todo lo de esta tabla se probó con salida real** (`herramientas_prueba_v2.py` → `herramientas_prueba_v2.json`; `verificar.py` los usa como compuertas y escribe `informes/informe_*.json`). Entornos nuevos (ignorados por git): `voice_ai/.venv_eval` (medidores de voz), `voice_ai/.venv_tts2` (Chatterbox), `.venv_bpy`, `.venv_render`.
| Herramienta | Para qué | Resultado de la prueba |
|---|---|---|
| SpeechBrain ECAPA | parecido de hablante | misma voz con trozos distintos 0,893; voz de la ronda 1 descartada 0,323 |
| WavLM-SV (Microsoft) | comprobación **independiente** de hablante | muestra nueva 0,945 (techo, referencia contra sí misma, 0,922); voz descartada 0,881: **separa poco**, confirmación débil |
| SQUIM, DNSMOS (`speechmos`) | calidad percibida sin referencia | referencia: DNSMOS 3,37; STOI 0,997 / PESQ 4,11 |
| wav2vec2 *arousal* (audeering) | «¿suena aburrida?» | referencia 0,70; muestra nueva 0,63 (**CC BY-NC-SA: solo medidor**) |
| Whisper small + `ritmo_voz.py` | WER, pausas, ritmo en palabras/min **y sílabas/s** | referencia 5,48 síl/s totales (6,83 de articulación), pausa media 0,32 s, CV 0,77 |
| Chatterbox multilingüe (CPU) | clonar la voz del autor | ≈ 25 s de cómputo por línea de ~8 s; elegido |
| F5-TTS / XTTS-v2 | alternativas del bake-off | F5: demasiado lento en CPU para las 171 líneas, no se eligió; XTTS-v2 (licencia CPML no comercial): **no se probó** |
| `atempo` / `rubberband` (ffmpeg) | acelerar la voz | ×1,20 baja la similitud 0,81 → 0,776 y sube el WER a 0,10; `rubberband` baja DNSMOS a 2,57 → tope ×1,14 con `atempo` |
| madmom, librosa onset, mosqito, PANNs, CLAP | tempo, densidad de ataques, agudeza, ruido/zumbido, «animado/chillón/aburrido» | tango v13: 133 BPM de pulso real (madmom lee 66,7: se pliega y se confirma con el bajo), 2,14 y 3,44 ataques/s (referencia 2,37 y 4,06), agudeza 0,984, CLAP animado 0,89 / chillón 0,00 / aburrido 0,11 |
| `open_clip` (CLIP), pyiqa (NIMA, BRISQUE), CLIP-IQA | mascota: «libro lleno de hojas», nitidez, ruido; textura de la pata (silueta del mapa metálico: pata de oso 0,99 vs mano original «human hand» 0,887) | el sprite completo sigue dando «banco» (por las 4 patas rectas); la métrica de «capas visibles» no distinguió la ronda 1 de la 2 y se quitó como compuerta (solo informativa; se juzga mirando) |
| `validar_color.py` v3 + `hoja_color_v3.py` | composición: 3 matices, luz teñida, gris muerto, retención del matiz propio | v2 y v3 **pasan igual** las compuertas; la retención de matiz propio sube 54 % → 60 % (mejor en 21 de 25 escenas) |

## Sesión v14 · ronda 4 · voz más gruesa y sin saltos, gato peludo 2D y su animación
**Herramientas nuevas de voz** (entorno `voice_ai/.venv_fx`, ignorado por git; `voice_ai/ronda4/probar_herramientas.py` → `herramientas_prueba.json`). Cada una se probó con salida real antes de usarla:
| Herramienta (licencia) | Para qué | Resultado de la prueba |
|---|---|---|
| Parselmouth / Praat (GPL-3) | PSOLA: cambia ritmo y contorno de F0 **sin remuestrear el timbre**; HNR, jitter | ritmo ×1,136 con F0 125 → 122 Hz (el tono no se mueve); es lo que reemplaza a `atempo` |
| `pyworld` / WORLD (modified BSD) | F0 + envolvente + aperiodicidad: susurro y soplo | re-síntesis F0 122,4 Hz; susurro con 11,9 % de fracción sonora (meta < 5 % **no alcanzada**: queda como demo, no se aplica al guion) |
| `pedalboard` (GPL-3) | estantes, picos, pasa-altos del «engrosado» | probado; el engrosado queda en +3 dB @ 200 Hz, +1 dB cuerpo, −1,5 dB agudos |
| `torchcrepe` (MIT) | F0 robusto contra saltos de octava | mediana 129 Hz contra 125 Hz de Praat (acuerdan) |
| ffmpeg `rubberband` | comparación | el filtro existe; el binario `rubberband` no: no se usa |
| `voice_ai/medir_estabilidad.py` (propio) | los «oídos» de lo que describió el autor: saltos de F0, ráfagas agudas, cortes sonoros («hipo»), grupos de aliento, caída final de frase, grosor | referencia del autor: 14,1 grupos/min de 9 palabras (10 % de 3 o menos), caída final +0,23 st, pausa 6,1 %, centroide 441 Hz. **Muestra de la ronda 3: 34,8 grupos/min (56 % de 3 o menos), caída −3,37 st, pausa 21,9 %** → ahí estaba lo «triste» y lo «que salta cada 2–3 palabras». `voz_nueva2.mp3` (control): −1,89 st, 21 % de 3 o menos, pausa 6,3 % → se parece más a la referencia que a la ronda 3 |
| NISQA (`ext/NISQA`) | discontinuidad del audio | clonado, **no se usa como compuerta** (no se probó con salida real); los saltos se miden con `medir_estabilidad.py` |
| Fish-Speech, Seed-VC | alternativas | **no se probaron** (la ronda 4 se resolvió dentro de Chatterbox + PSOLA); se declara |

**Cambios de método medidos** (`voice_ai/ronda4/`): una llamada de Chatterbox por **oración** (no por cláusula) con exageración 0,50–0,70 y cfg 0,40–0,50 (zona estable; antes 0,90/0,30); montaje con pausas internas ≤ 0,10 s, nivelado ±3 dB, PSOLA a 7,0 sílabas/s, declinación de F0 quitada al 75 %, pausas entre oraciones lognormales (mediana 0,27 s) y engrosado mínimo; selección con filtros duros (parecido ≥ 0,72, WER ≤ 0,25, caída final ≥ −2 st, cortes ≤ 45/min, 5,6–8,4 síl/s). **Hallazgo:** Chatterbox cierra cada oración con una caída de F0 de −4 a −9 st y una cola con voz crepitante; terminar la oración con coma en vez de punto la reduce a −1…−6 st (prueba `prueba_final/`, 3 frases × 3 variantes; el relleno « Sí.» recortado no mejoró de forma consistente).

**Gato peludo 2D** (`.venv_render`: skia-python, OpenCV, Pillow; `vtracer` para vectorizar el busto del dibujo del autor): `render/personajes/gato_peludo.py` (rig, pelaje procedural con semilla fija, 6 estilos), `render/gag_gato.py` (animación), `verificar_gato.py` + `verificar.py gato` / `verificar.py animacion` (compuertas). Paleta medida con k-means en OKLab del dibujo del autor y de `portada_color.jpg`; el «3» es el contorno vectorizado del «3» del autor (correlación 0,946 con el original).

**Armado final de la ronda 4** (`.venv_render`): `render/mezcla_v13.py` ahora mezcla el **tango v13** (`musica/stems_v13`, vía `musica/master_tango.py::preparar_partes`; bucle de 132 compases) con la **voz v7**; `render/verificar_entrega_v3.py` lee la medición del tango v13 (`informes/informe_tango.json`), `render/critico_visual.json` y `video/cache/v5/validacion_color.json`, que hay que refrescar antes de `--escribir` (`critico_visual.py --json render/critico_visual.json`, `validar_color.py`). `py7zr` (LGPL-2.1+, solo para extraer paquetes `.7z` de OpenGameArt con `sfx/bajar_cc0.py`; se instala con `pip install --target`, no forma parte de la entrega).

## Ronda 5 (voz del audio nuevo, árboles/animal, blues con IA)

| Herramienta | Para qué | Estado / licencia |
|---|---|---|
| Qwen3-TTS 1.7B Base (`.venv_qwen`, `voice_ai/ronda5/`) | clonar la voz del audio nuevo del autor (74 s) y generar el documental **por bloques de 28–58 palabras**, recortados luego en líneas con marcas de palabra de Whisper | Apache-2.0; en CPU ≈ 5–9× el tiempo de audio; ritmo propio ≈ 165 palabras/min (el autor, 219): se declara, no se retemporiza |
| Whisper + ECAPA (`.venv_eval`) | transcribir cada candidato, medir WER, parecido de hablante, caídas, cortes por minuto y velocidad | ya usados; compuertas de selección en `cortar_y_elegir.py` |
| **ACE-Step 1.5** (pesos `ACE-Music/Ace-Step1.5`, **MIT**) vía **acestep.cpp** (`ext/acestep_cpp`, C++/ggml, **MIT**; GGUF cuantizados de `Serveurperso/ACE-Step-1.5-GGUF`) | **generador de música con IA**: texto (etiquetas de blues) + timbre de referencia → 200 s de blues con instrumentos de sonido real, en CPU (≈ 8× tiempo real: 26 min por pista de 200 s con otra carga encima) | funciona; modelo turbo (8 pasos) + LM 1.7B; sin GPU |
| Karoryfer *Black And Green Guitars* y *Meatbass* (**CC0**), sfizz, FluidR3 GM (solo esqueleto) | `ref_timbre.py` toca frases de blues **escritas por mí** con guitarras eléctricas y contrabajo **grabados de verdad** y entrega ese audio como *referencia de timbre* (`--ref-audio`); no se usa como música | CC0; sin esa referencia el generador entregaba piano eléctrico, «drum machine» y centroide 2,3 kHz |
| `musica/blues_r5/{esqueleto,ref_timbre,gen_blues,master_blues}.py` | esqueleto de 12 compases propio, referencia de timbre, generación y master (HPF 40, muesca −2 dB a 2,5 kHz, estante de agudos −3 dB desde 3,5 kHz por defecto y hasta −7 dB desde 2,5 kHz en las pistas B y C2, LPF 9 kHz por defecto y 7 kHz en C2, −20 LUFS, pico ≤ −1,5 dBFS, sin limitador: `pedalboard.Limiter` sube la sonoridad) | propio |
| PANNs + CLAP (`laion/clap-htsat-unfused`, Apache-2.0) + mosqito + madmom (`musica/blues_r5/medir_blues.py`, `clap_blues.py`, `verificar_blues.py`) | «oídos» del blues: etiquetas de instrumentos, voz/canto, sintetizador, espectro, agudeza de Zwicker, pulso, «banda real − sintético» por CLAP y parecido de melodía por cromas contra 20 clips de referencia | CLAP separa «banda de blues real» de «sintético» solo en parte: puntuó mi esqueleto de SoundFont tan alto como grabaciones reales (+35 contra +35…+50), así que **no prueba que suene a instrumento real**; se usa junto con PANNs y se declara |
| GTZAN blues (100 clips de 30 s, `marsyas/gtzan` en HF; **solo medición**, no se distribuye, no se usó como timbre en la pista final; licencia poco clara) | 20 clips medidos para fijar metas (centroide 1109–2816 Hz, 2–8 kHz −21…−6,6 dB, agudeza 1,12–1,66, guitarra 0,05–0,81) | `musica/blues_r5/ref_gtzan_blues_20.json` |
| Árboles y animal (`render/pintura/{flora,escena,fauna}.py`) | troncos con luz lateral y base ensanchada, tono por árbol, copas con más masa, niebla por capas desde 1,5 m, rayos de luz, contorno oscuro y tono por profundidad en patas y pies | propio; medidor sintético de troncos (`render/test_tronco_r5.py`: redondez lateral 0,46→0,56 a 5 m, 0,54→0,69 a 40 m, 0,00→0,79 a 70 m) y de cuadros (`render/medir_r5.py`, **sin mejora global**: se declara) |

**Música — qué se probó** (`musica/blues_r5/req/`, 20 s cada uno): texto solo → 2,3 kHz de centroide y «Drum machine 0,21»; esqueleto propio + modo *cover*: guitarra 0,07–0,11, sigue sonando a SoundFont; texto + timbre de un clip GTZAN: guitarra 0,36; **texto + timbre CC0 (guitarra y contrabajo reales): guitarra 0,23 en 20 s y 0,58 en 200 s, centroide 939 Hz, 2–8 kHz −21,4 dB, agudeza 1,00, 11/11 compuertas** (`verificar_blues.py`). Pulso ≈ 59 por minuto (pedido 66). **Tres pistas finales** (todas con `verificar.py blues` 11/11): **A** (esta) guitarra 0,58, centroide 939 Hz; **B** (83 BPM de pulso real ≈ 42/min) guitarra 0,26, centroide 1040 Hz, agudeza 1,099 (justo bajo 1,10) tras un master más cálido (`--agudos -6`); **C2** (re-hecha: la primera C se descartó por pulso 14 % inestable, CLAP 21,7 y melodía 0,648) guitarra 0,53, centroide 827 Hz, 2–8 kHz −20,2 dB, master `--agudos -7 --shelf-f 2500 --lpf 7000`. Umbrales de las compuertas calibrados con los 20 blues reales medidos (centroide ≤ 1100 Hz, 2–8 kHz ≤ −20 dB, agudeza ≤ 1,10, guitarra ≥ 0,25, pulso ±6 %): más laxos que los del plan (900 / −22 / 1,0 / 0,3 / ±4 %), declarado en `CHECKLIST_LIMITES.md` (24).

## Lo que no está o no se pudo

- Sin GPU. **Actualizado en v12:** VSCO-2-CE, Splendid Grand Piano y Karoryfer Meatbass sí se obtuvieron (por `git clone`); VCSL no se usó. **No hay bandoneón/acordeón libre en SFZ**: el fuelle sigue saliendo de SoundFonts (no es un instrumento grabado en estudio). La IR de la sala es sintética.
- No hay oídos ni ojos humanos: voz, música y ritmo se juzgan con instrumentos (arriba) y la escucha final es del autor.
- openSMILE y algunas muestras tienen licencias con condiciones; constan en `creditos.md`.
