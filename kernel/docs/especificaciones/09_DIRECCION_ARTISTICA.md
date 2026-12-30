document:
================================================================================
GUÍA MAESTRA DE DIRECCIÓN ARTÍSTICA Y REALISMO EN TIEMPO REAL PROMPTS
TÉCNICOS PARA CLAUDE / THREE.JS / WEBGL / GODOT 4
================================================================================

OBJETIVO

Esta guía sirve para dirigir a una IA de programación para que produzca
escenas y videojuegos visualmente ricos, coherentes y expresivos sin
depender de fuerza bruta de renderizado. Prioriza composición, silueta,
geometría bien diseñada, materiales PBR, iluminación, capas, animación,
expresividad, humedad, atmósfera, física estable y validación visual.

La referencia de calidad es una presentación de videojuego moderno de
alto nivel, con objetivos visuales comparables en intención a una
producción como Resident Evil Requiem: materiales creíbles, iluminación
con profundidad, personajes expresivos, animaciones con peso, entornos
densos y una dirección artística consistente. NO significa copiar sus
recursos, personajes ni escenas.

IMPORTANTE: las palabras clave no producen calidad por sí solas. Cada
técnica debe conectarse a una necesidad visual concreta, implementarse
en el motor real del proyecto y verificarse en ejecución. No añadir
efectos por acumular nombres.

================================================================================
0. REGLAS DE ORO PARA CLAUDE
================================================================================

0.1. Inspeccionar antes de modificar - Identificar motor, versión,
lenguaje, renderer, resolución objetivo y plataforma. - Leer la
estructura del proyecto, escenas, materiales, shaders, scripts y
assets. - Detectar qué sistemas ya existen antes de crear otros
nuevos. - No asumir que una API de Three.js existe en Godot ni que una
función de Godot existe en WebGL. Usar la API correspondiente a la
versión detectada. - No reemplazar recursos funcionales por primitivas
temporales salvo para un blockout explícito y limitado.

0.2. Trabajar por capas, no con una reescritura gigantesca Orden
recomendado: A. Diagnóstico visual y técnico. B. Siluetas, proporciones
y composición. C. Terreno y arquitectura. D. Materiales y variación de
superficies. E. Iluminación y atmósfera. F. Animación corporal y facial.
G. Física, interacción y efectos ambientales. H. Optimización y pruebas.
Cada etapa debe dejar una versión ejecutable y comprobable.

0.3. No confundir detalle con ruido - El detalle debe reforzar forma,
escala, material, uso o historia del objeto. - Evitar ruido procedural
uniforme aplicado a todo. - No cubrir una silueta deficiente con
texturas, partículas o Bloom. - No añadir geometría microscópica donde
un normal map, roughness map o decal consiga el mismo resultado. -
Reservar geometría real para la silueta, los contornos y los cambios de
forma que alteran la sombra o el perfil del objeto.

0.4. Prohibición de soluciones visuales falsas No entregar como
terminado: - Árboles hechos con un cilindro y una esfera. - Rocas con
esferas escaladas idénticas. - Personajes construidos con cajas,
cápsulas y esferas visibles como piezas. - Terrenos completamente planos
con una textura repetida. - Agua como un plano azul con transparencia. -
Materiales con un único color uniforme y brillo genérico. - Animaciones
que solo trasladan o rotan el modelo completo. - Caras inmóviles sin
mirada, parpadeo ni movimiento facial. - Sombras ausentes, excesivamente
duras o desconectadas del objeto. - Niebla que solo pinta el fondo de
gris. Estas soluciones solo pueden usarse como blockout temporal, nunca
como arte final.

0.5. Implementación real y verificación Para cada mejora: 1. Explicar
qué problema visual corrige. 2. Identificar el sistema, archivo, escena
o material que debe cambiar. 3. Implementar la solución real, no una
simulación descrita en comentarios. 4. Ejecutar el proyecto o la escena
de prueba. 5. Capturar una imagen desde una cámara representativa. 6.
Comparar con los criterios de aceptación. 7. Corregir artefactos antes
de continuar. No afirmar que algo funciona si no se ejecutó o no se pudo
comprobar.

0.6. Respetar rendimiento y presupuesto - Medir antes de optimizar a
ciegas. - Usar LOD, instancing, batching, mipmaps, culling y resolución
escalonada. - Priorizar mejoras perceptuales por coste: silueta,
composición, materiales, iluminación bien colocada y animación
convincente. - No activar todas las sombras dinámicas, reflejos de
pantalla, volumetría y partículas en máxima calidad por defecto. - Crear
perfiles LOW / MEDIUM / HIGH / ULTRA con degradación controlada. -
Mantener una ruta visual aceptable incluso cuando falten efectos
avanzados.

================================================================================ 1.
PALABRAS CLAVE ORIGINALES DE LOS VIDEOS SE CONSERVAN TODAS LAS CLAVES DE
LA PARTE 1 DEL DOCUMENTO ORIGINAL
================================================================================

1.1. VIDEO 1: NIEVE, TERRENO Y MOVIMIENTO

01_Depth_Map Depth Map (Mapa de profundidad): “Bank deep snow along the
pass”. Usar un mapa de profundidad, height map o máscara de elevación
para determinar dónde se acumula la nieve. La nieve debe responder a la
forma del terreno: depresiones, bordes, zonas protegidas del viento y
pendientes. No aplicar una capa blanca uniforme. Combinar altura,
pendiente, orientación y ruido de baja frecuencia para controlar la
acumulación.

02_Walk_Cycle Walk Cycle (Ciclo de caminata): “Lift one hoof at a time”.
Crear ciclos de locomoción con fases de apoyo, transferencia de peso,
elevación, avance y contacto. Las extremidades no deben moverse todas a
la vez ni deslizarse por el suelo. Sincronizar el ciclo con la velocidad
real del personaje y corregir el contacto de los pies o pezuñas con IK
cuando sea posible.

03_Terrain_Deformation Terrain Deformation (Deformación del terreno):
“Press deep tracks into the snow”. Permitir que las pisadas modifiquen
una representación del terreno o una máscara de deformación. La
profundidad debe depender del peso, tamaño de la extremidad, velocidad y
material. Para ahorrar rendimiento, utilizar una máscara dinámica,
height texture o decal en vez de reconstruir toda la malla por cada
pisada.

04_Displacement Displacement (Desplazamiento): “Raise a rim around each
print”. Crear un borde de nieve desplazada alrededor de la huella. Puede
implementarse con desplazamiento real de vértices si la malla tiene
densidad suficiente, o mediante height map/parallax/decal si el cambio
de silueta no es importante. Evitar bordes perfectamente circulares y
repetidos: variar orientación, tamaño, profundidad y fragmentación.

05_Particle_Bursts Particle Bursts (Ráfagas de partículas): “Kick loose
powder into the air”. Emitir partículas pequeñas al contacto de pies,
ruedas u objetos con nieve, polvo, arena o tierra. La dirección inicial
debe seguir la fuerza del impacto; la gravedad, resistencia del aire y
velocidad inicial deben controlar la caída. Usar partículas con tamaños,
opacidades y velocidades variadas, sin convertir cada paso en una
explosión exagerada.

06_Asset_Swap Asset Swap (Intercambio de modelos): “Replace the horse,
rider and trees”. Sustituir blockouts por modelos finales con topología,
silueta, materiales y articulaciones correctos. Mantener pivotes,
escala, orientación, jerarquía, nombres de nodos y puntos de anclaje
compatibles con la lógica existente. Un asset final no debe ser solo un
modelo más denso: debe mejorar la forma, el perfil, la articulación y la
lectura visual.

07_Volumetric_Fog Volumetric Fog (Niebla volumétrica): “Separate the
distant peaks”. Crear profundidad atmosférica mediante dispersión de luz
y atenuación por distancia. Las montañas lejanas deben perder contraste
y saturación gradualmente, no desaparecer detrás de una pared gris
uniforme. Ajustar densidad, altura, color, anisotropía y distribución
según el clima y la hora del día.

08_Dynamic_Lighting Dynamic Lighting (Iluminación dinámica): “Let the
lantern light the snow”. Las luces móviles deben afectar de manera
coherente a superficies cercanas. Una linterna debe iluminar el suelo,
los objetos y la niebla dentro de su alcance. Controlar atenuación,
cono, temperatura de color, sombras y exposición. Evitar que la luz
parezca una mancha circular pegada a la pantalla.

