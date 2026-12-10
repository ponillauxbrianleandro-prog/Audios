# Tool catalogue

Everything is rebuilt by `bash tools/bootstrap.sh <group>` (`core|art|video|search|voice|blender|all`; the container is ephemeral). `source tools/env.sh` activates the environment (it also sets `LD_LIBRARY_PATH` for the libEGL stub that skia needs). `python tools/smoke_test.py` tests every tool; `tools/manifest.yaml` lists source, pinned version, use and test for each. Third-party sources that have no wheel are cloned into git-ignored `third_party/` at a pinned commit by `tools/build_third_party.sh`.

Policy: **no AI image generators** (they look generic), no downloaded 3D models, Blender only as a final lighting varnish; references are analysed, never reused or committed (git holds URLs and original work only).

## Art by code

| Area | Tools | Use |
|---|---|---|
| Canvas | `skia-python` | paths, text (kinetic subtitles), compositing. Native format is BGRA. |
| Pixel passes | `numpy`, `numba`, `scipy` | sculpt z-buffer, strand rasteriser, lighting kernels, Delaunay |
| Brushes | `libmypaint` + `mypaint-brushes` (built from GitHub), `pycairo` | brush dynamics, gradient meshes |
| Facets | `triangle`, `mapbox_earcut`, `pyclipper`, `shapely`, `trimesh` | polygonal (low-poly) look, booleans, volume proxies built in code |
| Filters / colour | `gmic`, `opencv-contrib`, `kornia`, `pyvips`, `coloraide`, `colour-science`, `opensimplex` | painterly filters, OKLab gradients (fur and aurora eyes) |
| Shape fitting | `diffvg` (+`pydiffvg`, `cssutils`), `fogleman/primitive` (Go), `vtracer` | fit parametric shapes to a silhouette, mass block-in of references (analysis only) |
| Extras | `moderngl`, `wgpu`, `taichi`, `pymunk` | experimental shaders on Lavapipe, spring chains for secondary motion |
| Final varnish | `bpy` (Blender 5.3 module, Cycles CPU; EEVEE needs libEGL, which is not available) | `tools/bpy_relight_test.py` |

**Engine (`engine/`)**: `forms/sculpt.py` (2.5D oriented-ellipsoid z-buffer: add / carve / bump strokes, normals, AO, cast shadow), `forms/{human,body,hair,animal}.py`, `strands.py` (clumps/strands, Kajiya-Kay, OKLab ramps), `fur.py` (coat recipes, gradient by clump), `materials.py` (skin/fur/eye shading, aurora irises, tone-map), `facets.py` (polygonal variant), `compare.py` (silhouette gates, ledger, flatness, overlay sheets), `vicecity.py` (dusk skyline with relief facades, palms, road). Legacy channel modules (`light.py`, `stylize.py`, `paintenv.py`, `backdrops.py`) are still used by ep001.

