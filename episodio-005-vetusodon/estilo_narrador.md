# Estilo del narrador (guion v3)

**Modelo elegido: Diego Golombek** (biólogo, cronobiólogo, CONICET; colección «Ciencia que ladra»; *El parrillero científico*, *Demoliendo papers*, *Sexo, drogas y biología*).
Motivo: divulgador argentino con mucho material público, tono informal y con humor, desacraliza la ciencia, parte de lo cotidiano y trata la divulgación como literatura.
Fuentes consultadas: notas de CONICET y educ.ar sobre su trabajo. No se copian frases suyas: se toman rasgos de manera.

## Rasgos a aplicar (sin citar textual)
- Entrar por lo cotidiano (asado, milanesa, consorcio, colectivo) y recién después el concepto.
- Humor seco y autocorrección: «bueno, en realidad…», «ojo, que esto es una hipótesis».
- Desacralizar: los científicos son gente curiosa, se equivocan, discuten; la ciencia es «eso que pasa mientras uno hace otra cosa».
- Preguntas al espectador, voseo natural, frases cortas alternadas con una larga que remata.
- Siempre decir qué es dato y qué es suposición (etiquetas [C]/[I]/[H] del guion).
- Cero solemnidad vacía; emoción solo donde se la gana (final).

## Personaje argentino real en la historia
**Fernando Abdala** (paleontólogo tucumano, CONICET, autor de la descripción de *Vetusodon* en 2019; vivió 14 años en Sudáfrica). Aparece como científico-personaje con frases ficticias marcadas [E], nunca como cita. Datos de su nota en CONICET (11/06/2019): único cinodonte con postcaninos simples en forma de conos; inusualmente grande para su época; la evolución hacia los mamíferos no fue siempre «progresiva».

## Científicos-personaje del video (caricatura realista)
Owen (ya existe, `biblioteca/owen.py`), Abdala, Leandro Gaetano, Roger Smith, Bruce Rubidge + 1–2 de apoyo. Cada uno con animación de reposo propia para la escena final del hotel.

---
## Adenda v4
**Fuentes de estilo consultadas (03/12/2026):** notas y entrevistas públicas de Golombek (educ.ar «desacralizar a la ciencia», El Mostrador, La Tercera, Montevideo Portal, Revista Digital Universitaria UNAM). Rasgos confirmados, aplicados **de manera** (nunca frases textuales): el rigor no se negocia pero se cuenta con humor, analogía y ficción; partir de los intereses de la gente; «endurecerse sin perder la ternura» (final tierno, cuerpo riguroso); ejemplos cotidianos.

**Marcas de actuación** (las lee `voice_ai/guion_lineas.py` y las aplica `humanizar_v2.py`): `[pausa]` 0,5 s · `[pausa larga]` 1,1 s · `[lento]` ritmo ×0,90 · `[rápido]` ×1,06 · `[grave]` −1 semitono, ritmo ×0,94 · `[aparte]` ritmo ×1,05, −3 dB, tono −0,5 st (comentario dicho al pasar) · `[suspiro]` respiración audible antes. `*palabra*` = énfasis (tono +, duración +12 %).

**Léxico y ritmo rioplatense:** voseo siempre (imaginá, mirá, fijate, tenés, sabés); «bicho», «pelusón», «el vecino grandote», «consorcio», «colectivo», «cajón», «poco más que…»; diminutivos con cariño («huesitos», «conitos»), nunca infantilizar. Frases cortas, una larga que remata; pregunta al espectador cada 2–3 escenas; autocorrección («bueno, en realidad…», «ojo»). Latinismos y nombres propios con respelling en `voice_ai/pronunciacion.json` (acento final en -odon: Vetusodón, Diictodón, Trinaxodón).

**Dato vs. suposición:** siempre se dice en voz cuál es cuál («no está demostrado», «es una hipótesis», «pura inferencia»). Las cifras van en palabras y con «según algunas estimaciones» cuando son rangos.

**Globos:** `GLOBO[Owen]` = broma (†1892). Los vivos solo dicen `DATO[...]` o `CITA[...]` (ver `fuentes.md`, política de globos).

---
## Adenda v5 (voz y guion)
- **Energía:** voz levemente enérgica, irregular y viva (ritmo ≈ 165–175 palabras por minuto, no los 140 de la v4), ironía puntual, nunca monótona. El ritmo sale del guion (frases cortas / una larga que remata, preguntas, interjecciones) y de las marcas.
- **Marcas nuevas:** `[energía]` (tempo ×1,06, más salto de tono), `[ironía]` (leve bajada de tono y remate seco con micro-pausa antes de la última frase), `[ternura]` (ritmo ×0,92, −2 dB, más suave). Las demás siguen igual (ver guion_v5.md).
- **Persona natural:** primera, segunda y tercera persona mezcladas sin avisar; el espectador es parte del video.
- **Cada dato duro** (cifra, término) lleva una bajada afectiva/cotidiana: el gordo pelusón, tu gato que amasa, tu perro que gira antes de echarse.
- **Vida, sociabilidad y amor** (escenas 09b, 12, 12b, 13b, 32): leche, cuidado de crías, juego, convivencia. Siempre con etiqueta [C]/[I]/[H] dicha en voz.
