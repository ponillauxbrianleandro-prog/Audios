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

## Estado actual (v2: rediseño total, en producción) — actualizado en cada hito
La entrega v5 (25:00) fue rechazada; se rehace TODO (plan aprobado: `/root/.claude/plans/compressed-seeking-wadler.md`; exigencias punto por punto: `episodio-005-vetusodon/CHECKLIST_AUTOR.md`).
- ✔ Herramientas (`HERRAMIENTAS.md`), guion v5 (`guion_v5.md`, 176 líneas, 25,66 min de voz → línea de tiempo 27,4 min, 614 planos), color script de 3 roles (`render/color_script.py`), intro/hotel en colores del libro, sin marco de diario.
- ✔ Código listo: criatura 3D (`render/criatura_3d*.py`, Cycles, pelo en hebras, escenas independientes por especie, calibración de exposición `GAIN_RGB/GAIN_LOD`), científicos 3D (`render/personajes/cientificos_3d.py` → atlas `assets/cientificos3d/`; `cientificos.busto()` los usa si existen), mascota 3D (`personajes/mascota_3d.py`, secuencias), tango v10 (`musica/tango_v10.py` → `musica/wav_v10/`), mezcla v12 (`render/mezcla_v12.py`, muestras CC0 de `sfx/biblioteca.py`), `validar_color.py`.
- ⏳ En curso / pendiente (en este orden):
  1. **Narración** (Kokoro+Praat → Seed-VC, `voice_ai/correr_narracion_v5.sh`, 176 líneas, reanudable). Corre en los núcleos 0-2: `OMP_NUM_THREADS=3 taskset -c 0-2 voice_ai/correr_narracion_v5.sh > /tmp/narracion_v5.log &`. ⚠ Se frena ~6× si algo pesado le compite: todo lo demás va en el núcleo 3 (`taskset -c 3 nice -n 19`).
  2. Núcleo 3: atlas de científicos (`.venv_bpy/bin/python render/personajes/cientificos_3d.py atlas Abdala Gaetano Smith Rubidge Owen`) → luego `render/cola_trabajos.sh` (mascota: gag + cameos).
  3. Con la voz lista (los 4 núcleos): `criatura_3d_cola.py producir` (`.venv_bpy`, ~9.500 sprites) **a la vez que** `CRIATURA3D=1 render_planos.py` (consumidor; borra los sprites de cada plano al terminarlo) → render de los 614 planos.
  4. `mezcla_v12.py` (voz de `voice_ai/narracion_v5/linea`, tango v10) → `ensamblar_v5.py --audio …` (5 partes < 92 MB, `unir.sh/.bat`, `.srt`) → `validar_reglas.py`, `validar_color.py`, `validar_audio.py`.
  5. Comparación con referencias (`assets/ref_local/`), revisión de fotogramas, completar `CHECKLIST_AUTOR.md`, enviar con SendUserFile, declarar lo que no se logró.
- Presupuesto de cómputo (4 núcleos CPU): voz ≈ 8–10 h · sprites de criatura ≈ 12 h · render de planos ≈ 13 h · mascota ≈ 4 h · ensamblado ≈ 0,5 h. Todo reanudable; los mp4 no se versionan.
- Ramas/commits: solo `claude/vetusodont-documentary-redesign-4iv0bj`, sin PR; los mensajes de commit terminan con las líneas de atribución de sesión.

## Decisiones abiertas / avisos para el autor
- La música de referencia no llegó como archivo (solo la voz V2-Y); el tango v10 es original, inspirado en la sensación del tango de referencia del repositorio.
- Los rostros de los científicos son caricaturas 3D realistas, no retratos; el Vetusodon con pelaje es una reconstrucción hipotética (la piel fósil no existe).
- Antes de publicar: cotejar PDF completo de Abdala et al. 2019, área de la provincia de Buenos Aires y autores de PNAS 2021 (`fuentes.md`).