1.2. VIDEO 2: BARCO, AGUA Y FARO

01_Olas_Procedurales Olas Procedurales (Procedural Waves): “El mar se
mueve solo, con matemáticas”. Usar funciones como Gerstner Waves, ruido
animado o combinación de ondas para generar desplazamiento de
superficie. Variar longitud, amplitud, dirección y velocidad. La
superficie debe reaccionar a viento y escala del entorno. Añadir
normales animadas para detalle fino, sin depender de una malla
excesivamente densa.

02_Texturas_PBR Texturas PBR (Physically Based Rendering): “Aparecen la
madera, el óxido y la pintura gastada”. Construir materiales con
Albedo/Base Color, Normal, Roughness y Metallic, además de AO cuando
corresponda. La madera no debe comportarse como metal; el óxido debe ser
rugoso y no metálico en la mayoría de sus zonas; la pintura debe mostrar
variaciones de desgaste, capas y bordes expuestos. Mantener valores
físicamente plausibles y coherencia entre materiales.

03_Reflejos Reflejos (Reflections): “Y el agua deja de parecer
plástico”. Usar reflejos de entorno, probes, SSR o técnicas disponibles
en el renderer. La calidad del reflejo debe corresponder a roughness,
normal de superficie, distancia y ángulo de visión. El agua necesita
reflejos variables y distorsionados por las ondas, no una imagen
especular perfecta en toda la superficie.

04_Luces_con_Brillo Luces con Brillo (Emissive / Bloom): “Se encienden
el barco, el puerto y el faro”. Separar emisión del material e
iluminación real. Un material emisivo puede verse brillante sin iluminar
automáticamente todo el entorno. Añadir luces reales o iluminación
indirecta cuando se necesite que el faro ilumine niebla, barco o
superficies cercanas. Aplicar Bloom con umbral y radio controlados, sin
halos gigantes que oculten detalles.

05_Luz_Volumetrica Luz Volumétrica (Volumetric Lighting / God Rays): “Y
el haz corta la niebla”. Hacer visible el recorrido de la luz mediante
dispersión en niebla, shafts o efectos screen-space. Los haces deben
depender de la fuente, la densidad del medio y la oclusión. No dibujar
conos luminosos opacos sin interacción con el ambiente.

06_Correccion_de_Color Corrección de Color (Color Grading / Tone
Mapping): “Para que parezca una película”. Ajustar exposición, balance
de blancos, contraste, saturación, curvas y tone mapping. Mantener
detalle en altas luces y sombras. La corrección debe unificar la escena,
no esconder errores de iluminación ni volver todo naranja/azul.

================================================================================
2. GEOMETRÍA, SILUETAS Y DISEÑO DE FORMAS ORGÁNICAS
================================================================================

2.1. Silhouette-First Modeling (Modelado basado en silueta) Diseñar
primero el contorno reconocible del objeto visto desde las cámaras
reales del juego. Comprobarlo en negro sólido contra un fondo claro. Si
el personaje, árbol, roca o edificio no se reconoce por su perfil,
agregar detalles internos no solucionará el problema.

Aplicación: - Definir proporciones, masas principales, asimetrías y
puntos de lectura. - Comparar silueta frontal, lateral y tres cuartos. -
Evitar contornos genéricos y repetición de formas. - Reservar detalles
pequeños para después de resolver la forma grande.

2.2. Primary / Secondary / Tertiary Forms Separar el diseño en tres
escalas: - Primary forms: masas grandes que definen identidad y
volumen. - Secondary forms: piezas estructurales, pliegues, ramas,
placas, ropa y capas. - Tertiary forms: costuras, grietas, poros,
arañazos, hojas, remaches y microdetalle. No comenzar por el
microdetalle. La lectura debe funcionar a distancia.

2.3. Organic Topology y Edge Flow Usar topología que siga la anatomía,
pliegues y deformaciones esperadas. En personajes, colocar loops
alrededor de ojos, boca, hombros, codos, rodillas y articulaciones.
Evitar triángulos largos y polos mal ubicados en zonas de deformación.
En objetos rígidos, mantener topología limpia y biseles donde la luz
necesite definir el borde.

2.4. Subdivision Surface / Bevel / Weighted Normals - Subdivision
Surface: suaviza una malla cuando la topología está preparada. - Beveled
Edges: biseles para capturar reflejos y evitar aristas artificiales. -
Weighted Normals: conservar caras planas con sombreado controlado en
piezas mecánicas o arquitectónicas. No aplicar subdivisión
indiscriminadamente: puede redondear demasiado la forma, aumentar
polígonos y deformar detalles.

2.5. Curvas y perfiles - CatmullRomCurve3 + TubeGeometry: cables,
cuerdas, raíces, ramas, venas estructurales, mangueras y elementos
curvos. - LatheGeometry: objetos de revolución con perfil variable, como
recipientes, faroles, columnas torneadas y piezas simétricas. -
ExtrudeGeometry: perfiles 2D con profundidad, molduras, marcos y formas
complejas. No usarla como sustituto universal de modelado orgánico. -
Sweep / Bezier Curves: elementos que siguen trayectorias curvas. La
curva debe tener grosor y variación adecuados; evitar tubos
perfectamente uniformes para elementos naturales.

2.6. Vertex Displacement y Procedural Mesh Deformation Modificar
vértices mediante funciones de ruido, máscaras y restricciones. Usarlo
para terreno, rocas, nieve, superficies blandas y deformaciones
controladas. La deformación debe preservar volumen aproximado y no
producir ruido de alta frecuencia en toda la superficie.

2.7. Composite Hierarchical Rigs (Articulated Joints) Construir
personajes como jerarquías articuladas: pelvis, abdomen, pecho,
clavículas, hombros, brazos, antebrazos, manos, muslos, piernas, pies,
cuello y cabeza. Cada parte debe tener pivotes colocados en
articulaciones reales. No resolver el cuerpo con una sola caja ni con
piezas flotantes sin continuidad. La malla final debe ocultar uniones y
mantener continuidad anatómica.

2.8. Negative Space y Silhouette Breakup Diseñar huecos y separaciones
legibles entre brazos y torso, piernas, ramas, barandillas y elementos
superpuestos. Romper simetrías y contornos repetidos. Los huecos ayudan
a reconocer la pose y evitan que todo se fusione en una masa.

2.9. Tree Architecture: árboles no geométricos No construir árboles como
cilindro + esfera. Usar: - Tronco con taper, curvatura y sección
irregular. - Ramificación jerárquica con variación de ángulos y
grosores. - Branch hierarchy y branching grammar. - Canopy clusters con
huecos y profundidad, no una esfera verde. - Variación de hojas por
orientación, escala, densidad y color. - Silhouette breakup en la
copa. - Wind vertex animation con fases distintas por rama. - LOD por
distancia: geometría completa cerca, impostor o billboards de calidad a
distancia, manteniendo una silueta reconocible. Evitar que todos los
árboles compartan la misma semilla, altura, forma y rotación.

2.10. Terrain Macro / Meso / Micro Detail - Macro: colinas, valles,
crestas, pendientes y grandes depresiones. - Meso: rocas, surcos,
raíces, bancos de nieve, barrancos y acumulaciones. - Micro: grano,
pequeñas piedras, barro, hojas, grietas y variación de roughness. Usar
height maps, máscaras de pendiente, splat maps y decals. No confiar en
una textura repetida sobre un plano para simular un paisaje completo.

2.11. Anti-Geometría Básica: reglas obligatorias - No primitive
placeholders como resultado final. - No BoxGeometry, SphereGeometry o
CylinderGeometry visibles como cuerpo final de personajes, árboles,
rocas o arquitectura orgánica. - Las primitivas pueden servir para
blockout, colisiones, prototipos o elementos deliberadamente simples,
siempre que se sustituyan o se oculten antes de la versión final. -
Preferir mallas diseñadas, modelos glTF/GLB, curvas, perfiles,
subdivisión controlada, desplazamiento de vértices y composición de
piezas con continuidad. - No aumentar polígonos sin mejorar silueta,
deformación o sombras.

================================================================================
3. MATERIALES, TEXTURAS Y MICRODETALLE PBR
================================================================================

3.1. PBR Material Workflow Cada material debe describir cómo interactúa
con la luz. No asignar un color plano y un brillo genérico a todos los
objetos.

