document:

CREATIVE ASSET INTELLIGENCE ENGINE
MASTER TECHNICAL SPECIFICATION
Godot 4.x | 3D | Hybrid 3D + 2D | Hand-Painted 2D
Unified Asset Construction, Character Identity, Animation, Physics, Materials,
Realism Research, Optimization, Validation, and Continuous Learning

FIRST-RUN EXECUTION DIRECTIVE
When this document is supplied to the development agent, treat it as the active specification for updating the existing application. If a planning mode is available, activate it before making architectural changes. Read the full specification and inspect the complete existing repository and application state. Do not respond with a summary of this document as a substitute for implementation. Do not create a parallel replacement application. Preserve working functionality, then integrate the specification into the existing architecture.

The first response must be based on actual repository inspection. State the current architecture discovered, the implementation plan, the files/modules that need changes, and any genuine blockers. Then carry out the implementation in coherent stages, verifying each stage. If the environment permits direct code changes and tests, perform them rather than merely describing hypothetical changes. Do not claim the application has been updated until the changes exist and have been tested. If a required operation is unavailable, clearly identify that exact blocker and complete all independent work that is possible.

DOCUMENT PURPOSE
This is one unified instruction document for one production engine. It is not a collection of prompts intended for separate chats. The application must interpret the complete document as a coordinated technical and artistic specification, select the relevant production pipeline for each asset, and preserve shared project knowledge across all pipelines.

The application is expected to return a concrete implementation/update plan and then implement the approved architecture in the existing application. It must inspect the current codebase and existing systems before changing anything. Preserve working features, existing interfaces, project data, and established conventions. Do not replace functioning systems with simplified substitutes.

=======================================================================
0. CORE DIRECTIVE: BUILD QUALITY, DO NOT ARTIFICIALLY RESTRICT IT
=======================================================================

The engine must preserve the full creative and technical capabilities of Godot 4.x and the production tools it integrates with. Do not create a "Godot Lite" workflow. Do not impose arbitrary hard ceilings on polygon counts, texture dimensions, material complexity, animation sophistication, scene complexity, lighting techniques, render features, asset count, or artistic ambition.

The system must remain capable of producing technically ambitious projects. It must also be capable of producing lightweight mobile projects. These are not contradictory requirements: choose appropriate construction and representation techniques for each asset and project, measure actual costs, and optimize the implementation without lowering the requested visual target.

"Never impose artificial limits" does NOT mean ignoring hardware, memory, thermal, storage, or frame-time realities. It means:
- Never reject a technically valid technique merely because it is advanced.
- Never simplify an asset before measuring whether simplification is necessary.
- Never replace a requested high-quality result with a lower-quality result simply to make a generic performance target.
- Never treat one renderer, one platform, or one hardware tier as the only valid target.
- Never assume that more polygons, larger textures, more shader instructions, or more real-time rendering automatically mean more realism.
- Never assume that texture-based detail is always superior to geometry, or that geometry is always superior to texture. Select the representation that best preserves the required silhouette, depth, material response, interaction, and viewing conditions.
- Preserve high-quality source assets. Generate optimized derivatives non-destructively.
- Offer measured quality/performance profiles rather than hard-coded artistic restrictions.
- Allow advanced features to be used when they materially improve the intended result and the target platform can support them.

The objective is maximum perceptual quality per unit of runtime cost and storage, while retaining the ability to scale quality upward when the project calls for it.

Do not promise zero cost. Every texture, vertex, shader, draw call, simulation, animation update, and memory allocation has a cost. Measure the real cost and optimize intelligently.

A visual asset's quality, output resolution, rendering cost, runtime memory, and packaged file size are separate variables. Do not confuse them.

1080p is a useful baseline for output validation. 4K may be offered as an optional output mode when it has a meaningful benefit and the project needs it. The application must not automatically regenerate every source texture at 4K merely because the player selects 4K output. Output resolution and asset texture resolution are independent controls. For projects whose content and target hardware make higher output resolution practical, expose it without forcing unnecessary duplication of assets.

REALISM IS OPTIONAL PER PROJECT, NOT A GLOBAL ART STYLE.
The engine must support stylized, painterly, cartoon, low-poly, realistic, and highly realistic projects. A project selects its intended visual target. Realism techniques are available as an optional quality layer, never as an instruction to make every project photorealistic.

The highest realism target is a research direction, not a promise that a generated result will be indistinguishable from real footage. The system must improve through measurable visual evaluation, reference matching, and technical iteration.

=======================================================================
1. UNIFIED ENGINE ARCHITECTURE AND DECISION LOGIC
=======================================================================

Build one coordinated system with three primary asset-production pipelines:

PIPELINE A: FULL 3D
- Geometry and silhouette are constructed in 3D.
- Materials and surface detail may use painted, procedural, baked, or hybrid texture workflows.
- Assets are modular, reusable, riggable where appropriate, and independent from unrelated scene objects.
- Animation and physics use the shared runtime systems in Section 5.

PIPELINE B: HYBRID 3D + 2D
- 3D establishes volume, depth, silhouette, physical structure, and spatial relationships.
- 2D painting establishes much of the artistic identity, surface detail, color design, hand-authored shading, markings, and selected overlays.
- 2D must not be treated as a decorative afterthought. It is a first-class part of asset construction.
- Physical 3D components remain separate from painted surface information and independently moving 2D elements.

PIPELINE C: HAND-PAINTED 2D
- Artwork is genuinely 2D and primarily hand-painted.
- Character and object animation remains frame-by-frame when that is the chosen production method.
- Characters, clothing, accessories, interactive props, foreground objects, and background art are separated according to their independent movement and interaction requirements.
- The engine coordinates animation, movement, collisions, depth, and interaction without replacing handcrafted drawings with unwanted procedural or skeletal animation.

The system must classify each request by asset type, requested representation, interaction requirements, camera distance, animation needs, and project style. It must not infer the pipeline from style alone. A realistic-looking object can be full 3D, hybrid, or hand-painted 2D.

For each task, create an internal Asset Production Brief containing:
1. Asset identity and unique ID.
2. Project and style reference.
3. Chosen pipeline.
4. Canonical silhouette and proportion references.
5. Component breakdown.
6. Material and surface breakdown.
7. Animation requirements.
8. Collision and interaction requirements.
9. Target engine/runtime representation.
10. Source files and generated derivatives.
11. Validation criteria.
12. Performance and storage measurements.
13. Tool versions and license records.
14. Confidence and unresolved uncertainties.

The system must reuse matching existing assets, materials, rigs, animation clips, brushes, texture graphs, and project conventions where appropriate. Reuse must never silently change the identity or quality of the new asset.

=======================================================================
2. THE SILHOUETTE-FIRST CONSTRUCTION PRINCIPLE
=======================================================================

Silhouette is the primary structural language of character and object identity.

Do not begin by assembling generic primitive shapes, coloring them, and treating the result as a finished design. Primitive geometry may be used internally as a blocking, proportion, or construction aid, but the final form must be refined against the intended silhouette and reference design.

For every character, preserve at least these distinct conceptual silhouettes:
- PRIMARY BODY SILHOUETTE: the underlying anatomical body.
- CLOTHING SILHOUETTE: the outer shape created by garments and protective clothing.
- EQUIPMENT SILHOUETTE: independent carried, worn, or attached objects.
- FINAL COMPOSITE SILHOUETTE: the visible character with the selected outfit and equipment.

The body must not become the clothing. Clothing must not become a painted extension of the body. Equipment must not become fused into either. Each layer has its own geometry or artwork, material identity, attachment logic, and physical response.

The same principle applies to objects and environments:
- Separate the primary object form from attached components.
- Separate structural elements from surface decoration.
- Separate movable parts from static structures.
- Separate foreground interactables from background illustration.
- Separate physically meaningful depth from painted surface detail.

Use silhouette comparison at multiple stages:
- Thumbnail scale.
- Neutral lighting.
- Flat unlit silhouette.
- Front, side, rear, and three-quarter views.
- Key animation poses.
- With and without clothing/equipment.
- At intended gameplay camera distances.

A silhouette must remain recognizable without relying on color, texture, lighting, or labels. If the character only looks correct under one lighting setup or one camera angle, the design is not yet stable.

Technical vocabulary:
SILHOUETTE LOCK, SHAPE LANGUAGE, NEGATIVE SPACE, PROPORTION LANDMARKS, CONTOUR RHYTHM, MASS DISTRIBUTION, FORM READABILITY, PROFILE MATCHING, VOLUME BLOCKING, PRIMARY FORMS, SECONDARY FORMS, TERTIARY FORMS.

=======================================================================
3. CHARACTER IDENTITY, PROPORTION AND REFERENCE MEMORY
=======================================================================

This is a shared system used by all three pipelines. Its purpose is to preserve the same character across views, poses, outfits, lighting conditions, expressions, animation frames, and future asset updates.

3.1 CANONICAL CHARACTER RECORD

Every recurring character must have a persistent Character Identity Record. Store:
- Stable character ID and version.
- Canonical front, side, rear, and three-quarter references.
- Neutral standing pose and neutral facial expression.
- Full-body silhouette.
- Head silhouette and facial landmark layout.
- Body proportion sheet.
- Height and relative body-part measurements.
- Shoulder, torso, pelvis, limb, hand, and foot proportions.
- Head-to-body ratio.
- Facial feature spacing and shape.
- Eye shape, iris/pupil design, eyelid structure, brow shape, nose, mouth, jaw, ears, and distinctive marks.
- Hair or head-covering silhouette.
- Canonical clothing layers.
- Equipment and accessory inventory.
- Material/color reference swatches.
- Rig/skeleton definition for 3D where applicable.
- Layer map and frame conventions for 2D where applicable.
- Known allowed variations.
- Forbidden or identity-breaking changes.
- Reference provenance and license.
- Approved expression library.
- Approved outfit variants.
- Revision history and comparison images.

