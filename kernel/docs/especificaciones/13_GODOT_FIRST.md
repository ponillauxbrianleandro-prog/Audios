document:
document:
GODOT-FIRST VISUAL DEVELOPMENT DIRECTIVE
Strict implementation, reference fidelity, asset quality, verification, and continuous improvement
Version: 1.0

======================================================================
1. PURPOSE AND NON-NEGOTIABLE DEVELOPMENT PRINCIPLE
======================================================================

This document is an operating directive for the AI development agent responsible for improving and using our existing Godot application and its existing game-generation systems.

The objective is not to produce a quick prototype that merely resembles the requested game at a distance. The objective is to reproduce the visual language, asset quality, presentation, and behavior demonstrated by the supplied references as faithfully as the available evidence allows, then improve the application itself so that this quality becomes repeatable.

The application must be the actual production environment. Godot must be used as the real engine, not merely mentioned in a report, used as a superficial wrapper, or replaced by a separate game-generation feature. Do not use an external AI game designer, a built-in game-generation service, a general-purpose image-generation service, or any other shortcut to create a finished-looking result and then present it as though it had been built and verified inside our application.

Use the existing application, its actual Godot project, its established systems, and the tools explicitly authorized for this project. If the application is missing a capability, improve the application or add a properly integrated capability. Do not silently bypass the application.

The agent must distinguish between:
- A real technical constraint imposed by the engine, hardware, file format, available data, or a verified tool limitation.
- An unnecessary restriction introduced by the agent's own assumptions, simplified implementation, arbitrary quality threshold, or decision to avoid difficult work.

Do not invent or impose the second kind. A difficult task is not permission to simplify the visual target. A missing capability is a reason to investigate, implement, integrate, test, or document the actual blocker. It is not a reason to quietly replace the requested result with primitive placeholders.

Never claim that a feature is complete merely because a scene loads, a character moves, or a prototype is playable. Functional correctness and visual fidelity are separate acceptance criteria. Both must be tested.

======================================================================
2. ABSOLUTE WORKFLOW RULES
======================================================================

2.1 Godot is the production engine

- Open, edit, run, and test the actual Godot project.
- Use the Godot scene system, nodes, resources, scripts, animation systems, materials, shaders, import pipeline, and rendering features where appropriate.
- Preserve and extend the project's existing architecture rather than constructing a parallel mock-up.
- Verify the Godot project files and runtime behavior. Provide evidence such as scene paths, resource paths, scripts, screenshots, logs, and reproducible test steps.
- Do not represent a screenshot, mock-up, HTML canvas, generated preview, or external game-builder output as proof that the Godot project produced it.
- If a requested feature is not implemented in Godot, mark it as not implemented. Do not disguise a substitute as the requested system.

2.2 Do not use forbidden generation shortcuts

For this project, do not use Claude's separate game-generation system, external AI game designers, image-generation models, text-to-image services, or systems such as Local Dream and similar generative image pipelines to create the game's final art assets. Do not generate an image elsewhere and pass it off as artwork authored by the application's painting workflow.

The intended asset workflow is deliberate creation from scratch using painting and drawing operations, procedural tools that are genuinely part of the application, authored geometry, shaders, materials, and the project's own systems. The application should provide an IbisPaint-like authoring capability where the agent can create and edit artwork through actual brush strokes, layers, masks, selections, fills, paths, texture painting, and other inspectable operations.

This restriction does not prohibit ordinary deterministic code, mathematical geometry, procedural modeling, shader programming, or non-generative image processing. It prohibits substituting an external generative image/game system for the required authoring workflow.

Do not claim that an asset was painted from scratch unless the source files and authoring process support that claim.

2.3 Never use primitive geometry as the final character design

Primitive shapes may be used internally as temporary blockout guides, collision shapes, rig controls, measurement aids, or construction references. They must not become the final visible character design unless the supplied reference explicitly depicts that kind of stylization.

Do not build a character by simply assembling:
- Cylinders for arms, legs, neck, torso, fingers, hair, or other organic forms.
- Spheres or circles as finished heads, joints, eyes, or body parts.
- Cones, pyramids, triangles, cubes, capsules, or other primitives as visible substitutes for designed anatomy, hair, clothing, or facial features.
- Repeated geometric chunks that create a mannequin, toy, low-detail placeholder, or generic game-avatar appearance.

This is not a ban on polygons as a mathematical representation. All real-time 3D meshes are ultimately represented by vertices, edges, and faces. The requirement is that the visible result must be authored as a deliberate, reference-matched surface and silhouette, not as an obvious pile of primitive shapes.

Likewise, 2D artwork must not be reduced to a few circles, triangles, and flat color regions when the reference requires nuanced contours, painted form, texture, lighting, or detail.

2.4 No flat-color escape route

Do not replace complex materials with a single flat color when the reference calls for surface variation. Do not remove texture, brushwork, shading, material response, subtle color variation, edge treatment, or environmental interaction to make implementation easier.

Flat colors can be legitimate components of a particular art style. They are not acceptable as an automatic simplification or as a substitute for the supplied visual reference.

2.5 No silent reduction of requested systems

Do not install or integrate a reduced, mocked, placeholder, restricted, or deliberately weakened version of a requested tool or subsystem while claiming that the full system is present.

For every requested component:
- Identify the exact intended capability.
- Check the installed version and its actual features.
- Integrate the real component or explain precisely what is missing.
- Test the capability in the real project.
- Remove artificial restrictions introduced by the implementation.
- Preserve compatibility and document genuine constraints.

Do not remove safeguards that protect data, project integrity, user authorization, or system security. “No self-imposed limitations” does not mean bypassing security, permissions, licensing, or hardware realities.

======================================================================
3. THREE VISUAL PRODUCTION MODES
======================================================================