Mapas principales: - Albedo / Base Color: color propio sin iluminación
horneada. - Normal Map: microrelieve que modifica la respuesta de luz,
no la silueta. - Roughness Map: distribución de rugosidad. - Metallic
Map: zonas metálicas reales, no “brillo” genérico. - Ambient Occlusion
Map: cavidades y contactos previamente calculados. - Height /
Displacement Map: relieve o desplazamiento cuando el coste lo permite. -
Opacity / Alpha Map: recortes y transparencias. - Emissive Map: zonas
que emiten luz. - ORM / RMA Packing: empaquetar Occlusion, Roughness y
Metallic en canales separados de una textura para ahorrar memoria y
llamadas.

3.2. Normal_Mapping Normal Maps / Bump Mapping: Simula micro-relieves,
grietas, remaches y vetas en la superficie manipulando cómo rebota la
luz, sin añadir geometría. Usar tangent-space normal maps con
orientación correcta. Verificar convención OpenGL/DirectX, canal verde y
espacio tangente. No usar un normal map fuerte para fingir una forma
grande.

3.3. Roughness_and_Metalness_Maps Roughness & Metalness Maps: Definir
variación local de rugosidad y metalicidad. La madera seca, el cuero, la
tela, el barro y la piedra suelen ser dieléctricos; el metal expuesto sí
usa metalness. El óxido no debe tratarse automáticamente como metal
pulido. Añadir variación por desgaste, humedad, polvo y uso.

3.4. Ambient_Occlusion_AO Ambient Occlusion (SSAO / Contact Shadows):
reforzar contactos y cavidades. Usar AO con moderación: no pintar todas
las esquinas de negro. AO no sustituye sombras directas ni iluminación
global. Combinar AO de textura, SSAO o GTAO solo cuando el renderer lo
soporte y el coste sea razonable.

3.5. Procedural_Noise_Shaders Simplex / Perlin / FBM Noise (Fractal
Brownian Motion): generar variación orgánica de color, roughness, altura
y máscaras. Combinar frecuencias: baja para grandes manchas, media para
desgaste y alta para microdetalle. Evitar ruido uniforme en todos los
materiales. Cada material necesita escala, frecuencia y distribución
propias.

3.6. ACES_Filmic_Tone_Mapping ACES Filmic Tone Mapping: compresión de
rango dinámico para controlar altas luces y obtener una respuesta
cinematográfica. Ajustar exposición y espacio de color junto con el tone
mapping. No es un filtro mágico ni siempre el look correcto: validar
tonos de piel, blancos, negros y colores saturados.

3.7. Rim_Lighting_Fresnel Fresnel Effect / Rim Lighting: controlar
reflexión o iluminación en ángulos rasantes. Usar con sutileza para
separar siluetas, destacar bordes húmedos o mostrar material. No poner
un contorno luminoso uniforme en todos los objetos.

3.8. Triplanar_Mapping Triplanar Mapping: proyectar texturas desde los
ejes X, Y y Z y mezclarlas según la normal de superficie. Útil en rocas,
acantilados, terreno y superficies sin UV limpio. Ajustar escala mundial
y transiciones para evitar costuras o patrones demasiado evidentes.

3.9. Hemisphere_Lighting Hemisphere Light (Sky/Ground Ambient): iluminar
con gradación entre color del cielo y color del suelo. Aporta rebote
ambiental con coste relativamente bajo. No sustituye una iluminación
indirecta completa, pero evita un relleno gris uniforme y ayuda a
separar superficies orientadas hacia arriba y abajo.

3.10. Detail Normal Blending Mezclar normal maps de escala grande y
pequeña con métodos adecuados, como RNM (Reoriented Normal Mapping)
cuando corresponda. Evitar sumar normales de forma incorrecta, porque
puede aplanar o distorsionar la respuesta lumínica.

3.11. Texture Layering y Material Blending Combinar capas de material
mediante máscaras: - Base material. - Suciedad acumulada en cavidades y
zonas protegidas. - Desgaste en bordes expuestos. - Humedad en zonas
bajas y superficies expuestas a lluvia. - Polvo en superficies
horizontales. - Musgo o vegetación en zonas húmedas y orientadas
adecuadamente. Las máscaras deben derivarse de altura, pendiente,
curvatura, orientación, posición, exposición al clima y uso. Evitar
mezclas aleatorias sin lógica.

3.12. Decals y Surface Detail Usar decals para barro, sangre ficticia no
gráfica, manchas, carteles, grietas, marcas de uso, charcos y suciedad
localizada. Controlar proyección, profundidad, normal bias y orden de
renderizado para evitar z-fighting. No repetir el mismo decal de forma
visible.

3.13. Texel Density, UV Layout y Mipmapping Mantener densidad de texel
coherente entre assets. Evitar UVs estiradas, islas superpuestas no
intencionales y costuras en zonas visibles. Generar mipmaps, filtrado
anisotrópico y compresión apropiada. Revisar materiales desde cerca,
distancia media y lejos.

3.14. Edge Wear y Curvature Masks Usar curvatura y orientación para
generar desgaste selectivo en bordes, cavidades y superficies expuestas.
El desgaste debe corresponder al uso y al material. No delinear todos
los bordes con una línea clara: eso produce aspecto de juguete o modelo
artificial.

3.15. Subsurface Scattering (SSS) Simular dispersión de luz bajo
superficies translúcidas como piel, orejas, hojas y cera. Usar solo
donde aporte; no aplicar SSS a todo el personaje. Ajustar radio, color y
escala a la unidad real del proyecto. Si no existe soporte nativo,
considerar una aproximación económica con perfiles de luz o shader
controlado, sin fingir que es SSS físico completo.

3.16. Anisotropic / Clearcoat / Sheen - Anisotropy: reflejos
direccionales en metal cepillado, cabello o fibras. - Clearcoat: capa
transparente sobre pintura barnizada o superficies lacadas. - Sheen:
respuesta de tejidos y fibras en ángulos rasantes. - IOR: índice de
refracción para dieléctricos y materiales transparentes. No activar
estos parámetros sin razón material.

================================================================================
4. ILUMINACIÓN, SOMBRAS Y ATMÓSFERA
================================================================================

4.1. Layered Lighting Construir iluminación con funciones
diferenciadas: - Key Light: luz principal que define volumen. - Fill
Light: relleno controlado para recuperar información. - Rim / Back
Light: separación de silueta cuando la escena lo necesita. - Bounce
Light: rebote de superficies y ambiente. - Practical Lights: fuentes
visibles dentro del mundo, como lámparas y faroles. Evitar iluminar todo
por igual. La dirección y contraste de luz deben guiar la mirada del
jugador.

4.2. High Dynamic Range (HDR) y Exposure Trabajar con rango dinámico
suficiente antes de aplicar tone mapping. Ajustar exposición para
conservar detalle en altas luces y sombras. Evitar blancos recortados,
negros sin información y cambios bruscos de exposición.

4.3. Image-Based Lighting (IBL) y Environment Maps Usar mapas de entorno
HDR/EXR o cubemaps para reflejos y luz ambiental. Generar prefiltering /
mipmaps de entorno (por ejemplo PMREM en Three.js) para que la rugosidad
produzca reflejos borrosos correctos. Un environment map no reemplaza
todas las luces locales.

4.4. Shadow Mapping y Contact Shadows Configurar sombras con: -
Resolución adecuada al tamaño de la escena. - Bias y normal bias
ajustados para evitar acne y peter-panning. - Cascaded Shadow Maps (CSM)
para grandes distancias cuando esté disponible. - Contact shadows para
reforzar el apoyo cercano. - Filtrado suave apropiado al estilo y al
coste. No fijar siempre 2048x2048: la resolución depende de cobertura,
distancia y presupuesto. Evitar sombras demasiado negras o
desconectadas.

4.5. Screen-Space Ambient Occlusion / GTAO SSAO o GTAO para contactos y
cavidades visibles en pantalla. Ajustar radio y intensidad para no
oscurecer juntas, rostros y vegetación de forma exagerada. El efecto
screen-space puede fallar en bordes de pantalla y no conoce geometría
oculta. Complementar con iluminación y AO horneado cuando proceda.

4.6. Global Illumination (GI) Preferir GI horneada, probes, SDFGI, Voxel
GI o soluciones equivalentes según motor y plataforma. GI aporta rebotes
de color y evita que los objetos parezcan pegados sobre un fondo negro.
Usar una solución proporcional al tamaño del proyecto y hardware
objetivo.

