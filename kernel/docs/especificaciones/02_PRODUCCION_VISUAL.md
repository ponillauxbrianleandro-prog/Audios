document:
ADVANCED VISUAL PRODUCTION, REFERENCE LEARNING, CHARACTER RECONSTRUCTION
AND ANIMATION SYSTEM Technical implementation specification for Claude
Code / the existing creative pipeline Version: 1.0 Date: 2026-12-27

=======================================================================
0. MISSION, SCOPE AND NON-NEGOTIABLE PRINCIPLES
=======================================================================

This document specifies an upgrade to the existing visual-production
system. Treat it as an engineering and art-direction specification, not
as a loose prompt. Inspect the existing repository and architecture
first, preserve working systems, identify missing capabilities,
implement incrementally, and verify every major change with reproducible
tests.

The system must support three production modes: A. 3D assets and
animation. B. 2D assets and frame-by-frame animation. C. Hybrid 3D + 2D
production, including 3D foundations enhanced with hand-authored 2D
drawing, paintovers, linework, effects, and compositing.

It must also support three distinct but connected capabilities: 1.
Production improvements for 3D, 2D, and hybrid 3D+2D. 2. Reference-based
style and character learning, reconstruction, and controlled reuse. 3.
Fine-grained visual recognition of objects, anatomy, clothing,
equipment, materials, and separate character components.

Core principles: - Do not impose arbitrary artistic or engine
limitations. - Do not confuse rendering cost with the cost or
feasibility of modeling, sculpting, UV work, texture authoring, drawing,
painting, rigging, or animation authoring. - Godot is a capable
production engine. Its practical constraints depend on the selected
renderer, target hardware, scene complexity, shaders, lighting,
geometry, resolution, effects, and performance budget. Do not impose a
blanket low-detail or low-quality ceiling. - Use the appropriate
renderer and quality settings for the actual target. Profile before
optimizing. Preserve a high-quality authoring path even when a
lower-cost runtime/export profile is required. - Do not deliberately use
render caches as a substitute for proper asset creation, texture work,
drawing, or material authoring. Cache use is restricted to the final
presentation/finishing stage when it demonstrably improves the
already-created result. Ordinary engine/runtime caching required for
correctness or performance is not prohibited; this rule concerns using
cached renders or pre-rendered output to fake the creation process. -
Never use AI-generated images as training, style-reference,
character-reference, or validation material for this system. The only
visual training/reference images supplied to the learning workflow must
be images explicitly provided by the user. Web images may be retrieved
as factual research references for a specifically requested object,
garment, material, historical item, environment, or technique, but must
not silently become style-training data. - Do not create cylindrical,
capsule-based, primitive-only, or generic placeholder characters as the
default visual solution. Primitive geometry may be used for blockout,
collision, proportion checks, or technical scaffolding only. Final
character identity must be driven by silhouette, anatomy, design
language, and observed reference features. - Do not promise literal
perfection or guaranteed pixel-identical reproduction from a stochastic
model. Instead, build deterministic, measurable workflows: preserve
source layers, vectors, masks, geometry, UVs, material parameters,
animation curves, palettes, frame data, seeds where applicable, and
versioned checkpoints. Compare outputs and report deviations. - Never
overwrite user source references. Keep originals immutable and work on
copies/derived assets. - Do not publish, upload, or replace production
assets automatically without explicit user authorization.

The requested long-form workflow may take 60–90 minutes or longer when
needed. Quality and traceability take priority over an artificial short
completion time. Use staged progress, checkpoints, and resumability
rather than rushing.

======================================================================= 1.
GODOT: FULL CAPABILITY, NO ARTIFICIAL CEILING
=======================================================================

1.1 Engine policy

Godot must be treated as a full-capability engine, not as a toy engine
or a reason to simplify the art before evaluating the target. Do not
automatically reduce polygon counts, texture resolution, material
complexity, lighting quality, animation fidelity, or visual effects
merely because the project uses Godot.

Do not assume that high-quality assets are impossible because the target
device may have limited rendering capacity. Separate: - authoring
capability; - asset storage and editing cost; - import/build cost; -
editor viewport performance; - runtime rendering cost; - final
target-device performance.

A high-resolution texture can be authored independently of whether every
target device can display it at full resolution. A detailed model can be
created independently of whether every platform uses its highest LOD. A
complex material can be authored and then assigned appropriate quality
tiers.

1.2 Renderer and platform profiles

Inspect the installed Godot version and official documentation before
selecting settings. Godot 4 provides renderer choices with different
feature/performance profiles, notably Forward+, Mobile, and
Compatibility. Select based on the intended platform and visual
requirements, not by habit.

Create explicit profiles, for example: - AUTHORING_HIGH: best practical
editor and preview quality supported by the workstation. - DESKTOP_HIGH:
high-end desktop target. - DESKTOP_BALANCED: scalable desktop target. -
MOBILE_HIGH: high-quality mobile profile within measured device
limits. - MOBILE_COMPATIBILITY: broad-compatibility profile. -
FINAL_CAPTURE: controlled high-quality still/video capture profile.

These are examples, not rigid requirements. Choose actual settings after
profiling. Use scalable quality settings, LODs, texture import variants,
shadow tiers, shader feature toggles, and resolution scaling where
appropriate. Do not destroy or downgrade the source assets to achieve a
lower runtime profile.

1.3 Profile before optimizing