### Round 3 additions (ep004, Albion-clean)
`pykuwahara`, `fast-simplification`, `pyfqmr`, `manifold3d`, `skia-pathops`, `PyMaxflow`, `colorgram.py`, `transformers` (+ HF SmolVLM2-500M-Video): `requirements-art3.txt`, installed by `bash tools/bootstrap.sh art`, tested by `python tools/smoke_test.py` ("R3 ..." lines). Each has a job and proof in `docs/pipeline_map.md` (round-3 table). New engine modules: `engine/paintlayer.py` (flatten / anchored strokes / graph-cut shade / skia rim / lightness grade / grain), `engine/palette_albion.py` (measures the owner's Albion image, pastel band), `engine/mesh/chunky.py` (union + decimation A/B head), `tools/compare_sheet.py` (own render next to the Albion reference).

### What is actually in the render path
See `docs/pipeline_map.md` (tool -> pass -> proof, plus the honest list of installed-but-unused tools). In ep003: numba (own mesh rasteriser/shader), OpenCV (DoF/bloom/xphoto oil), G'MIC (anisotropic smoothing), libmypaint through `tools/mypaint_shim.c` + `engine/brush.py` (real brush strokes), skia (type), open_clip (style gate).

## Seeing images and video

| Tool | Use |
|---|---|
| `engine/compare.py` | silhouette IoU/Dice/Chamfer/HD95, curvature, width profile, `StageLedger`, flatness, side-by-side and overlay sheets (read them as images) |
| `lpips`, `dreamsim`, `pyiqa`, `open_clip_torch` | perceptual / style / CLIP similarity and frame tagging |
| `rembg`, `segment-anything`, `mediapipe` | silhouette and landmark extraction from references |
| `tools/video_watch.py` | `search`, `info`, `transcript`, `fetch`, `scan` (cheap low-fps overview with motion/cut peaks and a contact sheet), `look` (dense frames of one window), `ocr`, `motion` (optical flow). Enter a long video cheaply, study a window, leave. **Round 3:** `thumbs <youtube id|url>` (oEmbed + 4 official thumbnails, works under the bot check), `describe <file> --t a-b` (local SmolVLM2-500M-Video describes a window, ~20 s per 4-frame window on CPU, reads on-screen text), `watch <file>` (windows -> OCR + description -> `watch.json`). The VLM is small: text/camera/motion are reliable, fine visual details sometimes hallucinate, so treat it as a first pass and open the contact sheets. |
| `yt-dlp`, `youtube-transcript-api`, `scenedetect`, `rapidocr` (+`onnxruntime`; the old `rapidocr-onnxruntime` pin has no Python 3.13 wheel), `faster-whisper`, `silero-vad`, `av` | download low-res, captions, cuts, on-screen text, ASR |

Measured: a 92 min 320x240 film (525 MB local) was scanned at 0.1 fps in 42 s (551 frames); a 12 s window at 2 fps took 0.46 s.

**Known block: YouTube downloads.** From this cloud IP YouTube answers "confirm you're not a bot": `yt-dlp` can search and read metadata/captions, but cannot download video. We do not bypass this. To watch gameplay from YouTube the owner must provide cookies (`yt-dlp --cookies cookies.txt`) or another allowed source/host. Short and long video tooling was verified on archive.org files instead.

## Searching

`tools/search.py <channel> "query"` with channels `web` (ddgs), `reddit` (JSON is blocked, falls back to web), `forum` (gtaforums), `youtube` (yt-dlp search listing), `images` (Openverse, rate-limited, backs off), `archive` (archive.org), `fetch` (readable page text via trafilatura). Every hit keeps its URL in `cache/search/<slug>/sources.json`. Search quality of the scripted channels is mediocre; the native web search is preferred for facts.

Blocked by the proxy (never evade, ask the owner to allow hosts): `gta.fandom.com`, ArtStation, reddit.com JSON, Wikimedia APIs rate-limit (429).

## Voice (owner's own recording only)

`voice_ai/` (recovered from branch `ccr-c679ebb5-prvaud`, round 4): Chatterbox multilingual cloning of `voice_ai/ref_nueva/voz_referencia.mp3` plus PSOLA montage (`ronda4/montar.py`, `voz_fx.py`, `ritmo_voz.py`). `bash tools/bootstrap.sh voice` rebuilds the venvs; `bash voice_ai/verify_voice.sh` regenerates lines and compares to the saved sample (ECAPA similarity 0.78/0.78/0.83, WER 0.00/0.39/0.00, final F0 fall OK). Any other human voice is only measured, never cloned.

Measuring and shaping audio: `praat-parselmouth`, `pyworld`, `torchcrepe`, `librosa`, `pyloudnorm`, `pedalboard`, `noisereduce`, ffmpeg (`rubberband`, `loudnorm`). Music is original (`audio/music/compose.py`), SFX synthesised (`audio/sfx/synth.py`).

## Environment notes

CPU only (4 cores, ~15 GB). Python 3.13 `.venv`; `.venv_bpy` (Blender module), voice venvs under `voice_ai/`. PyTorch CPU wheels from `download.pytorch.org/whl/cpu`. `setuptools<81` (pyworld uses `pkg_resources`).

diffvg builds on Python 3.13 only after replacing its bundled pybind11 with v2.13.6 (done in `tools/build_third_party.sh`); verified by fitting a circle to a silhouette (centre error < 1 px).