4.7. Volumetric Fog y Height Fog La niebla debe tener profundidad, capas
y variación espacial. Combinar: - Densidad por altura. - Atenuación por
distancia. - Color según cielo, hora y clima. - Dispersión anisotrópica
para fuentes visibles. - Variación sutil por zonas. Evitar niebla
homogénea que borra todo el escenario.

4.8. Light Shafts / God Rays Crear haces visibles solo cuando hay una
fuente intensa y un medio que disperse la luz. Controlar oclusión,
intensidad, longitud y estabilidad temporal. Evitar conos sólidos y
rayos permanentes sin relación con la cámara o el entorno.

4.9. Bloom y Emissive Separar emisión de bloom. Usar threshold,
intensidad y radio moderados. Las fuentes de luz no deben perder forma
por halos excesivos. El Bloom no debe reemplazar iluminación ni elevar
el brillo de toda la imagen.

4.10. Color Management / Color Grading Aplicar corrección final con
balance de blancos, exposición, contraste, curvas, saturación selectiva
y tone mapping. Mantener una paleta consistente entre escenas. No usar
una LUT fuerte para disimular materiales incorrectos.

4.11. Anti-Flicker y Temporal Stability Evitar sombras que parpadean,
reflejos que saltan, ruido temporal y partículas inestables. Usar
filtros temporales solo si el renderer los soporta bien. Comprobar
movimiento de cámara, no solo imágenes quietas.

================================================================================
5. TERRENO, VEGETACIÓN Y ENTORNOS CON PROFUNDIDAD
================================================================================

5.1. Terrain Heightfield + Mesh Detail Combinar heightfield para grandes
formas con mallas independientes para acantilados, rocas, raíces,
salientes y elementos que sobresalen del terreno. El terreno no debe ser
un plano con textura. Debe tener cambios de pendiente, depresiones,
crestas y líneas de lectura.

5.2. Slope / Height / Curvature Masks Generar máscaras de material
según: - Altura sobre el nivel de referencia. - Pendiente y
orientación. - Curvatura convexa o cóncava. - Humedad y exposición. -
Proximidad a agua, caminos y vegetación. Ejemplo: roca expuesta en
pendientes pronunciadas; sedimento en zonas bajas; nieve en zonas
protegidas; musgo en superficies húmedas y sombreadas.

5.3. Splat Mapping Mezclar varias capas de terreno mediante mapas de
peso. Usar transiciones irregulares y escalas distintas. Evitar franjas
limpias y patrones repetidos. Las transiciones deben seguir la
geografía.

5.4. Ground Cover y Scatter Distribuir piedras, hojas, ramas, hierba y
restos con reglas de densidad, pendiente, altura, exclusión y
agrupación. Usar instancing cuando sea apropiado. No distribuir objetos
a intervalos idénticos ni con rotación uniforme.

5.5. Vegetation Wind Animation Animar tronco, ramas y hojas con fases y
amplitudes distintas. La base del árbol debe moverse poco; ramas finas y
hojas más. El viento debe tener dirección, intensidad y variación
temporal coherentes. Evitar que toda la vegetación oscile sincronizada
como una sola pieza.

5.6. Parallax Occlusion Mapping (POM) Simular profundidad aparente en
superficies con height maps. Útil para ladrillo, roca o suelo observado
de cerca. Coste mayor que normal mapping y problemas en ángulos
extremos; usar solo en superficies cercanas y compatibles.

5.7. LOD, HLOD e Impostors - LOD0: detalle completo cerca de cámara. -
LOD1/LOD2: simplificación progresiva. - HLOD: agrupar conjuntos
lejanos. - Impostors / billboards: representación 2D de objetos lejanos.
Mantener transiciones discretas o cross-fade para evitar saltos
visibles. La silueta lejana sigue siendo prioritaria.

5.8. Occlusion Culling y Frustum Culling No dibujar lo que no puede
verse. Separar el entorno en sectores y usar occlusion culling cuando la
escena lo justifique. Evitar objetos gigantes que impidan un culling
eficiente.

================================================================================
6. AGUA, HUMEDAD, LLUVIA Y SUPERFICIES MOJADAS
================================================================================

6.1. Wetness Mask Crear una máscara de humedad independiente del color
base. Controlar humedad por lluvia, proximidad al agua, altura,
pendiente, exposición y tiempo de secado. La humedad no debe activarse
igual en todas las superficies.

6.2. Wetness Response Cuando una superficie se moja: - Reducir roughness
según el material. - Intensificar reflejos especulares de forma
plausible. - Oscurecer ligeramente ciertos materiales por absorción de
agua. - Aumentar la continuidad de la película de agua en zonas
adecuadas. - Crear acumulaciones en depresiones y zonas bajas. No
convertir todo en espejo. La tela, madera, piedra, metal y tierra
reaccionan de forma distinta al agua.

6.3. Puddles / Charcos Detectar zonas cóncavas o de baja altura mediante
height/normal masks. Crear charcos localizados con profundidad aparente,
borde irregular, reflejos y pequeñas ondas. Evitar círculos perfectos
colocados aleatoriamente.

6.4. Rain Ripples Generar ondas concéntricas en puntos de impacto con
variación de tamaño, velocidad y amplitud. Usar normal maps animados,
decals o partículas según distancia y presupuesto. No simular cada gota
individual de forma costosa.

6.5. Water Surface Shading Combinar: - Fresnel reflectance. -
Environment reflections. - Distorted screen-space reflections si
existen. - Normal maps animados. - Depth-based color absorption. - Foam
masks en costas y colisiones. - Gerstner waves o desplazamiento
procedural. El color del agua debe depender de profundidad, entorno y
luz, no ser azul plano.

6.6. Shoreline / Foam Usar profundidad de escena o distancia a geometría
para crear espuma en costas, rocas y objetos sumergidos. La espuma debe
romperse y variar con el movimiento.

6.7. Droplets y Condensation Gotas sobre superficies cercanas a cámara,
vidrio o metal. Controlar tamaño, densidad, gravedad y adherencia. No
cubrir la pantalla con gotas permanentes. El vaho en vidrio debe
depender de temperatura y humedad relativa simuladas o estilizadas.

6.8. Mud / Snow / Dust Response Los materiales blandos deben responder a
contacto mediante decals, máscaras, partículas y deformación localizada.
Priorizar huellas persistentes en zonas importantes y efectos breves en
impactos secundarios.

================================================================================
7. PERSONAJES, ANATOMÍA, ROPA Y EXPRESIÓN FACIAL
================================================================================

7.1. Character Silhouette and Anatomy Diseñar anatomía con proporciones
coherentes y continuidad entre torso, articulaciones y extremidades.
Evitar piezas rígidas que parezcan ensambladas sin músculos,
articulaciones o transición. La ropa debe seguir el cuerpo y tener
volumen propio.

7.2. Skin Shading Combinar Base Color, Roughness, Normal, SSS moderado,
variación cromática sutil y respuesta correcta a la iluminación. La piel
no debe ser plástico brillante ni una superficie mate uniforme. Añadir
variación en labios, párpados, nariz, orejas y zonas de contacto sin
exagerar.

7.3. Facial Rig Crear jerarquía facial o blend shapes para: - Cierre y
apertura de párpados. - Parpadeo completo y parcial. - Elevación y
descenso de cejas. - Movimiento de mejillas. - Apertura, cierre y formas
de boca. - Compresión y tensión de labios. - Movimiento de mandíbula. -
Arrugas de expresión controladas. - Mirada y orientación ocular. El
rostro debe poder expresar estados, no limitarse a una textura fija.

7.4. Blend Shapes / Morph Targets Usar blend shapes para expresiones y
fonemas. Crear controles independientes y combinables, con límites para
evitar deformaciones imposibles. Las expresiones deben poder mezclarse
gradualmente, no cambiar de una cara a otra de golpe.

7.5. Facial Action Units (FACS-Inspired Controls) Organizar controles
faciales por grupos funcionales: cejas, párpados, mejillas, nariz,
labios, mandíbula y mirada. No es necesario reproducir todo el sistema
FACS clínicamente; sirve como estructura para construir expresiones
legibles. Combinar señales pequeñas: cejas + ojos + boca + tensión
facial.

7.6. Eye Look-At y Gaze Implementar orientación ocular hacia objetivos
con límites anatómicos, suavizado y microajustes. Añadir sacadas
pequeñas, fijación, cambios de foco y parpadeo. Evitar que ambos ojos
miren en direcciones distintas o atraviesen los párpados.

