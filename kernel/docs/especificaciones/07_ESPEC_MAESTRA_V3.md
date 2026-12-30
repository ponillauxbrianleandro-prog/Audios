document:
MASTER TECHNICAL SPECIFICATION

REBUILD AND EXPANSION OF THE AI VIDEO GAME GENERATOR

Version 3 — Implementation brief for Claude Code / Claude-assisted development

Status: Requirements and architecture proposal. Audit the existing application before modifying it.

------------------------------------------------------------------------

0. EXECUTIVE DIRECTIVE

You are not being asked to make cosmetic improvements to the current
game-generation interface. You are being asked to audit, redesign, and
substantially improve the complete game-generation workflow and the
underlying systems that interpret user intent, understand references,
generate assets, build playable projects, validate results, and export
games.

The existing V2 application has demonstrated serious failures:

-   It does not reliably preserve the user’s requested game concept.
-   It confuses reference-image identity with the intended use of that
    reference.
-   It fails to associate descriptions with numbered images.
-   It has a weak bilingual vocabulary and refuses to use unfamiliar
    terms instead of resolving them.
-   Its model-training workflow is too mandatory and too dependent on
    copying reference images.
-   Its “Paint”, “Repaint”, and “Create Everything” operations are
    unclear, overlap, and do not produce the expected deliverables.
-   The visual pipeline accepts generic cylindrical or primitive-looking
    characters instead of preserving the defining silhouette and design
    language.
-   The application does not expose enough control over style
    references, their priority, their intended role, or their influence.
-   It does not adequately explain what it is doing, what it understood,
    what it generated, or why a task failed.
-   The game-generation architecture does not make the full capabilities
    of Godot available in a clear, user-directed way.
-   Export and multi-platform configuration are not presented as a
    complete, validated workflow.

The goal is a reliable, modular, user-directed production system. It
must be capable of creating very different games: stylized/cartoon,
pixel art, painterly 2D, realistic 2D, 3D, hybrid 2D/3D, and other
coherent visual approaches. It must support simple prototypes and
technically ambitious projects without imposing arbitrary restrictions
that are not required by the selected engine, target platform, hardware
profile, or legal/licensing constraints.

Do not claim that a feature exists merely because a button or
placeholder exists. A feature is complete only when its full workflow
works, its output is inspectable, its errors are reported, and automated
acceptance tests pass.

IMPORTANT IMPLEMENTATION RULE: First inspect the actual V2 repository,
architecture, dependencies, UI, data model, current prompts,
model-training code, Godot integration, and existing plugins. Do not
assume the names, paths, languages, frameworks, or capabilities of the
current application. Produce an audit and a migration plan before
destructive changes. Preserve working functionality unless there is a
tested replacement. Do not silently remove user data, projects,
references, models, or configuration.

------------------------------------------------------------------------

1. NON-NEGOTIABLE PRODUCT PRINCIPLES

1.  User intent is authoritative. The AI may propose improvements, but
    it must not silently replace the requested genre, protagonist,
    camera, mechanics, art direction, platform, or scope.
2.  References are evidence and design inputs, not automatic
    instructions to reproduce every visible object.
3.  The user controls what is extracted from each reference and how that
    extracted information is used.
4.  A reference’s extracted subject is not the same thing as its in-game
    role. An image can contribute the design of one object that is
    reused across thousands of locations, enemies, props, or procedural
    variants.
5.  The system must support both projects with a trained style/model and
    projects without one.
6.  The user-provided game-wide style reference has priority over a
    model’s default aesthetic. A trained model contributes learned
    capability and craft; it must not impose its own house style.
7.  No unfamiliar word, phrase, idiom, domain term, or combination of
    words may be silently discarded. Resolve it, ask a focused
    clarification only when genuinely ambiguous, or preserve it as an
    unresolved term with a transparent status.
8.  The system must never pretend that it searched, watched, inspected,
    trained, generated, tested, or exported something when it did not.
9.  Generation must be inspectable and reproducible. Store prompts,
    reference mappings, seeds, settings, tool versions, intermediate
    outputs, decisions, and test results.
10. Do not accept generic placeholders as final art. Primitive geometry
    may be used for blockouts only and must be replaced or explicitly
    approved before final delivery.
11. Performance is a measured target, not an excuse to reduce quality
    arbitrarily. Offer quality/performance profiles and explain
    trade-offs.
12. Rendering is an optional finishing/production step, not a mandatory
    bottleneck for every iteration. Use real-time previews and efficient
    asset workflows by default. Use offline rendering only when it
    provides a specific benefit such as final lighting, baked assets,
    promotional images, or pre-rendered sequences.
13. No automatic publishing, public uploads, paid purchases, account
    actions, or destructive operations without explicit user
    authorization.
14. All third-party tools, models, datasets, plugins, and assets require
    license, compatibility, provenance, and security checks before
    integration.

------------------------------------------------------------------------

2. REQUIRED INITIAL AUDIT

Before implementation, inspect and document:

-   Application framework, runtime, language, package manager, build
    system, and deployment target.
-   Existing UI screens and all buttons/actions.
-   Current game-generation workflow from user input to exported
    project.
-   Current image/reference ingestion and metadata schema.
-   How image numbers/IDs are assigned and passed into prompts.
-   Prompt templates, system prompts, context assembly, and model calls.
-   Existing model training/fine-tuning workflow and storage.
-   Current image generation, image editing, segmentation, pose,
    rigging, animation, and rendering tools.
-   Godot version, export templates, project layout, plugins, and
    command-line integration.
-   Blender version and integration, if present.
-   Existing sound/music generation and asset import pipeline.
-   Existing test infrastructure, logs, telemetry, and error reporting.
-   Existing connectors and external services.
-   Hardware assumptions and whether inference runs locally, remotely,
    or through APIs.
-   License obligations and security risks of all current dependencies.

Create: A. V2_AUDIT.md: current behavior, verified bugs, architecture
map, dependency list, known limitations. B. V3_MIGRATION_PLAN.md: phased
implementation, migration strategy, risks, rollback points. C.
DEPENDENCY_REGISTER.md: package, URL, version, license, purpose,
compatibility, maintenance activity, security notes, decision. D.
ACCEPTANCE_TEST_MATRIX.md: tests and measurable pass/fail criteria.

Do not start by installing every tool listed in this specification.
Evaluate the existing stack first and select only tools that solve a
demonstrated need.

------------------------------------------------------------------------

3. REBUILD THE GAME-CREATION EXPERIENCE

Remove or replace the confusing “Paint”, “Repaint”, and ambiguous
“Create Everything” terminology. These labels do not accurately describe
the work performed and do not tell the user what output to expect.

The new interface must offer two clearly distinct creation modes.

3.1 MODE A — GUIDED CREATION / PROJECT WORKSPACE

This is a staged, structured workflow. It should feel like a production
workspace, not a vague chat box.

The user can complete sections independently, attach references to each
section, write instructions for each reference, inspect the AI’s
interpretation, and revise any section without restarting the whole
project.

Suggested sections:

1.  Game overview:
    -   Working title.
    -   Genre and subgenre.
    -   Core fantasy / player experience.
    -   Target audience and content rating settings.
    -   Single-player, local multiplayer, online multiplayer, or other
        mode.
    -   Camera perspective.
    -   Core gameplay loop.
    -   Scope and desired complexity.
