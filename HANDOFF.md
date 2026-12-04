# HANDOFF · Documental Vetusodon v5 (rediseño) — estado y cómo retomar

Rama de trabajo: `claude/vetusodont-documentary-redesign-4iv0bj` (partió de `ccr-f39b9549-g46tbu`). Leer primero este archivo, después `episodio-005-vetusodon/guion_v4.md`.

## Preferencias del autor (respetar)
- Mantener siempre el modo plan activo antes de implementar.
- Voz **grave y profunda**, humana, rioplatense; no usar Qwen3-TTS, F5-TTS ni el «humanizador» viejo.
- Entrega: grabación final en **4–5 partes < 95 MB** (≈ 300–400 MB en total) + `unir.sh` + `.srt` aparte (no quemado). Se envían al chat con SendUserFile (el autor no lee el repo). Nunca objetos sueltos.
- Duración ≥ 21:00, 1080p/24. Reglas duras: ningún plano > 4 s, evento nuevo ≤ ~2 s, ningún animal «solo caminando» > 5 s, un color dominante por escena.

## Qué hay (todo en `episodio-005-vetusodon/`)
| Pieza | Archivo |
|---|---|
| Guion v4 (47 escenas, 154 líneas, datos verificados) | `guion_v4.md`, `fuentes.md` (adendas v4/v5), `estilo_narrador.md` |
| Línea de tiempo con duraciones reales de voz | `render/tiempos_v4.py` → `render/planos.json` (558 planos, 25,0 min) |
| Motor: paisaje 2.5D, libreta, intro, gag, hotel, identidad (marco de diario, papel rasgado, pasar página) | `render/pipeline.py` (+ `engine/world/capas/escenario/cuaderno/laminas/intro/hotel/identidad/gradiente`) |
| Mascota v5 (libro gordo con pata de oso, patas negras) | `render/personajes/mascota_v5.py` |
| Gag de suscripción (19 s, superpuesto en la escena 24) | `render/gag_v5.py` (`--check` valida contacto/campana/ladrido) |
| Científicos (caricaturas) + busto/hotel; narrador humano (asset, no se usa) | `render/personajes/cientificos.py`, `assets/personajes/NARRADOR.md` |
| Cameos de la mascota (≤ 4 s, 5 escenas) | `render/cameos.py` (`--check`) |
| Voz | `voice_ai/generar_narracion_v4.py` (Kokoro em_alex → Seed-VC F0, −3,5 st), salida `voice_ai/narracion/linea/<id>.wav` |
| Música | `musica/tango_v9.py` (tango original), stems `musica/wav_full/` (no versionado), `musica/forma.json` |
| SFX | procedurales: `sfx/foley_v5.py` + `render/mezcla_v11.py` |
| Mezcla final −16 LUFS | `render/mezcla_v11.py` → `video/audio/vetusodon_v11.wav` |
| Render por planos (reanudable) | `render/render_planos.py` → `video/cache/v5/shots/shot_NNNN.mkv` |
| QA de encuadre (¿se ve el animal?) | `render/qa_visibilidad.py` |
| Ensamblado en partes + `unir.sh` + SRT | `render/ensamblar_v5.py`, `render/srt_v5.py` → `video/entrega_v5/` |
| Reglas duras sobre los planos | `render/validar_reglas.py` |
| Créditos/licencias | `creditos.md` |

## Estado actual (actualizado en cada hito)
- ✔ Narración completa (154/154, `voice_ai/narracion/linea/`, respaldo opus en `narracion/respaldo/`).
- ✔ QA de encuadre: 226 planos de paisaje sin marcados (`render/encuadres.json` guarda los ajustes de cámara por plano; `render/afinar_encuadres.py` los recalcula).
- ✔ Mezcla final (`video/audio/vetusodon_v11.wav`, 25,01 min, −16,0 LUFS, pico −1,5 dBFS; campana→ladrido 1,30 s) y `validar_reglas.py` OK.
- ✔ Render de los 558 planos (36.016 cuadros, todos con su cantidad exacta; ~13 h de CPU en 4 núcleos, reanudable).
- ✔ Ensamblado: 5 partes en `video/entrega_v5/` (87,2 · 77,2 · 89,0 · 74,5 · 84,1 MB = 412 MB; 1080p/24, 25:00,7), `unir.sh`/`unir.bat` probados (concat = suma de partes), `vetusodon.srt` (329 cues, + uno por parte), audio −16,0 LUFS verificado sobre el .mp4. Los .mp4 no se versionan (`.gitignore`): se entregan por el chat.
- ✔ Revisión visual de fotogramas: gag (botón, caída, hoja sobre campana, ¡GUAU!, salida), hotel final, capítulos y láminas.
- Para rehacer el audio (otra voz/tango): `render/mezcla_v11.py` y luego `ensamblar_v5.py` (recodifica; si solo cambia el audio basta con remuxar).

## Cómo retomar (en este orden)
1. **Narración** (≈ 24 s de cómputo por línea; 154 líneas, ~2–3 h en 4 CPU). Reanudable por línea; tandas ≤ 100 min:
   `cd voice_ai && ./.venv_vc/bin/python generar_narracion_v4.py --pasos 12 --cfg 0.0 --tanda 100 > /tmp/narr.log` hasta ver `== NARRACION: COMPLETA`.
   ⚠ No correr nada pesado a la vez: la narración (torch) se vuelve ~10× más lenta si compite por CPU.
2. QA de encuadre y arreglo de planos marcados: `/home/user/Audios/.venv_render/bin/python render/qa_visibilidad.py --solo 0-139` (4 procesos con rangos distintos y `--salida qa_N.json`).
3. Render: `.venv_render/bin/python render/render_planos.py --workers 4 --nice 10` (reanudable; `--rehacer --solo 12,13` para rehacer planos). Estado en `video/cache/v5/shots/ESTADO_RENDER.json`.
4. Mezcla: `.venv_render/bin/python render/mezcla_v11.py`; validar con `render/validar_audio.py`.
5. Ensamblado: `.venv_render/bin/python render/ensamblar_v5.py --verificar` y luego sin flags (5 partes < 92 MB). Probar `unir.sh`.
6. Enviar partes + `unir.sh` + `vetusodon.srt` al autor con SendUserFile.

## Decisiones abiertas / avisos para el autor
- Voz: se usó la variante B2 (Kokoro `em_alex` → Seed-VC) por defecto; tango: semilla 1. El autor no llegó a elegir entre los candidatos; es remezclable sin re-renderizar el video (solo `mezcla_v11.py` + remux).
- SFX 100 % procedurales (sin muestras de terceros).
- Antes de publicar: cotejar PDF completo de Abdala et al. 2019, área de la provincia de Buenos Aires y autores de PNAS 2021 (`fuentes.md`).