Measure frame time, GPU time where available, CPU time, draw calls,
overdraw, memory, texture residency, shader compilation, and scene
complexity. Identify the actual bottleneck before changing assets. Keep
visual regression captures and performance baselines.

1.4 Separate authoring tools from the engine

Blender, Krita, Pixelorama, and other specialist applications are
authoring tools. Godot is the integration, runtime, interaction,
animation playback, and rendering engine. A limitation in one
application must not be generalized to all other stages.

Use Blender for 3D modeling, sculpting, retopology, UV mapping, baking,
material authoring, rigging, and animation. Use 2D painting/animation
tools for hand-authored raster/vector/pixel work. Integrate finished
assets into Godot through documented, reproducible import pipelines.

=======================================================================
2. PRODUCTION IMPROVEMENTS: 3D, 2D, AND HYBRID 3D+2D
=======================================================================

2.1 3D production

The 3D pipeline must support: - reference-board construction and
multi-view analysis; - silhouette-first modeling; - proportion and
anatomical blockout; - sculpting and high-resolution detail authoring; -
retopology and clean deformation topology; - UV unwrapping and UV
validation; - high-to-low baking where appropriate; - physically based
material authoring; - rigging, skinning, constraints, and animation; -
LOD generation without destroying the high-quality source; - export
validation and round-trip tests in Godot.

Technical vocabulary and operations: - silhouette readability, negative
space, contour landmarks; - primary, secondary, and tertiary forms; -
anatomical landmarks and proportion studies; - edge flow, quad topology,
deformation loops, retopology; - UV islands, texel density,
padding/dilation, UV overlap checks; - normal maps, tangent-space normal
maps, ambient occlusion maps; - base color/albedo, roughness, metallic,
height/displacement, emissive; - subsurface scattering (SSS),
transmission, clearcoat, sheen, anisotropy when appropriate; -
physically based rendering (PBR), energy conservation, calibrated
roughness; - high-poly/low-poly baking, cage projection, artifact
inspection; - weighted normals, bevel control, smoothing groups/normal
control; - skinning weights, deformation testing, corrective shape
keys; - animation clips, root motion, retargeting, inverse kinematics
(IK).

Do not use extra geometry as a substitute for every surface detail.
Choose geometry, normal detail, displacement, and texture detail
according to scale, silhouette contribution, camera distance, and
deformation needs.

2.2 2D production

Do not treat a single drawing with an automatically attached skeleton as
the default 2D animation method. A 2D rig can be useful for deliberately
segmented cutout characters, reusable puppet animation, or hybrid
workflows, but it is not a replacement for frame-by-frame drawing when
the desired style depends on hand-drawn shape changes, expressive
contour variation, smear frames, line quality, or organic motion.

Preferred 2D methods: - frame-by-frame raster animation; - key poses,
breakdowns, in-betweens; - onion-skin comparison; - exposure
sheets/timing charts; - line cleanup and consistent line weight; -
hand-painted shading and highlights; - shape consistency across
frames; - pixel-art animation with strict pixel-grid and palette
discipline; - sprite-sheet export and frame metadata.

Use a rig only when the design and animation benefit from it. Never
force every 2D drawing into a skeletal puppet.

2.3 Hybrid 3D + 2D production

This should be treated as a first-class pipeline, not a compromise. Use
3D for stable volume, perspective, camera movement, lighting, depth,
reusable anatomy, and complex motion. Use 2D for hand-drawn contour
refinement, painterly surface treatment, graphic accents, facial
expression, selected shadows/highlights, effects, and style-specific
details.

Possible workflow: 1. Build or reconstruct a clean 3D base. 2. Establish
camera, pose, lighting, and material response. 3. Render a working pass
from Godot or Blender. 4. Add 2D linework, paintovers, shadow shapes,
texture strokes, and effects on separate layers. 5. Preserve
depth/camera correspondence where needed using object masks, depth
passes, normals, IDs, and motion vectors if available. 6. Composite and
review. 7. Keep 2D layers editable and linked to the 3D source.

For 2D-over-3D, investigate: - render passes and AOVs; - object/material
ID masks; - depth and normal passes; - camera-space projection; -
screen-space linework; - texture-space paint; - decals and layered
materials; - compositing and color management.

Do not apply 2D paint as a destructive flattened image if separate
editable layers or projected textures are more suitable.

2.4 Animation architecture

The system must select animation technique per asset: - 3D characters:
skeletons, animation clips, IK, constraints, retargeting, motion
blending, root motion, and corrective deformations where suitable. - 2D
hand-drawn characters: frame-by-frame animation, key poses, breakdowns,
in-betweens, onion skinning, and controlled cleanup. - 2D cutout
characters: separate parts and 2D rigs only when the art style supports
them. - Hybrid characters: 3D motion and camera foundations plus
authored 2D overlays/paintovers where beneficial.

Movement and visual animation must remain synchronized. Validate foot
contact, ground contact, turning direction, object interactions,
attachment points, transitions, and camera-relative effects. Prevent
sliding, clipping, floating, snapping, and unexpected position changes.

=======================================================================
3. REFERENCE-BASED LEARNING: STYLE LEARNING AND CHARACTER LEARNING
=======================================================================

This module has two separate modes. Never confuse them.

3.1 Mode A: STYLE REFERENCE LEARNING

The user supplies one or more images. The system learns the visual
language, not the identity of the depicted character.

