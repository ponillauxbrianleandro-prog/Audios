ESPECIFICACIÓN GENERAL DE DESARROLLO E IMPLEMENTACIÓN: SISTEMA DE PRODUCCIÓN ARTÍSTICA 2D, 3D Y 3D CON 2D, APRENDIZAJE PROGRESIVO, RECONSTRUCCIÓN VISUAL Y CORRECTOR DE ARTE

Claude, necesito que implementes las siguientes modificaciones en la aplicación. No quiero que te limites a explicarme cómo podrían hacerse, ni que conviertas estas instrucciones en documentación sin desarrollar las funcionalidades. Quiero que analices la arquitectura existente, determines qué componentes necesitan modificarse, desarrolles los sistemas necesarios y los integres en la aplicación.

El objetivo es mejorar sustancialmente los procedimientos de creación artística, los modelos de producción, el reconocimiento visual, la búsqueda de referencias, el aprendizaje progresivo y la verificación de resultados.

Vamos a trabajar con cuatro grandes áreas de desarrollo: un procedimiento para diseños 2D, otro para diseños 3D, otro para diseños 3D con 2D y un sistema general que mejore absolutamente todos los modelos y procedimientos de la aplicación.

Los procedimientos de los tres tipos de diseño comparten prácticamente los mismos pasos. La diferencia principal está en el primer paso de cada modalidad. Los trabajos posteriores también utilizan el mismo procedimiento correspondiente a su modalidad, pero cambian las consignas y los objetivos de validación.

Es fundamental que respetes esta estructura.

---

1. MEJORAS GENERALES PARA TODO EL SISTEMA

Estas mejoras no pertenecen exclusivamente a un tipo de diseño. Son mejoras para absolutamente todo el sistema, incluyendo creación de personajes, creación de modelos, creación de videojuegos, escenarios, animaciones, texturas, materiales, iluminación, composición, diseño gráfico y cualquier otro procedimiento artístico.

Necesito que la inteligencia artificial pueda observar una imagen, analizarla y comprender realmente lo que tiene delante.

No quiero un sistema que simplemente describa una imagen mediante palabras, que reconozca algunos elementos superficialmente o que haga una especie de predicción aleatoria sobre lo que podría estar viendo.

Tiene que poder identificar los elementos visuales concretos, sus límites, sus relaciones espaciales, sus propiedades, sus materiales y su estructura.

Por ejemplo, uno de los problemas que tenía anteriormente la inteligencia artificial era que no podía reconocer correctamente diferentes tipos de tela. Intentaba recrear un personaje y confundía un vendaje que llevaba cerca del cuello con parte de la remera. Como consecuencia, copiaba el vendaje a la remera y terminaba modificando incorrectamente el diseño original.

Eso no puede volver a ocurrir.

Necesito que el sistema pueda reconocer las prendas individualmente, identificar qué elementos pertenecen al cuerpo, cuáles pertenecen a una prenda y cuáles son objetos independientes que el personaje lleva encima o alrededor del cuerpo.

Tiene que distinguir entre una remera, una camisa, una chaqueta, un vendaje, una bufanda, una correa, un cinturón, un accesorio y cualquier otro elemento, incluso cuando varios estén superpuestos.

También debe reconocer diferentes tipos de telas y materiales, sus características y sus comportamientos visuales.

Implementa reconocimiento de objetos, segmentación semántica, segmentación por instancias, human parsing, reconocimiento de prendas, clasificación de materiales, detección de contornos, análisis de oclusión y reconstrucción de relaciones espaciales.

Investiga e integra tecnologías como:

- SAM 2.
- Grounding DINO.
- Florence-2.
- DINOv2.
- DETR.
- MediaPipe.
- DensePose.
- SCHP.
- SegFormer.
- OpenCV.
- Open3D.
- COLMAP.
- Modelos de reconocimiento de atributos de prendas.
- Sistemas de detección de landmarks faciales y corporales.
- Sistemas de estimación de profundidad.
- Modelos de correspondencia visual.

No quiero que utilices una única herramienta para absolutamente todo. Cada sistema debe encargarse de aquello para lo que realmente está diseñado. Combina los resultados cuando sea necesario.

El reconocimiento visual debe ser lo suficientemente avanzado como para crear una representación estructurada de la imagen.

Por ejemplo, si analiza un personaje, debe poder separar:

PERSONAJE:

- Cabeza.
- Cabello.
- Cejas.
- Pestañas.
- Ojos.
- Nariz.
- Boca.
- Orejas.
- Cuello.
- Torso.
- Brazos.
- Manos.
- Piernas.
- Pies.

ROPA:

- Prenda interior.
- Remera.
- Camisa.
- Chaqueta.
- Pantalones.
- Calzado.
- Guantes.
- Otras prendas.

ELEMENTOS INDEPENDIENTES:

- Vendajes.
- Correas.
- Cinturones.
- Bufandas.
- Accesorios.
- Objetos transportados.
- Elementos de protección.

Esta clasificación es solamente un ejemplo. El sistema debe determinar la estructura real de cada referencia.

También tiene que reconocer materiales como algodón, lana, cuero, lino, denim, seda, tejidos sintéticos, gasas, vendas y otros materiales.

Debe analizar propiedades como:

- Fabric Weave.
- Fiber Density.
- Surface Roughness.
- Fabric Thickness.
- Fabric Draping.
- Cloth Dynamics.
- Wrinkle Formation.
- Fabric Tension.
- Stitching.
- Seam Construction.
- Transparency.
- Translucency.
- Specular Response.
- Microtexture.
- Material Reflectance.

Quiero que mejore el nivel de absolutamente todos los aspectos visuales.

Esto incluye, entre otras cosas:

Piel y anatomía:

- Skin Microtexture.
- Subsurface Scattering.
- Skin Roughness.
- Specular Skin Response.
- Skin Moisture.
- Sweat Distribution.
- Pore Detail.
- Microgeometry.
- Anatomical Volume.
- Muscle Volume Distribution.
- Craniofacial Morphology.
- Facial Asymmetry.
- Anatomical Landmarking.

Ojos y expresiones:

- Eyeball Geometry.
- Orbital Depth.
- Eye Volume.
- Eyelid Geometry.
- Corneal Refraction.
- Iris Detail.
- Pupil Shape.
- Eye Wetness.
- Gaze Direction.
- FACS.
- Blend Shapes.
- Facial Muscle Deformation.
- Natural Expression Modeling.

Cabello:

- Strand-Based Grooming.
- Hair Curves.
- Strand Density.
- Root Distribution.
- Hair Clumping.
- Strand Tapering.
- Directional Grooming.
- Anisotropic Hair Shading.
- Hairline Reconstruction.

Cada mechón debe seguir un patrón calculado y basado en el diseño del protagonista. Esto también se aplica a las cejas, pestañas y demás estructuras capilares.

Composición y profundidad:

- Shape Language.
- Visual Hierarchy.
- Depth Composition.
- Atmospheric Perspective.
- Volumetric Lighting.
- Global Illumination.
- Image-Based Lighting.
- Ambient Occlusion.
- Contact Shadows.
- Normal Mapping.
- Displacement Mapping.
- Roughness Mapping.
- Physically Based Rendering.
- HDR.
- Tone Mapping.

Busca constantemente nuevos métodos, palabras técnicas, herramientas, modelos, procedimientos y referencias que permitan mejorar la calidad de producción.

No quiero que el sistema se limite a los conocimientos que ya tiene incorporados. Tiene que poder investigar cuando necesite resolver un problema, buscar referencias visuales y técnicas, estudiar procedimientos profesionales y aplicar lo aprendido.

La búsqueda de referencias debe ser mucho más completa. Tiene que buscar imágenes de buena calidad, fotografías, referencias anatómicas, materiales, telas, cabello, expresiones, iluminación, escenarios, árboles, bosques, ciudades, movimiento humano y cualquier otro elemento que necesite.

También debe investigar documentación técnica, repositorios de GitHub, herramientas profesionales, artículos técnicos y procedimientos de producción de videojuegos.

No debe limitarse a encontrar una imagen parecida y asumir que ya encontró lo que necesita. Tiene que analizar las referencias, identificar qué información aporta cada una y utilizarla para resolver problemas concretos.

Todas estas mejoras deben estar disponibles para los tres tipos de producción.

---

2. PROCEDIMIENTO COMÚN DE ENTRENAMIENTO Y RECONSTRUCCIÓN

Los tres tipos de diseño, 2D, 3D y 3D con 2D, deben compartir el siguiente procedimiento de cinco pasos.

La única diferencia principal es cómo se desarrolla el primer paso de cada modalidad.

El objetivo es que la inteligencia artificial aprenda a reconstruir el personaje desde cero, progresivamente, con cada vez menos ayuda y con una comprensión cada vez mayor de sus características.

No quiero que simplemente copie una imagen, que reutilice el resultado anterior o que utilice directamente la referencia como una textura para aparentar que sabe recrear al personaje.

Quiero que aprenda a hacerlo.

PASO 1. CONSTRUCCIÓN INICIAL Y ANÁLISIS DE LA REFERENCIA

Este paso es diferente dependiendo de si el trabajo es 2D, 3D o 3D con 2D.

Cada modalidad tiene su propio procedimiento de construcción inicial, que explicaré posteriormente.

Durante este paso, la inteligencia artificial siempre puede observar la referencia original.

Sin embargo, no puede utilizarla directamente para producir el resultado.

No puede copiarla, calcarla, colocarla como textura, utilizarla como capa de trabajo, proyectarla sobre un modelo ni aprovecharla directamente mediante otro procedimiento equivalente.

La referencia debe funcionar como material de observación y aprendizaje.

El sistema debe poder analizarla, comprenderla y recordar la información necesaria para reconstruirla desde cero.

El Corrector de Arte debe supervisar que se respeten estas restricciones.

PASO 2. RECONSTRUCCIÓN CON CONSULTA DE REFERENCIA BAJO DEMANDA

En este paso la inteligencia artificial continúa trabajando utilizando lo que aprendió en el paso anterior.

Sin embargo, puede volver a observar la referencia siempre que tenga dudas, no recuerde correctamente una característica, no esté segura de qué elemento debe colocar o considere que está cometiendo un error.

Quiero que pueda recuperar la información visual cuando la necesite.

Por ejemplo, si está trabajando en el rostro y no recuerda exactamente la forma de los ojos, puede volver a consultar la referencia.

Si no recuerda cómo estaba distribuido el cabello, puede observarlo nuevamente.

Si no sabe cómo debe representar una prenda o un accesorio, puede consultar la imagen.

Pero hay una condición fundamental:

No puede continuar pintando, modelando o modificando el resultado mientras la referencia esté visible.

Primero debe detener la producción, consultar la referencia, analizar la información que necesita, recordar lo aprendido y cerrar nuevamente la referencia.

Recién entonces puede continuar trabajando.

Esto evita que utilice la imagen como una ayuda permanente o que termine copiándola directamente.

La referencia funciona como una consulta temporal para recuperar información, no como una herramienta de producción.

PASO 3. CORRECCIÓN AUTOMÁTICA CUANDO DISMINUYE EL PARECIDO

En este paso la referencia ya no está disponible libremente.

La inteligencia artificial trabaja de forma independiente.

Solamente puede volver a verla cuando el sistema detecta que el resultado está perdiendo parecido con la referencia original.

Por ejemplo, puede ocurrir que:

- La pintura esté utilizando un color incorrecto.
- La textura de la piel no se parezca a la original.
- El cabello esté adquiriendo una forma diferente.
- Las proporciones estén cambiando.
- Una prenda esté siendo interpretada incorrectamente.
- Un elemento esté apareciendo en una posición equivocada.
- El diseño esté empezando a alejarse de la referencia.

Cuando el porcentaje de parecido disminuye, debe aparecer un aviso.

Ese aviso debe indicar cuándo comenzó la desviación, qué componente está afectado y cuánto ha cambiado su similitud.

La inteligencia artificial debe poder identificar en qué momento empezó a cometer el error.

No quiero que simplemente le aparezca un mensaje genérico diciendo que el resultado es incorrecto.

Debe señalar qué parte está perdiendo parecido y permitir que la referencia se consulte para corregir el problema.

Después de analizarla, debe cerrar nuevamente la referencia y continuar trabajando.

PASO 4. VERIFICACIÓN DE PRECISIÓN DETALLADA

Este paso debe ser mucho más estricto.

Ahora el sistema debe comprobar que cada elemento esté exactamente donde corresponde.

Debe comprobar la forma de la cara, la posición de los ojos, la estructura del cabello, la distribución de cada mechón, las proporciones, las prendas, los accesorios y todos los detalles que puedan identificarse en la referencia.

Por ejemplo, debe comprobar que cada mechón de cabello conserve la posición, dirección y forma correspondientes.

Debe comprobar que la nariz tenga la misma estructura, que los ojos tengan la misma profundidad y que la cara conserve su geometría.

Debe detectar modificaciones incluso cuando sean pequeñas.

En cuanto detecte una discrepancia, debe mostrar la referencia y señalar dónde está el error.

La finalidad es eliminar desviaciones progresivas.

No quiero que la inteligencia artificial termine haciendo una versión creativa del personaje cuando nadie le pidió que lo modificara.

La finalidad de todo el procedimiento es reconstruir el personaje original desde cero, respetando sus características.

PASO 5. RECONSTRUCCIÓN COMPLETAMENTE INDEPENDIENTE

Este es el paso más importante y complicado.

La inteligencia artificial debe demostrar que puede crear al personaje desde cero sin ningún tipo de ayuda visual durante la producción.

No puede consultar la referencia mientras trabaja.

No puede copiar elementos del resultado anterior.

No puede utilizar una imagen ya terminada como base.

No puede reutilizar una composición anterior para aparentar que aprendió a construirla.

Debe poder reconstruir el personaje de manera independiente utilizando todo lo que aprendió durante los pasos anteriores.

Solamente puede consultar la referencia cuando presiona el botón que indica que ha terminado.

Pero hay algo importante:

Cuando presiona terminar, todavía no se entrega el resultado al usuario.

Se entrega únicamente un avance para que el sistema pueda analizarlo.

El Corrector de Arte debe comprobarlo y determinar si cumple los criterios de parecido.

Si no alcanza el 100% de los criterios de aceptación, debe indicar qué partes son incorrectas y qué debe mejorar.

La inteligencia artificial generativa debe volver a intentarlo desde cero con todo lo que aprendió.

Cada intento debe aportar conocimiento.

Cada error debe permitirle aprender algo nuevo.

Cada corrección debe quedar registrada.

Cada vez que consigue mejorar, debe incorporar ese aprendizaje a sus conocimientos disponibles para el siguiente intento.

No quiero que simplemente modifique el resultado anterior hasta que parezca correcto.

Tiene que volver a construirlo desde cero.

Cuando finalmente consiga satisfacer todos los criterios, el paso cinco debe repetirse tres veces.

Es decir, debe realizar tres reconstrucciones independientes.

En cada una de ellas debe comenzar desde cero, sin referencia, sin copiar los trabajos anteriores y sin recibir ayuda visual durante la producción.

Solamente puede consultar la referencia cuando declare terminado cada intento.

El objetivo es demostrar que no consiguió el resultado por casualidad.

Una vez que consigue superar las tres reconstrucciones, se considera que ha aprendido a reproducir ese personaje de manera independiente.

Debe mostrar los tres resultados finales y permitir inspeccionar todo el procedimiento.

Quiero un botón que abra un informe completo del aprendizaje.

Ese informe debe mostrar qué aprendió en cada etapa, qué errores cometió, qué correcciones recibió, qué herramientas utilizó, cómo cambió el parecido y cómo consiguió llegar al resultado final.

---

3. LOS TRES TRABAJOS OBLIGATORIOS

Cada modalidad de producción debe completar tres trabajos.

Los tres trabajos utilizan el mismo procedimiento de cinco pasos, con el primer paso correspondiente a su modalidad.

Las consignas cambian, pero el procedimiento de aprendizaje y verificación se mantiene.

TRABAJO 1. RECONSTRUCCIÓN Y REPRODUCIBILIDAD

El primer trabajo consiste en aprender a reconstruir el protagonista original desde cero.

Después de superar los cinco pasos, debe producir tres imágenes independientes.

Las tres imágenes deben demostrar que puede reproducir al personaje sin necesidad de consultar la referencia durante la creación.

Debe mantener sus características, proporciones, rostro, cabello, ropa, materiales, accesorios y estilo.

No basta con que las imágenes sean parecidas entre sí.

Deben corresponder al personaje original.

TRABAJO 2. CONSERVACIÓN DE IDENTIDAD Y GENERALIZACIÓN

El segundo trabajo debe utilizar exactamente el mismo procedimiento.

Pero ahora cambia el objetivo.

La inteligencia artificial debe aprender a conservar las proporciones y la identidad del protagonista independientemente de la pose.

Debe generar una imagen desde cero con:

- Una pose completamente diferente.
- Una iluminación completamente diferente.
- Una disposición de cámara diferente.
- Una composición diferente.
- Un fondo diferente.

Debe demostrar que puede mantener el mismo personaje sin deformarlo.

Tiene que conservar sus proporciones anatómicas, su estructura facial, su identidad, su diseño y todas sus características importantes.

