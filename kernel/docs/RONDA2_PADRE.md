# Ronda 2 — lo que sumó el chat padre (armario por filas, Resultado 2 del soldado v2)

> Este archivo es del chat padre y NO toca `ESTADO_0.4.md` (lo edita el chat «Réplica»: así no chocan los empujes). El estado por puerta sigue siendo el de `ESTADO_0.4.md`; acá está lo nuevo, con sus números buenos y malos.

## 1. Por qué existe

La auditoría del Resultado 2 del soldado de `427fba5` («en su lugar») midió: cuerpo intacto (0 celdas movidas) y proporciones idénticas, **pero** el 95,6 % de las celdas comunes solo cambió de color, las primeras 14 filas de la cabeza tienen la misma forma (el casco solo está recoloreado) y las únicas siluetas nuevas son una mochila y una escopeta: **pasa las medidas y es el mismo soldado repintado**. El pedido del usuario para el Resultado 2 es otro personaje, de equipo y ropa distintos, con proporciones idénticas, hecho con el estilo de A.

## 2. Qué hay (módulos NUEVOS; no se tocó ningún archivo del chat «Réplica» salvo lo de §6)

| archivo | qué hace |
|---|---|
| `kernel_ai/style/cuerpo_filas.py` | `medir(mask, parts, names)` → **hitos del cuerpo por fila**: corona, mentón, hombros, cintura, entrepierna, rodilla, tobillo, suelo; eje del cuerpo y hacia dónde mira. Sin coordenadas fijas: se calcula del cuerpo que llega. |
| `kernel_ai/style/armario_filas.py` | `vestir_filas(a)` → `(Seen nuevo, info)`. Función pura del **modelo** de A (no abre ninguna imagen): saca lo propio de A que no es cuerpo (casco, careta, fusil), completa lo tapado (cara bajo el casco: 136 celdas; mano bajo el arma: 8; marcadas «inferido») y viste con el atuendo «explorador», **calculando cada prenda desde las filas del cuerpo**. |
| `kernel_ai/style/resultado2_filas.py` | Las **compuertas** (con código propio de medida), el **sello** «repetido sin la imagen» (con sus controles negativos) y la demostración que escribe la evidencia. |
| `armario_filas.para_3d` + `resultado2_filas.solido_filas` | El personaje nuevo en **3D por capas** (`solid/capas.py`): el cuerpo es el de A y cada prenda del armario (sombrero, abrigo, pantalón, botas, guantes, carabina, funda; más el pañuelo y la mochila) es una cáscara con su propia silueta sobre el cuerpo. Mide choques en reposo y en poses, barrido de poses y un control negativo; escribe la hoja de vistas. |
| `tests/test_armario_filas.py` | 14 pruebas, con controles negativos de cada compuerta (una de ellas lenta: el sello). |

Procedimiento (silueta primero): 1) hitos por fila del cuerpo de A; 2) **silueta** nueva = las celdas del cuerpo de A + ala del sombrero, vuelo del abrigo, puños de las botas, carabina y mochila − casco/careta/fusil de A (formas geométricas solo para este boceto); 3) las piezas se pintan de atrás para adelante con el pincel de piezas de `vestir` (domo/plano/cilindro), textura de tela y líneas de separación, contorno de 1 celda del color más usado como borde en A y brillos de 1 celda; 4) los colores base están elegidos de familias de tono que A casi no usa (oliva, verde azulado, vino, arena; A pinta con neutros oscuros, marrones de baja croma, amarillo, rojo y azul) y la paleta se ajusta a lo MEDIDO en A (contraste ×1,3, croma ×1,5, ≤ 1,5 veces sus colores) con una red de seguridad que aleja de A cualquier color a ΔE < 3,2.

Atuendo: sombrero de ala ancha con cinta, cara con ojos 2×2 y pelo atrás, pañuelo, abrigo largo con solapas y camisa, cinturón con hebilla, bandolera con balas de latón, pantalón, botas con puño, guante y funda en la mano de atrás, carabina de palanca (llega hasta la misma celda de la izquierda que el arma de A), mochila con manta enrollada y cantimplora (queda toda adentro de la grilla, con una columna libre).

## 3. Resultado medido (soldado → «explorador»), `demo/replica/resultado2/filas/`

Todas las compuertas ✓ con medidas que **pueden fallar** (cada una tiene su control negativo en `tests/test_armario_filas.py`):

