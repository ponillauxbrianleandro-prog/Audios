# Channel: realistic "2D that looks 3D" videos, 100 % drawn by code

Canonical working branch: `ccr-4599e90d-nweddx` (everything reusable lives here). Read `docs/brief.md` first: it holds the owner's standing intent (translated by intent, in English). Messages to the owner are in **Spanish (Rioplatense)**; everything internal is in English.

## Owner's rules (non-negotiable)
1. **Plan mode always**: every new task starts in plan mode (explore → plan → approval → execute).
2. **Always deliver the final result**: finished MP4 in the repo + sent with `SendUserFile`, with an honest list of what was/was not achieved. The owner never edits anything.
3. **Everything by code**: no AI image generators (they look generic/"AI"), no downloaded 3D models. 2D with 3D look (volume, light, material, brush). Blender/`bpy` only as a final lighting varnish, and only after the code render passes the gates; never to hide faults.
4. **No basic shapes / clip-art / simplification**: every object has volume (normals), texture, grime, light. Characters are built from scratch (construction → anatomy → surface) with real anatomy (muscle groups, skin, fat), real hair/fur, never-flat faces; buildings (unless very far) with real depth.
5. **Silhouette first**: block in, compare against the reference silhouette at every stage, discard additions that do not get closer (`docs/workflow.md`, `engine/compare.py`).
6. **Palette**: 1–3 dominant colours per scene; objects keep their own colour; colour theory is welcome for gradients/composition. GTA VI = the poster gradient **measured from pixels** (`engine/palette_gta6.py`: hot pink → orchid → violet → periwinkle, orange accent; no cyan, no yellow sun).
7. **Voice**: the owner's own recording (`voice_ai/ref_nueva/voz_referencia.mp3`) may be cloned (round-4 pipeline in `voice_ai/`). Any *other* human reference (e.g. the ep001 speaker in `audio/analysis`) is only measured, never cloned or reused.
8. **Original music and textures**; references are only analysed. Third-party reference images/videos stay in git-ignored local caches (`refs/`, `cache/`); git holds URLs and original work only.
9. **GTA facts**: little known, not viral, ≥ 2 sources or video evidence, URLs saved, checked for patches (not via Wikipedia). Bugs: what happened / how to reproduce / how to avoid. Tricks that *benefit* the player: never explain how to remove them. Details in `docs/brief.md` §5.
10. Shorts: 9:16, 1080×1920, 30 fps, very dynamic cuts. Silent pieces get music from the owner.
11. Never bypass network blocks: ask the owner to allow hosts instead.

## Round 6 (CURRENT, `docs/brief.md` §13): ep006 REJECTED ("fur over bones"), ep007 = fat body + coat with blunt tufts + secondary motion
"Round 6. ep006 is rejected: the cat reads as fur over bones. Albion's cat has real volume under the fur (strip the fur and it should look like a chubby kitten, not a skeleton). More fur, correctly layered, fluffy-tipped clumps flowing in different directions - never spears/shark teeth. The fur must move like Albion's animations (secondary motion), not stay static. Download tools to find Albion gameplay videos and more images of the same cat and analyse them. The first design (ep004) had the volume; its flaw was shark-tooth fur."
Cat = 2D by code (`engine/cat2d/`): `body.py` naked fat body (painted inflated-height volume, must pass a "body only" test), `coat.py` 44-64 blunt-lobed clumps over it (tip angle median >= 70 deg, coverage >= 90 %), `secondary.py` damped-spring fur + fat jiggle fitted on Albion footage when obtainable. Research tools bench (RAFT / Farneback / CoTracker3 / video_watch motion) chosen by measured forward-backward error; YouTube bot check is never evaded (ask the owner for `cookies.txt`). Episode `episodios/ep007-gato-albion-volumen/`.

## Round 5 (history, `docs/brief.md` §12): ep005 REJECTED, ep006 = 2D cat built the Albion way
"Round 5. ep005 is rejected. Albion makes ONE BIG fur clump first and then adds shadow colours; nose and eyes stay a normal cat's; the fur is simple, clean, moves without glitches or crossing itself. Keep the GTA VI poster colours (gradient), constant. Match Albion's form of making the style, not its colours/textures. Do it in 2D, not 3D modelling. Install new tools (Blender/render/GitHub), choose by measured results, discard what produced the junk. Looks 3D, unique style, never ugly."
Cat = 2D vector art by code (`engine/cat2d/`, skia), <= 48 big fur clumps (folded shards of 2-3 flat planes), fixed z-order (cannot cross), poster ramp colours, pale-pink chest/ears/whiskers, normal cat face. Render engine chosen by `tools/bench_render.py` (skia; Blender installed, GP fills fail headless in 5.3.1, Cycles optional). Gates: palette vs poster, clump crossing/size, face proportions, structure vs Albion on luminance.

## Round 4 (history, `docs/brief.md` §11): ep004 REJECTED, ep005 = the real Albion look
"Round 4. ep004 is rejected. Install the tools first (incl. an image-comparison tool), then redo the video so it genuinely matches the Albion image: real cat anatomy, big smooth planes with hard creases, wide layered fur plates, strong value range, hand-painted gradients, poster palette. No more betas." Step 1 = tools (`tools/imgcmp.py` scoreboard, `requirements-art4.txt`, smoke tests "R4 ..."), step 2 = video. Judge every change in the reference's own pose/camera with `python tools/imgcmp.py CAND.png --baseline ...` + a side-by-side sheet; measured reference band **includes darks** (L p5 0.14, p50 0.47, p95 0.78).

## Style target and delivery gate (round 3, history: clean pastel Albion, see `docs/brief.md` §10)
Round 3 (current): ep004 = Albion look, CLEAN + PASTEL + painted (not glassy), <= 70 big tufts, no bloom/spec/DoF/noise, mesh only as hidden depth guide, script never says "by code". Measured pastel band from `refs/albion/albion_cat.jpg`.

### Round 2 (history)
Albion-Online-cat look (faceted low-poly volumes, jagged shard tufts, warm key light, hand-painted gradients, real 3D read: turns, perspective, depth). Cat/city = code-built meshes drawn by `engine/mesh/` (own numba rasteriser). Before delivering, put the render next to `refs/albion/` and `refs/gta6/` (git-ignored) and the owner's drawing; if flat, sideways-locked, off-palette or off-style, iterate. See `docs/brief.md` §9.

## Getting started in a new chat
```bash
bash tools/bootstrap.sh all      # or: art | video | search | voice | blender  (the container is ephemeral)
source tools/env.sh && cat docs/progress.md
```
- `docs/brief.md` standing intent · `docs/workflow.md` painter's method + gates · `docs/style-bible.md` look and how-to · `docs/tools.md` + `tools/manifest.yaml` tool catalogue.
- `engine/` art engine (G-buffer light, brushes, facets, strands, materials, forms, architecture, compare) · `tools/` bootstrap, smoke tests, `video_watch.py`, `search.py`, `style_check.py` · `voice_ai/` cloned narrator voice · `episodios/epNNN-*/` investigation, script, build, final.mp4.
- `episodio-002-pinguinos/`: old attempt (history only).

## Environment
CPU only (4 cores, ~15 GB, no GPU). Python 3.13 core `.venv`; `.venv_bpy` (Blender module), voice venvs under `voice_ai/`. Proxy allows PyPI/npm/HuggingFace/PyTorch-CPU/crates/Go proxy, public `git clone` of GitHub repos, YouTube, Reddit, gtaforums. Blocked (do not evade): `gta.fandom.com`, ArtStation.
