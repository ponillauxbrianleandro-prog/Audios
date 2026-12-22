# T2 · Kernel aprende un estilo al azar y lo aplica a un sujeto nuevo

Todo se hizo con el CLI real de Kernel (`kernel add / fit / repaint / paint / capsule export`) en un `KERNEL_HOME` limpio, sin IA generativa de imágenes:
las pinturas salen de pinceladas explícitas (el pintor «grueso a fino» y el motor de pinceles propios) guiadas por una **cápsula de estilo**.

## 1. Qué referencia se eligió y por qué no es de Pinterest
- Pinterest **no permite el acceso automático**: el cliente cortés de Kernel respeta `robots.txt` y contestó, para una búsqueda y para un pin,
  «robots.txt de www.pinterest.com no permite este pedido (o no pudo leerse)». No se evadió (ni se evadirá).
- Se usaron fuentes **abiertas** (Art Institute of Chicago, dominio público / CC0). Cada elección fue **aleatoria** (`secrets.randbelow`) sobre el término de búsqueda y sobre el candidato:
  - **A (el estilo a aprender)**: George Hitchcock, *Flower Girl in Holland* (1887). Búsqueda al azar: «impressionist landscape». https://www.artic.edu/artworks/138
  - **B (control)**: Torii Kiyonaga, *Ono no Komachi Washing the Copybook* (c. 1779), grabado ukiyo-e. Búsqueda al azar: «ukiyo-e landscape». https://www.artic.edu/artworks/22599
  Las dos imágenes están en esta carpeta con su procedencia (`T2_medidas.json`); se analizaron y se guardaron con licencia CC0.

## 2. Qué aprendió Kernel (estilo A)
- Modo detectado: **pictórico** (correcto). Paleta de **9 colores**: 7 por área (verdes y ocres apagados, «casi gris») **más 2 acentos de valor** (el cielo turquesa claro `#c1e4de` y una luz neutra `#b9b9a3`).
  Los acentos son nuevos en esta vuelta: el agrupamiento por área perdía el cielo y las luces, y el repintado salía deslavado.
- ADN de pincelada: 4 capas de grueso a fino, pincel de cerdas de óleo, **medido** sobre la referencia. Se probó además el refinado por análisis-por-síntesis (el pintor se ajusta a las medidas) y la compuerta lo **rechazó** («el refinado no mejoró en lo no visto»): se conserva el ADN medido, no el refinado.
- Bloque de texto pegable para importar el estilo en otra instalación: `capsula_A_hitchcock.kernelstyle.txt`.

## 3. Repintar la referencia (hoja `T2_repintado.jpg`)
| | SSIM | PSNR | F1 de bordes | Distancia de histograma de color |
|---|---|---|---|---|
| A con el estilo A | 0,682 | 26,0 dB | 0,848 | 0,056 |
| A con el estilo B (control) | 0,761 | 27,2 dB | 0,941 | 0,048 |
| B con el estilo B | 0,571 | 20,4 dB | 0,874 | 0,191 |
| B con el estilo A (control) | 0,479 | 19,6 dB | 0,652 | 0,222 |

**Lectura honesta:** estas medidas de *fidelidad* NO identifican el estilo. Repintar A con el estilo B sale «más fiel» (pinceladas más chicas, más detalle) que con su propio estilo A (pinceladas anchas, como el original). SSIM/PSNR miden cuánto se parece a la
foto, no si el trazo es del pintor. Por eso se hizo además la prueba de identificación de la sección 5.

## 4. Sujeto nuevo en el estilo aprendido (hoja `T2_sujeto_nuevo.jpg`)
Mismo texto, misma semilla, dos estilos: «una princesa con vestido azul y un zorro en el campo con árboles y flores de día» y «un caballero con armadura y capa roja y un zorro en el bosque de noche».
Resultado visible: el estilo A da un cuadro frío y apagado con pinceladas anchas y suaves; el B, uno cálido, ocre, de toque más fino. Misma entrada con el mismo estilo da **el mismo archivo byte a byte** (se comprobó con dos corridas por separado).

## 5. ¿Se parece cada pintura más a SU referencia que a la otra? (`T2_medidas.json`)
Se compararon las 4 pinturas nuevas contra las dos referencias, aspecto por aspecto (cada fila: ¿la distancia a la referencia propia es menor que a la otra?):

| Aspecto | Aciertos (de 4) |
|---|---|
| ΔE de paleta | 3 |
| Vector de estilo (L1) | 3 |
| Espectro de escalas (L1) | 2 |
| Planitud de regiones | 1 |
| **Total** | **9 de 16** (azar = 8) |

**Lectura honesta:** la **paleta** y el **perfil general** se transfieren (6 de 8); la **rugosidad** de la superficie NO: las pinturas salen más lisas y planas que el original (en la planitud, 1 de 4), y en la
escena de noche el estilo B queda más cerca de la paleta de A porque la hora del día oscurece todo. 9/16 es apenas mejor que el azar: el resultado es un parecido de color, trazo y «clima», no una copia del oficio del pintor.

## 6. Lo que se mejoró en esta vuelta (y lo que se probó y se descartó)
- **Acentos de paleta** (nuevo): colores chicos y vivos (flores, un vestido) y extremos de valor (cielo, luz más alta, sombra más honda) que el agrupamiento por área perdía. Con piso de ruido propio de cada imagen, fuera del pixel art y fuera del «papel». Pruebas con controles negativos y 10 mutaciones detectadas.
- **Color roto** (nuevo): en estilos de superficie trabajada (medida: fracción de regiones planas), cielo y follaje se quiebran en toques que se desvían, de forma acotada, hacia colores vecinos de la paleta. Se probó y se corrigió dos veces (la primera versión daba un cielo «camuflaje»).
- **Paisaje en varias copias** (nuevo): «árboles y flores» ya no es un árbol y una flor gigante.
- **Probado y descartado**: una veladura final de toques sueltos. Dejaba marcas tipo confeti y duplicaba el tiempo de pintado; no se dejó en el código.
- **Encontrado en el camino**: la API de Cleveland devuelve el ancho y el alto como texto (un filtro «≥ 500» explotaba); ya se normalizan a enteros, con prueba.

## 7. Límites conocidos de T2
- El clasificador automático etiquetó el grabado ukiyo-e como «pictórico» (tiene grano de papel/madera y líneas finas negras que no se detectan como contorno). El modo se puede forzar a mano (`--mode flat|cel|line`), pero el contorno negro típico del grabado no se reproduce.
- Los personajes salen de los constructores paramétricos (silueta de muñeco); el estilo cambia color y trazo, no la anatomía ni la composición del pintor.
- Aprendió de **una** imagen (como se pidió): no puede inferir cómo pinta el artista lo que no aparece en ella.
- El cuadro de Hitchcock tiene luz moteada y detalle fino que Kernel no sintetiza: por eso la planitud y el espectro de escalas fallan.
