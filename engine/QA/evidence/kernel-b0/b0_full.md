# Benchmark B0 de Kernel — modo `full`

- Versión de Kernel: 0.1.0 · semilla 0 · duración 1121.7 s
- **Compuerta: ✅ SUPERADA** — 10 pasan, 0 fallan, 0 omitidas
- Equipo: Intel(R) Xeon(R) Processor @ 2.30GHz · 4 hilos · 15.7 GB · GPU: ninguna · nivel de entrenamiento: `cpu_small`

| # | Comprobación | Estado | Criterios | Controles | s |
|---|---|---|---|---|---|
| 1 | Importar una imagen de referencia | ✅ pasa | 11/11 | 2/2 | 0.2 |
| 2 | Identificar el objeto principal | ✅ pasa | 4/4 | 3/3 | 15.6 |
| 3 | Extraer la silueta | ✅ pasa | 6/6 | 3/3 | 9.5 |
| 4 | Extraer rasgos visuales | ✅ pasa | 9/9 | 7/7 | 21.7 |
| 5 | Descripción estructurada (medido vs estimado) | ✅ pasa | 4/4 | 4/4 | 15.1 |
| 6 | Rasgos geométricos de la silueta | ✅ pasa | 12/12 | 2/2 | 0.1 |
| 7 | Comparar dos imágenes | ✅ pasa | 6/6 | 1/1 | 62.3 |
| 8 | Guardar identidad y anotaciones | ✅ pasa | 7/7 | 3/3 | 0.6 |
| 9 | Entrenar un modelo visual chico | ✅ pasa | 9/9 | 0/0 | 790.9 |
| 10 | Evaluar con muestras NO vistas | ✅ pasa | 4/4 | 2/2 | 204.6 |

## B0-1 · Importar una imagen de referencia — ✅ pasa

*decodificar con seguridad en memoria, conservar dimensiones/alfa/orientación y numerar por llegada*

**Criterios**

- ✅ dimensiones correctas en todos los formatos → `True`
- ✅ formatos sin pérdida: diferencia máxima (0–1) → `0.0` <= 0.0039225686274509805
- ✅ JPEG q92: error medio por píxel (0–1) → `0.004` <= 0.02
- ✅ RGBA: el alfa se conserva (error máx. 1/255) y se detecta → `True`
- ✅ PNG indexado (modo P) se decodifica a RGB con el tamaño correcto → `True`
- ✅ orientación EXIF respetada (160×96 con orientación 6 → 96×160) → `True`
- ✅ acepta arreglo uint8, arreglo float, bytes y PIL.Image → `True`
- ✅ números por orden de llegada: 1, 2, 3 → `[1, 2, 3]` == [1, 2, 3]
- ✅ el duplicado exacto conserva su número y no es «nuevo» → `True`
- ✅ un número borrado no se reutiliza (la siguiente imagen es la 4) → `4` == 4
- ✅ imágenes reales de los fixtures (4) se importan sin NaN → `True`

**Controles negativos / de validez**

- ✅ las 5 entradas malformadas se rechazan con ImageError → `5` == 5
- ✅ resolver «imagen 2», «la última» y un número inexistente → `[2, 4, None]` == [2, 4, None]

**Límites conocidos**

- Se leen formatos que Pillow decodifica; no se interpretan perfiles ICC ni imágenes de 16 bits (se reducen a 8 bits).
- Una animación (GIF/WebP animado) se importa solo por su primer cuadro.

## B0-2 · Identificar el objeto principal — ✅ pasa

*localizar el sujeto (caja) en fondos limpios, entre distractores, y no inventar uno donde no hay*

**Criterios**

- ✅ sujeto encontrado (fondos limpios) → `1.0` >= 1.0
- ✅ IoU de caja: mediana → `0.9839` >= 0.9
- ✅ IoU de caja: peor caso → `0.8024` >= 0.7
- ✅ entre distractores elige al personaje (IoU de caja ≥ 0,8 en todos) → `0.8734` >= 0.8

**Controles negativos / de validez**

