# Créditos y licencias · Episodio 005 (Vetusodon, rediseño)

## Voz
* Síntesis: **Kokoro-82M** (Apache-2.0, voz base `em_alex`) → conversión de timbre **Seed-VC** (GPL-3.0, solo se distribuye el audio resultante), −3,5 semitonos. Voz diseñada, **no clonada** de ninguna persona real.
* Postproceso propio (EQ, compresión suave, sala corta) en `voice_ai/`.

## Música
* **Tango original** (estilo clásico rioplatense, tempo lento) compuesto por código en `musica/tango_v9.py`; la grabación de referencia se usó solo para estudiar tonalidad y sensación, no se copia ni se distribuye.
* Instrumentos: SoundFont **GeneralUser GS** (S. Christian Collins; licencia permisiva que permite uso comercial; acordeón *Tango Accordion*, contrabajo, piano, cuerdas) renderizado con `tinysoundfont`.

## Efectos de sonido
* **Todos generados por código** (foley procedural): `sfx/foley_v5.py` y las funciones de síntesis de `render/mezcla_v11.py` (fuego, pasos y hojas pisadas, tierra, olfateo, masticado, agua, grillos, alas de insecto, campana, ladrido, botón, hoja de papel). No hay muestras de terceros en el producto final.

## Imagen
* Todo el arte es procedural/vectorial propio (motor 2.5D en Python, `skia-python`, `opencv`, `numpy`). Tipografía manuscrita: **Caveat** (SIL OFL).
* Científicos y narrador: personajes **ficticios** en estilo caricatura; no usan fotos ni retratos de personas reales.

## Datos
* Ver `fuentes.md` (etiquetas [C]/[I]/[H]/[E] y fuentes por afirmación).
