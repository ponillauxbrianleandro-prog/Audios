# Créditos y licencias · Episodio 005 (Vetusodon, rediseño)

## Voz
* Síntesis: **Kokoro-82M** (Apache-2.0, voz base `em_alex`) → conversión de timbre **Seed-VC** (GPL-3.0, solo se distribuye el audio resultante), −3,5 semitonos. Voz diseñada, **no clonada** de ninguna persona real.
* Postproceso propio (EQ, compresión suave, sala corta) en `voice_ai/`.

## Música
* **Tango original v10** (estilo clásico rioplatense, re menor, 68 BPM) compuesto por código en `musica/tango_v10.py` (melodía generada por frases de 4 compases, acompañamiento marcato 3-3-2, rubato de la melodía dentro de cada compás, arrastres con pitch-bend, jitter y velocidades irregulares). La grabación de referencia se usó solo para estudiar tonalidad y sensación; la melodía NO es la de ella.
* Instrumentos: SoundFonts **GeneralUser GS** (S. Christian Collins; uso libre, también comercial), **FluidR3_GM** (Frank Wen; licencia MIT) y **MuseScore General** (S. Christian Collins / MuseScore; MIT) en capas (dos lengüetas de bandoneón «Tango Accordion», contrabajo pizzicato, piano, cuerdas y violonchelo) renderizadas con `tinysoundfont`.

## Tango v12 (música de esta sesión)
* **Composición original** de `musica/tango_v12.py` (temas escritos a mano, sin IA generativa de sonido). La grabación de referencia solo se usó para MEDIR (centroide, agudeza, etiquetas); la melodía no es la suya.
* Muestras de instrumentos, todas obtenidas por `git clone`:
  * **Splendid Grand Piano** (Versilian/sfzinstruments; dominio público · CC0) — piano.
  * **Karoryfer Meatbass** (Karoryfer Samples, Rodrigo Rodrigues; CC0) — contrabajo, pizzicato y arco.
  * **VSCO-2-CE (Versilian Studios Chamber Orchestra 2, Community Edition)** (S. Christian Collins y comunidad; CC0) — violines, violonchelos, violín solo. Sin SFZ propios: se generan con `musica/sfz_vsco.py`.
  * **MuseScore General** (S. Christian Collins; MIT), **FluidR3_GM** (Frank Wen; MIT), **GeneralUser GS** (S. Christian Collins; uso libre) — fuelle/«Accordion» y «Tango Accordion».
* Motores: **sfizz** (BSD-2) para SFZ, **FluidSynth** (LGPL) para SoundFont.
* Respuesta al impulso de sala: generada por código (`musica/master_tango.py::ir_sala`), propia.

## Voz: herramientas de medida y procesado de esta sesión
* `pedalboard` (Spotify; GPL-3.0 como biblioteca, solo se distribuye el audio), Parselmouth (GPL-3.0; solo se distribuye el audio), pyloudnorm (MIT), MoSQITo (Apache-2.0), SpeechMOS / UTMOS (MIT), `audiobox_aesthetics` (CC-BY 4.0; Meta), faster-whisper (MIT), jiwer (Apache-2.0), PANNs (MIT), madmom (BSD; modelos CC BY-NC-SA 4.0, solo medición interna).
* El limitador de pico real y el de-esser de banda dividida son propios (`voice_ai/dsp_pro.py`).

## Mascota (libro «gordo» 3D)
* Modelada y renderizada con **Blender 5.3 / Cycles** (GPL-2.0+; solo se distribuye la imagen). Texturas: **fotos del libro real aportadas por el autor** (`assets/ref/libro-*.jpg`), rectificadas por código; boceto del autor `assets/ref/mascota-boceto.png`.