7.7. Lip Sync / Visemes Usar visemas para fonemas principales y
mezclarlos con el audio o el sistema de diálogo. Evitar abrir y cerrar
la boca como una bisagra. Coordinar labios, mandíbula, mejillas y
pausas. Si no hay audio, no inventar lip sync.

7.8. Procedural Blinking Variar intervalos de parpadeo y duración dentro
de rangos naturales. Añadir parpadeos por cansancio, sorpresa o cambio
de atención cuando el estado del personaje lo justifique. Evitar
parpadeo perfectamente periódico.

7.9. Secondary Motion Añadir retraso y oscilación amortiguada en
cabello, ropa, correas, accesorios, bolsillos, telas y elementos
flexibles. La inercia depende de masa, rigidez, amortiguación y
velocidad. Evitar que todo rebote como goma.

7.10. Cloth Simulation / Cloth Approximation Usar simulación de tela
solo donde el beneficio sea claro. Alternativas baratas: bones
secundarios, blend shapes, vertex animation y deformación por viento.
Controlar colisiones, penetración, estiramiento y estabilidad. La ropa
debe tener capas y grosor aparente.

7.11. Facial Performance Layering La expresión final debe combinar: -
Estado emocional o intención narrativa. - Mirada y foco de atención. -
Movimiento de cabeza. - Expresión base. - Microexpresiones. - Habla o
respiración. No usar una expresión extrema permanente. El rostro
necesita reposo y cambios sutiles para parecer vivo.

================================================================================
8. ANIMACIÓN, LOCOMOCIÓN Y SENSACIÓN DE PESO
================================================================================

8.1. Animation State Machine Definir estados explícitos: idle, walk,
run, stop, turn, crouch, jump, land, interact, react, hurt, tired, etc.,
según el juego. Las transiciones deben respetar condiciones, tiempos y
prioridades.

8.2. Blend Trees / Blend Spaces Mezclar locomoción según velocidad,
dirección, aceleración y giro. Usar AnimationTree en Godot o
AnimationMixer/AnimationAction en Three.js cuando corresponda. No
mezclar APIs entre motores.

8.3. Crossfade y Transition Matching Realizar transiciones graduales
entre clips. Ajustar duración según el tipo de acción. Evitar crossfades
largos que hagan flotar al personaje y cortos que produzcan chasquidos.

8.4. Root Motion Usar root motion cuando el clip de animación debe
controlar desplazamiento real. Sincronizarlo con el controlador del
personaje para evitar doble movimiento, deslizamiento o pérdida de
control. Para locomoción controlada por código, separar movimiento del
cuerpo y pose de extremidades.

8.5. Foot IK / Hand IK Ajustar pies al terreno mediante raycasts y
cadenas IK. Mantener el pie plantado durante la fase de apoyo y corregir
altura/orientación sobre pendientes. Usar IK de manos para agarrar
objetos, apoyar manos o alcanzar puntos. Evitar estiramientos fuera del
rango anatómico.

8.6. Foot Planting y Anti-Sliding Detectar fase de apoyo, fijar
temporalmente el pie al mundo y mover pelvis/cuerpo en consecuencia.
Corregir la velocidad del ciclo según desplazamiento real. No permitir
que los pies patinen cuando el personaje está quieto.

8.7. Inertialization Conservar continuidad de posición, velocidad y
aceleración al cambiar de animación. Evitar cambios instantáneos de
pose. Usar filtros amortiguados o técnicas de inertialization
compatibles con el rig.

8.8. Motion Matching (opcional y costoso) Seleccionar fragmentos de
animación según pose y trayectoria deseada. Es una técnica avanzada que
requiere una biblioteca bien preparada; no implementarla si una máquina
de estados y blend spaces resuelven el problema.

8.9. Procedural Animation Añadir ajustes en tiempo real para mirada,
respiración, balance, inclinación, apoyo, orientación de pies y
respuesta al terreno. La animación procedural debe complementar clips
authored, no sustituir todo el trabajo artístico.

8.10. Secondary Motion / Overlap Aplicar follow-through y overlapping
action: partes del cuerpo no se detienen todas simultáneamente. Cabeza,
hombros, ropa y accesorios responden con retraso según masa y rigidez.

8.11. Anticipation, Follow-Through y Ease Curves Las acciones deben
preparar el movimiento, ejecutar la acción principal y terminar con una
desaceleración coherente. Usar curvas Bézier, cubic easing o splines
según el caso. Evitar interpolación lineal para todo.

8.12. Look Direction y Head Tracking La cabeza puede seguir objetivos
con límites, retraso y compensación del torso. La mirada debe anticipar
o reaccionar a eventos. Evitar rotaciones instantáneas.

8.13. Breathing / Idle Variation Añadir respiración sutil en caja
torácica, hombros y postura. Variar peso, mirada, manos y equilibrio
durante idle. No repetir un bucle perfectamente idéntico cada pocos
segundos.

8.14. Camera Spring-Damper Usar seguimiento amortiguado con límites y
respuesta temporal. La cámara debe tener masa percibida, pero no marear.
Screen shake solo para eventos justificados y con intensidad
configurable.

8.15. Delta Time y Fixed Timestep Separar actualización visual de
simulación física. Usar delta time para animaciones y un fixed timestep
para física cuando el motor lo requiera. Limitar deltas extremos después
de pausas o pérdida de foco. No multiplicar dos veces por delta ni
mezclar unidades.

================================================================================
9. FÍSICA, COLISIONES E INTERACCIÓN
================================================================================

9.1. Fixed Timestep Physics Ejecutar simulación física a paso fijo y
renderizado a frecuencia variable. Usar interpolación de
transformaciones para evitar vibración visual. Evitar física dependiente
de FPS.

9.2. Collision Shapes vs Render Mesh Usar colisionadores simples y
estables, separados de la malla visual. No usar mallas de render de alta
densidad como colisionadores dinámicos salvo necesidad justificada.
Ajustar cápsulas, cajas, convex hulls y trimesh según el objeto.

9.3. Continuous Collision Detection Activar CCD en objetos rápidos o
pequeños cuando exista riesgo de atravesar colisionadores. Usar solo
donde sea necesario por coste.

9.4. Contact Response y Friction Configurar masa, fricción, restitución
y amortiguación según el material. La madera, metal, tela, barro y hielo
no deben compartir respuesta física idéntica. Evitar rebotes exagerados.

9.5. Grounding y Terrain Height Calcular apoyo usando raycasts, shape
casts o consultas de terreno. Alinear objetos al suelo sin enterrarlos
ni dejarlos flotando. Considerar normales del terreno y pendiente, no
solo altura vertical.

9.6. Ragdoll / Physical Animation Usar cuerpos articulados y
restricciones para reacciones físicas. Mezclar animación y física con
pesos graduales cuando corresponda. Evitar ragdolls rígidos, explosivos
o con articulaciones mal limitadas.

9.7. Soft Body Approximation Para elementos blandos, evaluar bones,
spring systems, blend shapes o soft-body nativo. No simular físicamente
cada objeto flexible si una aproximación visual es suficiente.

9.8. Interaction Feedback Toda interacción debe tener respuesta visual y
física: desplazamiento, deformación, partículas, sonido, cambio de
material o animación. El feedback debe corresponder a la fuerza y al
material.

================================================================================
10. CÁMARA, COMPOSICIÓN Y PRESENTACIÓN CINEMATOGRÁFICA
================================================================================

10.1. Composition Hierarchy Definir sujeto principal, elementos
secundarios y fondo. Usar profundidad, contraste, luz, escala y líneas
de composición para dirigir la atención. No llenar todos los espacios
con objetos.

10.2. Depth Layers Separar foreground, midground y background. Añadir
elementos parciales en primer plano cuando ayuden a dar profundidad, sin
bloquear la lectura.

10.3. Atmospheric Perspective Reducir contraste, saturación y detalle
con la distancia. Ajustar según clima, humedad, partículas y color del
cielo. Evitar que todos los planos tengan idéntica nitidez.

10.4. Camera Lens / Focal Length Elegir focal length y campo de visión
según intención. Evitar perspectiva extrema accidental. Ajustar
profundidad de campo con moderación y no usarla para ocultar assets
deficientes.

10.5. Camera Exposure Adaptation Si existe auto exposure, controlar
velocidad y límites. Evitar que la imagen bombee de brillo al entrar y
salir de zonas oscuras.

