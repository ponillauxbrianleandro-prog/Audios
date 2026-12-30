document:
ACTUALIZACIÓN DEL SISTEMA DE PRODUCCIÓN GRÁFICA, CONSTRUCCIÓN DE SILUETAS, PINTURA Y ANIMACIÓN

OBJETIVO GENERAL

Ampliar y perfeccionar las capacidades de producción gráfica del motor, incorporando herramientas especializadas de dibujo, pintura, modelado y animación.

El objetivo es que Claude pueda trabajar directamente sobre documentos gráficos, inspeccionar sus componentes, dibujar, modificar curvas, pintar sobre siluetas, trabajar por capas, corregir anatomía y comprobar visualmente sus resultados.

Este sistema no debe depender de la generación convencional de imágenes mediante prompts. Debe disponer de herramientas que permitan construir y modificar directamente los recursos gráficos.

La geometría es una herramienta de construcción, no el resultado artístico.

1. PROCEDIMIENTO GENERAL DE CONSTRUCCIÓN DE PERSONAJES

La construcción de personajes debe seguir una secuencia de producción progresiva.

Primera etapa: referencia del personaje

Recibir y analizar la referencia visual proporcionada por el usuario.

Identificar:

- Identidad del personaje.
- Silueta.
- Proporciones.
- Características anatómicas.
- Elementos distintivos.
- Estructura corporal.
- Características visuales particulares.

Segunda etapa: extracción y perfeccionamiento de silueta

Construir una representación inicial de la silueta.

Perfeccionar progresivamente:

- Contornos.
- Curvas.
- Proporciones.
- Anatomía.
- Extremidades.
- Estructura corporal.

La silueta final debe conservar la identidad y las características distintivas del personaje original.

No sustituir siluetas complejas por composiciones geométricas genéricas.

Tercera etapa: construcción de volumen y profundidad

Desarrollar la estructura interna del personaje.

Identificar:

- Volumen de la cabeza.
- Profundidad facial.
- Cuencas oculares.
- Ojos.
- Orejas.
- Orificios y estructuras anatómicas.
- Articulaciones.
- Volumen del torso.
- Extremidades.
- Diferencias de profundidad entre las distintas partes del cuerpo.

Utilizar mallas, polígonos, vértices y estructuras auxiliares cuando sean necesarios.

La geometría debe adaptarse a la anatomía del personaje, no imponerle una anatomía genérica.

Cuarta etapa: construcción artística

Una vez establecidas la silueta y la profundidad, desarrollar el diseño artístico.

Incorporar:

- Pintura.
- Texturas.
- Iluminación.
- Sombras.
- Materiales.
- Detalles anatómicos.
- Ojos.
- Orejas.
- Expresiones.
- Pliegues.
- Variaciones cromáticas.
- Elementos visuales independientes.

Los detalles deben construirse artísticamente, evitando resolverlos mediante simples primitivas geométricas.

Quinta etapa: personaje terminado y animable

Separar la ilustración terminada de su estructura técnica de animación.

La estructura debe adaptarse al dibujo final.

El personaje debe conservar su identidad visual, proporciones, volumen y características artísticas durante las animaciones.

2. RESTRICCIÓN DE SIMPLIFICACIÓN GEOMÉTRICA

No utilizar primitivas geométricas como solución artística definitiva.

Las formas geométricas podrán utilizarse exclusivamente como estructuras auxiliares durante las primeras etapas de construcción.

Por ejemplo:

- Bloqueo inicial de proporciones.
- Organización anatómica.
- Definición preliminar de volúmenes.
- Construcción de estructuras auxiliares.

Sin embargo, estas formas deberán evolucionar hacia una representación artística compleja, orgánica y fiel a las referencias.

Evitar especialmente la construcción de personajes que parezcan ensamblados mediante círculos para las cabezas, rectángulos para los torsos y bloques para las extremidades.

La simplicidad visual no significa simplicidad anatómica.

Un personaje puede tener pocos píxeles y conservar una silueta elaborada, proporciones deliberadas, volúmenes reconocibles y detalles artísticos.

3. HERRAMIENTAS ESPECIALIZADAS DE PRODUCCIÓN GRÁFICA

Investigar, instalar e integrar las siguientes herramientas cuando su compatibilidad con la infraestructura existente haya sido comprobada.

No tratarlas como generadores de imágenes, sino como aplicaciones de producción gráfica que Claude debe poder controlar directamente.

3.1. Krita: pintura digital y construcción artística

