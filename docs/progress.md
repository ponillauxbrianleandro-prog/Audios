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

## ep004 verification (final.mp4, round 3: clean pastel Albion) - read this first
- ffprobe: h264 yuv420p, 1080x1920, 30 fps, 672 frames, 22.400 s, no audio, 9.1 MB (x264 crf 23). Render: 672 frames at q=1.0 on 4 workers, ~43 min; shot 2 (frames 150-251) was re-rendered once after a fix (see below). Script has no "made by code" line (OCR gate).
- Look: the mesh is only an invisible depth/normal/id guide; the visible picture is paint (pykuwahara planes, surface-anchored libmypaint strokes, graph-cut shadow shapes, skia-pathops rim, static grain). Removed vs ep003: bloom, DoF, specular, G'MIC, oil, per-frame noise. Cat = 298-face chunky head + 41 tufts (limit 70). Proof: `docs/showcase/ep004_proof_stages.png`, `ep004_proof_head.png`, stills `ep004_a..d.jpg`.
- `python gates.py` -> `episodios/ep004-gato-albion-limpio/gates.json`. PASS: gaze (7 head-off-travel intervals, 12.9 s toward camera, 12 blinks), foot slip 0.103 cm/frame, frame-diff spikes only at the cuts (150/252/492), pastel (cat L p5..p95 0.425/0.445/0.493/0.567/0.690/0.776/0.792 vs Albion 0.434/0.448/0.486/0.544/0.659/0.754/0.819; C median 0.083 vs 0.072; foreign hue 0), clean (environment high-frequency energy 0.82x ep003, sky shimmer 0.004), parallax (median translation near/far 31x, depth range p95/p5 median ~35), style (CLIP vs the owner's Albion image 0.5045 vs 0.4397 for ep003), script (OCR of the MP4: no codigo/dibujado/pelo por pelo).
- FAIL (honest): (1) facets: 415 regions per 100k px of the cat vs the 412 limit (1.25x Albion's 329.7): 1.26x, 1% over; tufts 41 <= 70 pass. (2) silhouette vs the owner's drawing: IoU 0.60 vs the 0.72 gate (ep003 had 0.78): the Albion-style round head with a few big tufts is narrower/rounder than the drawing (aspect 0.93 vs 1.09); the chunky head is intentional for the Albion look, so it moved away from the old drawing target.
- Fixed during the work: the cat mask used `tid >= ncity` but clip_near appends clipped ground triangles, so the "cat" included the ground (halo, strokes on the road): now the mask is by cat materials. Lit windows were emissive 0.9 and blew a whole facade out to white in shot 2: now 0.38 + a soft highlight knee on the environment (`paintlayer.env_knee`).
- Visual limits: the side view (shot 2) still shows long flat flank tufts (a bit spiky); the cat is more cartoon (big eyes) than Albion's; background is soft lilac blocks, not Albion's detailed grass. Gait is the analytic trot cycle (no Albion footage was available); the code-built mesh still drives the render as a hidden guide.
- Tools: 8 new (pykuwahara, fast-simplification, pyfqmr, manifold3d, skia-pathops, PyMaxflow, colorgram.py, transformers+SmolVLM2) installed, smoke-tested ("R3" lines in `tools/smoke_test.py`) and used in the render path (`docs/pipeline_map.md`). `video_watch.py` got `thumbs` (official thumbnails + oEmbed; works under YouTube's bot check), `describe` and `watch` (local SmolVLM2: ~14-20 s per 4-frame window; read the on-screen text of our own MP4 correctly, coarse on fine visual detail and it hallucinated on Albion thumbnails, so contact sheets are still read by eye). YouTube downloads remain blocked by the bot check and were NOT bypassed; the owner can give cookies or allow another source.

## ep005 verification (final.mp4, round 4: Albion-look cat v4) - read this first
- ffprobe: h264 yuv420p, 1080x1920, 30 fps, 672 frames, 22.4 s, no audio, 8.4 MB. Render: 672 frames at q=1.0 on 4 workers, 1516 s. Same choreography/cuts (150/252/492) and script as ep004 (no "by code" wording; OCR gate clean).
- Tools (round 4, step 1): piq, DISTS-pytorch, torchmetrics, imagehash, POT, pystiche, libigl, pymeshlab, pymeshfix, pyfastnoiselite, mitsuba, meshio + fogleman/sdf (cloned) installed and smoke-tested ("R4 ..." tests); `tools/imgcmp.py` = image-comparison scoreboard (LPIPS, DISTS, CLIP, MS-SSIM of edges, GMSD, Gram/VGG, OKLab EMD colour + value EMD, phash). DreamSim not available: its checkpoint is a github.com release asset and the proxy returns 403 (not evaded).
- Reference re-measured WITH darks (`engine/albion_stats_v2.json`, cat only; ep004 had excluded them): L p5/p50/p95 = 0.29/0.51/0.80.
- Cat v4: SDF anatomy -> marching cubes -> pymeshfix -> quadric decimation -> LBS on 34 bones -> crease-split normals -> painted vertex colours (calico via warped noise) + mitsuba-baked AO + 60 draped fur plates + almond eyes. Shading `albion2` (smooth ramp, no cel bands, no spec), paint layer on the environment only.
- `python gates.py` -> `episodios/ep005-gato-albion-pintado/gates.json`. PASS: gaze (7 intervals, 12.9 s toward camera, 12 blinks), foot slip 0.103 cm/frame, frame-diff spikes only at cuts, pastel/value band incl. darks (cat L p5..p95 0.31/0.33/0.41/0.52/0.65/0.74/0.78 vs Albion 0.29/0.32/0.42/0.51/0.62/0.73/0.80), facets (420 regions/100k px vs limit 452.6; 60 plates <= 70; hf_std 0.0257 vs 0.0334), env burn <= 0.2 % (limit 5 %), clean, parallax, script OCR, imgcmp vs ep004 (wins 8/9, see below).
- FAIL (honest): silhouette vs the owner's drawing, IoU 0.624 vs the 0.72 gate (ep004: 0.599; hand-traced outline of an older pose; aspect ours 0.72 vs 1.09).
- Scoreboard (ep004 -> ep005, both vs the Albion image, 7 frames): DISTS 0.391 -> 0.362, Gram 1.061 -> 0.895, colour EMD 0.173 -> 0.128, value EMD 0.090 -> 0.049, CLIP 0.490 -> 0.506, MS-SSIM edges 0.053 -> 0.083. LPIPS (0.745 -> 0.743), phash (128 -> 127) and GMSD (0.282 -> 0.284, slightly worse) are within noise: structure/texture similarity to Albion did NOT improve materially; the gain is in value and colour distribution. `docs/showcase/ep005_scoreboard.json`.
- Visual limits (own reading next to the reference, `docs/showcase/ep005_vs_albion.png`): clearly better value range and colour than ep004, but NOT Albion-grade: frontal chest reads beige/mauve with small noisy plates instead of big clean cream-pink planes; head is bulbous with puffy cheek masses; ears thin; legs are columns without readable toes; hf_std a bit under the reference; environment still hazy lilac with soft value structure. Showcase: `docs/showcase/ep005_*`.

## Rebuild ep005
```bash
bash tools/bootstrap.sh all && source tools/env.sh && bash tools/build_third_party.sh
cd episodios/ep005-gato-albion-pintado && python build.py render 1.0 --workers 4 && python build.py assemble 1.0 && python gates.py
# needs refs/albion/albion_cat.jpg (git-ignored copy of the owner's Albion image)
```

## Rebuild ep004
```bash
bash tools/bootstrap.sh art video && source tools/env.sh
cd episodios/ep004-gato-albion-limpio && python build.py render 1.0 --workers 4 && python build.py assemble 1.0 && python gates.py ../../cache/ep004/frames/q1.0 final.mp4 && python proof.py 340
# needs refs/albion/albion_cat.jpg (git-ignored copy of the owner's Albion image) for `python -m engine.palette_albion` and the style gate
```

## Rebuild ep003
```bash
bash tools/bootstrap.sh all && source tools/env.sh && make -C tools
cd episodios/ep003-gato-albion && python build.py render 1.0 --workers 4 && python build.py assemble 1.0 && python gates.py ../../cache/ep003/frames/q1.0 1.0
```

## Round 5 — ep006 (2D cat, Albion way, poster colours) — verified
- Engine: `engine/cat2d/` (skia vector art, no 3D mesh): `clumps.py` leaf-shaped folded-shard clumps (all polygons valid, 0/2916 stress variants invalid), `side.py` profile cat built from a `rig.Pose`, `bust.py` front bust (owner's sketch), `scene.py` poster city with parallax, `rig.py` deterministic gait / tail wave / bounded clump sway (<= 0.10 of length).
- Render engine decided by `tools/bench_render.py` (`docs/showcase/ep006_bench.json`): skia. Blender GP fills fail headless in 5.3.1, Cycles works but was not needed; Blender is NOT in the render path.
- Video: `episodios/ep006-gato-albion-2d/final.mp4` (1080x1920, 30 fps, 672 frames, silent, h264). Render of all frames: ~60 s on 4 cores.
- Gates (`episodios/ep006-gato-albion-2d/gates.json`): clumps 21 <= 48, 0 invalid, fixed z-order per shot, max clump deformation 8.1 px/frame (limit 14); palette 100 % of cat pixels within dE 0.08 of the poster family, 0 foreign hue; face eye-to-nose 0.269 (Albion 0.227), nose 0.071 of head length, head solidity 1.0; foot slip <= 0.39 px/frame; plane statistics vs Albion (felzenszwalb): 27 vs 27 big planes, median area 1.82 % vs 1.92 %, vertices 8 vs 10, step L 0.094 vs 0.098; ffprobe OK; flicker max 6.4 outside cuts.
- imgcmp scoreboard (luminance only, cat in context vs Albion image, `docs/showcase/ep006_imgcmp.json`): ep006 beats ep005 on 6/9 (LPIPS, DISTS, GMSD, Gram, phash, MS-SSIM edges); loses emd_color, emd_L, CLIP. Plan target was >= 7/9: NOT met. Silhouette IoU against the Albion pose was not measured (poses differ; no reference-pose render).
- Known limits: profile body is slimmer/less chunky than Albion's; clumps have 3-4 teeth (Albion 5-7); the poster palette itself is pastel (L 0.53-0.66) so deeper darks come only from the poster's palm-silhouette value (`D.DARKEST`); DreamSim blocked (n/a); big turns are avoided (cuts between profile and front views).

## Round 6 — ep007 (fat body + blunt-lobed coat + secondary motion) — verified, with failures reported
- Why: ep006 was rejected ("fur over bones", static fur, shark-teeth look in ep004/ep006). Intent in `docs/brief.md` §13.
- Engine: `engine/cat2d/body.py` (naked fat body: every lobe is inflated into a painted dome, hard-edged facets in the lobe's own frame, bounce + rim), `cat_side.py` / `cat_front.py` (profile and front bust built from lobes; `coat=False` = "body only" test), `coat.py` (59 profile + 28 bust clumps of 3-4 blunt lobes, shingle order, fixed z), `secondary.py` (damped spring per clump + softer tip spring, fat jiggle, breeze; precomputed per shot at 120 Hz so parallel workers render independent frames), `rig2.py` (chubby proportions). Episode: `episodios/ep007-gato-albion-volumen/{build.py,gates.py,gates.json,final.mp4}` (same script/cuts as ep004-006; bust shots have two head-shake events each).
- Research: tracker chosen by `tools/bench_flow.py` -> Farneback wins (`docs/showcase/ep007_flow_bench.json`; RAFT-small/large, DIS, CoTracker3 discarded, see manifest `discarded_round6`). Sources in `docs/albion_sources.md`. **No Albion gameplay footage could be analysed** (YouTube bot check never evaded; need the owner's `cookies.txt` or a clip), so `engine/albion_motion.json` holds standard secondary-animation values, not fitted ones. Only one extra Albion image was useful (altchar Shadowcat).
- Gates passed (`gates.json`): body_side (torso depth/length 0.632 vs ep004 0.612; leg/depth 0.98 vs 0.81; head width/torso depth 0.94; core solidity 0.943; L* range per lobe >= 0.27), body_front, clump_shapes (59 side clumps within 44-64, tip angle median 147 deg, min 94 deg, notches median 3), clumps over the timeline (0 invalid, fixed z-order, max deformation 12.1 px/frame <= 14), palette (min 96.9 % within dE 0.08), face, foot slip 0.32 px/frame, secondary_track (caps respected, crest tip lags the body by 16.7 ms, 21 px peak-to-peak relative swing, belly jiggle 10 px), secondary_from_pixels (Farneback re-measures the on/off difference: vertical corr 0.98), structure (3/4 plane stats within x0.5-x2), ffprobe, flicker (max 7.8 outside cuts, limit 9).
- Gates FAILED / not met (reported, not hidden): `coat_coverage` silhouette bulge 1.42 (area) / 1.35 (height) vs the planned 1.15-1.30 band: the coat is thicker than planned; `structure` step_L 0.23 vs Albion 0.098 (planes differ in lightness more than Albion's); horizontal flow correlation in `secondary_from_pixels` is -0.83 (only the vertical component is confirmed); imgcmp vs ep006 (luminance, cat in context, `docs/showcase/ep007_imgcmp.json`): ep007 wins only 2/9 (GMSD, phash), target 7/9 NOT met: ep007 is lighter than the Albion reference (L p50 0.57 vs 0.47, p95 0.82 vs 0.68, p5 0.45 vs 0.31).
- Known limits: no real Albion motion data; the cat's fur is pink poster palette (not Albion's grey/orange); the profile cat is small in the 9:16 frame so the tail and whiskers fit; legs are mostly hidden under fur; the coat is leaf-like rather than Albion's faceted planes.
- Rebuild: `bash tools/bootstrap.sh art video && source tools/env.sh && cd episodios/ep007-gato-albion-volumen && python build.py render --workers 4 && python build.py assemble && for g in body coat geometry motion motion_video structure video; do python gates.py $g; done` (render of all 672 frames ≈ 3 min on 4 cores).