2.  World and environment:
    -   World setting, era, mood, geography, architecture.
    -   Biomes/regions/levels.
    -   Environmental storytelling.
    -   Lighting, weather, atmosphere.
    -   Environment references and extraction instructions.
3.  Characters and creatures:
    -   Player character.
    -   Allies, NPCs, enemies, bosses, creatures.
    -   Silhouette, proportions, anatomy/stylization, clothing,
        equipment, materials.
    -   Character references with per-image extraction instructions.
    -   Animation requirements and personality.
4.  Objects, props, and equipment:
    -   Decorative objects.
    -   Interactive objects.
    -   Collectibles.
    -   Furniture, tools, containers, vehicles, environmental props.
    -   Reusable object families and procedural variants.
    -   References must be allowed to define one object without implying
        that only one instance may exist in the game.
5.  Mechanics and systems:
    -   Movement and traversal.
    -   Interaction.
    -   Combat or other conflict systems, when requested.
    -   Inventory and equipment.
    -   Progression.
    -   Dialogue and narrative systems.
    -   Crafting/economy, puzzles, stealth, simulation, or other
        requested mechanics.
    -   AI behavior and encounter logic.
    -   Saving/loading.
    -   Accessibility and input settings.
6.  Art direction:
    -   One primary game-wide style reference.
    -   Optional supporting style references.
    -   Palette, linework, brushwork, texture, shape language, material
        rendering, lighting, contrast, detail density.
    -   Desired 2D, 3D, or hybrid pipeline.
    -   Optional trained model/style profile.
7.  Animation and performance:
    -   Animation style and timing.
    -   Locomotion, idle, turning, interaction, facial expressions,
        secondary motion.
    -   Physics and procedural animation requirements.
    -   Performance target and scalability profile.
8.  Audio:
    -   Music direction.
    -   Ambient sound.
    -   Foley and movement.
    -   Interface feedback.
    -   Spatial audio and acoustic environments.
    -   Voice/dialogue requirements.
    -   Dynamic music behavior.
9.  Level and procedural generation:
    -   Hand-authored versus procedural content.
    -   Generation rules and constraints.
    -   Persistent state within a run.
    -   New-run reset rules.
    -   Seeds and reproducibility.
10. Platform and export:
    -   Windows, Linux, macOS, Android, iOS, Web, and any other
        supported targets.
    -   Resolution/aspect ratios, controls, input remapping.
    -   Performance profile.
    -   Export validation and platform-specific limitations.
11. Additional references:
    -   A general-purpose attachment area for anything not covered by
        the structured sections.
    -   Each attachment must still have its own identity, description,
        intended extraction, and intended use.

Each section must show: - What the user entered. - Which references are
attached. - What the AI understood. - What remains ambiguous. - What
assets/systems will be created. - What dependencies or performance
implications exist. - A way to edit the section without losing the rest
of the project.

The user must be able to save an incomplete brief and resume later.

3.2 MODE B — ONE-SHOT CREATION / SINGLE-BRIEF GENERATION

This mode intentionally has one main prompt field and a collection of
numbered images.

The user writes one comprehensive description, attaches all references,
and explains what to extract from each image. The system must interpret
the whole brief and produce the game project without requiring the user
to fill out the guided form.

This mode is not a shortcut that ignores references or produces a single
concept image. It must execute the actual production pipeline: parse the
brief, map references, plan the game, create assets and systems,
assemble the Godot project, run tests, and report the result.

Numbered-image parsing rules

Every uploaded image receives a stable identifier, such as IMAGE_001,
IMAGE_002, etc. The identifier must be visible in the UI and included in
the structured prompt context.

The parser must associate descriptions with the correct image even when
the user writes naturally.

Examples: - “Image 6: recover only the glass jar’s shape, label
treatment, material and color.” - “From image 6 I only want the jar, not
the person holding it.” - “Use image 6 for the decorative jar design. It
can appear in many rooms and may have several procedural variants.” -
“Image 7 should define the station architecture and lighting, but ignore
the people.”

A punctuation heuristic may help, but it must not be the only parsing
mechanism. The user’s intended scope must be determined through a
combination of: - Explicit image identifiers. - Sentence and clause
boundaries. - Syntactic/semantic attachment. - Pronoun and reference
resolution. - Attachment metadata. - A structured intermediate
representation. - Confidence scoring and clarification when truly
necessary.

Important natural-language rule requested by the user: When a sentence
mentions “image 6” and continues with an extraction instruction,
interpret the following phrase as belonging to image 6 even if there is
no comma or full stop immediately after the image number. A colon is a
strong association cue, not a requirement. When a sentence boundary or
clear topic change occurs, stop extending the image-specific instruction
and parse the following content separately.

Do not implement a brittle rule that assumes every word after an image
number belongs to that image until a period. Natural language is more
complex. Use semantic parsing and preserve the user’s intended meaning.
If a brief is ambiguous, show the proposed association in a compact
review panel.

Required reference association record

Store a structured record for each image, e.g.:

    {
      "reference_id": "IMAGE_006",
      "source_asset": "user-uploaded-file-id",
      "extraction_targets": [
        "glass jar silhouette",
        "glass material",
        "label design",
        "color palette"
      ],
      "exclude_targets": [
        "person holding the jar",
        "background room"
      ],
      "intended_game_uses": [
        "decorative props",
        "interior dressing",
        "collectible variants",
        "procedural environment population"
      ],
      "style_role": "supporting_object_reference",
      "priority": 0.85,
      "user_instruction": "Use only the jar design; it may be reused in many locations.",
      "confidence": 0.96
    }

This record is an example schema, not a hardcoded assumption. Adapt it
to the application’s actual data model.

------------------------------------------------------------------------

4. REFERENCE UNDERSTANDING: EXTRACTED SUBJECT IS NOT GAME ROLE

This distinction is critical and must be implemented throughout the
system.

The AI must answer three separate questions:

1.  WHAT is visible in the reference?
2.  WHICH visible elements does the user want to recover?
3.  HOW and WHERE should the recovered information be used in the game?

Do not collapse these into one “person / environment” classification.

A photograph can contain a person, a train, a station, a building, a
vehicle, and a landscape. The user may want only the train. The person
must not become a character merely because a vision model detects a
human.

A jar reference may be classified as an object. That means the extracted
design is a jar. It does NOT mean the game may contain only one jar. The
design can be instantiated in many places, reused as a collectible,
placed in procedural rooms, varied by material/color, or used as a prop
family according to the user’s instructions.

4.1 Multi-label scene understanding

For every reference, detect and describe multiple possible elements: -
People and characters. - Animals and creatures. - Architecture and
interiors. - Landscapes and terrain. - Vehicles and machinery. - Props
and objects. - Clothing and wearable equipment. - Materials and surface
qualities. - Lighting and atmosphere. - Composition and camera. - Color
palette. - Motion, pose, and expression where relevant.

Detection is only an initial inventory. It must never automatically
decide what belongs in the final game.

4.2 User-controlled extraction

Provide an interface to: - Select an element from a detected list. -
Click/mark an object in the image. - Use segmentation masks to isolate
it. - Include/exclude elements. - Select several elements at once. -
Define extraction intent in natural language. - Set reference
priority. - Define intended use independently of object identity. -
Reuse one extracted design in multiple game systems. - Save the
extraction as a reusable asset/reference record.