| compuerta | A → B | límite |
|---|---|---|
| proporciones en celdas (alto, ancho, filas de cabeza / tronco / piernas, ancho de hombros) | 57×38, 18, 20, 21, 21 → **idénticas (0 celdas de diferencia)** | 0 |
| mismo medidor del chat «Réplica» (`V.proporciones`) | diferencia máxima 0,0 | ≤ 4 % |
| cuerpo intacto | 1138 celdas de A → 1064 conservadas, 74 quitadas (casco/careta/fusil), 239 agregadas; **0 celdas con otra parte** | 0 |
| silueta nueva (IoU) | **0,773** con A (0,489 con la vaquera) | ≤ 0,85 |
| paleta compartida | 0,179 por celdas (0,042 por colores) con A; 0,056 / 0,083 con la vaquera | ≤ 0,35 |
| partes (Jaccard de nombres) | 0,769 | ≤ 0,85 |
| una sola pieza | 1 componente | 1 |
| prendas con silueta propia (celdas fuera de la silueta de A) | 5: mochila 95, manta 69, cantimplora 36, falda del abrigo 18, ala 16 | ≥ 5 |
| control «solo recoloreado» (A con otros colores) | **falla** novedad (IoU 1,0) | tiene que fallar |
| estilo: distancia de descriptores de pixel art | **0,205** A→B contra 0,43 A→vaquera (otro estilo) y 0,296 del R2 de `427fba5` | B < control |
| sello «sin la imagen» | misma firma ×3 (imagen presente / borrada / basura), 0 imágenes abiertas, 0 hallazgos del árbol de sintaxis; los dos tramposos (abre un archivo; lee la imagen al ejecutar) **son marcados** | ✓ |

Auditoría independiente (`scratchpad/audit/audit_b_final.py`, desde los PNG, sin pasar por el generador): IoU de siluetas 0,753 (antes de acotar la mochila; ahora 0,773), 1 componente, alto 57 y ancho 38 sin la mochila (0,6667 = el de A), colores de B a ΔE < 2,5 de alguno de A: 1 de 24; **0 de 1064 celdas comunes conservan el color de A** (en `427fba5`: 95,6 % solo recoloreadas).

### 3.b El mismo personaje en 3D: cuerpo → ropa → pincel (`soldado_nuevo_3d_vistas.png`, `soldado_nuevo_3d_medidas.json`)

El cuerpo es el de A (1007 celdas: 1006 visibles + 1 inferida bajo el pañuelo; de las 1138 de A, 74 eran casco, careta y fusil y 58 quedan bajo el pañuelo) y cada prenda tiene su **propia silueta y su cáscara**: sombrero (154 celdas), abrigo (480, partido por hueso: torso, brazos y vuelo sobre los muslos), pantalón (88), botas (113), guantes (28), carabina (92, cuelga afuera del cuerpo), funda (12), pañuelo y mochila. Hoja: frente, ¾, costado, espalda y dos poses con el empuje de la tela.

| medida (con control negativo) | resultado |
|---|---|
| IoU del frente 3D contra la grilla 2D | **0,988** |
| choques cuerpo↔ropa en reposo (`atraviesa` / `invade`) | **0 / 0**; inclinado: 0 |
| control: el abrigo hundido 6 px | **245** vértices atraviesan (en su lugar: 0) → la medida puede fallar |
| texturas vacías o blancas fuera de la paleta | ninguna |
| **pose «paso» (piernas abiertas)** | **64 vértices invaden y el empuje de la tela NO los resuelve** (pantalón y botas de las dos piernas) |
| **barrido de 30 poses al azar** | **21 limpias = 70 %** (el sólido de la réplica vestida por el chat «Réplica» da 83 %) |
| textura de la espalda | **93 % derivada del frente** (ninguna imagen muestra la espalda; está marcado «inferido») |

Lo malo, dicho: las dos piernas comparten la misma profundidad y, al abrirse, un muslo entra en la cáscara del pantalón de la otra; `capas.resolver` solo corre piezas en z y no alcanza. Y el 3D sale de una silueta de **perfil** tomada como si fuera de frente (el soldado mira a la izquierda): de espalda la mochila aparece al costado y de costado el torso son elipses apiladas. La falta de volumen real es del modelo 3D («globo» inflado de la silueta), no de las prendas.

Cambio en `solid/capas.py` (único archivo del chat «Réplica» tocado en esta ronda, y solo **agregando**): `ROPA` suma sombrero, abrigo, pantalón, botas y guantes (sombrero rígido como el casco, abrigo suelto como el chaleco), `construir(..., prendas={nombre: máscara})` acepta prendas que se **superponen** a las etiquetas del cuerpo (el abrigo cubre el torso sin borrarlo) y una prenda sin celdas ya no rompe. Sin `prendas`, todo da lo mismo que antes (lo fija una prueba con el soldado original: 10 piezas, todas de cuerpo).

