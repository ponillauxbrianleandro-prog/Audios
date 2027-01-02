BLOCK 4 OF 4: UNIVERSAL ART CORRECTOR, ADVANCED COMPUTER VISION, VISUAL RESEARCH, IMAGE COMPARISON, TECHNICAL TOOLING, PERSISTENT LEARNING AND SYSTEM-WIDE QUALITY CONTROL

Claude, this block defines the most important shared component of the entire application: the independent Art Corrector and its associated visual-intelligence infrastructure.

Everything described here applies to 2D, 3D and hybrid 3D/2D production, all three validation assignments, future artistic styles, game development, environment creation, character modeling, animation and every other visual-production task.

The Art Corrector must be a separate intelligent system with its own image-analysis pipeline, visual understanding, research capabilities, verification procedures and persistent knowledge.

It must have the same level of image-analysis capability as the production model, or greater. It cannot be a simple secondary text model that receives a description of an image and guesses what is wrong.

It must independently inspect the original reference and the actual production output.

The production model creates.

The Art Corrector verifies, identifies errors, explains discrepancies and guides correction.

Neither system should depend exclusively on the other's interpretation of the image.

PART A. INDEPENDENT ART CORRECTOR ARCHITECTURE

1. Separate visual intelligence

Implement the Art Corrector as an independent subsystem.

It must have:

- Its own visual input pipeline.
- Its own image preprocessing.
- Its own segmentation capabilities.
- Its own object-recognition capabilities.
- Its own garment and material recognition.
- Its own anatomical analysis.
- Its own geometric comparison.
- Its own facial analysis.
- Its own proportion measurements.
- Its own texture analysis.
- Its own reference-retrieval capabilities.
- Its own similarity evaluation.
- Its own error-detection system.
- Its own persistent correction history.

It must analyze the original reference directly rather than relying on the production model's description.

It must also inspect the actual editable production asset whenever possible.

For 2D, inspect the canvas, layers, masks, contours and final raster output.

For 3D, inspect the actual mesh, transforms, topology, materials, UVs, normals, textures, camera and rendered output.

For hybrid production, inspect both the 3D structure and the 2D painted result.

The corrector must understand what is actually present in the production asset rather than judging only its final screenshot.

2. Genuine image understanding

The system must be capable of recognizing the actual image content.

It must not simply receive an image, produce a vague description and then use that description as the basis for all subsequent decisions.

Implement a multi-stage visual-analysis architecture.

Recommended capabilities and candidate technologies:

Object detection and localization

- Grounding DINO.
- DETR-family object detection.
- Florence-2.
- YOLO-family detection where appropriate.

Segmentation

- SAM 2.
- Semantic Segmentation.
- Instance Segmentation.
- Panoptic Segmentation.
- Alpha Matting.
- Boundary Refinement.
- Mask Intersection and Union.
- Connected Component Analysis.

Human anatomy and pose

- DensePose.
- MediaPipe Pose.
- Human Parsing.
- SCHP.
- SegFormer-based Human Parsing.
- Skeletal Landmark Detection.
- Facial Landmark Detection.

Visual representation

- DINOv2.
- Vision Transformers.
- Image Embeddings.
- Feature Pyramid Networks.
- Local Feature Descriptors.
- Cross-Attention.
- Multi-Scale Feature Extraction.

Image processing and geometric analysis

- OpenCV.
- Open3D.
- Image Registration.
- Optical Flow.
- Perspective Estimation.
- Depth Estimation.
- Feature Matching.
- Contour Analysis.

Evaluate the tools individually and combine them into an ensemble where complementary capabilities produce more reliable results.

Do not assume that one model can identify every visual feature correctly.

A detection model, a segmentation model, a human-parsing model and a visual-feature model have different responsibilities.

The application must combine their results into a structured visual representation.

PART B. GARMENT, FABRIC AND OBJECT RECOGNITION

This is a particularly important requirement.

The previous system had a serious problem identifying independent garments and different types of fabric.

For example, when a character had a bandage around the neck, the system interpreted the bandage as part of the shirt and reproduced it incorrectly as part of the garment.

This must be corrected at the architectural level.

1. Human parsing and garment decomposition

The corrector must distinguish:

- Human skin.
- Hair.
- Scalp.
- Eyebrows.
- Eyelashes.
- Eyes.
- Facial features.
- Neck.
- Torso.
- Arms.
- Hands.
- Legs.
- Footwear.
- Individual clothing layers.
- Undergarments.
- Outer garments.
- Scarves.
- Bandages.
- Straps.
- Belts.
- Gloves.
- Protective equipment.
- Fabric accessories.
- Non-fabric accessories.
- Objects carried by the character.

Every identified component must have an independent semantic identity.

Do not confuse spatial proximity with object identity.

A bandage located on top of a shirt is not automatically part of the shirt. A scarf crossing a jacket is not part of the jacket. A shoulder strap crossing another garment remains a separate object.

Use:

- Garment Instance Segmentation.
- Human Parsing.
- Layer Decomposition.
- Occlusion Reasoning.
- Part-Based Recognition.
- Clothing Attribute Recognition.
- Material Classification.
- Boundary Detection.
- Object Relationship Graphs.

Construct a semantic scene graph representing each component and its relationships.

For example:

Character

- Head
  - Hair
  - Eyebrows
  - Eyes
  - Facial features
- Neck
  - Skin
  - Neck bandage
- Torso
  - Undershirt
  - Outer shirt
  - Separate straps
- Accessories
  - Independent objects

This is only an example. The actual graph must be determined by analyzing the reference.

2. Fabric and material intelligence

Recognize that different fabrics have different visual and physical properties.

Investigate:

- Cotton.
- Linen.
- Wool.
- Denim.
- Leather.
- Silk.
- Synthetic fabrics.
- Knitted fabrics.
- Canvas.
- Gauze.
- Bandage material.
- Felt.
- Rubberized fabrics.
- Technical textiles.

Analyze:

- Weave Structure.
- Fiber Density.
- Fabric Thickness.
- Surface Roughness.
- Elasticity.
- Transparency.
- Translucency.
- Reflectance.
- Wrinkle Formation.
- Fold Behavior.
- Seam Construction.
- Stitching.
- Fabric Tension.
- Draping.
- Cloth Dynamics.

The corrector must distinguish between the appearance of a fabric and its underlying physical structure.

A fabric that looks similar in color to another material must not automatically be classified as the same material.

Where exact identification is impossible from the available reference, record the classification as uncertain.

PART C. ADVANCED VISUAL COMPARISON AND ERROR DETECTION

The corrector must continuously compare the production output with the original reference.

Do not rely on one similarity metric.

Implement a multi-dimensional evaluation system.

1. Geometric comparison

Use:

- Silhouette Intersection over Union (IoU).
- Boundary IoU.
- Contour Distance.
- Chamfer Distance.
- Hausdorff Distance.
- Landmark Alignment Error.
- Procrustes Analysis.
- Shape Correspondence.
- Bounding-Box Comparison.
- Relative Proportion Analysis.
- Keypoint Distance.
- Skeletal Alignment.
- Facial Landmark Error.

These methods must be applied to the relevant components rather than only to the entire image.

For example, the system must independently evaluate the face, eyes, hair, body, clothing and accessories.

2. Perceptual comparison

Investigate and benchmark:

- SSIM.
- MS-SSIM.
- PSNR.
- LPIPS.
- DISTS.
- Feature-Based Similarity.
- Learned Image Quality Assessment.
- Region-Weighted Similarity.
- Mask-Aware Comparison.

Use perceptual metrics to identify differences that pixel-by-pixel comparison cannot adequately represent.

However, do not assume that a high perceptual score means that the character is geometrically accurate.

Likewise, a low pixel-level score can occur when the same character is rendered under a different pose, lighting condition or camera angle.

Select the appropriate comparison method for each task.

3. Surface and material comparison

Evaluate:

- Color Distribution.
- Color Histograms.
- Local Contrast.
- Texture Frequency.
- Texture Directionality.
- Surface Roughness.
- Normal Variation.
- Specular Response.
- Microdetail Density.
- Fabric Fold Distribution.
- Skin Texture.
- Hair Distribution.
- Material Boundaries.

The corrector must identify whether a discrepancy originates from the material, geometry, lighting, texture, segmentation or artistic rendering.

4. Facial identity and anatomy comparison

Perform independent evaluation of:

- Eye Position.
- Eye Shape.
- Eye Volume.
- Orbital Depth.
- Eyelid Structure.
- Eyebrow Position.
- Nose Shape.
- Nasal Bridge.
- Mouth Shape.
- Lip Volume.
- Jawline.
- Cheek Structure.
- Facial Contour.
- Expression.
- Gaze Direction.
- Facial Asymmetry.

