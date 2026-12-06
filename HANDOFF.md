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

## Estado actual (v2: rediseño total) — ENTREGA FINAL LISTA
La entrega v5 (25:00) fue rechazada; se rehizo TODO (plan aprobado: `/root/.claude/plans/compressed-seeking-wadler.md`; exigencias punto por punto con resultados medidos: `episodio-005-vetusodon/CHECKLIST_AUTOR.md`).
- ✔ Herramientas (`HERRAMIENTAS.md`), guion v5 (`guion_v5.md`, 176 líneas), narración completa (Kokoro+Praat → Seed-VC), color script de 3 roles (`render/color_script.py`), intro/final en colores del libro, sin marco de diario fuera de la mascota, criatura 3D (`render/criatura_3d*.py`), científicos 3D, mascota 3D, tango v10 + SFX CC0 (`render/mezcla_v12.py`).
- ✔ Render de los 614 planos (27,42 min, 1080p/24) con la criatura 3D en paisaje/gag/intro; ensamblado en **6 partes** (80–90 MB, total 515 MB) → `video/entrega_v5/` (`vetusodon_parte1..6.mp4`, `unir.sh/.bat`, `vetusodon.srt` y un `.srt` por parte). Los mp4 no se versionan (`.gitignore`).
- ✔ Verificado sobre las partes finales: 27:25 · −16,0 LUFS / pico −1,5 dBFS · 1.646 cuadros de color (gris medio 0,0005; 1 cuadro apenas sobre el límite de blanco: mapa crema de Sudáfrica) · `validar_reglas.py` OK · `unir.sh` probado · comparación con referencias (`render/comparar_referencias.py`, ΔE 4,3–6,6).
- ⚠ No logrado del todo (declarado al autor): voz (ECAPA 0,79 vs ≥ 0,80; F0 mediano ~109 Hz vs 93–102; WER 0,095 vs ≤ 0,05 en la muestra de 17 líneas); escena violeta más oscura que los cerezos de referencia; amarillo menor que en la referencia ámbar/ocre; ladridos del gag a 0,6 s entre sí (campana↔ladrido ≥ 3,1 s); cielos coral-rosados en rojo/ceniza; pelo en hebras solo se aprecia en primeros planos.
- Si hay que rehacer algo: todo es reanudable. Render por planos: `render/render_planos.py` (+ `criatura_3d_cola.py producir` para los sprites 3D, ver `render/producir_ciclico*.sh`); audio: `render/mezcla_v12.py`; ensamblado: `render/ensamblar_v5.py --audio ../video/cache/v5/audio/mezcla_v12.wav --partes 6 --total-mb 520 --preset medium --filtro hqdn3d=0.6:0.6:2:2`.
- Ramas/commits: solo `claude/vetusodont-documentary-redesign-4iv0bj`, sin PR; los mensajes de commit terminan con las líneas de atribución de sesión.

## Decisiones abiertas / avisos para el autor
- La música de referencia no llegó como archivo (solo la voz V2-Y); el tango v10 es original, inspirado en la sensación del tango de referencia del repositorio.
- Los rostros de los científicos son caricaturas 3D realistas, no retratos; el Vetusodon con pelaje es una reconstrucción hipotética (la piel fósil no existe).
- Antes de publicar: cotejar PDF completo de Abdala et al. 2019, área de la provincia de Buenos Aires y autores de PNAS 2021 (`fuentes.md`).
