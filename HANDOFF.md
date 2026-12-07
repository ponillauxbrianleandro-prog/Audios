# HANDOFF · Documental Vetusodon — v3 (rehacer completo) — estado y cómo retomar

Rama de trabajo: `claude/vetusodont-documentary-redesign-4iv0bj` (sin PR). Leer primero este archivo; el plan aprobado está en `/root/.claude/plans/compressed-seeking-wadler.md`.

## Sesión v12 (rama `ccr-c679ebb5-prvaud`): mascota 3D, voz profesional y tango con muestras reales
Pedido del autor: (1) mascota más parecida a su boceto (`assets/ref/mascota-boceto.png`): libro «gordo» (tapas que se curvan para contener las hojas, no un bloque), texturas de las 3 fotos reales; (2) herramientas de GitHub para analizar/modificar la voz; (3) tango real, ni agudo ni distorsionado ni «a IA». Alcance acordado: piezas verificadas (no se re-renderiza el documental de 21:49).
| Pieza | Dónde | Cómo regenerar |
|---|---|---|
| Mascota 3D (Blender Cycles) | `episodio-005-vetusodon/render/personajes/mascota_3d.py` (+ `mascota_mapa.py`, `render/pintura/libro_fotos.py`, texturas en `assets/mascota3d/tex/`) | `.venv_bpy/bin/python render/personajes/mascota_3d.py hoja` / `comparar` |
| Clips con la mascota 3D | `episodio-005-vetusodon/mascota3d_entrega/mascota-INICIO.mp4` (22,0 s) y `mascota-FINAL-suscripcion.mp4` (18,2 s), 1080p/24; imágenes de comparación al lado | `render/personajes/clips3d.py enumerar` → `renderizar` (reanudable, 309 sprites, ≈ 10 s c/u, `.venv_bpy`) → `componer inicio|gag <salida.mp4>` (`.venv_render`) |
| Voz | `voice_ai/cadena_voz.py`, `voice_ai/dsp_pro.py`; salidas en `voice_ai/procesadas/` (mp3 + informe json + espectros png) | `voice_ai/.venv_ears/bin/python voice_ai/cadena_voz.py in.mp3 [--modelos]` |
| Tango v12 | `musica/tango_v12.py` (composición + stems) → `musica/master_tango.py` (mezcla/master, informe json) → `musica/tango_v12.mp3` | `voice_ai/.venv_ears/bin/python episodio-005-vetusodon/musica/tango_v12.py` y luego `master_tango.py` |
| SFZ de VSCO-2-CE | `musica/sfz_vsco.py` → `musica/sfz/*.sfz` | VSCO no trae SFZ; se generan |
| Demo voz + tango | `musica/mezcla_demo.py` → `musica/demo_voz_tango.mp3` (+ informe json) | `… mezcla_demo.py` |
| Prueba de herramientas | `episodio-005-vetusodon/herramientas_prueba.py` → `herramientas_prueba.json` | `OMP_NUM_THREADS=1 voice_ai/.venv_ears/bin/python episodio-005-vetusodon/herramientas_prueba.py [nombre …]` |
Herramientas de terceros (git clone, ignoradas por git; las instala `episodio-005-vetusodon/instalar_herramientas_v4.sh`): sfizz (compilado), Splendid Grand Piano, Karoryfer Meatbass, VSCO-2-CE, SpeechMOS, madmom (rama principal), GeneralUser-GS. Detalle, resultados de prueba y fallas: `HERRAMIENTAS.md` («Sesión v12»), licencias en `creditos.md`, límites declarados en `CHECKLIST_LIMITES.md` (11–12 y 10).
Lecciones: el `Limiter` de pedalboard no sirve (+5 dB de ganancia, pico +0,77 dBTP) → `dsp_pro.limitador`; el procesado extra de voz baja los puntajes de UTMOS/audiobox → cadena mínima; HPF 70 Hz daña la F0 de una voz de ~95 Hz → 40 Hz; no correr render y modelos a la vez; el worker se reinicia a veces: los renders son reanudables.
Pendiente / abierto: no hay bandoneón libre en SFZ (fuelle por SoundFont); la voz sintética de la v6 puntúa bajo en UTMOS (1,28) — mejorar eso exige otro TTS o la voz V2-Y original (ausente); la escucha humana final del tango, de la voz y de la mascota es del autor.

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

## Estado final (v3 terminada, lista para entregar)
- ✔ Narración: 171 líneas (voz clonada Chatterbox multilingüe en bf16, bucle de «oídos» por línea). 10 líneas aceptadas a mano: 05_0, 05c_1, 08b_1, 09b_0, 10_0, 14b_2, 17_2, 24_3, 25_1, 30b_1.
- ✔ Línea de tiempo: 482 planos, 21:49, `validar_reglas.py` OK (plano más largo sin la intro 3,77 s).
- ✔ Render: 482 planos (`video/cache/v5/shots/`). Se rehicieron los 200 planos con tarjeta de datos porque la tarjeta saltaba de lado a lado dentro de un plano (ahora `Pipeline._lugar_tarjeta` decide el lado una vez por plano).
- ✔ Mezcla `mezcla_v13.wav`: −16,1 LUFS, pico −1,5 dBFS, música ≈ 16 dB bajo la voz, 1999 eventos de foley, ambientes reales CC0. Música medida sobre la mezcla sin voz: 122 BPM estables, «Accordion» ≥ 0,5 en 21 de 22 ventanas (mediana 0,83); el tramo de la extinción (~840 s) es de cuerdas y percusión.
- ✔ Ensamblado: 6 partes < 92 MB (≈ 505 MB), `unir.sh/.bat`, `.srt` aparte.
- ✔ Verificación: `verificar_entrega_v3.py --escribir` → `CHECKLIST_AUTOR.md` (números medidos + límites declarados).
- Aprendizajes para retomar: (1) correr narración y render a la vez revienta la RAM (15 GB): máximo 1 proceso de render junto a la narración; (2) `render_planos.py` se cuelga si un proceso hijo muere por falta de memoria: matar y relanzar (es reanudable); (3) `critico_visual.py` lee cuadros exactos con ffmpeg (OpenCV en .mkv busca mal) y mide el parpadeo con compensación de movimiento, umbral 20.
- Límites ya conocidos: ver `CHECKLIST_LIMITES.md`.