Use facial landmarks, regional geometric comparisons and appropriate identity-preservation measurements.

Do not allow an overall image score to hide substantial facial discrepancies.

5. Hair analysis

Evaluate hair as an independent visual structure.

Compare:

- Hairline.
- Overall Silhouette.
- Strand Direction.
- Strand Density.
- Clump Distribution.
- Curvature.
- Length.
- Volume.
- Root Distribution.
- Eyebrow Shape.
- Eyelash Distribution.

Where possible, compare actual strand curves in 3D or directional hair features in 2D.

PART D. ART CORRECTOR OPERATIONAL PROCEDURE

The Art Corrector must operate independently throughout all production stages.

Its task is not to generate the character itself.

Its task is to make sure that the production model understands what it is creating and detects when it is moving away from the intended result.

1. Independent baseline analysis

Before production begins, the corrector must analyze the original reference and establish a structured baseline.

Create:

- Reference segmentation.
- Character masks.
- Component masks.
- Facial landmarks.
- Body landmarks.
- Garment classifications.
- Material classifications.
- Color measurements.
- Silhouette measurements.
- Proportion measurements.
- Texture descriptors.
- Spatial relationships.
- Reference uncertainty annotations.

Preserve the results as a versioned reference specification.

2. Continuous production monitoring

During production, periodically capture and inspect the current state.

Compare it against the reference specification.

Whenever a discrepancy appears, record:

- Timestamp or production step.
- Affected component.
- Reference measurement.
- Current measurement.
- Deviation.
- Confidence.
- Severity.
- Recommended correction objective.

The corrector must not wait until the end to identify errors that could have been detected earlier.

3. Error explanation

When the production model makes a mistake, the corrector must explain the problem in a way that allows the model to solve it.

For example:

Incorrect result:
The character's eyes have been placed too high.

Correction:
The current vertical eye position differs from the reference landmark configuration. Recalculate the relationship between the orbital region, eyebrow line and nose bridge. Preserve the original facial proportions.

Another example:

Incorrect result:
The neck bandage has been merged with the shirt.

Correction:
The reference contains two independent overlapping components. Reclassify the neck bandage and shirt as separate instances, reconstruct their boundaries and preserve the correct occlusion relationship.

The corrector must provide the relevant information and measurements, but it must not draw the entire character or replace the production model's reasoning.

The production model must determine the technical solution itself.

4. Correction feedback must teach

The corrector must explain:

- What is wrong.
- Where the error is located.
- What the reference actually shows.
- Which measurement or visual relationship is incorrect.
- What the correct relationship should be.
- Why the current result is inconsistent.

It must provide enough information for the production model to understand the error and correct it independently.

Do not give vague feedback such as "make it more realistic" or "improve the face".

Use specific, measurable and actionable correction objectives.

The corrector must also record recurring mistakes so that subsequent attempts can avoid repeating them.

5. Reference access integration

The corrector controls reference visibility according to the production stage.

Stage 1: Continuous visual inspection is permitted.

Stage 2: Reference recovery is permitted whenever the production model requests it because of uncertainty. Painting must stop until the reference is hidden again.

Stage 3: Reference recovery is triggered by detected similarity deterioration.

Stage 4: Reference recovery is triggered by detected structural or visual discrepancies.

Stage 5: Reference access is prohibited during production and becomes available only after the model declares the attempt finished.

The corrector must enforce these restrictions through the application's actual permission and interface architecture.

A model must not be able to bypass the reference-visibility rules by accessing an unprotected copy of the reference through another internal component.

However, the corrector must retain its own authorized access to the reference for independent verification.

PART E. MULTI-DIMENSIONAL SIMILARITY SCORING

Create a transparent similarity-evaluation system.

Do not invent a percentage or report 100% simply because a model says it has finished.

The system must evaluate separate categories, such as:

1. Silhouette similarity.
2. Geometric similarity.
3. Anatomical proportions.
4. Facial structure.
5. Hair structure.
6. Garment segmentation.
7. Clothing design.
8. Material appearance.
9. Color distribution.
10. Surface detail.
11. Accessory placement.
12. Artistic-style consistency.
13. Spatial relationships.
14. Animation consistency where applicable.

Use task-specific weighting and hard acceptance constraints.

For example, a missing accessory or an incorrectly reconstructed facial feature must not be concealed by a high background similarity score.

