# Brief — standing intent of the channel owner (translated by intent, not literally)

Source: the owner's long Spanish message of 2026-12-10 plus earlier rules. Read this first in every new chat. User-facing messages are in Spanish (Rioplatense); everything internal is in English.

## 0. Working agreement
- **Plan mode is always on**: every new task starts in plan mode (explore → plan → approval → execute).
- The owner does not read code or the repo. Final deliverables are handed over in chat with `SendUserFile`, with an honest list of what was and was not achieved. Never hide a failing tool or a failed gate.
- Work on the branch `ccr-4599e90d-nweddx` (canonical branch for future chats). Commit at milestones; the container is ephemeral. `bash tools/bootstrap.sh` reinstalls everything.

## 1. Mission and target look
- A YouTube channel (GTA-focused shorts, later more) made entirely **by code**: 2D images that read as **3D, realistic and painterly**. People love 3D, but they love 2D-that-looks-3D even more, and it is far cheaper to produce than real 3D/Blender renders (a 40 s clip took ~7 h that way).
- Style target = **faceted-volume stylised 3D look** (reference: the cat mount from Albion Online: soft low-poly facets, strong volume, tufted fur, warm key light, saturated colour). Plus a painted feel: brush strokes, shadow textures, pictorial finish.
- The owner's own drawings share this style but his colour composition is weaker (he does not use colour theory). Colour theory is allowed and encouraged where it helps: gradients, harmony, cinematic composition. Gradients that look like one colour but are optical effects must be built properly (do not eyeball colours).
- Older-game looks (e.g. GTA IV's Niko Bellic) may use an extra **polygonal/faceted effect** so the character feels like the original 3D model.

## 2. Non-negotiable art rules
1. **No simplification, no basic shapes, no clip-art.** Nothing is "a flat pink face" or "a rectangle with painted windows".
2. Characters are **built from scratch** (construction → anatomy → surface), never traced or copied from the reference image. Allowed inputs: an existing reference to match, one of the owner's drawings to restyle, or a text description to invent from.
3. **Anatomy must read**: muscle groups, individual muscles, skin, fat, bone landmarks. **Hair/fur must read as hair/fur** (strands, clumps, flow, sheen, motion). **Faces are never flat**: skull planes, brows, eyes with wet highlights, nose, lips, ears.
4. **Buildings** (unless very far away) need absurd depth and design: massing, bays, mullions, materials, grime, AO, parallax. Far skyline may be simpler.
5. Whenever something looks flat, the system is failing: fix the system, not the image. The flatness detector in `engine/compare.py` must pass.
6. Palette: 1–3 dominant colours govern each scene; objects keep their own colour, only lightly tinted by scene light.
7. Shorts: 9:16, 1080×1920, 30 fps, very dynamic cuts, subtitles only where they add value (the cat piece uses dynamic kinetic subtitles). The silent pieces get music/sound from the owner.

## 3. Method (painter's block-in with a silhouette gate) — see `docs/workflow.md`
- **Silhouette is the word that matters most.** Block in the character with simple volumes that already have the correct silhouette, proportions and pose, then add detail in stages. After every added layer, compare against the reference silhouette: if the addition does not bring it closer, discard it.
- Stages: S0 study → S1 massing → S2 construction → S3 anatomy / fur mass → S4 surface (strands, skin, wrinkles, cloth) → S5 light, material, brush, facets → S6 polish (grade, grain; optional Blender touch).
- Constantly *look* at the reference and at our render side by side (contact sheets, overlays, diff maps). Practice on iconic videogame characters to learn to rebuild their 3D look from 2D.
- Rendering is the last mile only: Blender (`bpy`) is allowed solely as a final lighting varnish after the code render already passes the gates. Install a few Blender/render tools, but do not build the pipeline around them.

## 4. Tool policy
- Install anything on GitHub/PyPI that helps: drawing by code, brushes, shading, geometry, image comparison and improvement, listening to voice, web/image/info search, and watching YouTube/gameplay.
- **Never use AI image generators** (e.g. Stable-Diffusion-style apps such as Local Dream): they look "AI" and generic. Code-generated art keeps a personality we control. (Analysis models such as segmentation, CLIP, ASR, pose are fine: they do not generate art.)
- Combine ≥ 7 art tools into one engine (`engine/`), add more whenever useful. Every tool is recorded in `tools/manifest.yaml` and smoke-tested in `tools/smoke_test.py`. Do not bypass network blocks; ask the owner to allow hosts instead.
- Third-party reference images/videos are cached locally (git-ignored); only URLs and original work go in git.

## 5. Research protocol (for future chats; not executed in the first session)
- Goal: GTA facts almost nobody knows. Watch **many players' gameplays** (YouTube, short and long) for rare bugs, glitches, odd events, and things that hurt or help the player. Do not reuse what already appears in viral Shorts or Wikipedia-style listicles: check for duplicates (existing Shorts/videos on the same trick) before using a fact.
- For each fact: what happened, how to reproduce it, how to avoid it if it is a bug. If the trick **benefits** the player, explain how to do it but **never explain how to remove/undo it**.
- Always verify the trick has not been patched, using sources other than Wikipedia (patch notes, recent gameplay, forums, Reddit). Save URLs. Nothing invented.
- Tooling for this lives in `tools/video_watch.py` and `tools/search.py` (watch a short or a long video: enter, analyse, leave).

## 6. The five steps of the first session
1. Download/install all tools (voice recovery from branch `ccr-c679ebb5-prvaud`; art-by-code engine tools from GitHub/PyPI; search/video/voice-listening tools).
2. Make them survive: record every tool in the branch with a one-command bootstrap, then **verify** each system: video tools on a short and a long YouTube video; art engine by rebuilding an iconic game character (Niko Bellic, with the polygonal GTA IV variant) from scratch while constantly looking at the reference; voice regeneration vs. the saved sample. Fix/replace tools that do not work, then save to the branch.
3. Short **silent** animation of a realistic, more-3D version of the owner's fat fluffy cat, in our style, with motion copied from 3D game cats (Albion Online's cat mount or another game), different scenery.
4. Build the video: announce this is the channel's **new style** (more 3D, more realistic) for upcoming videos. No voice; dynamic subtitles; final card "channel link is in the description" (the owner adds the link).
5. Deliver the MP4 (`SendUserFile`).