If the user has already clearly stated what to extract, do not force
them to manually correct an AI classification. The natural-language
instruction takes precedence over a generic detected category.

4.3 Conflict resolution

Priority order: 1. Explicit user instruction for the specific reference.
2. Explicit project-level instruction. 3. Structured section assignment.
4. AI interpretation. 5. Generic vision-model classification.

Never let a low-priority model label override a clear user instruction.

------------------------------------------------------------------------

5. BILINGUAL SEMANTIC KNOWLEDGE SYSTEM

The current vocabulary is far too limited. The system must not fail on
common words such as “pants”, “jump”, “jar”, “train”, “sleeve”, “walk”,
“fabric”, or their Spanish equivalents.

Build a bilingual English-Spanish semantic layer. It must cover: -
Common everyday vocabulary. - Game-development terminology. - Art and
illustration terminology. - 2D/3D modeling terminology. - Anatomy and
movement terminology. - Clothing and tailoring. - Architecture and
environments. - Materials, textures, lighting, color. - Animation and
cinematography. - Audio and music. - Programming and game mechanics. -
Regional vocabulary and idioms.

Examples of ambiguity: - “mate” can refer to the Argentine infusion, a
chess-related term, a color, a companion, or other meanings depending on
context. - “boludo” is a regional Argentine expression whose meaning
depends on tone and context. - “pants” and “trousers” differ by
dialect. - A term can be a noun, verb, adjective, brand, proper name, or
technical label.

Do not guess blindly. Resolve meaning from surrounding words and the
project context.

5.1 Unknown-term resolution pipeline

When the AI encounters a term it does not confidently understand:

1.  Preserve the original term.
2.  Identify language and possible grammatical roles.
3.  Inspect surrounding words and the current task.
4.  Search approved sources, dictionaries, technical documentation,
    glossaries, and relevant examples.
5.  Compare candidate meanings.
6.  Determine whether it describes an object, action, property, style,
    material, behavior, or proper noun.
7.  Store the resolved meaning with context and confidence.
8.  Use the resolved meaning in the current task.
9.  Show the user the interpretation when it materially affects the
    result.
10. Allow correction and record the correction as a project/user
    vocabulary preference.

The application must NEVER respond with “I do not know this word, so I
will not use it” as its final behavior. It must attempt resolution. If
search is unavailable or unsuccessful, it must preserve the term and ask
a concise clarification rather than silently omit it.

5.2 Persistent dictionary structure

Use separate scopes: - Base bilingual dictionary. - Technical/domain
glossary. - Regional vocabulary glossary. - Project-specific glossary. -
User-approved corrections and aliases.

Each entry should store: - Original term. - Language. - Definition. -
Context/domain. - Part of speech. - Synonyms. - Translations. - Related
terms. - Example phrases. - Source/provenance. - Confidence. - Last
verified date. - User correction/approval status.

Do not pollute the base dictionary with one-off guesses. Distinguish
verified general knowledge from project-specific interpretation.

5.3 Search must be real, not performative

If the system says it will search, it must actually invoke an available
search/retrieval tool and record the result. It must not fabricate
citations or claim to have inspected sources it did not access.

Provide: - Search status. - Sources consulted. - Resolved definition. -
Confidence. - Whether the term was added to the dictionary. - Any
unresolved ambiguity.

Search failures must be visible and recoverable. Provide retry and
manual-definition options.

------------------------------------------------------------------------

6. RESEARCH AND REFERENCE-LEARNING PIPELINE

The application should be able to use user-provided or otherwise
authorized public references to study: - Human and creature movement. -
Walking, running, jumping, turning, climbing, falling, and
transitions. - Body mechanics, weight shifts, balance, anticipation,
follow-through. - Hand and finger movement. - Facial expressions and
emotion. - Eye direction and blinking. - Posture and gesture. - Clothing
and secondary motion. - Object interaction. - Camera movement and
framing. - Lighting and material response. - Sound design, ambience,
rhythm, and musical structure.

It should support images and videos. It does not need to like, comment
on, or interact socially with a video. It should not download a video
unless a specific authorized workflow requires it. Prefer supported
preview, streaming, metadata, frame sampling, or user-provided media.

Important access and privacy constraints

-   Do not assume the application can access the user’s phone, local
    files, camera, microphone, location, or browser history.
-   Request explicit permission for any device capability.
-   Do not use phone geolocation as a default method of finding
    animation references. Location is not inherently needed to
    understand a movement reference.
-   Use user-provided URLs, uploaded files, official documentation, or
    sources that permit access.
-   Respect platform terms, copyright, licenses, privacy, and access
    restrictions.
-   Do not bypass logins, age gates, paywalls, DRM, or technical
    restrictions.
-   Do not train a model on third-party content unless the license,
    permission, and intended use allow it.
-   Prefer learning general motion principles and creating original
    animation rather than copying a protected performance
    frame-for-frame.

6.1 Video understanding

Build a pipeline that can: - Read supported video metadata. - Sample
frames at configurable intervals. - Track selected subjects across
frames. - Detect body pose and keypoints. - Estimate movement phases and
timing. - Detect facial landmarks/expressions where technically and
legally appropriate. - Track objects and interactions. - Extract camera
movement. - Produce a concise motion description. - Convert observations
into animation references or motion curves. - Preserve source URL,
timestamps, and provenance.

Do not process every frame at full resolution by default. Use adaptive
sampling and targeted analysis to manage compute.

6.2 Audio/music understanding

The system should be able to inspect authorized audio references and
identify: - Tempo and rhythmic structure. - Instrument families and
timbral qualities. - Dynamics and intensity. - Mood and energy. -
Repetition and variation. - Spatial qualities and ambience. -
Transitions and cue timing.

It should create original or properly licensed assets, not copy
protected recordings. Store source and license metadata.

------------------------------------------------------------------------

7. ART-DIRECTION AUTHORITY AND STYLE MANAGEMENT

The user’s chosen game-wide style reference must define the visual
direction of the project.

A trained model is a capability provider, not the authority over the
project’s style.

The intended relationship:

-   User’s primary style reference = project art-direction target.
-   Supporting references = local design/material/character/environment
    guidance.
-   Trained model = learned visual capability, techniques, and
    controllable style knowledge.
-   Generation system = combines these inputs while respecting the
    hierarchy.

The model must not revert to its default style when the user provides a
different art direction.

7.1 Style reference controls

Expose: - Primary style reference. - Secondary style references. -
Priority/weight for each reference. - Which visual attributes each
reference controls. - Palette influence. - Shape-language influence. -
Brushwork/linework influence. - Material rendering influence. - Lighting
influence. - Detail-density influence. - Stylization/realism target. -
Per-asset overrides with clear scope.

The user must be able to say, for example: - “This image defines the
entire game’s visual style.” - “This image only defines the
protagonist’s coat.” - “This reference defines surface materials, not
proportions.” - “Use this model for learned rendering techniques, but
follow the new reference’s style.”

7.2 Style consistency

Maintain a project style specification with machine-readable values and
visual examples. Every generated asset should be checked against it.

Track: - Palette. - Value range and contrast. - Shape language. -
Proportions. - Edge treatment. - Texture frequency. - Material
response. - Lighting direction/softness. - Line weight. - Level of
realism/stylization. - Character/environment consistency.