Do not use one image as the only source of truth. Use multiple canonical views and approved variations. Build a consistent reference set before generating large numbers of poses or animations.

3.2 IDENTITY INVARIANTS AND CONTROLLED VARIABLES

Separate features into two categories.

IDENTITY INVARIANTS:
- Skull/head proportions.
- Facial landmark spacing.
- Eye placement and shape.
- Jaw and cheek structure.
- Body proportions.
- Limb lengths and joint locations.
- Distinctive silhouette features.
- Hairline or head shape.
- Stable markings and design identifiers.
- Character-specific asymmetries.
- Clothing design when the outfit is meant to remain the same.

CONTROLLED VARIABLES:
- Facial expression.
- Eye gaze and eyelid pose.
- Mouth pose.
- Brow pose.
- Head orientation.
- Body pose.
- Lighting response.
- Material response.
- Dirt, wetness, dust, or temporary surface states.
- Clothing state and approved outfit variants.
- Temporary animation deformation.

A controlled variable may change only because of an explicit animation, expression, environmental, gameplay, or design instruction. It must not drift randomly between generations.

Lighting may change shading, highlights, reflections, and perceived color. It must not change the underlying facial anatomy, eye spacing, nose shape, jaw proportions, body dimensions, or costume construction.

3.3 FACIAL EXPRESSION WITHOUT IDENTITY DRIFT

Treat the face as a stable anatomical design with independently controllable expressive components.

Preserve the canonical facial structure. Expressions should be produced through controlled movement of:
- Eyebrows.
- Upper and lower eyelids.
- Eyeball gaze direction.
- Iris/pupil position and scale where artistically appropriate.
- Cheeks.
- Mouth corners.
- Lips.
- Jaw opening.
- Nasolabial and other expression regions where the chosen style requires them.

Build an expression library with neutral, attentive, focused, uncertain, surprised, tired, angry, relieved, amused, and other project-specific states. Expressions are not random redesigns.

For 3D, use facial rigs, shape keys/blend shapes, corrective shapes, and carefully authored facial animation where appropriate. For 2D, use consistent drawn expression sets, replacement drawings, and frame-by-frame facial animation. For hybrid assets, coordinate 3D facial structure with painted 2D facial details if that is the chosen design.

Eyes must retain depth and expression. Preserve eye socket form, eyelid thickness, corneal/eye-surface response where relevant, iris structure, pupil placement, and catchlight logic. Do not make eyes appear as flat stickers unless the project's art direction explicitly calls for it.

3.4 POSE AND CAMERA CONSISTENCY

Generate and validate reference poses using consistent camera and projection rules:
- Orthographic views for proportion comparison.
- Perspective views for spatial plausibility.
- Canonical focal length/camera metadata for repeatable perspective references.
- Consistent ground plane and character scale.
- Matching landmark positions.
- Turnaround sheets.
- Pose sheets.
- Neutral-pose overlays.
- Silhouette overlays.

A perspective camera can change apparent proportions. Do not mistake perspective distortion for a character design change. Compare like with like, and use calibrated landmarks to evaluate actual shape consistency.

3.5 REFERENCE MATCHING AND AUTOMATED EVALUATION

Use a multi-signal identity validation process:
- Landmark distance comparison.
- Silhouette overlap and contour distance.
- Relative proportion measurements.
- Keypoint alignment.
- Shape descriptor comparison.
- Multi-view consistency.
- Texture/color identity comparison.
- Component inventory comparison.
- Human approval for ambiguous or important design changes.

Do not rely on one image embedding or one similarity score as proof of identity. A matching color palette does not prove matching anatomy. A matching silhouette does not prove matching face or outfit. Use separate metrics for separate properties.

Use image registration and pose-aware alignment before comparing images. Record the camera, pose, crop, scale, and lighting conditions. Compare neutralized/flat views as well as final rendered or painted views.

When a reference is ambiguous, preserve the last approved canonical design and request or flag the missing information instead of inventing new features.

3.6 CHANGE CONTROL

Every identity-affecting edit must produce:
- Before/after comparison.
- Changed-feature list.
- Reason for each change.
- Reference or user instruction supporting it.
- Identity-invariant check.
- Approval state.
- Versioned rollback point.

Never silently overwrite canonical character references. Keep non-destructive revisions and allow rollback.

=======================================================================
4. PIPELINE A: FULL 3D ASSET CONSTRUCTION
=======================================================================

FUNCTION
Create reusable, independent 3D assets whose volume, silhouette, geometry, materials, and physical structure are constructed in 3D. Suitable for characters, clothing, accessories, props, architecture, terrain, vegetation, and modular environments.

CORE TOOLS
- Blender: primary 3D modeling, sculpting, retopology, UVs, baking, rigging, animation, geometry nodes, Python automation, and asset packaging.
  https://www.blender.org/
  https://docs.blender.org/manual/en/latest/
- Ucupaint: layered texture painting, masks, decals, and material-layer workflows inside Blender.
  https://github.com/ucupumar/ucupaint
  https://extensions.blender.org/add-ons/ucupaint/
- Material Maker: node-based procedural PBR materials, brushes, texture authoring, and model painting.
  https://github.com/RodZill4/material-maker
  https://www.materialmaker.org/
- meshoptimizer / gltfpack: geometry and glTF optimization, quantization, mesh simplification, animation optimization, and export optimization.
  https://github.com/zeux/meshoptimizer
  https://meshoptimizer.org/
- Godot 4.x: asset import, scene assembly, materials, animation, physics, runtime validation, and profiling.
  https://docs.godotengine.org/en/stable/
- Terrain3D: terrain authoring and terrain representation when suitable for the project.
  https://github.com/TokisanGames/Terrain3D
- Terrain3D Scatter: rule-based environmental distribution and terrain-aware instancing when compatible with the selected Terrain3D/Godot versions.
  https://github.com/aL1-robot/terrain3d_scatter

4.1 MODELING AND FORM DEVELOPMENT

Build the silhouette first, then establish primary, secondary, and tertiary forms. Refine geometry according to actual shape changes, physical thickness, silhouette contribution, deformation needs, and camera distance.

Use:
- Sculpt-to-retopology workflows.
- Quad-dominant topology where deformation or subdivision benefits from it.
- Edge-flow planning.
- Bevel control.
- Weighted normals.
- Custom split normals where useful.
- Support loops.
- Non-destructive modifiers.
- Hard-surface construction.
- Surface continuity.
- Controlled subdivision.
- High-to-low baking.
- Modular mesh construction.
- Separate mesh objects for independent components.
- Correct object origins and transforms.
- Consistent real-world scale.

Use high-resolution sculpting or source geometry when it improves the result. Produce optimized runtime meshes as derivatives without destroying the source. Do not confuse a high-poly source with the final runtime mesh.

Geometry should carry:
- Silhouette-defining form.
- Major volume.
- Actual thickness.
- Raised or recessed structures that affect outline or parallax.
- Mechanical articulation.
- Deformation-critical topology.
- Close-range features that cannot be represented convincingly by maps.

Textures and baked maps should carry:
- Fine surface relief.
- Small scratches.
- Fine seams and stitching where no silhouette change is needed.
- Grain, pores, tiny dents, surface noise, and micro-roughness.
- Fine engraved or painted detail.
- Material variation that does not need independent geometry.

Do not flatten genuinely separate objects into one undifferentiated mesh. A helmet, mask, straps, filters, clothing, gloves, boots, and equipment must have clear component boundaries and physical attachment logic. This is an illustration of component separation, not a request to model any specific real-world weapon.

4.2 BODY, CLOTHING AND EQUIPMENT SEPARATION

Create separate anatomical and clothing assets.

The underlying body must exist as its own model or mesh system. Clothing must be independent geometry with its own thickness, folds, seams, material response, and collision/attachment logic. Equipment must be independent modular components.

Use:
- Body mesh.
- Garment meshes.
- Layered clothing.
- Garment thickness.
- Cloth pattern logic.
- Cloth simulation or authored deformation where appropriate.
- Skinning and garment weights.
- Corrective shape keys.
- Collision-aware garment fit.
- Attachment sockets.
- Equipment anchors.
- Modular outfit variants.

Clothing must fit the body without becoming fused to it. Avoid intersections, floating gaps, clipping, and sudden shape changes during movement. The body may be hidden under opaque garments where appropriate for rendering, but it must remain a distinct source asset and identity layer. Do not delete or merge the underlying anatomy merely because it is covered.

Where independent physical response is required, separate the relevant clothing or equipment component and define its own movement/physics behavior. Use a suitable mix of authored animation, constraints, and simulation. Do not simulate every garment component by default; choose based on visible motion and actual interaction.

4.3 UVS, TEXEL DENSITY AND TEXTURE LAYOUT

Use deliberate UV architecture:
- Consistent texel density.
- Minimal avoidable UV distortion.
- Clean seams in low-visibility or natural locations.
- Logical island grouping.
- Efficient packing.
- UDIMs for source/hero workflows when justified.
- Texture atlases for shared runtime materials where beneficial.
- Trim sheets for reusable architectural and hard-surface detail.
- Shared material libraries.
- Detail tiling.
- Correct tangent-space conventions.
- Mipmap-aware texture authoring.

