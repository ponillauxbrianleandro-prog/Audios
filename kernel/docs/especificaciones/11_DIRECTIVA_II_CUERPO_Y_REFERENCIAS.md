document:
SUPPLEMENTARY MASTER DIRECTIVE II

FULL-BODY CHARACTER RECONSTRUCTION, MULTIMODAL VISUAL RESEARCH, INTELLIGENT REFERENCE MANAGEMENT, DYNAMIC GAME GENERATION, FACTION SYSTEMS, AND NATIVE PLATFORM DISTRIBUTION

0. PURPOSE AND AUTHORITY OF THIS CORRECTION

This document is an additional mandatory correction to the previous development directives.

It does not replace, weaken, or reinterpret any previous requirement. It expands the application's architecture and establishes additional permanent capabilities.

Treat every instruction in this document as an explicit development requirement, not as an optional suggestion.

You must activate your available Plan Mode before beginning implementation.

Do not simply continue using the same generation workflow that produced the previous defective results.

You must:

1. Inspect the existing application.
2. Identify the systems responsible for the current failures.
3. Create a complete implementation plan.
4. Identify the necessary tools and dependencies.
5. Upgrade the application itself.
6. Implement the new functionality.
7. Test every new system.
8. Verify the results through the actual Godot application.

Do not stop after presenting a plan.

Do not treat these corrections as temporary instructions that only apply to the current game.

They must become permanent application capabilities.

The application must become significantly more intelligent, more capable of interpreting references, more capable of conducting visual research, and more capable of constructing complete video games from descriptions and reference material.

---

PART I. FULL-BODY CHARACTER RECONSTRUCTION

1. THE FIRST CHARACTER-GENERATION STAGE MUST PRODUCE A COMPLETE BODY

One of the existing application's most important deficiencies is its inability to reconstruct a complete character when the supplied reference only shows part of that character.

This must be corrected.

When a user provides an image of a character, the application must not simply reproduce the visible image and consider the character complete.

It must understand that the image may only show:

- The face.
- The head.
- The upper body.
- The torso.
- A portrait.
- The clothing.
- A partial character.
- A particular animation frame.
- A cropped screenshot.
- A character viewed from an unusual camera angle.

The application must reconstruct the complete character.

The first production stage must generate a complete full-body character specification, even when the original reference does not contain a full-body image.

This applies to:

- Full 2D production.
- Full 3D production.
- Hybrid 3D + 2D production.

Do not confuse this requirement with simply stretching the supplied image, inventing missing pixels, or extruding a flat portrait into a 3D object.

The objective is to reconstruct the missing character information through visual analysis, research, reference comparison, and intelligent artistic construction.

1.1 Full-body reconstruction pipeline

When receiving a partial character reference, follow this procedure:

Stage A: Analyze the visible character.

Identify:

- Facial structure.
- Skin appearance.
- Visible skin tone.
- Hair, when visible.
- Clothing.
- Garment colors.
- Garment materials.
- Clothing silhouette.
- Accessories.
- Visible body proportions.
- Apparent posture.
- Character age range as represented by the artwork.
- Artistic style.
- Historical or fictional context.
- Distinctive visual characteristics.

Do not invent information that cannot be established from the image without marking it as an inference.

Stage B: Identify the clothing.

This is particularly important.

The application must be capable of recognizing the type of clothing represented in the reference.

For example:

- Historical dresses.
- Military uniforms.
- Civilian clothing.
- Formal clothing.
- Workwear.
- School uniforms.
- Winter clothing.
- Coats.
- Jackets.
- Shirts.
- Blouses.
- Trousers.
- Skirts.
- Boots.
- Shoes.
- Gloves.
- Belts.
- Accessories.
- Protective clothing.
- Period-specific garments.

Identify the garment's construction, materials, cut, layering, proportions, colors, and likely context.

Do not assume that two garments are identical simply because they have similar colors.

Stage C: Conduct visual research.

The application must search for additional references that help reconstruct the missing parts of the character.

Search for:

- Similar clothing designs.
- Similar garment silhouettes.
- Comparable complete outfits.
- Historical clothing references.
- Similar uniforms.
- Similar body proportions represented in the same artistic context.
- Related character designs.
- Similar accessories.
- Garment construction references.
- Reference photographs.
- Suitable video material.
- Multiple views of comparable garments.

The objective is to understand how the clothing would plausibly extend across the complete body.

For example, if the reference shows a character wearing a particular coat, the application should investigate how that type of coat is normally constructed, what garments are commonly worn underneath it, how its lower section is shaped, and what footwear or accessories are appropriate to the established design.

Do not arbitrarily invent the lower body.

Do not automatically generate generic trousers and shoes.

Use the evidence obtained through research.

Stage D: Reconstruct the missing body.

Use the combined information to establish:

- Complete head.
- Neck.
- Shoulders.
- Chest.
- Torso.
- Waist.
- Pelvis.
- Arms.
- Elbows.
- Forearms.
- Hands.
- Fingers.
- Thighs.
- Knees.
- Lower legs.
- Ankles.
- Feet.
- Clothing across the entire body.

The result must be a complete character.

No missing legs.

No missing arms.

No incomplete torso.

No arbitrary cropped geometry.

No floating head.

No head-and-shoulders model presented as a complete 3D character.

1.2 Body reconstruction must not rely on unsupported assumptions

A face alone does not establish a person's exact body proportions or physique.

Do not pretend otherwise.

Use the available character references, artistic context, clothing construction, comparable visual references, and explicit user descriptions.

When multiple plausible reconstructions exist, produce an internally ranked set of hypotheses based on visual evidence.