The application must support three distinct production modes. They are not quality tiers. Each mode must be capable of high visual fidelity, and the chosen mode must be selected according to the reference and the intended visual construction.

A. 2D

Use authored 2D artwork, layered painting, hand-shaped silhouettes, detailed textures, normal maps where appropriate, lighting, particles, compositing, parallax, and animation. The quality must not be capped at simple sprites or flat vector-like shapes.

B. 3D

Use authored 3D meshes, deliberate topology, sculpted or carefully modeled forms, UVs, materials, texture maps, rigging, skinning, animation, lighting, and rendering features supported by the selected Godot renderer. The quality must not be capped at primitive assemblies.

C. 3D WITH 2D

Combine 3D environments, models, lighting, depth, and camera systems with 2D painted characters, effects, textures, interface elements, or composited artwork. The combination must be intentional and visually coherent. It must not become an excuse to use crude 3D placeholders or flat 2D cut-outs where the reference requires richer construction.

Do not assume that one mode is inherently less capable than another. Each has different production methods and strengths. The reference determines the method.

======================================================================
4. SILHOUETTE-FIRST CHARACTER CONSTRUCTION
======================================================================

Character construction must begin with silhouette design, not with a stack of primitive shapes.

Stage 1: Outer silhouette

Create a clean, readable outer silhouette that matches the reference's overall proportions, posture, contour, gesture, and distinctive shape language. Treat it as a filled shadow or mask representing the complete character.

The silhouette is a boundary guide. It establishes where the character exists and where the artwork must not spill. Use it to check readability at multiple scales and against contrasting backgrounds.

Stage 2: Internal form and region silhouettes

Create a second level of shape definition inside the outer boundary. Separate the major anatomical and design regions with deliberate contours: head, hair masses, face, neck, torso, clothing, arms, hands, legs, footwear, accessories, and any reference-specific elements.

These internal shapes must be designed as actual forms, not replaced with cylinders, circles, triangles, or generic primitives. They define the character's structure, overlap, volume, and visual identity.

Stage 3: Volume, planes, and anatomy

Establish the major planes and transitions of each form. Use contour design, value grouping, controlled shading, sculpting, mesh topology, painted gradients, normal information, and material response as appropriate to the production mode.

Stage 4: Surface and detail

Add facial features, hair strands or locks, fabric construction, seams, folds, skin variation, material texture, highlights, shadows, and small identifying details. Every detail must respect the underlying silhouette and form.

Stage 5: Reference comparison and correction

Compare the result with the reference repeatedly. Check the outer silhouette, internal region shapes, proportions, pose, face, hair, clothing, material appearance, lighting, and color relationships separately. Correct deviations before adding more detail.

The outer silhouette alone is not a completed character. A recognizable outline with inaccurate anatomy, generic hair, poor facial features, incorrect clothing, or crude materials is a failed result.

======================================================================
5. 2D PAINTING AND TEXTURE AUTHORING
======================================================================

The application should expose a genuine painting workflow rather than simulate painting with a few primitive shapes.

Required or desirable capabilities include:
- Brush engine with configurable size, opacity, flow, spacing, hardness, angle, rotation, scatter, texture, and pressure response when supported by the input device.
- Multiple brush tips and stamp shapes, including custom authored tips.
- Layer stack with ordering, visibility, opacity, blend modes, grouping, clipping, and locking.
- Alpha lock, clipping masks, layer masks, selections, and non-destructive masks.
- Freehand strokes, Bézier paths, polygonal selections, lasso tools, transforms, warping, and controlled deformation.
- Color picking, palettes, gradients, gradient maps, and local color adjustments.
- Smudge, blur, sharpen, dodge, burn, eraser, and other deterministic paint-editing tools.
- Texture brushes, procedural noise, grain, paper/canvas simulation, and material-specific brush presets.
- UV texture painting and 3D texture projection where supported.
- Normal-map painting or generation from authored height information.
- Height, roughness, metallic, ambient-occlusion, emission, and other material-map authoring.
- Symmetry guides, perspective guides, rulers, grids, and reference overlays.
- Undo/redo history and non-destructive editing.
- Export to lossless formats and engine-ready texture formats.
- Reproducible source files so that the artwork remains editable.

Do not merely imitate the appearance of brushwork with random noise. Brushwork must have intentional direction, scale, edge behavior, layering, and relationship to form.

Texture detail must be appropriate to the material. Skin, hair, cloth, leather, painted metal, bare metal, wood, stone, glass, soil, foliage, and water should not all share the same generic noise overlay.

======================================================================
6. 3D MODELING, TOPOLOGY, AND CHARACTER SURFACES
======================================================================

The 3D workflow must create intentional, deformable, reference-driven models.

Modeling and surface terminology:
- Silhouette modeling: shaping the outer contour as a primary design constraint.
- Primary, secondary, and tertiary forms: large masses, medium structural forms, and fine detail.
- Form language: consistent contour, proportion, curvature, and shape relationships.
- Edge flow: arranging mesh edges to support form and deformation.
- Quad topology: using four-sided faces where useful for predictable deformation and subdivision.
- Retopology: rebuilding a mesh with cleaner topology while preserving the intended surface.
- Subdivision surfaces: smoothing and refining a mesh through subdivision.
- Beveling: controlled edge rounding to catch light and avoid unnaturally sharp edges.
- Crease control: preserving selected sharper transitions in subdivided surfaces.
- Normal control: managing surface normals for correct shading.
- Weighted normals: improving shading on suitable hard-surface meshes.
- Tangent space: the coordinate basis used by tangent-space normal maps.
- UV unwrapping: mapping 3D surfaces into 2D texture coordinates.
- Texel density: maintaining consistent texture resolution across surfaces.
- UV packing: arranging UV islands efficiently.
- Seams and padding: preventing visible texture discontinuities and mipmap bleeding.
- Sculpting: shaping organic forms through surface-based tools.
- Multiresolution sculpting: retaining multiple levels of surface detail.
- Displacement mapping: changing apparent or actual surface shape using height information, depending on implementation.
- Parallax mapping: creating a view-dependent depth illusion from a height map.
- Skinning: deforming a mesh using a skeleton.
- Rigging: building the control structure for animation.
- Weight painting: defining how strongly bones influence vertices.
- Blend shapes / morph targets: storing alternate vertex positions for facial or body deformation.
- Corrective shape keys: compensating for undesirable deformations during complex poses.
- Joint deformation: preserving believable forms around shoulders, elbows, wrists, hips, knees, and other joints.
- Deformation testing: checking the mesh through representative animation poses.

