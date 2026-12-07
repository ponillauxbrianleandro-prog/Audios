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