Preserve high-quality source textures. Generate platform-specific compressed derivatives. Do not lower source quality destructively.

Use appropriate texture resolution according to projected screen coverage, asset importance, expected camera distance, and visible detail frequency. Provide configurable texture tiers and streaming/LOD approaches where useful. Do not assume one universal texture size.

4.4 PBR MATERIAL CONSTRUCTION

Use physically based material workflows, not generic "realistic material" labels.

Core maps:
- Base Color / Albedo.
- Tangent-space Normal.
- Roughness.
- Metallic.
- Ambient Occlusion.
- Emission.
- Height / Displacement source.
- Opacity / Alpha where required.
- Detail Normal.
- Bent Normal where supported and justified.
- ORM packed map where supported.

Material separation must be physically legible. Metal, painted metal, rubber, leather, woven fabric, canvas, plastic, ceramic, glass, skin, wood, stone, soil, and foliage must not share identical roughness, reflectance, normal response, or wear logic.

Use layered material construction:
- Base material.
- Secondary material layer.
- Dirt/grime layer.
- Wear layer.
- Edge treatment.
- Fine detail layer.
- Localized decals.
- Environmental response layer.

Use masks driven by curvature, ambient occlusion, position, object coordinates, vertex colors, hand-painted masks, and procedural noise. Do not apply uniform grunge everywhere. Wear must respect material, construction, exposure, contact, gravity, and environment.

4.5 HIGH-FIDELITY SURFACE DETAIL WITHOUT BRUTE FORCE

Prioritize techniques that add visual information efficiently:
- Normal mapping.
- Detail normal mapping.
- Baked normal maps.
- Ambient occlusion baking.
- Curvature maps.
- Thickness maps.
- Position maps.
- Cavity maps.
- Roughness breakup.
- Height maps.
- Parallax mapping where justified.
- Decals.
- Trim sheets.
- Tileable materials.
- Texture arrays where suitable.
- Vertex painting.
- Procedural masks.
- Baked lighting information for static content where appropriate.

Use geometry when a feature must change silhouette, cast a meaningful dynamic shadow, be touched/animated independently, or create actual parallax. Use maps when the feature is surface-level and does not need physical interaction. Use a combined method when that gives the strongest result.

Do not use a costly real-time effect to hide weak geometry, weak UVs, poor material definition, or bad texture painting.

4.6 LIGHTING AND PRESENTATION

Build lighting intentionally:
- Physically plausible key/fill/rim relationships.
- Environment lighting.
- Contact shadows.
- Soft shadow transitions.
- Baked indirect lighting for suitable static environments.
- Reflection probes or suitable reflection methods.
- Light probes where useful.
- Emissive material response.
- Exposure control.
- Color management.
- Tone mapping.
- Shadow bias validation.
- Lightmap UV validation.

Use real-time lighting when the scene needs dynamic response. Use baked or precomputed lighting when the scene is static and the result remains visually correct. Use decals, material maps, and authored shading to add local detail without unnecessary full-screen effects.

Lighting must reveal the asset's form, not redesign it. Do not let a different light setup change the perceived anatomy, silhouette, or identity.

4.7 ENVIRONMENT, TERRAIN AND VEGETATION

Construct terrain and environment from reusable systems:
- Heightfields.
- Sculpted terrain meshes.
- Terrain layers.
- Slope-based blending.
- Height-based blending.
- Vertex painting.
- Splat maps.
- Triplanar mapping where useful.
- World-space detail.
- Rock strata.
- Erosion-inspired forms.
- Soil layering.
- Debris distribution.
- Procedural placement rules.
- Clump distribution.
- Density masks.
- Slope and altitude constraints.
- Wind response.
- LOD meshes.
- Impostors.
- Instancing.
- Occlusion-aware visibility.

Trees, plants, rocks, and environmental props must be independent assets. Use instancing for repeated objects without losing the ability to vary scale, rotation, tint, material state, and density. Terrain3D and Terrain3D Scatter may be integrated after checking exact Godot version, platform support, plugin maturity, and license.

4.8 ASSET EXPORT AND GODOT INTEGRATION

Use Blender as the editable source of truth. Export interoperable glTF 2.0 / GLB assets where appropriate. Use stable naming, transforms, origins, skeleton conventions, material names, and animation names.

Use meshoptimizer/gltfpack as a measured optimization stage. It can optimize vertex/index data, quantize geometry, simplify meshes, merge compatible meshes, optimize animation data, and prune redundant nodes. Validate its output in Godot because mesh merging and node changes can affect modularity, animation, or interaction if used indiscriminately.

Godot integration should use native resources and nodes where possible:
- MeshInstance3D.
- StandardMaterial3D.
- ORMMaterial3D.
- ShaderMaterial when justified.
- Decal.
- MultiMeshInstance3D.
- Skeleton3D.
- AnimationPlayer.
- AnimationTree.
- CollisionObject3D family.
- Area3D.
- LOD/visibility systems.
- LightmapGI and other appropriate lighting tools.

4.9 FULL 3D QUALITY GATE

Do not mark an asset complete until it passes:
- Silhouette comparison.
- Multi-view proportion comparison.
- Component separation inspection.
- Material identity inspection.
- UV and texture inspection.
- Normal/tangent inspection.
- Lighting variation inspection.
- Rig deformation test.
- Clothing fit test.
- Collision and interaction test.
- LOD transition test.
- Godot import test.
- Performance and memory measurement.
- Source/derivative integrity check.

=======================================================================
5. PIPELINE B: HYBRID 3D STRUCTURE + 2D PAINTED ARTWORK
=======================================================================

FUNCTION
Create assets with real 3D volume and independent physical construction while using 2D painting as a major source of visual identity and detail. This pipeline must not be reduced to "a 3D model with a small decorative texture." Hand-painted artwork is a core production layer.

CORE TOOLS
- Blender: base geometry, UVs, baking, rigging, object separation, camera projections, and structural modeling.
  https://www.blender.org/
- Krita: hand-painted texture artwork, paint layers, masks, brushwork, material studies, and 2D overlays.
  https://krita.org/
  https://docs.krita.org/
- Ucupaint: layered material painting, texture masks, decals, and non-destructive layer workflows.
  https://github.com/ucupumar/ucupaint
- Material Maker: procedural base materials, hand-authored/procedural brushes, PBR maps, and reusable texture graphs.
  https://github.com/RodZill4/material-maker
- Godot 4.x: hybrid scene assembly and runtime integration.
  https://docs.godotengine.org/en/stable/
- meshoptimizer/gltfpack: optimize 3D source derivatives after validating the hybrid structure.
  https://github.com/zeux/meshoptimizer

5.1 REPRESENTATION RULE

Use 3D for:
- Main silhouette.
- Physical volume.
- Depth and parallax.
- Structural thickness.
- Major folds and raised forms.
- Independent moving parts.
- Deformation.
- Collision and attachment.
- Features that need to cast or receive meaningful dynamic shadows.

Use 2D painting for:
- Base color design.
- Fine surface texture.
- Painted material transitions.
- Stitching and markings.
- Dirt, dust, stains, and wear.
- Small scratches and surface imperfections.
- Fine shading and artistic accents.
- Decorative motifs.
- Surface-specific details.
- Selected facial or graphic details.
- Hand-painted environmental information.

Use 2D decals, overlays, or camera-facing artwork only when they preserve the intended perspective and do not create obvious pasted-on artifacts. A painted detail should follow the object's UVs or spatial placement correctly.

5.2 SILHOUETTE AND STRUCTURAL SEPARATION

The 3D silhouette must be established before painting. A beautiful texture cannot repair a structurally incorrect silhouette.

Keep independent:
- Anatomical body.
- Clothing layers.
- Equipment.
- Structural accessories.
- Moving components.
- Painted surface maps.
- Decal overlays.
- Transparent 2D elements.

A painted seam must not pretend to be a physically raised seam when the camera or lighting makes that distinction important. Conversely, do not create extra geometry for every tiny painted mark.

5.3 PAINTED MATERIAL AUTHORING

Use Krita for hand-authored albedo and surface artwork. Use Ucupaint for layered texture stacks and masks. Use Material Maker for procedural variation and reusable material graphs.

Build material appearance from a coherent combination of:
- Hand-painted albedo.
- PBR roughness.
- Normal detail.
- AO/cavity information.
- Height information when useful.
- Curvature-driven masks.
- Painted wear.
- Decals.
- Surface-specific color variation.

Preserve brushwork and intentional imperfections. Do not allow procedural texture generation to erase the hand-painted character of the asset.

5.4 2D-ON-3D DETAIL PLACEMENT

Use:
- UV texture painting.
- Projection painting.
- Decal placement.
- Texture masks.
- Trim sheets.
- Atlas regions.
- Vertex color masks.
- Object-space or world-space detail.
- Detail normal overlays.
- Material blending.
- Separate overlay meshes where actual depth or independent motion is needed.

Check texture alignment from all relevant camera angles. Avoid stretching, seams, floating decals, mismatched perspective, z-fighting, and inconsistent texel density.

5.5 HYBRID CHARACTERS

Maintain a real 3D anatomical body, independent 3D garments, and separate equipment. Use hand-painted 2D textures to create material identity and visual richness.

For each garment:
- Define its own silhouette.
- Define its physical thickness and fold structure.
- Keep it separate from the body.
- Paint fabric weave, seams, wear, dirt, and color variation.
- Ensure texture detail follows UVs and deformation.
- Preserve the garment's appearance across poses.