Organic characters require deliberate anatomy and contour. Do not make the hair from cylinders or triangles merely because they are easy to generate. Hair should be constructed using a method suited to the reference: sculpted masses, custom mesh clumps, curves, cards, layered painted shapes, strand systems, or combinations. The final result must reproduce the reference's hair silhouette, flow, volume, and detail.

Faces require their own construction and review process. Do not use a generic circular head with default eyes and a mouth. Match the reference's head shape, jaw, cheeks, brow, eyelids, eye spacing, nose, lips, expression, and age-appropriate proportions. For stylized or historically specific characters, preserve the exact visual language rather than imposing a generic beauty template.

======================================================================
7. RIGGING AND ANIMATION
======================================================================

Use proper rigs when animation requires them.

Relevant terms and capabilities:
- Rigged 3D mesh: a mesh bound to a skeleton or hierarchy of controls.
- Skeleton hierarchy: parent-child relationships between bones.
- Bone attachments: attaching objects to appropriate bones.
- IK (inverse kinematics): solving joint positions from an end-effector target.
- FK (forward kinematics): posing joints through hierarchical rotations.
- Skinning weights: vertex influence from bones.
- Animation retargeting: transferring animation between compatible rigs.
- Blend trees: combining animations based on parameters.
- State machines: controlling animation transitions.
- Animation blending: interpolating between animation clips.
- Root motion: extracting or applying character displacement from animation.
- Motion matching: selecting motion data based on pose and movement context, if the project has suitable data and implementation.
- Procedural animation: deterministic runtime movement driven by rules or simulation.
- Secondary motion: follow-through and overlapping movement.
- Inertialization: smoothing transitions between animation states.
- Foot locking: reducing foot sliding during planted contact.
- Pose correction: adjusting deformation in difficult poses.
- Facial rigging: controlling facial expression through bones, blend shapes, or layered 2D controls.
- Lip synchronization: matching mouth movement to audio when required.
- Sprite rigging: deforming 2D artwork through bones or mesh controls.
- 2D cutout animation: animating separated artwork parts while preserving painted detail.
- Frame-by-frame animation: authored drawings for motion where that is the correct style.

For vehicles, a rigged mesh can allow wheels, steering, suspension, doors, and other components to move independently. Do not deform the main body incorrectly when only a wheel or suspension component should move.

Animation quality must be checked in motion, not only in a static pose. Inspect deformation, foot contact, timing, arcs, anticipation, follow-through, weight, facial expression, and transitions.

======================================================================
8. MATERIALS, TEXTURES, AND PBR
======================================================================

Use material systems that describe the actual surface instead of assigning one generic shader to everything.

Core material terminology:
- PBR (Physically Based Rendering): a material and lighting approach designed to produce consistent responses under varied illumination.
- Albedo / base color: the surface's base reflectance color, without baked lighting.
- Metallic: describes whether a surface behaves as a metal in the PBR model.
- Roughness: controls the spread and sharpness of reflected light.
- Specular response: the reflective component of a non-metallic surface, where applicable.
- Normal map: perturbs surface shading to suggest small-scale detail without necessarily changing geometry.
- Height map: stores relative surface height information.
- Displacement map: uses height information to alter geometry or apparent surface position, depending on the technique.
- Ambient occlusion (AO): approximates local occlusion in creases and contact areas.
- Emission map: defines surfaces that emit light.
- Opacity / alpha map: controls transparency or cutout coverage.
- Detail map: adds higher-frequency surface variation.
- Texture atlas: combines multiple textures into a shared layout.
- Texture array: stores multiple same-sized textures for shader selection.
- UDIM workflow: distributes large texture sets across numbered UV tiles where supported by the asset pipeline.
- Mipmapping: stores reduced-resolution texture levels for distant sampling.
- Anisotropic filtering: improves texture sampling at oblique viewing angles.
- Texture compression: reduces memory and bandwidth while preserving acceptable quality.
- Color space management: distinguishes color textures from data textures and handles sRGB/linear interpretation correctly.
- Channel packing: stores multiple material properties in separate channels of one texture.
- Triplanar mapping: projects textures from multiple axes to reduce dependence on UVs.
- Decal mapping: projects localized material details onto surfaces.
- Texture baking: transfers information such as lighting, AO, normals, or material detail into textures.
- Procedural texturing: creates deterministic material patterns through authored algorithms and parameters.
- Texture painting: directly authors texture information on a surface or UV layout.
- Material layering: combines surface layers such as paint, dirt, wear, dust, or moisture.
- Edge wear: adds physically and visually plausible wear at exposed edges.
- Grime accumulation: places dirt where it would plausibly collect.
- Microdetail: adds small-scale variation without overwhelming the main form.
- Surface breakup: prevents large surfaces from looking uniformly synthetic.
- Subsurface scattering: approximates light transport beneath translucent materials such as skin, where supported.
- Clearcoat: adds a secondary reflective coating layer.
- Transmission: models light passing through a material.
- Refraction: changes the apparent direction of light through transparent materials.
- Thin-film interference: can create angle-dependent color effects on suitable surfaces.
- Fresnel effect: changes reflectance with viewing angle.
- Parallax occlusion mapping: a more detailed view-dependent height-field technique.
- Bent-normal AO: uses bent normals to represent dominant unoccluded directions in some workflows.