También debe aprovechar los conocimientos adquiridos durante el primer trabajo para crear un nuevo fondo con una calidad y un nivel de realismo coherentes con los conocimientos que adquirió al reconstruir la imagen original.

No quiero que solamente sepa reproducir una imagen concreta.

Quiero que sepa construir al mismo protagonista en situaciones diferentes.

TRABAJO 3. ANIMACIÓN Y CONSISTENCIA TEMPORAL

El tercer trabajo también utiliza los mismos cinco pasos.

Pero esta vez debe crear una animación de aproximadamente 10 a 15 segundos.

El protagonista debe moverse de manera fluida, natural y realista.

Debe mantener sus proporciones y su identidad durante toda la animación.

No quiero deformaciones entre fotogramas, cambios involuntarios en el rostro, alteraciones del cabello, modificaciones en la ropa ni inconsistencias anatómicas.

Para conseguirlo, debe investigar y utilizar referencias de personas reales caminando, corriendo, girando, moviendo los brazos y realizando otros movimientos.

Debe poder buscar referencias de movimiento humano, vídeos, secuencias de animación y material anatómico.

También debe buscar referencias de bosques, árboles, escenarios urbanos, iluminación ambiental, fondos y cualquier elemento necesario para crear una escena completa.

La búsqueda de referencias debe estar disponible durante todo el proceso.

No quiero que exista un límite artificial que impida investigar nuevos elementos cuando sean necesarios.

En este trabajo, al tratarse de una animación 2D, debe comenzar igualmente con las siluetas y estudiar cómo se desplazan a lo largo del tiempo.

Debe construir el movimiento de las siluetas y posteriormente trasladarlo al personaje fotograma por fotograma.

El personaje, el fondo y los elementos del escenario deben ser independientes.

El fondo, el personaje y los elementos ambientales deben estar separados para permitir una composición con profundidad, paralaje y movimiento independiente.

Investiga procedimientos como:

- Frame-by-Frame Animation.
- Keyframe Animation.
- Inbetweening.
- Motion Studies.
- Motion Capture Reference.
- Motion Retargeting.
- Optical Flow.
- Pose Estimation.
- Temporal Consistency.
- Secondary Motion.
- Overlapping Action.
- Follow Through.
- Anticipation.
- Squash and Stretch.
- Motion Blur.
- Parallax Scrolling.
- Layered Environment Composition.

La animación debe conservar el diseño original del protagonista y demostrar que el sistema puede trasladar sus conocimientos a una secuencia temporal completa.

---

4. PROCEDIMIENTO ESPECÍFICO PARA PRODUCCIÓN 2D

Ahora vamos con el procedimiento inicial de los diseños 2D.

Este procedimiento debe implementarse en el primer paso de los tres trabajos 2D.

Todo el resto del procedimiento continúa exactamente como expliqué anteriormente.

PASO 1: CONSTRUCCIÓN 2D MEDIANTE SILUETAS Y CAPAS INDEPENDIENTES

Primero, el sistema debe tomar la imagen original y detectar el personaje.

Debe recortar el personaje de forma precisa, separándolo del fondo.

A partir de ese recorte debe generar una silueta completamente negra, como una sombra.

Pero no quiero una única silueta general.

Debe separar las diferentes partes del personaje y construir siluetas independientes.

Por ejemplo:

- Silueta del cuerpo.
- Silueta de la cabeza.
- Silueta del cabello.
- Silueta de los brazos.
- Silueta de las manos.
- Silueta de las piernas.
- Silueta de las prendas.
- Silueta de los accesorios.
- Silueta de los elementos superpuestos.

Cada componente debe estar organizado en su propia capa.

Debe reconocer las proporciones, la forma corporal, la estructura de la cabeza, la posición de los ojos, la expresión facial, el cabello y la ropa.

Primero se trabaja con las siluetas.

Después se crean progresivamente nuevas capas para mejorar las formas y acercarlas al diseño original.

La inteligencia artificial debe poder observar la referencia durante este primer paso, pero nunca utilizarla directamente para pintar.

Debe reconstruir cada elemento desde cero mediante pincelado.

Tiene que mejorar progresivamente las siluetas, los contornos, las proporciones y la estructura general.

Una vez que las formas estén correctamente establecidas, debe comenzar a trabajar con los detalles.

Esto incluye:

- Color Blocking.
- Value Grouping.
- Form Rendering.
- Edge Control.
- Brushwork.
- Layer Compositing.
- Digital Glazing.
- Texture Painting.
- Material Rendering.
- Microdetail Painting.
- Atmospheric Perspective.

Como todo se realiza mediante pincelado, el realismo puede controlarse con mucha mayor precisión.

Debe reconocer y reproducir la textura de la piel, la humedad, las propiedades de las telas, los reflejos, las sombras, la profundidad y todos los detalles correspondientes.

Debe investigar técnicas y procedimientos profesionales para conseguirlo.

Todas las herramientas, métodos y conocimientos que aprenda durante este primer paso deben conservarse para utilizarlos en el paso dos y los siguientes.

No quiero que olvide lo que aprendió al cambiar de etapa.

---

5. PROCEDIMIENTO ESPECÍFICO PARA PRODUCCIÓN 3D

Ahora vamos con el procedimiento inicial de los diseños 3D.

Este procedimiento también debe utilizarse en el primer paso de los tres trabajos 3D.

PASO 1: SILUETAS, PROPORCIONES Y MODELADO GEOMÉTRICO 3D

Primero debe generar una silueta del personaje.

Tiene que identificar su cuerpo, proporciones, ropa, prendas superpuestas y todos los objetos que lleve encima o cubriendo su cuerpo.

Debe reconocer por separado:

- La silueta corporal.
- La forma de la cabeza.
- La forma del rostro.
- La posición de los ojos.
- La forma de los ojos.
- La nariz.
- La boca.
- La expresión facial.
- El cabello.
- Las prendas.
- Los accesorios.

Después de establecer las siluetas y las proporciones, debe comenzar el modelado 3D.

El modelo debe conservar la forma general y las proporciones del protagonista.

No quiero que comience añadiendo materiales y efectos para ocultar que la geometría está mal.

Primero debe conseguir la geometría correcta.

Debe trabajar progresivamente hasta conseguir la misma forma de nariz, la misma estructura facial, la misma profundidad, los mismos volúmenes y las mismas proporciones del personaje original.

Investiga e implementa técnicas como:

- Organic Sculpting.
- Digital Sculpting.
- Retopology.
- Quad Topology.
- Subdivision Surfaces.
- Multiresolution Modeling.
- Shape Matching.
- Mesh Deformation.
- Surface Reconstruction.
- Landmark-Based Modeling.
- Anatomical Proportion Analysis.
- Facial Geometry Reconstruction.

Una vez que la geometría esté correctamente establecida, debe incorporar los materiales y las texturas.

Aquí es donde debe comenzar a utilizar técnicas avanzadas de realismo.

No quiero que el sistema dependa exclusivamente de la iluminación para que el personaje parezca realista.

La iluminación debe corresponder a la iluminación de la referencia original durante el primer trabajo.

No debe modificarla artificialmente para ocultar errores de geometría, materiales o texturas.

Debe trabajar de manera independiente en:

Geometría:

- Silhouette Accuracy.
- Anatomical Volume.
- Facial Morphology.
- Surface Curvature.
- Mesh Density.
- Topological Flow.

Piel:

- Subsurface Scattering.
- Skin Roughness.
- Skin Microtexture.
- Pore Distribution.
- Specular Response.
- Skin Moisture.
- Sweat Simulation.
- Microdisplacement.

Ojos:

- Eyeball Geometry.
- Corneal Geometry.
- Iris Modeling.
- Orbital Depth.
- Eyelid Deformation.
- Wetline.
- Eye Refraction.

Cabello:

- Strand-Based Grooming.
- Hair Curves.
- Hair Cards.
- Root Distribution.
- Strand Density.
- Hair Clumping.
- Anisotropic Shading.

Cada pelo debe seguir un patrón calculado y basado en el diseño original del protagonista.

Esto incluye el cabello principal, las cejas y las pestañas.

Materiales:

- PBR.
- Physically Based Shading.
- UV Unwrapping.
- Texel Density.
- Normal Mapping.
- Displacement Mapping.
- Roughness Mapping.
- Specular Mapping.
- Material Layering.
- Texture Baking.

Iluminación:

- Global Illumination.
- Image-Based Lighting.
- HDRI.
- Ambient Occlusion.
- Contact Shadows.
- Volumetric Lighting.
- Volumetric Fog.
- Shadow Mapping.

Quiero que investigues exhaustivamente más herramientas, métodos técnicos y procedimientos profesionales de arte para videojuegos.

El objetivo es conseguir una reconstrucción tridimensional extremadamente precisa, con un nivel de realismo muy elevado y sin depender de trucos de iluminación.

La geometría, los materiales, las texturas, el cabello, la anatomía y todos los demás componentes deben ser correctos por separado.

---

6. PROCEDIMIENTO ESPECÍFICO PARA PRODUCCIÓN 3D CON 2D

Ahora vamos con el tercer tipo de producción.

El procedimiento es parecido al 3D convencional hasta el momento de generar el modelo.

La diferencia está en que el modelo 3D no necesita tener un nivel de detalle exageradamente elevado.

Debe tener exactamente la forma general del protagonista, sus proporciones y sus características geométricas.

Necesita profundidad donde corresponda, mayor altura donde corresponda y los volúmenes adecuados para reproducir correctamente el diseño.

No quiero que se dedique a construir una geometría innecesariamente compleja cuando puede conseguir el mismo resultado mediante texturas y pincelado.

Una vez que el modelo tenga la forma y las proporciones correctas, debe utilizar texturas y técnicas de pintura para completar el diseño.

Puede utilizar:

- Texture Painting.
- Projection Painting.
- Hand-Painted Textures.
- Vertex Painting.
- Normal Mapping.
- Material Layering.
- Stylized Shading.
- PBR Materials.
- Decal Painting.
- Surface Detailing.
- UV-Based Painting.

Después, mediante pincelado, debe mejorar prácticamente todo el resto.

Debe perfeccionar las texturas, los materiales, los detalles de la piel, el cabello, la ropa, los accesorios y todas las características visuales hasta conseguir el parecido necesario.

Puede incluso decidir evitar determinadas texturas y realizar el resultado mediante pincelado, materiales simplificados y diseño artístico.

Esta es una decisión que puede tomar el propio modelo.

Por ejemplo, puede decidir que un material pintado directamente produce un resultado más ligero, más eficiente y visualmente más parecido al original que una textura compleja.

Pero esa decisión debe tener una justificación técnica.

No quiero que elimine herramientas simplemente porque no sabe utilizarlas.

Debe comprender cómo conseguir el mismo resultado visual desde cero sin depender obligatoriamente de esas texturas.

La optimización debe tener lógica.

El resultado final debe conservar la profundidad, la forma, las proporciones y el diseño original, aunque utilice una combinación diferente de geometría, texturas y pincelado.

Esta posibilidad de decidir cómo construir el resultado debe existir específicamente en la modalidad 3D con 2D.

---

7. PASO 6 CONDICIONAL: RECONSTRUCCIÓN DEL CUERPO COMPLETO

En caso de que la referencia original no muestre el cuerpo completo, debes añadir un sexto paso al trabajo uno de cualquiera de las tres modalidades.

Este paso solamente se activa cuando la referencia no contiene suficiente información para reconstruir al personaje completo.

