# HANDOFF · Documental Vetusodon — v3 (rehacer completo) — estado y cómo retomar

Rama de trabajo: `claude/vetusodont-documentary-redesign-4iv0bj` (sin PR). Leer primero este archivo; el plan aprobado está en `/root/.claude/plans/compressed-seeking-wadler.md`.

## Preferencias del autor (respetar)
- Mantener siempre el modo plan activo antes de implementar.
- Entrega única al final, **en el chat con SendUserFile** (el autor no lee código ni el repositorio), en español, con declaración honesta de lo no logrado.
- Partes **< 95 MB** (tope práctico 92) + `unir.sh/.bat` + `.srt` aparte (no quemado). Duración ≥ 21:00, 1080p/24, sonoridad final −16 LUFS (pico ≤ −1,5 dBFS).
- Reglas duras: ningún plano > 4 s (la intro: cada uno de sus cortes ≤ 4 s), evento nuevo ≤ ~2 s, ningún animal «solo camina» > 5 s, campana/ladrido ≥ 1,2 s entre sí, un color dominante por escena (sin gris/blanco/negro), solo fauna y flora del Pérmico (nada de aves, tampoco en el sonido), marco de diario solo en las animaciones de la mascota, el final del guion no se toca, frase genérica «mirá otros videos», Vetusodon no es el ancestro.
- Voz humana (no «pollo en la garganta», sin saturar), música de tango con acordeón/bandoneón, ritmo y **más baja que la voz**, sonidos de fondo audibles, video dinámico, pelaje con hebras que se mueven, plantas vivas y densas, cámara variada, mascota con volumen/textura del libro, científicos con cuerpo y habitación a pantalla completa.
- Sin IA generativa de imágenes ni de sonido. No incluir datos personales del autor en pedidos externos.

## Qué hay (todo en `episodio-005-vetusodon/` salvo la voz)
| Pieza | Archivo |
|---|---|
| Herramientas probadas | `HERRAMIENTAS.md` |
| Guion v6 (intro de ráfaga ≈ 17 s, 171 líneas) | `guion_v6.md` (+ `voice_ai/guion_lineas.py`) |
| Voz (Chatterbox multilingüe clonando V2-Y + bucle de «oídos») | `voice_ai/generar_narracion_v6.py` → `voice_ai/narracion_v6/linea/*.wav`, `metricas.json`, `durs_v6.json`; crítico `voice_ai/critico_voz.py` |
| Línea de tiempo | `render/tiempos_v4.py` (duraciones de `durs_v6.json`; las que faltan, estimadas) → `render/tomas.py` → `render/planos.json` |
| Motor de pintura por código (cámara 3D real, flora procedural, animal con hebras, locomoción, comportamientos) | `render/pintura/` (`escena.py`, `flora.py`, `fauna.py`, `pelo.py`, `locomocion.py`, `comportamientos.py`, `tomas_nuevas.py`, `mascota_proc.py`, …), `render/world.py`, `render/biomes.py` |
| Etalonaje (rampas OKLab por escena, sin gris/blanco/negro) | `render/color_script.py` |
| Intro de ráfaga, hotel de científicos, gag | `render/intro_libro.py`, `render/hotel.py`, `render/gag_v5.py` |
| Render por planos (reanudable) | `render/render_planos.py` → `video/cache/v5/shots/shot_NNNN.mkv`; `render/estable.py` calcula el prefijo con narración ya terminada y lanza el render |
| Música | `musica/tango_v11.py` (122 BPM), `musica/critico_musica.py` (oídos: madmom + PANNs) |
| Mezcla | `render/exportar_motor.py` → `render/eventos_motor.json` (apoyos/olfateos del motor) → `render/mezcla_v13.py` (voz −17 LUFS, música −16 dB bajo la voz, ambientes reales CC0, foley sincronizado, limitador propio) |
| Ensamblado | `render/ensamblar_v5.py` (`--audio`, `--partes`, `--total-mb`, `--tope-mb 92`, `--verificar`) → `video/entrega_v5/` |
| Verificación | `render/validar_reglas.py`, `render/validar_color.py`, `render/critico_visual.py` (flujo óptico, parpadeo, lugares repetidos, variedad de cámara), `render/verificar_entrega_v3.py --escribir` → `CHECKLIST_AUTOR.md` |

## Cómo retomar (todo es reanudable)
1. Narración: `cd voice_ai && .venv_tts2/bin/python generar_narracion_v6.py --intentos 3 --hilos 3` (salta las líneas con `ok: true`). Usa ≈ 8–10 GB: no correr a la vez render con más de 2 procesos ni `exportar_motor.py`.
2. Línea de tiempo: `.venv_render/bin/python episodio-005-vetusodon/render/tomas.py` y `validar_reglas.py`.
3. Render: `render/estable.py --lanzar` (solo escenas ya narradas) o `render_planos.py --workers 4 --nice 19 [--solo a-b]` (para rehacer un plano, borrar su `.mkv`).
4. Audio: `exportar_motor.py` (≈ 7 min) → `mezcla_v13.py` (−16 LUFS) → `musica/critico_musica.py` sobre un tramo con los oídos (`voice_ai/.venv_ears`).
5. Entrega: `ensamblar_v5.py --audio … --partes 6 --total-mb … --tope-mb 92` → `verificar_entrega_v3.py --escribir`.

## Estado al escribir esto (v3 en curso)
- ✔ Herramientas, guion v6, motor de pintura por código, intro, etalonaje, mezcla v13 con ambientes reales, planificador/validadores, «ojos» visuales.
- ⏳ Narración completa (se genera línea por línea con control de calidad), render completo de ≈ 38 mil cuadros, mezcla final, ensamblado y verificación final.
- Límites ya conocidos (se declaran al autor): umbral de limpieza de voz relajado a HNR ≥ 3,1 dB por línea (media medida ≈ 4,2 como la referencia) y 5 líneas aceptadas a mano; los «oídos» son medidores, no personas; muestras reales de instrumentos (VCSL) no se pudieron obtener (red limitada): el acordeón sale de SoundFonts MuseScore/FluidR3 (PANNs «Accordion» ≈ 0,9); pulido visual pendiente (paredes de troncos en grúas bajas, algunas rocas, suelo a contraluz).