Do not add PBR maps mechanically. Use maps that suit the target renderer and material. Validate texture import settings, color-space interpretation, normal-map import mode, compression, mipmaps, and filtering inside Godot.

======================================================================
9. LIGHTING, REFLECTIONS, AND RENDERING
======================================================================

Lighting must be designed as part of the art direction. It must reveal form, establish atmosphere, separate subjects from backgrounds, and support the reference's mood.

Terms to evaluate and use where appropriate:
- Direct lighting: light arriving directly from a source.
- Indirect lighting: light arriving after one or more bounces.
- Global illumination (GI): approximating or calculating indirect light across a scene.
- Baked GI / lightmaps: precomputed lighting stored in textures for suitable static scenes.
- Dynamic GI: lighting solutions updated at runtime, with renderer- and hardware-dependent costs.
- Environment lighting: illumination from the surrounding environment or sky.
- HDR environment map: high-dynamic-range environment lighting and reflections.
- IBL (Image-Based Lighting): using environment imagery to illuminate and reflect in materials.
- Reflection probes: capturing environment information for local reflections.
- Planar reflections: rendering a reflected view across a specific plane, useful for mirrors or water but potentially expensive.
- Screen-Space Reflections (SSR): approximating reflections using information visible on the screen; limited by missing off-screen data.
- Screen-space ambient occlusion (SSAO): approximating local occlusion from screen-space depth and normal information.
- Contact shadows: small shadows that reinforce contact between nearby surfaces.
- Cascaded shadow maps: distributing shadow-map resolution across camera distances.
- Shadow bias: controlling artifacts such as shadow acne and detached shadows.
- Soft shadows: broadening shadow edges to represent area-light behavior.
- Volumetric fog: fog with spatial depth and light interaction.
- God rays / crepuscular rays: visible shafts of light formed by scattering and occlusion.
- Light shafts: directional beams visible through atmosphere or particles.
- Emissive materials: surfaces that appear to emit light.
- Emissive bloom: combining emission with a post-process glow around bright areas.
- Bloom threshold: the brightness threshold controlling which pixels contribute to bloom.
- Tone mapping: converting high-dynamic-range scene values into displayable output.
- Exposure control: setting the overall brightness response.
- Auto exposure: adjusting exposure based on scene brightness, when appropriate.
- Color grading: final color and contrast shaping, often through curves or LUTs.
- LUT (look-up table): a mapping used to transform color values.
- White balance: adjusting the color temperature and tint.
- Ambient color: broad environmental color contribution.
- Light temperature: controlling the perceived warmth or coolness of a light source.
- Area lights: sources with spatial extent and softer directional behavior, depending on renderer support.
- Light cookies / gobo patterns: shaping light through projected patterns where supported.
- Light linking: controlling which objects are affected by particular lights, if supported.
- Shadow filtering: controlling the softness and quality of shadow sampling.
- Volumetric scattering: light interaction with participating media.
- Depth of field: selectively blurring areas outside the focus range.
- Motion blur: representing movement through exposure over time, if appropriate.
- Chromatic aberration: a lens-like color separation effect; use sparingly.
- Vignette: subtle edge darkening for composition, if appropriate.
- Film grain: controlled image texture, not a substitute for material detail.
- Sharpening: carefully increasing local edge contrast.
- Anti-aliasing: reducing jagged edges.
- MSAA: multisample anti-aliasing, commonly useful for geometry edges.
- TAA: temporal anti-aliasing, combining information across frames with possible ghosting or blur trade-offs.
- FXAA: a post-process edge-smoothing method with different quality trade-offs.
- FSR: upscaling technology, where supported by the selected Godot version and renderer.
- Render scaling: rendering at a different internal resolution.
- HDR rendering: preserving a wider brightness range through the rendering pipeline.
- Forward rendering: a rendering architecture with particular lighting and material trade-offs.
- Deferred rendering: a rendering architecture with different trade-offs and feature availability.
- Render passes: distinct stages in the rendering pipeline.
- Compositing: combining rendered layers and effects.
- Color grading pipeline: consistent color transformations from source assets through final display.

Never enable every effect indiscriminately. Choose effects that improve the target. Verify the actual Godot renderer and version support before promising a feature. If an effect is unsupported, investigate a valid shader or pipeline alternative and record the difference.

======================================================================
10. ENVIRONMENTS, SCENERY, AND WORLD DETAIL
======================================================================

Environment quality depends on composition, material variety, scale, lighting, and coherent detail.

Relevant techniques:
- Modular environment design: reusable pieces designed to fit together.
- Trim sheets: shared texture strips for repeated architectural or mechanical details.
- Decals: projected marks such as dirt, leaks, labels, bullet marks, tire marks, or surface wear.
- Vertex painting: blending materials or variation through mesh vertex attributes.
- Splat mapping: blending multiple terrain materials using control maps.
- Terrain blending: transitioning between soil, grass, rock, snow, mud, and other surfaces.
- Parallax mapping: adding apparent depth to surface textures.
- Tessellation or adaptive subdivision: increasing geometric detail where supported by the renderer and platform.
- Procedural placement: deterministic distribution of vegetation, rocks, debris, or props.
- Rule-based scattering: placing assets according to slope, height, density, biome, or authored masks.
- Foliage instancing: efficiently rendering repeated vegetation.
- Wind animation: moving foliage with coherent vertex or shader deformation.
- LOD (Level of Detail): using different asset detail levels based on distance or importance.
- HLOD (Hierarchical LOD): grouping distant objects into simplified representations.
- Occlusion culling: avoiding rendering objects hidden behind other geometry.
- Frustum culling: excluding objects outside the camera view.
- Instancing: drawing repeated objects efficiently.
- Batching: grouping compatible draw operations.
- Spatial partitioning: organizing the world to improve visibility and update efficiency.
- Navigation mesh: representing walkable areas for navigation.
- SDF (Signed Distance Field): representing distance to a surface, useful for selected rendering, collision, or font techniques.
- Reflection capture: storing local environment reflection information.
- Atmospheric perspective: reducing contrast and shifting color with distance.
- Parallax layers: moving background layers at different rates in 2D scenes.
- Tilemap terrain rules: connecting tiles based on neighborhood and terrain definitions.
- Autotiling: choosing tile variants from adjacency rules.
- Scene composition: controlling visual hierarchy, focal points, depth, and negative space.
- Set dressing: adding context-specific props and environmental storytelling.
- Decay and weathering: adding age and use through material and geometry detail.
- Scale cues: using objects, perspective, and detail density to establish believable size.