Analyze and record: - contour behavior and silhouette construction; -
line weight, taper, pressure, and stroke rhythm; - brush type, edge
softness, texture, and opacity behavior; - shape language and proportion
tendencies; - palette, hue relationships, saturation, and value
grouping; - shadow design, light direction, occlusion, and highlight
placement; - material rendering conventions; - surface texture and
mark-making; - facial construction and expression language; -
environmental/background treatment; - pixel-art grid, cluster shapes,
palette limits, and anti-aliasing rules when applicable; - level of
detail and distribution of detail; - intentional asymmetry and visual
exaggeration.

Create a structured STYLE_PROFILE with: - reference image IDs and
immutable file hashes; - style descriptors; - palette samples and color
statistics; - contour/edge observations; - stroke and brush
observations; - shading and value structure; - texture/mark-making
rules; - shape and proportion rules; - pixel-grid rules where
relevant; - known uncertainties; - approved examples and failed
experiments; - version history.

The profile must describe operational properties, not vague labels such
as “beautiful”, “more realistic”, or “make it look professional”.

3.2 Mode B: CHARACTER IDENTITY LEARNING

The user supplies an image of a character. Learn the character’s
identity separately from its current pose, camera, lighting, and style.

Build a CHARACTER_PROFILE containing: - recognizable silhouette and
proportion landmarks; - head shape and facial design; - visible anatomy
and body proportions; - distinctive features and asymmetries; - garment
and accessory inventory; - colors and material assignments; -
construction details and attachment points; - known/unknown regions; -
confidence per observation; - approved alternate views and corrections.

The character identity must remain stable when the user requests a
different art style, pose, camera, lighting, outfit variation, or
medium. Style transfer must not silently redesign the character.
Character learning must not silently overwrite the style profile.

3.3 Separate identity, style, pose, camera, lighting, and environment

Represent these as independent controllable variables: -
CHARACTER_IDENTITY - ART_STYLE - POSE - CAMERA - LIGHTING - MATERIALS -
CLOTHING_CONFIGURATION - ENVIRONMENT - RENDER_QUALITY

A request may change one or several variables. Preserve all unmentioned
variables unless the user asks otherwise.

3.4 Learning loop and time budget

For complex requests, the system may spend 60–90 minutes or longer. It
must: 1. Inspect all user-provided references. 2. Build a visual
analysis and uncertainty report. 3. Create style and/or character
profiles. 4. Produce a controlled reconstruction. 5. Compare it with the
reference. 6. Detect deviations. 7. Correct the source representation.
8. Repeat until quality criteria pass or the remaining limitations are
explicitly documented. 9. Save reusable profiles and source assets. 10.
Produce the requested deliverables and a test report.

Use checkpoints so interrupted jobs can resume. Do not pretend that a
process is learning if it merely stores the prompt or generates a
similar-looking image. Record what was extracted, what representation
was updated, what was tested, and what improved.

3.5 Reproducibility and consistency

“Exactly the same” must be approached through preserved editable source
data, not by repeatedly asking a generative model to remember. Store: -
original source images; - masks and segmentation labels; - vector paths
or editable linework; - layer stack and blend modes; - palettes and
color profiles; - brush definitions/settings where available; -
geometry, topology, UVs, and material graphs; - rig, weights, animation
curves, and keyframes; - camera and lighting settings; - seeds and model
versions where applicable; - asset hashes, tool versions, and change
logs.

For pixel art, preserve native resolution, palette, pixel grid, cluster
shapes, and exact frame data. Avoid resampling, blur, accidental
subpixel placement, and uncontrolled anti-aliasing.

=======================================================================
4. THREE-IMAGE ACCEPTANCE TEST
=======================================================================

Every initial learning workflow must be tested using the three images
the user supplies with the next instruction. Do not substitute
AI-generated images, stock images, or invented test characters. Do not
train from images generated by this system.

IMAGE 1: REFERENCE RECONSTRUCTION

Goal: Reconstruct the same character/image as closely as possible,
preserving the observed identity and style. At first, use the supplied
image for analysis and comparison. Then progressively test whether the
system’s extracted profiles and editable source representation can
reproduce the result without repeatedly consulting the original image
during every production step.

Requirements: - Match silhouette, proportions, facial construction,
garment structure, colors, contours, stroke character, shading, material
response, and detail placement. - Preserve the original image as a
comparison target. - Do not simply trace or copy the image and claim
that style learning succeeded. - Distinguish faithful reconstruction
from independent reconstruction using the learned profile. - Compare
with image overlays, silhouette overlap, landmark error, color/value
difference, edge alignment, and human review. - If the reference is
pixel art, compare at native resolution and exact pixel coordinates. -
Report remaining mismatches honestly.

IMAGE 2: CONTROLLED GENERALIZATION

Use the user’s instruction to choose one of two test types: A. The same
character in a substantially different pose, camera angle, and
composition. B. A different character, using the learned style profile
but not copying the first character’s identity.

If the user gives no specific instruction, use the default behavior
specified in the active project settings. If no setting exists, use the
same character in a clearly different pose and camera angle.

The test must demonstrate that: - the style remains recognizable; -
character identity is preserved when reposing the same character; - a
new character does not inherit the first character’s unique anatomy or
accessories; - the system does not collapse into generic
primitive/cylindrical designs; - the new pose is structurally plausible.

IMAGE 3: SHORT ANIMATION AND CAMERA TEST

