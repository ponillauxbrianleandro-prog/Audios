# Painter's workflow (silhouette first) and quality gates

Applies to every figure, creature, vehicle or building: recreating a character, restyling one of the owner's drawings, or creating something from a description. We **recreate from scratch** (construction → anatomy → surface). We never trace, never download a model, never use an AI image generator.

## Stages

| Stage | What is done | Gate (`engine/compare.py`) |
|---|---|---|
| S0 study | Reference is read, not copied: silhouette, proportions, value masses, colour script (1–3 dominants). Reference stays in git-ignored `refs/` or `cache/`. | silhouette mask extracted, proportion table written |
| S1 block-in | Simple volumes (ellipsoid stamps) in the right proportion and pose. Nothing else. | IoU ≥ 0.80 (restyle ≥ 0.72) |
| S2 construction | Skeleton-driven masses: torso, limbs, head planes. | IoU ≥ 0.90 (restyle ≥ 0.80) |
| S3 anatomy | Muscle groups, fat, skin folds, cloth volume, hair mass. | IoU ≥ 0.93 (restyle ≥ 0.85) |
| S4 surface | Strands (hair/fur clumps), skin micro-relief, stitching, wrinkles, grime. | no IoU drop > 1 pt |
| S5 light and material | Normals + AO + cast shadow + SSS + rim + sheen, brush/facet style. | flatness detector must pass |
| S6 polish | Grade (bloom, vignette, grain). Blender (`bpy`, Cycles CPU) only as a last lighting varnish, and only after the code render passes the gates. | style gate |

Rules for every stage:
1. After each addition, compare against the reference silhouette (`StageLedger.add`). If IoU drops by more than 1 point or the addition does not move us closer, **discard it** (the ledger records the reason).
2. Use the overlay sheet (`overlay`) to see *where* the silhouette differs (collar too low, elbows too wide, hem too narrow) and fix that part, not the whole figure.
3. Forbidden as a final result: basic shapes, clip-art, simplification. Every object has volume (normals), texture, grime, light. Buildings (unless very far) have real depth (recessed windows, cornices, balconies).
4. If something looks flat (`flatness_report` fails: flat fraction, luma range, normal variance), the **system** failed: fix the engine, not the picture.
5. Faces are never flat: planes of the skull, relief features (nose, lips, brow), wet eyes with catchlights, lids and ears.
6. Hair and fur are strands/clumps (`engine/strands.py`, `engine/fur.py`), never painted blobs. Each clump has its own colour ramp (OKLab root → mid → tip).
7. Palette: 1–3 dominant colours per scene, objects keep their own colour, colour theory (OKLab gradients, complementary accents) is welcome.

## Practice and results (this repo)

* **Niko Bellic** (`examples/niko/`): painterly 3D bust + low-poly "polygonal" variant (GTA IV look, `engine/facets.py`). Ledger in `docs/showcase/niko_ledger.json`: restyle gates all passed, final IoU 0.909, Dice 0.952, width-profile correlation 0.973; flatness pass. Honest critique: stylised, not a close likeness; hands lumpy; leather reads as clay.
* **Owner's cat** (`episodios/ep002-gato-nuevo-estilo/`): sculpt rig (`engine/forms/animal.py`) + clump fur (`engine/fur.py`) + Vice City dusk (`engine/vicecity.py`).

## Tools used per stage

`engine/forms/sculpt.py` (2.5D z-buffer of oriented ellipsoid strokes: add / carve / bump), `engine/forms/{human,body,hair,animal}.py` (builders), `engine/strands.py` + `engine/fur.py` (hair), `engine/materials.py` (shading, eyes with aurora ramps), `engine/facets.py` (polygonal variant), `engine/compare.py` (gates), `engine/vicecity.py` (environment).