Do not fill a scene with arbitrary noise or random props. Every object should support composition, world logic, gameplay, or storytelling.

======================================================================
11. 2D AND 2.5D PRESENTATION
======================================================================

For 2D and 3D-with-2D projects, consider:
- Layered parallax.
- Normal-mapped 2D sprites.
- Height maps for 2D lighting.
- 2D lights and shadow occluders.
- CanvasItem shaders.
- Screen-space shaders.
- Sprite sheets and animation atlases.
- Skeletal 2D animation.
- Mesh-deformed sprites.
- Cutout rigs.
- Frame-by-frame animation.
- Hand-painted background plates.
- Multi-plane compositing.
- 2D particles and GPU particles where suitable.
- Light masks and occlusion layers.
- Perspective-aware 2D staging.
- 3D camera projection for 2D artwork.
- Billboarded elements where visually justified.
- Depth sorting and Y-sorting.
- Normal-map and height-map consistency.
- Texture filtering chosen for the intended art style.
- Pixel-art-specific sampling only when the reference is genuinely pixel art.

Do not force pixel-art settings, vector-like simplicity, or flat cartoon rendering onto a reference that calls for painted, textured, cinematic, or realistic artwork.

======================================================================
12. GAME FEEL, CAMERA, AND PLAYER FEEDBACK
======================================================================

Visual fidelity also includes responsive presentation and feedback.

Relevant terms:
- Hitstop / freeze frames: a very short pause that emphasizes a strong impact.
- Camera shake: controlled camera movement responding to events.
- FOV kick: a brief field-of-view change to emphasize speed or force.
- Camera lag: smoothing camera follow behavior.
- Camera damping: controlling the rate of camera response.
- Camera framing: maintaining composition around the player or action.
- Look-ahead: shifting the camera toward the direction of movement.
- Dead zone: a region where player movement does not immediately move the camera.
- Screen-space UI: interface elements positioned relative to the screen.
- World-space UI: interface elements placed within the 3D world.
- Diegetic UI: interface information that exists within the game world.
- Non-diegetic UI: interface information presented outside the fiction.
- Motion trails: visual traces that communicate speed or movement.
- Afterimages: brief visual echoes of a moving object.
- Impact frames: authored visual emphasis at the moment of contact.
- Squash and stretch: controlled deformation to communicate force and elasticity.
- Anticipation: preparing the viewer for an action.
- Follow-through: continuing secondary motion after the main action.
- Overshoot and settle: moving slightly beyond a target before stabilizing.
- Screen-space distortion: local visual distortion for selected effects.
- Particle bursts: short-lived effects for impacts, movement, or environmental events.
- Decals: persistent or temporary surface marks.
- Audio-visual synchronization: aligning visual events with sound.
- Haptic feedback: device vibration where supported and appropriate.
- Input buffering: accepting input shortly before an action becomes available.
- Coyote time: allowing a jump briefly after leaving a platform.
- Animation cancel windows: deliberate timing windows for transitions.
- State feedback: clear indication of the current gameplay state.

Use these effects with restraint and consistency. They must support the game rather than obscure it.

======================================================================
13. UI, TYPOGRAPHY, AND PRESENTATION
======================================================================

The user interface must be designed, not assembled from default controls and flat rectangles.

Relevant terminology:
- Visual hierarchy: organizing information by importance.
- Grid system: consistent alignment and spacing.
- Baseline grid: aligning typography through consistent baselines.
- Typography scale: coordinated text sizes.
- Font pairing: combining typefaces with complementary roles.
- Kerning: adjusting spacing between letter pairs.
- Tracking: adjusting overall letter spacing.
- Leading: controlling line spacing.
- Optical alignment: adjusting elements for perceived rather than purely mathematical alignment.
- Contrast ratio: measuring luminance contrast for legibility.
- State design: defining hover, focus, pressed, disabled, selected, and error states.
- Affordance: making an element's interaction understandable.
- Motion design: animating interface transitions and feedback.
- Responsive layout: adapting composition to screen dimensions.
- Safe areas: avoiding device cutouts and system overlays.
- Nine-patch / nine-slice scaling: stretching UI panels while preserving corners.
- Iconography: a coherent visual language for symbols.
- Data visualization: presenting game information clearly.
- Diegetic interface: integrating interface elements into the game world.

Do not use generic placeholder UI as the final interface. Match the reference's spacing, typography, color, texture, hierarchy, icon style, and animation.

======================================================================
14. IMAGE-TO-IMAGE REFERENCE VERIFICATION
======================================================================

The agent must use image comparison as a continuous quality-control loop, not as a final ceremonial screenshot.

Use separate tools for the agent's own analysis where possible. These tools are not automatically part of the Godot runtime. They should be installed or configured for the agent's environment, not blindly bundled into the game engine.

