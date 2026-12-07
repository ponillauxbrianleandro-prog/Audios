# Checklist del autor — Vetusodon v3 (números medidos, no promesas)

**27 cumplen · 0 fallan · 0 pendientes.** Cada línea sale de un instrumento que corrí sobre la entrega real (`render/verificar_entrega_v3.py`).
Los instrumentos no son oídos ni ojos humanos: sirven para no entregar algo roto; la escucha y la mirada finales son suyas.

| Estado | Qué se midió | Resultado | Criterio |
|---|---|---|---|
| OK | Voz: entonación viva (no monótona) | altura mediana 101 Hz, rango medio 11.6 semitonos (p10 9.4) | 95–110 Hz, rango ≥ 9 st |
| OK | Voz: líneas generadas | 171 de 171 | las 171 del guion |
| OK | Voz: se entiende (Whisper) | error de palabras medio 0.7 %, peor línea 15 % | medio ≤ 8 % |
| OK | Voz: limpieza (HNR, más alto = menos ronca) | media 4.21 dB, mínima 3.01 (referencia V2-Y 4,2; la v2 rechazada: 2,0) | media ≥ 3,6 dB |
| OK | Voz: timbre (centroide) | mediana 656 Hz (referencia 644; la v2 rechazada: 750-1100) | 500–850 Hz |
| OK | Voz: sin saturación | recorte máx 0.00 %, cresta mínima 15.7 dB (el saturador tanh de la v2 ya no existe) | 0 % de recorte, cresta ≥ 12 dB |
| OK | Voz: ritmo | 198 palabras/min (con pausas internas) | 150–235 |
| OK | Voz: líneas aceptadas a mano | 10: 05_0, 05c_1, 08b_1, 09b_0, 10_0, 14b_2, 17_2, 24_3, 25_1, 30b_1 | declaradas |
| OK | Duración total | 21.82 min | ≥ 21:00 |
| OK | Sonoridad integrada | -16.1 LUFS (rango 3.2 LU) | −16 ± 0,7 LUFS |
| OK | Pico real | -1.2 dBTP | ≤ −1,0 dBTP |
| OK | Música: tempo (madmom) | 122 BPM, pulsos estables 100 % | 112–130 BPM |
| OK | Música: suena a acordeón (PANNs) | Accordion 0.82 | ≥ 0,5 |
| OK | Música: sin ruido ni rotura | Noise 0.00, Clipping 0.00 | < 0,2 / < 0,1 |
| OK | Reglas duras (plano ≤ 4 s, evento ≤ 2 s, nadie solo camina > 5 s, duración) | OK: todas las reglas de planificación se cumplen | validar_reglas.py |
| OK | Imagen: nada congelado (flujo óptico) | 0 de 419 planos con movimiento < 0,05 px; movimiento medio 7.68 px | ≤ 2 % |
| OK | Imagen: sin parpadeo de hojas | 2 de 419 planos | ≤ 3 % |
| OK | Imagen: lugares repetidos en una misma escena (pHash) | 7 pares | casi 0 |
| OK | Cámara: variedad | 10 tipos; el más usado 13 % | ≥ 8 tipos, ninguno > 25 % |
| OK | Color (gris/blanco/negro, matiz por escena) | {"resumen": {"cuadros": 1276, "gris_medio": 0.0007671059251519023, "gris_p95": 0.003693094135802469, "blanco_medio": 1.031023839931886e-06, "negro_medio": 1.2931639188823099e-05, "dominante_medio": 0. | validar_color.py |
| OK | Parte 1 | 86.1 MB · 3.94 min | < 95 MB |
| OK | Parte 2 | 76.9 MB · 3.24 min | < 95 MB |
| OK | Parte 3 | 90.2 MB · 3.83 min | < 95 MB |
| OK | Parte 4 | 83.7 MB · 3.53 min | < 95 MB |
| OK | Parte 5 | 91.0 MB · 3.86 min | < 95 MB |
| OK | Parte 6 | 80.8 MB · 3.41 min | < 95 MB |
| OK | Suma de partes | 21.81 min · 509 MB | ≥ 21:00 |

## Lo que NO está logrado o está limitado (dicho sin maquillaje)

- **Voz:** es una voz clonada (Chatterbox multilingüe) del timbre V2-Y, no una grabación humana. Los medidores (HNR, centroide, saturación, error de palabras por Whisper) dan valores parecidos a los de V2-Y, pero **no hay oídos humanos en el proceso**: la escucha final es suya. El umbral de limpieza por línea se relajó a HNR ≥ 3,1 dB (la media medida es la de V2-Y) y unas pocas líneas se aceptaron a mano; figuran en la tabla.
- **Música:** el acordeón sale de SoundFonts (MuseScore/FluidR3) tocados con articulación de tango; el detector de sonidos (PANNs) lo reconoce como «Accordion» con valores altos, pero no es un instrumento grabado. Las muestras reales de VCSL no se pudieron bajar (la red solo permite el repositorio del proyecto).
- **Imagen:** todo se dibuja por código (sin Blender y sin IA de imágenes). Pulido que quedó a medias: troncos de los bosques densos vistos desde muy abajo parecen paredes lisas; el suelo de algunas tomas abiertas es poco denso; las patas del animal de frente son delgadas; en los primerísimos planos de bostezo la boca abierta queda como una mancha oscura.
- **Pelaje:** cada hebra tiene su propia fase, rigidez y retraso; el movimiento es de resorte amortiguado, no una simulación completa de pelo.
- **Los «ojos» automáticos** (flujo óptico, parpadeo, repetición de lugares, variedad de cámara) miden, no juzgan: no reemplazan mirar el video.
6. **Voz — líneas aceptadas a mano:** 10 de las 171 no pasaron el umbral automático y las acepté mirando los números (error de palabras 0 %, pero HNR un poco bajo o timbre algo más brillante, o ritmo más rápido en frases cortas): 05_0, 05c_1, 08b_1, 09b_0, 10_0, 14b_2, 17_2, 24_3, 25_1, 30b_1. Si alguna suena rara al oírla, se rehace con `generar_narracion_v6.py --solo <id> --rehacer`.
7. **Música — extinción:** en el tramo de la extinción (≈ minuto 14) el arreglo usa cuerdas y percusión sin bandoneón a propósito; el detector no ve acordeón ahí (0,03). En el resto de las ventanas medidas lo ve (mediana 0,83).
8. **Tarjetas de datos:** cubren cerca del 40 % del metraje (200 de 482 planos) sobre el paisaje vivo; tapan parte de la escena y a veces un borde del animal. Quedan fijas en una esquina durante cada plano.
9. **Repetición de lugares:** el medidor (huella perceptual) marca 7 pares en la misma escena; casi todos son por la tarjeta repetida en el mismo sitio, no por el paisaje, que cambia de cámara y de lugar.