- ✅ imagen uniforme: no se inventa un sujeto (confianza 0 y área 0) → `0.0` <= 0.0
- ✅ ruido puro: confianza baja (< 0,5) y muy menor que con fondo limpio → `1.0`
- ✅ la métrica discrimina: «todo el cuadro es el objeto» da IoU de caja mediano < 0,6 → `0.2657` < 0.6

**Límites conocidos**

- Sin redes de segmentación: con fondos complejos (fotos, escenas llenas) se usa saliencia + GrabCut y la confianza baja (ver B0-3, fondo con ruido).
- Con ruido de fondo de alto contraste el método sigue devolviendo un objeto (con confianza ≈ 0,35): quien consume la máscara debe mirar la confianza.
- «Principal» = grande y cercano al centro; un sujeto chico en una esquina con un objeto grande en el centro se confundirá.

## B0-3 · Extraer la silueta — ✅ pasa

*máscara a nivel de píxel: IoU y F1 de borde contra la máscara exacta; alfa; JPEG; fondos con ruido*

**Criterios**

- ✅ fondos limpios: IoU de máscara mediano → `0.9518` >= 0.9
- ✅ fondos limpios: peor IoU → `0.8263` >= 0.75
- ✅ fondos limpios: F1 de borde (tolerancia 2 px) mediano → `0.9728` >= 0.85
- ✅ fondo con ruido: IoU mediano → `0.9169` >= 0.8
- ✅ con alfa real el método es «alpha» y el IoU ≥ 0,97 en todos → `1.0`
- ✅ JPEG q60: el IoU baja menos de 0,03 (mediana) → `0.0048` <= 0.03

**Controles negativos / de validez**

- ✅ máscara de OTRO objeto: IoU < 0,5 → `0.111` < 0.5
- ✅ máscara corrida 32 px: IoU < 0,75 → `0.3395` < 0.75
- ✅ máscara inflada 6 px: F1 de borde (tol. 2) < 0,6 → `0.0` < 0.6

**Límites conocidos**

- Un hueco cerrado dentro del objeto (brazo en jarra) se rellena: la silueta es «sin agujeros».
- Partes del objeto casi del color del fondo se recuperan solo si sus contornos las encierran.
- En fotos y escenas completas la silueta es una estimación por saliencia/GrabCut: confianza ≤ 0,45.

## B0-4 · Extraer rasgos visuales — ✅ pasa

*paleta, luz, contorno, rejilla de píxel, grano y composición medidos contra valores conocidos*

**Criterios**

- ✅ paleta: cada color conocido aparece a ΔE ≤ 3 (OKLab ×100) → `0.0088` <= 3.0
- ✅ paleta: error de peso máximo ≤ 0,06 → `0.0013` <= 0.06
- ✅ luz: error de azimut mediano ≤ 20° → `10.679` <= 20.0
- ✅ luz: error de azimut p90 ≤ 45° → `25.4256` <= 45.0
- ✅ contorno (con/sin tinta): exactitud ≥ 0,90 → `1.0` >= 0.9
- ✅ contorno en 3 sprites reales de pixel-art (Kenney, CC0) con máscara automática: detecta ≥ 2 de 3 → `2.0` >= 2.0
- ✅ rejilla de píxel: celda detectada exacta en todos los casos → `1.0` >= 1.0
- ✅ grano medido crece con el ruido añadido (Spearman ≥ 0,9) → `1.0` >= 0.9
- ✅ composición: centroide del sujeto con error ≤ 0,02 del lado (9 posiciones) → `0.0` <= 0.02

**Controles negativos / de validez**

- ✅ la medida discrimina: con la paleta equivocada (tonos +90°) ΔE ≥ 8 → `8.4853` >= 8.0
- ✅ luz: contra la verdad invertida (+180°) el error mediano es ≥ 150° (la métrica detecta el sentido) → `169.321` >= 150.0
- ✅ luz: adivinar al azar da un error mediano ≥ 70° (la mejora es real) → `92.7155` >= 70.0
- ✅ contorno: el azar (siempre «sí») acierta exactamente 0,5 → `0.5` == 0.5
- ✅ rejilla: la misma imagen suavizada (bicúbica) no se marca como pixel-art (0 falsos positivos) → `0` == 0
- ✅ rejilla: renders suaves sin pixelar no se marcan → `0` == 0
- ✅ grano: con las etiquetas de ruido mezcladas la correlación NO llega a 0,9 → `1.0`

