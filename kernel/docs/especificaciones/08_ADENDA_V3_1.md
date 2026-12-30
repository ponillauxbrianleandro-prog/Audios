document:

### ADDENDUM V3.1

### UNIFIED CREATIVE INTELLIGENCE, MULTI-DOMAIN MODEL TRAINING & REUSABLE KNOWLEDGE ARCHITECTURE

DOCUMENT TYPE: Mandatory architectural extension to the Advanced Modular Creative Production Infrastructure.

IMPLEMENTATION TARGET: Existing Godot-based videogame generation application, its AI orchestration layer, its model-training subsystem, and its persistent creative knowledge infrastructure.

PRIMARY OBJECTIVE: Transform model training from an isolated generation feature into a continuously expandable, reusable, composable learning system.

```text
============================================================
1. CORE ARCHITECTURAL PRINCIPLE
============================================================

The model-training subsystem must no longer operate as a
closed environment in which a trained model can only be
used for the exact purpose for which it was originally
trained.

Training must produce two distinct outputs:

A. SPECIALIZED GENERATIVE CAPABILITIES
B. REUSABLE CREATIVE KNOWLEDGE

Specialized capabilities are responsible for reproducing
learned subjects, artistic styles, environments, materials,
and visual characteristics.

Reusable creative knowledge contains the procedures,
observations, techniques, relationships, corrections,
physical behaviors, animation principles, and production
methods discovered during training.

These two outputs must be independently accessible.

The global AI orchestration system must be capable of
retrieving useful knowledge without requiring the user to
load the original trained model.

A trained model must therefore be treated as an expandable
knowledge contributor, not as an isolated application
dependency.

The system must never assume that every capability learned
during training is relevant to every future project.

It must selectively retrieve and apply only the knowledge
required by the current project specifications.
```

### 2\. THREE PRIMARY TRAINING DOMAINS

The interface must provide three independent training categories.