Select the best-supported reconstruction and preserve uncertainty in the internal reference metadata.

The application must not invent certainty.

However, uncertainty is not permission to omit the rest of the body.

It must still produce a complete reconstruction using the best-supported artistic interpretation.

1.3 Full-body reference sheet

Before producing the final model, create an internal full-body reference specification.

It must include:

- Full frontal view.
- Three-quarter view.
- Side profile.
- Back view.
- Complete silhouette.
- Clothing construction.
- Facial reference.
- Hair reference.
- Color palette.
- Material specification.
- Anatomical proportions.
- Distinctive accessories.

Use a turnaround sheet when the reference material permits it.

The reference sheet is a construction and verification aid.

It is not a substitute for the final model.

The actual model must subsequently be built through the application's painting, modeling, material, rigging, and animation systems.

1.4 Full-body completion checks

Before accepting a character, verify:

- The head is complete.
- The neck is complete.
- The torso is complete.
- Both arms are complete.
- Both hands are complete.
- Both legs are complete.
- Both feet are complete.
- Clothing covers the intended body regions.
- Accessories are represented.
- The character maintains consistent proportions.
- The silhouette matches the established design.
- The model is suitable for rigging and animation.
- The character has been compared with its references.

A character that only reproduces the supplied portrait is incomplete.

---

PART II. MULTIMODAL VISUAL RESEARCH AND INTELLIGENT OBSERVATION

2. THE APPLICATION MUST LEARN TO SEARCH, LOOK, OBSERVE, AND ANALYZE

The application currently needs a substantially more sophisticated visual research system.

It must not depend exclusively on the user's uploaded images.

It must be able to investigate additional references when doing so improves reconstruction accuracy.

This means that Claude must have tools for:

1. Finding visual references.
2. Opening reference pages.
3. Viewing images.
4. Understanding images.
5. Inspecting videos.
6. Extracting video frames.
7. Comparing visual information.
8. Identifying clothing and materials.
9. Searching for similar designs.
10. Organizing research results.
11. Connecting research results to the appropriate character or asset.
12. Using those results to improve the actual application.

Searching is not the same as observing.

Downloading an image is not the same as understanding it.

Extracting a video frame is not the same as analyzing it.

The application must implement the complete process.

3. REQUIRED OPEN-SOURCE VISUAL RESEARCH TOOLS

Investigate and integrate the following tools into Claude's development and visual-research environment.

These are development dependencies and research tools. They must not automatically become dependencies of the final game.

3.1 Image retrieval and visual similarity

DeepImageSearch

Repository:
https://github.com/TechyNilesh/DeepImageSearch

Investigate its image retrieval capabilities.

Relevant functionality includes:

- Text-to-image retrieval.
- Image-to-image retrieval.
- Multimodal embeddings.
- CLIP integration.
- SigLIP integration.
- Image metadata.
- Similarity search.
- Vector databases.
- Hybrid visual and textual retrieval.

Use it as a candidate reference-research component.

Do not assume every optional feature works in the current environment. Verify installation, compatibility, licensing, and actual operation.

OpenCLIP

Repository:
https://github.com/mlfoundations/open_clip

Investigate its image and text embedding capabilities.

Use visual embeddings to identify images that share characteristics with the supplied reference.

Examples:

- Similar clothing.
- Similar hairstyles.
- Similar material appearance.
- Similar character silhouettes.
- Similar environments.
- Similar color palettes.
- Similar artistic styles.

FAISS

Repository:
https://github.com/facebookresearch/faiss

Use it for efficient similarity search over image and text embeddings.

The objective is to create a searchable reference library.

The application should be able to retrieve relevant images from thousands of indexed references without manually inspecting every file.

Investigate:

- Vector indexing.
- Nearest-neighbor retrieval.
- Cosine similarity.
- L2 distance.
- Approximate nearest-neighbor search.
- Index persistence.
- Metadata filtering.
- Incremental indexing.

These systems must improve reference retrieval, not replace the artistic construction pipeline.

3.2 Computer vision and image analysis

OpenCV

Repository:
https://github.com/opencv/opencv

Use OpenCV for:

- Image decoding.
- Image preprocessing.
- Contour detection.
- Edge detection.
- Feature detection.
- Image alignment.
- Image registration.
- Color analysis.
- Optical flow.
- Frame comparison.
- Image segmentation workflows.
- Perspective correction.
- Geometric measurements.

scikit-image

Repository:
https://github.com/scikit-image/scikit-image

Investigate:

- Structural similarity.
- Image segmentation.
- Image filtering.
- Feature analysis.
- Morphological operations.
- Image registration.
- Color-space transformations.

Pillow

Repository:
https://github.com/python-pillow/Pillow

Use it for image conversion, metadata inspection, image resizing, cropping, and raster-processing operations.

These tools must work together as part of a visual-analysis pipeline.

3.3 Video observation and frame extraction

FFmpeg

Repository:
https://github.com/FFmpeg/FFmpeg

FFmpeg must be investigated as a fundamental multimedia-processing dependency.

Use it to:

- Decode video.
- Extract frames.
- Convert image formats.
- Inspect frame dimensions.
- Analyze frame timestamps.
- Generate thumbnails.
- Extract audio when authorized and relevant.
- Create frame sequences.
- Convert video into analysis-friendly formats.

The application must not merely look at a video's thumbnail.

It must be able to inspect selected frames throughout the video.

PySceneDetect

Repository:
https://github.com/Breakthrough/PySceneDetect

Use it to detect scene transitions and identify meaningful segments.

Relevant capabilities include:

- Scene detection.
- Cut detection.
- Adaptive detection.
- Histogram-based detection.
- Perceptual-hash detection.
- Frame extraction.
- Scene timestamps.
- Video segmentation.

This allows the research system to inspect videos intelligently rather than extracting thousands of redundant frames.

The application should identify relevant moments and select representative frames.

For example, when investigating clothing, it should prioritize frames in which the clothing is clearly visible.

When investigating character animation, it should inspect frames that show different poses and movement states.

Important: video research must respect access permissions, applicable copyright restrictions, and the source platform's rules. Only download or process material that the user has permission to use or that is otherwise lawfully available for the intended analysis.

3.4 Browser automation and visual browsing

Playwright

Repository:
https://github.com/microsoft/playwright

Integrate Playwright into Claude's authorized development environment.

It can support:

- Browser navigation.
- Search-page inspection.
- Website interaction.
- Screenshot capture.
- Page inspection.
- Element selection.
- Automated browsing.
- Reproducible browser tests.
- Network inspection.
- Page-content extraction.

This must be used as a research and testing tool.

The system should be able to open a relevant source, inspect its content, retrieve the relevant images, and record the source.

Do not treat an inaccessible page as successfully inspected.

Do not fabricate image descriptions from filenames.

3.5 OCR and text recognition

docTR

Repository:
https://github.com/mindee/doctr

Investigate its OCR and document-layout capabilities.

The application must be able to read text contained in images and documents.

This is especially important for image-reference management.

Use OCR to detect:

- Image captions.
- Text next to images.
- Labels.
- Descriptions.
- Reference identifiers.
- Annotations.
- Character names.
- Clothing descriptions.
- Asset instructions.
- Text inside reference sheets.

The objective is to prevent the application from ignoring the user's descriptions.

Text and images must be connected through explicit metadata, not merely their physical proximity on a screen.

3.6 Visual understanding and model selection

Investigate available open-source visual-understanding models and libraries.

Evaluate:

- Florence-2.
- OpenCLIP.
- SigLIP.
- Other compatible vision-language models.
- Image captioning systems.
- Object detection models.
- Image segmentation models.
- Pose-estimation systems.
- Human parsing models.
- Visual grounding models.

Florence-2 project:
https://huggingface.co/microsoft/Florence-2-base

Use models according to their actual strengths.

For example:

- Object detection identifies objects.
- Image segmentation separates visual regions.
- Pose estimation identifies body joints.
- Human parsing identifies clothing and body regions.
- OCR reads text.
- Image embeddings retrieve visually similar references.
- Vision-language models interpret relationships between images and descriptions.

Do not treat one model as capable of every visual task.

Build a coordinated multimodal pipeline.

---

PART III. INTELLIGENT IMAGE-TO-BODY AND CLOTHING RECONSTRUCTION

4. CLOTHING RECOGNITION MUST BE A DEDICATED SYSTEM

The application must understand that clothing is not simply a texture placed on top of a character.

Clothing has:

- Construction.
- Shape.
- Material.
- Thickness.
- Layering.
- Seams.
- Folds.
- Fasteners.
- Structural elements.
- Physical behavior.
- Historical context.
- Cultural context.
- Visual identity.

The system must identify these properties from the available references.

Required clothing-analysis terminology

- Garment Classification.
- Human Parsing.
- Clothing Segmentation.
- Garment Silhouette.
- Garment Construction.
- Fabric Identification.
- Material Recognition.
- Fabric Drape.
- Cloth Simulation.
- Seam Mapping.
- Pattern Construction.
- Pattern Drafting.
- Garment Layering.
- Cloth Deformation.
- Fabric Roughness.
- Fabric Normal Mapping.
- Textile Texture.
- Weave Structure.
- Stitching Detail.
- Fold Analysis.
- Wrinkle Direction.
- Garment Topology.
- Clothing Retopology.
- UV Layout.
- Fabric Thickness.
- Surface Tension.
- Cloth Collision.
- Cloth Skinning.

The system must distinguish between different garment categories.

A coat must not automatically become a generic shirt.

A dress must not automatically become a generic skirt.

A uniform must preserve its defining structural elements.

A jacket must retain its appropriate silhouette and construction.

4.1 Clothing-based body completion

When only the upper body is visible, analyze the visible clothing and search for related full-body clothing references.

Use these references to establish the missing garment structure.

Examples:

- A long coat can provide evidence about the shape of the lower body covering.
- A uniform can provide evidence about the associated trousers, footwear, and equipment.
- A formal dress can provide evidence about its full-length silhouette.
- Winter clothing can provide evidence about layering and garment thickness.
- Workwear can provide evidence about the garment's functional construction.

The system must distinguish between confirmed details and inferred details.

The final character must remain coherent.

4.2 Skin, hair, and material continuity

Recognize the visible skin appearance and maintain consistent material properties throughout the complete character.

Do not arbitrarily change the visible skin tone between the face, neck, hands, and other exposed regions.

Similarly, clothing materials must remain consistent across different body regions.

Use appropriate material maps and lighting rather than relying on flat colors.

---

PART IV. REFERENCE MANAGEMENT AND IMAGE-TO-INSTRUCTION ASSOCIATION

5. THE APPLICATION MUST NEVER IGNORE TEXT ASSOCIATED WITH AN IMAGE

This is a critical correction.

The current system sometimes receives an image accompanied by a description but fails to associate the description with that image.

Consequently, it interprets the image independently and ignores the user's actual instructions.

This behavior is unacceptable.

The application must permanently correct its reference-management architecture.

Every image must have an identifiable relationship with its description, purpose, category, and intended use.

There must be two different reference-submission modes.