### 3.c Prendas OBSERVADAS de los originales (`character/solid/observadas.py`, `demo/replica/solido_observado/`)

Antes, el sólido en capas de una imagen ORIGINAL decía «no deja separar prendas» (`prendas: []`) porque `seer` solo da partes genéricas del cuerpo. Ahora `observar(seen)` lee las prendas **de lo que se ve**:
regiones (componentes de lo que no es contorno, si el sprite tiene un contorno de un solo color; familias de color, si no) + reglas por región con los hitos por filas de `style/cuerpo_filas.py` y clases de color
(piel de tono durazno, color vivo, marrón, gris). `capas.construir(seen, prendas=...)` las pone encima del cuerpo sin borrarlo, y `extras.solido` las usa para las imágenes originales.

| personaje | prendas observadas | cómo se midió |
|---|---|---|
| **Soldado** (con contorno) | `casco` 192 celdas, `fusil` 189 (con caño), `bolsillo` 49 (el dorado de la cadera), `rodilleras` 38 | **IoU contra una anotación a mano hecha ANTES de correr el detector** (celdas interiores, sin contorno): casco **0,912**, bolsillo **1,000**, rodilleras **0,941**, fusil **1,000** (fusil solo hasta la columna 27: más atrás se mezcla con las manos y el torso). Puerta 0,90 (`tests/test_observadas.py`). Control negativo: la misma anotación corrida 2 celdas da por debajo de la puerta en las cuatro; con los hitos del cuerpo mal puestos (mentón +9) el casco deja de coincidir. |
| **Vaquera** (sin contorno) | `sombrero` 1150, `chaleco` 916, `cinturon` 291, `bolsillo` 255 (la funda), `pantalon` 2513, `botas` 751, `fusil` 483 (la pistola) | **Sin anotación**: solo controles de consistencia que pueden fallar (sin piel en la ropa ≤ 2 %, botas ≥ 95 % marrón, orden vertical sombrero < chaleco < cinturón < pantalón < botas, sombrero 64 celdas contra 30 de cara, y control con la cintura corrida 30 filas). A ojo (×4) se leen bien; no es una puerta contra la verdad. |

Sólido en capas con esas prendas (`soldado_3d_observadas_*`, `vaquera_3d_observadas_*`): IoU del frente 3D contra la grilla 0,987 (soldado) y 0,994 (vaquera), 0 choques en reposo, 0 texturas vacías, control (la pieza más
grande hundida 6 px) da 272 y 1352 celdas que atraviesan (en su lugar: 0).

**Lo que NO está bien**
- **Las poses de la ropa de la vaquera original son malas:** pose «paso» deja **1331** celdas invadidas sin resolver (`pantalon@thigh/shin` y la funda), «inclinado» 44, y solo **12 de 30 poses al azar quedan limpias (40 %)**
  (soldado: 25 de 30 = 83 %; en «paso» quedan 10 por las rodilleras). El JSON lo dice con `ok_en_poses: false` en los dos. El pantalón observado es una sola pieza ancha que se parte por hueso y se pisa en la entrepierna.
- **La regla de las rodilleras la cambié DESPUÉS de ver la anotación:** la primera versión (manchas más claras que la tela) daba IoU 0,48 porque agregaba la correa marrón de abajo; la regla de ahora pide «gris» y da 0,941.
  No es una verificación independiente (el soldado es el único con anotación y se usó para afinar). La correa también podría ser parte de la rodillera: es una decisión de lectura, no un hecho.
- **Telas oscuras del color del contorno** (chaleco, pantalón, pasamontañas, guantes, botas del soldado) no se distinguen del contorno por color: **no se separan ni se inventan** (la nota lo dice). El soldado queda con 4 prendas, no con 9.
- La piel «de tono durazno» y el color vivo (croma ≥ 9) se calibraron con la paleta de la vaquera y el soldado; un personaje de otra piel (o con ropa del tono de la piel) puede fallar. Las reglas de pintura sin contorno
  (botas por «marrón desde la rodilla», funda, pantalón, chaleco) están miradas en **un solo** personaje; con otro dan lo que den y las notas del informe dicen qué se usó.
- Las etiquetas de parte de `seer` son flojas en la vaquera (el brazo levantado es «cabeza»): el chaleco queda sin las mangas y el arma arrastra un poco de puño y de contorno del antebrazo.
- Dos celdas de color de fondo entre las piernas del soldado (`#296b8b`, `#327e9e`, 10 celdas) entran como personaje (error de `seer`): se ven como un arco azul entre las botas en el 3D. No se tocó.
- El 3D sigue siendo el «globo» inflado de la silueta: las prendas observadas se ven bien de frente, pero de costado son láminas anchas.