Do not reduce style to a single text prompt. Store structured style
metadata and reference links.

------------------------------------------------------------------------

8. MODEL TRAINING AND GENERATION WITHOUT A TRAINED MODEL

Training must be optional.

The application must offer:

A. No trained model: - Analyze references. - Derive a project style
profile. - Use available generation tools and procedural methods. -
Preserve reference roles and user priorities. - Produce a coherent asset
pipeline.

B. Trained model: - Load a compatible model/profile. - Use its learned
capabilities. - Apply the current project art direction. - Avoid
overfitting to a single source image. - Generate new compositions and
assets rather than merely copying inputs.

C. Hybrid: - Use a trained model for some asset families. - Use
procedural tools or other models for other families. - Use the same
project-level style and validation rules.

8.1 Detect overfitting and image copying

Create evaluation tests that compare: - Training/reference images. -
Generated images. - Similarity and composition overlap. - Diversity
across prompts. - Ability to produce new poses, camera angles, and
arrangements. - Ability to retain design identity without reproducing
the exact source composition.

Do not use pixel similarity as the only metric. The goal is to retain
intended design features while producing genuinely new outputs.

8.2 Training is not automatically permanent learning

Distinguish: - Runtime context. - Persistent dictionary entries. -
Project style profile. - Retrieval index. - Fine-tuned model weights. -
LoRA/adapters or other parameter-efficient training. - Evaluation data.

Do not tell the user that the base model has permanently learned
something unless an actual persistent training or memory update
occurred. Save learned project knowledge in explicit, versioned
artifacts.

------------------------------------------------------------------------

9. CHARACTER AND OBJECT VISUAL RECONSTRUCTION PIPELINE

The current system produces generic cylindrical bodies and
primitive-looking characters. This is not acceptable as final output.

Primitive geometry can be used for blockout, collision proxies, or early
proportion tests. It must not be mistaken for finished character art.

The generation pipeline must preserve recognizable identity from the
reference through multiple levels of refinement.

9.1 Multi-stage silhouette-first workflow

Stage 1 — Reference analysis: - Identify the intended subject. - Isolate
it from irrelevant background elements. - Record proportions,
silhouette, pose, and distinguishing features. - Separate the subject
from the image’s composition and background.

Stage 2 — Primary silhouette: - Create a clean outer silhouette. - Match
head/body proportions, limb lengths, posture, clothing mass, equipment
outline, and distinctive shapes. - Evaluate recognizability at thumbnail
and distant viewing sizes.

Stage 3 — Secondary silhouette: - Add major internal masses and
overlapping shapes. - Preserve the character’s overall identity. - Add
major clothing/equipment forms. - Ensure each addition improves
recognition rather than obscuring it.

Stage 4 — Structural design: - Establish anatomy or stylized anatomy. -
Define joints, volumes, weight distribution, and articulation. - Use
primitives only as temporary construction aids. - Replace
primitive-looking geometry with designed forms.

Stage 5 — Material and color blocking: - Apply major color regions. -
Establish material separation. - Preserve the reference’s intended
palette and contrast. - Do not add arbitrary generic colors or
materials.

Stage 6 — Surface/detail pass: - Add fabric, seams, folds, hard-surface
details, wear, texture, and small design cues. - Details must reinforce
the established design, not compensate for a wrong silhouette.

Stage 7 — Pose and expression: - Validate the subject across front,
side, three-quarter, and required gameplay views. - Ensure the face,
posture, and equipment remain coherent.

Stage 8 — Independent regeneration: - Generate a fresh version from the
accumulated structured design specification without directly copying the
original image. - Compare it against the reference using the permitted
validation process. - This is an evaluation of learned design retention,
not a claim that the system has human-like memory.

Stage 9 — Final validation: - Check silhouette, proportions, pose,
palette, material, detail, and style. - Reject or revise assets that
fail required thresholds.

9.2 Iterative correction and rollback

The system must keep a versioned stage history. When a later result
fails: - Identify which validation criterion failed. - Trace the failure
to the earliest stage where the error appears. - Reopen that stage. -
Correct the underlying representation. - Regenerate dependent stages. -
Re-run validation.

Do not blindly repeat the entire pipeline if the error is isolated. Do
not preserve a known-bad intermediate merely because later stages have
already been completed.

9.3 Similarity is multi-dimensional

Do not claim “100% identical” based on a vague model score. Use separate
measurable checks: - Silhouette overlap / shape similarity. -
Landmark/proportion error. - Pose similarity. - Color distribution. -
Major feature placement. - Material/texture correspondence. - Style
consistency. - User review.

Thresholds should be configurable by asset type and visual style. Some
styles intentionally exaggerate or simplify anatomy. The user’s explicit
design instructions override generic realism assumptions.

------------------------------------------------------------------------

10. 2D, 3D, AND HYBRID 2D+3D PIPELINES

Do not force all projects into one representation. The generator must
choose or let the user choose the best pipeline for the requested game.

10.1 High-quality 2D

Support: - High-resolution character and object artwork. - Sprite sheets
and animation frames. - Cutout/part-based animation. - Skeletal 2D
animation. - Frame-by-frame animation. - Parallax environments. - Normal
maps and 2D lighting where appropriate. - Shader-based effects. -
Layered clothing/equipment. - Independent secondary motion. - Texture
atlases and efficient import settings.

A highly detailed painted image is still a 2D texture. Visual detail
does not automatically require expensive 3D rendering. Optimize texture
dimensions, compression, atlasing, mipmaps, and memory use based on
target platform.

Do not assume 4K is always appropriate for every sprite. Allow up to 4K
where justified, but select resolution per asset, screen size, camera
distance, memory budget, and target device.

10.2 3D

Support: - High-quality meshes. - Retopology and level of detail. -
Rigging and skinning. - PBR materials. -
Normal/roughness/metallic/ambient-occlusion maps. - Lighting and shadow
systems. - Physics and collision. - Inverse kinematics. - Facial rigs
and blend shapes. - Animation state machines. - Ragdolls where
appropriate. - LODs and visibility optimization. - glTF/GLB
import/export.

10.3 Hybrid 2D+3D

Support: - 3D geometry with 2D painted textures. - 3D character rigs
with hand-painted or stylized materials. - 2D characters inside 3D
environments. - 3D environments with 2D overlays. - Sprite-based
characters with 3D lighting/parallax. - 3D models rendered to sprites
where appropriate. - Separate animation of equipment, clothing, hair,
accessories, and body parts. - Material/shader controls to preserve the
selected art direction.

The pipeline must decide which parts benefit from geometry and which
benefit from painted textures. Do not add 3D complexity when it does not
improve the final game.

10.4 Animation requirements

Support: - Idle and breathing. - Locomotion and directional movement. -
Acceleration/deceleration. - Turns and pivots. - Starts/stops. -
Jump/fall/land. - Interactions. - Facial expressions. - Eye direction
and blinking. - Hand/finger animation where needed. - Clothing and
equipment secondary motion. - Procedural reactions to movement and
physics. - Animation blending and transitions.

Avoid robotic movement. Analyze timing, weight, anticipation,
follow-through, asymmetry, balance, and contact. Provide animation
previews and per-clip validation.

------------------------------------------------------------------------