Important: distinguish different notions of similarity.

For an exact reconstruction of the same static reference, use alignment and image-comparison methods appropriate to the original camera and composition.

For a new pose, new camera or new animation frame, compare character identity, anatomical relationships, geometry and appearance rather than demanding identical pixels.

A new pose cannot reasonably be expected to have 100% pixel-level similarity to the original static image.

Define the 100% target as satisfaction of all specified acceptance criteria within documented tolerances, not as a mathematically guaranteed identity of every pixel or an absolute claim of perfect human perception.

Display:

- Overall score.
- Category scores.
- Individual component scores.
- Critical errors.
- Minor discrepancies.
- Measurement confidence.
- Verification status.
- Historical progression.

The model must not be permitted to manipulate the scoring system to obtain a higher result.

The Art Corrector must be independently evaluated against annotated reference examples and human-reviewed validation cases.

PART F. ITERATIVE LEARNING AND THREE VALIDATION ASSIGNMENTS

The production model must improve with every attempt.

The Art Corrector must preserve every verified correction and provide it to subsequent attempts.

The learning procedure must follow this sequence:

1. Analyze the original reference.
2. Construct the character.
3. Compare the result.
4. Identify discrepancies.
5. Explain the errors.
6. Preserve verified corrections.
7. Restart the reconstruction when required.
8. Reconstruct using accumulated knowledge.
9. Evaluate again.
10. Repeat until the acceptance criteria are satisfied.

The model must not merely memorize the final image or reuse its previous output.

It must learn the underlying construction principles, character identity, proportions, materials, visual style and relationships between components.

The three validation assignments must test different capabilities:

Assignment 1: Reproducibility

Three independent reconstructions of the original character from scratch.

Assignment 2: Generalization

A new pose, new camera, new lighting and new background while maintaining the same character identity and proportions.

Assignment 3: Temporal consistency

A 10-to-15-second animation with coherent anatomy, motion, clothing, hair, materials and environmental continuity.

Each assignment uses the appropriate modality-specific Stage 1 and the same five common stages.

If the reference does not show the complete character, Assignment 1 receives the conditional Stage 6 described in Blocks 2 and 3.

The corrector must validate the completed full-body character before it becomes the foundation of Assignments 2 and 3.

PART G. ADVANCED TECHNICAL TOOLKIT AND RESEARCH REPOSITORY

Claude, research and evaluate the following tools and repositories. Do not blindly install everything. Investigate current versions, compatibility, licenses, dependencies, actual performance and integration requirements.

Computer vision and image analysis