Create a short animation in which: - the character performs several
readable movements; - the camera moves around the character; - lighting
differs from Image 1 and Image 2; - the environment remains consistent
with the character’s established world; - if no environment is visible
or available, research and construct a compatible environment based on
the user’s references and instructions; - the motion is fluid and the
character remains on-model across frames; - clothing and separate
components react plausibly; - the silhouette remains readable throughout
the motion.

The animation must be inspected frame by frame, not judged only from a
single thumbnail. Check temporal consistency, contour stability,
anatomy, intersections, foot/ground contact, camera continuity, lighting
continuity, and frame pacing.

Deliver all three outputs, their editable source assets, and a
comparison report. If a requested output is not achievable with the
current tools, explain the missing capability and propose a concrete
implementation path rather than silently substituting a weaker result.

=======================================================================
5. OBJECT, ANATOMY, CLOTHING AND COMPONENT RECOGNITION
=======================================================================

5.1 Silhouette-first understanding

Silhouette is the primary structural foundation for character
recognition and reconstruction. Geometric primitives are useful as
temporary scaffolding, but they must not define the final design.

The system must analyze: - outer contour; - negative spaces; -
head-to-body ratio; - shoulder, torso, pelvis, limb, and footwear
proportions; - posture and weight distribution; - distinctive outline
features; - overlapping and occluded shapes; - contour changes caused by
clothing and equipment.

A gas-mask-wearing helmeted character is an example of why this matters:
if the system learns the silhouette, proportions, and relationships
between the helmet, head, mask, shoulders, torso, and clothing, it can
generalize the same construction logic to other character designs. Do
not overfit to one example.

5.2 Semantic part decomposition

Detect and classify visible parts independently where possible: - head
and face; - hair or head covering; - helmet and helmet attachments; -
mask/respiratory face covering; - neck and collar; - torso garment; -
outerwear, vest, coat, jacket, or armor-like clothing; - sleeves,
gloves, belts, straps, pouches, and fasteners; - trousers, knee areas,
boots, and footwear; - decorative objects, insignia, and accessories.

These are visual categories for asset recognition and character
construction. The system must identify what is actually visible rather
than assume a generic regional or national design.

5.3 Independent component objects and physics

The character body and wearable components must be separable
assets/entities when appropriate. Clothing and accessories should have
their own: - geometry or 2D layers; - materials/textures; - attachment
points; - deformation behavior; - collision/physics configuration where
needed; - animation constraints; - visibility and customization
controls.

Examples: - a head covering is not fused permanently into the head
mesh; - a face covering is a distinct component attached to the head; -
a coat or jacket is separate from the underlying body; - straps and
loose accessories may require their own secondary motion; - cloth may
use skeletal deformation, cloth simulation, or authored motion depending
on platform and quality requirements.

Do not simulate everything. Use the lightest technically appropriate
method while preserving the intended visual result. Keep stable
attachment points and avoid clipping or floating.

5.4 Occlusion and incomplete references

If only the face or a small portion of a character is visible: -
identify what is genuinely observable; - record unknown regions
explicitly; - estimate missing anatomy and clothing as hypotheses, not
facts; - use user-approved references or researched visual references
for plausible construction; - preserve visible facial identity and known
design cues; - create a coherent full-body completion with uncertainty
labels; - never invent a specific unseen uniform, insignia, color, or
accessory and present it as observed fact.

The system may search for visual references to anatomy, garment
construction, period clothing, materials, or design families. It must
not identify a real person or search for real-person identity matches
based on a face. Use non-identifying anatomical/design references and
user-authorized visual references instead.

5.5 Clothing inference and color preservation

When only part of the clothing is visible: - segment the visible
garment; - identify garment type, cut, collar, seams, closures,
layering, fabric behavior, and construction; - preserve the observed
color and value relationships; - do not replace the garment with a
different color merely because search results show a more common
variant; - search for matching construction first, then evaluate
compatible complete outfits; - keep inferred components visibly marked
as inferred in the internal profile; - offer alternatives when evidence
is ambiguous.

Do not infer a whole outfit from one generic keyword. Use multiple
visual attributes and corroborating references.

5.6 Robust recognition across styles and image quality

Recognition must work across: - realistic, stylized, painterly, cartoon,
low-poly, hand-drawn, and pixel-art references; - low resolution and
compression; - unusual palettes and lighting; - partial occlusion; -
unusual camera angles; - non-photographic artwork.

Do not assume an object is absent because it is stylized or pixelated.
Combine semantic detection, visual embeddings, segmentation,
edge/silhouette analysis, OCR where relevant, and human/user
confirmation for uncertain results.

=======================================================================
6. WEB RESEARCH AND MULTILINGUAL RETRIEVAL
=======================================================================

6.1 Search intent must preserve the user’s language

The web research layer must detect the language of the user’s actual
request and search in that language first. If the request is in Spanish,
run Spanish queries. If it is in English, run English queries. Do not
automatically translate every query into English.

Then, when useful, run additional searches in other languages as
separate retrieval passes. Different languages expose different
terminology, archives, regional sources, and results. A Spanish search
for an animal, garment, historical event, or object may return different
material from an English or Serbian search.

Do not mix translated queries into one indistinguishable search.
Record: - original user phrase; - detected language; - exact query
sent; - query language; - source language; - result relevance; -
date/access date; - whether the result is primary, institutional,
specialist, commercial, or community material.

