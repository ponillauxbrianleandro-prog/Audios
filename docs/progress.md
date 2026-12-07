# Progreso

- [x] F0 · Herramientas base instaladas y probadas (`bash tools/bootstrap.sh`, `python tools/smoke_test.py`)
- [x] F1 · Investigación (≥2 fuentes por dato) + guion rioplatense → `episodios/ep001-gta6/{fuentes.md,guion.md}`
- [x] F2 · Motor de arte (`engine/`) + Style Bible (`docs/style-bible.md`) + style gate (`tools/style_check.py`)
- [x] F3 · Sprites: auto de los 80 con detalle, Jason/Lucia (perfil), avioneta, UI de mando
- [x] F4 · Audio: voz generada con Chatterbox (clon de la voz generada, no de la humana) + humanización + música original + SFX + mezcla
- [x] F5 · Episodio 001 (`episodios/ep001-gta6/`): `build.py` (render), `mix.py` (audio + mux), `final.mp4`
- [ ] F6 · Pulido (siguiente): fondos con más detalle (texturas de fachada/asfalto), rostros más cercanos, Blender solo si el gate ya pasa

## Cómo rehacer el episodio 001
```bash
bash tools/bootstrap.sh && source tools/env.sh
.venv-chatterbox/bin/python audio/voice/synth_chatterbox.py episodios/ep001-gta6/frases.json episodios/ep001-gta6/audio/crudo   # (salta las que ya existen)
python audio/voice/humanize.py episodios/ep001-gta6/frases.json episodios/ep001-gta6/audio/crudo episodios/ep001-gta6/audio/narracion
python -m engine.backdrops                                  # hornea los fondos a cache/bk (gitignored)
python episodios/ep001-gta6/build.py video 1.0              # 1547 cuadros, ~3 min con 4 núcleos
python episodios/ep001-gta6/mix.py                          # mezcla (-14 LUFS) + mux -> final.mp4
python tools/style_check.py --video episodios/ep001-gta6/final.mp4 12
```