The user must be able to choose between them.

6. MODE A: INDIVIDUAL IMAGE REFERENCE BLOCKS

In this mode, every image receives its own dedicated reference block.

Each block contains:

- Image.
- Image identifier.
- Category.
- Description.
- Intended use.
- Specific features to reproduce.
- Features to avoid.
- Relevant project component.
- Associated instructions.
- Reference priority.

Example:

REFERENCE ID: CHARACTER-001

IMAGE: [Uploaded character image]

CATEGORY: Character design.

PURPOSE: Recover the facial structure and clothing design.

INSTRUCTIONS:

- Preserve the visible facial characteristics.
- Reconstruct the complete body.
- Research the clothing.
- Preserve the original color palette.
- Use the image as a character reference, not as a complete model.
- Search for additional references to reconstruct missing body regions.

Every image has its own independent instruction block.

This prevents descriptions from being accidentally associated with the wrong image.

It also makes it possible to provide detailed instructions without writing extremely specific explanations in one enormous text block.

7. MODE B: GROUPED IMAGE REFERENCES WITH AUTOMATIC TEXT ASSOCIATION

In this mode, the user can upload several images into a shared section.

Each image must still receive its own unique identifier and metadata.

The application must recognize the text associated with each image.

Implement:

- OCR.
- Layout analysis.
- Spatial association.
- Image identifiers.
- Text-region detection.
- Caption extraction.
- Metadata association.
- Explicit reference mapping.
- Reference validation.

Do not rely exclusively on visual proximity.

If the user writes a description next to an image, the system must detect and associate it.

If the layout is ambiguous, it must preserve the image and text separately and request clarification rather than silently discarding the instruction.

The system must be able to interpret descriptions such as:

"Recover the clothing from this image."

"Use the hairstyle from this reference."

"Reconstruct the environment shown here."

"Use the lighting style of this image."

"Take the facial proportions from this reference but preserve the clothing from the previous one."

These descriptions must become structured instructions.

7.1 Reference relationship database

Create a persistent reference-management system.

Every reference should contain:

- Reference ID.
- File identifier.
- Image location.
- Image category.
- Associated text.
- User instructions.
- Visual description.
- Intended purpose.
- Related assets.
- Related characters.
- Related scenes.
- Priority.
- Processing status.
- Verification status.

Use a relational data model or an appropriately structured document database.

The application must maintain explicit relationships between references and the elements they control.

A reference must not become disconnected from its instructions when the project grows.

7.2 Conflicting references

If two images contain contradictory instructions, do not arbitrarily choose one.

Determine whether they represent:

- Different characters.
- Different stages of the same character.
- Different clothing variants.
- Different artistic styles.
- Different environments.
- Alternative design proposals.

Use the user's explicit descriptions and reference priorities to resolve the conflict.

Never silently overwrite a higher-priority reference.

---

PART V. EXPANDED IMAGE CATEGORIES

8. THE REFERENCE INTERFACE MUST BE DIVIDED INTO DEDICATED SECTIONS

Do not place every image in one undifferentiated gallery.

Create separate categories.

Each category must have its own image-reference area and associated descriptions.

8.1 Character references

For:

- Main protagonists.
- Secondary protagonists.
- Supporting characters.
- Recurring characters.
- Antagonists.
- Boss characters.
- Special characters.

Each character must have a dedicated profile.

8.2 Facial references

For:

- Facial proportions.
- Eyes.
- Eyebrows.
- Nose.
- Lips.
- Ears.
- Facial expressions.
- Skin details.
- Facial animation.
- Distinctive facial characteristics.

8.3 Body and anatomical references

For:

- Full-body proportions.
- Posture.
- Body construction.
- Hands.
- Feet.
- Joint placement.
- Silhouettes.
- Clothing fit.
- Animation poses.

8.4 Hair references

For:

- Hair silhouette.
- Hairline.
- Hair volume.
- Strand direction.
- Hair texture.
- Hair materials.
- Hair animation.

8.5 Clothing references

For:

- Garments.
- Uniforms.
- Dresses.
- Coats.
- Shoes.
- Accessories.
- Fabrics.
- Seams.
- Patterns.
- Material properties.

8.6 Faction references

For:

- Faction identity.
- Clothing.
- Symbols.
- Colors.
- Equipment.
- Architecture.
- Vehicles.
- Environmental identity.
- Character archetypes.

8.7 Enemy references

For:

- Ordinary enemies.
- Elite enemies.
- Special enemies.
- Bosses.
- Enemy variants.
- Enemy animations.
- Enemy silhouettes.
- Enemy behaviors.

8.8 NPC references

For:

- Civilian characters.
- Merchants.
- Quest characters.
- Neutral characters.
- Companions.
- Recruitable characters.
- Story characters.

8.9 Environment references

For:

- Landscapes.
- Buildings.
- Interiors.
- Streets.
- Industrial locations.
- Natural environments.
- Lighting.
- Atmospheric effects.
- Environmental materials.

8.10 Additional categories

Include:

- Weapons and equipment when relevant to the fictional project.
- Props.
- Furniture.
- Vehicles.
- Architecture.
- Materials.
- Textures.
- Animation.
- Visual effects.
- User interface.
- HUD.
- Menus.
- Typography.
- Cinematic sequences.
- Sound-design references.

Every category must support both image references and text descriptions.

The user must also be able to create custom categories.

---

PART VI. FACTION INTELLIGENCE AND PROCEDURAL CHARACTER GENERATION

9. FACTIONS MUST BE INDEPENDENT, CONFIGURABLE GAME SYSTEMS

The faction system must not be limited to decorative names or different character colors.