6.2 Search by concept and attributes, not only literal nouns

Expand the user’s phrase into technically useful search concepts while
preserving the original meaning. For example, a request about a
particular coat should search garment construction, period, cut,
closure, fabric, silhouette, and regional terminology, not just “coat”.

Use: - synonyms and domain terminology; - local and historical
terminology; - alternate spellings; - transliterations where relevant; -
regional language variants; - image search when visual evidence is
needed; - text search for documentation, provenance, and technical
details.

6.3 Search quality and verification

Build a retrieval pipeline that: - uses more than one query formulation
when necessary; - ranks results by semantic and visual relevance; -
checks whether images actually show the requested item; - detects
duplicates and irrelevant near-matches; - records source URLs and
licensing/provenance; - distinguishes evidence from speculation; -
allows the user to reject a match; - does not silently train on web
images.

Search should be able to answer: “Does this source show the same
object/construction/detail the user means?” rather than merely “Does
this page contain the same word?”

6.4 Search result categories

Separate: A. Visual reference: appearance, shape, construction, color,
material. B. Technical reference: how something is modeled, textured,
rigged, drawn, or animated. C. Historical/contextual reference: period,
region, terminology, provenance. D. Engine/tool documentation: APIs,
import behavior, renderer capabilities, licenses.

Use authoritative documentation for technical claims. Prefer primary
sources, official repositories, project documentation, academic
publications, museums, archives, and specialist references. Treat
marketplace listings and social posts as weak evidence unless
independently corroborated.

6.5 Search safety and licensing

Respect website terms, robots restrictions, model and dataset licenses,
copyright, and attribution requirements. Do not scrape private or
access-controlled material. Do not treat publicly viewable content as
automatically reusable for training or redistribution. Keep a source
manifest and license audit for every external asset or model.

=======================================================================
7. TECHNICAL VOCABULARY: STYLE LEARNING AND ART-DIRECTION MATCHING
=======================================================================

This vocabulary is intended to make implementation requirements precise.
Choose operations according to the medium; do not apply every technique
indiscriminately.

7.1 3D style analysis and reconstruction

-   shape language analysis;
-   silhouette matching;
-   proportion landmarks;
-   contour curvature;
-   surface-frequency analysis;
-   sculptural form hierarchy;
-   topology and edge-flow analysis;
-   UV layout and texel-density analysis;
-   material parameter extraction;
-   normal/roughness response analysis;
-   lighting decomposition;
-   color-space and value-range analysis;
-   high-poly detail capture;
-   texture baking;
-   shader graph reconstruction;
-   camera matching and perspective calibration.

7.2 2D style analysis and reconstruction

-   line-weight distribution;
-   stroke taper and pressure profile;
-   brush-tip and brush-engine characteristics;
-   edge hardness/softness;
-   contour continuity;
-   line economy;
-   shape simplification;
-   negative-space analysis;
-   palette extraction and palette constraints;
-   value grouping;
-   cel shading, painterly shading, gradient shading, or textured
    shading classification;
-   hatch/crosshatch and mark-making analysis;
-   layer separation;
-   alpha/mask analysis;
-   pixel-cluster analysis;
-   pixel-grid alignment;
-   nearest-neighbor scaling;
-   anti-aliasing policy;
-   sprite-sheet and frame consistency.

7.3 Hybrid 3D+2D style analysis

-   camera-space linework;
-   world-space versus screen-space marks;
-   projected texture painting;
-   render-pass compositing;
-   depth-aware overlays;
-   normal-aware line placement;
-   silhouette paintover;
-   hand-authored highlights and shadow shapes;
-   temporal stabilization of drawn overlays;
-   frame-to-frame contour consistency.

7.4 Brush and stroke learning

A brush is not merely a label. Where the source application exposes
settings, record: - tip shape; - size distribution; - spacing; -
angle; - rotation; - pressure response; - opacity response; - flow; -
hardness; - texture/grain; - scatter; - stabilization/smoothing; -
blending behavior; - color dynamics.

When settings cannot be recovered, infer a reproducible approximation
and label it as estimated. Do not claim to have recovered the exact
original brush from pixels alone.

=======================================================================
8. TECHNICAL VOCABULARY: REALISM, MATERIALS AND SURFACE QUALITY
=======================================================================

Avoid vague instructions such as “make it more realistic”. Translate
them into explicit material, geometry, lighting, and image-quality
operations.

8.1 PBR material properties

Use physically based material workflows where appropriate: - base
color/albedo; - roughness; - metallic; - normal; -
height/displacement; - ambient occlusion; - emissive; -
opacity/transmission; - subsurface scattering; - clearcoat; - sheen; -
anisotropy.

Do not set metallic values indiscriminately. Most skin, cloth, leather,
wood, and many painted surfaces are non-metallic. Use measured or
reference-driven material response.

8.2 Skin quality

For clean, naturally hydrated-looking skin, use restrained, coherent
material response: - subtle roughness variation; - appropriate specular
response; - soft subsurface scattering where supported; - controlled
micro-normal detail; - subtle color variation; - localized highlights; -
careful exposure and key/fill lighting; - avoid oily over-shine, plastic
smoothness, excessive pores, or exaggerated wetness.

The target is healthy, believable surface response, not an exaggerated
glossy effect. The Resident Evil Requiem example describes the desired
direction: slightly hydrated skin highlights while the overall
appearance remains clean and controlled. Treat this as a visual target
description, not a request to copy proprietary assets.