## 7. Owner's cat (the character for step 3)
- Reference drawing: `assets/ref/author/gato_boceto_gta6.png` (cropped from his screenshot). Fat, fluffy cat with cheeks, glossy dark eyes with pink lids, dark purple-grey nose, a smile, big chest tuft.
- Wanted: fur as **gradients built from individual clumps**, each clump with its own colour ramp, together forming unique gradients in the GTA VI poster palette (measured from pixels, see §9 and `engine/palette_gta6.py`: hot pink → orchid → violet → periwinkle, orange accent; no cyan, no yellow sun), **except** chest, ears and whiskers which stay very light pink almost white. Eyes get the same gradient treatment like an aurora. Realistic, moving fur.
- Style reference: Albion Online cat mount (not committed). Motion reference: videos of 3D game cats (Albion mount first).

## 8. Voice
- Recover only the cloned voice from branch `ccr-c679ebb5-prvaud` (round 4: Chatterbox multilingual cloning the owner's own recording `voice_ai/ref_nueva/voz_referencia.mp3`, then PSOLA montage: thicker narrator voice, human/fast/energetic pacing, no sad fall at sentence ends, no "hiccups"). See `voice_ai/README.md`.
- The step-3/4 cat video has **no voice**.

## 9. Round-2 feedback (owner rejected ep002 v1) — standing rules from now on
- **v1 failed**: background far too flat, street flat, cat walks flat and *always looks to one side*, style does not match the Albion cat. The **Albion look is mandatory**: faceted low-poly volumes, tufts as jagged shards, warm key light, hand-painted gradients, clearly 3D (turns, perspective, depth). Our old strand "plush" fur is not the target.
- **Palette = GTA VI poster gradient, measured numerically** (colours that "look" pink/purple are optical effects; never eyeball). Poster/Albion images live only in git-ignored `refs/`. Measured: top `#E64B93` → `#D4478D` → `#C64995` → `#B279B6` → `#8A72CE` → bottom `#6C6ED6`; palm silhouettes `#390B47`–`#4A1559`; accent orange `#FE9450`, blue-violet `#4C46BE`. Shadows lean violet/blue, never black.
- Fur = many individual tufts, each with its own colour path through that ramp; chest, ears, whiskers very light pink, almost white; eyes = aurora-like gradient from the same ramp. The cat is the owner's cat: fat, fluffy, big cheeks, big dark eyes with pink rims and catchlights, smile line, long whiskers, jagged tufts.
- Scenes need real depth: perspective, parallax from camera moves, building relief, haze, depth of field. Cut-out layers = failure. The cat must turn, look around (camera, points of interest, ahead), blink; never a locked sideways pose.
- **The owner believed the requested tools were not downloaded**: they were, but unused in the render. Every installed tool must have a job in the pipeline and a proof (`docs/pipeline_map.md`). Keep installing useful GitHub/PyPI art-by-code tools; never AI image generators.
- Geometry decision (owner-approved): cat and city are **low-poly meshes built by code and drawn by our own numba rasteriser and painterly shaders** (no Blender, no downloaded models, no GL: this container has no GPU/EGL). Blender stays a last-mile lighting varnish only.
- YouTube downloads are blocked by the bot check (not bypassed). Owner chose to work without YouTube: real-cat footage from archive.org + the Albion still + feline biomechanics. Optional upgrade: owner provides `cookies.txt`.
- **Before delivering anything, compare it side by side with the owner's references and criticise it honestly; iterate until it matches the style, do not ship and apologise.**

## 10. Round-3 feedback (owner rejected ep003 look) — standing rules from now on
Source: owner's Spanish message of 2026-12-10 (round 3), translated by intent.
- **Redo the ep003 Short as ep004 with the Albion Online look: clean, pastel, hand-painted, NOT glassy.** ep003 failed because the cat was a porcupine of hundreds of saturated pink shards, with bloom/specular/rim/blur ("glass"), a smeared background and noisy asphalt, and all pink.
- Keep the **GTA VI poster gradient as the colour source (measured, `engine/palette_gta6.py`) but pastel**. Pastel band is measured from the owner's Albion image (`engine/palette_albion.py`, image kept in git-ignored `refs/albion/albion_cat.jpg`).
- **Few big facets, very few tufts**: simulated fur from a handful (<= 70) of big well-made tufts; colour variation is *painted* on top of the form (big calico-like patches from the poster ramp). Chest, ears, whiskers stay near-white pink. No hair-by-hair.
- Must read as **2D painted by code with real depth** (turns, perspective, parallax, layered haze), never as a badly made 3D render. The code-built mesh is only an invisible depth/normal/id guide for the painter (no GPU here); every visible pixel is painted (flat facet colours, surface-anchored brush strokes, clean shadow shapes, paper grain). No bloom, no specular, no depth-of-field blur, no per-frame noise.
- **Script: never say the piece is "made by code"** (it announces a new style; that line would make viewers doubt it). Removed: "TODO DIBUJADO CON CÓDIGO", "pelo por pelo". Shorter is fine (ep004 ~22 s).
- Tools: install, verify and **use** at least 7 *new* GitHub/PyPI art-by-code tools (each with a job in the render path and a proof; see `docs/pipeline_map.md`). Also tools to *watch* and analyse YouTube videos, not just download them (`tools/video_watch.py thumbs|describe|watch`). YouTube bot check is still active from this IP (LOGIN_REQUIRED, no storyboards, no captions): never bypassed; the owner may provide `cookies.txt`.
- **This is the last attempt: no touch-ups afterwards.** Gate numerically against the Albion reference and judge side by side before delivering; iterate in stills, not in the full render. "Looks 3D" + unique Albion-like painted style.
- Plan mode always on; deliver the MP4 with `SendUserFile` and an honest list of what was / was not achieved.

## 11. Round-4 feedback (owner rejected ep004, 2026-12-10) — standing rules from now on
Source: owner's Spanish message (round 4, with the Albion cat image attached again), translated by intent.
- **Round 4. ep004 is rejected ("horrible", "beta of the beta"). Install the tools first (including an image-comparison tool), then redo the video so it genuinely matches the Albion image: real cat anatomy, big smooth planes with hard creases, wide layered fur plates, strong value range, hand-painted gradients, poster palette. No more betas.** The owner stated this would be the final result; they will not edit anything and are leaving until a decent video exists.
- **Step 1 = download/install/test the tools (an image-comparison tool is explicitly required) BEFORE any video work. Step 2 = make the video.** Tools are GitHub/PyPI projects with a job in the loop (`docs/pipeline_map.md` round-4 table), not decoration.
- **Look hard at the image.** What it shows: a massive anatomical body (big shoulders and chest, waist, thick legs, huge paws with toe notches), wedge head, small muzzle, almond green eye, tall ears with dark-red inner; surface = big planes with *hard crease edges* and soft gradients inside; fur = *wide stacked flat plates* (2-3 values, jagged lower edge), not spikes; calico ginger + charcoal + cream-pink; warm key upper-left, cool grey-mauve shadows; **wide value range with real darks** (animal OKLab L p1/5/25/50/75/95/99 = 0.04/0.14/0.34/0.47/0.58/0.78/0.87, measured today incl. darks); no noise, no specular, no outline.
- **Why ep004 failed (own post-mortem):** I measured the reference excluding dark pixels (too light/narrow band), compared against frontal frames instead of the reference pose/camera, built a round blob head with flat per-face colours and cartoon eyes, white column legs, long spiky flank tufts, 3-band cel shading and a paint layer that smudged forms, and flat lilac environment blocks.
- **Mapping to the poster palette (kept):** ginger -> orange accent / coral; charcoal -> plum-indigo (L ~0.25-0.35); cream -> peach-pink; grey plates -> periwinkle / mauve. Poster gradient stays the colour source.
- **Workflow rule:** every change is judged with `tools/imgcmp.py` (LPIPS, DISTS, CLIP, MS-SSIM on edges, pystiche Gram, POT earth-mover colour/value) in the reference's own pose/camera plus my own side-by-side reading, on q=0.5 stills; the full render happens only after the stills pass.
- Plan mode always on; deliver MP4 + side-by-side sheet + scoreboard with `SendUserFile` and an honest list of achieved / not achieved. Blocked hosts stay blocked (DreamSim's checkpoint is a github.com release asset -> 403; reported, not evaded).

## 12. Round-5 feedback (owner rejected ep005, 2026-12-11) — standing rules from now on
Source: owner's Spanish message (round 5, Albion cat image + GTA VI poster re-attached), translated by intent.
- **Round 5. ep005 is rejected ("scary", "looks 3D in the bad sense").** Albion builds fur as ONE BIG CLUMP (mechón) first and then adds shadow colours/shading; the nose and eyes stay those of a normal cat; the fur is reduced to something simpler and cleaner; it moves, but never glitches or intersects itself. Mine was the opposite: melting fur, hair crossing itself, a head with a huge nose/tumour lump. Keep the **GTA VI poster colours (gradient), constant and consistent**. Match Albion's **FORM of making the style**, not its colours or textures. **Do it in 2D, not 3D modelling** (it is a thousand times easier and gives more style/depth). Install new tools (Blender / render / GitHub), **choose the best by measured results, not by my taste**, discard the ones that produced this result. It must look 3D and still have a unique style ("unique" never means ugly). Do not hand work back to the owner; no more "finished" claims for rough work.
- Own post-mortem: 60 small draped plates over a decimated marching-cubes skin (melted, crossing), SDF head with bulging muzzle, calico ginger/beige instead of the poster ramp, and gates that never measured crossing/lumps/palette.
- Decisions: the cat is DRAWN as 2D vector art by code (skia polygons + gradients, `engine/cat2d/`), layered with fixed z-order so fur cannot cross itself; the 3D skeleton (`engine/mesh/cat.py`) is kinematics only. Fur = <= 48 BIG clumps, each a folded shard of 2-3 flat planes (base / added shadow / light edge) with 5-7 jagged teeth, colours from the poster ramp; chest/ears/whiskers pale pink; face = a normal readable cat face (owner's sketch: big dark eyes with pink lids, dark violet nose, smile, white whiskers).
- **Blender**: installed (`bpy` 5.3.1 + Mesa software GL) and benchmarked on the same drawing (`tools/bench_render.py`, `docs/showcase/ep006_bench.json`): skia 0.05 s/frame, Cycles CPU 2.4 s (IoU 0.979, colour error 0.011), Grease Pencil EEVEE ~4.6 s but its fills do not render through the Python API in 5.3.1 (stroke outlines only; reported). Engine chosen by the numbers: skia; Blender stays an optional varnish/cross-check, never used to hide faults.
- Work order again: tools first (done: bench), then Albion recipe measured from the image (numbers), then the cat in stills (side by side with the Albion image, the poster and the owner's sketch), then rig/environment, then the video. Plan mode always on; deliver MP4 + side-by-side + scoreboard with `SendUserFile` and an honest list.


## 13. Round-6 feedback (owner rejected ep006, 2026-12-11) — standing rules from now on
Source: owner's Spanish message (round 6, Albion cat image re-attached), translated by intent.
- **Round 6. ep006 is rejected: the cat reads as fur over bones.** Albion's cat has real VOLUME under the fur (fat; the face is big even without hair — strip the fur and it should look like a chubby kitten/piglet, not a skeleton). The fur must be MORE, correctly layered over that body, in clumps that flow in different directions but keep FLUFFY tips — never literal spears or shark teeth (nothing is fully pointed). The fur must MOVE like Albion's animations (secondary motion), not stay static, without animating single hairs (that would look flatter).
- **Research first:** install/use tools to find Albion gameplay videos and more images of the same cat in other poses, and analyse them (how the fur/tail/ears animate; body mass; fur layout). If a video host blocks the download (YouTube bot check), do NOT evade: continue with images and ask the owner for a `cookies.txt` or a clip.
- **The first design (ep004: chunky body, big head, mane) was better** (volume, decent coat); its flaw was shark-tooth fur. ep005 and ep006 changed it for something worse. Use ep004's proportions as the mass target; fix the fur shape.
- Own post-mortem of ep006: slim torso/legs and small face, clumps ARE the silhouette (nothing under them), only 21 narrow saw-tooth clumps laid as parallel planks (chest comb = shark teeth), sinusoidal sway with fixed phase (static feel), no soft-body mass, never analysed Albion's animation.
- Decisions: two layers (naked fat BODY that must read as a chubby cat on its own + FUR COAT over it, +15-30 % silhouette, >= 90 % outline coverage, 44-64 clumps with blunt lobes: median tip angle >= 70 deg, none < 45 deg); still 2D (layered parts + painted inflated-height-field volume shading + fixed z-order); secondary motion by damped springs with bounded angle + fat jiggle, parameters fitted on Albion footage when obtainable. New episode `episodios/ep007-gato-albion-volumen/`.
- Plan mode always on; deliver MP4 + side-by-side sheet + scoreboard with `SendUserFile` and an honest list of achieved / not achieved. Do not hand the work back to the owner.