## Efectos de sonido y ambientes
* Capa de **síntesis propia** (`sfx/foley_v5.py`, `render/mezcla_v12.py`): olfateo, lamer, masticar, tierra, campana, ladrido, botón, trueno, lluvia, etc. — da el tiempo exacto de cada evento.
* Capa de **muestras reales CC0** (OpenGameArt; `sfx/biblioteca.py` las recorta, varía y suma al foley; las camas largas de viento, río, tormenta y fuego se mezclan muy bajo). Todas CC0 (dominio público), con atribución voluntaria:
* **Different steps on wood, stone, leaves, gravel and mud** — qubodup · CC0 · https://opengameart.org/content/different-steps-on-wood-stone-leaves-gravel-and-mud
* **Fantozzi's Footsteps (Grass/Sand & Stone)** — Raassh · CC0 · https://opengameart.org/content/fantozzis-footsteps-grasssand-stone
* **Footsteps** — (autor indicado en la página) · CC0 · https://opengameart.org/content/footsteps-0
* **20 Rustles of dry leaves** — Creation Adventurer · CC0 · https://opengameart.org/content/20-rustles-dry-leaves
* **Insect Sounds** — (autor indicado en la página) · CC0 · https://opengameart.org/content/insect-sounds
* **6 Short water splashes** — supergamez2014 · CC0 · https://opengameart.org/content/6-short-water-splashes
* **40 CC0 water / splash / slime SFX** — rockseller · CC0 · https://opengameart.org/content/40-cc0-water-splash-slime-sfx
* **Fire Crackling** — Stoner Games · CC0 · https://opengameart.org/content/fire-crackling
* **Fireplace Sound loop** — StarNinjas · CC0 · https://opengameart.org/content/fireplace-sound-loop
* **Rabbit Eating** — kurt · CC0 · https://opengameart.org/content/rabbit-eating
* **Fabric Rustling** — (autor indicado en la página) · CC0 · https://opengameart.org/content/fabric-rustling
* **tree chop fall thud** — (autor indicado en la página) · CC0 · https://opengameart.org/content/tree-chop-fall-thud
* **Mild Wind Background Noise** — (autor indicado en la página) · CC0 · https://opengameart.org/content/mild-wind-background-noise
* **Park ambiences** — (autor indicado en la página) · CC0 · https://opengameart.org/content/park-ambiences
* **Storm Arwen 2022** — Tsorthan Grove · CC0 · https://opengameart.org/content/storm-arwen-2022
* **Crickets Ambient Noise - loopable** — 2DPIXX · CC0 · https://opengameart.org/content/crickets-ambient-noise-loopable
* **Alien Animal Sounds** — Slobad · CC0 · https://opengameart.org/content/alien-animal-sounds
* **Some animal noise** — (autor indicado en la página) · CC0 · https://opengameart.org/content/some-animal-noise
* No se usan sonidos de aves ni de caballos (no existían en el Pérmico tardío), ni IA generativa de sonido.

## Imagen
* Todo el arte es procedural/vectorial propio (motor 2.5D en Python, `skia-python`, `opencv`, `numpy`). Tipografía manuscrita: **Caveat** (SIL OFL).
* Científicos y narrador: personajes **ficticios** en estilo caricatura; no usan fotos ni retratos de personas reales.

## Datos
* Ver `fuentes.md` (etiquetas [C]/[I]/[H]/[E] y fuentes por afirmación).