8.3 Fabric and clothing

Use material-specific response: - weave and fiber-scale normal detail; -
roughness variation; - seam and stitch geometry or texture; - folds
driven by garment construction and pose; - thickness at hems and
openings; - layered fabric behavior; - dirt/wear only where justified by
the art direction; - anisotropic response only for suitable materials.

8.4 Hard surfaces and equipment

Use: - bevels that catch highlights; - correct edge radii; -
material-specific roughness; - normal and curvature detail; - controlled
wear masks; - seams, fasteners, and attachment geometry; - realistic
thickness and construction; - physically plausible response to lighting.

Do not add random scratches, dirt, or noise as a substitute for material
understanding.

8.5 Lighting and rendering

Use explicit controls: - key/fill/rim light relationships; - light size
and softness; - exposure and white balance; - shadow bias and contact
shadow behavior; - ambient illumination; - environment lighting; -
volumetric effects when supported and justified; - tone mapping and
color management; - depth of field and motion blur only when
intentional.

Keep lighting changes separate from material changes during diagnosis. A
material should not be rewritten to compensate for incorrect exposure or
lighting.

=======================================================================
9. TOOLING AND RESEARCH CANDIDATES
=======================================================================

Claude must verify current versions, maintenance status, hardware
requirements, platform support, model/checkpoint licenses, and
dependency compatibility before adopting any tool. The list below is a
candidate toolbox, not an instruction to install everything. Prefer
modular components, small proof-of-concept tests, and on-demand
installation. Do not download large model weights before auditing the
actual hardware and storage budget.

9.1 Core production applications

BLENDER Use for 3D modeling, sculpting, retopology, UVs, texture
painting, PBR materials, rigging, animation, and rendering. Official
documentation: https://docs.blender.org/manual/en/latest/

GODOT ENGINE Use as the project engine, integration layer, animation
playback system, runtime, and renderer. Official documentation:
https://docs.godotengine.org/en/stable/

KRITA Use for raster painting and frame-by-frame animation, including
timeline and onion-skin workflows: https://krita.org/
https://docs.krita.org/en/user_manual/animation.html

PIXELORAMA Use for pixel-art authoring and frame-by-frame sprite
animation, palette control, layers, and sprite-sheet export:
https://pixelorama.org/ https://github.com/Orama-Interactive/Pixelorama

ASEPRITE Optional specialist pixel-art editor. Verify current license
and distribution terms before integration: https://www.aseprite.org/

9.2 Visual understanding and segmentation

SEGMENT ANYTHING 2 (SAM 2) Candidate for promptable image/video
segmentation and object-mask extraction. It can support part separation
and temporal mask propagation, but it does not by itself understand
garment identity or reconstruct a character.
https://github.com/facebookresearch/sam2
https://github.com/Segment-Anything/segment-anything-2

GROUNDING DINO Candidate for open-set, text-conditioned object
detection. Useful for locating requested semantic concepts before
segmentation. Verify model and code license separately.
https://github.com/IDEA-Research/GroundingDINO

FLORENCE-2 Candidate vision-language model for captioning, detection,
and segmentation-related tasks through Transformers. Test whether it
recognizes the target’s art styles and small/occluded details.
https://huggingface.co/docs/transformers/main/model_doc/florence2
https://huggingface.co/microsoft/Florence-2-base

DINOV2 Candidate visual-feature backbone for image similarity,
retrieval, clustering, and visual correspondence. It is not a complete
object recognizer by itself. The official repository lists Apache 2.0
for code and model weights; still audit any dependent component.
https://github.com/facebookresearch/dinov2

OPEN-CV Candidate toolkit for image transforms, contour analysis,
feature matching, registration, masks, geometric measurements, and image
comparison: https://opencv.org/ https://docs.opencv.org/

9.3 Pose, anatomy, and motion analysis

MMPose / RTMPose Candidate pose-estimation framework for detecting body
keypoints and evaluating pose consistency. Check the exact
model/configuration license and dependencies before commercial use:
https://github.com/open-mmlab/mmpose

Use pose estimation as a structural aid, not as a replacement for
anatomy review. Stylized characters, unusual proportions, clothing, and
occlusion can confuse human-pose models.

Blender Rigify Candidate for generating and managing rigs inside
Blender. It is a rigging aid, not an automatic guarantee of correct
topology, skin weights, or animation:
https://docs.blender.org/manual/en/latest/

9.4 Workflow orchestration

COMFYUI Optional node-based orchestration environment for visual
processing workflows and integrations. It must not be used to generate
images that are then fed back as style-training references. Use it only
for permitted, explicitly defined processing steps, and audit its
GPL-3.0 license and every custom node/model dependency:
https://github.com/Comfy-Org/ComfyUI

HUGGING FACE TRANSFORMERS Candidate framework for running compatible
vision models and model processors:
https://github.com/huggingface/transformers
https://huggingface.co/docs/transformers/

PYTORCH Candidate tensor and model-inference framework:
https://pytorch.org/ https://github.com/pytorch/pytorch

9.5 Asset and project validation

Use Git and GitHub for versioning source assets, code, profiles,
manifests, and tests. Do not commit huge model weights or generated
caches blindly. Use Git LFS or a suitable artifact store only after
evaluating storage, quotas, costs, and repository policy.