Primero, la inteligencia artificial debe haber aprendido a reproducir desde cero la parte del personaje que aparece en la referencia original.

Una vez que lo haya conseguido, debe pasar a construir el resto del cuerpo.

El objetivo es que el personaje completo esté diseñado y disponible para los trabajos dos y tres.

Aunque en algunas escenas posteriores no aparezca el cuerpo completo, el sistema debe tener preparado el diseño integral del protagonista.

Para conseguirlo, debe investigar por su cuenta.

Debe buscar información sobre el personaje original, sus prendas, su vestimenta completa, sus accesorios y las diferentes versiones de su diseño.

También debe investigar qué prendas suelen utilizarse junto con las que aparecen en la referencia.

Puede buscar directamente al personaje en el que se basa, fotografías, ilustraciones, referencias de vestimenta y otros materiales visuales.

No quiero que se limite a inventar el resto del cuerpo sin investigar.

Debe utilizar el análisis crítico de las proporciones visibles, la estructura corporal, la anatomía y las características que ya aprendió a reproducir.

También debe investigar qué tipo de cuerpo corresponde razonablemente al diseño original y cómo se relaciona con las proporciones visibles.

Puede completar las partes que faltan mediante una reconstrucción fundamentada.

En cuanto a la vestimenta, debe recuperar el diseño completo siempre que existan referencias suficientes.

Si no existen referencias exactas, debe utilizar información documentada y establecer qué elementos son inferencias.

Tiene libertad para investigar y completar el personaje por su cuenta.

Sin embargo, si yo solicito modificaciones concretas, debo tener prioridad.

Por ejemplo, puedo pedir que modifique determinadas prendas, que elimine ciertos elementos, que conserve otros o que incorpore características nuevas.

Esas instrucciones deben respetarse.

Una vez que haya construido el cuerpo completo, debe someterlo al mismo procedimiento de cinco pasos.

Debe aprender a reconstruirlo desde cero y verificar que conserva la identidad del protagonista.

El cuerpo completo se convierte en la base de los trabajos posteriores.

El objetivo es que pueda reproducir al protagonista completo, aunque la referencia inicial solamente mostrara una parte de él.

---

8. SISTEMA DE CORRECCIÓN INDEPENDIENTE: ART CORRECTOR

Necesito que implementes un sistema independiente llamado Art Corrector.

No quiero que sea simplemente una función secundaria que compara dos imágenes y devuelve una puntuación.

Tiene que funcionar como otra inteligencia artificial, con sus propias capacidades de análisis visual, reconocimiento, investigación y evaluación.

Debe tener el mismo nivel de análisis de imágenes que el modelo generativo o incluso superior.

Tiene que poder observar realmente las imágenes.

No quiero que reciba una descripción textual de la imagen y tenga que imaginar qué contiene.

Debe analizar la imagen original y el resultado generado directamente.

Debe poder identificar exactamente qué imagen tiene delante, qué elementos contiene, dónde están ubicados y cómo se relacionan.

También debe poder analizar el proyecto editable cuando sea posible.

En 2D debe inspeccionar las capas, máscaras, contornos, pinceladas y composición.

En 3D debe inspeccionar la geometría, los vértices, las normales, las UV, los materiales, las texturas, las transformaciones y el resultado renderizado.

En 3D con 2D debe analizar tanto el modelo como la pintura.

El Corrector debe tener sus propios modelos de análisis visual y no depender exclusivamente de la interpretación del modelo generativo.

Debe poder identificar errores de proporciones, ojos, nariz, rostro, cabello, cuerpo, ropa, telas, materiales, accesorios, iluminación, texturas, geometría y cualquier otro elemento.

Pero también debe explicar qué está mal.

Por ejemplo, si los ojos están demasiado elevados, debe indicarle al modelo que la posición vertical no coincide con los landmarks de referencia.

Si el vendaje está integrado incorrectamente en la remera, debe indicarle que ambos son componentes independientes y que tiene que reconstruir sus límites y sus relaciones de superposición.

No debe limitarse a decir que algo está mal.

Debe proporcionar información concreta para que el modelo sepa qué debe corregir.

Sin embargo, tampoco quiero que el Corrector haga todo el trabajo por el modelo generativo.

No debe dibujar el personaje completo ni indicarle cada operación necesaria para construir toda la imagen desde cero.

Debe identificar el error, explicar por qué es un error, indicar qué característica debería tener el elemento y proporcionar las mediciones o relaciones necesarias.

Después, el modelo generativo debe decidir cómo resolverlo.

La idea es que aprenda por su propia cuenta.

El Corrector debe orientar, no sustituir el aprendizaje.

Herramientas de análisis que debes investigar e implementar

Investiga especialmente:

Detección y reconocimiento:

- Grounding DINO.
- Florence-2.
- DETR.
- YOLO.

Segmentación:

- SAM 2.
- Semantic Segmentation.
- Instance Segmentation.
- Panoptic Segmentation.
- Alpha Matting.
- Boundary Refinement.

Análisis anatómico:

- DensePose.
- MediaPipe.
- SCHP.
- Human Parsing.
- Facial Landmark Detection.
- Skeletal Landmark Detection.

Representación visual:

- DINOv2.
- Vision Transformers.
- Feature Pyramid Networks.
- Local Feature Descriptors.
- Multi-Scale Feature Extraction.

Comparación de imágenes:

- SSIM.
- MS-SSIM.
- PSNR.
- LPIPS.
- DISTS.
- Chamfer Distance.
- Hausdorff Distance.
- Intersection over Union.
- Boundary IoU.
- Procrustes Analysis.

No quiero que utilice una sola métrica para decidir si el resultado es correcto.

Debe comparar la silueta, la geometría, las proporciones, los rasgos faciales, los materiales, las texturas, el color y los demás componentes de manera independiente.

Debe poder detectar diferencias pequeñas.