## Ronda 2 (voz del autor, tango v13, mascota con hojas y pata de oso, color por composición)
### Fotos de referencia de libros (solo para MIRAR y medir; no aparecen en el video) — `assets/ref_libros/`
* **Water damaged book.jpg** — Adrian Tync · CC BY-SA 4.0 · https://commons.wikimedia.org/wiki/File%3AWater_damaged_book.jpg
* **One Big Thick Book (51942507753).jpg** — Dejan Krsmanovic · CC BY 2.0 · https://commons.wikimedia.org/wiki/File%3AOne_Big_Thick_Book_%2851942507753%29.jpg
* **Open thick book (Unsplash).jpg** — Jazmin Quaynor jazminantoinette · CC0 · https://commons.wikimedia.org/wiki/File%3AOpen_thick_book_%28Unsplash%29.jpg
* **Stack of books.jpg** — Nipunbayas · CC BY-SA 3.0 · https://commons.wikimedia.org/wiki/File%3AStack_of_books.jpg
* **Harry Potter 1st USA ed. complete hardback set stacked with ruler horizontal.JPG** — BrokenSphere · CC BY-SA 3.0 · https://commons.wikimedia.org/wiki/File%3AHarry_Potter_1st_USA_ed._complete_hardback_set_stacked_with_ruler_horizontal.JPG
* **Old book bindings.jpg** — Tom Murphy VII · CC BY-SA 3.0 · https://commons.wikimedia.org/wiki/File%3AOld_book_bindings.jpg
* Las fotos CC BY / CC BY-SA se conservan en el repositorio con su autor y licencia; ninguna se usa como textura ni sale en el video.
### Voz
* **Voz de referencia:** `voice_ai/ref_nueva/voz_referencia.mp3`, entregada por el autor; se clona su timbre con **Chatterbox multilingüe** (Resemble AI, licencia MIT según su ficha). No se usa ninguna voz anterior (se descartó la de la ronda 1).
* **Solo como medidores (no se distribuyen ni forman parte del audio):** Whisper small (Apache-2.0 según su ficha), SpeechBrain ECAPA (Apache-2.0), WavLM-SV de Microsoft (la ficha no declara licencia; solo se usó para una comprobación independiente), `audeering/wav2vec2-…-emotion-msp-dim` para el *arousal* (**CC BY-NC-SA 4.0: no comercial**, solo medidor), DNSMOS/SQUIM, CLAP de LAION (Apache-2.0), `open_clip` (CLIP de OpenAI) para comparar imagen y texto.
### Imagen
* **Pata de oso con el «3» estilo GTA:** dibujada por código (`render/pintura/pata_oso.py`), inspirada en el estilo de ese tipo de numeral; **no se usa el archivo de la fuente Pricedown ni el logo de Rockstar** (la licencia de Pricedown es ambigua/no comercial).
* Etalonaje por composición (`render/color_script.py` v3) y libro de hojas apiladas (`render/personajes/mascota_3d.py`): código propio sobre Blender (GPL) y OpenCV/NumPy/Numba.
### Música
* Tango v13: mismas muestras que la v12 (Splendid Grand Piano, Karoryfer Meatbass, VSCO-2-CE —CC0, con la percusión/güiro nueva— y GeneralUser GS por SoundFont); sin IA generativa de sonido.
### Ronda 4
* **Gato peludo (mascota nueva):** forma y colores tomados del dibujo del propio autor (permiso expreso), vectorizado con `vtracer` (visioncortex, MIT) y completado por código con skia-python (BSD); sin IA generativa de imágenes. Los memes son formas genéricas (hámster, shiba, capibara), sin personajes con marca registrada.
* **Voz (herramientas de procesado y medición, no forman parte del audio):** Praat/Parselmouth (GPL-3.0), PyWorld (MIT), Pedalboard (GPL-3.0), librosa (ISC), faster-whisper/Whisper small (MIT/Apache-2.0 según sus fichas), SpeechBrain ECAPA (Apache-2.0), DNSMOS vía `speechmos` (MIT). La voz sigue siendo el clon de Chatterbox multilingüe (MIT) de la referencia del autor.
* **Escenas:** verificador propio (residuo espectral de saliencia, contraste WCAG con máscaras de tinta locales) sobre OpenCV/NumPy.

### Ronda 5
* **Voz:** clon de la voz del audio nuevo del autor con Qwen3-TTS 1.7B Base (Apache-2.0); mediciones con Whisper, SpeechBrain ECAPA, pyloudnorm.
* **Música (generada con IA):** ACE-Step 1.5 (pesos MIT, ACE Studio / StepFun) con acestep.cpp (MIT, Serveurperso); timbre guiado por *Black And Green Guitars* y *Meatbass* de Karoryfer Samples (CC0) tocados con sfizz (BSD-2) y un esqueleto de 12 compases propio; master con Pedalboard. Mediciones con PANNs, CLAP (Apache-2.0), mosqito y madmom. Los 20 clips de GTZAN blues solo se midieron (no están en el repositorio ni en el video). Los datos de entrenamiento de ACE-Step no están documentados con detalle: riesgo residual declarado.
* **Árboles y animal:** código propio (`render/pintura/`).