Recommended repository structure (adapt to existing project; do not
duplicate an established structure unnecessarily):

/visual-learning/ /references/user-originals/
/references/web-research-manifest/ /profiles/style/
/profiles/characters/ /analysis/masks/ /analysis/landmarks/
/analysis/reports/ /assets/2d/ /assets/3d/ /assets/hybrid/ /animations/
/materials/ /tests/fixtures-user-provided/ /tests/comparisons/
/tests/reports/ /docs/ /logs/

Every external tool/model must have a TOOL_MANIFEST entry: - name and
official URL; - version/commit; - license of code; - license of
weights/checkpoints; - license of datasets if used; - runtime/dependency
versions; - hardware and memory requirements; - input/output formats; -
purpose in this pipeline; - known limitations; - installation status; -
test status.

=======================================================================
10. IMPLEMENTATION ARCHITECTURE
=======================================================================

Build the system as modular services with stable input/output contracts.
Avoid a single opaque prompt that performs every operation.

Suggested modules: - RequestParser: extracts requested medium, style,
character, pose, camera, clothing, environment, output format, and
language. - ReferenceIngestor: validates and hashes user-provided
images. - WebResearchService: performs multilingual retrieval and source
auditing. - VisionAnalyzer: generates captions, object proposals, visual
embeddings, and attribute observations. - SegmentationService: creates
masks and part-level regions. - SilhouetteAnalyzer: analyzes contours,
negative space, proportions, and landmarks. - StyleProfiler: builds and
versions STYLE_PROFILE. - CharacterProfiler: builds and versions
CHARACTER_PROFILE. - GarmentAnalyzer: separates visible garments and
records construction/color evidence. - ReconstructionPlanner: decides
which parts can be reconstructed directly and which require inference. -
AssetBuilder2D: creates editable 2D layers, frames, paths, and pixel
assets. - AssetBuilder3D: creates geometry, UVs, materials, rigs, and
animation sources. - HybridCompositor: combines 3D renders with 2D
authored layers. - AnimationPlanner: selects frame-by-frame, rigged, 3D,
or hybrid animation. - ConsistencyValidator: checks identity, style,
silhouette, color, temporal stability, and attachment behavior. -
GodotIntegration: imports and tests assets in the active Godot
project. - ReportWriter: produces deliverables, provenance, deviations,
and test reports.

Each module must expose: - validated inputs; - structured outputs; -
confidence/uncertainty fields; - logs; - errors and recovery behavior; -
version information; - unit/integration tests.

Use explicit schemas (JSON or typed data structures) for STYLE_PROFILE,
CHARACTER_PROFILE, GARMENT_PROFILE, TOOL_MANIFEST, and TEST_REPORT.
Validate schemas before consuming data.

=======================================================================
11. QUALITY ASSURANCE, EXPERIMENTS AND CONTINUOUS VERIFICATION
=======================================================================

Claude must not merely implement code and assume it works. It must
design experiments, run them, inspect outputs, and correct failures.

11.1 Required test loop

PLAN -> IMPLEMENT -> RUN -> INSPECT -> MEASURE -> COMPARE -> DIAGNOSE ->
CORRECT -> REGRESS -> DOCUMENT.

11.2 Visual tests

For every supported mode, test: - silhouette readability at thumbnail
size; - proportion and landmark consistency; - contour stability; -
palette and value grouping; - material separation; - texture scale; - UV
artifacts; - clipping and intersections; - lighting response; - camera
changes; - animation continuity; - frame-to-frame identity stability; -
export/import correctness in Godot.

11.3 Quantitative comparisons

Use metrics as evidence, not as the sole definition of artistic
quality: - silhouette intersection-over-union (IoU); - landmark distance
normalized by character height; - edge-map similarity; - color histogram
and perceptual color difference; - structural similarity (SSIM) where
appropriate; - perceptual embedding similarity; - mask overlap; -
temporal optical-flow consistency; - frame-difference inspection; -
pixel-exact comparison for pixel-art tasks when exact reproduction is
required.

Set tolerances per task and medium. Do not apply one threshold to every
style.

11.4 Human review

The user remains the final authority on whether the result matches the
intended style and character. Present: - reference; - reconstruction; -
overlay/difference view; - identified mismatches; - uncertain inferred
regions; - proposed correction; - source files.

Do not hide failed attempts. Keep useful experiments and explain why a
method was rejected.

11.5 Regression suite

After any change to segmentation, style learning, character learning,
drawing, rigging, material generation, or animation, rerun the relevant
tests against the three user-provided images. Ensure improvements in one
area do not damage another.

11.6 No fake validation

A successful script exit is not proof of visual correctness. A generated
preview is not proof of a reusable asset. A skeleton moving a static
drawing is not proof of good frame-by-frame animation. A prompt stored
in a file is not proof of style learning. Verify the actual outputs and
source structures.

=======================================================================
12. PERFORMANCE, STORAGE AND RESOURCE MANAGEMENT
=======================================================================

Before installing models or downloading weights: - inspect CPU, GPU,
VRAM, RAM, disk space, operating system, and available acceleration; -
estimate model and cache sizes; - distinguish inference memory from
training/fine-tuning memory; - check whether cloud inference is
available and what data would leave the device; - select the smallest
model that passes the quality test; - load models on demand and unload
them when finished; - avoid redundant copies of large checkpoints; -
cache derived analysis artifacts only when they are reproducible and
versioned; - never mistake a model’s published minimum requirement for a
guarantee of acceptable speed.