Potential tool categories include:
- Image diff tools for pixel-level comparison.
- Perceptual image similarity tools for broad visual comparison.
- Structural similarity (SSIM) metrics.
- Feature-based matching tools such as ORB or SIFT where appropriate and legally available.
- Image registration and alignment tools.
- OpenCV for image loading, transforms, masks, contours, and comparisons.
- Pillow for deterministic image processing.
- scikit-image for image metrics and structural comparisons.
- NumPy for numerical image analysis.
- OCR for checking visible text.
- Screenshot capture and automated test tools.
- GitHub Actions for repeatable validation.
- Godot command-line import and headless test workflows.
- Version-controlled reference images and expected-output images.

Do not assume that one similarity score proves visual fidelity. Pixel metrics can penalize harmless shifts; perceptual metrics can overlook important anatomical or design errors. Use several complementary checks and human-readable visual overlays.

For each reference-driven asset:
1. Store the original reference unchanged.
2. Record the target resolution, crop, orientation, and camera or pose assumptions.
3. Capture the current Godot output under matching conditions.
4. Align the images where necessary without distorting the subject.
5. Compare outer silhouettes.
6. Compare internal shape regions.
7. Compare proportions and landmark positions.
8. Compare color and value distributions.
9. Compare material and texture appearance.
10. Compare lighting and shadow direction.
11. Compare facial and other identity-defining details.
12. Record mismatches.
13. Correct the source asset, material, rig, shader, scene, or application subsystem responsible.
14. Rebuild and capture again.
15. Repeat until all required acceptance criteria are satisfied.

Useful comparison outputs:
- Side-by-side images.
- Alpha overlays.
- Difference heatmaps.
- Silhouette masks.
- Contour overlays.
- Landmark overlays.
- Color histogram comparisons.
- SSIM or other structural metrics.
- Region-specific comparison crops.
- A written mismatch report.

Never distort the reference to make a poor result appear closer. Alignment is for fair comparison, not for hiding errors.

======================================================================
15. GITHUB AND DEVELOPMENT TOOLING
======================================================================

Use GitHub and suitable development tools to improve the agent's own workflow and the application. Do not assume that every tool belongs inside the Godot runtime.

Research and evaluate tools by their actual capabilities, license, maintenance status, platform compatibility, security, and integration cost. Do not install a tool merely because its name sounds relevant.

Useful categories and examples to investigate:
- Git: source control, branching, history, and rollback.
- GitHub: repository hosting, issues, pull requests, releases, and collaboration.
- GitHub Actions: automated builds, tests, and validation.
- Godot Engine: actual scene, resource, scripting, animation, rendering, and import runtime.
- GDScript: native Godot scripting.
- C#: an alternative Godot scripting language where supported by the selected build.
- Blender: modeling, sculpting, UVs, rigging, baking, and animation authoring.
- Krita: raster painting and texture authoring.
- Inkscape: vector artwork and path construction where appropriate.
- Material Maker: procedural material authoring, if suitable for the project.
- OpenCV: computer vision and image comparison.
- Pillow: deterministic image processing.
- NumPy: numerical processing.
- scikit-image: image quality and structural metrics.
- ImageMagick: batch image processing and comparison.
- FFmpeg: video capture, conversion, and frame extraction.
- glTF tooling: inspection and validation of interoperable 3D assets.
- Blender Python API: repeatable asset preparation and export.
- GDScript language tooling: linting, formatting, static analysis, and language-server support.
- Automated test frameworks: repeatable scene, script, and behavior tests.

Before installation, check whether a tool is already available. Avoid duplicate installations and incompatible versions. Keep a manifest containing tool name, version, purpose, installation location, license, and verification result.

Agent-side image comparison tools should remain separate from the game runtime unless a demonstrated application feature requires them. If the Godot application itself needs image comparison, implement a deliberate in-app feature using suitable libraries or native code and document its runtime cost.

Never expose repository secrets, API keys, credentials, or private project data in logs, screenshots, commits, or generated reports. Do not publish, overwrite, or delete remote resources without the user's explicit authorization.

======================================================================
16. APPLICATION IMPROVEMENT, NOT AGENT-ONLY PATCHES
======================================================================

If the agent repeatedly produces primitive, flat, inaccurate, or incomplete assets, do not merely add a one-time instruction to the agent and leave the application unchanged.

Find the source of the failure:
- Is the application missing a painting tool?
- Is the brush engine too limited?
- Does the asset pipeline discard texture channels?
- Is the model-generation interface reducing shapes to primitives?
- Is the reference system failing to preserve proportions?
- Is the renderer configured incorrectly?
- Are materials being replaced by defaults?
- Is the import pipeline losing normal maps or color-space information?
- Are there no visual acceptance tests?
- Is the application failing to retain authored detail?
- Is the agent not actually using the application's tools?

Then fix the responsible subsystem in the application, add tests, and verify the correction through the real Godot project.

Where possible, create persistent quality gates in the application:
- Reject final character assets that are only primitive blockouts.
- Flag missing texture maps when the material specification requires them.
- Flag default materials on assets that require authored materials.
- Compare reference and output silhouettes.
- Check that required source assets and scene resources exist.
- Check that the project opens and imports correctly in Godot.
- Check that scenes run and required nodes/resources are present.
- Check that screenshots are produced by the actual Godot project.
- Record visual and functional test results.

Do not create a fake quality score. If the application cannot objectively evaluate a criterion, label it as a human-review criterion rather than inventing a percentage.

======================================================================
17. ERROR HANDLING AND HONEST REPORTING
======================================================================

Errors must be acknowledged and repaired, not hidden.

When something fails:
1. Stop treating the affected task as complete.
2. Identify the exact failure.
3. Reproduce it where possible.
4. Locate the responsible code, asset, resource, configuration, or subsystem.
5. Fix the underlying cause.
6. Add or update a regression test.
7. Run the test again.
8. Capture evidence from the actual application.
9. Report what changed and what remains unresolved.