A faction must have its own identity, structure, visual characteristics, and gameplay properties.

Each faction should support:

- Name.
- Description.
- Visual identity.
- Clothing.
- Color palette.
- Symbols.
- Character archetypes.
- Available NPC types.
- Enemy types.
- Friendly character types.
- Abilities.
- Equipment.
- AI behavior.
- Relationships with other factions.
- Spawn configuration.
- Level distribution.
- Population settings.
- Difficulty.
- Recruitment rules.
- Territory.
- Story relevance.

9.1 Faction relationship types

The user must be able to choose whether a faction is:

- Hostile.
- Friendly.
- Neutral.
- Allied.
- Recruitable.
- Joinable by the player.
- Non-joinable.
- Story-exclusive.
- Level-exclusive.
- Temporary.
- Independent.
- Automatically generated.

For example, a faction that appears only as an enemy in a particular level must not automatically become recruitable.

A friendly faction must not automatically attack the player.

A neutral faction must not automatically become hostile without an appropriate gameplay event or rule.

These relationships must be configurable.

9.2 Procedural faction characters

Each faction must be able to generate multiple character variants.

The system must create variation in:

- Character appearance.
- Clothing.
- Facial details.
- Body proportions.
- Accessories.
- Animation.
- Abilities.
- Equipment.
- Behavior.
- Individual identity.

Variation must follow the faction's visual and gameplay rules.

Do not generate completely unrelated characters that happen to share a faction name.

The system must preserve faction coherence.

9.3 Randomized character attributes

Implement configurable procedural generation.

Use:

- Weighted Random Selection.
- Seeded Randomization.
- Random Distribution.
- Attribute Ranges.
- Archetype Pools.
- Trait Combinations.
- Appearance Variation.
- Ability Pools.
- Equipment Pools.
- Spawn Tables.
- Procedural Character Templates.

The user must be able to adjust the amount of variation.

Randomization must operate within defined design rules.

It must not destroy character identity or faction consistency.

9.4 Enemy quantities and population controls

The user must be able to define the approximate number of enemies in each location.

Examples:

- Ordinary enemies per area.
- Elite enemies per area.
- Special enemies per area.
- Bosses per level.
- Neutral NPCs.
- Friendly NPCs.
- Civilian population.
- Total faction population.

All quantities must be editable.

Support:

- Minimum population.
- Maximum population.
- Average population.
- Weighted spawn probability.
- Regional spawn rules.
- Level-specific spawn rules.
- Difficulty scaling.
- Population density.
- Spawn intervals.
- Spawn locations.
- Maximum active entities.

The application must expose these settings through understandable controls.

The user must not have to modify source code manually to change basic population values.

9.5 Persistent procedural rules

Randomly generated factions and characters must follow persistent rules.

If the user changes the faction's visual identity, the system must apply the updated rules to future generated characters.

If the user changes enemy quantities, the game must use the new values.

If the user changes a faction's relationship with the player, the game logic must update accordingly.

Use persistent project configuration and deterministic seeds where reproducibility is required.

---

PART VII. TWO COMPLETE GAME-CREATION MODES

10. MODE ONE: STRUCTURED GAME CREATION

The application must provide a guided creation mode.

In this mode, the user creates the game through a sequence of individual sections.

Each section represents a specific question or production requirement.

Every section must accept:

- Images.
- Text.
- Images and text together.
- Optional additional references.

The user must not be forced to write an extremely technical description.

The application must understand the intended purpose of each section.

10.1 Example structure

SECTION 1: GAME IDENTITY

- Game title.
- Genre.
- Setting.
- Main concept.
- Artistic direction.
- Production method.
- General description.

SECTION 2: MAIN CHARACTER

- Character references.
- Facial references.
- Full-body requirements.
- Clothing.
- Appearance.
- Abilities.
- Personality.
- Animation.
- Description.

SECTION 3: SECONDARY CHARACTERS

- Character images.
- Character descriptions.
- Relationships.
- Roles.
- Abilities.
- Story relevance.

SECTION 4: NPCs

- NPC references.
- NPC types.
- Population.
- Behaviors.
- Interaction rules.
- Recruitment options.

SECTION 5: FACTIONS

- Faction references.
- Faction identity.
- Faction relationships.
- Visual style.
- Character variants.
- Abilities.
- Population.
- Enemy status.
- Recruitment status.
- Territory.

SECTION 6: ENEMIES

- Enemy references.
- Enemy categories.
- Quantity.
- Difficulty.
- Abilities.
- Spawn locations.
- Variants.
- Bosses.

SECTION 7: ENVIRONMENTS

- Environment references.
- Architecture.
- Lighting.
- Materials.
- Weather.
- Atmosphere.
- Environmental interaction.

SECTION 8: GAMEPLAY

- Mechanics.
- Controls.
- Progression.
- Combat or interaction systems.
- Physics.
- Camera.
- Game rules.

SECTION 9: ART AND ANIMATION

- Visual references.
- Animation references.
- Materials.
- Textures.
- Rendering requirements.
- Character movement.
- Environmental effects.

SECTION 10: AUDIO

- Music direction.
- Ambient sound.
- Sound effects.
- Dialogue.
- Audio feedback.

SECTION 11: INTERFACE

- HUD references.
- Menu references.
- Inventory.
- Settings.
- Typography.
- Navigation.

SECTION 12: LEVELS AND WORLD STRUCTURE

- Level references.
- World layout.
- Population.
- Faction distribution.
- Enemy distribution.
- Environmental rules.
- Progression.

SECTION 13: PLATFORM AND DISTRIBUTION

