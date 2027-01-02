BLOCK 2 OF 4: COMPLETE 2D CHARACTER PRODUCTION PIPELINE, FIVE-STAGE ITERATIVE TRAINING, SILHOUETTE RECONSTRUCTION AND THREE VALIDATION ASSIGNMENTS

Claude, implement a dedicated 2D visual-production workflow. This workflow must follow the same universal training, verification, correction and learning architecture described in Block 1. Its first production stage is different from the 3D and hybrid workflows because the entire initial construction process is based on layered 2D silhouettes and progressive digital painting.

The objective is to reconstruct the supplied character from scratch, with the highest possible visual fidelity, while developing the ability to reproduce that same character independently.

This is not a request to make a vaguely similar character, redesign the original or create an artistic interpretation. The objective is faithful reconstruction. Creative modifications, reinterpretations and unsolicited design changes are prohibited unless explicitly requested.

PART A. THE INITIAL 2D PRODUCTION STAGE

1. Stage One: Reference analysis, character extraction and silhouette decomposition

The model must begin by analyzing the original reference image.

First, isolate the character from the surrounding background using precise foreground segmentation, instance segmentation, alpha matting and edge refinement.

Create a clean character mask that preserves the actual silhouette, including:

- Head shape.
- Hair volume.
- Neck.
- Shoulders.
- Torso.
- Arms.
- Hands.
- Legs, when visible.
- Clothing.
- Accessories.
- Objects attached to or carried by the character.

Do not merge the character with the background. Preserve fine boundaries and small protruding elements.

Next, perform a semantic decomposition of the character into independent visual components.

Create separate silhouettes and masks for:

1. Overall character silhouette.
2. Head and facial region.
3. Hair.
4. Neck.
5. Torso.
6. Individual limbs.
7. Individual garments.
8. Accessories.
9. Separate fabric elements.
10. Additional objects and decorative elements.

The garment decomposition must distinguish clothing layers and independent textile objects. For example, a bandage around the neck must remain separate from a shirt, even if both have similar colors or materials.

Use a layered document architecture with independent editable layers, masks and non-destructive transformations.

Create a black silhouette representation for the character and for the relevant independent components. These silhouettes act as geometric construction references.

The model must then recreate the silhouettes from scratch through its own drawing and painting operations.

The original reference can remain visible during this first stage, but it must never be used as a source layer, pasted into the canvas, traced automatically into the final artwork or used as a shortcut to produce the result.

Reference visibility and reference utilization are separate permissions.

The model may inspect the reference visually, but all final artwork must be independently constructed.

2. Progressive silhouette refinement

Once the initial silhouettes exist, progressively improve their accuracy.

Use:

- Silhouette Matching.
- Contour Extraction.
- Boundary Alignment.
- Shape Analysis.
- Negative Space Analysis.
- Landmark Registration.
- Proportional Measurement.
- Layer-Based Decomposition.
- Edge Consistency.
- Shape Correspondence.

Each layer must progressively approach the reference's actual shape.

Do not begin with unnecessary decorative details. Establish the overall silhouette, then the internal shapes, then the anatomical and clothing structures.

After the geometric foundation is sufficiently accurate, introduce additional painted layers to reconstruct:

- Skin.
- Clothing.
- Fabric folds.
- Hair.
- Facial details.
- Eyes.
- Material variation.
- Surface texture.
- Highlights.
- Shadows.
- Ambient occlusion.
- Fine surface details.

Use professional raster painting techniques, brush-engine customization, alpha masks, texture brushes, layer blending, clipping masks, normal-aware painting where supported and controlled color transitions.

The objective is to create a complete 2D illustration with the visual quality and realism demanded by the reference.

3. Stage-specific visual analysis

The model must investigate the actual artistic techniques needed for the supplied reference.

This includes:

- Digital Painting.
- Photorealistic Digital Painting.
- Painterly Rendering.
- Layered Shading.
- Form Shading.
- Edge Control.
- Soft and Hard Edge Transitions.
- Atmospheric Depth.
- Color Temperature.
- Value Grouping.
- Specular Highlight Painting.
- Skin Texture Painting.
- Fabric Surface Rendering.
- Hair Strand Rendering.
- Facial Microdetail.
- Anatomical Volume Painting.

Do not apply a generic painting style to every character. Analyze the actual visual language of the reference and reproduce its characteristics.

PART B. THE FIVE COMMON TRAINING STAGES

After the initial 2D construction stage, follow these five stages in order.

STAGE 1: Guided construction with permanent visual reference access

During this stage, the model can see the reference continuously.

It must construct the character independently, using the silhouette decomposition and all the information extracted during the initial analysis.

It must not paste, trace, directly reuse or automatically transfer the reference image into the final artwork.

The model must produce its own painted reconstruction.

