# Pipeline map, ROUND 4 (ep005 "gato Albion pintado"): tool -> pass -> proof

Owner's order: **tools first, then video** (`docs/brief.md` section 11). Status column is updated as each pass lands; a tool that is not in the render path or the scoreboard at delivery is listed as "installed, unused" in the final report.

| # | Tool | Job | Status / proof |
|---|---|---|---|
| 1 | **piq**, **DISTS-pytorch**, **torchmetrics** | `tools/imgcmp.py`: MS-SSIM on edge maps, GMSD, DISTS vs the Albion image in the reference pose | smoke R4 piq..., `cache/imgcmp/` sheets; ep004 baseline scores in `docs/showcase/ep005_scoreboard.json` |
| 2 | **POT** | earth-mover distance of OKLab colour cloud and value histogram (palette + value-range match) | smoke R4 POT |
| 3 | **pystiche** | Gram-matrix style/texture distance (VGG16) | smoke R4 pystiche (shim for torchvision `model_urls`) |
| 4 | **imagehash**, **image-similarity-measures** | phash and FSIM cross-checks | smoke R4 |
| 5 | **fogleman/sdf** (+ own numpy SDF) | `engine/mesh/sdfcat.py`: smooth-union anatomy (rib cage, scapulae, barrel, haunches, belly, neck, thick legs, big paws with 4 toes, tail; wedge head) -> skimage marching cubes | `cache/cat2/preview_body*.png`, `docs/showcase/ep005_rest_views.png` |
| 6 | **libigl** | per-vertex normals of the posed skin every frame (plate lift direction); marching-cubes API checked in smoke | smoke R4 libigl... |
| 7 | **pymeshlab** (+ **pymeshfix**) | `cat2.build_rest`: repair -> quadric edge-collapse to 1100 body / 420 head faces (big planes) | `cache/cat2/rest_v7.npz`, shown in every frame |
| 8 | **pyfastnoiselite** | domain-warped OpenSimplex2 field bends the calico patch borders (`cat2._warp`) | `docs/showcase/ep005_*` |
| 9 | **mitsuba 3** | `cat2.bake_ao`: 48 cosine rays per vertex (CPU/Embree) -> baked ambient occlusion in the vertex colours | `cat2.build_rest` |
| - | open_clip, lpips | CLIP / LPIPS in imgcmp | smoke |
| - | DreamSim | **blocked**: checkpoint host (github.com release) returns 403; not evaded | n/a |

---

# Pipeline map, ROUND 3 (ep004 "gato Albion limpio"): tool -> pass -> proof

Look: clean, pastel, hand-painted, Albion-like (see `docs/brief.md` section 10). The code-built mesh is only an **invisible depth/normal/id guide**; the visible picture is paint.
Run by `episodios/ep004-gato-albion-limpio/build.py` (frames), `gates.py` (checks) and `proof.py` (the stage sheet `docs/showcase/ep004_proof_stages.png`).
A tool counts only if it sits in the render path (or a gate) and its output is visible/measurable. 8 new tools (items 1-8) + reused ones.

| # | Tool | Pass in the ep004 render | Proof |
|---|---|---|---|
| 1 | **pykuwahara** | `engine/paintlayer.flatten`: generalised Kuwahara on separately Voronoi-filled copies of environment (r 5q) and cat (r 2q) -> flat painted planes, no colour bleeding across the silhouette | `ep004_proof_stages.png` tile 2 |
| 2 | **fast-simplification** | `engine/mesh/chunky.py`: quadric decimation of the head (union ~5300 faces -> 298) | `docs/chunky_ab.json`, `ep004_proof_head.png` |
| 3 | **pyfqmr** | same, second decimator: two-way Chamfer A/B, winner stored (fast-simplification: 0.2487 cm vs 0.249 cm) | `docs/chunky_ab.json` |
| 4 | **manifold3d** | watertight boolean union of skull/cheek/muzzle/chin/brow blobs before decimation | `ep004_proof_head.png` |
| 5 | **skia-pathops** | `paintlayer.rim`: union of the visible facet polygons -> ONE silhouette path -> soft inner pastel edge + painted ground contact shadow | tile 5 |
| 6 | **PyMaxflow** | `paintlayer.shade_shapes`: graph-cut lit/shade labelling (Potts) -> a few big clean shadow shapes | tiles 4 and 4b |
| 7 | **colorgram.py** (+ sklearn KMeans, OKLab) | `engine/palette_albion.py`: measures the owner's Albion image -> `engine/albion_stats.json` (L/C percentiles, clusters, regions/100k px) -> pastel band, lightness grade (`paintlayer.grade_cat`) and gate thresholds | `gates.json: pastel, facets`, tile 6 |
| 8 | **transformers + SmolVLM2-500M-Video** | `tools/video_watch.py describe/watch`: the analyst SEES a video window locally (reads on-screen text/camera/motion); run on ep003 and on the final MP4 | `docs/progress.md` (outputs) |
| - | libmypaint (reused, now anchored) | `paintlayer.anchored_strokes`: seeds live on triangle + barycentric, re-projected every frame, hidden-surface test with the depth buffer, direction = projected facet edge; clipped to their own layer | tile 3 |
| - | scikit-image felzenszwalb, OpenCV Canny | `palette_albion.structure_metrics`: facet density / edge density / high-frequency energy at normalised size (Albion vs ours) | `gates.json: facets` |
| - | coloraide / own OKLab | pastelising the poster ramp into the measured band (`pastelize`, `pastel_ramp_check`) | `gates.json: pastel` |
| - | opensimplex | static paper grain (`paintlayer.grain`), no per-frame noise | any frame |
| - | trimesh (Taubin smoothing) | smooths the unioned head before decimation | `ep004_proof_head.png` |
| - | numba rasteriser (own) | depth/normal/id guide: turns, perspective, occlusion, shadow maps | any frame |
| - | open_clip, OpenCV, rapidocr | gates: style similarity to Albion, frame diffs, OCR of the final MP4 (script gate) | `gates.json` |