- "SAM 2" (https://github.com/facebookresearch/sam2)
- "Grounding DINO" (https://github.com/IDEA-Research/GroundingDINO)
- "Florence-2" (https://huggingface.co/microsoft/Florence-2-large)
- "DINOv2" (https://github.com/facebookresearch/dinov2)
- "OpenCV" (https://github.com/opencv/opencv)
- "Open3D" (https://github.com/isl-org/Open3D)
- "MediaPipe" (https://github.com/google-ai-edge/mediapipe)
- "COLMAP" (https://github.com/colmap/colmap)

Human parsing and garment analysis

- "FASHN Human Parser" (https://huggingface.co/fashn-ai/fashn-human-parser)
- "Human-Toolkit" (https://github.com/Zheng-Chong/Human-Toolkit)
- SCHP.
- DensePose.
- SegFormer-based semantic segmentation.

Image similarity and perceptual evaluation

- "LPIPS" (https://github.com/richzhang/PerceptualSimilarity)
- "DISTS" (https://github.com/dingkeyan93/DISTS)
- "DSSIM" (https://github.com/kornelski/dssim)
- "Metrics Hub" (https://github.com/raymond-cy-huang/metrics_hub)

Investigate the strengths and weaknesses of each metric and create a reproducible comparison framework.

3D production

- "Blender" (https://www.blender.org/)
- "Material Maker" (https://www.materialmaker.org/)
- "OpenImageIO" (https://github.com/AcademySoftwareFoundation/OpenImageIO)
- "OpenColorIO" (https://github.com/AcademySoftwareFoundation/OpenColorIO)
- "OpenSubdiv" (https://github.com/PixarAnimationStudios/OpenSubdiv)

2D animation and painting

- "Krita" (https://krita.org/)
- "OpenToonz" (https://opentoonz.github.io/)
- "Pencil2D" (https://www.pencil2d.org/)
- "Rigby2D" (https://github.com/jaisurya-dev-art/rigby2d)
- "Proscenio" (https://github.com/firebound/proscenio)

Game-development integration

- "Godot Engine" (https://github.com/godotengine/godot)
- "Blender" (https://github.com/blender/blender)

Investigate additional open-source tools when they offer meaningful improvements.

Do not assume that the most popular repository is necessarily the most suitable one.

Technical implementation requirements

Implement a modular architecture with independently replaceable analysis components.

Use:

- Python and PyTorch where appropriate for visual intelligence.
- OpenCV for image processing.
- ONNX Runtime where deployment efficiency benefits from it.
- CUDA or other compatible acceleration where available.
- Structured JSON or equivalent typed data for analysis results.
- Versioned asset metadata.
- Reproducible evaluation pipelines.
- Asynchronous processing for expensive analysis.
- Caching for repeated visual operations.
- GPU memory management.
- CPU fallback where practical.
- Model versioning.
- Checkpointing.
- Error logging.
- Automated regression testing.

The application must remain modular. Replacing a segmentation model must not require rewriting the entire production system.

All models and tools must be evaluated against the actual hardware and memory limits of the deployment environment.

Do not download enormous models indiscriminately or introduce dependencies that the application cannot reasonably run.

Prioritize efficient models and staged execution.

PART H. ADVANCED ART AND GAME-DESIGN KNOWLEDGE BASE

Build a searchable technical vocabulary and production-method library.

The following categories must be represented.

2D digital art

- Gesture Drawing.
- Silhouette Design.
- Shape Language.
- Value Grouping.
- Edge Hierarchy.
- Color Scripting.
- Form Rendering.
- Atmospheric Perspective.
- Layer Compositing.
- Brush Engine Customization.
- Alpha Masking.
- Clipping Masks.
- Texture Painting.
- Digital Glazing.

3D modeling

- Hard Surface Modeling.
- Organic Sculpting.
- Retopology.
- Quad Topology.
- Subdivision Surfaces.
- Multiresolution Modeling.
- Modular Modeling.
- Geometry Instancing.
- Procedural Modeling.
- Mesh Deformation.
- Surface Reconstruction.

Materials and textures

- PBR.
- UV Unwrapping.
- Texel Density.
- Texture Baking.
- Trim Sheets.
- Texture Atlases.
- Normal Mapping.
- Displacement Mapping.
- Roughness Mapping.
- Material Layering.
- Decal Mapping.
- Procedural Texturing.
- Vertex Painting.

Lighting and rendering

- Global Illumination.
- Image-Based Lighting.
- HDR.
- Tone Mapping.
- Volumetric Lighting.
- Volumetric Fog.
- Ambient Occlusion.
- Screen-Space Reflections.
- Shadow Mapping.
- Light Baking.
- Subsurface Scattering.
- Anisotropic Shading.

Character anatomy

- Anthropometry.
- Craniofacial Morphology.
- Anatomical Landmarking.
- Muscle Volume Distribution.
- Skeletal Proportions.
- Facial Rigging.
- FACS.
- Blend Shapes.
- Corrective Shape Keys.
- Skin Deformation.

Hair

- Strand-Based Grooming.
- Hair Cards.
- Hair Curves.
- Hair Clumping.
- Root Distribution.
- Strand Tapering.
- Directional Grooming.
- Anisotropic Hair Shading.

Animation

- Keyframe Animation.
- Inbetweening.
- Motion Capture.
- Motion Retargeting.
- Inverse Kinematics.
- Forward Kinematics.
- Motion Matching.
- Secondary Motion.
- Overlapping Action.
- Cloth Simulation.
- Temporal Consistency.

Environment art

- Environment Art.
- Modular Environments.
- Set Dressing.
- Kitbashing.
- Procedural Terrain.
- Landscape Sculpting.
- Decal Workflows.
- Environmental Storytelling.
- World Partitioning.
- Occlusion Culling.
- Level Streaming.

The system must continuously expand this library through research and practical evaluation.

PART I. WHY ULTRAREALISM IS THE FOUNDATION

Claude, I specifically want ultrarealism to be the initial general-purpose visual-production foundation of the application.

This is intentional.

The objective is not to force every future game, character or artistic project to look photorealistic.

The objective is to develop a general visual-production intelligence that has already learned the difficult underlying principles.

Ultrarealism requires a particularly detailed understanding of:

- Human anatomy.
- Facial morphology.
- Skin microstructure.
- Hair distribution.
- Material physics.
- Fabric behavior.
- Surface properties.
- Lighting interaction.
- Geometric accuracy.
- Depth.
- Volume.
- Texture.
- Fine visual composition.

Once the system has developed these capabilities, adapting them to stylized, painterly, cartoon, graphic, low-poly, semi-realistic or other artistic styles becomes a different rendering and art-direction problem.

For example, the system must understand the real anatomical structure of an eye even if a later project requires a stylized eye.

It must understand fabric folds even if the final game uses simplified textures.

It must understand hair distribution even if the final design uses grouped shapes rather than individual strands.

The structural knowledge remains useful even when the final visual representation changes.

Therefore, the application must begin with a general ultrarealism-capable foundation and a reusable visual-intelligence core.

When I select a different production model or artistic style, the application must adapt its rendering methods, modeling complexity, materials, geometry and visual presentation to that style.

It must not erase or discard the underlying knowledge.

It must retain everything it has learned and continue accumulating new capabilities.

The difficult foundational work should already be completed before the user begins selecting specialized artistic styles.

PART J. SPANISH SOURCE OF TRUTH AND IMPLEMENTATION AUTHORITY

The English text in these four blocks is a technical reformulation and translation of my original Spanish instructions.

It is intended to communicate the requirements to the development system using more precise terminology, clearer architecture and more advanced technical language.

However, English translation can introduce semantic errors, lose contextual distinctions or unintentionally change the meaning of an instruction.

For that reason, the original Spanish instructions supplied by me in the conversation are the authoritative semantic source.

If any English sentence:

- Contradicts my original Spanish instructions.
- Introduces an unauthorized modification.
- Removes a required capability.
- Changes the intended order of operations.
- Misrepresents a production restriction.
- Changes the intended behavior of the Art Corrector.
- Introduces an unwanted shortcut.
- Interprets an instruction differently from its original intention.

Then the Spanish source takes precedence.

Do not blindly implement an English sentence if doing so contradicts the original Spanish requirements.

Use the Spanish source to resolve ambiguity and correct translation errors.

The English technical specification exists to make implementation more precise, not to replace or override my actual intentions.

PART K. FINAL SYSTEM-WIDE REQUIREMENTS

Before considering these improvements implemented, verify that the application actually contains the required capabilities.

Do not merely create documentation claiming that a feature exists.

Verify the integration of:

1. Independent visual analysis.
2. Fine-grained human parsing.
3. Garment and material recognition.
4. Independent reference comparison.
5. Art Corrector.
6. Stage-dependent reference permissions.
7. Similarity tracking.
8. Component-level error detection.
9. Structured correction feedback.
10. Persistent knowledge storage.
11. Three independent validation assignments.
12. Conditional full-body completion.
13. 2D, 3D and hybrid production.
14. Professional production tooling.
15. Reproducible evaluation.
16. Production-history inspection.
17. Style adaptation without knowledge destruction.
18. Resource-aware execution.

Create automated tests for each subsystem.

Include difficult validation examples involving overlapping clothing, bandages, scarves, multiple fabric layers, partially occluded body parts, similar-looking materials, facial asymmetry, hair boundaries, unusual poses and changes in lighting.

Test whether the corrector can identify errors that the production model fails to recognize.

Test whether the production model can use correction feedback to improve its next independent reconstruction.

Test whether the system preserves previously verified knowledge across projects and artistic styles.

Do not fabricate capabilities, scores, model-training results or successful tests.

If an advanced capability cannot yet be implemented, identify the missing dependency, the technical limitation and the work required to implement it.

Finally, create a visible production-history interface.

I need a button that allows me to inspect the complete procedure in a structured text report.

It must show:

- What the model analyzed.
- Which references it researched.
- Which tools it used.
- What it learned during each stage.
- Which silhouettes it created.
- Which measurements it obtained.
- Which errors it made.
- What the Art Corrector detected.
- What corrections were suggested.
- Which corrections were successfully applied.
- How similarity changed over time.
- What changed between independent attempts.
- Which acceptance criteria were satisfied.
- Why the final results were approved or rejected.

I must be able to inspect all three final independent outputs and their production histories.

The objective is to create a genuine visual-production and verification system, not an interface that merely displays attractive images and claims that the model has learned.

Every improvement must be measurable, reproducible, technically justified and reusable throughout the entire application.