![Zafina Concept Art - Tekken 8 Art Gallery](https://images.openai.com/static-rsc-4/ITSOyS1Y6exzeKKys0xeNbiyaXfCaBBMw6AKJX33drr9qEKTbDS_fB-EW25V6MoQPuMMsyxmHjwxsrfw5mE6nd-R-1sLSVH1TffVYq6ETc2j4gRwneSnKJMulaoPfsAvOFL64aBcS4u2dhkJQM-2r8YkrhLCP7r4HQ31OhWjnx2y31DfqccnFgRqxo2qBFSe?purpose=fullsize)

A. CHARACTER TRAINING

Learns character identity, proportions, anatomy, silhouette, clothing, equipment, facial characteristics, materials and recognizable details.

The system must isolate the selected character from unrelated elements.

![Spyro : A Realm Beyond - tout ce que l’on sait à ce jour (date de sortie, prix, histoire, contexte, gameplay…)](https://images.openai.com/static-rsc-4/8_wSlE99i6hDrRdaEdOl7oyooWSfPuGyrnJD-tJ4Tyqhv28rZ-qB19LxFxbcAUcFkUNqM6LVWhP9hVQO0ih_c0GeW7DpXqRaLIhdWFsUTix9KcSmdDysdfW9nlnquPInTfx828RK18pUvtgzSjaNfS62PVOsKQCg78FuUqQ1Kym0C_3o6jGtLkXZlpHnJdT2?purpose=fullsize)

B. ENVIRONMENT TRAINING

Learns biomes, landscapes, architecture, structures, vegetation, terrain, lighting, atmospheric conditions, environmental materials and spatial composition.

![Crafting the Perfect Game Art Brief](https://images.openai.com/static-rsc-4/LOV4fhHbfIxyvu7h0LLW3hfVr4jet_WIjLnM7-GlvUq1HVbW2XeRdAW19QS-Nk1BNwQN5ugbrRy-vUpl2HyUqju0cN1u_uG-odlfI-NdxfUd4nxpyjKGXpsYCq_GU_fDodeoeVuaT3DlbqsOb3BVIwPSS-NtGBVREjgD1O8k039fFRGB2OR9_OgmQQ9Jbtax?purpose=fullsize)

C. ARTISTIC STYLE TRAINING

Learns artistic techniques, visual language, brushwork, color relationships, rendering approaches, proportions, surface treatment, outlines, shading and stylistic consistency.

### Multiple subjects and multiple references

Every category must accept multiple images.

For character training, the user must be able to provide several different characters. Each character must be independently identified and learned.

The system must not merge unrelated characters into one artificial subject.

For environment training, different references can represent different locations, structures, biomes or architectural elements.

For artistic style training, multiple images must contribute to a coherent representation of the intended style.

The AI must distinguish between:

* Shared characteristics.

* Individual characteristics.

* Optional characteristics.

* Characteristics belonging to different subjects.

* Characteristics that must never be transferred between subjects.

The user must be able to select which elements are shared and which remain independent.

### Training composition

A single training model must be capable of accumulating all three domains.

For example:

* Character A and Character B.

* An artistic style learned from several references.

* An environment containing several biomes and architectural structures.

The system must be able to combine these capabilities without confusing their identities.

The user must also be allowed to train only one category.

Training a character must not prevent future environment training. Training an artistic style must not erase character knowledge.

Every subsequent training session must be able to extend the existing model or create an independent module.

The user must have explicit control over whether new information:

* Extends an existing model.

* Creates a separate specialized model.

* Updates an existing knowledge entry.

* Creates a new reusable knowledge entry.

* Combines compatible existing modules.

Never overwrite previous training without an explicit operation and a recoverable version history.

### ============================================================ 3\. CHARACTER TRAINING: IDENTITY PRESERVATION

Character training must learn the actual identity of the selected character, not merely reproduce the composition of the reference image.

The system must distinguish:

* Character identity.

* Anatomical structure.

* Body proportions.

* Silhouette.

* Face.

* Clothing.

* Equipment.

* Accessories.

* Materials.

* Surface details.

* Color distribution.

* Character-specific visual signatures.

The character must remain recognizable when its pose, camera angle, lighting, environment, or animation changes.

The training system must establish a persistent identity representation.

This representation must not be confused with a fixed image or a memorized composition.

The character must be reconstructable from different viewpoints and in different situations.

REFERENCE IS NOT THE RESULT.

The final result must be independently generated using learned information.

### ============================================================ 4\. THE FOUR REQUIRED TRAINING OUTPUTS

Every completed character-training operation must produce four separate evaluation results.

OUTPUT 1: INDEPENDENT CHARACTER RECONSTRUCTION

Generate the learned character from scratch.

The generated result must preserve the defining characteristics of the references while avoiding direct copying of an existing image.

Evaluate:

* Silhouette.

* Proportions.

* Facial identity.

* Clothing.

* Equipment.

* Materials.

* Surface details.

* Color distribution.

* Overall recognition.

OUTPUT 2: IDENTITY GENERALIZATION

Generate the same character in a substantially different pose, camera angle, perspective, environment, and lighting condition.

The purpose is to determine whether the model learned the character or merely memorized the reference image.

No shortcuts based on copying the original composition.

The system must reconstruct the subject using its learned identity representation.

OUTPUT 3: TEMPORAL ANIMATION EVALUATION

Generate a short animation, normally between several seconds and a maximum configurable duration of ten seconds.

The animation must demonstrate:

* Character movement.

* Pose transitions.

* Body consistency.

* Facial consistency.

* Clothing movement.

* Equipment movement.

* Material response.

* Lighting interaction.

* Environmental interaction.

* Temporal stability.

The user must be able to select the desired animation method.

For conventional 3D animation, preserve the character's anatomical identity and proportions.

For stylized 2D and 2D/3D animation, allow deliberate deformation, exaggeration, squash and stretch, expressive movement, and other artistic techniques when requested.

These techniques must be learned as explicit animation methods rather than being imposed on every project.

OUTPUT 4: REUSABLE KNOWLEDGE EXTRACTION

Extract useful information discovered during training.

Examples:

* Character anatomy construction.

* Silhouette reconstruction techniques.

* Clothing simulation principles.

* Material response.

* Surface detailing.

* Lighting behavior.

* Animation procedures.

* Facial expression construction.

* Pose relationships.

* Camera-dependent visual reconstruction.

* Common generation errors and their corrections.

Each knowledge entry must be independently reusable.

A character's identity must remain separate from general knowledge about anatomy, animation, materials, and lighting.

The system must not require the character model itself to access these general capabilities.

### ============================================================ 5\. ENVIRONMENT TRAINING OUTPUTS

Environment training must follow the same principle.

The AI must demonstrate that it has learned the environment rather than memorized one image.

Required evaluations:

* Independent environment reconstruction.

* Reconstruction from a different camera position.

* Environmental variation under different lighting and atmospheric conditions.

* Reusable environment knowledge extraction.

It must preserve recognizable architectural structures, terrain characteristics, vegetation distribution, material properties, and other defining elements.

It must also understand which characteristics are specific to a particular location and which can be reused elsewhere.

For example, learning the appearance of a railway station must not force every future railway station to have the same layout.

### ============================================================ 6\. ARTISTIC STYLE TRAINING OUTPUTS

Style training must learn the production method, not just a palette of colors.

It must identify:

* Brushwork.

* Line treatment.

* Shape language.

* Color relationships.

* Lighting conventions.

* Shading.

* Texture density.

* Surface detail.

* Depth representation.

* Proportions.

* Rendering characteristics.

* Stylization intensity.

Required evaluations:

* Reconstruct a reference subject in the learned style.

* Apply the style to a completely different subject.

* Apply the style to an environment.

* Generate a new composition without relying on the original reference composition.

* Extract reusable artistic procedures.

The system must demonstrate that it understands the style as a transferable visual language.

### ============================================================ 7\. COMBINED MODEL TRAINING

The system must support combining:

CHARACTER + ARTISTIC STYLE + ENVIRONMENT

All three domains must remain identifiable and independently controllable inside the combined model.

Example:

A character learned from one collection of images can be generated in an artistic style learned from another collection and placed inside an environment learned from a third collection.

The resulting combination must not cause:

* Character identity loss.

* Environment contamination.

* Unwanted style transfer.

* Incorrect proportions.

* Unrequested changes to materials.

* Unrequested changes to animation.

The user must control the strength and priority of each component.

A combined model must also allow further training.

For example, the user can add a second character later, without destroying the original character or the artistic style.

The system must support incremental training, modular composition, versioning, and rollback.

````

## 8. EL SISTEMA DE APRENDIZAJE GLOBAL

Esta es probablemente la parte más importante de toda la ampliación.

El modelo especializado no debe ser la única fuente de conocimiento. Todo lo aprendido que tenga utilidad general debe poder pasar a una biblioteca compartida.

Ejemplo práctico:

Durante el entrenamiento de un personaje, la IA descubre cómo representar correctamente:

- La interacción de la luz con la piel.
- La humedad superficial.
- La sudoración.
- La transparencia de determinados materiales.
- El movimiento de la ropa.
- La deformación de materiales flexibles.
- La interacción entre agua y superficies.
- El comportamiento de partículas ambientales.

Esas capacidades no pertenecen exclusivamente al personaje.

Se deben convertir en conocimientos independientes, documentados y reutilizables.

<box border radius="lg" padding={3} gap={2}>
  **Arquitectura de transferencia de conocimientos**
  <box background="surface-secondary" radius="md" padding={3} align="center">
    **Entrenamiento especializado**

    <text color="secondary" size="xs">Personajes · Estilos · Entornos</text>
  </box>
  <box align="center">
    <icon name="arrow-down" color="secondary" size="xl"/>
  </box>
  <box background="surface" border radius="md" padding={3} align="center">
    **Extracción y clasificación**

    <text color="secondary" size="xs">Técnicas · Propiedades · Procedimientos · Correcciones</text>
  </box>
  <box align="center">
    <icon name="arrow-down" color="secondary" size="xl"/>
  </box>
  <box background="surface" border={{size:1,color:"#16A34A"}} radius="md" padding={3} align="center">
    **GLOBAL CREATIVE KNOWLEDGE LIBRARY**

    <text color="secondary" size="xs">Conocimientos independientes, versionados y reutilizables</text>
  </box>
  <box align="center">
    <icon name="arrow-down" color="secondary" size="xl"/>
  </box>
  <box background="surface-secondary" radius="md" padding={3} align="center">
    **AI PROJECT ORCHESTRATOR**

    <text color="secondary" size="xs">Selecciona únicamente los conocimientos relevantes para el proyecto actual.</text>
  </box>
</box>

### 8.1. La biblioteca debe tener categorías independientes

```text
GLOBAL_CREATIVE_KNOWLEDGE/
│
├── CHARACTER_CONSTRUCTION/
│   ├── anatomy/
│   ├── proportions/
│   ├── silhouettes/
│   ├── facial_structures/
│   └── clothing/
│
├── ANIMATION/
│   ├── locomotion/
│   ├── facial_animation/
│   ├── secondary_motion/
│   ├── deformation/
│   ├── cloth_motion/
│   └── procedural_animation/
│
├── MATERIALS/
│   ├── skin/
│   ├── fabric/
│   ├── metal/
│   ├── wood/
│   ├── glass/
│   ├── water/
│   └── organic_surfaces/
│
├── ENVIRONMENT/
│   ├── architecture/
│   ├── biomes/
│   ├── vegetation/
│   ├── terrain/
│   └── atmosphere/
│
├── PHYSICS_AND_BEHAVIOR/
│   ├── fluid_behavior/
│   ├── particles/
│   ├── lighting_response/
│   ├── deformation/
│   └── environmental_interaction/
│
├── ARTISTIC_TECHNIQUES/
│   ├── realistic/
│   ├── stylized/
│   ├── cartoon/
│   ├── painterly/
│   ├── pixel_art/
│   └── hybrid_2d_3d/
│
└── PRODUCTION_KNOWLEDGE/
    ├── reconstruction_procedures/
    ├── quality_assurance/
    ├── error_patterns/
    ├── correction_methods/
    └── reusable_workflows/
````

La estructura es lógica y ampliable. No debe convertirse en una lista rígida que impida añadir nuevas categorías.

### 8.2. Recuperación inteligente

Cuando el usuario solicite un videojuego, el sistema debe analizar sus necesidades y recuperar solamente lo necesario.

Ejemplo:

El usuario pide un personaje en un entorno lluvioso, con ropa pesada, animaciones realistas y superficies mojadas.

La IA puede recuperar:

* Anatomía y construcción de personajes.

* Animación de locomoción.

* Movimiento de ropa.

* Conocimientos de agua.

* Interacción de iluminación con materiales.

* Técnicas atmosféricas.

* Estilo artístico seleccionado.

No necesita recuperar conocimientos sobre arquitectura, vegetación o animación cartoon si no son relevantes.

La biblioteca debe ampliar las posibilidades del motor, no imponerlas.

### 8.3. Cada conocimiento debe conservar su procedencia

Cada elemento aprendido debe guardar:

* Identificador único.

* Categoría.

* Descripción.

* Procedimiento aprendido.

* Modelo de origen.

* Referencias de origen.

* Versión.

* Fecha de incorporación.

* Licencia y permisos aplicables.

* Nivel de confianza.

* Método de evaluación.

* Limitaciones conocidas.

* Dependencias técnicas.

* Ejemplos de uso.

* Resultados de pruebas.

La IA no debe convertir automáticamente una observación incierta en una regla universal.

Debe distinguir entre conocimiento comprobado, hipótesis y conocimiento experimental.

### 9\. APRENDIZAJE PROGRESIVO Y CORRECCIÓN RETROACTIVA

El entrenamiento no puede ser una operación de una sola ejecución.

Tiene que funcionar como un proceso iterativo de construcción, evaluación, detección y corrección.

```text
ANALYZE
   ↓
EXTRACT
   ↓
CLASSIFY
   ↓
LEARN
   ↓
RECONSTRUCT
   ↓
EVALUATE
   ↓
COMPARE
   ↓
DETECT ERRORS
   ↓
IDENTIFY ERROR ORIGIN
   ↓
CORRECT
   ↓
REGENERATE
   ↓
VERIFY
   ↓
SAVE KNOWLEDGE
```

Cuando se detecte un error, la IA debe investigar dónde comenzó.

No debe limitarse a modificar el resultado final.

Por ejemplo, si el personaje pierde su identidad al cambiar de perspectiva, debe investigar si el problema se originó en:

* La interpretación de la referencia.

* La segmentación.

* La extracción de proporciones.

* La representación de la geometría.

* El entrenamiento.

* La generación.

* La transformación de cámara.

Debe regresar al punto correspondiente, corregir la causa y repetir las evaluaciones afectadas.

También debe conservar un historial de experimentos para evitar repetir errores ya resueltos.

### Aprendizaje sin degradación

Cada nueva sesión debe proteger los conocimientos anteriores.

Se deben implementar:

* Versionado de modelos.

* Versionado de adaptadores.

* Copias recuperables.

* Evaluaciones de regresión.

* Pruebas de retención.

* Comparación entre versiones.

* Detección de interferencias entre conocimientos.

* Rollback.

Si incorporar un nuevo personaje deteriora otro personaje aprendido anteriormente, el entrenamiento debe detectar esa regresión.

No se acepta que mejorar una capacidad destruya otra.

### 10\. REFERENCIAS, INVESTIGACIÓN Y APRENDIZAJE MULTIMODAL

El sistema debe poder investigar cómo se construyen las cosas que necesita aprender.

No debe depender exclusivamente de las imágenes que entrega el usuario.

Debe disponer de un sistema de investigación que permita consultar:

* Documentación técnica.

* Tutoriales.

* Artículos especializados.

* Imágenes de referencia.

* Videos accesibles.

* Demostraciones de animación.

* Estudios de movimiento.

* Material educativo.

* Ejemplos de producción.

* Documentación de motores y herramientas.

La IA debe poder estudiar videos sin necesidad de descargarlos permanentemente cuando exista acceso autorizado a su reproducción o procesamiento.

Debe poder analizar fotogramas, secuencias, movimientos, expresiones, transiciones y relaciones temporales.

Para música y sonido, debe investigar:

* Estructura sonora.

* Ritmo.

* Capas.

* Instrumentación.

* Timbres.

* Reverberación.

* Espacialidad.

* Ambientes.

* Diseño de efectos.

* Sincronización audiovisual.

No debe limitarse a identificar una palabra como «lluvia». Debe comprender qué características hacen que una representación de lluvia resulte visual y sonoramente convincente.

Todo aprendizaje debe respetar las licencias, los permisos de acceso y las condiciones de uso de las fuentes. No debe descargar, copiar o incorporar material protegido automáticamente.

### Diccionario bilingüe ampliable

Este módulo debe integrarse con el diccionario que ya pedimos en la V3.

Debe aprender continuamente terminología de:

* Anatomía.

* Arquitectura.

* Arte.

* Iluminación.

* Animación.

* Materiales.

* Física.

* Diseño sonoro.

* Modelado.

* Técnicas de ilustración.

* Desarrollo de videojuegos.

Debe funcionar tanto en español como en inglés.

Cada término debe guardar sus equivalencias, significados según contexto, ejemplos visuales y relaciones con otros conceptos.

Un término desconocido no debe ser descartado. Debe investigarse, contextualizarse y verificarse antes de incorporarlo.

### 11\. INTEGRACIÓN CON EL SISTEMA DE GENERACIÓN DE VIDEOJUEGOS

La biblioteca global debe estar disponible en los dos modos de creación del juego:

Modo formulario/chat: el usuario puede seleccionar conocimientos específicos para cada apartado.

Modo creación completa: la IA analiza el prompt y recupera automáticamente los conocimientos relevantes.

En ambos casos el usuario puede:

* Elegir un modelo especializado.

* Utilizar varios modelos compatibles.

* Recuperar solamente una capacidad concreta.

* Utilizar conocimientos sin cargar el modelo original.

* Desactivar conocimientos que no desea aplicar.

* Priorizar determinadas técnicas.

* Modificar la intensidad de una característica.

* Combinar estilos, personajes y ambientes.

El modelo especializado debe ser opcional.

Si el usuario quiere utilizar solamente los conocimientos de animación que se aprendieron durante un entrenamiento anterior, no debe necesitar cargar todo el modelo de personajes.

La IA debe separar las capacidades de generación de los conocimientos reutilizables.

### 12\. ARQUITECTURA TÉCNICA RECOMENDADA

Claude debe investigar e implementar las tecnologías que mejor encajen con la arquitectura existente. No debe instalar todas indiscriminadamente.

Estas son las referencias técnicas que debe estudiar:

| Tecnología             | Aplicación                                                                  |
| ---------------------- | --------------------------------------------------------------------------- |
| Hugging Face Diffusers | Entrenamiento, generación y adaptación de modelos.                          |
| PEFT                   | Adaptadores y aprendizaje modular.                                          |
| LoRA                   | Aprender estilos y conceptos sin modificar todos los parámetros del modelo. |
| ComfyUI                | Orquestación de flujos visuales.                                            |
| SAM 2                  | Separación de objetos y seguimiento en videos.                              |
| DINOv2                 | Representación y comparación de características visuales.                   |
| Godot AnimationTree    | Animaciones, transiciones y estados.                                        |

Documentación y repositorios:

* [Hugging Face Diffusers](https://huggingface.co/docs/diffusers?utm_source=chatgpt.com).

* [Hugging Face PEFT](https://huggingface.co/docs/peft?utm_source=chatgpt.com).

* [ComfyUI GitHub](https://github.com/comfyanonymous/ComfyUI?utm_source=chatgpt.com).

* [SAM 2 GitHub](https://github.com/Segment-Anything/segment-anything-2?utm_source=chatgpt.com).

* [DINOv2 GitHub](https://github.com/facebookresearch/dinov2?utm_source=chatgpt.com).

* [Godot AnimationTree documentation](https://docs.godotengine.org/en/stable/tutorials/animation/animation_tree.html?utm_source=chatgpt.com).

Estas herramientas tienen funciones diferentes. Por ejemplo, LoRA permite guardar adaptaciones relativamente pequeñas y combinables, mientras que Diffusers ofrece componentes para entrenar y ejecutar diferentes modelos. Hugging Face +2 SAM 2 aporta segmentación de imágenes y videos, y Godot dispone de sistemas de transición y mezcla de animaciones. GitHub +1

### 12.1. Separación de responsabilidades

La implementación debe distinguir cinco sistemas:

* Model Training Engine: entrenamiento de modelos y adaptadores.

* Knowledge Extraction Engine: extracción de procedimientos y conocimientos.

* Knowledge Registry: almacenamiento, clasificación y versionado.

* Knowledge Retrieval Engine: recuperación contextual de capacidades.

* Creative Orchestrator: combinación y utilización de las capacidades durante la producción.

No se deben mezclar los datos de entrenamiento, los pesos del modelo, los conocimientos documentales y los recursos finales del videojuego.

### 12.2. Arquitectura de datos

Cada modelo debe tener un manifiesto independiente que describa sus capacidades.

Cada conocimiento debe tener un identificador y una versión.

Cada proyecto debe registrar qué conocimientos utilizó y de qué versiones procedían.

La aplicación debe poder reconstruir el entorno de producción de un proyecto sin depender de que el usuario recuerde qué modelos había cargado.

### 12.3. Rendimiento y recursos

El sistema debe considerar:

* Entrenamiento en segundo plano.

* Procesamiento por lotes.

* Carga selectiva de modelos.

* Descarga de módulos que ya no se utilizan.

* Caché de resultados.

* Cuantización cuando sea apropiada.

* Procesamiento en la nube cuando sea necesario.

* Compatibilidad con dispositivos de recursos limitados.

No se debe descargar un modelo gigantesco para recuperar una técnica que puede almacenarse como un recurso independiente.

### 13\. SISTEMA DE EVALUACIÓN Y CONTROL DE CALIDAD

No basta con que la IA diga que aprendió algo.

Debe demostrarlo.

Cada entrenamiento debe producir una evaluación cuantificable.

| Prueba                    | Qué verifica                               |
| ------------------------- | ------------------------------------------ |
| Reconstruction Test       | Capacidad de reconstrucción independiente. |
| Identity Test             | Conservación de identidad.                 |
| Generalization Test       | Adaptación a nuevas situaciones.           |
| Temporal Consistency Test | Estabilidad durante animaciones.           |
| Style Transfer Test       | Aplicación correcta de estilos.            |
| Knowledge Extraction Test | Extracción de conocimientos reutilizables. |
| Regression Test           | Conservación de aprendizajes anteriores.   |
| Resource Test             | Coste de memoria y procesamiento.          |

El sistema debe definir métricas adecuadas para cada categoría.

Por ejemplo, puede combinar comparación de siluetas, proporciones, características visuales, evaluación humana y consistencia temporal.

No debe declarar un 100 % de precisión simplemente porque una imagen parece parecida. La coincidencia perfecta no puede garantizarse para todas las perspectivas, animaciones y condiciones. Lo que sí debe exigirse es una evaluación rigurosa, criterios explícitos y ausencia de errores críticos conocidos.

El usuario debe poder consultar los resultados de cada prueba.

### 14\. INTERFAZ DE ENTRENAMIENTO

La interfaz actual debe ampliarse para mostrar claramente los tres dominios y sus resultados.

Cada sesión debe mostrar:

* Categoría de entrenamiento.

* Referencias utilizadas.

* Elementos identificados.

* Elementos ignorados.

* Características aprendidas.

* Modelos y adaptadores creados.

* Conocimientos extraídos.

* Resultados de las cuatro evaluaciones.

* Errores detectados.

* Correcciones aplicadas.

* Recursos utilizados.

* Historial de versiones.

También debe incluir una sección denominada:

GLOBAL KNOWLEDGE CONTRIBUTION

Desde ella el usuario podrá revisar qué conocimientos generales se incorporaron a la biblioteca.

La IA debe explicar por qué considera que cada conocimiento es reutilizable.

El usuario debe poder aprobar, rechazar o modificar su clasificación.

La biblioteca debe ser consultable independientemente del apartado de entrenamiento.

No debe ser necesario iniciar una sesión de entrenamiento para utilizar conocimientos ya adquiridos.

### 15\. CRITERIOS DE ACEPTACIÓN OBLIGATORIOS

Claude no podrá considerar terminado este módulo hasta verificar los siguientes escenarios:

```text
TEST 01:
Train a character and generate it in a new pose.

EXPECTED:
The character remains recognizable and preserves
its defining visual characteristics.

TEST 02:
Train an artistic style and apply it to a different subject.

EXPECTED:
The new subject adopts the learned artistic language
without inheriting unrelated subject characteristics.

TEST 03:
Train an environment and generate a different camera view.

EXPECTED:
The environment preserves its structural identity
without simply reproducing the original image.

TEST 04:
Train a character and extract reusable animation knowledge.

EXPECTED:
The animation knowledge can be used without loading
the original character model.

TEST 05:
Train a second character after the first one.

EXPECTED:
The original character remains available and does not
suffer unintended degradation.

TEST 06:
Combine a character, artistic style and environment.

EXPECTED:
All three capabilities remain independently identifiable
and can be adjusted without unwanted contamination.

TEST 07:
Create a new game requiring water, rain and wet materials.

EXPECTED:
The global knowledge system retrieves relevant
previously learned techniques without loading unrelated
models.

TEST 08:
Disable all specialized models.

EXPECTED:
The game generator can still use general knowledge,
existing tools and its base generative capabilities.

TEST 09:
Introduce an unknown technical term.

EXPECTED:
The system investigates its meaning, verifies the context,
and records the knowledge when appropriate.

TEST 10:
Update an existing training model.

EXPECTED:
Previous versions remain recoverable and regression
tests detect any loss of previously acquired capabilities.

TEST 11:
Use a stylized animation method in one project and
conventional 3D animation in another.

EXPECTED:
The system applies the requested animation principles
without imposing one method on every project.

TEST 12:
Restart the application.

EXPECTED:
All approved models, knowledge entries, manifests,
versions and project associations remain available.
```

### 16\. FINAL IMPLEMENTATION DIRECTIVE FOR CLAUDE

```text
You must implement this architecture as an extension
of the existing videogame generation infrastructure.

Do not interpret model training as a standalone feature.

The training subsystem must become a source of reusable
capabilities for the entire creative production engine.

Before implementation:

1. Audit the existing training system.
2. Identify current models and training procedures.
3. Identify existing persistence mechanisms.
4. Inspect the current knowledge and reference systems.
5. Determine which components can be reused.
6. Identify missing capabilities.
7. Design a migration strategy that preserves existing data.

Do not replace functional systems without justification.

Do not assume that every capability requires a new model.

Use specialized adapters, independent knowledge records,
shared resources, and modular generation pipelines wherever
appropriate.

Preserve the independence of character identity,
environment knowledge, artistic style, animation methods,
and general production techniques.

The system must support incremental learning without
unintentionally destroying previous knowledge.

Every learned capability must have a defined purpose,
a measurable evaluation method, provenance information,
and a reusable interface.

The global AI must be capable of retrieving knowledge
from previous training sessions even when the original
specialized model is not loaded.

Never force irrelevant learned characteristics into
a project.

Never confuse memorizing a reference image with learning
the underlying subject or production method.

Never present an untested result as successfully trained.

Never discard an unknown technical concept without
investigating it.

Never impose one artistic style or animation method
on projects that request something different.

The final implementation must be modular, extensible,
resource-aware, version-controlled, and compatible
with the existing Godot production architecture.

Build the system in independently testable stages.

Provide implementation reports, test results, dependency
lists, known limitations, and recovery procedures.

Do not claim completion until the acceptance tests pass.
```