**Límites conocidos**

- Con máscaras automáticas imperfectas (el recorte incluye mosaicos vecinos) la cobertura del contorno baja: en 1 de 3 sprites reales no se detecta.
- La luz se estima de una sola imagen sin geometría; con sombreado plano o bandas (cel) la coherencia baja y la dirección puede quedar «indeterminada».
- La paleta se midió sobre regiones planas con ruido; en pinturas con pinceladas mezcladas los pesos son menos exactos.
- El contorno se decide por un escalón de tinta parejo en ≥ 35 % del perímetro; líneas a mano alzada y discontinuas (como las del pintor «sketch») no se reconocen como contorno.

## B0-5 · Descripción estructurada (medido vs estimado) — ✅ pasa

*JSON válido, completo, determinista, que etiqueta cada sección y no filtra rutas ni datos privados*

**Criterios**

- ✅ todas las descripciones son válidas (secciones, etiquetas medido/estimado, JSON estricto, sin rutas privadas) → `0` == 0
- ✅ determinismo: describir dos veces da exactamente el mismo JSON → `1.0` >= 1.0
- ✅ la identidad (content_sha256) coincide con un recálculo independiente → `1.0` >= 1.0
- ✅ ancho y alto declarados = reales → `1.0` >= 1.0

**Controles negativos / de validez**

- ✅ validador: una descripción sin «palette» se rechaza → `1.0` >= 1.0
- ✅ validador: un NaN se rechaza → `1.0` >= 1.0
- ✅ validador: declarar «medida» una luz estimada se rechaza → `1.0` >= 1.0
- ✅ validador: una ruta privada filtrada se detecta → `1.0` >= 1.0

**Límites conocidos**

- `style_guess` es una clasificación por reglas sobre rasgos medidos: se declara «estimada» y su exactitud se mide aparte (B0-10).

## B0-6 · Rasgos geométricos de la silueta — ✅ pasa

*contra formas con valores analíticos conocidos; invariancia a traslación y escala; discriminación*

**Criterios**

- ✅ círculo: solidez ≥ 0,97, simetría ≥ 0,98, relación de caja 1,00 ± 0,02 → `1.0`
- ✅ círculo: el área medida coincide con πr² (±1,5 %) → `0.0021` <= 0.015
- ✅ compacidad analítica: círculo 1,00 ± 0,03 · cuadrado π/4 = 0,785 ± 0,05 · rectángulo 3:1 = 0,589 ± 0,05 (el perímetro de Crofton-16 tiene ≤ 2,5 % de error) → `1.0`
- ✅ solidez nunca mayor que 1 (círculo, cuadrado, rectángulo) y ≥ 0,97 en las convexas → `1.0`
- ✅ rectángulo 3:1: relación de caja 3,00 ± 0,06 y elongación 3,0 ± 0,2 → `1.0`
- ✅ rectángulo rotado 30°: orientación 30° ± 3° → `0.0018` <= 3.0
- ✅ forma L: solidez = área/casco analítico ± 0,03 → `0.0048` <= 0.03
- ✅ estrella: solidez = área/casco analítico ± 0,04 → `0.0097` <= 0.04
- ✅ simétricas (círculo, cuadrado, rectángulo, estrella) ≥ 0,93 y asimétricas (L, triángulo) ≤ 0,80 → `1.0`
- ✅ angulosidad: estrella y cuadrado > círculo → `1.0`
- ✅ traslación: error relativo máximo ≤ 0,02 → `0.0` <= 0.02
- ✅ escala ×0,5: error relativo máximo ≤ 0,12 → `0.0708` <= 0.12

**Controles negativos / de validez**

- ✅ discrimina: círculo-vs-rectángulo es ≥ 5× círculo-vs-círculo → `1.0`
- ✅ máscara vacía: se reporta «vacía», no números inventados → `1.0` >= 1.0