Sitio oficial: https://krita.org/

Prioridad alta.

Utilizar Krita como herramienta especializada de pintura digital.

Capacidades que deben aprovecharse:

- Pinceles digitales.
- Capas independientes.
- Máscaras.
- Herramientas de selección.
- Pintura rasterizada.
- Herramientas vectoriales.
- Texturas.
- Modificación directa de dibujos.
- Gestión de documentos gráficos.

Investigar su API Python y las posibilidades de automatización mediante complementos y scripts.

Claude debe poder modificar documentos gráficos, trabajar sobre capas existentes y realizar correcciones localizadas.

No utilizar Krita como controlador principal de animaciones sin comprobar previamente las limitaciones de su API de scripting.

3.2. Blender: modelado, escultura y animación 3D

Sitio oficial: https://www.blender.org/

Prioridad alta.

Utilizar Blender para la construcción tridimensional de personajes y recursos.

Capacidades:

- Modelado poligonal.
- Escultura digital.
- Edición de mallas.
- Construcción anatómica.
- Materiales.
- Texturas.
- Iluminación.
- Armaduras.
- Pesos de deformación.
- Animación.
- Grease Pencil.
- Manipulación de geometría.

Utilizar su API Python para controlar escenas, objetos, geometría, materiales y estructuras de animación.

El modelado debe respetar la silueta y las proporciones de la referencia del usuario.

No utilizar modelos tridimensionales genéricos como sustitutos de la identidad visual del personaje.

3.3. Inkscape: siluetas, curvas y contornos

Sitio oficial: https://inkscape.org/

Prioridad alta.

Utilizar Inkscape para la construcción y modificación precisa de siluetas.

Capacidades:

- Curvas Bézier.
- Edición de nodos.
- Trayectorias SVG.
- Contornos.
- Formas vectoriales.
- Modificación de curvas.
- Construcción de siluetas complejas.

Investigar las posibilidades de automatización mediante SVG, extensiones y herramientas de scripting.

Su función principal será permitir una construcción precisa y editable de contornos antes de trasladarlos a los sistemas de pintura y animación.

3.4. Aseprite: pixel art y animación de sprites

Sitio oficial: https://www.aseprite.org/

Herramienta especializada para producción de pixel art.

Capacidades:

- Edición de píxeles.
- Capas.
- Fotogramas.
- Animación.
- Hojas de sprites.
- Gestión de paletas.
- Edición de secuencias.
- Exportación.

Investigar su API de scripting Lua y sus herramientas de línea de comandos.

Permitir que Claude cree, modifique y exporte sprites y animaciones mediante automatización.

La herramienta debe conservar la coherencia artística y cromática entre fotogramas.

3.5. OpenToonz: dibujo y animación 2D

Sitio oficial: https://opentoonz.github.io/

Evaluar como herramienta complementaria para producción de animación 2D.

Capacidades:

- Dibujo.
- Secuencias de animación.
- Composición.
- Gestión de fotogramas.
- Capas.
- Herramientas de producción 2D.
- Automatización mediante ToonzScript.

Determinar si ofrece ventajas reales respecto a las herramientas de animación ya integradas.

No instalarlo si duplica innecesariamente funcionalidades existentes.

4. SISTEMA DE ANIMACIÓN 2D EN GODOT

Investigar y aprovechar las capacidades de Godot relacionadas con:

- Skeleton2D.
- Bone2D.
- Polygon2D.
- Deformación de polígonos.
- Vértices.
- Pesos de influencia.
- Articulaciones.
- Animación mediante huesos.

Utilizar la estructura de animación para deformar ilustraciones elaboradas.

La ilustración debe ser el resultado artístico y la estructura de huesos y mallas debe servir para animarla.

No simplificar el dibujo para facilitar la construcción del esqueleto.

Prestar especial atención a:

- Triangulación.
- Distribución de vértices.
- Pesos de influencia.
- Articulaciones.
- Conservación de la silueta.
- Prevención de deformaciones indeseadas.

El objetivo es que las animaciones conserven la identidad visual del personaje.

5. SEPARACIÓN ENTRE ARTE Y ESTRUCTURA TÉCNICA

Mantener independientes los siguientes componentes:

1. Silueta.
2. Estructura de volumen.
3. Ilustración artística.
4. Texturas y materiales.
5. Estructura de animación.
6. Configuración de exportación.

Una modificación en uno de estos componentes no debería obligar a reconstruir todos los demás.