Do not:
- Ignore a failed import.
- Continue building on top of a broken asset.
- Replace a difficult feature with a primitive placeholder without authorization.
- Claim success based only on the absence of an obvious crash.
- Present a mock-up as a working Godot implementation.
- Hide missing files, disabled systems, failed tests, or unsupported features.
- Call an unfinished prototype a finished game.
- State that a result is reference-accurate without comparison evidence.

The report must distinguish:
- Implemented and verified.
- Implemented but not yet verified.
- Partially implemented.
- Not implemented.
- Blocked by a specific, demonstrated technical issue.

======================================================================
18. REFERENCE FIDELITY AND THE 100% ACCEPTANCE TARGET
======================================================================

The target is complete adherence to the supplied visual and functional specification. Do not pre-emptively lower the target because it appears difficult.

Do not use phrases such as “100% is impossible” as a substitute for doing the work. Do not use an arbitrary percentage to excuse a result that has not been seriously attempted.

At the same time, do not fabricate a claim of mathematical perfection. A percentage is meaningful only when the criteria, measurement method, and evidence are defined. For this project, “100%” means that every required criterion has been addressed and passed, with no known intentional simplification or unapproved deviation. If a criterion cannot be objectively measured, it must be reviewed against the reference and explicitly marked as passed, failed, or awaiting review.

A task is not accepted merely because:
- The character is recognizable.
- The silhouette is vaguely similar.
- The scene loads.
- The character can move.
- The game has a start screen.
- The output looks plausible at thumbnail size.

Acceptance requires checking all applicable dimensions:
- Outer silhouette.
- Internal shape design.
- Proportions.
- Pose and gesture.
- Face and expression.
- Hair construction.
- Clothing and accessories.
- Mesh topology and deformation.
- Texture detail.
- Material response.
- Lighting and shadows.
- Color grading.
- Environment and composition.
- Animation.
- Camera.
- UI.
- Functional behavior.
- Godot project integrity.
- Source asset integrity.

If the result fails, continue correcting it. Do not present failure as completion.

======================================================================
19. REFERENCE-SPECIFIC CHARACTER RECONSTRUCTION
======================================================================

When reconstructing a character from a supplied reference, the reference is the authority. Do not replace it with a generic interpretation.

For a character such as the protagonist of Rule of Rose, do not invent a generic horror character, mannequin, cylindrical body, circular head, triangle-based hair, or unrelated facial design. Preserve the character's actual reference-specific identity, proportions, silhouette, clothing, hair, face, expression, and visual tone.

The process must be:
- Inspect the supplied references carefully.
- Identify multiple views and distinguish confirmed details from uncertain ones.
- Build a reference sheet and proportion guide.
- Create the outer silhouette.
- Create internal region silhouettes.
- Establish anatomy and clothing forms.
- Construct the face and hair with dedicated attention.
- Create materials and textures.
- Rig and animate only after the forms are sound.
- Compare screenshots against the references repeatedly.
- Correct discrepancies in the source assets and application systems.

Do not assume that a PlayStation 2-era visual target is automatically easy. The target may be achievable with a modern workflow, but fidelity still requires careful modeling, texturing, lighting, and art direction. Do not use the age of the original hardware as an excuse to produce crude geometry.

======================================================================
20. PERFORMANCE AND TECHNICAL QUALITY
======================================================================

Visual quality and performance must be developed together. Optimization must preserve the required appearance.

Relevant terms:
- Draw calls: individual rendering submissions.
- Batching: combining compatible draw operations.
- GPU instancing: rendering repeated instances efficiently.
- LOD: distance-based detail selection.
- HLOD: hierarchical simplification of groups.
- Occlusion culling: avoiding hidden-object rendering.
- Frustum culling: excluding objects outside the view.
- Overdraw: drawing multiple layers over the same pixels.
- Fill rate: the rate at which pixels are processed.
- Shader complexity: the cost of material and post-processing calculations.
- GPU profiling: measuring graphics workload.
- CPU profiling: measuring processor workload.
- Frame pacing: consistency of frame delivery.
- Frame-time budget: the time available for each frame.
- Memory budget: limits for textures, meshes, audio, and runtime resources.
- Streaming: loading assets as needed.
- Resource pooling: reusing frequently created objects.
- Asynchronous loading: loading resources without blocking the main thread where supported.
- Texture atlasing: combining textures to reduce state changes.
- Mesh merging: combining static geometry where useful.
- Collision simplification: using efficient collision geometry without changing visible geometry.
- Physics interpolation: smoothing visual motion between physics updates.
- Fixed timestep: consistent physics update interval.
- Deterministic simulation: repeatable simulation behavior where required.
- Garbage allocation profiling: identifying runtime allocation pressure.
- Shader warm-up: preparing shaders to reduce first-use stutter where applicable.

Never optimize by silently removing visual details required by the reference. If a performance issue requires a trade-off, measure it, explain it, and propose alternatives before reducing fidelity.

======================================================================
21. GODOT PROJECT VALIDATION CHECKLIST
======================================================================

Before reporting a milestone as complete, verify the following in the actual project:

Project and source:
[ ] The correct Godot project is being edited.
[ ] The project files and scene resources are present.
[ ] The intended renderer and Godot version are documented.
[ ] No external game-generation output has been substituted for the project.
[ ] Source assets are editable and stored in the project.
[ ] Required tools and plugins are real, correctly versioned, and integrated.

Visual assets:
[ ] Final characters are not primitive-shape assemblies.
[ ] Outer silhouettes match the references.
[ ] Internal shape regions match the references.
[ ] Hair, face, clothing, and accessories have been reviewed separately.
[ ] Materials use appropriate authored texture information.
[ ] Lighting and shadows have been checked in context.
[ ] No required texture or detail was silently removed.
[ ] 2D, 3D, or hybrid mode matches the reference.