This stage establishes the initial understanding of the character's proportions, silhouette, facial structure, clothing, materials and artistic characteristics.

STAGE 2: Independent construction with voluntary reference recovery

The model must now repeat the construction process without continuous access to the reference.

It must work independently and rely on what it learned during Stage 1.

However, whenever it becomes uncertain, loses track of a detail, suspects that it has made a mistake or cannot confidently determine what belongs in a particular area, it may temporarily reopen the reference.

The purpose of reopening the reference is to recover the missing information, understand the mistake and remember the correct visual characteristics.

After inspecting the reference, it must close or hide it again before continuing to paint.

The model must never be allowed to paint while the reference is visible during this stage.

This is a strict separation between visual inspection and production.

The model may:

- Inspect the reference.
- Identify the discrepancy.
- Analyze the relevant region.
- Record the corrected observation.
- Update its internal working notes.

It may not:

- Paint while the reference is visible.
- Use the reference as a painting layer.
- Automatically copy pixels.
- Transfer the reference directly into the output.
- Use an overlay as a tracing shortcut.

Only after the reference has been hidden may production resume.

This stage trains independent recall and the ability to recover from uncertainty without continuously depending on the reference.

STAGE 3: Automatic reference recovery when similarity deteriorates

In this stage, the model must work independently without freely opening the reference whenever it wants.

An independent visual verification system must monitor the reconstruction throughout production.

Whenever the measured similarity deteriorates, the application must generate a warning.

The warning must identify:

- The affected component.
- The point in the workflow where the discrepancy appeared.
- The approximate magnitude of the deviation.
- The type of error.
- The relevant reference region.
- The aspect that requires correction.

For example, if the model begins painting a fabric surface with an incorrect texture or introduces an incorrect color, the verifier must detect the deviation rather than waiting until the entire character is finished.

The reference may then be displayed to help the model identify the problem.

After inspecting it, the model must hide the reference before painting again.

The system must retain a historical record of similarity measurements so it can identify exactly when and where quality began to decline.

Do not generate arbitrary warnings. A warning must be supported by an actual comparison or a clearly identified uncertainty.

STAGE 4: Fine-grained structural and visual verification

This stage requires much stricter verification.

The system must examine the character at a component level and identify even small deviations from the original.

Examples include:

- Incorrect hair-strand direction.
- Incorrect hairline.
- Changes in facial contour.
- Incorrect eye volume.
- Changes in eye position.
- Incorrect eyelid shape.
- Incorrect nose geometry.
- Changes in facial expression.
- Incorrect garment boundaries.
- Missing fabric folds.
- Incorrect accessory placement.
- Altered body proportions.
- Incorrect surface properties.
- Inconsistent colors.
- Incorrect contour curvature.

When a discrepancy is identified, the reference must become available for inspection, and the system must indicate the precise location of the error.

The model must then close the reference before making any correction.

Use local-region comparisons, landmark alignment, contour comparison, segmentation-mask intersection, structural analysis and perceptual similarity evaluation.

A tiny but important detail must not disappear inside a high overall similarity score.

STAGE 5: Fully independent reconstruction and final verification

This is the most important and difficult stage.

The model must recreate the character from scratch without any access to the reference during production.

It may see the reference only after it explicitly declares that its work is finished.

The purpose is to establish that it can independently reproduce the character using everything learned during the previous stages.

When the model finishes, the independent verifier compares the result against the original.

If the result does not meet the required fidelity criteria, the Art Corrector must identify the discrepancies and explain what needs to improve.

The model must then restart the reconstruction from scratch using its accumulated knowledge.

It must not simply edit the previous result until it looks acceptable. The purpose is to demonstrate that it has learned how to reconstruct the character independently.

The correction process must provide specific information about errors without drawing the entire image or prescribing every individual production action.

The generator must solve the problem using its own technical knowledge and production capabilities.

Three consecutive independent passes

Once the model reaches the required validation threshold, Stage 5 must be repeated three times.

Each attempt must start from a new blank production canvas and independently reconstruct the character.

No reference access is allowed until completion.

The three outputs must be evaluated separately.

This prevents a single successful result from being mistaken for reliable learned capability.

Only after all three independent attempts satisfy the established acceptance criteria may the first assignment be considered validated.

Preserve all three outputs and the complete production history.

PART C. THREE REQUIRED 2D VALIDATION ASSIGNMENTS

All three assignments must use the same five-stage process and the same correction architecture.

Their objectives differ.

ASSIGNMENT 1: Independent character reconstruction

The model must demonstrate that it has learned to recreate the original character.

After completing the five stages, it must produce three independent reconstructions from scratch.

The objective is to reproduce:

- Character identity.
- Facial morphology.
- Hair.
- Clothing.
- Accessories.
- Silhouette.
- Proportions.
- Material appearance.
- Color distribution.
- Fine details.
- Original artistic style.