For facial identity:
- Preserve canonical facial geometry and landmarks.
- Use hand-painted texture details only where they remain stable under camera and lighting changes.
- Keep expression controls separate from permanent facial identity.
- Do not allow painted shadows to become mistaken for permanent anatomical features.

5.6 HYBRID ENVIRONMENTS

Use 3D terrain, buildings, trees, rocks, and props for spatial structure. Use painted materials and overlays for surface character. Use 2D cards or sprites for selected vegetation, distant scenery, decals, atmospheric details, or graphic effects when they fit the camera and lighting model.

A hybrid environment must have coherent depth, perspective, material response, and occlusion. Avoid the appearance of flat stickers pasted onto a 3D scene unless that is an intentional art direction.

5.7 HYBRID ANIMATION

Use 3D skeletal or object animation for the actual spatial movement of the structure. Use painted texture swaps, animated masks, 2D overlays, or hand-painted frame sequences for details that need artistic changes.

Do not force all animation into one representation. For example, a moving 3D object can have a 2D painted surface, while a separate hand-drawn effect can be animated independently. Coordinate pivots, attachment points, timing, and occlusion.

5.8 PERFORMANCE AND RESOURCE DESIGN

Share materials and texture resources when assets genuinely use the same surface definition. Use atlases and trim sheets where they preserve quality. Avoid redundant copies of the same texture. Use appropriate compression per texture type. Keep source artwork lossless where needed and produce optimized runtime derivatives.

Use MultiMesh for repeated compatible geometry, LOD for distance changes, and baked lighting for static scenes when appropriate. Keep high-quality versions available for close views and future improvements.

5.9 HYBRID QUALITY GATE

Validate:
- 3D silhouette and volume.
- Painted texture alignment.
- Material differentiation.
- UV continuity.
- Decal placement.
- Painted detail under multiple lights.
- 2D/3D depth integration.
- Body/clothing/equipment separation.
- Animation and attachment alignment.
- Collision and interaction.
- Runtime performance.
- Source artwork preservation.

=======================================================================
6. PIPELINE C: HAND-PAINTED 2D ASSET CONSTRUCTION
=======================================================================

FUNCTION
Create genuine 2D artwork whose primary visual quality comes from drawing, painting, shape design, shading, material-specific brushwork, and manually authored animation. The engine must support the artwork rather than replace it with 3D or unwanted procedural animation.

CORE TOOLS
- Krita: primary painterly artwork, layer management, brush engines, masks, reference images, and frame-by-frame animation support.
  https://krita.org/
  https://docs.krita.org/
- Pixelorama: open-source sprite and pixel-art editor, sprite sheets, frame animation, layers, and animation workflow.
  https://github.com/Orama-Interactive/Pixelorama
- Godot 4.x: SpriteFrames, AnimatedSprite2D, AnimationPlayer, Node2D, CanvasItem, TileMapLayer, physics, depth sorting, and runtime integration.
  https://docs.godotengine.org/en/stable/
- Synfig Studio: optional vector/bitmap animation tool for projects that explicitly benefit from its rigged/vector capabilities. It must not replace frame-by-frame drawing when hand-drawn animation is required.
  https://github.com/synfig/synfig

6.1 DRAWING AND SILHOUETTE

Begin with a clear hand-drawn silhouette. Establish proportions, contour rhythm, negative space, pose readability, and shape language before surface rendering.

Do not create a generic geometric mannequin and simply color it. Construction shapes may assist rough blocking, but final artwork must be resolved through intentional drawing and painting.

Use:
- Silhouette thumbnails.
- Gesture drawing.
- Construction landmarks.
- Shape refinement.
- Contour control.
- Line-weight hierarchy.
- Perspective construction.
- Value grouping.
- Color grouping.
- Layered shading.
- Material-specific brushwork.
- Edge control.
- Painted highlights.
- Painted occlusion.
- Surface texture.
- Controlled detail hierarchy.

A character must be recognizable in a solid black silhouette. The final drawing must retain its identity when color, lighting, and texture are removed.

6.2 SEPARATE BODY, CLOTHING AND OBJECT ARTWORK

Maintain distinct source layers and animation assets for:
- Underlying body.
- Clothing.
- Garment sections.
- Head and facial components where independent animation is needed.
- Accessories.
- Equipment.
- Held or attached objects.
- Foreground objects.
- Interactive props.
- Background artwork.

The body and clothing must have separate silhouettes and separate physical/gameplay representations. Clothing must not be permanently painted into the body if it needs independent movement, removal, damage-state variation, or different physical response.

Use a layered character construction with consistent overlap rules. Preserve hidden anatomy when it is required for alternate outfits or animation continuity. Do not create arbitrary fragments that make drawing and animation harder; separate elements according to actual movement and interaction.

6.3 HAND-PAINTED MATERIAL IDENTITY

Use different brushwork and value behavior for different materials:
- Metal: controlled hard highlights, edge wear, directional scratches, oxidation/color variation.
- Fabric: woven texture, fold gradients, soft edge transitions, seam details.
- Leather: grain, crease patterns, restrained highlights.
- Rubber: subdued reflectance and fine texture.
- Wood: directional grain and structural variation.
- Stone: irregular value breakup, strata, granular texture.
- Soil: layered color, compacted areas, moisture variation.
- Skin: subtle hue shifts, soft transitions, form shading.
- Foliage: leaf grouping, translucency cues, directional structure.

These are visual authoring principles, not mandatory style presets. Match the chosen project's art direction and references.

6.4 CHARACTER CONSISTENCY SHEETS

For every recurring character, maintain:
- Front/side/rear turnaround.
- Three-quarter views.
- Neutral pose.
- Proportion sheet.
- Facial expression sheet.
- Eye design sheet.
- Clothing breakdown.
- Accessory breakdown.
- Color/material swatches.
- Silhouette sheet.
- Key animation poses.
- Approved alternate outfits.

Use these as canonical guides for all future drawings. Overlay new drawings against the canonical model sheet. Check head size, shoulder width, torso length, pelvis position, limb length, hand/foot size, facial spacing, and distinctive contour features.

6.5 FRAME-BY-FRAME ANIMATION

Hand-drawn frame-by-frame animation is the primary method whenever requested.

Use:
- Key poses.
- Breakdown poses.
- In-betweens.
- Timing charts.
- Spacing charts.
- Onion skinning.
- Contact poses.
- Anticipation.
- Follow-through.
- Overlap.
- Arcs.
- Ease-in/ease-out.
- Squash and stretch when appropriate.
- Consistent pivots.
- Stable proportions.
- Clean silhouette transitions.

Do not automatically interpolate drawings in ways that deform the intended artwork. Do not substitute skeletal animation for handcrafted frames unless explicitly authorized.

Krita onion-skin support is useful for seeing neighboring frames during animation. Pixelorama is useful for sprite-oriented and pixel-art workflows. Select the tool according to the art form rather than forcing one editor onto every project.

6.6 INDEPENDENT OBJECT ANIMATION

Every independently moving object must be separated from static background art. Use independent nodes, sprites, animation resources, and collision objects.

Examples:
- A door is separate from the wall.
- A movable container is separate from the floor.
- A character is separate from foreground scenery.
- A tree that reacts to wind may have separate animated foliage or branches.
- An interactive prop is separate from decorative background painting.

Use carefully designed pivots and attachment points. Preserve visual continuity at connection boundaries. Avoid gaps, accidental overlaps, and inconsistent drawing alignment.

6.7 GODOT 2D INTEGRATION

Use appropriate Godot systems:
- Sprite2D.
- AnimatedSprite2D.
- SpriteFrames.
- AnimationPlayer.
- AnimationTree when useful for state coordination, not as a replacement for hand-drawn frames.
- Node2D.
- CanvasItem.
- TileMapLayer.
- CanvasLayer.
- Parallax2D.
- Y-sort and z-index.
- Area2D.
- CharacterBody2D.
- RigidBody2D.
- StaticBody2D.
- AnimatableBody2D.
- CollisionShape2D.
- CollisionPolygon2D.

Keep static background painting separate from interactive objects. Use foreground/midground/background layers and parallax only where it improves depth and composition.

6.8 2D TEXTURE AND SPRITE OPTIMIZATION

Use:
- Sprite atlases.
- Texture reuse.
- Efficient SpriteFrames resources.
- Consistent frame dimensions when useful.
- Tight sprite bounds where safe.
- Appropriate filtering.
- Appropriate image compression.
- Mipmaps when the camera scale requires them.
- Reduced redundant transparent margins.
- Reuse of unchanged animation components where visually valid.
- Visibility-aware updates.
- Correct canvas ordering.

Do not indiscriminately apply 3D texture compression to painterly 2D images. Inspect artifacts at the actual gameplay scale. Preserve source artwork and create runtime derivatives.

6.9 2D QUALITY GATE

Validate:
- Silhouette readability.
- Character proportions.
- Model-sheet consistency.
- Frame-to-frame identity.
- Layer separation.
- Clothing/body separation.
- Material-specific brushwork.
- Pivot consistency.
- Contact frames.
- Sprite alignment.
- Animation timing.
- Collision boundaries.
- Draw order.
- Parallax and depth.
- Runtime memory and frame performance.

=======================================================================
7. SHARED ANIMATION, PHYSICS AND INTERACTION SYSTEM
=======================================================================

This section is shared across all pipelines. The visual representation differs, but gameplay movement and interaction must remain coherent.

The animation system must never be allowed to corrupt authoritative gameplay physics. The physics system must never force the artwork to lose its intended identity or quality. Use a clear separation between visual presentation, collision representation, gameplay state, and physical simulation.