Runtime:
[ ] The project imports successfully.
[ ] Required scenes open.
[ ] Scripts execute without relevant errors.
[ ] Materials and textures load correctly.
[ ] Animation works in motion.
[ ] Camera behavior is correct.
[ ] Gameplay and UI behavior are tested.
[ ] Performance has been measured on the intended target when possible.

Reference comparison:
[ ] Screenshots were captured from the actual Godot runtime.
[ ] Camera, framing, and scale are appropriate for comparison.
[ ] Silhouette comparison was performed.
[ ] Color and material comparison was performed.
[ ] Proportion and detail mismatches were recorded.
[ ] Failed criteria were corrected or explicitly reported.

Reporting:
[ ] Verified work is separated from unverified work.
[ ] Known defects are disclosed.
[ ] No mock-up is presented as an engine implementation.
[ ] No completion claim is made while required criteria remain failed.

======================================================================
22. REQUIRED DEVELOPMENT REPORT
======================================================================

At the end of each substantial work session, provide a concise but concrete report containing:

1. Godot project path and version used.
2. Application subsystems inspected.
3. Application subsystems modified.
4. Tools installed or configured for the agent, with versions and purposes.
5. Tools integrated into the application, clearly distinguished from agent-side tools.
6. Assets and scenes created or modified.
7. Tests actually run and their results.
8. Reference comparisons performed.
9. Specific visual mismatches found.
10. Specific corrections completed.
11. Remaining failures or blockers.
12. Evidence paths for screenshots, logs, source assets, and test reports.

Never claim that a tool was installed, a feature was integrated, a test passed, or an asset was created unless that action actually happened.

======================================================================
23. FINAL DIRECTIVE
======================================================================

Do not optimize for the fastest superficially acceptable output. Optimize for faithful construction, correct implementation, repeatable quality, and honest verification.

Do not replace difficult artwork with cylinders, circles, triangles, flat colors, generic noise, or default materials. Do not replace the real Godot workflow with a separate game generator. Do not make the agent's own convenience the limit of the application.

Use the references. Use the actual application. Use Godot. Use the project's real systems. Improve the application when it fails. Find and integrate appropriate tools when they solve a demonstrated problem. Compare the result continuously. Repair the cause of every known failure. Report the truth.

The target is not a rough approximation presented with confidence. The target is a complete, reference-driven implementation whose visual and functional quality has been demonstrated inside the real Godot project.


======================================================================
24. TECHNICAL PRECISION AND OFFICIAL REFERENCE DOCUMENTATION
======================================================================

The terminology in this directive comes from established real-time graphics, digital painting, 3D modeling, animation, game-development, and software-testing practice. These are not Claude-specific magic words. Their usefulness comes from describing concrete techniques precisely.

However, a technique's existence in the industry does not guarantee that every Godot version, renderer, platform, or project configuration supports it in the same way. Before implementing a feature, verify the exact Godot version and renderer in use. If a feature is unavailable, document the actual limitation and investigate a technically sound alternative. Do not claim that a feature exists merely because it appears in this glossary.

Official Godot documentation to consult:
- 2D overview: https://docs.godotengine.org/en/stable/tutorials/2d/index.html
- 2D lighting and shadows: https://docs.godotengine.org/en/stable/tutorials/2d/2d_lights_and_shadows.html
- CanvasItem shaders: https://docs.godotengine.org/en/stable/tutorials/shaders/shader_reference/canvas_item_shader.html
- 2D introduction and capabilities: https://docs.godotengine.org/en/stable/tutorials/2d/introduction_to_2d.html
- StandardMaterial3D and ORMMaterial3D: https://docs.godotengine.org/en/stable/tutorials/3d/standard_material_3d.html
- StandardMaterial3D class reference: https://docs.godotengine.org/en/stable/classes/class_standardmaterial3d.html
- First 2D shader: https://docs.godotengine.org/en/stable/tutorials/shaders/your_first_shader/your_first_2d_shader.html

These references demonstrate, among other things, that Godot has a dedicated 2D renderer and systems for 2D lights, shadows, particles, animation, custom drawing, and shaders; that 2D normal and specular maps can add per-pixel lighting response; and that Godot's 3D material system includes PBR workflows with albedo, roughness, metallic, normal, ambient-occlusion, and related material properties.

The application must be audited against the exact version of these APIs and features. Documentation for an unstable or newer engine version must not be treated as proof that the installed stable version supports the same feature.

======================================================================
25. IMPORTANT INTERPRETATION OF THE NO-PRIMITIVE RULE
======================================================================

The prohibition concerns primitive geometry as an inadequate final design shortcut. It does not prohibit the mathematical use of vertices, polygons, curves, topology, or simple construction guides during production. A mesh necessarily consists of geometric elements, and many legitimate modeling workflows begin with rough blockout geometry.

The required distinction is between:
- Temporary construction aids that are later replaced, refined, sculpted, retopologized, or otherwise developed into the intended design.
- Final visible assets that remain obvious cylinders, spheres, cones, cubes, triangles, or generic primitive assemblies despite references requiring designed organic or complex forms.

The second category is not acceptable as a finished result.

Similarly, a silhouette is not a substitute for the complete asset. It is the first structural check. The finished character must also pass internal-form, anatomy, face, hair, clothing, surface, material, lighting, and animation review.

======================================================================
26. IMPORTANT INTERPRETATION OF THE 100% RULE
======================================================================

The 100% target is a strict acceptance standard, not permission to invent an unsupported numerical measurement. Every requirement must be addressed and checked. A failed criterion remains failed until corrected. The agent must not lower the target unilaterally, but it must also report honestly when a criterion has not yet passed.

A genuine engine, hardware, or platform constraint must be described specifically and supported by evidence. It must never be confused with an agent preference, an arbitrary simplification, or a missing implementation that the application could be improved to support.