The three independent results must be retained as separate deliverables.

ASSIGNMENT 2: Proportional consistency under different poses and conditions

The model must now demonstrate that it can preserve the character's identity and proportions even when the pose changes.

Create a new image from scratch with:

- A substantially different pose.
- Different lighting.
- A different camera arrangement or viewing angle.
- A different composition.
- A newly constructed background.

The character must remain recognizably identical to the original.

The objective is not to reproduce the same image. It is to reproduce the same character under new visual conditions.

Evaluate:

- Anatomical proportion consistency.
- Facial identity.
- Head-to-body ratio.
- Limb proportions.
- Joint placement.
- Facial landmark relationships.
- Hair silhouette.
- Garment construction.
- Clothing fit.
- Material consistency.
- Pose-dependent deformation.

The model must not deform the character merely because it is drawing from a different angle or using a different pose.

The background must also be newly constructed using the knowledge acquired from the original environment.

It must preserve the same level of visual quality, material sophistication, depth and realism without simply copying the original background.

The model may research new visual references for the pose, environment, lighting, materials and composition.

ASSIGNMENT 3: Original 2D character animation

The final assignment must produce an animation approximately 10 to 15 seconds long.

The character must move naturally and maintain visual consistency throughout the sequence.

Begin with the same initial silhouette-based construction process.

However, the silhouettes must now include the intended movement.

Use:

- Keyframe Animation.
- Frame-by-Frame Animation.
- Inbetweening.
- Onion Skinning.
- Motion Arcs.
- Timing and Spacing.
- Anticipation.
- Follow-Through.
- Overlapping Action.
- Secondary Motion.
- Character Rigging where appropriate.
- Skeletal Deformation.
- Mesh Deformation.
- Pose-to-Pose Animation.
- Animation Curves.
- Temporal Consistency.
- Motion Continuity.

The character, background and environmental elements must be independently constructed layers.

Use a three-plane or multiplane composition where appropriate to create depth in the 2D scene.

The foreground, character and background must remain independently controllable.

For every frame, maintain:

- Character identity.
- Anatomical proportions.
- Facial structure.
- Hair distribution.
- Clothing structure.
- Accessories.
- Surface details.
- Consistent rendering style.

The animation must be fluid, realistic and human in its movement.

Research real human movement references, including walking, running, turning, standing, changing direction, interacting with objects and other movements relevant to the requested sequence.

Use reference videos to study biomechanics, timing, joint trajectories, weight transfer, balance and secondary motion.

Also research environmental references such as forests, trees, urban environments, streets, architecture and natural lighting.

There must be no artificial limitation preventing the model from researching additional references when necessary.

It may search for whatever technical information or visual material is needed to improve the final result.

The final animation must not merely move a static illustration. It must preserve the character's identity while producing convincing movement.

PART D. CONDITIONAL STAGE 6: FULL-BODY CHARACTER COMPLETION

If the supplied reference does not show the complete character, introduce an additional Stage 6 in Assignment 1.

This stage begins only after the model has successfully demonstrated that it can independently reconstruct the visible portion of the character.

The objective is to complete the missing body and create a coherent full-body character design.

First, research the character and its available visual references.

Search for:

- Full-body illustrations.
- Character turnarounds.
- Additional official artwork.
- Different poses.
- Clothing references.
- Garment construction.
- Accessories.
- Character descriptions.
- Relevant visual material from the same design or source.

If the character belongs to an established fictional universe or has other documented appearances, use those references to identify the missing design elements.

If no sufficient full-body reference exists, use critical visual reasoning based on the visible anatomy, clothing, proportions and established character design.

The model may determine a plausible body type and complete the missing garments, but it must distinguish verified character information from inferred design decisions.

The user retains authority over modifications.

If I request particular clothing changes, preserved elements, omitted elements or additional objects, those instructions override the model's assumptions.

Otherwise, the model may independently research and construct a coherent full-body design.

Once completed, the entire body must be reconstructed from scratch and validated through the same independent production procedure.

The full-body design must become part of the persistent character knowledge base.

Assignments 2 and 3 must always use the completed full-body character as their underlying character model, even when the final composition shows only part of the body.

This ensures that the character already has a complete, consistent and reusable design before advanced pose variation and animation begin.

PART E. 2D PRODUCTION ACCEPTANCE REQUIREMENTS

The model must not be considered trained simply because it has produced an attractive image.

It must demonstrate repeatable character identity, stable proportions, garment recognition, material fidelity, visual coherence and independent reconstruction.

Keep every intermediate silhouette, layer, painting stage, correction, reference annotation, measurement and final result.

Provide a complete production history so I can inspect how the model progressed from the original reference to the final independent reconstruction.
