document:
REVISIÓN DEL SISTEMA DE CONSTRUCCIÓN ARTÍSTICA, SILUETAS Y PRODUCCIÓN DE PERSONAJES

OBJETIVO PRINCIPAL

Modificar y perfeccionar el procedimiento de creación de personajes y elementos visuales del motor.

El sistema no debe depender de primitivas geométricas como método de construcción artística definitiva.

Las formas geométricas pueden utilizarse como estructuras iniciales, referencias de proporciones y herramientas de organización. Sin embargo, deben evolucionar hacia una construcción visual compleja, orgánica y fiel a las referencias proporcionadas.

La geometría es el punto de partida técnico, nunca el resultado artístico obligatorio.

1. SISTEMA DE SILUETAS

La construcción de personajes debe comenzar utilizando la referencia visual proporcionada por el usuario.

El procedimiento será:

1. Analizar la silueta original.
2. Identificar sus proporciones, contornos y características distintivas.
3. Construir una representación inicial.
4. Perfeccionar progresivamente el contorno hasta aproximarse con la mayor fidelidad posible a la silueta de referencia.
5. Conservar las características anatómicas y estilísticas que identifican al personaje.

No sustituir siluetas complejas por composiciones genéricas de círculos, cuadrados y rectángulos.

Las primitivas geométricas solamente podrán utilizarse como estructuras auxiliares durante el desarrollo inicial.

2. CONSTRUCCIÓN DE PROFUNDIDAD Y VOLUMEN

Una vez establecida la silueta, desarrollar su estructura interna.

Identificar:

- Volumen de la cabeza.
- Profundidad facial.
- Cuencas y posición de los ojos.
- Orejas y estructuras externas.
- Articulaciones.
- Volumen del torso.
- Extremidades.
- Diferencias de profundidad entre las distintas partes del cuerpo.

La geometría deberá adaptarse a la anatomía y al diseño del personaje, no imponerle una anatomía genérica.

Utilizar mallas, polígonos, vértices y estructuras auxiliares cuando sean necesarios para conseguir deformaciones correctas.

3. SISTEMA DE PINTURA ARTÍSTICA

Una vez establecidas la silueta y la profundidad, comenzar la construcción artística.

El procedimiento debe permitir trabajar directamente sobre las superficies y representaciones visuales mediante herramientas de dibujo y pintura.

Incorporar:

- Capas independientes.
- Pinceles y herramientas de pintura.
- Máscaras.
- Curvas y contornos editables.
- Texturas.
- Iluminación.
- Sombras artísticas.
- Detalles anatómicos.
- Materiales.
- Variaciones de color.
- Elementos visuales independientes.

Los ojos, orejas, orificios, pliegues, expresiones y demás características deben desarrollarse artísticamente.

No resolver estos elementos mediante simples primitivas geométricas.

El objetivo es que el personaje conserve una identidad visual propia y una apariencia coherente con las referencias proporcionadas.

4. SEPARACIÓN ENTRE ARTE Y ESTRUCTURA DE ANIMACIÓN

Separar la ilustración terminada de la estructura técnica utilizada para animarla.

La estructura de animación debe adaptarse al dibujo final.

No simplificar el dibujo para facilitar la construcción del esqueleto.

Utilizar las herramientas de deformación, mallas, pesos y articulaciones disponibles para conseguir movimientos naturales.

Evitar deformaciones que destruyan la silueta, el volumen o los detalles del personaje.

El arte final debe conservar su identidad durante las animaciones.

5. SISTEMA DE REFERENCIAS

Permitir que el usuario proporcione referencias con funciones diferentes:

- Referencia de identidad y silueta.
- Referencia anatómica.
- Referencia de proporciones.
- Referencia de estilo artístico.
- Referencia de materiales.
- Referencia de iluminación.
- Referencia de texturas.

No confundir estas referencias entre sí.

La silueta determina la construcción y la identidad del personaje.

La referencia artística determina cómo debe representarse visualmente.

El resultado debe combinar ambas sin sustituir una por otra.

6. INSPECCIÓN Y CORRECCIÓN VISUAL

El sistema debe permitir que Claude inspeccione el trabajo que está realizando.

Establecer un procedimiento iterativo:

DIBUJAR → RENDERIZAR → INSPECCIONAR → COMPARAR → CORREGIR → VERIFICAR.

Claude debe poder identificar diferencias entre el resultado actual y las referencias originales.

Cuando encuentre problemas, deberá modificar las partes correspondientes sin reconstruir innecesariamente todo el personaje.

No considerar terminado un recurso únicamente porque el procedimiento de generación haya finalizado correctamente.

7. RESTRICCIÓN DE SIMPLIFICACIÓN GEOMÉTRICA

No utilizar la construcción geométrica simplificada como solución artística predeterminada.

Las primitivas podrán emplearse para:

- Bloqueo inicial de proporciones.
- Organización anatómica.
- Construcción de estructuras auxiliares.
- Definición inicial de volúmenes.

Pero deberán evolucionar hacia una representación artística elaborada.

Un personaje no debe parecer construido con círculos y rectángulos simplemente porque su producción sea automatizada.

8. INTEGRACIÓN CON LAS HERRAMIENTAS

Investigar e integrar herramientas especializadas que permitan trabajar directamente sobre documentos gráficos.

Evaluar especialmente:

- Krita para pintura digital y gestión de capas.
- Inkscape para siluetas, curvas y contornos vectoriales.
- Aseprite para pixel art y animación de sprites.
- Blender para modelado, escultura, materiales y animación 3D.
- Godot para deformación, animación e integración de recursos 2D.

Utilizar APIs, sistemas de scripting y automatización directa siempre que sea posible.

No sustituir estas capacidades por generación convencional de imágenes mediante prompts.

9. COMPATIBILIDAD Y CONSERVACIÓN

Antes de modificar la infraestructura:

1. Inspeccionar las herramientas existentes.
2. Identificar las capacidades que ya están implementadas.
3. Evitar duplicar sistemas.
4. Comprobar compatibilidad con Godot.
5. Evaluar dependencias, licencias y costes.
6. Probar cada integración individualmente.
7. Conservar los componentes que ya funcionan.

No eliminar ni reemplazar herramientas funcionales sin justificar técnicamente la modificación.

RESULTADO ESPERADO

Un sistema de producción visual capaz de construir personajes a partir de referencias, perfeccionar sus siluetas, desarrollar profundidad, aplicar un estilo artístico completo y preparar los recursos para animación.

La prioridad es conseguir fidelidad visual, control artístico, editabilidad y consistencia.

El sistema debe aprender a construir dibujos elaborados, no limitarse a ensamblar figuras geométricas.