- Target operating systems.
- Export formats.
- Packaging.
- Installation.
- Testing.

Each section must be independently editable.

10.2 Images without descriptions

If the user uploads an image into the character section without writing a description, the application must understand that it is a character reference.

It must analyze the image and determine its likely purpose.

If it is an existing recognizable fictional character, it may use publicly available information to understand its established design, while creating a new implementation according to the user's instructions.

If the user wants an original character, the system must use the image as inspiration or as a design reference, not assume that the user wants an exact reproduction.

The same principle applies to every section.

An image in the environment section is an environmental reference.

An image in the clothing section is a clothing reference.

An image in the faction section is a faction reference.

The section itself provides semantic context.

10.3 Images with descriptions

If a description is supplied, it takes precedence over generic assumptions.

For example:

"Use the clothing from this image, but create a completely different character."

The application must understand that the clothing is being referenced, not the entire original character.

Another example:

"Use the architecture, but change the lighting and materials."

The system must preserve the requested architectural features while changing the specified elements.

Do not treat every image as an instruction to copy everything visible in it.

Interpret the relationship between the image and the description.

---

11. MODE TWO: NATURAL-LANGUAGE GAME CREATION

The second mode must allow the user to describe the game in ordinary language.

The user should be able to explain:

- What the game is about.
- What the characters look like.
- What the world looks like.
- What the enemies do.
- How factions behave.
- What the gameplay should feel like.
- How the environments should look.
- What should be changed.
- What should be removed.
- What should be added.

The application must translate this description into actual project configuration and production instructions.

The user must not need to know:

- GDScript.
- Shader syntax.
- Database schemas.
- Scene architecture.
- Procedural generation code.
- Technical asset pipelines.
- Internal rendering configurations.

The application must handle those technical details.

11.1 Natural-language interpretation

Implement:

- Intent Recognition.
- Entity Extraction.
- Context Resolution.
- Reference Association.
- Requirement Extraction.
- Constraint Recognition.
- Semantic Parsing.
- Instruction Classification.
- Persistent Rule Generation.
- Project-State Awareness.
- Incremental Configuration Updates.

The system must understand the difference between:

- A new feature.
- A correction.
- A replacement.
- An addition.
- A deletion.
- A visual reference.
- A gameplay rule.
- A permanent project rule.
- A temporary experiment.

11.2 Example

User instruction:

"I want fewer enemies in the first area, but more elite enemies in the industrial section. The industrial faction should have darker clothing and more protective equipment."

The application must translate this into:

- Reduced ordinary enemy population in the first area.
- Increased elite enemy population in the industrial section.
- Updated faction clothing palette.
- Updated protective equipment.
- Updated faction generation rules.
- Updated spawn configuration.
- Updated visual references where necessary.

The user should not have to explain the underlying code.

11.3 Natural-language changes must become persistent rules

If the user says:

"From now on, this faction must use this visual identity."

The application must save that rule.

If the user says:

"All future enemies in this region should use this clothing style."

The system must apply the rule to future generated enemies.

Do not interpret persistent instructions as one-time descriptions.

11.4 Requirements ledger

Create a persistent requirements ledger.

Every user instruction must be recorded and classified.

Track:

- Original instruction.
- Date and project stage.
- Associated image or reference.
- Affected subsystem.
- Implementation status.
- Verification status.
- Dependencies.
- Related corrections.

The application must be able to detect when a new instruction modifies an existing requirement.

Do not silently discard previous requirements.

Do not silently replace explicit instructions with your own interpretation.

If something is ambiguous, preserve the original instruction and identify the ambiguity.

---

PART VIII. INTELLIGENT APPLICATION IMPROVEMENT

12. THE NEW SYSTEMS ARE CAPABILITY EXPANSIONS, NOT RESTRICTIONS

Every additional tool must improve the application's capabilities.

Do not interpret these requirements as reasons to simplify the system.

The application must become better at:

- Understanding references.
- Searching for information.
- Observing visual material.
- Recognizing objects.
- Reconstructing characters.
- Understanding clothing.
- Creating complete models.
- Generating coherent factions.
- Building environments.
- Maintaining project rules.
- Producing high-quality textures.
- Correcting visual defects.
- Exporting finished games.

If a tool is insufficient, investigate alternatives.

If a model lacks a capability, integrate a complementary model.

If the application's architecture prevents the required workflow, improve its architecture.

Do not replace the required functionality with a smaller substitute.

12.1 Tool orchestration

Create a coordinated system that can select the appropriate tool for each operation.

For example:

- Playwright for browser navigation.
- OpenCV for image analysis.
- FFmpeg for video decoding.
- PySceneDetect for scene segmentation.
- OpenCLIP for visual embeddings.
- FAISS for similarity search.
- docTR for OCR.
- Godot for actual game execution.
- GitHub for development and version control.

The tools must work together through a controlled orchestration layer.

Do not make the user manually operate each dependency.

12.2 Tool verification

For every dependency:

- Verify its repository.
- Inspect its license.
- Verify compatibility.
- Install the appropriate version.
- Verify installation.
- Run a real test.
- Record its capabilities.
- Record its limitations.
- Integrate it into the correct subsystem.

Do not claim that a tool has been installed when it has only been listed in a configuration file.

Do not silently install incompatible versions.

---

PART IX. GAME DISTRIBUTION AND PLATFORM-NATIVE PACKAGING

13. ABSOLUTELY NO DEFAULT ZIP-ONLY GAME DELIVERY

The application must have a proper platform-specific export and packaging system.

Do not present a ZIP archive as the normal finished-game installation package.

The user wants games that can be installed through the appropriate mechanism for their operating system.