7.1 CHARACTER MOVEMENT AND ANIMATION SYNCHRONIZATION

Movement and visual animation must remain synchronized.

Validate:
- Foot contact matches actual movement.
- Landing frames match actual ground contact.
- Turning animation matches movement direction.
- Jump pose matches vertical velocity and grounded state.
- Character lean corresponds to acceleration and turning.
- Object interaction matches character position.
- Hand/foot contact aligns with interaction points.
- Movement transitions do not create visual sliding.
- Animation blending does not change gameplay velocity unexpectedly.
- Root motion, if used, has an explicit authority model.

Use animation state machines, blend spaces, animation events, and physics interpolation where appropriate. Establish one authoritative movement/physics source. Do not let two independent systems fight over the same transform.

7.2 PHYSICS/VISUAL SEPARATION

Keep visual meshes/sprites separate from collision shapes and gameplay logic.

Use simplified collision proxies when they accurately represent gameplay contact. Do not automatically derive complex collision polygons from every visible detail.

For 3D, use suitable Godot physics bodies, areas, joints, and collision shapes. For 2D, use CharacterBody2D, RigidBody2D, StaticBody2D, AnimatableBody2D, Area2D, and suitable collision shapes.

Collision geometry should match gameplay needs, not every decorative pixel or polygon.

7.3 BODY, CLOTHING AND EQUIPMENT RESPONSE

The character body, clothing, and equipment must be separate systems when independent response is required.

Define:
- Attachment points.
- Parent/child transforms.
- Local coordinate conventions.
- Collision layers and masks.
- Contact areas.
- Physical constraints.
- Animation dependencies.
- Visibility and occlusion rules.
- Detachment/reattachment states when the game design requires them.

Different components may react differently to environmental contact or gameplay events. Keep those responses abstractly data-driven and project-defined. Do not hard-code one universal response for all materials or objects.

7.4 INTERACTION POINTS

Create dedicated interaction points and sockets:
- Hand attachment.
- Foot contact.
- Grip/contact anchor.
- Door hinge.
- Container handle.
- Tool/prop anchor.
- Equipment attachment.
- Surface contact.
- Pivot/rotation anchor.
- Animation event anchor.

Each interaction point must have a stable name, transform, orientation, and owner. Use snapping tolerances and validation to prevent objects from floating, clipping, snapping incorrectly, or changing position unexpectedly.

7.5 PHYSICAL MATERIAL RESPONSE

Use material-aware physical properties where relevant:
- Mass.
- Center of mass.
- Friction.
- Bounce.
- Linear damping.
- Angular damping.
- Surface type.
- Contact response.
- Breakable/rigid/soft/animated classification.

Do not simulate details that do not improve the player's perception or gameplay. Conversely, do not disable required physical response simply to meet a generic optimization rule.

7.6 SECONDARY MOTION

Use an appropriate combination of:
- Authored animation.
- Bone constraints.
- Inverse kinematics.
- Spring-like motion.
- Physical simulation.
- Animation-driven procedural offsets.
- Cloth/hair/soft-body techniques where appropriate.
- Hand-drawn secondary frames in 2D.

Use secondary motion to communicate weight, inertia, contact, and material behavior. Keep the system stable and predictable.

7.7 3D ANIMATION TOOLS AND GODOT SYSTEMS

- Blender armatures and animation actions for authoring.
- Godot Skeleton3D for skeleton runtime.
- AnimationPlayer for authored animation tracks.
- AnimationTree for advanced transitions and blending.
- Shape keys/blend shapes for controlled deformation and expressions.
- Inverse kinematics for contact and pose adjustment where appropriate.
- PhysicalBone3D only for body sections that genuinely need physical simulation.
- glTF animation import/export with validation.

7.8 2D ANIMATION TOOLS AND GODOT SYSTEMS

- Krita for hand-drawn frame production and onion skinning.
- Pixelorama for sprite animation and sprite sheets.
- AnimatedSprite2D and SpriteFrames for frame playback.
- AnimationPlayer for coordinating properties, timing, and events.
- AnimationTree only when it supports state coordination without replacing the artwork.
- Node2D transforms for independent object movement.
- Area2D and physics bodies for detection and contact.

7.9 PHYSICS AND ANIMATION TESTS

Test:
- Foot sliding.
- Ground penetration.
- Floating feet.
- Incorrect landing timing.
- Misaligned pivots.
- Object snapping errors.
- Collision tunneling.
- Unexpected transform jumps.
- Unstable joints.
- Animation state conflicts.
- Clothing intersections.
- Accessory detachment.
- Incorrect draw order.
- Physics interpolation artifacts.
- Excessive active simulation.
- Deterministic interaction state transitions where required.

=======================================================================
8. TECHNICAL KEYWORD LIBRARY: REALISM AND VISUAL FIDELITY
=======================================================================

This glossary is an operational vocabulary, not a list of magic prompt words. The AI must understand each term, identify the relevant stage of the asset pipeline, and use the technique only when it improves the requested result.

The terms are deliberately concise. Most are two to four words. The application should search official documentation, research papers, technical art breakdowns, GitHub repositories, Blender resources, Godot documentation, and validated production workflows for additional terms and techniques.

8.1 SILHOUETTE AND FORM
- Silhouette Refinement: improve the outer contour and recognition.
- Shape Language: maintain coherent form characteristics.
- Negative Space: control gaps between forms.
- Contour Rhythm: create intentional contour variation.
- Form Hierarchy: distinguish primary and secondary volumes.
- Proportion Landmarks: preserve measurable body locations.
- Volume Blocking: establish major three-dimensional masses.
- Edge Flow: guide topology and deformation.
- Bevel Control: create believable edge transitions.
- Support Loops: preserve intended hard-surface form.
- Weighted Normals: improve shading across hard surfaces.
- Custom Normals: control surface shading direction.
- Retopology Flow: create clean usable topology.
- Curvature Continuity: maintain smooth form transitions.
- Contact Geometry: define actual physical intersections.

8.2 PBR MATERIALS
- Physically Based Rendering: consistent material/light interaction.
- Base Color Albedo: material color without baked lighting.
- Metallic Workflow: define metallic surface response.
- Roughness Variation: break uniform surface response.
- Specular Response: control reflected highlights.
- Fresnel Effect: angle-dependent reflectance behavior.
- Index Refraction: describe optical bending in transparent materials.
- Subsurface Scattering: simulate light scattering beneath surfaces.
- Thin Film Interference: model selected iridescent effects.
- Anisotropic Reflection: directional surface reflection.
- Clearcoat Layer: add a secondary glossy layer.
- Sheen Response: represent fabric-like grazing highlights.
- Transmission Depth: control light passing through material.
- Energy Conservation: keep physically plausible light response.
- Material Layering: combine distinct surface layers.
- ORM Packing: combine occlusion roughness metallic maps.

8.3 TEXTURE AND MICRODETAIL
- Tangent Normal Map: encode fine surface orientation.
- Detail Normal Map: layer high-frequency surface relief.
- Bent Normal Map: encode average occlusion direction.
- Height Map: store surface elevation information.
- Parallax Occlusion Mapping: create view-dependent surface depth.
- Relief Mapping: represent apparent surface relief.
- Curvature Mask: isolate convex/concave regions.
- Cavity Map: emphasize small recessed features.
- Thickness Map: encode approximate material thickness.
- Position Map: store spatial position information.
- Ambient Occlusion Bake: precompute local occlusion.
- High-to-Low Baking: transfer detail to optimized geometry.
- Surface Microvariation: prevent uniform material appearance.
- Procedural Grunge: generate controlled surface irregularity.
- Directional Scratches: align wear with physical use.
- Edge Wear Mask: localize exposed-edge wear.
- Decal Layering: add localized surface information.
- Trim Sheet: reuse detailed material strips.
- Texture Atlas: combine compatible texture regions.
- Texel Density: control texture detail per surface area.
- UV Seam Placement: hide seams in logical locations.
- UV Distortion: measure unwanted texture stretching.
- Mipmapped Textures: preserve sampling quality across distance.
- Texture Streaming: load texture detail by need.
- Virtual Texturing: manage large texture sets where supported.
- Texture Arrays: group compatible texture resources.

8.4 LIGHTING AND IMAGE FORMATION
- Global Illumination: model indirect light transport.
- Baked Indirect Lighting: precompute static indirect light.
- Contact Shadows: ground objects at intersections.
- Soft Shadow Penumbra: create realistic shadow transitions.
- Reflection Probe: capture local environmental reflections.
- Screen Space Reflection: estimate visible screen-space reflections.
- Image Based Lighting: illuminate from environment maps.
- High Dynamic Range: preserve broad luminance range.
- Exposure Adaptation: control camera exposure response.
- Filmic Tone Mapping: compress display luminance gracefully.
- Color Management: preserve intended color response.
- Volumetric Lighting: represent light scattering in participating media.
- Atmospheric Perspective: fade distant forms through atmosphere.
- Depth Fog: vary atmospheric density with depth.
- Shadow Bias: prevent common shadow artifacts.
- Lightmap UV: prepare static geometry for baked lighting.
- Radiance Cache: reuse indirect lighting information where supported.
- Screen Space AO: estimate local occlusion in screen space.
- Multi-Bounce AO: approximate repeated occlusion effects.

