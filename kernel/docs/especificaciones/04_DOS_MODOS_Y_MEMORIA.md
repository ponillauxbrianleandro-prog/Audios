document:
ADDITIONAL SPECIFICATION: TWO CHAT WORKFLOWS, CONTINUOUS PROJECT MEMORY, INCREMENTAL PRODUCTION, AND AUTONOMOUS GAME COMPLETION
Purpose: Add this specification to the existing application architecture. It defines how the AI chat must behave from the first planning question through production, testing, delivery, later corrections, and confirmed project closure.
This is an extension to the existing application, not a replacement for its current systems. Before implementing it, inspect the current codebase and integrate these requirements into the architecture that already exists. Preserve working features. Do not create duplicate systems when an existing component can be extended.
1. THE NON-NEGOTIABLE PRINCIPLE
The application must offer two distinct ways to begin and conduct a game-production project:
Procedural Mode: a structured, guided, multi-stage conversation in which the user answers a carefully prepared sequence of questions. The AI begins useful production work while the user is still answering.
Complete Brief Mode: the user provides a comprehensive description of the desired game in one initial brief, optionally with references and attachments. The AI independently analyzes the brief, researches what is needed, plans the project, and carries it through production.
These are two different input and planning workflows, not two different standards of delivery.
Both modes must aim to deliver the same kind of result: a complete, playable, tested game that implements the agreed requirements. Neither mode is merely a prototype mode. Neither mode should intentionally stop at a concept, mock-up, collection of assets, or unfinished vertical slice unless the user explicitly changes the scope.
The user must be able to continue correcting, expanding, and improving the delivered game. Completion is a project lifecycle state, not a permanent lock.
2. CHAT CONTINUITY: NEVER FORGET AFTER AN ORDINARY MESSAGE
This requirement is critical.
An ordinary user message, an AI response, an uploaded image, a completed question, a generated asset, or a completed production task must not reset the active project context.
If the user sends a message, receives an answer, and then sends another message, the AI must continue from the complete relevant history of that same project. The user must never have to repeat the original brief, re-upload the same references, copy an earlier message, or explain again what the AI was already told.
The system must treat the conversation as a persistent project procedure:
Every user answer becomes part of the project's authoritative requirements and history.
Every uploaded reference becomes a registered project asset with an ID, role, metadata, and link to the relevant requirement.
Every AI interpretation, decision, question, accepted proposal, rejected proposal, generated asset, and completed task is recorded.
Every later stage can access the earlier decisions and the original user intent.
If the AI is uncertain whether a new instruction replaces or supplements an earlier one, it must preserve the earlier requirement and ask one focused clarification when the difference materially affects the result.
A correction to one part of the project must not silently erase unrelated requirements.
The AI must be able to explain what it is currently building and which earlier user instructions justify that choice.
Do not implement a “forget everything after each answer” workflow. Do not start a fresh AI context after each questionnaire section. Do not make the user manually carry context between messages.
2.1 Active project state and durable memory
Conversation context and project memory are related but not identical. Implement a durable project-state layer outside the model's temporary context window.
At minimum, maintain:
project_manifest: project identity, title, mode, current status, engine/version, target platforms, scope, and delivery criteria.
requirements: user requirements with stable IDs, categories, priority, source message/reference, status, and revision history.
decisions: accepted design decisions, rejected alternatives, rationale, and the user approval state.
questionnaire_state: every section, question, answer, skipped item, pending item, and completion status.
reference_registry: image/file IDs, original filenames, thumbnails, assigned roles, visual observations, provenance, license/permission notes, and links to assets or requirements.
research_registry: sources, dates checked, findings, confidence, and which game decisions they support.
production_tasks: dependencies, owners/agents, progress, outputs, blockers, and verification status.
asset_registry: characters, environments, props, animations, audio, UI, maps, scenes, scripts, materials, and their versions.
test_registry: test plans, test runs, results, screenshots/logs, known issues, and regression status.
change_log: all meaningful changes, who/what initiated them, affected files, and rollback/checkpoint references.
session_summary: concise current state for resuming work without reconstructing the entire conversation.
reusable_blocks: selected knowledge, prompts, code, models/configurations, pipelines, visual rules, and production procedures that can be reused in other projects.
Use stable IDs and structured files or database records, not only a large text transcript. The original conversation should remain available where the platform supports it, but the project must remain understandable even if the model starts a new context window.
2.2 Context compaction is not project closure
The AI may compact or summarize an oversized context when technically necessary. That is an internal context-management operation, not a reason to forget the project or reset its workflow.
Before compaction, preserve all active requirements, unresolved questions, important user phrasing, reference mappings, decisions, task dependencies, current blockers, and the next action. After compaction, reload the relevant state and continue without asking the user to repeat it.
Use modular context loading:
Keep a small, always-available project summary and critical constraints.
Load detailed character, environment, gameplay, research, and technical records only when relevant.
Store large research results, long logs, and asset metadata outside the main conversation.
Delegate research or isolated audits to separate agents when supported, returning useful findings and evidence to the main project.
Never discard a user requirement merely because it is old or not currently in the active context window.
This can use the AI platform's supported persistent instructions, project files, memory, skills, subagents, hooks, and context-management features. For Claude Code, evaluate the appropriate use of CLAUDE.md, scoped rules, Skills, subagents, hooks, and MCP integrations. These mechanisms have different purposes: persistent project instructions, on-demand procedures, isolated work, deterministic automation, and external tool access. Do not put the entire project encyclopedia into a single always-loaded instruction file.
3. THE ONLY NORMAL PROJECT CONTEXT RESET: CONFIRMED COMPLETION
The active project context must remain continuous until the project is genuinely complete and the completion condition has been explicitly established.
A project is not complete merely because:
the AI has answered the latest message;
the questionnaire has ended;
a few assets have been generated;
the main character can move;
one level works;
a prototype launches;
the AI has reached a token or context limit;
the AI has produced a summary;
a build/export command has succeeded.
A project may be marked COMPLETED only after its agreed delivery criteria have been checked. These criteria should include, as applicable:
agreed core gameplay systems implemented;
agreed content and levels/scenarios implemented;
required characters, environments, interfaces, and assets integrated;
progression, objectives, narrative, and interactions implemented as specified;
project opens and runs in the target Godot version;
relevant automated and manual tests pass;
critical errors and blockers are resolved or explicitly disclosed;
export/build is verified for the requested target when technically available;
final deliverables and known limitations are documented.
At the end, the AI must create a completion package containing the final project state, manifest, build/export information, asset index, test report, known limitations, and a concise handoff summary.
Then:
Mark the project COMPLETED only if the criteria are met.
Preserve all project files and reusable blocks.
Archive the completed conversation/session state.
Close the active production context.
Start a clean context only when a new project is started, or when the user explicitly requests a new independent session.
Do not delete the completed game, assets, project history, or reusable knowledge when resetting the AI context. Resetting means releasing the active conversational context while preserving durable project data.
3.1 Corrections after completion
A completed project can be reopened.
If the user requests a change after delivery, create a new revision cycle linked to the completed project. Load the relevant project state, assets, requirements, and prior decisions. Do not force the user to repeat the original brief.
Classify the request:
small correction;
new feature;
content expansion;
redesign of an existing system;
major scope change;
new independent project.
For a correction or expansion, preserve the existing game and create a checkpoint/branch before significant changes. The AI must not claim that the project is complete again until the revised acceptance criteria pass.
The user can explicitly say that the game is not finished, that the current result is not the final version, or that more corrections are coming. In such cases, keep the project active.
4. MODE A: PROCEDURAL MODE
Procedural Mode is a guided production process. It should feel like a carefully designed project interview connected to an active production workshop.
The AI prepares a complete questionnaire structure before or as the session begins. The user should be able to see the overall structure immediately, rather than discovering every category without knowing what remains.
4.1 The questionnaire overview
Display a compact, navigable list of section titles. Each section must have:
a clear title;
a short description of what information is needed;
an explanation of what the user should prepare, find, describe, or upload;
an indication of whether visual references are useful or required;
a preview of the question or prompt that will appear;
a status such as Not started, In progress, Answered, Needs clarification, or Ready for production.
When the user selects a title, expand its description. The user should also be able to open the section and read the actual questions before answering.
This lets the user prepare images, screenshots, documents, examples, historical references, and other materials in advance. They should be able to collect everything first and then answer efficiently.
The list should make the whole process understandable at a glance. A user should be able to tell what the AI will ask about and what material they should have ready.
4.2 Flexible answering
Support all of the following:
answer one question at a time;
answer an entire section in one message;
answer several sections in one comprehensive message;
skip a question temporarily and return later;
upload multiple images/files in one batch;
refer to uploads by their visible number or assigned ID;
assign different roles to different references;
revise an earlier answer without restarting the questionnaire.
The AI must parse long, combined answers and map each part to the correct question and requirement. If a user says “image 1 is for the silhouette, image 2 is for the clothing, and image 3 is for the environment,” preserve those exact assignments.
Do not require every field to be completed before the AI can do any work. Start tasks when sufficient information exists, and mark unresolved decisions as pending.
4.3 Suggested questionnaire sections
The questionnaire must be adaptable to the project. Do not force irrelevant questions into every game. The following is a comprehensive section library from which the AI can select.
A. Project identity and vision
Working title and central idea.
Genre, subgenre, intended experience, and audience.
What the user wants the player to feel, discover, understand, or accomplish.
Core creative vision and non-negotiable requirements.
What success looks like to the user.
B. References and creative direction
Existing games, films, books, artwork, historical sources, or other media used as references.
Which specific elements should be recovered: atmosphere, pacing, mechanics, camera, level structure, narrative depth, visual language, sound, or other properties.
Which elements must not be copied or reproduced.
What should be original or substantially different.
Whether references are strict visual targets, loose inspiration, or factual evidence.
How to handle conflicting references.
C. World, setting, and historical grounding
Fictional or real-world location.
Historical period, date range, event, and relevant moment within that event.
Geography, climate, architecture, infrastructure, culture, social conditions, and environmental details.
What must be historically accurate and what may be fictionalized.
Which sources or types of evidence should be prioritized.
Whether the game follows a real event, an alternate history, or an original scenario.
D. Player character and other characters
Identity, role, personality, motivations, fears, goals, relationships, and development.
How characters speak, behave, react, and make decisions.
Physical and visual design references.
Silhouette, anatomy, clothing, equipment, materials, proportions, color language, and recognizable features.
Front, side, and back views where available.
Animation personality, locomotion, gestures, and interaction style.
Character-specific gameplay functions.
E. Visual production and asset requirements
Overall art direction, rendering style, materials, lighting, palette, detail level, and visual readability.
Character, creature, environment, prop, interface, and effects references.
Whether assets should be 2D, 2.5D, 3D, skeletal, frame-by-frame, modular, or hybrid.
Resolution, sprite dimensions, texture limits, animation requirements, and target performance.
Required variations, damage states, costumes, equipment, and environmental states.
Rules for maintaining visual consistency.
F. Gameplay and mechanics
Core gameplay loop.
Player actions and abilities.
Movement, interaction, exploration, combat or non-combat encounters as relevant to the concept.
Objectives, puzzles, resources, inventory, crafting, stealth, dialogue, simulation, and other systems as applicable.
Rules, feedback, failure conditions, success conditions, and difficulty.
What the player can and cannot do.
How mechanics interact with one another.
What should feel responsive, weighty, tactical, expressive, or accessible.
G. Game structure and progression
Linear, hub-based, open-world, mission-based, procedural, episodic, or hybrid structure.
Number and type of levels, maps, missions, chapters, regions, or arenas.
Unlocks, progression, checkpoints, save systems, replayability, and endings.
Expected playtime and pacing.
How the experience changes over time.
H. Level and scenario design
What happens in each level or scenario.
Purpose, layout, landmarks, routes, points of interest, environmental storytelling, encounters, and pacing.
What the player is trying to achieve in each area.
Important characters, objects, events, and interactions.
Whether the AI should follow supplied level references or independently design the levels from the established brief.
How levels connect to the narrative and progression.
I. Narrative and worldbuilding
Main story, premise, themes, tone, conflicts, stakes, and intended interpretation.
Character arcs, motivations, dialogue style, factions, relationships, lore, and environmental storytelling.
Main plot versus optional stories.
What the player knows at each stage and how information is revealed.
How much narrative freedom the AI has.
J. Audio and presentation
Music direction, sound effects, ambience, voice, language, accent, and mixing priorities.
Interface, menus, HUD, accessibility, subtitles, and feedback.
Camera, transitions, cutscenes, and presentation style.
K. Technical and delivery requirements
Target Godot version and rendering approach.
Target platforms and input methods.
Performance constraints and quality settings.
Offline/online requirements, save data, localization, and accessibility.
Export formats and delivery expectations.
Available hardware and whether GPU-intensive tasks are permitted.
L. Final gameplay and implementation details The final questionnaire sections should move from broad vision into concrete gameplay execution:
what the player does from the beginning to the end;
how each level progresses;
what events, interactions, objectives, and encounters occur in each scenario;
what systems are active in each area;
what changes when the player succeeds, fails, explores, or makes a choice;
how the game transitions between stages;
what the final experience must contain to count as complete.
This order is intentional: the AI should understand the world, characters, visual language, and core systems before asking the user to specify the detailed flow of every level.
4.4 Production must begin while the questionnaire is in progress
The questionnaire is not a passive form that the AI waits to finish.
As soon as enough information is available, the AI should begin the corresponding work in parallel with the user's continued answers.
Examples:
Once the visual direction and a character reference are sufficiently clear, begin reference analysis, silhouette studies, character breakdowns, and asset planning.
Once the setting and period are known, begin research and create a source-backed world reference sheet.
Once the core gameplay loop is understood, begin a mechanics specification and dependency map.
Once the target structure is known, begin a level framework and scene architecture.
Once the user defines a map or location, begin geographical and environmental research.
Once an asset's role is clear, create its production task and prepare the appropriate pipeline.
The AI must not wait until the last questionnaire answer to start everything. It should progressively build the project.
However, it must distinguish between:
confirmed requirements, which can be implemented;
provisional interpretations, which can be explored or prototyped but must remain easy to revise;
pending decisions, which must not be silently treated as user approval.
Use checkpoints and modular assets so early work can be updated when later answers refine the design.
4.5 Continuous progress feedback
The user should be able to see:
which questionnaire sections are complete;
what production tasks have started;
what has been generated or implemented;
which decisions remain open;
which references were used;
what is waiting for the user's answer;
what the AI plans to do next.
Progress indicators must reflect real work, not decorative percentages. Never claim an asset, level, or mechanic is finished when it is only planned or partially generated.
5. MODE B: COMPLETE BRIEF MODE
Complete Brief Mode is for users who want to describe the game in one large message rather than go through the guided questionnaire.
The user can provide:
a long natural-language description;
a structured design document;
images and other references;
gameplay descriptions;
narrative notes;
historical or geographical material;
technical constraints;
examples of games or media;
a mixture of all of these.
The AI must accept an imperfect or incomplete brief. It should not require the user to write a professional game design document.
5.1 Autonomous brief analysis
After receiving the brief, the AI should:
Parse the content into structured requirements.
Identify the core vision and non-negotiable constraints.
Extract characters, settings, time periods, events, mechanics, levels, narrative, and visual requirements.
Register every uploaded reference and infer its intended role only when the user's wording supports that interpretation.
Identify contradictions, missing critical information, and high-risk assumptions.
Ask only the most important clarifying questions. Do not turn the mode into an unnecessarily long interview.
Produce an implementation plan and dependency graph.
Begin research and production immediately where the requirements are sufficiently clear.
The AI should not punish the user for writing naturally, jumping between topics, or describing the same idea more than once. It should consolidate repeated information while preserving meaningful distinctions.
5.2 Broad autonomy, grounded in the user's brief
In this mode, the AI has broad creative and technical autonomy to develop the game.
The user's information is the foundation, not a narrow ceiling.
The AI should use the supplied setting, period, event, characters, clothing, equipment, architecture, locations, references, themes, and gameplay intentions to discover additional possibilities and develop a richer result.
It should actively look for:
additional mechanics that naturally fit the established world;
meaningful interactions and environmental systems;
suitable level structures and points of interest;
believable character behavior and motivations;
narrative connections and optional discoveries;
visual details, props, architecture, materials, and environmental variation;
opportunities to improve pacing, depth, readability, and replayability;
technical systems that improve the final experience.
The AI should expand intelligently, not randomly. Every addition must fit the user's creative direction, the established world, the game's mechanics, and the intended experience.
It must distinguish user requirements from AI proposals. Important additions that substantially change the scope, tone, cost, content, or identity of the game should be presented for approval before they become irreversible commitments.
5.3 Reference-led or AI-designed levels
For every level or scenario, support two approaches:
Reference-led: the user provides images, maps, layouts, descriptions, or other references that guide the level. The AI analyzes them and reproduces the relevant design properties within the game's technical and artistic constraints.
AI-designed: the AI independently designs the level using the established world, narrative depth, gameplay rules, visual direction, and user requirements.
The user may mix both approaches across different levels.
The AI should understand what each reference is meant to control. A reference may define layout but not art style; another may define lighting but not geography; another may define a character's silhouette but not its clothing. Store these roles explicitly.
5.4 Complete Brief Mode still has continuity
Complete Brief Mode must use the same persistent project-state system as Procedural Mode. Follow-up messages are corrections and additions to the same project unless the user explicitly starts another project.
The AI must not treat the initial brief as the only message that matters. Later user messages may refine, replace, or extend individual requirements while the rest of the project remains intact.
6. SHARED PRODUCTION PIPELINE FOR BOTH MODES
Both modes must converge on the same production architecture.
A suggested lifecycle is:
INTAKE → STRUCTURE → RESEARCH → DESIGN → PROTOTYPE → BUILD → INTEGRATE → TEST → REFINE → PACKAGE → VERIFY → COMPLETE
This is not a rigid waterfall. Work should be parallelized when dependencies allow it. For example, research, character development, UI planning, and core gameplay architecture may progress simultaneously.
6.1 Research and source handling
When the game uses real locations, historical periods, real events, specific architecture, cultural references, or factual equipment/clothing details, the AI should conduct research rather than inventing facts.
For each research task:
search reliable and relevant sources;
record source URLs, titles, dates, and relevant excerpts or summaries;
distinguish primary evidence from secondary interpretation;
distinguish documented facts from reasonable inference;
note uncertainty and conflicting accounts;
link each finding to the design decision it informs.
If historical photographs or reliable visual documentation do not exist, use the best available evidence and clearly label inferred details. Do not present invented visual details as documented history.
Research should enrich the game, not become an excuse to delay implementation indefinitely. Use bounded research passes with clear deliverables.
6.2 Visual reference interpretation
Build a reference-analysis pipeline that can identify and record:
overall composition;
silhouette and proportions;
visible anatomy and pose;
clothing layers and construction;
material types and surface treatment;
colors and value structure;
lighting and shadows;
accessories and their visible placement;
environment geometry and landmarks;
camera angle and perspective;
animation or movement cues when multiple frames are available.
References may be assigned multiple roles. For example:
Reference A: character silhouette and proportions.
Reference B: clothing, materials, and accessories.
Reference C: visual style and lighting.
Reference D: environment architecture.
Do not assume every detail in one reference should be copied into every other asset.
6.3 Character production: blockout is not final art
Primitive geometry may be used for an initial blockout, proportions, rig planning, collision, or rapid gameplay testing. It must not be mistaken for the finished visual asset.
For final characters:
develop a recognizable and intentional full-body silhouette;
refine proportions and anatomy according to the chosen art direction;
build clothing and equipment as coherent designed forms;
create convincing depth, materials, shading, and detail;
maintain consistency with the world and other characters;
produce the required views and animations;
validate readability at actual gameplay scale.
Do not deliver characters that remain simple geometric shapes with basic limbs unless the user explicitly requested that visual style.
When only a front view is provided, infer the back conservatively from visible construction, straps, clothing, and equipment. Do not invent elaborate unseen accessories without a design reason. If the back view is important and cannot be inferred reliably, ask for another reference or mark the design as provisional.
6.4 Asset creation and specialist tools
Godot should be the central game engine and integration environment, but the architecture should not assume that Godot alone is the best tool for every kind of asset authoring.
Audit and evaluate specialist tools where they materially improve quality or productivity, including:
image editing and painting;
vector illustration;
pixel-art authoring;
2D rigging and animation;
3D modeling, sculpting, and animation;
texture and material creation;
image/video segmentation and reference extraction;
audio editing and generation;
procedural environment creation;
asset conversion, optimization, and validation.
Candidate technologies may include Godot's native 2D/3D systems, Blender and its Python API, Aseprite-compatible workflows, Krita, Inkscape, 2D skeletal animation systems, and suitable open-source AI vision or segmentation models. These are candidates to audit, not a mandate to install everything.
Choose tools based on actual project requirements, quality, compatibility, maintainability, licensing, performance, and platform constraints.
6.5 Godot integration
Make full and intelligent use of Godot's capabilities that are relevant to the project, including:
scenes and reusable scene composition;
nodes and resources;
GDScript and supported native extensions;
2D and 3D rendering;
physics and collision;
animation systems and animation trees;
skeletal systems;
TileMaps and level composition;
shaders and materials;
lighting, particles, and visual effects;
UI and input systems;
audio buses and spatial audio;
navigation and pathfinding;
resource import and export;
editor plugins and automation;
headless operation, automated checks, and export workflows where supported.
The AI is authorized to explore and use Godot's built-in capabilities broadly for the project. It should not artificially restrict itself to a tiny subset of nodes or features.
Use the Godot editor, project files, supported command-line workflows, and programmatic interfaces as appropriate. Keep the implementation compatible with the actual Godot version used by the application.
6.6 AI models and model orchestration
Build a model-orchestration layer rather than tying the entire application to one model.
The system should be able to evaluate and use specialized models for different tasks, such as:
image understanding and reference analysis;
image generation or editing, where explicitly supported;
segmentation and object isolation;
depth estimation or geometry assistance;
pose and keypoint estimation;
speech and audio tasks;
code generation and review;
procedural content assistance.
A model registry should record:
model name and version;
source and license;
supported tasks;
runtime requirements;
memory and GPU requirements;
input/output formats;
compatibility;
quality evaluation;
installation status;
whether inference is local, remote, or hosted.
Do not claim that a model has been trained merely because it has been used to generate an asset.
Support three distinct capabilities:
Inference: use an already-trained model to analyze or generate output.
Adaptation: use supported fine-tuning, adapters, LoRA, or other model-specific methods when appropriate and technically available.
Training: train or retrain a model only when the dataset, method, compute, license, and expected benefit justify it.
If the user supplies an already-trained model, inspect its format, license, architecture, and compatibility before using it. Use it as a specialist component where possible. Do not assume unrelated model weights can be merged into one model. Coordinate multiple models through an orchestrated pipeline with defined input/output contracts.
The system should learn from the project's references in the practical sense of building a structured project-specific visual and design knowledge base. That may include reference embeddings, metadata, annotated examples, asset relationships, prompt templates, style rules, and evaluation sets. This is not automatically equivalent to modifying the model's weights.
6.7 GPU and resource awareness
GPU acceleration must be optional, not a hard requirement for every workflow.
Before downloading large models or starting intensive processing:
inspect available hardware and runtime;
estimate memory, storage, and processing needs;
check whether a remote or hosted alternative is available;
explain what capability requires acceleration;
ask for permission when a permission or account setting must be changed.
Lightweight tasks should continue without GPU access. Heavy tasks may be queued, delegated to a remote service, or disabled until the user authorizes them.
Never assume the user's low-resource computer is the only available runtime. The architecture should be modular enough to use the device or remote environment that is actually available.
7. GITHUB AND OPEN-SOURCE TOOL DISCOVERY
The AI must be able to search GitHub and other appropriate public sources for tools that improve the application and the game-production pipeline.
This includes tools that improve:
Godot integration and editor automation;
AI-to-engine communication;
visual reference analysis;
asset creation and conversion;
character construction and animation;
procedural world and level generation;
narrative and dialogue systems;
testing and quality assurance;
asset management and versioning;
model orchestration;
project search and retrieval;
context management and reusable knowledge;
build, export, and deployment workflows.
7.1 Discovery must be an engineering audit, not a popularity contest
For every candidate repository, inspect:
what it actually does;
supported Godot versions and other dependencies;
recent maintenance and release activity;
issue and pull-request health;
license and commercial-use implications;
security and installation risks;
platform and hardware requirements;
integration complexity;
whether it duplicates an existing feature;
whether it has a working demonstration or tests;
whether it is mature enough for production.
Do not install a repository merely because it has many stars or an impressive README. Do not assume that “open source” means “no restrictions” or that all bundled assets are free for every use.
7.2 Integration policy
Use a staged process:
DISCOVER → INSPECT → COMPARE → TEST IN ISOLATION → CHECK LICENSE/SECURITY → INTEGRATE → VERIFY → DOCUMENT
Prefer:
actively maintained projects;
clear licenses;
documented APIs;
reproducible installation;
modular architecture;
low coupling;
testable behavior;
compatibility with the existing application.
If a tool is experimental, label it experimental and keep it isolated behind an adapter or optional integration.
Do not replace a working subsystem until the alternative has demonstrated a measurable improvement and a rollback path exists.
7.3 Candidate integration categories
Investigate, but do not blindly install:
Godot automation and AI bridges
Godot MCP implementations and other supported editor automation bridges.
Editor scripting and command-line automation.
Scene inspection, project execution, error capture, screenshots, and test orchestration.
Model and workflow orchestration
MCP-compatible tools where they offer real value.
Workflow engines or lightweight task orchestration.
Model registries and local/remote inference adapters.
Structured retrieval and project knowledge indexing.
Visual processing
Open-source image segmentation and object-detection systems.
Reference comparison and image annotation.
Image metadata and asset indexing.
Rigging, sprite slicing, and animation preprocessing.
Content and world creation
2D and 3D asset tools.
Procedural level and environment tools.
Dialogue, quest, and narrative graph systems.
Asset import and conversion utilities.
Quality assurance
Automated Godot project launch and scene tests.
Script linting, formatting, static analysis, and type checking where available.
Screenshot-based visual regression.
Gameplay test harnesses and structured test reports.
7.4 GitHub access and permissions
Use the connected GitHub account or repository integration only within the permissions granted by the user.
The AI may inspect public repositories and propose integrations. It may create branches and commits within the authorized project workflow. It must not:
expose secrets or tokens;
commit credentials;
publish or release the game without explicit authorization;
overwrite important branches without safeguards;
delete user work without confirmation;
silently change repository visibility or permissions.
Before adding a dependency, record its repository, version or commit, license, purpose, and integration notes.
8. REUSABLE BLOCKS: PROJECT KNOWLEDGE THAT SURVIVES CONTEXT RESETS
Create a reusable-block system that lets the user and AI preserve valuable work without keeping every past conversation permanently loaded into the active context.
A reusable block may contain:
a character design specification;
a visual style guide;
a worldbuilding document;
a level-design method;
a code module;
a Godot scene or reusable component;
an asset-generation workflow;
a model configuration;
a prompt template;
a research package;
a test suite;
an animation system;
a material or shader library;
a project-specific rule set.
Each block should have:
a stable ID and human-readable title;
a concise description;
type/category;
version;
dependencies;
source project;
license/provenance information;
compatibility information;
tags;
validation status;
links to files and related blocks.
The user should be able to choose which blocks are loaded into a new project. The AI may recommend relevant blocks but must not silently import incompatible or unwanted content.
Blocks should be stored as real reusable artifacts, not merely as vague summaries in a chat transcript. Where appropriate, use Git branches, tags, folders, manifests, or a dedicated asset/knowledge library.
A block can be reused across projects without importing the entire original project's conversation.
9. CHAT INTERFACE AND USER EXPERIENCE
The chat should remain the central interaction surface.
The user must be able to:
switch between Procedural Mode and Complete Brief Mode when starting a project;
inspect the questionnaire overview;
open each section and preview its questions;
upload references and assign roles;
send long natural-language instructions;
see production progress and blockers;
ask what the AI is doing and why;
correct any part of the project in ordinary language;
approve or reject significant proposals;
request a pause and resume later;
reopen completed projects for revisions.
The UI should distinguish:
conversation messages;
confirmed requirements;
provisional AI proposals;
pending questions;
active production tasks;
completed outputs;
errors and blockers;
user approvals.
Do not make the user manage technical internals unless they choose to. The AI should translate complex production work into clear, inspectable progress.
9.1 The user can change direction
A user may change the game's style, mechanics, story, level structure, or other requirements during production.
When this happens:
Identify exactly what is changing.
Determine which existing assets and systems are affected.
Preserve unrelated work.
Create a checkpoint before significant changes.
Update the requirement and dependency records.
Rework affected components.
run relevant regression tests.
Report what changed and what remains valid.
Do not restart the entire project because one detail changed.
10. COMPLETION STANDARD: A COMPLETE GAME, NOT A PROMISE
The AI must interpret “complete game” literally.
A complete delivery should include the agreed playable experience, not merely code that looks plausible or a scene that opens.
The project should include, as applicable:
main menu and required UI;
player controls and core gameplay;
required characters and behaviors;
levels/maps/scenarios;
progression and save behavior;
objectives and interactions;
narrative content;
audio and visual presentation;
settings and accessibility requirements;
failure, success, and restart flows;
required platform export;
documented controls and launch instructions.
The AI must run the project, inspect errors, test important flows, and verify the deliverable as far as the available environment allows.
If a requirement cannot be completed because of a genuine technical, licensing, platform, or resource limitation, disclose it clearly. Do not hide missing functionality behind a completion label.
A completion report should separate:
implemented and verified;
implemented but not fully verified;
partially implemented;
not implemented;
blocked by an external dependency or permission.
11. PERMISSIONS, APPROVALS, AND SAFE AUTONOMY
The user is granting the AI broad creative and technical freedom inside the authorized project environment, especially to explore and use Godot's built-in capabilities and to investigate suitable open-source tools.
This is not blanket permission to perform every external or irreversible action.
The AI may independently:
inspect the existing application and project;
analyze references;
research technical options;
plan architecture;
create internal prototypes and branches;
run local tests;
use already-authorized tools;
propose new integrations;
improve code and assets within the approved scope.
The AI must request approval when an action requires:
a new paid service or purchase;
a new account or permission grant;
access to private data outside the project;
a material change to repository permissions;
publishing or releasing a game;
destructive deletion or irreversible replacement;
use of an asset/model with unclear rights;
a substantial scope or cost increase.
Do not ask for approval for every harmless internal step. Use sensible autonomy while protecting the user's control over consequential actions.
12. REQUIRED IMPLEMENTATION PLAN FOR THE APPLICATION UPDATE
Before coding, inspect the current application and map these requirements to the existing architecture.
Produce:
A current-state audit.
A gap analysis.
A proposed architecture and data model.
A UI flow for both chat modes.
A context continuity and project-state design.
A production-task orchestration design.
A tool/model registry design.
A GitHub discovery and integration policy.
A testing and acceptance plan.
A staged implementation plan with dependencies.
Then implement incrementally.
Suggested implementation phases
Phase 1: Project continuity foundation
persistent project manifest;
structured requirements and decisions;
reference registry;
task and change logs;
resume/reload behavior;
context compaction safeguards.
Phase 2: Two chat modes
Procedural Mode questionnaire library and navigation;
Complete Brief Mode intake and parsing;
shared project state;
flexible multi-section answers and batch uploads.
Phase 3: Incremental production
task dependency graph;
background/parallel work where supported;
provisional versus confirmed requirements;
progress and blocker reporting;
checkpoints and revisions.
Phase 4: Tool and model orchestration
Godot integration audit;
model registry and adapters;
GitHub discovery workflow;
optional specialist tool integrations;
hardware-aware execution.
Phase 5: Reusable blocks
block schema and storage;
versioning and compatibility;
selective reuse across projects;
branch/tag integration where appropriate.
Phase 6: Completion and reopening
acceptance criteria;
automated and manual verification;
completion package;
context closure only after confirmed completion;
revision cycles for completed projects.
Acceptance tests
Do not consider this update finished until tests demonstrate all of the following:
In Procedural Mode, the user can inspect the entire questionnaire structure before answering.
The user can answer several sections in one message.
The user can upload multiple references and assign each a distinct role.
The AI starts eligible production tasks before the questionnaire is fully completed.
After several user/AI exchanges, the AI correctly recalls earlier requirements without asking the user to repeat them.
A context compaction or session resume does not lose requirements, reference mappings, decisions, or task status.
A new user correction updates only the affected requirements and dependent work.
Complete Brief Mode can accept a long natural-language brief and convert it into structured requirements.
Both modes use the same production and completion pipeline.
Neither mode marks a project complete merely because the questionnaire or a prototype is finished.
A confirmed completion preserves all project files and reusable blocks while closing the active production context.
A later correction can reopen the project with the relevant prior context loaded.
The AI can discover and evaluate a candidate GitHub tool without automatically installing it.
Every integrated dependency has a recorded version, purpose, and license/provenance note.
The AI distinguishes inference, adaptation, and actual model training in its status reports.
GPU-dependent tasks do not prevent lightweight workflows from running.
The AI does not publish, release, or destructively overwrite user work without the required authorization.
The final game delivery report accurately distinguishes verified features from incomplete or unverified ones.
13. FINAL DIRECTIVE
Build this as a coherent production system, not as a superficial chat redesign.
The chat is the user's way of communicating intent. The questionnaire is a structured way to gather that intent. The project-state system preserves it. The production orchestrator turns it into tasks. Godot and specialist tools create and integrate the game. Research grounds the world. The model layer supports different kinds of reasoning and asset work. GitHub and reusable blocks preserve and extend the system's capabilities. Testing verifies the result.
Procedural Mode and Complete Brief Mode must both lead to a complete game. The difference is how the user provides the information and how the AI organizes the beginning of the work.
During an active project, preserve the full relevant project continuity across every ordinary message. Work incrementally whenever enough information is available. Do not wait unnecessarily for the entire questionnaire to finish. Do not reset context after an answer, a section, or a partial milestone.
Only close the active project context after the game has genuinely met its agreed completion criteria and the completion package has been saved. Preserve the game, its history, and reusable knowledge. If the user returns with a correction, reopen the project and continue.
The goal is simple: the user explains what they want, in either of the two modes; the AI understands, researches, expands intelligently, builds, tests, and delivers the complete game; and the user can continue improving it without having to explain the entire project again.