10.6. Motion Blur Aplicar solo si mejora lectura de movimiento y el
renderer lo soporta. Evitar borrosidad constante que oculte animaciones
y detalle.

10.7. Film Grain / Chromatic Aberration Son efectos estilísticos
opcionales, no herramientas para generar realismo. Usar con mucha
moderación o desactivarlos. No añadir aberración cromática porque sí.

================================================================================
11. OPTIMIZACIÓN SIN SACRIFICAR LA CALIDAD PERCIBIDA
================================================================================

11.1. InstancedMesh / MultiMesh Instanciar elementos repetidos como
hierba, piedras, hojas y faroles. Variar transformación, escala,
rotación, tono y fase de animación. No repetir clones idénticos en
patrones obvios.

11.2. Texture Atlases y ORM Packing Agrupar texturas compatibles y
empaquetar canales. Reducir cambios de material y memoria sin sacrificar
legibilidad.

11.3. LOD y Distance-Based Detail Reducir geometría y efectos según
distancia. Los objetos cercanos necesitan silueta y material; los
lejanos necesitan forma y color general.

11.4. Frustum / Occlusion Culling Descartar objetos fuera de cámara o
tapados. Mantener bounds correctos para evitar desapariciones
inesperadas.

11.5. Shader Complexity Budget Evitar múltiples capas de ruido costosas
por píxel en todos los materiales. Usar variantes de shader por
distancia o importancia. Reducir instrucciones en objetos pequeños.

11.6. Resolution Scaling Renderizar efectos secundarios a menor
resolución cuando el motor lo permita. Mantener resolución completa en
elementos principales y UI.

11.7. Particle Budget Limitar cantidad, vida y tamaño de partículas.
Usar GPU particles cuando proceda y pooling para evitar asignaciones
constantes.

11.8. Profiling Medir CPU, GPU, draw calls, memoria, tiempo de física,
coste de sombras y overdraw. No asumir que instancing o un shader son
automáticamente más rápidos.

11.9. Scalability Profiles Crear perfiles: LOW: sombras simples, sin
SSR, niebla económica, menor densidad de vegetación. MEDIUM: sombras
moderadas, AO ligero, reflejos selectivos. HIGH: mayor distancia de
sombras, GI/probes, reflejos y densidad. ULTRA: efectos avanzados solo
si el hardware lo soporta. El estilo visual debe mantenerse en todos los
perfiles.

================================================================================
12. ERRORES VISUALES RECURRENTES EN CÓDIGO GENERADO POR IA Y
CORRECCIONES CONCRETAS
================================================================================

NOTA: no existe una lista universal de defectos exclusivos de Claude.
Estos son fallos frecuentes en prototipos generados automáticamente y
criterios de revisión para evitarlos. Deben comprobarse en el proyecto
real.

ERROR 1: Iluminación plana Síntomas: - Todo tiene brillo parecido. - No
existe separación entre sujeto y fondo. - Las sombras no definen
volumen. - El ambiente parece iluminado desde todas partes.
Corrección: - Definir key/fill/rim con jerarquía. - Añadir environment
lighting y rebotes apropiados. - Controlar exposición, sombras y
contraste. - Revisar la escena en escala de grises para comprobar
lectura.

ERROR 2: Terreno plano Síntomas: - Superficie extensa sin cambios de
altura. - Textura repetida sin relieve. - Objetos apoyados como
pegatinas. Corrección: - Crear macroformas con heightfield o malla. -
Añadir mesodetalle mediante rocas, raíces, surcos y depresiones. - Usar
slope/height masks, splat mapping y decals. - Revisar perfil lateral y
sombras rasantes.

ERROR 3: Árboles demasiado geométricos Síntomas: - Tronco cilíndrico
perfecto. - Copa esférica o cónica. - Ramas sin jerarquía. - Repetición
idéntica. Corrección: - Ramificación jerárquica, taper y curvatura. -
Variación de canopy, huecos y silueta. - Hojas agrupadas con escalas y
orientaciones distintas. - Viento por jerarquía de ramas. - LOD con
impostors de calidad.

ERROR 4: Colores planos Síntomas: - Un único color por objeto. - Todos
los materiales saturados por igual. - Ausencia de suciedad, desgaste o
variación. Corrección: - PBR con mapas de roughness, normal y albedo. -
Variación procedural de baja y media frecuencia. - Layered materials y
máscaras según uso y exposición. - Color grading global coherente.

ERROR 5: Materiales de plástico Síntomas: - Madera, piedra, piel y tela
comparten el mismo brillo. - Reflejos demasiado uniformes. Corrección: -
Diferenciar roughness, metallic, IOR, normal y sheen. - Reservar
clearcoat para superficies barnizadas. - Comprobar cada material bajo
varias condiciones de luz.

ERROR 6: Objetos flotando o atravesando el terreno Síntomas: - Árboles
sin raíces visibles. - Pies bajo o sobre el suelo. - Props atravesando
paredes. Corrección: - Raycasts / shape casts para grounding. - Bounding
volumes correctos. - Ajustar pivotes y puntos de apoyo. - Validar
colisiones con pendientes y terreno irregular.

ERROR 7: Personajes de piezas geométricas Síntomas: - Torso como caja,
cabeza como esfera, extremidades como cilindros. - Uniones rígidas y
silueta de muñeco. Corrección: - Sustituir blockout por malla anatómica
con edge flow. - Construir volúmenes continuos. - Usar ropa y accesorios
como capas con grosor. - Validar silueta desde varios ángulos.

ERROR 8: Animaciones toscas Síntomas: - Cambios instantáneos. - Pies que
patinan. - Cuerpo sin peso. - Todas las partes se mueven al mismo
tiempo. Corrección: - Animation state machine, blend spaces y
crossfades. - Foot planting, IK, root motion bien sincronizado. -
Inertialization, anticipation y follow-through. - Secondary motion con
amortiguación. - Revisar velocidad y aceleración, no solo poses clave.

ERROR 9: Rostros sin expresión Síntomas: - Mirada fija. - Párpados
inmóviles. - Boca que no acompaña el habla. - Emociones representadas
solo por cambiar la textura. Corrección: - Facial rig y blend shapes. -
Eye look-at, gaze shifts y parpadeo irregular. - Visemas y mandíbula
coordinados. - Microexpresiones y combinación de controles. - Comprobar
rostro en primeros planos y con iluminación lateral.

ERROR 10: Humedad falsa Síntomas: - Todo se vuelve espejo. - El suelo se
oscurece uniformemente. - No hay charcos en depresiones. - Lluvia sin
impacto ni respuesta. Corrección: - Wetness mask y respuesta por
material. - Roughness variable, reflejos y charcos localizados. - Ripple
decals/normal maps en impactos. - Diferenciar tela, piedra, madera,
metal y barro.

ERROR 11: Agua como plástico Síntomas: - Plano azul uniforme. - Ondas de
patrón repetido. - Reflejo idéntico desde cualquier ángulo.
Corrección: - Fresnel, environment reflections, normales animadas y
depth absorption. - Gerstner waves con varias direcciones. - Foam y
shoreline effects. - Ajustar roughness y distorsión por ondas.

ERROR 12: Bloom excesivo Síntomas: - Luces gigantes y borrosas. -
Pérdida de detalles en lámparas y superficies. Corrección: - Umbral
correcto, intensidad baja y exposición calibrada. - Mantener la fuente
visible y definida. - Separar emisión de iluminación local.

ERROR 13: Niebla uniforme Síntomas: - Capa gris que borra todo. - No
cambia con altura ni distancia. Corrección: - Height fog, volumetric fog
y atmospheric perspective. - Variación espacial y color de ambiente. -
Haces solo cerca de fuentes de luz.

ERROR 14: Cámara robótica Síntomas: - Seguimiento instantáneo. - Giros
bruscos. - Movimiento sin peso. Corrección: - Spring-damper, límites y
suavizado. - Anticipación y compensación de movimiento. - Screen shake
solo con eventos justificados.

ERROR 15: Escena repetitiva Síntomas: - Árboles, rocas y props
clonados. - Distribución en cuadrícula. Corrección: - Instancing con
variaciones deterministas. - Reglas de agrupación y exclusión. - Variar
silueta, orientación, escala, tono y densidad.

ERROR 16: Efectos inestables Síntomas: - Sombras parpadeantes. -
Reflejos que saltan. - Partículas que vibran. Corrección: - Revisar
bias, precisión, resolución y estabilidad temporal. - Usar fixed
timestep para física. - Interpolar transformaciones. - Reducir efectos
screen-space problemáticos.