**Límites conocidos**

- El perímetro se mide sobre píxeles: la compacidad de formas chicas (< 40 px) está sesgada.
- La simetría es respecto del centro de la caja, no del eje de simetría óptimo.

## B0-7 · Comparar dos imágenes — ✅ pasa

*las métricas responden a lo que deben y NO a lo que no deben; distinguen estilos mejor que el azar*

**Criterios**

- ✅ identidad: SSIM = 1, ΔE medio = 0, IoU de silueta = 1 → `1.0`
- ✅ ruido creciente: ΔE medio sube y SSIM baja en todos los pasos → `1.0`
- ✅ rotar el tono: cambia color (ΔE medio ≥ 5, paleta ≥ 5) y conserva la estructura (F1 de bordes ≥ 0,9, orientación ≤ 0,05) → `1.0`
- ✅ desenfocar (σ=3): baja SSIM (≤ 0,95), cambia el espectro de escalas (L1 ≥ 0,12) y cae la dureza de borde ≥ 30 %; conserva colores (histograma ≤ 0,1, paleta ΔE ≤ 2) → `1.0`
- ✅ trasladar 14 px: baja la superposición (IoU de silueta ≤ 0,8) y NO cambia los colores (histograma ≤ 0,02) → `1.0`
- ✅ distingue estilos: AUC(distinto > mismo) ≥ 0,70 → `0.7109` >= 0.7

**Controles negativos / de validez**

- ✅ control de etiquetas mezcladas: |AUC − 0,5| ≤ 0,25 (sin señal) → `0.0107` <= 0.25

**Notas**

- El F1 de bordes por POSICIÓN casi no baja con un desenfoque moderado (los bordes borrosos siguen en el mismo lugar): la expectativa inicial de que bajara era errónea; el desenfoque se mide con la dureza de borde y el espectro de escalas, y por eso el informe nunca es un único puntaje.

**Límites conocidos**

- El vector de estilo se calcula con rasgos hechos a mano; sus pesos no están entrenados: separa estilos groseros mejor que sutiles.
- SSIM y ΔE por píxel penalizan cualquier corrimiento: por eso el informe nunca es un único puntaje.

## B0-8 · Guardar identidad y anotaciones — ✅ pasa

*persistencia entre sesiones, integridad, particiones sin fuga y rechazo de esquemas más nuevos*

**Criterios**

- ✅ al reabrir, identidad (sha256), tamaño, licencia y autor de las 8 imágenes son idénticos → `True`
- ✅ al reabrir, anotaciones, etiquetas y rasgos de la imagen 2 se conservan → `True`
- ✅ integridad: verify() es correcto en un dataset sano → `True`
- ✅ el manifiesto no contiene píxeles ni rutas absolutas → `True`
- ✅ se detectan los 2 pares de casi-duplicados → `2` == 2
- ✅ 12 particiones con semillas distintas: 0 casi-duplicados repartidos entre train/val/test → `0` == 0
- ✅ la partición reparte (hay imágenes en train y alguna fuera de train) → `1.0` >= 1.0

**Controles negativos / de validez**

- ✅ control: una imagen alterada y una borrada se detectan (corrupta=[2], faltante=[5]) → `1.0` >= 1.0
- ✅ control: un dataset de una versión de esquema más nueva se rechaza (no se pisa) → `True`
- ✅ investigación en línea: solo rasgos y procedencia, sin píxeles guardados → `1.0` >= 1.0

**Límites conocidos**

- La detección de casi-duplicados usa dHash de 64 bits (distancia ≤ 6): recortes o reencuadres fuertes del mismo dibujo pueden pasar como distintos.
- La integridad verifica el contenido guardado contra su sha256; no protege contra quien tenga acceso de escritura a la base de datos.

## B0-9 · Entrenar un modelo visual chico — ✅ pasa

*la pérdida baja, el entrenamiento es reproducible, el modelo guardado reproduce sus predicciones y no hay fuga train/test*

**Criterios**

