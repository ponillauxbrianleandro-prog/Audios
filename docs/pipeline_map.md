# Pipeline map (ep003): tool -> pass -> proof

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
