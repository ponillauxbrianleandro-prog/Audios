# Atribución de `mezcla2.wav` (referencia de timbre de la voz V2-Y)

`mezcla2.wav` (17,6 s, 22,05 kHz, mono) es una compilación de grabaciones de voluntarios de dos datasets abiertos, recortadas,
niveladas y unidas con `scripts/armar_mezcla.py` (receta exacta en ese archivo). Se usa solo como **referencia de timbre** para el
conversor de voz (Seed-VC); el audio de la voz final se genera con el modelo, no se copia de estas grabaciones.

| Parte | Origen | Licencia |
|---|---|---|
| `g8784` (trozos 1 y 3) | [Google Argentinian Spanish, OpenSLR 61](https://www.openslr.org/61/) (espejo `ylacombe/google-argentinian-spanish`, hablante masculino 8784) | CC BY-SA 4.0 |
| `22e4dbfb1dfd` (trozos 0, 1 y 2) | [Mozilla Common Voice 17.0, español](https://commonvoice.mozilla.org/) (espejo `fixie-ai/common_voice_17_0`), voluntario identificado solo por un prefijo de `client_id` | CC0 |

Cita requerida por los autores del dataset de Google: Guevara-Rukoz, A., Demirsahin, I., He, F., Chu, S.-H. C., Sarin, S.,
Pipatsrisawat, K., Gutkin, A., Butryna, A., Kjartansson, O. (2020). *Crowdsourcing Latin American Spanish for Low-Resource
Text-to-Speech.* Proceedings of LREC 2020, pp. 6504–6513.

Como la compilación incluye material CC BY-SA 4.0, **`mezcla2.wav` se comparte bajo CC BY-SA 4.0** (atribución + misma licencia).

No se incluyen en el repositorio: la grabación original del usuario, los pesos de los modelos, ni el audio de los narradores reales
de Educ.ar (CC BY-NC-SA) que solo se usaron para medir estadísticas (`metas_narradores_resumen.json`).