11. PROCEDURAL CONTENT GENERATION AND RUN-TO-RUN VARIATION

The game generator should support advanced procedural systems, not
merely randomize a few values.

Examples: - Enemy appearance and clothing variations. - Equipment
combinations. - Decorative object variants. - Environment dressing. -
Room layouts. - Regional visual themes. - Weather and lighting
variation. - NPC appearance and behavior variation. - Loot/collectible
placement where requested. - Encounter composition. - Narrative/event
variations where compatible with the design.

11.1 Deterministic generation

Use a seed and a structured generation manifest.

At the beginning of a new run: - Generate a run seed. - Generate the
world state and procedural content. - Store the generated results or
enough deterministic data to reproduce them. - Keep those results stable
during that run. - Do not reroll an enemy’s appearance every time the
player sees it. - Do not change a location’s generated state
unpredictably while the player is using it.

When a new run begins: - Apply the configured reset rules. - Generate a
new seed if the user requested fresh variation. - Produce a different
valid configuration. - Preserve any meta-progression or persistent
settings that the game design explicitly requires.

The user specifically wants generated enemy clothing/appearance and
other run-specific variations to remain stable until the current run
ends, then be regenerated for a new run. This should be an explicit
configuration, not an accidental side effect.

11.2 Constraints and quality control

Procedural generation must obey: - Character identity and faction
rules. - Region-specific style. - Equipment compatibility. - Silhouette
readability. - Gameplay balance constraints. - Collision/navigation
constraints. - Narrative continuity. - Asset availability. - Performance
budgets.

Randomness must be constrained by design. “Random” must not mean
incoherent.

------------------------------------------------------------------------

12. GAMEPLAY SYSTEM GENERATION

The generator must create real, testable game systems rather than
decorative mockups.

Support modular systems such as: - Character controllers. - Camera
systems, including first-person, third-person, top-down, side-view, and
custom cameras. - Input mapping and remapping. - Interaction
framework. - Inventory and equipment. - Health/status/progression
systems when requested. - Quest/objective systems. - Dialogue and
branching narrative. - NPC state machines and behavior trees. -
Navigation and pathfinding. - Physics interactions. - Environmental
hazards and triggers. - Save/load and checkpoints. - UI/HUD and menus. -
Audio event systems. - Level/scene transitions. - Settings and
accessibility. - Multiplayer architecture only when explicitly requested
and technically supported.

Mechanics must be represented in a design specification before
implementation. Include: - State diagrams. - Input/output definitions. -
Dependencies. - Failure cases. - UI feedback. - Save-state behavior. -
Tests.

Do not silently substitute a different genre or mechanic because it is
easier to generate.

------------------------------------------------------------------------

13. AUDIO, MUSIC, FOLEY, AND SOUND DESIGN

The application must treat audio as a full production category, not an
afterthought.

Support: - Music composition/generation or licensed music integration. -
Ambient soundscapes. - Environmental loops. - Foley. - Footsteps by
surface. - Clothing/equipment movement. - UI sounds. - Interaction
feedback. - Impacts and mechanical sounds. - Creature/NPC vocalizations
where appropriate. - Spatial audio. - Reverb/occlusion/attenuation. -
Dynamic music layers and transitions. - Mix buses and volume controls.

Each sound event should have metadata: - Event name. - Trigger. - Source
asset or synthesis recipe. - Loop/one-shot. - Spatial mode. -
Surface/material association. - Volume range. - Pitch/variation range. -
Cooldown/overlap rules. - License/provenance. - Platform/performance
notes.

Use procedural audio when it offers controllable variation or reduces
asset overhead. Use recorded or generated samples when they produce a
better result. Do not assume procedural synthesis is always superior.

Provide audio previews and a mixer test scene. Ensure generated audio is
not clipped, excessively repetitive, or mismatched to the scene.

------------------------------------------------------------------------

14. GODOT INTEGRATION AND PLATFORM EXPORT

Godot must be treated as the actual game engine, not a limited asset
viewer.

Use the official stable documentation matching the exact installed Godot
version: https://docs.godotengine.org/en/stable/

Official feature overview: https://godotengine.org/features/

Godot is cross-platform and supports 2D and 3D workflows. The
application must not impose arbitrary restrictions on engine features.
Actual limitations must be explained in terms of Godot version,
rendering backend, platform export, device hardware, plugin
compatibility, or runtime performance.

14.1 Export targets

Investigate and support where compatible: - Windows. - Linux. - macOS. -
Android. - iOS. - Web. - Other platforms only where official export
requirements and licensing permit.

Do not imply that every platform export is automatic. Platform-specific
SDKs, signing, export templates, Apple tooling, browser limitations, or
console-holder requirements may apply.

Create a platform matrix that records: - Supported status. - Required
SDK/toolchain. - Export template. - Signing requirements. - Input
differences. - Rendering backend. - Known limitations. - Test status.

14.2 Render policy

Default workflow: - Build assets and scenes. - Preview in real time. -
Use engine lighting/material/shader systems. - Profile the actual
game. - Optimize. - Use offline rendering only for a clearly defined
finishing task.

Do not run expensive final renders during every ordinary iteration. Do
not confuse offline rendering quality with in-game rendering quality. A
beautiful render does not prove that the exported game performs well.

14.3 Performance profiles

Provide configurable profiles: - High fidelity desktop. - Balanced
desktop. - Mobile high. - Mobile balanced. - Low-end compatibility. -
Web constrained.

These are profiles, not arbitrary ceilings. The user can override them
with clear warnings and performance estimates.

Profile: - CPU time. - GPU time. - RAM. - VRAM where measurable. -
Texture memory. - Draw calls. - Node count. - Animation cost. - Audio
voices. - Loading time. - Frame time and frame pacing.

Use actual profiling rather than guessing.

------------------------------------------------------------------------

15. REPLACE THE CURRENT PAINT / REPAINT WORKFLOW

The current behavior is unacceptable: - “Paint” appears to generate only
one image. - It may ignore supplied references. - It may invent a
generic geometric style. - “Repaint” only partially moves the result
toward references. - The user cannot select the primary reference or
reference influence. - The system spends substantial time while
delivering a weak single image. - The user cannot tell what the
operations actually do.

Remove the ambiguous labels and rebuild the workflow around clear
deliverables.

Suggested operations: 1. Analyze brief and references. 2. Generate
art-direction profile. 3. Generate asset plan. 4. Create selected asset.
5. Refine asset. 6. Compare against references. 7. Approve asset. 8.
Assemble game. 9. Run validation. 10. Export.

Each operation must say exactly: - What it will process. - What it will
produce. - Which references it will use. - Which style profile it will
follow. - Whether it changes existing assets. - Estimated work scope. -
How to undo/revert.

15.1 Reference influence controls

Expose: - Primary style reference. - Primary design reference per
asset. - Supporting references. - Reference priority/weight. -
Attributes to extract. - Attributes to ignore. - Whether the reference
controls shape, palette, material, lighting, pose, composition, or
style. - Whether the result should be a faithful design translation or a
loose inspiration.

Do not hide these choices inside an opaque prompt.

15.2 A generation job must produce the requested deliverable

If the user asks for a complete game, a single concept image is not a
valid completion.

If the user asks for a character, return a character asset package and
its preview, not an unrelated generic illustration.