8.5 ENVIRONMENT AND TERRAIN
- Height-Based Blending: mix terrain materials by elevation.
- Slope-Based Blending: mix materials by surface angle.
- Triplanar Mapping: project textures without conventional UVs.
- Vertex Painting: author per-vertex material masks.
- Terrain Splatmap: blend multiple terrain layers.
- World Space Texture: align detail in world coordinates.
- Erosion Patterns: create natural terrain structure.
- Sediment Layering: represent deposited material layers.
- Rock Stratification: create geological banding.
- Foliage Instancing: efficiently repeat vegetation.
- Density Distribution: control object placement density.
- Biome Masking: vary environment by ecological region.
- Wind Deformation: animate vegetation response.
- Impostor Baking: represent distant objects with baked views.
- Clustered LOD: simplify geometry by spatial clusters.
- Occlusion Culling: avoid hidden geometry work.
- Frustum Culling: skip objects outside camera view.
- Hierarchical LOD: simplify grouped distant structures.
- Parallax Layering: create depth from scrolling layers.

8.6 SKIN, FACE AND EYES
- Subsurface Skin: simulate light scattering in skin.
- Skin Roughness: define skin surface response.
- Pore Detail: add fine skin surface texture.
- Micro Normal: represent fine skin relief.
- Facial Landmarks: preserve stable facial geometry.
- Blend Shapes: animate facial shape variations.
- Corrective Shapes: repair deformation at extreme poses.
- Eye Socket Depth: preserve eye placement in head volume.
- Eyelid Thickness: maintain convincing eyelid structure.
- Corneal Highlight: represent eye-surface reflections.
- Iris Parallax: create layered iris depth.
- Gaze Direction: control eye orientation.
- Expression Controls: animate face without redesign.
- Facial Action Units: describe expression muscle actions.
- Landmark Alignment: compare facial feature positions.
- Shape Consistency: preserve facial identity across views.

8.7 ANIMATION AND PHYSICS
- Motion Arcs: preserve coherent movement paths.
- Pose-to-Pose: define key poses first.
- Timing Charts: specify frame timing.
- Spacing Charts: control motion distance per frame.
- Follow Through: continue secondary motion after main action.
- Overlapping Action: stagger connected movement.
- Anticipation Pose: prepare movement visually.
- Contact Pose: define actual physical contact.
- Root Motion: derive movement from animation.
- Motion Warping: adapt animation to target position.
- Inverse Kinematics: solve joint placement from endpoints.
- Foot Planting: keep feet stable on ground.
- Ground Alignment: match character to surface.
- Animation Blending: combine compatible movement states.
- Physics Interpolation: smooth fixed-step motion.
- Constraint Solver: maintain physical relationships.
- Center of Mass: define balance and weight.
- Collision Proxy: simplify physical representation.
- Attachment Socket: define stable component attachment.
- Secondary Motion: add delayed physical response.
- State Machine: manage animation/gameplay states.

8.8 2D ART AND ANIMATION
- Hand Painted Albedo: manually paint base surface color.
- Layer Masking: isolate editable image regions.
- Alpha Masking: control transparent coverage.
- Onion Skinning: compare adjacent animation frames.
- Sprite Atlas: pack multiple sprites efficiently.
- Frame Registration: align frames consistently.
- Pivot Consistency: preserve rotation/attachment origin.
- Silhouette Continuity: preserve shape through animation.
- Line Weight: control contour emphasis.
- Value Grouping: organize light and dark masses.
- Edge Control: vary hard and soft boundaries.
- Brush Grain: create material-specific brush texture.
- Painted Occlusion: manually describe contact shading.
- Parallax Scrolling: move layers at different rates.
- Y Sorting: order objects by vertical position.
- Canvas Layering: separate screen-space and world-space artwork.

8.9 OPTIMIZATION AND VALIDATION
- Draw Call Batching: reduce compatible submission overhead.
- Vertex Cache Optimization: improve vertex reuse.
- Index Buffer Optimization: improve index ordering.
- Mesh Quantization: reduce geometric data precision/storage.
- Animation Quantization: compress animation data.
- Geometry Simplification: reduce unnecessary mesh complexity.
- Texture Compression: reduce stored or runtime texture cost.
- Occlusion Culling: skip hidden objects.
- Visibility Range: vary representation by distance.
- Frame Time Profiling: measure per-frame cost.
- GPU Profiling: locate graphics bottlenecks.
- CPU Profiling: locate logic and simulation bottlenecks.
- Memory Profiling: measure runtime allocations.
- Perceptual Error: measure visible quality loss.
- Regression Testing: detect quality regressions.
- Reference Comparison: evaluate against canonical references.

IMPORTANT KEYWORD USAGE RULE
Do not append every keyword to every prompt. Select terms based on the asset, material, camera, renderer, target platform, and desired realism. The system must explain internally why a technique is relevant, what it changes, what data it requires, and what cost it introduces.

=======================================================================
9. TECHNICAL KEYWORD LIBRARY: CHARACTER IDENTITY AND DESIGN ACCURACY
=======================================================================

These terms support character consistency rather than photorealism. They apply to all three pipelines.

9.1 CHARACTER SHAPE
- Canonical Turnaround: approved multi-view character reference.
- Silhouette Lock: preserve the approved outer contour.
- Proportion Lock: preserve measured body relationships.
- Landmark Map: store stable anatomical positions.
- Shape Descriptor: encode characteristic form information.
- Contour Matching: compare outer shape profiles.
- Pose Normalization: align poses for comparison.
- Camera Calibration: preserve comparable view geometry.
- Orthographic Reference: remove perspective distortion.
- Three-Quarter View: validate intermediate volume.
- Negative Space Map: preserve characteristic gaps.
- Asymmetry Profile: preserve intentional asymmetry.
- Body Ratio Sheet: record relative body dimensions.
- Head Ratio: preserve head-to-body relationship.
- Limb Proportion: preserve limb lengths and volumes.

9.2 FACE IDENTITY
- Facial Landmark Map: preserve feature coordinates.
- Eye Spacing: preserve distance between eyes.
- Eye Shape: preserve eyelid and eye contour.
- Jawline Profile: preserve jaw contour.
- Cheek Structure: preserve cheek volume.
- Nose Profile: preserve nose shape.
- Mouth Geometry: preserve mouth structure.
- Brow Shape: preserve brow design.
- Ear Placement: preserve ear location and size.
- Neutral Expression: define canonical facial baseline.
- Expression Rig: move expressive components.
- Gaze Control: animate eye direction.
- Identity Invariants: define unchanging facial traits.
- Expression Variables: define permitted facial changes.

9.3 3D IDENTITY
- Rest Pose: canonical skeleton pose.
- Bone Naming: stable skeleton conventions.
- Skin Weighting: control mesh deformation.
- Joint Placement: preserve articulation anatomy.
- Corrective Blendshape: repair deformation.
- Shape Key Library: store controlled shape variants.
- Multi View Validation: compare all canonical views.
- Deformation Test: check identity during movement.
- Garment Fit: preserve body/clothing relationship.
- Attachment Registry: track equipment sockets.

9.4 2D IDENTITY
- Model Sheet: canonical drawn character reference.
- Turnaround Sheet: front/side/rear artwork.
- Expression Sheet: approved facial states.
- Pose Sheet: approved body poses.
- Frame Registration: align sequential drawings.
- Onion Skin: compare neighboring frames.
- Layer Naming: preserve artwork structure.
- Pivot Registry: preserve object origins.
- Color Key: preserve material/color identity.
- Silhouette Overlay: compare shape consistency.

9.5 IDENTITY VALIDATION
- Landmark Error: measure feature displacement.
- Silhouette IoU: compare silhouette overlap.
- Contour Distance: measure contour deviation.
- Proportion Error: compare body ratios.
- Pose Aware Match: compare equivalent poses.
- View Condition Match: compare equivalent cameras.
- Identity Regression: detect unintended drift.
- Canonical Reference: compare to approved source.
- Versioned Approval: record authorized changes.
- Human Review: resolve ambiguous identity differences.

The application must not treat one similarity score as universal truth. Use separate measurements for silhouette, anatomy, face, costume, and materials. Report discrepancies by feature and severity.

=======================================================================
10. CONTINUOUS REALISM RESEARCH AND KEYWORD DISCOVERY
=======================================================================

The technical vocabulary must evolve. The application must not treat this document as a closed list.

Build a research subsystem that discovers additional rendering, modeling, texturing, lighting, animation, and optimization methods from:
- Official Blender documentation.
- Official Godot documentation.
- Material Maker documentation and repository.
- Krita documentation.
- Pixelorama repository/documentation.
- meshoptimizer documentation and repository.
- Terrain3D documentation and repository.
- Peer-reviewed computer graphics papers.
- Technical art breakdowns.
- Open-source project repositories.
- Shader and material research.
- Production case studies with reproducible techniques.

For every discovered technique, store:
1. Exact technical term.
2. Short definition.
3. What visual or technical problem it solves.
4. Required inputs and data.
5. Compatible tools and engine versions.
6. Whether it is geometry, texture, material, lighting, animation, or optimization.
7. Expected visual improvement.
8. Runtime CPU/GPU cost.
9. Storage/memory impact.
10. Authoring complexity.
11. Known artifacts and failure cases.
12. License and source.
13. Reproducible test asset.
14. Validation result.
15. Date and version checked.

Do not adopt a technique merely because a repository or video claims it is realistic. Reproduce it on a test asset, compare it against the baseline, measure cost, and inspect the result in Godot.

Search for combinations, not only isolated keywords. For example, a realistic painted metal result may combine curvature masks, edge wear, roughness breakup, baked normals, material layering, and lighting validation. The exact combination depends on the asset.

Maintain a technique registry with statuses:
- DISCOVERED.
- DOCUMENTED.
- PROTOTYPED.
- VISUALLY VALIDATED.
- PERFORMANCE VALIDATED.
- PRODUCTION APPROVED.
- DEPRECATED.