El sistema también debe distinguir entre una reconstrucción de la misma imagen y una nueva imagen del mismo personaje con otra pose, cámara e iluminación.

No tiene sentido exigir igualdad de píxeles cuando el personaje está realizando una pose diferente.

En esos casos debe evaluar la identidad, la geometría, las proporciones y la coherencia visual.

El 100% debe significar que se han satisfecho todos los criterios de aceptación establecidos para ese trabajo, con tolerancias documentadas.

No quiero porcentajes inventados ni resultados falsos.

---

9. APRENDIZAJE PERSISTENTE Y CONOCIMIENTOS REUTILIZABLES

Todo lo que el modelo aprenda durante los trabajos debe conservarse.

Cada intento debe aportar información.

Cada error debe convertirse en una oportunidad de aprendizaje.

Cada corrección debe registrarse.

No quiero que el modelo vuelva a cometer exactamente los mismos errores en cada intento.

Debe almacenar conocimientos relacionados con:

- Anatomía.
- Proporciones.
- Geometría.
- Estructura facial.
- Cabello.
- Materiales.
- Texturas.
- Prendas.
- Iluminación.
- Composición.
- Técnicas de pintura.
- Técnicas de modelado.
- Animación.
- Estilo artístico.
- Procedimientos de construcción.

También debe conservar información específica de cada personaje y separarla del conocimiento general.

Por ejemplo, aprender cómo se construye anatómicamente una cara debe ser un conocimiento reutilizable.

Aprender que un personaje concreto tiene una nariz determinada debe quedar almacenado como conocimiento específico de ese personaje.

No quiero que ambos conocimientos se mezclen indiscriminadamente.

Implementa una arquitectura de memoria estructurada, versionada y persistente.

Utiliza registros de correcciones, metadatos, especificaciones visuales, checkpoints y resultados verificados.

El modelo debe poder recuperar conocimientos anteriores cuando comience un nuevo proyecto.

No quiero que tenga que empezar completamente desde cero en cuanto a conocimientos técnicos generales.

Sin embargo, cada reconstrucción independiente debe comenzar desde cero en cuanto al resultado artístico.

Es decir, puede recordar cómo construir al personaje, pero no puede utilizar la imagen anterior como una copia o como base directa del nuevo resultado.

---

10. INVESTIGACIÓN Y HERRAMIENTAS PROFESIONALES

Quiero que investigues exhaustivamente herramientas y tecnologías que permitan elevar el nivel de toda la aplicación.

No te limites a los nombres que ya mencioné.

Busca repositorios de GitHub, documentación oficial, herramientas de código abierto, modelos de visión artificial, bibliotecas de análisis, programas de arte, herramientas de modelado y tecnologías de producción de videojuegos.

Algunos proyectos que debes evaluar son:

Computer Vision:

- SAM 2: https://github.com/facebookresearch/sam2
- Grounding DINO: https://github.com/IDEA-Research/GroundingDINO
- DINOv2: https://github.com/facebookresearch/dinov2
- OpenCV: https://github.com/opencv/opencv
- Open3D: https://github.com/isl-org/Open3D
- COLMAP: https://github.com/colmap/colmap
- MediaPipe: https://github.com/google-ai-edge/mediapipe

Arte 2D:

- Krita: https://krita.org/
- OpenToonz: https://opentoonz.github.io/
- Pencil2D: https://www.pencil2d.org/

Arte 3D:

- Blender: https://www.blender.org/
- Material Maker: https://www.materialmaker.org/
- OpenImageIO: https://github.com/AcademySoftwareFoundation/OpenImageIO
- OpenColorIO: https://github.com/AcademySoftwareFoundation/OpenColorIO
- OpenSubdiv: https://github.com/PixarAnimationStudios/OpenSubdiv

Desarrollo de videojuegos:

- Godot Engine: https://github.com/godotengine/godot

Investiga más alternativas cuando tengan sentido.

Comprueba las licencias, las dependencias, la compatibilidad, los requisitos de memoria, el rendimiento y las posibilidades de integración.

No quiero que descargues modelos enormes sin comprobar antes si realmente podemos utilizarlos.

La arquitectura debe ser modular, con posibilidad de reemplazar modelos y herramientas sin tener que reconstruir toda la aplicación.

Utiliza Python, PyTorch, OpenCV, ONNX Runtime y aceleración compatible cuando resulte apropiado.

Implementa gestión de memoria, caché, ejecución asíncrona, checkpoints, versionado, registros de errores y pruebas automatizadas.

No quiero que se incorporen herramientas simplemente por tener nombres conocidos.

Quiero que cada integración tenga una utilidad real y demostrable.

---

11. ULTRARREALISMO COMO FUNDAMENTO GENERAL DE LA APLICACIÓN

Quiero que la aplicación comience teniendo el modelo de ultrarrealismo como su primera gran base de producción.

Esto es intencional.

No quiero que todos los videojuegos tengan que utilizar ultrarrealismo.

Lo que quiero es que el cerebro general de producción ya haya desarrollado una comprensión muy avanzada de los fundamentos que permiten construir imágenes realistas.

El ultrarrealismo obliga al sistema a aprender muchas cosas que después pueden reutilizarse en cualquier otro estilo.

Por ejemplo:

- Anatomía humana.
- Proporciones corporales.
- Estructura facial.
- Profundidad.
- Volumen.
- Texturas.
- Materiales.
- Comportamiento de la luz.
- Superficies.
- Cabello.
- Tejidos.
- Expresiones.
- Movimiento.
- Composición.

Si posteriormente quiero crear un personaje cartoon, estilizado, low-poly, painterly, semirrealista o de cualquier otro estilo, el sistema debe poder adaptarse.

No debe olvidar lo que aprendió.

Debe modificar los métodos de representación, la geometría, las texturas, el pincelado, los materiales y la dirección artística según el estilo solicitado.