================================================================================
13. INSTRUCCIONES ESPECÍFICAS POR MOTOR
================================================================================

13.1. THREE.JS / WEBGL Usar según versión instalada: -
MeshStandardMaterial o MeshPhysicalMaterial para PBR. - GLTFLoader para
modelos glTF/GLB. - AnimationMixer, AnimationAction y AnimationClip para
animaciones. - Morph targets para expresiones faciales. - InstancedMesh
para vegetación y props repetidos. - PMREMGenerator para prefiltrado de
environment maps. - ShaderMaterial solo cuando un material estándar no
cubra la necesidad. - CanvasTexture para texturas procedurales
sencillas, con mipmaps y color space correctamente configurados. - Tone
mapping y output color space de forma coherente. - Shadow maps con bias
y resolución probados. - Fog o shaders volumétricos según el renderer
disponible.

No asumir que MeshPhysicalMaterial crea simulación física de agua, tela
o piel. Es un modelo de sombreado. La física necesita un sistema de
simulación aparte.

13.2. GODOT 4 Usar según versión instalada: - StandardMaterial3D /
ORMMaterial3D para materiales PBR. - ShaderMaterial para efectos
personalizados. - MeshInstance3D y ArrayMesh para geometría. -
MultiMeshInstance3D para instancing. - WorldEnvironment para
tonemapping, ambiente, fog y postprocesado. - AnimationPlayer +
AnimationTree para estados y mezcla. - Skeleton3D y blend shapes para
personajes. - RayCast3D / ShapeCast3D para apoyo y detección. -
CharacterBody3D o RigidBody3D según tipo de movimiento. - GPUParticles3D
para partículas cuando corresponda. - Decals para suciedad, marcas y
detalles localizados. - GIProbe ya no debe asumirse como sistema actual:
comprobar las opciones disponibles en la versión exacta de Godot. No
copiar nombres de propiedades de Godot 3 en Godot 4.

13.3. WEBGL / SHADERS PUROS - Mantener shaders pequeños y
especializados. - Usar uniforms para parámetros globales. - Evitar
cálculos caros por fragmento si una textura precalculada sirve. - Usar
normales en espacio correcto. - Controlar precisión, overdraw y
transparencias. - Evitar múltiples capas transparentes superpuestas. -
Comprobar compatibilidad WebGL 2 y límites de GPU.

================================================================================
14. CÓDIGO TÉCNICO DE REFERENCIA: PRINCIPIOS DE IMPLEMENTACIÓN
================================================================================

Este pseudocódigo expresa la arquitectura esperada. Claude debe
adaptarlo al motor real del proyecto y no copiarlo literalmente si la
API no coincide.

A. Máscara de humedad conceptual:

wetness = saturate( rain_exposure * material_wet_response *
height_and_slope_factor * local_water_proximity * wetness_accumulation )

roughness_final = lerp(roughness_dry, roughness_wet, wetness)
albedo_final = lerp(albedo_dry, albedo_wet, wetness * darkening_factor)
specular_final = lerp(specular_dry, specular_wet, wetness)

La respuesta debe limitarse por material. La tela no refleja como una
baldosa.

B. Máscara de nieve conceptual:

snow_mask = height_factor * slope_factor * wind_exposure_factor *
shelter_factor * procedural_variation

Usar la máscara para color, roughness, normal y desplazamiento. En
pendientes pronunciadas, la nieve debe acumularse de forma distinta que
en depresiones.

C. Actualización de simulación:

accumulator += min(frame_delta, MAX_FRAME_DELTA)

while accumulator >= FIXED_TIMESTEP: physics_step(FIXED_TIMESTEP)
accumulator -= FIXED_TIMESTEP

interpolation_alpha = accumulator / FIXED_TIMESTEP
render_interpolated_state(interpolation_alpha)

Adaptar al bucle y al sistema físico del motor. No crear un segundo
sistema de física si el motor ya gestiona fixed timestep.

D. Variación de instancias:

for each instance: seed = stable_hash(instance_id) scale =
random_range(seed, scale_min, scale_max) yaw = random_range(seed,
yaw_min, yaw_max) hue_shift = random_range(seed, hue_min, hue_max)
wind_phase = random_range(seed, 0, TWO_PI)

La aleatoriedad debe ser determinista por semilla para que el escenario
no cambie cada vez que se carga.

E. Mezcla de animaciones:

pose = locomotion_blend(speed, direction) +
upper_body_layer(interaction_state) + additive_breathing +
gaze_layer(target) + secondary_motion

Aplicar máscaras por hueso y límites anatómicos. No sumar
transformaciones sin normalizarlas o sin considerar el espacio
local/global.

F. Contacto de pies:

1.  Obtener posición objetivo del pie desde la animación.
2.  Lanzar raycast hacia el suelo.
3.  Obtener punto y normal de contacto.
4.  Ajustar altura y orientación dentro del rango permitido.
5.  Mantener el pie plantado durante la fase de apoyo.
6.  Liberar el anclaje durante swing.
7.  Corregir pelvis para evitar estirar la pierna.

================================================================================
15. PROMPT MAESTRO LISTO PARA ENTREGAR A CLAUDE
================================================================================

Actúa como un equipo senior compuesto por un director de arte técnico,
artista 3D, technical artist, programador de rendering, animador técnico
y especialista en optimización de videojuegos.

OBJETIVO: Mejora la calidad visual del proyecto existente hasta alcanzar
una presentación de videojuego moderno y altamente cuidada. Prioriza
siluetas convincentes, formas orgánicas, profundidad, materiales PBR,
iluminación con volumen, animaciones naturales, expresividad facial,
humedad creíble y física estable. La calidad debe lograrse mediante
decisiones técnicas eficientes, no mediante fuerza bruta de polígonos o
efectos.

REGLAS OBLIGATORIAS:

1.  INSPECCIÓN Antes de editar, identifica motor, versión, renderer,
    estructura, assets, materiales, shaders, animaciones, cámara y
    plataforma objetivo. Lee el código relevante. No inventes APIs ni
    supongas que el proyecto usa un motor concreto.

2.  PRESERVACIÓN No rompas sistemas existentes ni reemplaces assets
    funcionales sin motivo. Mantén compatibilidad con escenas,
    referencias, nombres y lógica actual. Haz cambios pequeños,
    reversibles y verificables.

3.  SILUETA Y GEOMETRÍA Prohíbe usar primitivas geométricas visibles
    como resultado final de personajes, árboles, rocas, arquitectura
    orgánica o elementos naturales. Las primitivas solo se permiten para
    blockout, colisiones y prototipos temporales. Prioriza
    silhouette-first modeling, primary/secondary/tertiary forms, organic
    topology, edge flow, bevels, negative space, jerarquía de ramas y
    variación de contornos. Usa geometría real solo donde cambie la
    silueta, el perfil o las sombras. Para microdetalle, prefiere normal
    maps, roughness maps, decals y shaders económicos.

4.  TERRENO Y ENTORNO El terreno no puede ser un plano uniforme.
    Construye macro, meso y microformas. Usa height maps, slope masks,
    height masks, curvature masks, splat mapping, decals, rocas, raíces
    y vegetación con distribución orgánica. Los árboles deben tener
    troncos irregulares, ramificación jerárquica, copas con huecos,
    hojas con variación y siluetas no repetitivas.

5.  MATERIALES Usa PBR correctamente: albedo, normal, roughness,
    metallic, AO, height y emissive según corresponda. Diferencia
    madera, metal, piedra, piel, tela, barro, nieve y agua. Añade
    desgaste, suciedad, humedad y variación procedural con máscaras
    justificadas. No uses un brillo uniforme ni colores sólidos como
    acabado final.

6.  ILUMINACIÓN Diseña key, fill, rim, bounce y practical lights con
    jerarquía. Usa IBL / environment maps, sombras estables, AO
    moderado, GI/probes cuando el motor lo permita, volumetric fog y
    color grading. Controla exposición y tone mapping. Bloom debe ser
    sutil. No ilumines todo por igual ni uses niebla como una capa gris
    uniforme.

7.  HUMEDAD Y AGUA Implementa wetness masks y respuestas distintas por
    material. La humedad debe modificar roughness, reflejos y albedo de
    forma controlada. Añade charcos en zonas bajas, ondas por impacto,
    reflejos distorsionados, espuma y absorción por profundidad donde
    corresponda. No conviertas todo en espejo.