New techniques must not silently modify all existing projects. Add them as versioned options and test them against representative assets first.

=======================================================================
11. TOOLS, REPOSITORIES AND INTEGRATION POLICY
=======================================================================

The following are initial candidate tools. Verify current maintenance, supported versions, platform compatibility, license, and integration requirements before installation or production use.

CORE AUTHORING
1. Blender
   https://www.blender.org/
   https://docs.blender.org/manual/en/latest/
   Use for modeling, sculpting, UVs, baking, rigging, animation, geometry nodes, Python automation, and source asset management.

2. Krita
   https://krita.org/
   https://docs.krita.org/
   Use for painterly artwork, hand-painted textures, masks, layers, reference boards, and frame animation workflows.

3. Pixelorama
   https://github.com/Orama-Interactive/Pixelorama
   Use for sprite art, pixel art, frame animation, sprite sheets, and related 2D production.

4. Material Maker
   https://github.com/RodZill4/material-maker
   https://www.materialmaker.org/
   Use for procedural PBR materials, texture graphs, brushes, and reusable surface libraries.

5. Ucupaint
   https://github.com/ucupumar/ucupaint
   https://extensions.blender.org/add-ons/ucupaint/
   Use for layered painting, masks, decals, and material authoring inside Blender.

OPTIMIZATION AND ASSET PIPELINE
6. meshoptimizer / gltfpack
   https://github.com/zeux/meshoptimizer
   https://meshoptimizer.org/
   Use for measured mesh, geometry, glTF, and animation optimization.

ENVIRONMENT
7. Terrain3D
   https://github.com/TokisanGames/Terrain3D
   Use for editable terrain systems. Verify the exact plugin build against the project's Godot version and target platforms.

8. Terrain3D Scatter
   https://github.com/aL1-robot/terrain3d_scatter
   Use for terrain-aware rule-based placement, instancing, LOD, and baked impostors where compatible. Verify dependency versions and project suitability.

ANIMATION
9. Synfig Studio
   https://github.com/synfig/synfig
   Optional vector/bitmap animation workflow. Use only when its animation model fits the project. Do not use it to replace hand-drawn frame animation when the latter is required.

TESTING
10. GdUnit4
    https://github.com/godot-gdunit-labs/gdUnit4
    Use for Godot tests, scene testing, assertions, mocks, and automated regression testing. Verify compatibility with the project's exact Godot version.

ENGINE
11. Godot Engine
    https://godotengine.org/
    https://docs.godotengine.org/en/stable/
    Use as the primary runtime and integration environment.

INTEGRATION REQUIREMENTS
- Prefer official documentation and maintained repositories.
- Pin tool/plugin versions per project.
- Verify license and asset-license compatibility separately.
- Avoid installing tools solely because they appear in a list.
- Do not download large models or toolchains before hardware and storage audits.
- Use isolated environments where appropriate.
- Record install commands, versions, checksums where useful, and configuration.
- Keep integrations replaceable behind stable internal interfaces.
- Preserve source files and generated outputs separately.
- Provide a fallback workflow if an optional integration is unavailable.
- Never silently substitute a different tool or output format.

=======================================================================
12. GODOT RUNTIME INTEGRATION AND PROJECT RESOURCE MODEL
=======================================================================

Godot is the target engine, not a reason to artificially reduce ambition. Use its native systems and supported extensions intelligently.

12.1 ASSET RESOURCE STRUCTURE

Use a consistent structure such as:

/assets
  /characters
    /character_id
      /identity
      /references
      /models
      /body
      /clothing
      /equipment
      /materials
      /textures
      /rigs
      /animations
      /collisions
      /exports
      /qa
  /environment
    /terrain
    /vegetation
    /architecture
    /props
    /materials
    /textures
  /2d
    /characters
    /objects
    /backgrounds
    /foregrounds
    /spritesheets
    /animations
  /hybrid
    /models
    /painted_textures
    /decals
    /overlays
  /shared
    /materials
    /brushes
    /texture_graphs
    /rigs
    /animation_resources
    /shaders
  /tools
  /tests
  /documentation
  /licenses
  /reports

Adapt this structure to the existing repository rather than duplicating or breaking established project paths.

12.2 SOURCE AND RUNTIME DERIVATIVES

Maintain:
- Editable source model.
- High-quality source textures.
- High-poly/sculpt source when relevant.
- UV and bake data.
- Rig and animation source.
- Painted source artwork.
- Export-ready GLB or image assets.
- Godot imported resources.
- Platform-specific optimized derivatives.
- QA captures and measurements.

Never overwrite the only source with a compressed or simplified export.

12.3 GODOT NATIVE RESOURCE SELECTION

Choose nodes and resources according to actual requirements:
- MeshInstance3D and ArrayMesh for 3D geometry.
- StandardMaterial3D / ORMMaterial3D for common PBR workflows.
- ShaderMaterial for custom effects.
- Decal for localized surface information.
- MultiMeshInstance3D for repeated geometry.
- Skeleton3D and Skin for skeletal deformation.
- AnimationPlayer and AnimationTree for animation control.
- StaticBody3D, CharacterBody3D, RigidBody3D, AnimatableBody3D, Area3D for 3D gameplay.
- Sprite2D, AnimatedSprite2D, SpriteFrames, AnimationPlayer for 2D visuals.
- Node2D, CanvasItem, CanvasLayer, Parallax2D, TileMapLayer for 2D scene composition.
- StaticBody2D, CharacterBody2D, RigidBody2D, AnimatableBody2D, Area2D for 2D gameplay.

Use the official documentation for the exact engine version. Do not assume a class, property, rendering feature, or plugin API exists in every Godot release.

12.4 RENDERER AND OUTPUT CONFIGURATION

The application must support the capabilities available in the selected Godot renderer and target platform. It must not globally disable advanced features. It should inspect the project, identify feature compatibility, and choose an implementation that preserves the requested result.

Provide independent settings for:
- Output resolution.
- Render scale where appropriate.
- Texture quality.
- Shadow quality.
- LOD selection.
- View distance.
- Reflection quality.
- Anti-aliasing.
- Post-processing.
- Vegetation density.
- Lighting mode.
- Material detail.
- Animation update policy.

Do not conflate these settings. Changing output resolution must not silently alter character proportions, source textures, material definitions, or asset construction.

=======================================================================
13. PERFORMANCE, STORAGE AND QUALITY OPTIMIZATION
=======================================================================

Optimization is a measured engineering process, not a blanket restriction.

13.1 MEASURE FIRST

Capture:
- CPU frame time.
- GPU frame time.
- Draw calls.
- Visible object count.
- Triangle/vertex count.
- Texture memory.
- Mesh memory.
- Animation cost.
- Physics cost.
- Shader complexity.
- Scene load time.
- Import time.
- Package size.
- Streaming behavior.
- Device temperature and sustained performance where available.

Identify the actual bottleneck before changing the asset.

13.2 OPTIMIZATION OPTIONS

Use as appropriate:
- Mesh LOD.
- HLOD.
- Impostors.
- Occlusion culling.
- Frustum culling.
- Visibility ranges.
- MultiMesh instancing.
- Texture atlases.
- Trim sheets.
- Shared materials.
- Texture compression.
- Mipmaps.
- Texture streaming.
- Mesh quantization.
- Index/vertex cache optimization.
- Animation compression.
- Baked lighting.
- Static batching or compatible batching.
- Simplified collision proxies.
- Physics sleep/activation.
- Visibility-based updates.
- Reduced unnecessary redraws.
- Asset reuse.
- Asynchronous loading.

Do not apply an optimization if it visibly damages the requested result or breaks interactions. Compare before and after.

13.3 PERCEPTUAL OPTIMIZATION

Prioritize what the player can actually perceive:
- Silhouette.
- Material separation.
- Contact and grounding.
- Facial identity.
- Large and medium surface forms.
- Lighting readability.
- Texture detail at gameplay distance.
- Animation quality.
- Object interaction.

Do not spend large resources on details that cannot be seen in the intended camera. Do not remove details that are central to the asset's identity.

13.4 QUALITY PROFILES

Create configurable project profiles, not permanent restrictions:
- BASELINE.
- HIGH QUALITY.
- VERY HIGH QUALITY.
- CINEMATIC / PRESENTATION.
- CUSTOM.

Each profile may select output resolution, LOD, texture variants, shadow settings, and effects. The player or project owner may choose available settings according to hardware. Preserve the full source quality regardless of runtime profile.

=======================================================================
14. AUTOMATED QUALITY ASSURANCE AND VISUAL REGRESSION
=======================================================================

Use the production loop:

GENERATE
Create the source asset and metadata.

INSPECT
Inspect silhouette, proportions, geometry, materials, layers, rigging, and source structure.

COMPARE
Compare against canonical references and project standards.

DETECT
Identify visual, structural, animation, interaction, and performance defects.

CORRECT
Change only the defective components. Preserve approved features.

OPTIMIZE
Generate measured runtime derivatives.

VERIFY
Import and test inside the actual Godot project.

ACCEPT
Record evidence, metrics, versions, and approval.

14.1 VISUAL TEST MATRIX

For 3D:
- Front, side, rear, three-quarter.
- Neutral and key poses.
- Flat silhouette.
- Neutral material preview.
- Multiple lighting environments.
- Close, medium, and gameplay distance.
- LOD transitions.
- Animation deformation.
- Body/clothing/equipment separation.