## 4. Lo que NO está bien (se dice, no se esconde)

- **Solo anda con el soldado.** Los hitos salen de las etiquetas de parte de `seer`. En la **vaquera** (brazo levantado hasta el sombrero, «cabeza» de 60 filas) el mentón cae en la fila 79, el resultado queda mal a ojo y las compuertas lo marcan (hombros: 7 celdas de diferencia; 56 celdas con otra parte): lo fija `test_limite_medido_la_vaquera_no_pasa_y_las_compuertas_lo_dicen`. Para la vaquera sigue valiendo el Resultado 2 del chat «Réplica». Mejora pendiente: hitos que no dependan de las etiquetas (silueta + color) y una cobertura de cabeza sin ala.
- **Estilo parecido, no idéntico:** B tiene más croma (3,6 contra 2,0), más contraste (35,7 contra 27,4), 24 colores contra 16, más brillos de 1 celda (0,92 % contra 0,53 %) y más «armonía» (51,8 contra 37,7). Es el ajuste que deja pasar la compuerta de paleta nueva; se puede afinar.
- **Volver a «ver» B con `seer`** da otras etiquetas (cabeza de 21 filas contra 18 por mi etiquetado, porque el pañuelo y el ala se parecen a la cabeza): la proporción vale por las celdas del cuerpo de A, que son las mismas, no por una etiqueta que reconstruya otro programa.
- A ojo (×8): se lee como un explorador y no como el soldado, pero la falda del abrigo tiene manchas claras grandes (textura), las botas son chicas, la funda de la mano de atrás casi no se distingue y el pelo de atrás es una mancha. El borde de la imagen limita la mochila (50 columnas de grilla).
- La silueta es la de A **más** accesorios: con las proporciones idénticas el IoU no puede bajar mucho más sin cambiar el volumen del cuerpo (capa, poncho, hombreras grandes); no se probó.

## 5. Cómo se usa

```
cd kernel
python -m kernel_ai.style.resultado2_filas tests/fixtures/refs_usuario ../demo/replica/resultado2/filas     # genera PNG ×8, mapa de prendas, JSON con todas las medidas
```
```python
from kernel_ai.style import armario_filas as AF, resultado2_filas as RF
b, info = AF.vestir_filas(a)                     # a: Seen del original (solo se usa su modelo)
g = RF.compuertas(a, b, info, otros=[vaquera])   # g["ok"] + una entrada por compuerta
s = RF.sellar_filas(a, "ruta/a/la/imagen.jpg", carpeta_de_trabajo)   # ok = misma firma ×3 y 0 imágenes abiertas
```

## 6. Cambios fuera de los módulos nuevos

1. `kernel_ai/character/solid/capas.py`: aditivo (ver §3.b; `cinturon` se agregó a `ROPA/CUELGA/SUELTA` para las prendas observadas de la vaquera).
3. `kernel_ai/character/replica/extras.py::solido`: para las imágenes originales llama a `observadas.observar` y le pasa las prendas a `capas.construir(prendas=)` (10 líneas; si falla lo dice en `prendas_observadas.error` y sigue con el cuerpo solo). El JSON suma `prendas_observadas` y la `nota_prendas` cambia.
2. `packaging/termux/install-termux.sh`: `pkg update` y `pkg install` se reintentan 4 veces con espera creciente. Motivo medido: en el CI de `427fba5` el trabajo «Android (Termux en un contenedor x86_64)» cayó a los 40 s con `429 Too Many Requests` de un espejo de Termux (`mirror.textcord.xyz`); Termux elige un espejo al azar en cada `pkg` y cada intento vuelve a elegir. Es un error externo y pasajero, no del código; el mismo reintento sirve a quien instala en un teléfono. Probado la lógica del reintento en local (falla dos veces y anda a la tercera; agota 4 y devuelve error); **el efecto real solo lo muestra el CI**.

## 7. Qué sigue (paquetes del padre)

~~C~~ hecho en esta ronda (§3.c, con lo que falta: ropa de la vaquera en poses, más personajes anotados, telas oscuras). D (GLB con PBR + capturas de Godot) lo tomó el chat «Réplica»; queda abierto el 3D de la realista (partes pintadas como prendas sobre un cuerpo inferido). E: auditar cada empuje, reescribir el cuerpo del PR #5 con todas las métricas malas, higiene final y entrega.