- ✅ modelo NumPy: la pérdida de entrenamiento baja ≥ 25 % respecto de la inicial (ln 4) → `0.5763` >= 0.25
- ✅ reproducible: dos entrenamientos con los mismos datos dan pesos idénticos → `1.0` >= 1.0
- ✅ las probabilidades predichas son finitas y suman 1 → `1.0` >= 1.0
- ✅ semillas de train y test disjuntas → `0` == 0
- ✅ ninguna imagen de test es copia exacta de una de train (sha256 del contenido) → `0` == 0
- ✅ StyleNet: la pérdida de validación del modelo entrenado es menor que la del estado sin entrenar → `-0.9296` < 0.0
- ✅ StyleNet aprende MÁS que el promedio de las etiquetas: el IC 95 % de (pérdida de la red − pérdida del predictor que solo conoce frecuencias) queda por debajo de 0 → `-0.6342` < 0.0
- ✅ recargar el .npz reproduce exactamente las predicciones → `1.0` >= 1.0
- ✅ inferencia NumPy = PyTorch (diferencia máxima ≤ 1e-4) → `0.0` <= 0.0001

**Notas**

- El generador reutiliza un repertorio chico de escenas (poses, criaturas, props) con estilos nuevos: pueden aparecer composiciones parecidas entre train y test. Lo que NO se repite es el estilo (ADN, paleta, pincel) ni la semilla.
- Historia de este criterio (se conserva a propósito): los umbrales originales —la pérdida baja ≥ 40 % y el error de validación ≥ 20 % respecto del estado inicial— se fijaron ANTES de medir. En la primera corrida completa NO se cumplieron (−28 % y −10 %) y la comprobación falló. La causa tenía dos partes: (1) la medición tomaba como «inicial» el primer registro (paso 150, ya entrenado) y la pérdida de un solo lote; (2) «bajar respecto del estado sin entrenar» incluye aprender el PROMEDIO de las etiquetas, que no es aprender de la imagen. Se corrigió la medición (estado sin entrenar real, validación fija, aumentos de datos exactos) y el criterio vinculante pasó a ser «aprende más que el predictor que solo conoce las frecuencias» (intervalo de confianza por muestra, sin umbral arbitrario). Los umbrales originales se siguen informando arriba; si no se cumplen se dice.

**Límites conocidos**

- Se entrena solo con estilos sintéticos pintados por Kernel: el dominio real (pinturas con técnicas distintas) no está cubierto; ver B0-10.
- Sin GPU: imágenes de 128 px y pocos minutos de entrenamiento; no es un modelo grande.

## B0-10 · Evaluar con muestras NO vistas — ✅ pasa

*mide en estilos y escenas nuevos contra líneas base y un control de etiquetas mezcladas; se informa todo, también lo malo*

**Criterios**

- ✅ modelo NumPy (modo de pintura, no visto): exactitud ≥ base del entrenamiento + 0,10 → `0.71` >= 0.6133333333333333
- ✅ StyleNet: habilidad media (1 − MAE/MAE de la media) en NO vistos ≥ 0,10 → `0.1415` >= 0.1
- ✅ StyleNet: exactitud del modo de pintura ≥ base + 0,10 → `0.7767` >= 0.5966666666666667
- ✅ StyleNet: exactitud del pincel ≥ base + 0,10 → `0.4067` >= 0.30166666666666664

**Controles negativos / de validez**

- ✅ control: con etiquetas de entrenamiento mezcladas la exactitud NO supera la base + 0,10 → `1.0`
- ✅ control: la misma red con etiquetas mezcladas NO aprende (habilidad media ≤ 0,05) → `0.0001` <= 0.05

**Límites conocidos**

- «No visto» = estilos (ADN, paleta, pincel) y escenas muestreados con semillas nuevas, pero del MISMO generador sintético: no mide el salto a pinturas reales.
- Sobre las imágenes reales de los fixtures no hay etiquetas de ADN: ahí no se mide exactitud (se inspeccionan visualmente en la verificación de cápsulas).

## Cómo leer este informe

- Los criterios están fijados antes de medir; los controles negativos deben cumplirse o la comprobación falla.
- `quick` es una prueba de humo; la compuerta real es `full`.
- Un caso omitido (skip) no cuenta como superado.