Do not assume the user has a desktop workstation. Keep the architecture
remote/cloud-compatible where possible, and avoid requiring local
installation of large models without explicit approval. The pipeline
should be able to orchestrate remote services or GitHub-based jobs where
available, while preserving user control over private references.

=======================================================================
13. DATA, PRIVACY, COPYRIGHT AND MODEL GOVERNANCE
=======================================================================

-   User-provided reference images are private project inputs. Do not
    publish them or use them for unrelated training.
-   Preserve originals and record hashes.
-   Ask before sending private images to third-party hosted inference
    services.
-   Do not silently upload references to public repositories, issue
    trackers, demos, or datasets.
-   Keep a provenance record for all external visual references.
-   Verify licenses for code, model weights, checkpoints, datasets,
    custom nodes, brushes, fonts, and textures independently.
-   A repository’s code license does not automatically cover its model
    weights or datasets.
-   Do not train or fine-tune on web images merely because they are
    searchable.
-   Do not redistribute copyrighted reference images or extracted source
    assets without authorization.
-   Prefer original assets, user-owned assets, permissively licensed
    resources, or references used only within the permitted scope.

=======================================================================
14. ACCEPTANCE CRITERIA
=======================================================================

The upgrade is not complete until the following are true:

ENGINE [ ] No arbitrary low-quality cap has been imposed on Godot. [ ]
Renderer selection and target profiles are explicit and tested. [ ]
Authoring quality is separated from runtime performance budgets. [ ]
Performance changes are based on profiling, not assumptions.

3D / 2D / HYBRID [ ] The pipeline supports independent 3D, 2D, and
hybrid workflows. [ ] 2D frame-by-frame animation is supported and is
not replaced by an automatic skeleton. [ ] 2D rigs are optional and used
only when appropriate. [ ] 3D and hybrid animation preserve camera,
motion, and attachment consistency. [ ] Materials, texture work, and
brushwork are treated as separate authoring disciplines.

STYLE AND CHARACTER LEARNING [ ] Style learning and character identity
learning are separate modes. [ ] Profiles are structured, versioned,
editable, and reusable. [ ] The system preserves source data required
for reproducibility. [ ] It can perform controlled generalization
without collapsing into generic geometry. [ ] It reports uncertainty
instead of inventing invisible details.

OBJECT AND CLOTHING RECOGNITION [ ] Silhouette and negative space are
first-class signals. [ ] Objects and clothing components can be
segmented and represented independently. [ ] Inferred body/clothing
regions are distinguished from observed regions. [ ] Observed colors and
design cues are preserved. [ ] Recognition is tested on stylized,
pixelated, low-resolution, and partially occluded references.

WEB RESEARCH [ ] Search language follows the user’s language first. [ ]
Additional language searches are separate and traceable. [ ] Search
results are checked for actual visual relevance. [ ] Source provenance
and licensing are recorded. [ ] Web images never silently enter the
style-training set.

THREE-IMAGE TEST [ ] Image 1 reconstruction and comparison report
completed. [ ] Image 2 controlled generalization test completed. [ ]
Image 3 short animation and moving-camera test completed. [ ] All
outputs use only the three user-supplied images as visual
training/reference inputs. [ ] No AI-generated test image has been fed
back into the learning process.

QUALITY AND DELIVERY [ ] Automated tests and visual inspections are
documented. [ ] Failed experiments and limitations are recorded. [ ]
Godot import/export and runtime tests pass. [ ] Editable source assets
and profiles are delivered. [ ] No publishing or external sharing
occurred without explicit permission.

=======================================================================
15. EXECUTION INSTRUCTIONS FOR CLAUDE
=======================================================================

Start by auditing the existing repository, project architecture, Godot
version, installed tools, and current implementation. Do not rebuild
working systems without a reason.

Then: 1. Produce an implementation gap report mapped to this
specification. 2. Identify dependencies and verify official
documentation, maintenance, platform support, hardware requirements, and
licenses. 3. Propose a staged implementation plan with priorities and
estimated effort. 4. Implement the highest-value missing capabilities
without breaking existing workflows. 5. Build the structured profiles
and modular service interfaces. 6. Implement multilingual web research
and source manifests. 7. Implement silhouette-first recognition and part
segmentation. 8. Implement separate style-learning and
character-learning workflows. 9. Implement the 3D, 2D, and hybrid
production paths. 10. Run the three-image acceptance test using the
images supplied by the user in the accompanying message. 11. Perform
repeated experiments and visual comparisons. Do not stop after the first
plausible output. 12. Deliver the three requested outputs, editable
source assets, profiles, reports, and a list of remaining limitations.

Do not assume that every candidate tool must be installed. Select only
tools that solve a demonstrated gap. Do not download large checkpoints
before the hardware audit. Do not use generated images as references or
training material. Do not make irreversible changes without a backup and
a clear reason.

When a capability is technically impossible, distinguish: - impossible
with the current model; - possible with another model/tool; - possible
with additional user-provided views; - possible but too expensive for
the current hardware; - possible through cloud execution with
privacy/cost implications.

Never silently replace a requested high-quality workflow with a quick
approximation. If time, compute, or missing references prevent
completion, preserve the work, state what remains, and resume from the
last checkpoint.

END OF SPECIFICATION