**Removed from the path in round 3** (they made ep003 look like glass): bloom, depth-of-field, specular, G'MIC anisotropic smoothing, xphoto oil painting, per-frame noise, asphalt noise.
Honest note: the dense triangle-soup cat of ep003 is gone (tufts <= 70, head 298 faces), but the render still goes through a hidden mesh: without it there are no true turns/parallax on a CPU-only box.

---

# Pipeline map (ep003, round 2: kept as history)

Rule: a tool only counts as "used" if it sits in the render path (or in a numeric gate) and its output is visible/measurable. Everything below is run by
`episodios/ep003-gato-albion/build.py` (frames) and `.../gates.py` (checks). Proof stills live in `docs/showcase/` (own renders only).

| Stage | Tool | What it does in the pipeline | Proof |
|---|---|---|---|
| Geometry | numpy + own code (`engine/mesh/geom.py`, `cat.py`, `city.py`) | lofted/faceted meshes: cat body, shard tufts (per-tuft OKLab colour path), city blocks with recessed windows, cars, palms | `showcase/ep003_*` |
| Rasteriser | numba (`engine/mesh/raster.py`) | perspective visibility buffer, shadow maps (cat cascades + world-sun city map), SSAO. No GL/GPU in the container, so this is our own kernel | frame timing in `progress.md` |
| Shading | numba (`engine/mesh/paint.py`) | deferred painterly shading: 3-band ramp, warm key / periwinkle fill, pink rim, poster-ramp fog, eye shader | any frame |
| Colour | `engine/palette_gta6.py` (+ `engine/strands.py` OKLab) | poster gradient measured from pixels; ramps interpolated in OKLab | `gates.json: palette` |
| Post | OpenCV | resize/box downsample, layered depth-of-field, bloom, optical-flow-free grade | any frame |
| Painterly 1 | **G'MIC** (`gmic.run("smooth ...")`) | edge-preserving anisotropic smoothing of the environment (half res), cat masked out so facets stay crisp | `showcase/ep003_painterly_crop.png` |
| Painterly 2 | **OpenCV xphoto** `oilPainting` | blotchy oil look on the far background only (depth > 2x focus) | same crop |
| Painterly 3 | **libmypaint** via `tools/mypaint_shim.c` + `engine/brush.py` (ctypes) | ~9k real MyPaint strokes per frame (brush `deevad/basic_digital_brush`), direction = structure-tensor flow, colour = local render colour, ink only on smooth areas | same crop; smoke test `libmypaint shim` |
| Type | skia-python (`engine/subs.py`) | kinetic subtitles, cut whip | any frame |
| Video | ffmpeg | x264 crf 26 capped 14 Mb/s | `ffprobe` in `progress.md` |
| Gate: style | open_clip (CLIP ViT-B/32) | cosine similarity of frames vs Albion reference and vs the v1 baseline | `gates.json: style_clip` |
| Gate: silhouette | `engine/compare.py` (OpenCV) | IoU / chamfer / width profile vs the owner's drawing (hand-traced outline) | `gates.json: silhouette` |
| Gate: depth | own reprojection with the true depth buffer | translation parallax near vs far, depth range | `gates.json: parallax` |
| Gate: motion | timeline analysis | foot slip, gaze (head off travel direction, eye contact, blinks), cut-only frame spikes | `gates.json` |

## Installed and tested, but NOT in the ep003 render path (honest list)
- diffvg, primitive (Go), vtracer: silhouette/mass studies of the owner's drawing (analysis only; never traced into the output). Not needed for this frame set.
- kornia, pyvips, coloraide, trimesh, triangle, shapely, pyclipper, scipy, taichi, pymunk: installed and smoke-tested; the mesh engine does not need them (own numba kernels beat them here).
- dreamsim, lpips, pyiqa, rembg, mediapipe, segment_anything: available for gates; only CLIP is used (the others add no information for a stylised render). rembg/u2net and GrabCut were tried on the owner's drawing and failed (white whiskers on a gradient), hence the hand-traced outline.
- Blender/bpy: not used (the code render passed the gates; no varnish pass needed).
- Forbidden and unused: any AI image generator.

## Reproduce
```bash
bash tools/bootstrap.sh all && source tools/env.sh && python tools/smoke_test.py
cd episodios/ep003-gato-albion
python build.py still 262 1.0            # one painted frame
python build.py render 1.0 --workers 4   # ~30 min on 4 cores, resumable
python build.py assemble 1.0             # final.mp4
python gates.py                          # numeric gates -> gates.json
```