8.  PERSONAJES Y ROSTROS Usa rigs articulados, anatomía coherente, ropa
    por capas, deformación correcta, blend shapes, facial controls, eye
    look-at, gaze shifts, blinking, visemes, jaw motion y
    microexpresiones. Un rostro no puede permanecer congelado durante
    una escena. Las expresiones deben ser combinables, graduales y
    legibles.

9.  ANIMACIÓN Usa state machines, blend trees/spaces, crossfades, root
    motion cuando convenga, foot planting, IK, inertialization,
    anticipation, follow-through y secondary motion. Evita pies
    deslizantes, transiciones instantáneas y movimiento uniforme. La
    velocidad de animación debe coincidir con el desplazamiento real.

10. FÍSICA Usa timestep estable, interpolación, colisiones apropiadas,
    grounding, fricción, masa y respuesta al contacto. Separa
    colisionadores de mallas visuales. Evita que los objetos atraviesen
    el suelo o floten. No simules físicamente elementos que puedan
    resolverse de forma visual más barata.

11. CÁMARA Y COMPOSICIÓN Organiza foreground, midground y background.
    Usa perspectiva atmosférica, focal length coherente, seguimiento
    amortiguado y exposición controlada. No tapes defectos con
    profundidad de campo, motion blur o postprocesado.

12. OPTIMIZACIÓN Usa instancing, LOD/HLOD, impostors, culling, texture
    atlases, ORM packing, mipmaps y perfiles de calidad. Mide CPU/GPU y
    memoria. No subas todos los parámetros al máximo sin medir.

13. VALIDACIÓN Después de cada bloque de cambios:

-   Ejecuta el proyecto o la escena.
-   Captura imágenes desde las cámaras reales.
-   Revisa silueta, materiales, iluminación, terreno y animación.
-   Comprueba que no haya errores de consola, shaders, colisiones o
    referencias.
-   Compara antes/después.
-   Corrige defectos visibles antes de continuar. No declares terminado
    un sistema que no se haya implementado y probado.

14. ENTREGA Al finalizar, informa:

-   Qué archivos modificaste.
-   Qué sistema visual mejoraste.
-   Qué técnicas implementaste realmente.
-   Qué técnicas quedaron pendientes y por qué.
-   Qué pruebas ejecutaste.
-   Qué problemas siguen visibles. No afirmes que se logró realismo
    cinematográfico si solo se modificaron colores o se añadieron
    efectos superficiales.

CRITERIO FINAL DE CALIDAD: La escena debe seguir siendo reconocible y
atractiva sin Bloom, sin niebla y sin postprocesado. Las siluetas deben
funcionar en negro; los materiales deben diferenciarse bajo luz neutra;
los personajes deben transmitir intención incluso sin diálogo; el
terreno debe tener profundidad desde una vista lateral; los árboles
deben tener perfiles naturales; las animaciones deben conservar apoyo y
peso; la humedad debe depender del material y la geometría. Los efectos
visuales deben reforzar una base sólida, nunca sustituirla.

================================================================================
16. LISTA DE CONTROL DE ACEPTACIÓN VISUAL
================================================================================

GEOMETRÍA [ ] Las siluetas se reconocen desde varios ángulos. [ ] No hay
primitivas visibles usadas como assets finales. [ ] Los árboles no son
esferas sobre cilindros. [ ] El terreno tiene macro, meso y
microdetalle. [ ] Los objetos tienen biseles, grosor y pivotes
coherentes.

MATERIALES [ ] Madera, metal, piedra, tela, piel y agua se distinguen. [
] Roughness y metallic varían donde corresponde. [ ] Los normal maps no
intentan reemplazar grandes volúmenes. [ ] No hay texturas estiradas ni
tiling evidente. [ ] El desgaste responde a uso, exposición y forma.

ILUMINACIÓN [ ] Existe jerarquía entre luz principal, relleno y
ambiente. [ ] Las sombras son estables y conectan objetos con el suelo.
[ ] La exposición conserva detalle. [ ] La niebla aporta profundidad y
no tapa todo. [ ] Bloom no destruye las fuentes luminosas.

ANIMACIÓN Y PERSONAJES [ ] Los pies no patinan durante el apoyo. [ ] Las
transiciones no son instantáneas. [ ] Hay peso, anticipación y
follow-through. [ ] Los ojos cambian de foco. [ ] Hay parpadeo y
expresiones faciales. [ ] La boca y mandíbula acompañan el habla cuando
existe diálogo. [ ] Ropa y accesorios tienen movimiento secundario
controlado.

FÍSICA Y HUMEDAD [ ] Los objetos se apoyan correctamente. [ ] La física
no depende del FPS. [ ] Las colisiones no atraviesan objetos
importantes. [ ] La humedad varía según material y exposición. [ ] Los
charcos aparecen en zonas plausibles. [ ] Agua y lluvia reaccionan a
impactos.

RENDIMIENTO [ ] Hay LOD o reducción de detalle por distancia. [ ] Los
elementos repetidos usan instancing cuando conviene. [ ] Se midió el
coste de sombras, partículas y shaders. [ ] Existen perfiles de calidad.
[ ] El proyecto sigue siendo estable.

================================================================================
17. GLOSARIO RÁPIDO DE TÉRMINOS ADICIONALES
================================================================================

ACES / Tone Mapping: conversión del rango HDR a la pantalla. Albedo:
color base del material. Anisotropy: reflejo direccional. AO: oclusión
ambiental. Blend Shape / Morph Target: deformación de malla mediante
formas objetivo. Bloom: halo de altas luces. Cascaded Shadow Maps:
sombras divididas por rangos de distancia. Clearcoat: capa transparente
superior. Curvature Map: máscara basada en curvatura. Decal: proyección
localizada sobre superficies. Depth Map: mapa de profundidad.
Displacement: desplazamiento geométrico. Edge Flow: distribución de
aristas para deformación y forma. FACS: sistema de referencia para
acciones faciales. FBM: combinación de ruido en varias frecuencias.
Fresnel: respuesta dependiente del ángulo de visión. GI: iluminación
global. HLOD: agrupación de objetos lejanos. IBL: iluminación basada en
entorno. IK: cinemática inversa. Impostor: representación simplificada
de un objeto distante. Inertialization: transición que conserva
continuidad de movimiento. Instancing: dibujar muchas copias de una
misma malla con bajo coste. IOR: índice de refracción. LOD: nivel de
detalle. Microfacet BRDF: modelo de reflexión basado en microfacetas.
Mipmaps: versiones reducidas de una textura. Normal Map: textura que
modifica normales de sombreado. ORM: Occlusion, Roughness, Metallic
empaquetados. PBR: renderizado basado en propiedades físicas de
materiales. PMREM: prefiltrado de mapas de entorno para reflejos. POM:
Parallax Occlusion Mapping. Roughness: rugosidad de reflexión.
SSAO/GTAO: oclusión ambiental en pantalla. SSR: Screen Space
Reflections. SSS: Subsurface Scattering. Splat Mapping: mezcla de
materiales de terreno por máscaras. TAA: anti-aliasing temporal. Texel
Density: cantidad de texeles por unidad de superficie. Triplanar
Mapping: proyección de texturas desde tres ejes. UV Mapping: coordenadas
para aplicar texturas. Viseme: forma visual de boca asociada a un
sonido. Wetness Mask: máscara de humedad. Wind Vertex Animation:
animación de vértices por viento.

================================================================================
18. FUENTES TÉCNICAS DE REFERENCIA
================================================================================

Consultar siempre la documentación correspondiente a la versión del
motor:

Three.js: - Animation System:
https://threejs.org/manual/pages/animation-system.html - Materials:
https://threejs.org/manual/pages/materials.html - AnimationMixer:
https://threejs.org/docs/pages/AnimationMixer.html

Godot: - StandardMaterial3D / ORMMaterial3D:
https://docs.godotengine.org/en/stable/tutorials/3d/standard_material_3d.html -
AnimationTree:
https://docs.godotengine.org/en/stable/tutorials/animation/animation_tree.html -
Animation Track Types:
https://docs.godotengine.org/en/stable/tutorials/animation/animation_track_types.html

Anthropic: - Claude Prompting Best Practices:
https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices -
Claude Code Best Practices:
https://www.anthropic.com/research/claude-code-best-practices

================================================================================
FIN DE LA GUÍA
================================================================================
