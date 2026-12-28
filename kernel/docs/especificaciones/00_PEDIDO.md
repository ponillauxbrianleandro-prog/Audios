# El pedido (2026-12-27/28), requisito por requisito

Lista fiel de lo pedido en el chat, sin resumir ideas. Los identificadores (P-xx) se usan en [`MATRIZ.md`](MATRIZ.md). Los dos documentos van aparte, copiados tal cual:
[`01_MOTOR_CREATIVO.md`](01_MOTOR_CREATIVO.md) y [`02_PRODUCCION_VISUAL.md`](02_PRODUCCION_VISUAL.md).

## Aprender sin usar la referencia
- **P-01** El modelo aprende a rehacer una imagen por sí solo, cada vez sin necesitar ver la imagen otra vez.
- **P-02** La primera vez la reconstruye desde cero, sin utilizar la imagen: la referencia está a un lado y el lienzo al otro; no se pinta encima de la imagen ni se usa de ninguna manera salvo mirarla.
- **P-03** El resultado tiene que ser exactamente idéntico al original, en 2D, en 3D y en 3D+2D.
- **P-04** Dos imágenes prueban el 2D (lo que más errores tenía) y la tercera el 3D y el 3D+2D, ambos con un realismo extremo.
- **P-05** En 3D se hace el modelo del personaje y se le van agregando texturas, diseños y todo, usando las palabras clave de los documentos.
- **P-06** 3D+2D: un modelo 3D con la silueta exacta y pincelado encima (arte, estilo y textura) que lo haga exactamente idéntico.

## La escalera de entrenamiento
- **P-07** Nivel 1: la referencia está todo el tiempo al lado para mirar.
- **P-08** Nivel 2: verla es opcional; cada vez que quiere verla activa algo como un botón y, al soltarlo, ya no la ve. Así hasta hacerlo con coincidencia del 100 %.
- **P-09** Muchos niveles más, cada vez viendo menos la referencia.
- **P-10** Último nivel: sin referencia (ya aprendió todo). Regenera desde cero; no ve la imagen hasta que cree que terminó (botón de «terminado»); se analiza el porcentaje de parentesco. Si no es 100 %, primero reconoce **todos** sus errores, vuelve al paso donde cree que estuvo el error, los corrige todos y vuelve a intentar el último. El resultado no se entrega.
- **P-11** No se envía el resultado hasta completar cada paso; cada paso permite reconocer qué le falta; puede volver atrás, con distintos sistemas de aprendizaje, para aprender más.
- **P-12** El usuario verifica la imagen generada desde cero en cada paso; en la última etapa demuestra que domina por completo el estilo sin la referencia.

## Qué tiene que aprender
- **P-13** Patrones, cómo funciona el sistema y absolutamente todo: observar detalles, características, proporciones y composición, y cómo se mantienen.
- **P-14** Cada vez más rápido y mejor; aprende y entiende más; entiende qué le falta; todo lo aprendido va a su «cerebro».
- **P-15** Después se usarán imágenes mucho más realistas, 2D y 3D: debe aprender cualquier estilo, diseño y tipo de patrón.
- **P-16** Poder ponerle la ropa o las características de otro personaje (queda en su hoja). Entrenamiento muy eficiente, complejo y efectivo.
- **P-17** Buscar mejores formas de entrenar y de reconocer; buscar en GitHub (y cualquier plataforma) las mejores herramientas para que la IA vea y analice imágenes (no solo análisis científico) y asegurarse de que funcionan.

## Prueba 2
- **P-18** Paso 1: solo puede ver la imagen; no la usa ni la pega; no ve el resultado que hizo antes (ese resultado es para el usuario).
- **P-19** Paso 2: usa la imagen original solo como referencia (no es ponerle un esqueleto y no hacer nada) para un diseño con poses completamente diferentes, de dimensión diferente y con una cámara diferente, manteniendo todas sus proporciones y características al 100 %.
- **P-20** Una variante parte de la imagen y otra de las posiciones (ojos, frente y demás).
- **P-21** Si no da 100 %, vuelve hasta donde cree que estuvo el error (no necesariamente al inicio) para aprender más: detalle, profundidad, simetría, todo.

## Prueba 3 (animación)
- **P-22** La referencia solo sirve de referencia: genera el modelo desde cero por lo aprendido.
- **P-23** Si sale mal, vuelve al primer entrenamiento hasta que salga bien desde cero siempre, sin importar el protagonista.
- **P-24** Cuando puede, vuelve al paso 1 del tercer resultado y cambia el modelo 3D siguiendo la referencia de video.

## Cuerpo completo
- **P-25** Los resultados 1, 2 y 3 (imagen 2D, modelo 3D o 3D con diseño 2D) son siempre de cuerpo completo, aunque la referencia muestre solo la cabeza y un poco de ropa.
- **P-26** Búsqueda inteligente a partir de la ropa visible: con qué y cómo se usa esa ropa, tipo de cuerpo, parte inferior, piel, iluminación, qué piel se ve, ropa de abajo, zapatos.
- **P-27** Idéntico al personaje y a su entorno (no a la imagen): ampliar la imagen y que la expansión salga bien al 100 %: color de piel, luz coherente con la parte de arriba, el lugar sigue en el mismo lugar.
- **P-28** Puede haber alguna escena con la cámara de cerca, pero la IA tiene que ser muy avanzada.

## Animación
- **P-29** En cualquier cuadro el personaje mantiene todas sus proporciones.
- **P-30** Única excepción, y solo si se pide cartoon: aplastar y estirar, brillitos, distorsiones que dan fluidez.
- **P-31** Reconocer y aprender distintos estilos de animación en 2D, 3D y 3D+2D.

## Documentos y forma de trabajo
- **P-32** Aplicar los dos documentos completos, sin reducir su información.
- **P-33** Mejorar por completo la aplicación sin descartar ni saltear nada, sin límites inventados, todo en una sola tanda.
- **P-34** Activar y mantener el modo plan.

## Respuestas posteriores (2026-12-28)
- **P-35** «100 %» = todo en verde: en pixel art, todos los píxeles iguales al arte limpio (sin el ruido del JPEG, informando también la diferencia cruda); en 3D, silueta, proporciones, rasgos, color, luz y fondo dentro de un margen que no se ve a simple vista, informando la diferencia real.
- **P-36** Lo que importa es el estilo, no qué personaje sea; usar las imágenes del usuario; el 3D, preciso, como se pidió; no inventar límites.
- **P-37** El trabajo va en la rama `claude/exciting-hamilton-ib6z2g`.

## Plan aprobado: una salvedad
Claude no genera copias de los tres personajes de las capturas (son de juegos de terceros). El motor queda capaz de hacerlo con cualquier imagen que le dé la persona; con esas tres se aprende **estilo** y se crean personajes originales en ese estilo, y la prueba de «igual a la referencia» la corre Claude con originales propios (hechos por código, sin modelos generativos, que no entran al cerebro ni a los perfiles).