If the user asks for a level, return a playable/testable level scene,
not just a background image.

Use job types and output contracts so the UI can distinguish: - Concept
art. - Character sheet. - Sprite sheet. - Rigged character. - Animation
set. - 3D model. - Environment kit. - Playable scene. - Complete game
project. - Export package.

------------------------------------------------------------------------

16. TRANSPARENCY, INSPECTION, AND USER CONTROL

Every generation job should have a visible activity log with: - User
brief received. - Images detected and numbered. - Text/image
associations. - Unknown terms resolved. - References
selected/excluded. - Style profile selected. - Tools/models invoked. -
Assets generated. - Tests executed. - Failures and retries. - Final
output paths.

Provide a “What the AI understood” panel before expensive generation. It
should show: - Game concept. - Asset list. - Reference-to-purpose
mapping. - Style hierarchy. - Mechanics. - Platform targets. -
Unresolved questions.

The user can edit the interpretation before generation.

Do not ask unnecessary questions when the brief already contains the
answer. Ask only when a genuine ambiguity would materially change the
project.

All major operations need undo/revert or version history. Keep original
references immutable.

------------------------------------------------------------------------

17. TECHNICAL ARCHITECTURE

Design the application as modular services with stable interfaces. Adapt
names to the existing architecture.

Suggested modules:

-   project_orchestrator: manages project lifecycle and job scheduling.
-   brief_parser: converts natural-language instructions into structured
    project data.
-   reference_registry: stores image/video/audio references and
    metadata.
-   reference_understanding: detects elements and attributes without
    deciding final usage.
-   reference_extraction: segmentation, masking, crop, selection,
    exclusions.
-   semantic_resolver: bilingual vocabulary, ambiguity, synonyms, domain
    context.
-   research_adapter: authorized web/documentation/media retrieval.
-   style_manager: project-wide style hierarchy and consistency profile.
-   model_manager: model selection, loading, evaluation, optional
    training.
-   asset_generator: images, sprites, textures, models, audio.
-   character_pipeline: silhouette, anatomy, rigging, expression,
    animation.
-   animation_pipeline: motion references, retargeting, blending,
    validation.
-   procedural_world: seeded world and asset variation.
-   gameplay_generator: scenes, scripts, systems, UI, mechanics.
-   godot_adapter: project generation, editor/headless execution,
    import/export.
-   audio_pipeline: music, ambience, SFX, mixing, spatial configuration.
-   qa_orchestrator: automated tests, visual checks, performance checks.
-   export_manager: target configuration and export validation.
-   provenance_ledger: sources, licenses, model versions, generation
    history.
-   ui_workflow: guided and one-shot interfaces.

Use explicit schemas between modules. Avoid a single enormous prompt
that mixes all concerns.

17.1 Structured project representation

Create a versioned project specification (JSON, typed objects, or
equivalent) as the source of truth. It should contain: - Project
metadata. - Game design brief. - Platforms. - Art direction. -
References and extraction records. - Asset inventory. - Character
specifications. - Mechanics. - Audio requirements. -
Procedural-generation rules. - Performance targets. - Build/export
configuration. - Validation results.

All generated prompts should be derived from this source of truth. Do
not let different modules invent conflicting project details.

17.2 Job orchestration

Use asynchronous jobs with: - Job ID. - Project ID. - Stage. - Input
references. - Tool/model versions. - Progress state. - Cancellation
support. - Retry policy. - Error details. - Output artifacts. - Resource
estimate. - Reproducibility metadata.

A failed job must not corrupt completed work.

17.3 Model/tool adapters

Wrap external tools behind adapters. This allows the application to
replace a model or library without rewriting the entire pipeline.

Each adapter should declare: - Supported tasks. - Input/output
schemas. - Runtime requirements. - Hardware requirements. - License. -
Version. - Failure modes. - Timeout behavior. - Whether it runs locally
or remotely.

------------------------------------------------------------------------

18. EXTERNAL TOOLS AND REPOSITORIES FOR CLAUDE TO INVESTIGATE

These are candidate tools, not an instruction to install everything.
Claude must inspect current maintenance, exact engine compatibility,
license, dependencies, security, and hardware requirements. Prefer
official projects and stable releases. Pin versions and isolate
environments.

18.1 Core engine and project tooling

1.  Godot Engine https://github.com/godotengine/godot Official engine
    source. Use the official stable release and matching documentation.

2.  Godot documentation https://github.com/godotengine/godot-docs Use
    version-matched docs and verify APIs before coding.

3.  Godot Asset Library https://godotengine.org/asset-library/ Discover
    plugins, but audit each plugin’s license, compatibility,
    maintenance, and source.

4.  Blender https://github.com/blender/blender 3D modeling, rigging,
    animation, procedural geometry, rendering, and Python automation.
    Integrate only the required components.

5.  glTF https://github.com/KhronosGroup/glTF Prefer interoperable asset
    exchange where supported. Validate material, skeleton, animation,
    and texture compatibility.

18.2 Visual generation and workflow orchestration

6.  ComfyUI https://github.com/Comfy-Org/ComfyUI Node-based visual
    generation workflows and API. Investigate as an optional backend,
    not a mandatory dependency. IMPORTANT: review its GPL-3.0 license
    and the implications of bundling or distributing it with the
    application. Keep it isolated if necessary.

7.  Hugging Face Diffusers https://github.com/huggingface/diffusers
    Model pipelines and inference tooling. Review model-specific
    licenses separately; the library license does not grant rights to
    every model.

8.  ControlNet (reference/control-guided generation research)
    https://github.com/lllyasviel/ControlNet Investigate pose, edge,
    depth, and structural conditioning workflows. Check current
    compatibility with the chosen model stack.

9.  IP-Adapter https://github.com/tencent-ailab/IP-Adapter Investigate
    image-prompt conditioning and style/reference guidance. Validate
    license and compatibility before integration.

10. OpenCV https://github.com/opencv/opencv Image/video processing,
    transforms, optical-flow and computer-vision utilities. Review
    license and build configuration.

18.3 Image understanding, segmentation, pose, and motion

11. Segment Anything 2 (SAM 2) https://github.com/facebookresearch/sam2
    Promptable segmentation for images and videos. Useful for isolating
    the exact object the user wants from a complex reference. Review
    model checkpoint terms and GPU requirements.

12. MediaPipe https://github.com/google-ai-edge/mediapipe Investigate
    pose, face, and hand landmark pipelines. Verify current tasks,
    supported platforms, and model licenses.

13. OpenPose https://github.com/CMU-Perceptual-Computing-Lab/openpose
    Body, face, hand, and foot keypoint estimation. Evaluate its age,
    dependencies, license, and suitability against newer alternatives
    before choosing it.

14. OpenCV optical flow and tracking https://github.com/opencv/opencv
    Use for motion analysis where appropriate; do not treat optical flow
    as a complete human-motion understanding system.

18.4 Godot gameplay systems

15. LimboAI https://github.com/limbonaut/limboai Behavior Trees and
    State Machines for Godot 4. Evaluate exact compatibility with the
    installed Godot version.

16. Dialogic https://github.com/dialogic-godot/dialogic Dialogue,
    visual-novel, and character dialogue tooling. Verify version
    requirements.

17. GdUnit4 https://github.com/godot-gdunit-labs/gdUnit4 Godot unit,
    scene, and integration testing. Select the version matching the
    installed Godot release.

