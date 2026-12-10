# Progress

## Done
- [x] Channel base (ep001): research, script, art engine v1, audio pipeline, `episodios/ep001-gta6/`.
- [x] Standing intent stored in English: `docs/brief.md`; owner's rules in `CLAUDE.md`.
- [x] Voice recovered from `ccr-c679ebb5-prvaud` (round 4): `voice_ai/`, verified with `bash voice_ai/verify_voice.sh`.
- [x] Tool kit (≥ 7 art-by-code tools merged in one engine) + one-command bootstrap (`tools/bootstrap.sh`), manifest, smoke test: all green, including diffvg and bpy.
- [x] Engine v2: sculpt z-buffer, strands/fur, materials, facets, silhouette gates (`docs/workflow.md`).
- [x] Niko Bellic from scratch with staged ledger and polygonal variant (`docs/showcase/`).
- [x] Video watching verified (short and long, `tools/video_watch.py`) and search channels verified (`tools/search.py`).
- [x] ep002 "new style" cat Short (9:16, 25 s, silent, kinetic subtitles) built by `episodios/ep002-gato-nuevo-estilo/build.py`. REJECTED by the owner (flat, sideways, off-palette); kept as history/baseline.
- [x] Round 2 (ep003, `episodios/ep003-gato-albion/`): own numba mesh rasteriser + code-built low-poly cat with shard tufts + real-geometry street canyon, poster palette measured from pixels, painterly passes with G'MIC + xphoto + libmypaint, numeric gates (`gates.py`). See `docs/pipeline_map.md`.

## Open / honest limits
- YouTube video download is blocked by YouTube's bot check from this IP (not bypassed). The Albion cat gait could therefore not be watched; the cat gait is an analytic trot cycle (slip-free by construction, verified in `gates.json`). Needs owner cookies (`cookies.txt`) or another allowed source to copy real game motion.
- Niko is a stylised painterly bust, not a close likeness; hands and leather need work.
- Cat is a faceted low-poly look with shard tufts in the poster palette (Albion-style), not photoreal fur. The owner's drawing could not be auto-segmented; the silhouette gate uses a hand-traced outline.
- The painterly pass is screen-space (grid anchored to the screen), so strokes do not stick to surfaces; blend is kept light to avoid swimming.
- Reddit JSON is blocked; `tools/search.py reddit` falls back to generic web results.
- GTA research protocol (little-known facts, bugs, patch checks) is stored in `docs/brief.md` §5 and is executed in future chats, not here.

## Rebuild everything
```bash
bash tools/bootstrap.sh all && source tools/env.sh
python tools/smoke_test.py
bash voice_ai/verify_voice.sh
```

## Rebuild ep002 (cat Short)
```bash
cd episodios/ep002-gato-nuevo-estilo && source ../../tools/env.sh
python build.py layers            # parallax layers -> cache/ep002 (git-ignored)
python build.py still 2 1.5 1.0   # one still: shot 2 at 1.5 s, quality 1.0
python build.py render 1.0 --workers 4    # 750 frames, resumable, ~32 min on 4 cores
python build.py assemble 1.0      # -> final.mp4 (1080x1920, 30 fps, 25 s, no audio, ~43 MB, x264 crf 26 capped at 14 Mb/s)
```

## Rebuild ep001
```bash
bash tools/bootstrap.sh && source tools/env.sh
.venv-chatterbox/bin/python audio/voice/synth_chatterbox.py episodios/ep001-gta6/frases.json episodios/ep001-gta6/audio/crudo
python audio/voice/humanize.py episodios/ep001-gta6/frases.json episodios/ep001-gta6/audio/crudo episodios/ep001-gta6/audio/narracion
python -m engine.backdrops
python episodios/ep001-gta6/build.py video 1.0
python episodios/ep001-gta6/mix.py
```

## ep002 verification (final.mp4)
- ffprobe: h264, 1080x1920, 30 fps, 750 frames, 25.000 s, no audio stream, 43 MB.
- Frame-to-frame difference: the only large jumps are the three intended cuts (frames 150, 420, 600) with whip/flash; no unexplained flicker.
- Contact sheet + stills: `docs/showcase/gato_*.jpg|png`. Subtitles and end card ("el link del canal / está en la descripción") legible at full size.
- Known visual limits: side view reads a bit like a plush/weasel (small head, chunky legs); fur is stylised plush rather than photoreal; the gait is analytic, not copied from the Albion cat.

## ep003 verification (final.mp4, round 2)
- ffprobe: h264 yuv420p, 1080x1920, 30 fps, 750 frames, 25.000 s, no audio, ~36 MB (x264 crf 23 capped 12 Mb/s). Render: 750 frames at ~2.4 s/frame effective on 4 cores (~31 min), painterly pass included.
- `python gates.py` -> `episodios/ep003-gato-albion/gates.json`, all pass: gaze (7 head-off-travel intervals > 35 deg, 13.4 s with the head toward the camera, 12 blinks), foot slip 0.10 cm/frame max (stop solved as a falling cadence that halts with all four feet planted), palette 98.7 % of pixels within the poster path (foreign hue 0 %), frame-diff spikes only at the three cuts, translation parallax near/far median 6.2 (depth range p95/p5 median ~20; side-on moments are shallow, min 3), silhouette IoU 0.78 vs the owner's drawing (hand-traced outline), CLIP similarity to the Albion reference 0.446 vs 0.378 for the rejected v1.
- Honest visual limits: the cat reads as a fluffy faceted shard coat; Albion's reference has fewer, larger clean planes and a more readable body. Side-on shots show less background depth than down-the-street shots. Gait is analytic (no Albion footage available).
- Showcase stills: `docs/showcase/ep003_*`.

## Rebuild ep003
```bash
bash tools/bootstrap.sh all && source tools/env.sh && make -C tools
cd episodios/ep003-gato-albion && python build.py render 1.0 --workers 4 && python build.py assemble 1.0 && python gates.py ../../cache/ep003/frames/q1.0 1.0
```