Por ejemplo, debe comprender la anatomía real de un ojo aunque después tenga que construir un ojo estilizado.

Debe comprender cómo se comporta una tela aunque después tenga que representarla mediante formas simplificadas.

Debe comprender cómo se distribuye el cabello aunque después utilice mechones agrupados.

La idea es que la aplicación ya tenga desarrollada la parte difícil.

Cuando seleccione un modelo de producción para un videojuego, el sistema debe adaptarse al estilo solicitado, aprender nuevas características y conservar todos los conocimientos anteriores.

El ultrarrealismo debe ser una capacidad fundamental del sistema, no una limitación estética.

---

12. RESTRICCIÓN ABSOLUTA SOBRE GENERACIÓN ARTÍSTICA MEDIANTE IA TRADICIONAL

Hay una restricción que debes respetar permanentemente en todos los proyectos.

No quiero utilizar generación de imágenes mediante IA generativa tradicional para producir los elementos artísticos de nuestros videojuegos.

No utilices LocalDream ni herramientas o procedimientos equivalentes de generación automática tradicional para crear los productos visuales de nuestros proyectos.

Tampoco utilices Claude para generar productos visuales mediante esas herramientas.

Detesto ese resultado estético y no quiero que forme parte de nuestro flujo de producción.

El objetivo es desarrollar un sistema de producción artística basado en técnicas profesionales, herramientas convencionales, modelado, pincelado, geometría, materiales, texturas, animación y procedimientos de construcción controlables.

La inteligencia artificial debe poder analizar imágenes, investigar referencias, aprender procedimientos, corregir errores, asistir en la construcción y trabajar con herramientas profesionales.

Pero no debe sustituir todo ese proceso por una generación automática de imágenes del tipo que expresamente estoy prohibiendo.

No incorpores esas herramientas como alternativas, soluciones provisionales ni mecanismos secundarios.

Esta restricción es permanente.

---

13. INTERFAZ DE INSPECCIÓN Y REGISTRO DEL APRENDIZAJE

Necesito que exista un botón que permita consultar todo el procedimiento realizado por la inteligencia artificial.

Debe abrir una especie de informe estructurado en texto.

Quiero poder comprobar exactamente cómo llegó al resultado.

El informe debe mostrar:

1. Qué analizó en la referencia original.
2. Qué elementos reconoció.
3. Cómo separó las prendas.
4. Qué siluetas construyó.
5. Qué capas creó.
6. Qué geometría desarrolló.
7. Qué materiales utilizó.
8. Qué texturas investigó.
9. Qué herramientas buscó.
10. Qué referencias adicionales encontró.
11. Qué conocimientos incorporó.
12. Qué errores cometió.
13. Qué detectó el Corrector de Arte.
14. Qué correcciones recibió.
15. Qué correcciones aplicó.
16. Cómo cambió el porcentaje de parecido.
17. Qué aprendió en cada paso.
18. Qué diferencias existen entre cada intento independiente.
19. Qué criterios de aceptación consiguió superar.
20. Por qué el resultado fue aprobado o rechazado.

También quiero poder inspeccionar las tres imágenes finales del trabajo uno, el resultado del trabajo dos y la animación del trabajo tres.

El sistema debe conservar los procedimientos completos para que pueda comprobar que realmente aprendió a construir al personaje desde cero.

---

14. IMPLEMENTACIÓN REAL Y VERIFICACIÓN

Claude, no quiero que te limites a crear una descripción de estas funcionalidades.

Quiero que las implementes en la aplicación.

Primero inspecciona la arquitectura existente, los módulos disponibles, las herramientas que ya están integradas y los procedimientos que actualmente utiliza el sistema.

Después determina qué debe modificarse, qué debe crearse y qué puede reutilizarse.

No reemplaces componentes funcionales innecesariamente.

No inventes funcionalidades que todavía no existen.

No declares que un sistema está terminado simplemente porque has creado su interfaz.

Cada componente debe funcionar realmente.

Implementa pruebas para verificar:

- Reconocimiento de prendas superpuestas.
- Diferenciación entre vendajes y ropa.
- Segmentación de componentes independientes.
- Reconocimiento de materiales.
- Reconstrucción de proporciones.
- Comparación facial.
- Comparación de siluetas.
- Consistencia de cabello.
- Detección de desviaciones.
- Corrección mediante Art Corrector.
- Restricciones de acceso a referencias.
- Reconstrucciones independientes.
- Conservación de conocimientos.
- Consistencia entre poses.
- Consistencia temporal en animaciones.
- Adaptación a estilos diferentes.

También debes comprobar que el modelo no pueda acceder indirectamente a la referencia cuando las reglas de un paso se lo prohíban.

El Corrector de Arte debe conservar su acceso independiente autorizado para verificar los resultados.

Las restricciones deben implementarse realmente en la arquitectura, no depender únicamente de que el modelo decida obedecerlas.

Si alguna capacidad requiere un modelo adicional, una dependencia, un servicio o una infraestructura que todavía no tenemos, identifica el requisito e implementa lo que sea posible sin fingir que la capacidad ya existe.

No quiero resultados inventados, porcentajes falsos ni pruebas que no se hayan ejecutado.

El objetivo final es disponer de un sistema de producción artística capaz de aprender a reconstruir personajes desde cero, mantener sus características, adaptarlos a nuevas poses, crear animaciones, investigar referencias, reconocer correctamente todos sus componentes y corregirse mediante un sistema independiente.

Los tres procedimientos de producción deben compartir el mismo sistema de aprendizaje y corrección.

La diferencia entre ellos debe estar en el primer paso y en las herramientas específicas que necesita cada modalidad.

Todo lo demás debe funcionar de manera coherente y unificada.

La prioridad es conseguir que el sistema realmente aprenda a producir, no que simplemente consiga mostrar un resultado visualmente parecido una vez.