Por ejemplo:

- Modificar una textura no debe exigir reconstruir el esqueleto.
- Corregir una articulación no debe exigir repintar el personaje.
- Modificar una curva anatómica no debe destruir los detalles artísticos.
- Modificar una animación no debe alterar permanentemente la ilustración original.

6. SISTEMA DE REFERENCIAS VISUALES

Permitir que el usuario proporcione diferentes referencias con funciones independientes.

Referencia de identidad y silueta

Determina la estructura y las características reconocibles del personaje.

Referencia anatómica

Determina las proporciones y características corporales.

Referencia de estilo artístico

Determina cómo debe representarse visualmente el personaje.

Referencia de materiales

Determina las superficies, texturas y características de los materiales.

Referencia de iluminación

Determina la dirección, intensidad y comportamiento de la iluminación.

Referencia de detalles

Determina elementos específicos como ojos, orejas, vestimenta, accesorios y expresiones.

No confundir las referencias entre sí.

La identidad y silueta deben conservarse independientemente del estilo artístico aplicado.

7. INSPECCIÓN Y CORRECCIÓN VISUAL

Claude debe disponer de medios para observar los resultados que está construyendo.

Establecer un ciclo de producción:

DIBUJAR → RENDERIZAR → INSPECCIONAR → COMPARAR → CORREGIR → VOLVER A RENDERIZAR → VERIFICAR.

Debe poder:

- Inspeccionar documentos gráficos.
- Examinar capas.
- Comprobar siluetas.
- Identificar errores anatómicos.
- Comparar referencias.
- Detectar deformaciones.
- Corregir trazos.
- Modificar estructuras.
- Comprobar los resultados nuevamente.

No considerar terminado un recurso únicamente porque el script haya finalizado correctamente.

La inspección debe incluir el resultado visual real.

8. INTEGRACIÓN Y AUTOMATIZACIÓN

Investigar las APIs, interfaces de scripting y sistemas de automatización de todas las herramientas.

Priorizar la comunicación directa entre Claude y las aplicaciones.

No depender exclusivamente de automatización de clics si existe una API más precisa.

Evaluar:

- API Python de Krita.
- API Python de Blender.
- Formato SVG y automatización de Inkscape.
- API Lua y línea de comandos de Aseprite.
- ToonzScript de OpenToonz.
- Herramientas de scripting de Godot.

La selección definitiva debe basarse en capacidades verificadas, no únicamente en la popularidad de las aplicaciones.

9. COMPATIBILIDAD, LICENCIAS Y MANTENIMIENTO

Antes de instalar cualquier herramienta:

1. Inspeccionar la infraestructura existente.
2. Identificar las herramientas ya disponibles.
3. Comprobar compatibilidad.
4. Revisar requisitos y dependencias.
5. Investigar licencias.
6. Comprobar posibilidades de automatización.
7. Evaluar costes.
8. Determinar si realmente aporta capacidades nuevas.

No duplicar herramientas innecesariamente.

No sustituir componentes funcionales sin una justificación técnica.

Mantener documentadas las integraciones y sus dependencias.

10. RESULTADO ESPERADO

El motor debe disponer de un sistema de producción gráfica capaz de:

- Interpretar referencias visuales.
- Construir siluetas fieles.
- Perfeccionar anatomía.
- Desarrollar profundidad.
- Pintar directamente sobre documentos gráficos.
- Trabajar mediante capas.
- Construir texturas y materiales.
- Crear personajes elaborados.
- Preparar estructuras de animación.
- Animar ilustraciones sin destruir su identidad.
- Construir modelos 3D respetando las referencias.
- Inspeccionar y corregir visualmente los resultados.

La prioridad es conseguir fidelidad visual, control artístico, editabilidad, automatización y consistencia.

El sistema debe aprender a construir dibujos elaborados, no limitarse a ensamblar figuras geométricas.

11. INSTRUCCIÓN DE IMPLEMENTACIÓN

No interrumpir ni reemplazar innecesariamente el procedimiento actual del motor.

Primero realizar una auditoría de las capacidades existentes y determinar qué componentes necesitan ampliación.

Posteriormente, presentar e implementar las integraciones compatibles.

Cada herramienta incorporada debe someterse a pruebas individuales de instalación, automatización, inspección y modificación de recursos.

No declarar una integración funcional sin haber comprobado sus operaciones reales.

Conservar los componentes existentes que ya funcionan y documentar todas las modificaciones realizadas.