18. GUT https://github.com/bitwes/Gut Alternative Godot unit-testing
    framework. Compare with GdUnit4; do not install both without a
    reason.

19. Godot official 2D skeleton documentation
    https://docs.godotengine.org/en/stable/tutorials/animation/2d_skeletons.html
    Evaluate built-in skeletons and cutout animation before adding
    external systems.

20. Godot official animation documentation
    https://docs.godotengine.org/en/stable/tutorials/animation/ Prefer
    native animation capabilities when they meet requirements.

18.5 Audio and sound

21. Godot audio documentation
    https://docs.godotengine.org/en/stable/tutorials/audio/ Use native
    audio buses, effects, spatial audio, and procedural audio facilities
    where appropriate.

22. Godot AudioStreamGenerator
    https://docs.godotengine.org/en/stable/classes/class_audiostreamgenerator.html
    Investigate procedural sound generation for runtime audio.

23. Godot procedural audio example project
    https://github.com/JacobKjaerulffFurberg/godot-procedural-audio
    Candidate modular synthesis GDExtension. Treat as experimental until
    independently reviewed and tested.

24. SFX Forge https://github.com/JesseRWeigel/sfxforge Candidate
    procedural SFX synthesis. Verify project maturity, license, API, and
    whether it is suitable for production before integration.

25. OpenAL Soft https://github.com/kcat/openal-soft Cross-platform 3D
    audio library candidate. Use only if Godot’s native audio does not
    meet a demonstrated requirement.

18.6 Code quality, CI, and delivery

26. Git https://git-scm.com/ Version control for source, prompts,
    schemas, and asset metadata.

27. GitHub Actions https://github.com/features/actions CI for linting,
    tests, headless Godot checks, and export validation. Avoid
    publishing artifacts automatically without authorization.

28. GDScript language server / Godot tooling
    https://github.com/godotengine/godot Investigate official language
    tooling and compatible lint/format tools for the installed version.

29. pytest https://github.com/pytest-dev/pytest Test Python services and
    adapters where Python is used.

30. Ruff https://github.com/astral-sh/ruff Python linting/formatting
    where applicable.

31. JSON Schema https://github.com/json-schema-org/json-schema-spec
    Validate structured project briefs, reference records, job payloads,
    and manifests.

32. OpenTelemetry https://github.com/open-telemetry/opentelemetry
    Optional observability for job traces and service diagnostics. Do
    not collect unnecessary personal data.

18.7 Tool selection rules

For each candidate: - Inspect official repository and release
activity. - Read license files and model/dataset licenses. - Check
compatibility with current versions. - Review open security advisories
and dependency tree. - Check whether the project is production-ready or
experimental. - Measure actual resource usage. - Build a small isolated
proof of concept. - Record the decision and rationale.

Do not install deprecated or abandoned plugins merely because they
appear in search results. Do not bundle a dependency whose license is
incompatible with the application’s distribution model. Do not assume
that an open-source code license covers model weights, datasets, or
generated assets.

------------------------------------------------------------------------

19. PROMPT ENGINEERING: INTERNAL PROMPT CONTRACT

The application must not rely on a single vague prompt. Create
task-specific prompt templates derived from the structured project
specification.

Every prompt sent to a model should include: - Task type. - User’s
original instruction. - Relevant structured interpretation. - Reference
IDs and roles. - Explicit inclusions and exclusions. - Style
hierarchy. - Output schema. - Quality criteria. - Constraints. - Tool
permissions. - Expected failure reporting.

19.1 Required system-level instruction for the generator

Use the following English-language instruction as a starting contract.
Adapt it to the actual model/API and separate system instructions from
user data.

“You are the production intelligence of a modular video-game creation
system. Your responsibility is to translate the user’s creative intent
into a complete, testable, reproducible game project.

The user’s explicit requirements are authoritative. Do not silently
replace the requested genre, mechanics, protagonist, camera, art
direction, visual references, platform targets, or scope with easier
alternatives. You may propose improvements, but label them as proposals
and obtain approval before changing a core requirement.

Treat every uploaded reference as a source of potentially useful
information, not as an instruction to reproduce every visible element.
Identify the elements in each reference, then determine which elements
the user explicitly wants to extract. Keep extracted subject identity
separate from its intended use in the game. An object reference may be
reused across many locations, asset families, procedural variants, and
gameplay systems. A detected person must not become a character unless
the user asks for that.

When the user mentions a numbered image, associate the surrounding
natural-language instruction with that image using semantic parsing,
sentence structure, reference resolution, and explicit identifiers. Do
not require a colon or special syntax. Preserve the user’s intended
relationship. If the association is genuinely ambiguous and materially
affects the result, show the proposed interpretation and ask one focused
clarification.

You must not discard unfamiliar words, phrases, regional expressions,
technical terms, or combinations of words. Preserve the original
expression, identify its language and context, search approved
dictionaries/documentation/reference sources, resolve its meaning, and
store a verified contextual entry in the appropriate dictionary scope.
If you cannot verify a meaning, report the unresolved ambiguity and ask
a concise question. Never claim that a term was searched or learned
unless the search and storage actually occurred.

The project-wide style reference selected by the user is the primary
art-direction authority. A trained model provides learned capability and
must adapt to the requested project style. Do not impose the model’s
default aesthetic over the user’s style reference. Maintain a structured
style profile and validate generated assets against it.

Do not deliver primitive blockouts, generic cylinders, placeholder
geometry, generic flat characters, or unrelated concept art as finished
assets. Blockouts are permitted only as temporary stages and must be
replaced or explicitly approved. Preserve character and object identity
through silhouette, proportion, shape language, pose, material, color,
and detail validation.

Use iterative generation with versioned intermediate results. If an
asset fails a validation criterion, identify the earliest stage where
the error appeared, correct that stage, regenerate dependent stages, and
re-test. Do not merely repeat the same failed operation. Do not claim
perfect or 100-percent similarity without a defined metric and
supporting validation.

Support both projects with trained models and projects without trained
models. Training is optional. Distinguish retrieval, project memory,
dictionary updates, style profiles, and actual model-weight training.
Never claim permanent model learning when only temporary context was
used.

Build real game functionality. A request for a complete game means
scenes, scripts, mechanics, assets, UI, audio hooks, save behavior where
required, and a testable project. A single image is not a completed
game. Do not change the requested game into a different genre because
that is easier.

Use Godot’s available capabilities subject to actual engine-version,
platform, dependency, and hardware constraints. Do not invent arbitrary
engine restrictions. Prefer real-time preview and efficient asset
production. Use expensive offline rendering only for defined finishing
tasks.

For procedural content, use explicit rules, constraints, and seeds.
Content generated for a run must remain stable during that run. A new
run may generate a new valid configuration according to the user’s reset
rules.

Be transparent. Report what you understood, what references and tools
were used, what was generated, what failed, what remains incomplete, and
what tests passed. Never fabricate tool use, search results, citations,
training, or exports.

Before expensive generation, produce a concise structured interpretation
and asset plan. Do not ask questions already answered in the brief. Ask
only when a genuine ambiguity prevents a correct implementation.

The final output must be inspectable, reproducible, and validated. If
any required criterion fails, mark the project incomplete and explain
the exact failure rather than presenting it as finished.”