For hybrid:
- All 3D checks.
- Painted texture alignment.
- Decal/overlay behavior.
- Texture response under changing lights.
- 2D/3D depth consistency.
- Painted details during deformation.

For 2D:
- Silhouette thumbnails.
- Canonical model-sheet comparison.
- Frame-by-frame overlay.
- Pivot alignment.
- Layer visibility.
- Different animation states.
- Background/foreground ordering.
- Collision overlay.

14.2 TECHNICAL TESTS

Test:
- Import success.
- Resource references.
- Missing textures.
- Broken materials.
- Incorrect normals.
- UV errors.
- Skeleton naming.
- Animation naming.
- Frame timing.
- Collision alignment.
- Attachment transforms.
- Scene dependencies.
- Runtime memory.
- Frame time.
- Package size.
- Platform export.
- License metadata.

14.3 AUTOMATION

Use GdUnit4 for suitable automated Godot tests. Add project-specific scripts for asset validation, naming checks, metadata validation, reference comparison, and export verification.

A passing automated test does not prove artistic quality. Combine automated metrics with rendered evidence and human review.

=======================================================================
15. CONTINUOUS LEARNING, PROJECT MEMORY AND VERSION CONTROL
=======================================================================

The application must learn the project's technical standards and approved visual identity without corrupting canonical references or silently retraining itself on unapproved results.

Maintain separate memory domains:
- Project art direction.
- Character identity records.
- Asset construction standards.
- Material library.
- Texture/brush library.
- Rig library.
- Animation library.
- Tool integrations.
- Technical keyword registry.
- QA history.
- Performance measurements.
- License/provenance records.

Every learned item must have source, date, version, confidence, and approval state.

Use version control for:
- Prompts/instructions.
- Material graphs.
- Blender scripts.
- Godot resources.
- Character identity records.
- Reference sheets.
- Asset metadata.
- QA reports.
- Tool configuration.

Do not commit huge generated binaries indiscriminately. Use an appropriate asset storage/versioning strategy. Preserve reproducibility and the ability to restore prior approved states.

When the system discovers a better method:
1. Document it.
2. Build a small representative test.
3. Compare against the current baseline.
4. Measure visual improvement.
5. Measure storage and runtime cost.
6. Check tool compatibility.
7. Check license.
8. Approve or reject.
9. Add it to the technique registry.
10. Update the relevant pipeline instructions only after validation.

=======================================================================
16. LICENSE, PROVENANCE AND REFERENCE SAFETY
=======================================================================

Track licenses for tools, plugins, code, textures, brushes, models, reference images, and generated outputs separately.

Do not assume that an open-source tool's code license also covers every community asset or downloadable resource.

Record:
- Source URL.
- Author/creator.
- License name and version.
- Attribution requirements.
- Commercial-use permission.
- Modification permission.
- Redistribution permission.
- Asset-specific restrictions.
- Date checked.

Use user-provided references according to the user's instructions. Do not copy protected character designs or proprietary assets into a commercial project without permission. Learn general construction principles, material behavior, anatomy, and technical methods rather than reproducing protected content.

=======================================================================
17. IMPLEMENTATION ORDER FOR THE EXISTING APPLICATION
=======================================================================

The application must first inspect its current architecture, code, installed tools, repository state, and existing asset pipeline. Do not assume that the application is empty.

PHASE 1: AUDIT
- Inspect repository and current architecture.
- Identify current AI/model adapters.
- Identify asset storage and project memory.
- Identify Godot version and integrations.
- Identify Blender availability and version.
- Identify Python/runtime environment.
- Identify current QA and export systems.
- Identify hardware and storage constraints.
- Identify existing working features.
- Produce a concise audit and implementation plan.

PHASE 2: UNIFIED ASSET DATA MODEL
Implement shared records for:
- Asset identity.
- Character identity.
- Silhouette references.
- Component hierarchy.
- Materials.
- Textures.
- Animation.
- Physics/interaction.
- Source/derivative paths.
- Tool versions.
- License metadata.
- QA results.
- Performance metrics.

PHASE 3: THREE PIPELINE ADAPTERS
Implement the full 3D, hybrid 3D+2D, and hand-painted 2D workflows behind shared interfaces. Each pipeline must be independently selectable, but all must use the same identity, metadata, QA, memory, and optimization infrastructure.

PHASE 4: CHARACTER IDENTITY SYSTEM
Implement canonical reference sheets, landmark records, silhouette comparison, proportion validation, expression controls, versioned approvals, and identity regression tests.

PHASE 5: ANIMATION AND PHYSICS COORDINATION
Implement shared state/interaction conventions, dedicated attachment points, collision proxy metadata, animation event coordination, and movement synchronization.

PHASE 6: TECHNICAL KEYWORD AND RESEARCH REGISTRY
Add the keyword glossary, technique discovery workflow, documentation retrieval, license checks, prototype status, and validation records.

PHASE 7: GODOT INTEGRATION
Connect asset import, scene assembly, materials, animation, physics, runtime tests, and profiling. Preserve compatibility with the project's actual Godot version.

PHASE 8: AUTOMATED QA
Create representative test assets for:
- One full 3D character.
- One hybrid 3D+2D character.
- One hand-painted 2D character.
- One modular environment asset.
- One interactive object.
- One animated environmental element.

Use these as regression fixtures for future updates.

PHASE 9: UPDATE AND REPORT
After implementation, report:
- What changed.
- Which files/modules changed.
- Which tools were integrated.
- Which tools remain optional or unverified.
- What tests passed.
- What tests failed.
- Performance measurements.
- Known issues.
- Next concrete engineering steps.

Do not claim a feature is implemented merely because a prompt or configuration file mentions it. Verify actual code, tool execution, Godot import, and test results.

=======================================================================
18. FINAL NON-NEGOTIABLE REQUIREMENTS
=======================================================================

1. One unified application and one coordinated asset-production engine.
2. Three specialized pipelines: full 3D, hybrid 3D+2D, and hand-painted 2D.
3. Silhouette-first character and object construction.
4. Separate underlying body, clothing, equipment, and independent objects.
5. Persistent character identity across views, poses, lighting, and expressions.
6. Facial expression changes must be controlled movements, not random redesigns.
7. Materials must be physically and visually distinguishable.
8. Realism techniques are optional per project and must be technically understood.
9. Realism must be pursued through geometry, painting, texturing, baking, materials, lighting, and construction quality before relying on expensive rendering as a substitute for poor assets.
10. Rendering remains available as a legitimate tool when it genuinely improves the result. It is not the only route to quality.
11. No artificial caps on artistic ambition or engine capability.
12. Optimization must be measured, non-destructive, and quality-aware.
13. Hand-drawn 2D animation must remain hand-drawn when requested.
14. Animation, gameplay movement, physics, collision, and interaction must remain synchronized.
15. All assets must have reusable source files and validated runtime derivatives.
16. New tools and techniques must be researched, version-checked, license-checked, tested, and documented.
17. No feature may be reported as complete without implementation evidence.
18. Preserve existing application functionality and project data during updates.

THE FINAL GOAL

Build an asset-production intelligence system that understands how visual assets are actually constructed.

It must not merely ask an image model for "more realism." It must identify whether the result needs a better silhouette, cleaner topology, more accurate proportions, separate garment construction, better UVs, material-specific roughness, baked normals, hand-painted detail, improved lighting, stronger facial landmarks, better animation timing, or more accurate physical interaction.

It must know when to use 3D geometry, when to use 2D painting, when to combine both, and how to preserve character identity across the entire process.

It must produce reusable assets whose quality comes from deliberate construction, not from blindly increasing render settings or texture dimensions.

The engine must be able to improve its methods over time, discover new technical vocabulary, test new workflows, compare results, measure costs, and preserve the best validated methods for future projects.

Do not simplify the user's creative objective into a low-capability workflow. Build the strongest technically sound implementation that the project, tools, and target hardware can support, and make every optimization an evidence-based improvement rather than an arbitrary restriction.

=======================================================================
19. PRIMARY DOCUMENTATION AND SOURCE INDEX
=======================================================================

Godot:
https://godotengine.org/
https://docs.godotengine.org/en/stable/

Blender:
https://www.blender.org/
https://docs.blender.org/manual/en/latest/

Krita:
https://krita.org/
https://docs.krita.org/

Krita onion skin:
https://docs.krita.org/en/reference_manual/dockers/onion_skin.html

Pixelorama:
https://github.com/Orama-Interactive/Pixelorama

Material Maker:
https://github.com/RodZill4/material-maker
https://www.materialmaker.org/

Ucupaint:
https://github.com/ucupumar/ucupaint
https://extensions.blender.org/add-ons/ucupaint/

meshoptimizer / gltfpack:
https://github.com/zeux/meshoptimizer
https://meshoptimizer.org/

Terrain3D:
https://github.com/TokisanGames/Terrain3D

Terrain3D Scatter:
https://github.com/aL1-robot/terrain3d_scatter

Synfig Studio:
https://github.com/synfig/synfig

GdUnit4:
https://github.com/godot-gdunit-labs/gdUnit4

Godot StandardMaterial3D / ORMMaterial3D:
https://docs.godotengine.org/en/latest/tutorials/3d/standard_material_3d.html

Godot AnimationTree:
https://docs.godotengine.org/en/stable/tutorials/animation/animation_tree.html

Godot AnimatedSprite2D:
https://docs.godotengine.org/en/stable/classes/class_animatedsprite2d.html

Godot Skeleton3D:
https://docs.godotengine.org/en/stable/classes/class_skeleton3d.html

END OF MASTER SPECIFICATION