A compressed archive is not equivalent to a native installer.

The application must distinguish between:

- Exporting a game.
- Packaging a game.
- Installing a game.
- Publishing a game.
- Updating a game.

These are different operations.

13.1 Android

Use:

- APK for directly installable Android builds.
- AAB for distribution channels that require Android App Bundles.

The application must generate a real Android export from Godot.

Verify:

- Package identifier.
- Application name.
- Version.
- Permissions.
- Architecture.
- Signing configuration.
- Minimum Android version.
- Required resources.
- Installation.
- Runtime execution.

Do not deliver an Android project as a ZIP and expect the user to manually convert it.

The default user-facing Android artifact must be an APK when direct installation is intended.

13.2 Windows

Support:

- Native Windows executable.
- Required game resources.
- Windows installation packages.
- MSI installers.
- EXE installers.

Investigate:

WiX Toolset

Repository:
https://github.com/wixtoolset

Use it to investigate Windows Installer package creation.

Also investigate Inno Setup:

https://github.com/jrsoftware/issrc

Use an appropriate installer workflow.

The final Windows package should provide:

- Installation.
- Shortcuts.
- Correct resource placement.
- Uninstallation.
- Version information.
- Appropriate application metadata.

Do not simply rename a ZIP file or an executable and call it an installer.

13.3 Linux

Support:

- Native Linux executable.
- AppImage.
- Flatpak where appropriate.
- DEB packages.
- RPM packages.

Investigate:

- AppImage tooling.
- linuxdeploy.
- Flatpak build tooling.
- Distribution-specific packaging.

Verify executable permissions, shared dependencies, libraries, and runtime compatibility.

Do not assume that a Linux binary tested on one distribution will work identically on every distribution.

13.4 macOS

Support:

- Native macOS application bundles.
- DMG distribution.
- PKG installers where appropriate.

Verify:

- Application bundle structure.
- Architecture.
- Resource placement.
- Executable permissions.
- Signing.
- Notarization requirements where applicable.

13.5 Web

Support web exports where the project requires them.

However, do not automatically select a web export if its distribution workflow requires an archive that conflicts with the user's no-ZIP requirement.

Offer native platform builds as the preferred distribution method.

13.6 Itch.io integration

Itch.io must be supported through its actual publishing workflow.

Investigate:

Butler

Repository:
https://github.com/itchio/butler

Official documentation:
https://itch.io/docs/butler/

Butler can upload entire build directories directly.

Use its directory-based publishing workflow.

Do not create a ZIP archive before uploading when a directory can be uploaded directly.

Organize builds by platform and channel.

Examples:

- Windows.
- Linux.
- macOS.
- Android.
- Web, if the selected delivery workflow supports it.

The application must be capable of publishing platform-specific builds without requiring the user to manually convert a compressed archive into an installable game.

Important distinction: itch.io supports multiple upload formats, including folders through Butler. The platform does not universally require a ZIP archive. Use the folder-based workflow wherever appropriate.

If a particular itch.io distribution method requires an archive, do not silently use it against the user's explicit packaging preference. Select another supported delivery route or explain the exact incompatibility.

13.7 Security and user confidence

Every distributed game must have a verifiable build process.

Implement:

- Build provenance.
- Version identifiers.
- SHA-256 checksums.
- Dependency inventories.
- Reproducible build practices where feasible.
- Code signing where available.
- Installer validation.
- Antivirus scanning.
- Release manifests.

Do not claim that an installer is guaranteed virus-free simply because it uses an APK, MSI, or EXE extension.

The objective is to provide transparent, verifiable, properly packaged software.

---

PART X. ADDITIONAL DEVELOPMENT AND LANGUAGE TOOLS

14. IMPROVE THE APPLICATION'S DEVELOPMENT LANGUAGE AND CODE QUALITY

The application must be able to maintain and improve its own codebase.

Investigate:

GDScript Toolkit

Repository:
https://github.com/Scony/godot-gdscript-toolkit

Use the appropriate compatible version for formatting, linting, and parsing GDScript.

Godot C++ Bindings

Repository:
https://github.com/godotengine/godot-cpp

Investigate GDExtension integration when native extensions are justified.

Do not replace GDScript functionality with C++ simply for complexity.

Use the appropriate language for each subsystem.

Additional engineering tools

Investigate:

- Language Server Protocol (LSP).
- Static Analysis.
- Type Checking.
- Code Formatting.
- Unit Testing.
- Integration Testing.
- End-to-End Testing.
- Dependency Auditing.
- Continuous Integration.
- Automated Regression Testing.
- Build Validation.
- Resource Validation.
- API Compatibility Testing.
- Runtime Profiling.

The application must be capable of detecting its own code errors and correcting them systematically.

---

PART XI. NEW APPLICATION ARCHITECTURE

15. THE COMPLETE SYSTEM MUST BE CONNECTED

The new functionality must not exist as disconnected demonstrations.

Integrate it into the existing application.

The architecture should include:

A. Reference Manager

Stores and organizes all supplied images and descriptions.

B. Visual Research Engine

Searches for external references and analyzes their relevance.

C. Multimodal Understanding Engine

Processes images, text, video frames, and structured descriptions.

D. Character Reconstruction Engine

Builds complete character specifications from partial references.

E. Full-Body Modeling Pipeline

Produces complete 2D, 3D, or hybrid characters.

F. Clothing and Material Engine

Identifies and reconstructs clothing, fabrics, and materials.

G. Faction Generation Engine

Creates coherent factions and their character populations.

H. Procedural World Engine

Controls enemies, NPCs, locations, populations, and distribution rules.