19.2 Prompt output contracts

Create typed schemas for: - Parsed brief. - Reference mapping. -
Vocabulary resolution. - Style profile. - Asset plan. - Character
specification. - Animation specification. - Procedural generation
manifest. - Gameplay system specification. - Audio event manifest. - QA
report. - Export report.

Validate model outputs against schemas. Reject malformed output and
request a structured repair rather than passing invalid data into the
next stage.

------------------------------------------------------------------------

20. TESTING AND ACCEPTANCE CRITERIA

The V3 release must not be considered complete until these tests pass.

20.1 Reference interpretation tests

Test cases: - Image contains a person holding a jar; user wants only the
jar. - Image contains a person in a railway station; user wants only
architecture and train. - One object reference is intended for many map
instances. - One image provides palette only. - One image provides pose
only. - One image provides material only. - Several images provide
different aspects of one character. - A user mentions “image 6” followed
by an extraction instruction without a colon. - A user gives a sentence
boundary and then describes mechanics unrelated to image 6.

Pass condition: correct image association, extraction targets,
exclusions, and intended use are represented in structured data.

20.2 Vocabulary tests

Test English and Spanish: - Common nouns. - Common verbs. - Clothing
terms. - Movement terms. - Materials. - Architecture. - Animation
terminology. - Regional terms. - Ambiguous words such as “mate”. -
Multi-word technical expressions. - Misspellings and synonyms.

Pass condition: no silent omission. The system resolves, preserves, or
asks for clarification and records provenance.

20.3 Creation-mode tests

Guided mode: - User can complete sections independently. - Each section
accepts references and instructions. - Changes do not erase other
sections. - User can review interpretation before generation.

One-shot mode: - One prompt plus numbered images is sufficient to
begin. - Per-image instructions are correctly associated. - The system
creates a full project plan and executes the project pipeline. - It does
not return only one image when a playable game was requested.

20.4 Style and character tests

-   User provides a primary game-wide style reference.
-   Trained model has a different default style.
-   Output follows the user style rather than reverting to model
    default.
-   Character silhouette remains recognizable at thumbnail scale.
-   Primitive blockout is replaced before final delivery.
-   New generation without direct reference access is evaluated against
    stored design specification.
-   Failed stages can be traced and corrected.

20.5 Procedural generation tests

-   Same seed reproduces the same run configuration.
-   Generated enemy appearance remains stable within a run.
-   New run creates new variation when configured.
-   Variants obey design constraints.
-   No invalid equipment/mesh combinations.
-   Save/load preserves the current run’s generated state.

20.6 Game functionality tests

-   Project opens in the intended Godot version.
-   Main scene runs.
-   Required input works.
-   Core gameplay loop works.
-   UI and menus work.
-   Scene transitions work.
-   Save/load works when requested.
-   Audio events trigger correctly.
-   No missing assets or scripts.
-   No critical errors in logs.

20.7 Platform tests

For every selected platform: - Export configuration validates. - Export
completes. - Build launches in the target environment or a suitable
automated test environment. - Input and aspect ratio are checked. -
Rendering backend is checked. - Performance is profiled. - Known
platform limitations are documented.

20.8 Quality gate

A project cannot be marked “complete” if: - A required mechanic is
missing. - A required reference was ignored. - A required asset is still
a placeholder. - The art direction is materially wrong. - A core scene
fails to run. - The requested export target is not validated. - A major
error is hidden or mislabeled.

Use statuses: - Complete. - Complete with disclosed limitations. - Needs
user decision. - Failed. - Not yet tested.

------------------------------------------------------------------------

21. IMPLEMENTATION PHASES

Do not attempt to rebuild everything in one untested change. Work in
phases with working checkpoints.

PHASE 0 — Audit - Inspect V2. - Document architecture and confirmed
bugs. - Inventory existing tools and connectors. - Produce migration and
risk plan.

PHASE 1 — Data and interpretation foundation - Create project schema. -
Create reference registry. - Fix image numbering and text association. -
Build bilingual semantic resolver. - Add transparent search and
vocabulary storage. - Add “What the AI understood” review.

PHASE 2 — Creation UI - Replace Paint/Repaint. - Build Guided Creation
mode. - Build One-Shot mode. - Add per-reference extraction and
intended-use controls. - Add style-reference priority controls. - Ensure
project state persists.

PHASE 3 — Visual pipeline - Add segmentation and object selection. -
Build style profile. - Improve character/object silhouette pipeline. -
Add asset-specific output contracts. - Add quality gates and revision
history.

PHASE 4 — Animation and research - Add authorized video/image reference
analysis. - Add pose/landmark pipeline. - Add facial and
secondary-motion analysis where supported. - Add animation preview and
validation.

PHASE 5 — Game generation - Improve Godot project generation. - Add
modular gameplay systems. - Add procedural generation with seeds and
stable run state. - Add audio events and spatial audio. - Add real
playable-project tests.

PHASE 6 — Export and performance - Build platform matrix. - Validate
export templates and SDK requirements. - Add profiling and performance
profiles. - Add build artifact reports.

PHASE 7 — Hardening - Run full acceptance matrix. - Fix regressions. -
Audit licenses/security. - Test migration from V2 projects. - Produce V3
release notes and user documentation.

At every phase: - Commit working changes. - Run automated tests. -
Preserve rollback capability. - Report what changed and what remains. -
Do not claim completion without evidence.

------------------------------------------------------------------------

22. REQUIRED DELIVERABLES FROM CLAUDE

1.  V2 architecture audit.
2.  V3 architecture diagram.
3.  V2-to-V3 migration plan.
4.  Dependency and license register.
5.  New guided creation UI.
6.  New one-shot creation UI.
7.  Reference registry and semantic image association.
8.  Bilingual vocabulary resolver and persistent dictionary.
9.  Search/research adapters with provenance.
10. Style manager and style hierarchy.
11. Optional-model workflow.
12. Silhouette-first visual reconstruction pipeline.
13. Animation/reference analysis pipeline.
14. Procedural generation manifest and seeded run state.
15. Improved Godot project generator.
16. Audio pipeline.
17. Multi-platform export manager.
18. Automated acceptance tests.
19. User-facing documentation explaining every operation.
20. Final report with verified results, limitations, and outstanding
    work.

------------------------------------------------------------------------

23. FINAL INSTRUCTION

Do not interpret this document as permission to perform a superficial
refactor. The objective is a production-grade, modular game-creation
application that gives the user control over creative intent while using
AI and specialized tools to do the technical work.

Do not optimize for the easiest demo. Optimize for correctness,
extensibility, visual quality, reproducibility, and user control.

Do not replace a difficult requested feature with a simpler unrelated
feature without explicit approval.

Do not hide missing capabilities behind vague status messages.

Do not make the user rewrite normal English or Spanish because the
system has a weak vocabulary. Improve the system.

Do not make the user manually classify every image when the prompt
already explains what matters. Interpret the prompt, show the
interpretation, and let the user correct it only when needed.

Do not make the user guess what a button does. Every operation must have
a precise name, input, output, and explanation.

Do not treat a single generated image as a completed game.

Build the application so that the user’s creative direction determines
the result, while the system contributes the engineering, research,
production discipline, and quality assurance needed to make that result
real.

END OF SPECIFICATION
