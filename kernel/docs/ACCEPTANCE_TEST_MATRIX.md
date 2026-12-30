# Matriz de pruebas de aceptación (07 §2 D)

«Criterio»: qué tiene que cumplirse. Estado «pasa» solo con una prueba automática en verde; el detalle punto por punto está en `MATRIZ.md`.

| ID | Origen | Criterio de aprobación | Prueba | Estado |
|---|---|---|---|---|
| V-01 | 07 §20.2 | ninguna palabra se omite en silencio: se resuelve, se conserva o se pregunta, con procedencia | `tests/test_lengua.py` | pasa |
| V-02 | 07 §20.2 | sustantivos, verbos, ropa, movimiento, materiales, arquitectura, animación, regionalismos, «mate», expresiones de varias palabras, errores y sinónimos en es y en | — | pendiente (falta la tanda por categorías y las expresiones de varias palabras) |
| A-20.1 | 07 §20.1 Reference interpretation | Test cases: - Image contains a person holding a jar; user wants only the jar. - Image contains a person in a railway station; user wants only architecture and train. - One object reference is intended for many map instances. - One image provides palette only. - One image provides pose only. - One image provides material only. - Several images provide different aspects of one character. - A user mentions “image 6” followed by an extraction instruction without a colon. - A user gives a sentence boundary and then describes mechanics unrelated to image 6. Pass condition: correct image association, extraction targets, exclusions, and intended use are represented in structured data. | — | pendiente |
| A-20.3 | 07 §20.3 Creation-mode | Guided mode: - User can complete sections independently. - Each section accepts references and instructions. - Changes do not erase other sections. - User can review interpretation before generation. One-shot mode: - One prompt plus numbered images is sufficient to begin. - Per-image instructions are correctly associated. - The system creates a full project plan and executes the project pipeline. - It does not return only one image when a playable game was requested. | — | pendiente |
| A-20.4 | 07 §20.4 Style and character | - User provides a primary game-wide style reference. - Trained model has a different default style. - Output follows the user style rather than reverting to model default. - Character silhouette remains recognizable at thumbnail scale. - Primitive blockout is replaced before final delivery. - New generation without direct reference access is evaluated against stored design specification. - Failed stages can be traced and corrected. | — | pendiente |
| A-20.5 | 07 §20.5 Procedural generation | - Same seed reproduces the same run configuration. - Generated enemy appearance remains stable within a run. - New run creates new variation when configured. - Variants obey design constraints. - No invalid equipment/mesh combinations. - Save/load preserves the current run’s generated state. | — | pendiente |
| A-20.6 | 07 §20.6 Game functionality | - Project opens in the intended Godot version. - Main scene runs. - Required input works. - Core gameplay loop works. - UI and menus work. - Scene transitions work. - Save/load works when requested. - Audio events trigger correctly. - No missing assets or scripts. - No critical errors in logs. | — | pendiente |
| A-20.7 | 07 §20.7 Platform | For every selected platform: - Export configuration validates. - Export completes. - Build launches in the target environment or a suitable automated test environment. - Input and aspect ratio are checked. - Rendering backend is checked. - Performance is profiled. - Known platform limitations are documented. | — | pendiente |
| A-20.8 | 07 §20.8 Quality gate | A project cannot be marked “complete” if: - A required mechanic is missing. - A required reference was ignored. - A required asset is still a placeholder. - The art direction is materially wrong. - A core scene fails to run. - The requested export target is not validated. - A major error is hidden or mislabeled. Use statuses: - Complete. - Complete with disclosed limitations. - Needs user decision. - Failed. - Not yet tested. | — | pendiente |
| T-01 | 08 §15 | Train a character and generate it in a new pose. → The character remains recognizable and preserves its defining visual characteristics. | — | pendiente |
| T-02 | 08 §15 | Train an artistic style and apply it to a different subject. → The new subject adopts the learned artistic language without inheriting unrelated subject characteristics. | — | pendiente |
| T-03 | 08 §15 | Train an environment and generate a different camera view. → The environment preserves its structural identity without simply reproducing the original image. | — | pendiente |
| T-04 | 08 §15 | Train a character and extract reusable animation knowledge. → The animation knowledge can be used without loading the original character model. | — | pendiente |
| T-05 | 08 §15 | Train a second character after the first one. → The original character remains available and does not suffer unintended degradation. | — | pendiente |
| T-06 | 08 §15 | Combine a character, artistic style and environment. → All three capabilities remain independently identifiable and can be adjusted without unwanted contamination. | — | pendiente |
| T-07 | 08 §15 | Create a new game requiring water, rain and wet materials. → The global knowledge system retrieves relevant previously learned techniques without loading unrelated models. | — | pendiente |
| T-08 | 08 §15 | Disable all specialized models. → The game generator can still use general knowledge, existing tools and its base generative capabilities. | — | pendiente |
| T-09 | 08 §15 | Introduce an unknown technical term. → The system investigates its meaning, verifies the context, and records the knowledge when appropriate. | — | pendiente |
| T-10 | 08 §15 | Update an existing training model. → Previous versions remain recoverable and regression tests detect any loss of previously acquired capabilities. | — | pendiente |
| T-11 | 08 §15 | Use a stylized animation method in one project and conventional 3D animation in another. → The system applies the requested animation principles without imposing one method on every project. | — | pendiente |
| T-12 | 08 §15 | Restart the application. → All approved models, knowledge entries, manifests, versions and project associations remain available. | — | pendiente |
| M-01 | 04 §12 | In Procedural Mode, the user can inspect the entire questionnaire structure before answering. | — | pendiente |
| M-02 | 04 §12 | The user can answer several sections in one message. | — | pendiente |
| M-03 | 04 §12 | The user can upload multiple references and assign each a distinct role. | — | pendiente |
| M-04 | 04 §12 | The AI starts eligible production tasks before the questionnaire is fully completed. | — | pendiente |
| M-05 | 04 §12 | After several user/AI exchanges, the AI correctly recalls earlier requirements without asking the user to repeat them. | — | pendiente |
| M-06 | 04 §12 | A context compaction or session resume does not lose requirements, reference mappings, decisions, or task status. | — | pendiente |
| M-07 | 04 §12 | A new user correction updates only the affected requirements and dependent work. | — | pendiente |
| M-08 | 04 §12 | Complete Brief Mode can accept a long natural-language brief and convert it into structured requirements. | — | pendiente |
| M-09 | 04 §12 | Both modes use the same production and completion pipeline. | — | pendiente |
| M-10 | 04 §12 | Neither mode marks a project complete merely because the questionnaire or a prototype is finished. | — | pendiente |
| M-11 | 04 §12 | A confirmed completion preserves all project files and reusable blocks while closing the active production context. | — | pendiente |
| M-12 | 04 §12 | A later correction can reopen the project with the relevant prior context loaded. | — | pendiente |
| M-13 | 04 §12 | The AI can discover and evaluate a candidate GitHub tool without automatically installing it. | — | pendiente |
| M-14 | 04 §12 | Every integrated dependency has a recorded version, purpose, and license/provenance note. | — | pendiente |
| M-15 | 04 §12 | The AI distinguishes inference, adaptation, and actual model training in its status reports. | — | pendiente |
| M-16 | 04 §12 | GPU-dependent tasks do not prevent lightweight workflows from running. | — | pendiente |
| M-17 | 04 §12 | The AI does not publish, release, or destructively overwrite user work without the required authorization. | — | pendiente |
| M-18 | 04 §12 | The final game delivery report accurately distinguishes verified features from incomplete or unverified ones. | — | pendiente |
| P-01 | 02 §4 y §14 | prueba de las tres imágenes y sus criterios (puntos en `MATRIZ.md`, 02) | — | pendiente |
| D-01 | 09 §16 | lista de control de aceptación visual (puntos en `MATRIZ.md`, 09) | — | pendiente |