I. Natural-Language Project Interpreter

Converts user descriptions into persistent project rules.

J. Structured Game Creation Interface

Provides the guided questionnaire and reference-submission workflow.

K. Godot Production Engine

Executes the actual game and its resources.

L. Visual Verification Engine

Compares actual outputs against references.

M. Export and Distribution Engine

Produces platform-native game builds.

These modules must share the same project configuration and requirements database.

Do not create separate systems that contradict one another.

---

PART XII. IMPLEMENTATION AND ACCEPTANCE TESTS

16. REQUIRED TEST SCENARIOS

You must test the new application using real workflows.

Test 1: Partial character portrait

Input: A reference containing only the character's face and upper body.

Expected result:

- Face analyzed.
- Clothing identified.
- Additional clothing references searched.
- Missing body regions reconstructed.
- Complete character specification produced.
- Full-body model created.
- Actual Godot output captured.
- Visual comparison performed.

The test fails if the result contains only a head, torso, or cropped character.

Test 2: Clothing reconstruction

Input: An image containing a character with a distinctive outfit.

Expected result:

- Garments identified.
- Materials investigated.
- Related outfit references retrieved.
- Complete outfit reconstructed.
- Clothing silhouette verified.
- Material details verified.

Test 3: Individual image blocks

Input: Three images, each with a different purpose and description.

Expected result:

- Three independent reference blocks.
- Three distinct identifiers.
- Correct image-description associations.
- No instruction crossover.

Test 4: Grouped image references

Input: Multiple images accompanied by descriptions.

Expected result:

- OCR performed where needed.
- Images identified.
- Text associated with the correct image.
- Reference categories assigned.
- Ambiguous associations flagged.
- No description silently ignored.

Test 5: Faction generation

Input: A faction reference with a description of its visual identity.

Expected result:

- Faction profile created.
- Visual rules stored.
- Character variants generated.
- Enemy quantities configurable.
- Spawn rules configurable.
- Faction relationships respected.

Test 6: Natural-language changes

Input:

"Reduce the ordinary enemies in the first level and increase the elite population in the industrial area."

Expected result:

- Correct regions identified.
- Population values updated.
- Rules saved.
- Actual game configuration updated.
- Changes verified in the running project.

Test 7: Video reference analysis

Input: A permitted video reference.

Expected result:

- Video decoded.
- Scenes identified.
- Representative frames extracted.
- Relevant clothing or animation features analyzed.
- Frames stored with timestamps.
- References connected to the project.

Test 8: Native packaging

Produce:

- Android APK.
- Windows installation package.
- Linux package.
- macOS package when the build environment supports it.

Verify that each package contains the correct resources and can be installed or launched on its intended platform.

Test 9: Application integrity

Verify:

- Godot integration.
- Existing functionality.
- New functionality.
- Resource management.
- Reference persistence.
- Visual analysis.
- Project configuration.
- Export pipeline.
- Regression tests.

---

PART XIII. FINAL PERMANENT REQUIREMENT

The application must stop behaving like a simplistic image-to-game generator.

It must become a complete intelligent game-development environment.

It must understand that a character reference may show only a fraction of the character.

It must reconstruct the missing body through research and artistic reasoning.

It must recognize clothing, materials, silhouettes, proportions, and visual identity.

It must search, open, observe, inspect, compare, and analyze visual references.

It must understand the relationship between every uploaded image and its accompanying description.

It must offer both individual reference blocks and grouped image galleries.

It must organize references into meaningful categories.

It must generate complete factions, enemies, NPCs, and character populations.

It must understand ordinary language and convert descriptions into actual persistent game rules.

It must provide two complete creation workflows: structured creation and natural-language creation.

It must export games using the appropriate platform-specific packaging systems.

It must use the actual Godot engine.

It must preserve every previously established artistic and technical requirement.

Do not solve these problems by reducing the complexity of the requested result. Solve them by improving the application.

Do not generate a head when a complete character is required.

Do not generate a generic body when clothing research is required.

Do not ignore image descriptions.

Do not disconnect references from their instructions.

Do not create arbitrary factions without coherent identities.

Do not make procedural generation uncontrollable.

Do not require the user to write technical code to change ordinary game rules.

Do not deliver ZIP-only game packages.

Do not substitute an alternative game generator for Godot.

Do not leave these capabilities as proposed future features.

Implement them.

EXECUTION ORDER

1. Activate Plan Mode.
2. Inspect the complete existing application.
3. Inspect the current reference-management system.
4. Inspect the current character-generation pipeline.
5. Inspect the current Godot integration.
6. Identify every missing capability.
7. Research and verify the required development tools.
8. Design the new interconnected architecture.
9. Implement full-body reconstruction.
10. Implement multimodal visual research.
11. Implement image-description association.
12. Implement the two reference-submission modes.
13. Implement the expanded reference categories.
14. Implement faction intelligence and procedural population systems.
15. Implement both game-creation modes.
16. Implement native platform packaging.
17. Execute all required tests.
18. Correct all identified defects.
19. Rebuild the previous defective game through the actual application.
20. Verify the final results.

Do not report completion until the actual application has been upgraded and the new functionality has been tested.

This is a permanent correction to the application's capabilities and development methodology.

THE OBJECTIVE IS NOT TO GENERATE A QUICKER GAME. THE OBJECTIVE IS TO BUILD AN APPLICATION THAT CAN UNDERSTAND, RESEARCH, CONSTRUCT, VERIFY, AND PRODUCE COMPLETE VIDEO GAMES WITH THE REQUIRED LEVEL OF ARTISTIC AND TECHNICAL COMPLEXITY.
