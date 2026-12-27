# Ronda 2 — lo que sumó el chat padre (armario por filas, Resultado 2 del soldado v2)

> **Diario largo (≈ 37 mil tokens): no se lee entero.** Cada sección con su rango de líneas está en `traspaso/INDICE_DOCS.md` y el estado final resumido, en `traspaso/ENTRADA.md`.

> Este archivo es del chat padre y NO toca `ESTADO_0.4.md` (lo edita el chat «Réplica»: así no chocan los empujes). El estado por puerta sigue siendo el de `ESTADO_0.4.md`; acá está lo nuevo, con sus números buenos y malos.

## 1. Por qué existe

La auditoría del Resultado 2 del soldado de `427fba5` («en su lugar») midió: cuerpo intacto (0 celdas movidas) y proporciones idénticas, **pero** el 95,6 % de las celdas comunes solo cambió de color, las primeras 14 filas de la cabeza tienen la misma forma (el casco solo está recoloreado) y las únicas siluetas nuevas son una mochila y una escopeta: **pasa las medidas y es el mismo soldado repintado**. El pedido del usuario para el Resultado 2 es otro personaje, de equipo y ropa distintos, con proporciones idénticas, hecho con el estilo de A.

## 2. Qué hay (módulos NUEVOS; no se tocó ningún archivo del chat «Réplica» salvo lo de §6)

| archivo | qué hace |
|---|---|
| `kernel_ai/style/cuerpo_filas.py` | `medir(mask, parts, names)` → **hitos del cuerpo por fila**: corona, mentón, hombros, cintura, entrepierna, rodilla, tobillo, suelo; eje del cuerpo y hacia dónde mira. Sin coordenadas fijas: se calcula del cuerpo que llega. |
| `kernel_ai/style/armario_filas.py` | `vestir_filas(a)` → `(Seen nuevo, info)`. Función pura del **modelo** de A (no abre ninguna imagen): saca lo propio de A que no es cuerpo (casco, careta, fusil), completa lo tapado (cara bajo el casco: 136 celdas; mano bajo el arma: 8; marcadas «inferido») y viste con el atuendo «explorador», **calculando cada prenda desde las filas del cuerpo**. |
| `kernel_ai/style/resultado2_filas.py` | Las **compuertas** (con código propio de medida), el **sello** «repetido sin la imagen» (con sus controles negativos; parametrizable por módulo y función: `SELLO_ARMADURA`), las demostraciones que escriben la evidencia (`demo`: el explorador; `demo_armadura`: la caballera) y el producto (`vestir_imagen_filas(armario=)`, `vestir_con_armadura`). |
| `armario_filas.para_3d` + `resultado2_filas.solido_filas` | El personaje nuevo en **3D por capas** (`solid/capas.py`): el cuerpo es el de A y cada prenda del armario (sombrero, abrigo, pantalón, botas, guantes, carabina, funda; más el pañuelo y la mochila) es una cáscara con su propia silueta sobre el cuerpo. Mide choques en reposo y en poses, barrido de poses y un control negativo; escribe la hoja de vistas. |
| `tests/test_armario_filas.py` | 14 pruebas, con controles negativos de cada compuerta (una de ellas lenta: el sello). |
| `kernel_ai/style/armario_armadura.py` + `tests/test_armario_armadura.py` | La **caballera** (§3.k): el Resultado 2 de la VAQUERA por filas. `anclas(a)` mide en el modelo de A (coronilla, eje, puño levantado, mano de abajo, cara por color de piel) y calcula una sola traslación; `vestir_armadura(a, paleta=, semilla=)` → `(Seen nuevo, info)` con la misma forma que `vestir_filas`, así que las compuertas y el sello sirven tal cual; `NoSeVeste` dice qué ancla no calza y por cuánto. 28 pruebas, 13 mutantes del módulo muertos. |
| `kernel_ai/style/ropa_pintada.py` | **R2 de una imagen PINTADA** (la realista): `disenar(A, mk)` deja el cuerpo (cara, pelo, cuello, piel de las manos) con los píxeles intactos y pinta ropa y equipo nuevos por capas (abrigo, boina, linterna, bolso y bandolera); `ajustar_estilo` fija los mandos midiendo el vestido original; `medir` y `_controles` son las compuertas con sus controles negativos; `demo(modelo, salida)` lo repite todo (calibra sola y lo ajusta a pinceladas con el pintor de siempre). Ver §3.e. |
| `tests/test_ropa_pintada.py` | 13 pruebas rápidas con un personaje sintético (cuerpo intacto, una pieza por prenda, la linterna toma el eje del revólver, no queda vestido viejo, no es solo recoloreado, grano reproducible, partes que faltan, calibración con su borde de grilla, culata y ala del cuello —con control de piel—, islas sueltas, regiones del informe, antialias a subpíxel, bolso y bandolera con su interruptor) y una lenta con la realista de verdad. Los mutantes del módulo (lista en §3.e) las hacen fallar una por una. |
| `kernel_ai/character/solid/verdad.py` + `tests/fixtures/cuerpo_cc0/` | **Verdad de cuerpo** (§3.g): una malla humana real CC0 (MakeHuman) para medir el costado del 3D por capas con una vista que no usó: `evaluar` (IoU a 30/45/60/90° con controles), `secciones` (profundidad ÷ estatura medida), `perfil_relativo`/`aplicar_perfil` (propuesta medida), `grosor_por_altura`, `medir_un_perfil` (todo lo que se le mide a un `construir`), la guarda `plausibilidad` + `COTAS` + `ASPECTO_HUMANO`/`piezas_humanas` (§3.h) y `evidencia`. |
| `tests/test_verdad_cuerpo.py` | 19 pruebas con controles negativos (3D plano, ángulo equivocado, perfil de otro hueso, cabeza grande, perfil exagerado, pieza corrida o gruesa, perfil sobre dibujos); 13 de 14 mutantes del arnés muertos (el que vive es equivalente) y 10 de 10 de la guarda. |
| `tools/perfiles_3d.py` + `tests/test_perfiles_3d.py` | **Regenera la evidencia de §3.h con un solo comando** (`python tools/perfiles_3d.py SALIDA`): mide los constructores de 3D de cuerpo (inflado, antropométrico del chat «Réplica», mi perfil relativo sin y con guarda) con `verdad.medir_un_perfil` y escribe `perfiles_medidos.json` + `hoja_dibujos_perfiles.png`; `control_plano` es el control negativo (el 3D sin grosor tiene que salir mal). 5 pruebas (≈ 25 s). Lo puede correr cualquiera que cambie un perfil. |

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
- **Las poses de la ropa de la vaquera original son malas:** pose «paso» deja **1274** celdas invadidas sin resolver (`pantalon@thigh/shin` y la funda; eran 1331 antes de sacar del cuerpo lo que sobresale, §3.d), «inclinado» 44, y solo **12 de 30 poses al azar quedan limpias (40 %)**
  (soldado: 25 de 30 = 83 %; en «paso» quedan 10 por las rodilleras). El JSON lo dice con `ok_en_poses: false` en los dos. El pantalón observado es una sola pieza ancha que se parte por hueso y se pisa en la entrepierna.
- **De dónde salen esas celdas (medido con `penetraciones(desglose=True)`):** en «paso» el pantalón de cada pierna recibe sobre todo a **la otra pierna** (muslo derecho dentro del pantalón del izquierdo 472, el inverso 354, pantorrillas 98 y 90; cifras de `capas.penetraciones(desglose=True)`) y el antebrazo izquierdo
  dentro de la funda (162) y del pantalón (41) (el JSON de cada pose trae `quien_choca`: pieza → parte del cuerpo → vértices). O sea que **el cuerpo ya se pisa a sí mismo**: con los muslos girados en el plano alrededor de las caderas, los dos muslos rígidos —a la misma profundidad— se cruzan junto a la entrepierna (173 vértices del muslo izquierdo dentro del derecho, 70 en las pantorrillas), y el brazo
  de la pose se mete en la cadera. Es un problema de la POSE y del esqueleto rígido (sin piel que se funda en la entrepierna), no de dónde está la ropa; la medida de choques de la ropa lo cuenta igual porque lo que mide es «cuerpo dentro del volumen de la prenda». No se arregló.
- **La regla de las rodilleras la cambié DESPUÉS de ver la anotación:** la primera versión (manchas más claras que la tela) daba IoU 0,48 porque agregaba la correa marrón de abajo; la regla de ahora pide «gris» y da 0,941.
  No es una verificación independiente (el soldado es el único con anotación y se usó para afinar). La correa también podría ser parte de la rodillera: es una decisión de lectura, no un hecho.
- **Telas oscuras del color del contorno** (chaleco, pantalón, pasamontañas, guantes, botas del soldado) no se distinguen del contorno por color: **no se separan ni se inventan** (la nota lo dice). El soldado queda con 4 prendas, no con 9.
- La piel «de tono durazno» y el color vivo (croma ≥ 9) se calibraron con la paleta de la vaquera y el soldado; un personaje de otra piel (o con ropa del tono de la piel) puede fallar. Las reglas de pintura sin contorno
  (botas por «marrón desde la rodilla», funda, pantalón, chaleco) están miradas en **un solo** personaje; con otro dan lo que den y las notas del informe dicen qué se usó.
- Las etiquetas de parte de `seer` son flojas en la vaquera (el brazo levantado es «cabeza»): el chaleco queda sin las mangas y el arma arrastra un poco de puño y de contorno del antebrazo.
- Dos celdas de color de fondo entre las piernas del soldado (`#296b8b`, `#327e9e`, 10 celdas) entran como personaje (error de `seer`): se ven como un arco azul entre las botas en el 3D. No se tocó.
- El 3D sigue siendo el «globo» inflado de la silueta: las prendas observadas se ven bien de frente, pero de costado son láminas anchas.

### 3.d 3D de imágenes PINTADAS: la realista (`character/solid/pintadas.py`, `demo/replica/solido_pintada/`)

**Lo que estaba roto (medido en `92a47a9`):** el modo «3D» de la app sobre la imagen del render (la mujer del vestido verde) corría `seer.see(imagen)`, que recorta con el supuesto del pixel art (un fondo liso que se resta). En un render con baño y azulejos
eso no separa nada: el «personaje» incluía la pared de azulejos, faltaba el vestido y las partes del cuerpo no eran un cuerpo (**torso 1,3 % de la silueta, brazo derecho 0,0 %, una pierna 46 %**). Igual salía `hecho: True` con un **IoU de 0,98**,
que se compara contra esa misma silueta equivocada (por construcción: no prueba nada). Imagen del antes: `antes_sin_silueta_vistas.png` (una lámina de azulejos en vez de una persona).

**Qué hay ahora**
1. **Compuerta que puede fallar** (`pintadas.creible`): cada parte tiene que ocupar una fracción razonable de la silueta (mínimos 4 % cabeza, 8 % torso, 1 % brazos, 3 % piernas; ninguna más del 40 %). Sin silueta, `solido` rechaza el render **con las cifras**
   («el torso es el 1,3 % de la silueta (mínimo 8 %); el brazo derecho es el 0,0 %…») y no arma ni escribe nada. Los dos sprites pasan (brazo más chico 2,1 %). Control negativo en las pruebas: borrar el torso de las partes la hace fallar.
   **Honestidad:** los umbrales salen de 3 imágenes (2 sprites que pasan y 1 render que no); sirve para no declarar «hecho» una basura, no es una prueba general de que algo sea un cuerpo.
2. **Silueta de la réplica pintada** (`extras.solido(mask=)`): `seer.see(imagen, character_mask=silueta, grid_hint={"cell": 1})` reparte el cuerpo (cabeza 20,7 %, torso 31,3 %, brazos 6,8 y 2,0 %, piernas 11,2 y 16,6 %). El servidor se la pasa cuando la réplica de esa imagen es
   «painted» (`_mascara_si_pintada`; la silueta es la misma que usa el trabajo `replica`, factorizada en `_silueta_pintada` y probada).
3. **Colores reales** (`capas.construir(rgb=imagen)`): cada pieza se pinta con los colores de la imagen y no con una paleta de ≤ 64 colores (que la vuelve un afiche). Error de color del frente 3D contra la imagen, dentro de la silueta (44 781 px):
   **4,79 de 255 por canal (p95 15,9) con los colores reales; 6,73 (p95 20,5) con la paleta de 64** (control). No es exacto al píxel: el frente se re-muestrea al renderizar.
4. **Prendas del boceto de partes** (`ropa_de_boceto`): el boceto de la réplica ya separa el vestido (22 540 celdas → `abrigo`), las mangas (12 064 → `manga`, prenda nueva en `capas.ROPA`: cada trozo sigue a SU hueso), el cuello con broche (2 063 → `cuello_tela`) y el revólver
   (1 157 → `fusil`); cara, pelo, manos y cuello quedan como cuerpo. **Sin boceto no hay prendas** (en la app no hay boceto de partes de una imagen nueva): queda el cuerpo solo, con los colores reales, y la nota lo dice.
5. **Las piernas bajo un vestido largo no se ven** (el boceto tiene un vestido): `construir(bloquear=)` las hace seguir al torso como un bloque y no se les piden poses (`huesos_bloqueados` en el JSON; el barrido de poses las excluye).
6. **El caño que sobresale no es cabeza** (`construir`): lo que cuelga afuera (fusil, mochila) y está a más de 3 celdas del resto del personaje no tiene cuerpo detrás. El revólver salía **dos veces** en el ¾ (el caño que `seer` etiquetó «cabeza» y la prenda); ahora una.
7. **Tiempo:** el barrido de 30 poses sobre 44 781 celdas tardaba **290 s** (en un teléfono sería mucho peor); ahora 10 poses con más de 20 000 celdas: **65 s** aquí (no medido en un teléfono).

**Medidas del 3D de la realista** (reposo, silueta y boceto): IoU del frente 0,9994 (**por construcción**, dicho en el JSON como `nota_iou`), 0 choques en reposo, ninguna textura vacía. Poses: «paso» de brazos 0 choques; «inclinado» (torso +12°, cabeza −8°) **257 celdas** sin resolver
(`cuello_tela@head`, `cuello_tela@forearm_R`, `manga@forearm_R`, `abrigo@head`); barrido de 10 poses de brazos: **1 limpia (10 %)**.

**Lo que NO está bien**
- Las poses de esta imagen no andan: 1 de 10 poses de brazos limpia, y con la cabeza o el torso girados la ropa choca. Causa medida: las etiquetas de parte de `seer` en el render son flojas (la manga levantada y parte del revólver quedan etiquetadas «cabeza»;
  el vestido es «piernas»), así que pedazos de manga giran con la cabeza.
- El frente se parece (cara, ojos, broche, textura del vestido, revólver) pero **el 3D es un busto inflado de la silueta**: de costado es una lámina ancha; la **espalda es derivada del frente** (la nuca es un relleno de pelo con un fantasma de la cara); la parte inferior del vestido es una falda rígida.
- En la vista de ¾ quedan **fragmentos sueltos** junto al revólver y en el borde izquierdo (celdas de mano/manga cuyo hueso no las cubre).
- Las prendas dependen del boceto de partes (límites «a ojo» del boceto, no de la imagen). Para una imagen pintada nueva, Kernel arma solo el cuerpo con los colores reales.
- `solido.glb` y `solido_pbr.glb` de esta imagen pesan **10,7 MB cada uno** (no se suben al repo; la hoja y las medidas sí). En un teléfono con poca memoria pueden ser pesados.
- No se probó en Godot ni en una GPU real; las capturas de Godot (Forward+ / Mobile) son las de la vaquera del otro chat.

### 3.e R2 de una imagen PINTADA: la realista con ropa y equipo nuevos (`style/ropa_pintada.py`, `demo/replica/resultado2/realista/`)

Lo pedido: «Resultado 2 = solo el estilo puesto a prueba con otro personaje, de equipo y ropa distintos y proporciones idénticas», con la guarda de novedad del plan (silueta ≤ 0,85 de IoU con el original, otro conjunto de partes, otra paleta). Qué hay: el **mismo cuerpo** de la réplica R1 (cara, pelo, orejas, cuello y piel de las manos) con ropa y equipo nuevos: abrigo largo bordó de doble botonadura con cuello alto, mangas entalladas y falda en campana, cinturón con hebilla y pespuntes, botones de latón, puños de cuero, boina de paño, una **linterna** en lugar del revólver (el tubo sigue por detrás de los dedos) y un **bolso de cuero con bandolera** que cruza el pecho. Hoja: `img2_realista_R1_R2_hoja.png` (original | R1 | R2); el R2 es `img2_realista_R2_replica.png` y es el **repintado de un modelo de pinceladas** (`img2_realista_R2.replica.json.gz`, 191,568 pinceladas), no un bitmap.

Procedimiento, de la silueta al detalle (todo calculado de las PARTES del modelo y de sus anclas —mentón, cintura, cuello—, no de coordenadas fijas):
0. **Qué es «el cuerpo».** Cara, pelo, orejas, cuello y la piel de las manos, con los píxeles de la réplica. Tres cosas que el boceto mete ahí y NO son cuerpo se reemplazan (se vieron a ojo con el zoom, no se supusieron): la **culata del revólver** (una mancha oscura y neutra de ≈ 140 px dentro de la mano; la piel, aun en sombra, es rojiza), el **ala clara del cuello blanco** del vestido viejo (blanco o con tinte menta: en esta imagen la piel del cuello tiene g − r ≤ 9 y el ala ≥ 10) y las **islas** que quedan sueltas al sacar el ala (3 px de la costura oscura del cuello viejo, de menos de 12 px). Mutantes sin cualquiera de las tres reglas, o con umbrales mal puestos, hacen fallar su prueba. Cuerpo del objetivo: 5,238 px (el primer intento, con solo las dos primeras reglas, 5.254).
1. **Silueta nueva.** La cintura es el codo de la mano que sostiene el objeto; la ropa vieja se corta en el mentón (el polígono del vestido trae el halo de la silueta alrededor del pelo). Mangas entalladas (se talla 4,5 px la franja exterior de la manga vieja), falda en campana (hasta +22 px a cada lado en el ruedo), solapa alta. Lo que la ropa vieja tapaba y la nueva no (franjas de manga, el revólver) se completa con la pared: el vecino más cercano de afuera, suavizado y con grano.
2. **Relieve y luz.** Cúpula inflada de la silueta + pliegues radiales desde la cintura + arrugas de codo y de pecho; luz clave arriba a la izquierda; oclusión ambiental; y **luz heredada** (`forma`): la luz de baja frecuencia del vestido original, normalizada pieza por pieza (la forma del cuerpo y la luz son del cuerpo; el color y la tela son de la prenda).
3. **Color.** Rampa apagada (la escena es de croma bajo) con las sombras tirando al verde de la escena.
4. **Grano del estilo.** Se mide el espectro radial de potencia del residuo de alta frecuencia en el **interior** del vestido (a más de 5 px de su borde, donde el residuo sería el borde y no la tela) y se sintetiza ruido con ese espectro: sin costuras ni repeticiones (el primer intento copiaba parches del vestido y dejó rayas verticales: se descartó).
5. **Bordes con antialias a subpíxel.** El contorno de las máscaras (abrigo, puños, boina) tiene escalones de hasta medio píxel; se desenfoca la máscara y se lee la distancia con signo al contorno de 0,5. Sobre rectas inclinadas el error de posición del borde baja de **0,29 px (máscara dura) a 0,14 px** (medido; la prueba lleva el control «alfa = máscara dura», que no mejora nada).
6. **Detalles con su relieve:** puños que siguen el contorno de la mano, costura con luz, cinturón con borde antialias, hebilla, botones con sombra y brillo, forro del cuello (sombra sobre la TELA que rodea el cuello; la piel no se toca), boina con cerco que se pega a la cabeza (baja a los lados, sube al frente) y no toca la cara, linterna con rosca, aro y lente.
7. **Equipo con silueta propia** (`_bolso_y_correa`): bolso de cuero a caballo del borde derecho del abrigo, a la altura de la cadera (solapa con borde curvo, puntadas, hebilla de latón, sombra proyectada sobre el abrigo y la pared) y bandolera que sube en diagonal por el pecho y se hunde en la sombra del cuello. Es lo único que baja la silueta de 0,85 sin tocar el cuerpo (ver los dos intentos). Tiene su propio generador de azar: apagarlo (`equipo_nuevo=False`) deja el resto de la imagen idéntico (prueba).
8. **Calibración** (`ajustar_estilo`, la hace la propia corrida: grilla de 144 combinaciones, ≈ 2,5 min): busca los mandos (grano, relieve, luz, forma) que acercan los descriptores retenidos de la **tela** (sin cinturón, botones, costura, puño, correa ni bolso) a los del vestido original. Elegidos por la corrida, no a mano: grano 0.25, relieve 0.4, luz 0.8, forma 0.9 (residuo 0,0321; el peor de la grilla 0,2990). **El mejor cae en el borde de la grilla en relieve (min), forma (max)**: la métrica seguiría bajando con menos relieve, pero no se persiguió, porque no ve los pliegues y el abrigo quedaría liso (a ojo ya se ve más lisa que el primer intento). Cambiar el equipo cambia qué tela se mide: con los mandos del primer intento (0,3 / 0,9 / 0,6 / 0,8) el diseño con bolso daba 0,097 (justo bajo la puerta de 0,10) y la recalibración lo bajó a 0,0321.
9. **A pinceladas.** El objetivo se ajusta con el pintor de siempre (`pintado.fit`, 304 s) y se **sella** repintando el modelo sin la imagen: `verify` da la misma firma ×3 (presente / borrada / basura) y 0 archivos ajenos abiertos. `demo()` repite todo y da el **mismo SHA-256 del modelo y la misma imagen byte a byte** que una corrida directa del ajuste (comprobado en una corrida anterior del mismo procedimiento).

**Dos intentos, medidos** (el plan pide la guarda de novedad: silueta ≤ 0,85 de IoU con el original):

| | intento 1: solo ropa, boina y linterna (`intento1_solo_abrigo/`, `disenar(equipo_nuevo=False)`) | intento 2 (final): + bolso y bandolera |
|---|---|---|
| IoU de la silueta con la original | **0,8707** — NO cumple | **0,8385** — cumple (≤ 0,85) |
| IoU solo de prendas y equipo (sin el cuerpo, idéntico a propósito) | 0,8203 | 0,7865 |
| píxeles de silueta (original → nueva) | 45,474 → 47,343 | 45,474 → 49,249 |
| paleta compartida de la ropa | 0,312 | 0,311 |
| descriptores retenidos de la tela (diseño → pinceladas) | 0,0606 → 0,0851 | 0,0321 → 0,0612 |
| SSIM del personaje tras las pinceladas | 0,9852 | 0,9828 |
| segundos de ajuste / pinceladas | 285 / 190,007 | 304 / 191,568 |

(El intento 1 se corrió a las 20:30 con la versión del módulo anterior a las reglas del tinte menta, de las islas y de la calibración fina: mandos 0,3 / 0,9 / 0,6 / 0,8 puestos a mano tras una grilla chica; difiere del módulo final en ≈ 16 px del cuello. Sus imágenes y medidas están en `intento1_solo_abrigo/`; no se incluye su modelo de pinceladas, sale de la misma corrida con `disenar(equipo_nuevo=False)` y esos mandos.)

El intento 1 no pasa la guarda: con el cuerpo idéntico (lo pedido) y la imagen cortada a la altura del muslo, el abrigo cubre casi la misma área que el vestido; entallar las mangas y abrir el ruedo cambió la forma pero casi no el área. Qué se hizo en el intento 2 y por qué: se **agregó equipo** (que es lo que el pedido nombra: «equipo y ropa distintos»), no se achicó el cuerpo ni se engrosaron las mangas (eso tocaría las proporciones).

Resultado medido del **intento 2** (cada medida tiene un control que puede fallar; los controles están en `img2_realista_R2_puertas_finales.json` y en las pruebas):

| medida | objetivo (diseño) | R2 final (pinceladas) | control / referencia | puerta |
|---|---|---|---|---|
| píxeles del cuerpo cambiados (cara, pelo, cuello, piel de las manos) | **0** de 5238 | ΔE medio **0,492** (p95 1,825); el R1 contra el original: 0,465 | cuerpo corrido 1 px → 5205 px cambiados | 0 en el objetivo ✓ |
| descriptores retenidos de la tela contra el vestido | **0,0321** | **0,0612** | ruido blanco del mismo desvío 0,149; abrigo liso 0,315; otra textura de la imagen (la pared) 0,275; el vestido contra sí mismo 0 | ≤ 0,10 ✓ (el control más cercano está a ×2.4) |
| paleta compartida de la ropa (0 = nada, 1 = igual) | 0,311 | 0,310 | el vestido contra sí mismo 1,000; **recoloreado** 0,446 | ≤ 0,35 ✓ (margen chico: el control recoloreado queda en 0,446) |
| correlación de estructura (bordes y pliegues) con la ropa vieja | 0,078 | 0,085 | **recoloreado: 0,999** | < 0,5 ✓ |
| piezas abrigo / boina / linterna / bolso / correa, y las que flotan | 1 / 1 / 1 / 1 / 1; flotan 0 | igual | pieza suelta a propósito → se cuenta (prueba) | 1/1/1/1/1 y 0 flotantes ✓ |
| **IoU de la silueta con la original** | **0,8385** | igual | sin el equipo nuevo: 0,8707 | ≤ 0,85 ✓ (margen de 0,011) |
| ajuste a pinceladas: SSIM del personaje / ΔE medio / p95 / textura | — | **0,9828** / 0,463 / 1,500 / 0,885 | R1: 0,9804 / 0,465 / 1,625 / 0,946 | ≥ 0,98 / ≤ 1,5 / — / ≥ 0,80 ✓ |
| SSIM por región (cara, boina, linterna, bolso, abrigo_pecho, falda) | — | 0,9935 / 0,9916 / 0,9833 / 0,9602 / 0,9845 / 0,9769 | — | ≥ 0,95 ✓ |
| descriptores de PINTURA (ancho/largo de pincelada, dureza de borde, luz, textura, croma, contraste) R1 contra R2 | — | distancia 0,1489; ancho de pincelada 9 contra 9, largo 24 contra 23 | medida independiente de la calibración | se informa (sin puerta) |

**Proporciones** (el plan pide «proporciones idénticas»). Las del **cuerpo** —cabeza de 89 px de pelo a mentón, cara, pelo, cuello y manos— son idénticas porque son los mismos píxeles (0 cambiados en el objetivo). Las de la **silueta vestida** cambian a propósito (la guarda de novedad lo exige); ancho de la figura por fila, en alturas de cabeza, contra el vestido original: hombros 1,35 → 1,23 (−9,2 %), pecho 1,57 → 1,38 (−12,1 %), cintura 1,17 → 1,20 (+2,9 %), cadera 1,46 → 1,92 (+31,5 %), ruedo 1,65 → 2,12 (+28,6 %). O sea: abrigo entallado arriba y en campana abajo. No hay un estimador de pose independiente que mida «el cuerpo de abajo»: la identidad del cuerpo se afirma porque sus píxeles no cambian, no porque se haya medido una pose.

Lo que esta tabla NO prueba, dicho claro:
- **La calibración y la puerta de «descriptores retenidos» usan la misma medida**: la distancia 0,0321 es el residuo de un ajuste, no una prueba independiente. Lo que le da valor son los controles (ruido blanco, abrigo liso y otra textura de la imagen, todos por encima de 0,18) y la medida independiente sobre las pinceladas finales (arriba); y mi ojo.
- **El cuerpo del R2 final no es píxel a píxel el de R1**: al repintar todo con pinceladas la cara y las manos se vuelven a pintar con el mismo error de ajuste que el R1 (ΔE 0,492 contra 0,465). El objetivo sí es idéntico (0 px). La proporción es la misma por construcción, no se midió con un estimador de pose.
- Las metas de silueta del informe de `replicate_painted` dan `false` («no medida = no aprobada»): exigen un boceto independiente de la silueta y acá no hay (la silueta del R2 es la del propio diseño). Por eso `todas` queda en `false` aunque todas las demás metas dan `true`.
- A ojo: la tela se lee como lana con luz coherente con la escena y el bolso y la bandolera se leen como cuero cosido, pero el volumen del abrigo sale de una cúpula inflada y de la luz heredada del vestido, no de un cuerpo 3D: se ve algo plano al lado del original, el brazo que baja es una masa sin forma de codo y el hombro derecho es una recta larga (el contorno ya no tiene escalones, pero sigue siendo el del vestido). El personaje conserva la cara y el pelo: es «otra ropa y otro equipo», no «otra cara».
- **El mentón queda cortado en una línea recta** contra el cuello alto: el cuerpo se restaura hasta el borde de la máscara de la cara, que termina en la fila del mentón, y la barbilla iluminada se corta unos píxeles antes de curvarse hacia el cuello (a ×5 se ve; a tamaño normal se lee como el cuello alto tapando la mandíbula). Candidato de la próxima ronda: hacer que el cuello alto suba en arco bajo la mandíbula, con sombra, en lugar de cortar en recta.
- El borde entre la mano o el mentón y la tela sigue siendo duro (el cuerpo se restaura píxel a píxel y por eso no se mezcla con el abrigo): a ×5 se ve la escalerita de la máscara de la piel.
- Solo anda con el modelo de esta imagen: pide las 9 partes de la réplica (`PARTES_PEDIDAS`) y falla con un error que las nombra si falta alguna. Para otra imagen pintada hay que anotarle el boceto de partes. Las constantes de tamaño del equipo están ajustadas a esta escala (se escalan con la altura de la cabeza).

Pruebas: `tests/test_ropa_pintada.py` (13 rápidas + 1 lenta con la realista de verdad: calibra, mide con controles y exige IoU ≤ 0,85, 5 piezas sin flotantes, retenidos < 0,08 y los controles a más del doble; las rápidas también corren con Python 3.10 + NumPy 1.23 + SciPy 1.8, lo que lleva el APK). **Mutantes del módulo** (el cuerpo no se restaura; la franja sobrante no se completa con la pared; la linterna sale con otro eje; el antialias devuelve la máscara dura; sin regla de la culata; sin regla del ala, y sin su cláusula del tinte menta o con el umbral g − r demasiado bajo; sin regla de islas, y con una que borra piezas reales; el equipo usa el azar compartido; bolso vacío; correa fuera de lugar) hacen fallar exactamente la prueba que corresponde.

### 3.f Repetí el repro de «Mobile oscuro» del chat «Réplica» (`demo/replica/godot/repro_mobile/`)

Con su proyecto, su GLB (`solido_pbr.glb`) y su script, copiados al scratchpad (para no dejar `.godot/` en el repo): `engine godot import` y `engine godot shot --render --size 640x800` con `--driver mobile` (el registro de Godot dice «Vulkan 1.4.318 - Forward Mobile … llvmpipe») y con `--driver vulkan` (Forward+). Brillo medio de la región [300:600, 250:420]: **55,7 (Mobile) contra 56,8 (Forward+)**, y las dos capturas se ven iguales a ojo. El chat «Réplica» midió 23,9 contra 46,8–58. **No lo reproduzco**, ni con este repro ni antes con mi propio arnés (GLB de la realista), así que queda «no confirmado» (su ESTADO ya lo dice). Para cerrarlo: que quien lo vio repita estas dos líneas en su contenedor y compare la huella del GLB; puede ser que el GLB medido no sea el que quedó en la carpeta. Mientras tanto no se toca nada de los materiales del GLB por esto. Lo que sí vale para celulares: Mobile renderiza este GLB con luz y sombra sin diferencia medible con Forward+ **en este entorno (lavapipe)**; no hay medida en un teléfono real.


### 3.g Verdad de cuerpo: el costado del 3D medido contra una malla humana real (`character/solid/verdad.py`, `demo/replica/solido/verdad_de_cuerpo/`)

**Por qué.** El chat «Réplica» no tenía una vista de costado real: de un dibujo solo se ve el frente, su tabla antropométrica era «de memoria» y «más parecido a un cuerpo real» era una opinión. Pidió una vista real o un cuerpo con licencia. La fuente de antropometría que busqué primero (ANSUR II, informe técnico de DTIC) dio **HTTP 403** y no la reintenté ni busqué otra ruta; usé la malla base de **MakeHuman**, cuyos *datos* (malla, targets, pesos de huesos) son **CC0 1.0** (`LICENSE.md` §C y `LICENSE.ASSETS.md`, revisado en el commit `a8bc2d5`; el *código* de MakeHuman es AGPL y no se usa). Se guardan solo vértices, triángulos y la parte de cada vértice: `tests/fixtures/cuerpo_cc0/humano_cc0.npz` (0,5 MB, con su `README.md`: fuente, licencia, receta, `verdad.regenerar`).

**Procedimiento.** Seis cuerpos (hombre y mujer neutros, adultos jóvenes, razas mezcladas en partes iguales; y las variantes de peso mínimo y máximo, que mueven cintura y cadera ±10–14 %). De cada uno se saca **solo la silueta de frente con las partes** (cabeza, torso, brazos, manos, piernas, pies: lo que `seer` le da a `capas.construir` de un dibujo), se construye el 3D como si fuera un personaje cualquiera y se compara la silueta de ese 3D a 90°, 60°, 45° y 30° con la silueta **real** de la malla a esos ángulos (IoU; convención «traslación 0», con el eje de giro por el medio del torso en los dos). El grosor por fila y las secciones salen de la malla, no de una tabla de memoria.

**Controles (los que pueden fallar).** De frente el 3D reproduce la silueta (IoU 0,977–0,981 en los seis cuerpos, razón de áreas 0,977–0,982; sin brazos 0,954–0,960). El **mismo 3D sin grosor** de costado da IoU **0,000** a 90° (inflado) y ≤ 0,003 (con perfil). El 3D a 90° contra el cuerpo real **de frente** (ángulo equivocado) da **0,298–0,327** (inflado) y 0,31–0,35 (con perfil). 14 mutantes del módulo (torso sin centrar, perfil ignorado, «sin brazos» que dibuja los brazos, control plano que no aplana, perfil sin dividir por el ancho o sin el centro adelante/atrás, vista girada al revés, z invertido, cabeza que no se agranda, huella ignorada, línea de base que no pide el perfil inflado…): **13 los matan las pruebas del arnés** (`tests/test_verdad_cuerpo.py`: 19 pruebas con las de §3.h, ≈ 35 s, también con Python 3.10 + NumPy 1.23 + SciPy 1.8); el que sobrevive es **equivalente**: excluir los brazos al medir el perfil no cambia ni un dígito porque en A-pose ningún brazo cae dentro de la huella de frente de una pieza del cuerpo (la exclusión queda por si la pose cambia; no se puede probar con esta malla).

**Lo medido con el 3D actual (`capas.construir` de `a597ab7`, «inflado»).** IoU de costado: **0,683–0,706 a 90°** según el cuerpo; media de los cuatro no vistos: 0,697 a 90°, 0,690 a 60°, 0,716 a 45° y 0,792 a 30°. Grosor de costado, modelo ÷ real, en un cuerpo que el perfil no usó (hombre robusto): **pie 0,29 (0,036 de la estatura contra 0,126 real), cadera 0,66, cabeza 0,72 (0,083 contra 0,117), rodilla 0,74**, pantorrilla 0,99, muslo 0,93, pecho 0,94, cintura 1,04. A ojo (`hoja_inflado_*.png`, verde coincide, azul solo el cuerpo real, rojo solo el 3D): el 3D es una columna fina; le faltan la parte de atrás del cráneo y la cara, el pecho y la panza, la cola, y el largo del pie; los brazos quedan en otro z.

**Secciones medidas en 3D sobre la malla** (profundidad ÷ estatura; hombre 17,3 dm, mujer 15,9 dm; `verdad_de_cuerpo.json`, `secciones`):

| parte | ancho ÷ estatura | profundidad ÷ estatura | prof ÷ ancho |
|---|---|---|---|
| cabeza (mandíbula a coronilla) | 0,095–0,102 | **0,113–0,119** | 1,1–1,4 |
| pecho (altura 0,73–0,76) | 0,197–0,199 | 0,131–0,134 | 0,66–0,68 |
| cintura (0,61–0,64) | 0,157–0,161 | 0,104–0,112 | 0,65–0,71 |
| cadera / pelvis (0,53–0,55) | 0,172–0,183 | **0,131–0,139** | 0,76–0,77 |
| muslo (0,35–0,46) | 0,08–0,11 | 0,08–0,125 | 1,0–1,15 |
| pantorrilla (0,17–0,25) | 0,064–0,071 | 0,059–0,073 | 0,93–1,05 |
| pie (largo) | 0,05–0,055 | **0,114–0,148** | 2,4–2,7 |
| brazo (A-pose, 38–39° de la vertical, largo 0,26–0,27) | 0,03–0,08 | 0,045–0,095 | 1,1–1,6 |

El factor de redondez del torso del hijo (0,72) coincide con lo medido (0,66–0,71 de prof ÷ ancho en pecho y cintura). Su tabla local da a la cabeza 0,139 de la estatura: la malla da 0,113–0,119 (0,1165 a la altura de la cabeza en la silueta del hombre robusto), así que 0,139 es ≈ 1,2 veces lo medido, y el inflado (0,083) 0,72 veces. El pie (0,114–0,148 de largo, centro 0,037–0,040 **adelante** del eje de la pierna) es lo que más falta: el 3D tiene 0,03–0,04.

**Propuesta medida: perfil de grosor** (`perfil_relativo`, `aplicar_perfil`, `con_perfil`). Profundidad ÷ ancho local y centro adelante/atrás ÷ ancho local, por pieza (cabeza, torso, muslo, pantorrilla con pie) y por tramo (24 por pieza), **medidos sobre la huella de cada pieza del propio 3D** (lo que la pieza tiene que cubrir, no una etiqueta de la malla), con hombre y mujer de peso medio, y aplicados a los **cuatro cuerpos que no se usaron** (flaco y robusto de cada uno). Un primer intento por etiquetas de hueso se pasaba (pantorrilla ×1,37 y cadera ×1,22 en el robusto) porque el muslo de `capas` arranca en la cadera y la etiqueta «pierna» de la malla no; por huella quedan las 8 estaciones entre 0,80 y 1,22 en los 4 cuerpos (la variante en fracción de estatura: 0,82–1,20; el inflado: 0,29–1,17). Variante en fracción de estatura (`perfil_absoluto`: dónde está la cara de adelante y la de atrás a cada altura).

| IoU de costado, media de los 4 cuerpos no vistos | 90° | 60° | 45° | 30° |
|---|---|---|---|---|
| 3D inflado (el actual) | 0,697 | 0,690 | 0,716 | 0,792 |
| perfil relativo (**propuesta**) | **0,812** | **0,766** | **0,764** | 0,815 |
| perfil en fracción de estatura (variante) | 0,833 | 0,769 | 0,768 | 0,817 |
| *sin brazos*: inflado → relativo → estatura | 0,687 → 0,808 → 0,833 | 0,778 → 0,864 → 0,868 | 0,812 → 0,870 → 0,875 | 0,871 → 0,902 → 0,904 |

Grosor de costado, modelo ÷ real, hombre robusto (no visto): inflado pie 0,29 · pantorrilla 0,99 · rodilla 0,74 · muslo 0,93 · cadera 0,66 · cintura 1,04 · pecho 0,94 · cabeza 0,72; **relativo** 1,04 · 0,94 · 1,10 · 0,94 · 1,09 · 0,97 · 1,07 · 0,97.

**Por qué la propuesta es la relativa y no la de estatura (control con proporciones de dibujo).** Los personajes del usuario tienen la cabeza grande. Con la **misma malla y la cabeza agrandada ×1,8 y ×2,4** (se conoce su costado) el perfil en fracción de estatura deja la cabeza fina (grosor de cabeza ÷ real 0,63 y 0,53; IoU 90° 0,708 y **0,638**: peor que el inflado, 0,704 y 0,702); el relativo la sigue (0,93 y 0,94; IoU **0,818 y 0,794**). Hoja: `hoja_cabeza_grande_90.png`. Con proporciones de persona la de estatura gana por 0,02 de IoU a 90°; con las de un dibujo, el relativo gana por 0,16.

**Lo que esto NO prueba (dicho claro).**
- Los seis cuerpos salen de **una sola malla de MakeHuman** (el peso solo cambia cintura y cadera): «no visto» quiere decir variante de peso, no otra persona. La independencia es débil y no hay personas medidas (ANSUR II inaccesible). Los números dicen que el costado del 3D se acerca a un cuerpo real *de esta malla*; no que sirva para cualquier dibujo.
- Los **brazos** son el error grande que queda a 45° y 60° (IoU 0,764 con brazos contra 0,870 sin brazos a 45°): en A-pose salen hacia adelante y de frente no se ve cuánto; el perfil no los toca.
- A 30° casi no mejora (0,792 → 0,815): ahí el frente domina.
- El perfil vale para el cuerpo **desnudo**. La ropa se arma sobre el grosor del cuerpo, así que tiene que aplicarse **adentro** de `capas.construir`, antes de las prendas, y hay que repetir la medida de choques ropa-cuerpo. `aplicar_perfil` pegado después de construir un personaje vestido no mueve las prendas.
- Se midió sobre las piezas de `capas.construir` de hoy: si cambia el reparto de piezas, `perfil_relativo(construir=...)` se vuelve a medir (0,3 s).
- Quedan a ojo: cara (nariz, mentón), cola, talón y dedos, transiciones cuello–hombro, pantorrilla ×0,85 en el flaco y rodilla ×1,22 en la mujer robusta (`hoja_perfil_relativo_mujer_robusta.png`).
- IoU alto es **necesario, no suficiente**: no dice nada de textura, ropa ni pose.

**Qué le sirve al hijo.** (1) Un arnés para medir cualquier `construir` con una vista que no usó: `VD.evaluar(lambda s: capas.construir(s, perfil=...), cuerpo="hombre_robusto")`. (2) Las medidas de arriba en lugar de las de memoria: largo de pie 0,11–0,15 de la estatura con centro adelante, cabeza 0,113–0,119 (no 0,139), profundidad de pelvis 0,13–0,14, rodilla, z-centro de cabeza +0,015–0,027 y de pie +0,037. (3) El perfil relativo como candidato (+0,115 de IoU a 90°, +0,076 a 60° y +0,048 a 45° en cuerpos no vistos; las 8 estaciones entre 0,80 y 1,22 contra 0,29–1,17 del inflado). Cabeza y pie con el perfil, hombre robusto: 0,113 contra 0,117 real y 0,132 contra 0,126.

### 3.h Medí el perfil antropométrico del hijo y lo que NO se traslada a los dibujos (`verdad.medir_un_perfil`, `plausibilidad`, `demo/replica/solido/verdad_de_cuerpo/perfiles_medidos.json`, `hoja_dibujos_perfiles.png`)

**Reproducible:** `python tools/perfiles_3d.py ../demo/replica/solido/verdad_de_cuerpo` rehace `perfiles_medidos.json` y `hoja_dibujos_perfiles.png` (el JSON dice el commit medido y si `solid/` tenía cambios sin confirmar).

**Qué.** Con el arnés de §3.g medí el `perfil="antropometrico"` que el chat «Réplica» empujó en `3d42286` y su ajuste siguiente `3ba93b1` (el techo de la cabeza relativo a su propia pieza que le propuse al ver el control de cabeza grande, y el pie que se afina hacia el empeine), el inflado de `a597ab7` y mi perfil relativo, contra los seis cuerpos reales y sobre los dos dibujos pixel de las referencias (`VD.medir_un_perfil(lambda s: capas.construir(s, perfil="antropometrico"), etiqueta="…", dibujos={…})`). Las cifras que el hijo escribió en sus commits (`3d42286`: 0,738 · 0,765 · 0,769 · 0,814; `3ba93b1`: 0,745 · 0,775 · 0,779 · 0,822, a 90° · 60° · 45° · 30°) coinciden con las mías (0,738 · 0,765 · 0,769 · 0,813 y **0,746 · 0,775 · 0,779 · 0,821**; ellos promedian los seis cuerpos y yo los cuatro no vistos).

| IoU de costado, media de los 4 cuerpos no vistos | 90° | 60° | 45° | 30° | error medio por altura |
|---|---|---|---|---|---|
| 3D inflado (`a597ab7`) | 0,697 | 0,690 | 0,716 | 0,792 | 0,180 |
| antropométrico del hijo (`3d42286`) | 0,738 | 0,765 | 0,769 | 0,813 | 0,111 |
| **antropométrico del hijo** (`3ba93b1`, el actual) | **0,746** | 0,775 | 0,779 | 0,821 | **0,096** |
| relativo del padre (propuesta de §3.g) | **0,812** | 0,766 | 0,764 | 0,815 | 0,111 |
| *sin brazos*, antropométrico del hijo (`3d42286` → `3ba93b1`) | 0,726 → 0,734 | 0,814 → 0,826 | 0,827 → 0,841 | 0,868 → 0,878 | |

Grosor de costado, modelo ÷ real, media de los cuatro (pie · pantorrilla · rodilla · muslo · cadera · cintura · pecho · cabeza): inflado 0,30 · 0,93 · 0,72 · 0,90 · 0,68 · 1,10 · 0,91 · 0,73; **hijo (`3ba93b1`) 0,99 · 0,97 · 0,78 · 0,86 · 0,89 · 1,11 · 0,85 · 0,99** (con `3d42286` el pie daba 1,17); relativo 1,11 · 0,86 · 1,10 · 0,90 · 1,08 · 0,98 · 1,02 · 0,99. El perfil del hijo mejora todo respecto del inflado y empata con el mío a 60°, 45° y 30°; **a 90° queda 0,066 abajo** (0,746 contra 0,812). Dónde se le va el costado (40 tramos de altura, 1,0 = coronilla; modelo ÷ real): pelvis y glúteos (alturas 0,49 · 0,46 · 0,44 → 0,74 · 0,76 · 0,83, justo donde el cuerpo real es MÁS grueso), la rodilla (0,29 → 0,65) (los dos sin cambios con `3ba93b1`) y, con `3d42286`, el empeine (0,04 → **1,81**, casi el doble de grueso que el real); con `3ba93b1` el empeine queda en 0,92 (altura 0,04) y 0,99 (0,01).

**El control que le puede fallar: cabeza grande** (hombre robusto, la misma malla con la cabeza ×k: se conoce su costado). IoU a 90° para ×1,0 · ×1,8 · ×2,4: hijo `3d42286` 0,773 · 0,755 · **0,699**; hijo `3ba93b1` **0,774 · 0,792 · 0,799**; inflado 0,706 · 0,704 · 0,702; relativo 0,818 · 0,818 · 0,794. Grosor de la cabeza modelo ÷ real: `3d42286` 0,98 · 0,73 · **0,60**; `3ba93b1` 0,98 · 0,94 · 0,97. Causa (arreglada en `3ba93b1`): `TECHO["head"]` era 0,14 de la ESTATURA y una cabeza grande de verdad se aplanaba (con ×2,4 quedaba peor que el inflado); ahora el techo es el mayor entre eso y 0,74 de la altura de la propia pieza. Esto es justo lo que importa para los personajes del usuario, que tienen la cabeza grande.

**Lo que NO se traslada a un dibujo (medido, no supuesto).** El perfil sale de cuerpos humanos, donde el ancho de una fila es un ancho humano. En los dibujos no: el «head» de la vaquera incluye el sombrero y la melena, su «shin» las botas y la sombra del piso, y el soldado es de cabeza y extremidades gruesas. Ancho mediano de las filas ÷ altura de la pieza (head · torso · thigh · shin): cuerpos reales 0,40–0,45 · 0,33–0,42 · 0,24–0,34 · 0,16–0,18; vaquera 0,94 · 0,45 · 0,45–0,53 · 0,43–0,44; soldado 0,91 · 0,79 · 0,75–0,78 · 0,56–0,62. Con mi perfil relativo aplicado tal cual (`acotar=False`) la guarda da **7 violaciones en la vaquera** (cabeza con 1,71 veces su altura de profundidad, cota humana 0,95; shin 3,25) y **9 en el soldado**: una seta (`hoja_dibujos_perfiles.png`, tercera fila de cada personaje). Lo que hice:
- **`ASPECTO_HUMANO` y `piezas_humanas`** (franja ×0,7 / ×1,3 de lo medido): `aplicar_perfil(acotar=True)` (lo normal) no toca una pieza que no tiene proporciones de cuerpo humano; queda el inflado de su silueta. En la vaquera solo entra el torso, en el soldado ninguna pieza, y una cabeza de cuerpo real ×2,4 sí entra (la franja mira proporciones, no tamaño).
- **`COTAS`** (profundidad ÷ altura de la propia pieza: head 0,95 · torso 0,64 · thigh 0,64 · shin 0,72, que es 1,25 × el máximo medido con el perfil) y `COTA_DESPLAZAMIENTO` (0,055 de la estatura): una pieza que pasa la franja pero igual se excede se achica entera. **En los seis cuerpos reales ni la franja ni las cotas cambian nada** (IoU idéntico a 9 decimales).
- **`plausibilidad(modelo, omitir=())`**, la guarda que se le puede pasar a cualquier `construir`: el inflado de la app y el perfil del hijo (`3d42286` y `3ba93b1`) pasan (0 violaciones) en los seis cuerpos, en la vaquera y en el soldado; el relativo sin acotar no. **Solo mira excesos:** no detecta una pieza aplanada, y por eso no marcó la «lente» del casco del soldado con `3d42286` (profundidad 0,299 → 0,139 de la estatura); la arregló el techo relativo a la pieza de `3ba93b1`: ahora 0,233 de la estatura = 0,70 de la altura de la cabeza (`hoja_dibujos_perfiles.png`, regenerada con `3ba93b1`, fila del medio del soldado: la cabeza es una elipse y no una lente). A 90° vaquera y soldado siguen siendo láminas finas (torso 0,10 y 0,21 de la estatura).
- Probé antes dos formas de acotar sin franja y las descarté: recortar fila por fila volvía cajas las cabezas, y escalar por el máximo dejaba las botas como palitos (una sola fila con la sombra del piso fijaba el factor de toda la pierna). Con la franja el perfil de §3.g deja el inflado en casi todas las piezas de los dibujos: **es seguro y no mejora nada ahí**.

19 pruebas en `tests/test_verdad_cuerpo.py` (las nuevas: `medir_un_perfil` coincide con `evaluar`, cotas y franja derivadas de los seis cuerpos, los seis pasan la guarda, acotar no cambia un cuerpo real, perfil exagerado se acota, la guarda puede fallar —pieza corrida o muy gruesa—, el perfil no toca piezas sin proporciones humanas). **10 mutantes nuevos de la guarda, 10 muertos** (franja apagada o ×5 más ancha, sin achicar, cota de desplazamiento ×10, guarda que ignora el desplazamiento o divide por la estatura, `omitir` que no omite, aspecto por el ancho máximo, cota de la cabeza ×3, centro sin escalar).

**Qué queda sin saber (dicho claro).** El costado real de la vaquera y del soldado no existe (son dibujos): todo lo de arriba sobre ellos es **plausibilidad, no parecido**. Las cotas y la franja salen de los mismos seis cuerpos de una sola malla. En la realista (vestido que tapa las piernas) la guarda marca `shin_*` (0,80 con el inflado, 0,75 con el antropométrico de `3d42286`, sin re-medir con `3ba93b1`; cota 0,72): son el vestido, no piernas (`omitir=pintadas.huesos_tapados(info)`).

### 3.i El modo «nuevo» de la app deja de rechazar al soldado (`resultado2_filas.vestir_imagen_filas`, `resultado2.vestir_imagen`)

**Qué había.** El botón «personaje nuevo» (`replica_extra`, modo `nuevo`) llama a `resultado2.vestir_imagen`, que solo viste a un cuerpo que calce con el armario de la vaquera (dibujado a su escala, alto 172). Con el soldado (57 filas) devolvía `hecho: false` con «el armario está dibujado a la escala de la vaquera»: el armario por filas de §3 existía solo como demostración, no como parte de la app.

**Qué cambió.** Cuando el armario de la vaquera no calza, `vestir_imagen` prueba el armario por filas (`vestir_imagen_filas`): `vestir_filas` + **las compuertas del Resultado 2** (proporciones en celdas = 0, cuerpo intacto, silueta y paleta nuevas, una sola pieza, ≥ 5 prendas con silueta propia, estilo, control «solo recoloreado» que tiene que fallar) + **el sello «repetido sin la imagen»**, y escribe `nuevo_medidas.json` y `nuevo_comparacion.png` con el contrato que ya lee la interfaz (`hecho`, `ok`, `motivo`). La vaquera sigue por su camino de siempre (el cambio en `resultado2.py` es un `if` y una llamada).

**Medido con el soldado de las referencias:** `hecho: true`, `ok: true`, 8 de 8 compuertas, sello igual en las tres corridas (imagen presente, borrada y basura) con 0 archivos de imagen abiertos, 2,4 s en total. Se ve a ojo igual que en §3 (explorador de sombrero, abrigo largo, bandolera y mochila).

**Cuando NO se puede (y qué hace):** faltan partes del cuerpo (cabeza, torso, brazos, piernas) → `hecho: false` y dice cuáles; menos de 30 filas → «demasiado chico»; el vestidor revienta con ese cuerpo → `hecho: false` con el tipo de error y el mensaje (no se esconde); no hay intérprete para correr el sello (un entorno embebido) → `hecho: true, ok: false` con «no se pudo correr el sello en este entorno» (la compuerta NO se da por cumplida); una compuerta que no se cumple → `ok: false` y la lista en `motivo`. Si las dos rutas fallan, el mensaje trae los dos motivos y no queda una comparación a medias. Pruebas: 2 nuevas en `tests/test_armario_filas.py` con 5 controles negativos y la del chat «Réplica» (`test_characters.py`: el soldado ya no se rechaza) actualizada, conservando el caso «tampoco se puede».

**Límites dichos:** (1) el armario por filas viste de **un solo atuendo** (el explorador: sombrero de ala ancha, abrigo largo, bandolera, mochila y carabina); cambia el color (paleta propia), no el diseño; (2) con la vaquera como entrada, las compuertas del explorador lo marcan mal (§4): por eso para la vaquera está la caballera (§3.k), que se prueba primero; un cuerpo de proporciones intermedias puede dar `ok: false` y el producto lo dice; (3) el sello corre en un subproceso (igual que el del chat «Réplica»): no se probó dentro del APK de Android.

### 3.j Una carrera real en la prueba de la interfaz (`tests/ui/ui_check.mjs`, el paso de «Réplica de una imagen»)

**Qué pasó.** La suite rápida completa sobre el árbol fusionado (`9e75d1d`, mis tres commits + `3ba93b1` del chat «Réplica») dio **1099 pasadas, 1 saltada (la que necesita internet de verdad), 1 fallada**: `tests/test_ui.py::test_interfaz_completa_en_navegador_real`, con **8 pasos de «mis personajes» en cascada**. El primero en caer fue «la tarjeta «Réplica de una imagen» ofrece hacerla por cada imagen», a los **139 ms**, en «la galería de estilos medidos dice algo»; los otros siete fallaron porque ese paso deja la página en otro lugar.

**Causa (por lectura del código y por el tiempo, no reproducida en vivo antes de arreglarla).** `#styles-measured` existe vacío desde el primer cuadro de la pantalla de entrenamiento y se llena **después** de pedir `/api/styles/measured` (`train.js::renderMedidos`). El paso leía el texto apenas el contenedor existía. Con la máquina cargada (la suite corría con `-n 3`) el pedido perdía la carrera; en el CI de `3d42286` la había ganado. Una prueba que a veces pasa y a veces no, según el reloj, no prueba nada.

**Arreglo (un paso, un archivo del chat «Réplica»; se lo aviso).** El paso ahora **demora a propósito** la respuesta de `/api/styles/measured` 700 ms (`page.route`, como ya hace el paso de la ficha), comprueba que la galería está todavía vacía (si la demora no se aplicó, la prueba lo dice en vez de pasar sin probar nada) y recién entonces espera al elemento que pone la respuesta (`.measured-style` o `p.empty`) antes de leer el texto. `page.unroute` va en un `finally`, y el `route.continue()` tiene su `try/catch` porque la primera versión del control negativo (abajo) tumbó Node con `Route is already handled!` cuando la página ya había seguido de largo.

**Control negativo (puede fallar y falla).** Misma prueba, mismo arnés, el código **sin** la línea `waitForFunction`: falla **siempre**, exactamente en el paso de la galería (`la galería de estilos medidos dice algo`, 0,1 s) y con la misma cascada de 8 pasos que dio la suite. Con el arreglo: pasa (salida 0, 2 min 44 s; dos corridas seguidas). Los archivos de las dos variantes quedaron en el scratchpad de la sesión, no en el repo.

### 3.k El Resultado 2 de la VAQUERA por filas: la «caballera» (`style/armario_armadura.py`, `demo/replica/resultado2/armadura/`)

**Qué es.** Otro personaje sobre el cuerpo EXACTO de la vaquera: yelmo con penacho y barra nasal, cofia de malla y gola, hombreras, peto con cresta, cinturón con hebilla, tabardo carmesí con rombo, rodilleras, grebas con láminas, sabatones, una capa azul a la espalda, un estandarte en el puño levantado y una espada en la otra mano. El cuerpo (cada celda de tronco, brazos y piernas) queda donde estaba: lo que cambia es lo que lo cubre y lo que sobresale (capa, asta con estandarte y espada, que se etiquetan `mochila` y `fusil` y el medidor de proporciones no cuenta como cuerpo). La cara de la vaquera no tiene ojos (se observó, no se supuso): la de la caballera tampoco.

![la vaquera y su caballera, ×8](../../demo/replica/resultado2/armadura/vaquera_armadura.png)

**Cómo se arma sin ver la imagen** (misma regla que el armario por filas: solo el MODELO de A —retícula, partes, paleta—). `anclas(a)` MIDE en el modelo lo que la receta necesita: la coronilla y el eje (de `cuerpo_filas`), el puño levantado y la mano de abajo (cajas de `hand_*`) y la cara (el bloque de celdas de color piel más cercano al eje; el color de piel sale de la mano desnuda y del antebrazo, no de una lista). Con eso calcula **una sola traslación** y comprueba que el cuerpo sea del tamaño y la pose para los que se dibujó la receta; si no, levanta `NoSeVeste` diciendo **cuál ancla no coincide y por cuánto** («el cuerpo mide 57 de alto en celdas y la armadura se dibujó para 190 (±3)»). Cada pieza se calcula sobre el cuerpo (las que cubren una parte son las celdas de esa parte entre dos hitos; las que sobresalen son formas apoyadas en las anclas), se pinta con las reglas de estilo MEDIDAS de A (largo de rampa, salto de luz, desvío de tono, contorno en dos anillos con los colores de borde de A, la sombra del piso tal como A la dibujó) y se ajusta a la escala de A (`_ajustar_a_estilo`, `_separar_de_a`). La receta se dibujó en 4 prototipos del scratchpad antes de pasar al repo; el del repo da lo mismo que el último (0 celdas de diferencia) salvo lo que se corrigió después a ojo (botas, asta fina, sombra, rodillera, contorno neutro).

**Medido (las ocho compuertas del Resultado 2, frente a la vaquera Y al soldado; control de estilo = el soldado):**

| compuerta | medido | límite |
|---|---|---|
| proporciones en celdas (alto, ancho, cabeza, torso, piernas, hombros) | **0 / 0 / 0 / 0 / 0 / 0** | 0 |
| proporciones con el medidor propio de A (±4 %) | ✓ | ±4 % |
| cuerpo intacto | 9837 conservadas, 557 quitadas (sombrero y pelo), 2565 agregadas, **0 celdas con otra parte** | 0 |
| silueta (IoU) | **0,759** con la vaquera, 0,546 con el soldado | ≤ 0,85 |
| paleta compartida con A | 0,228 por celdas, 0,196 por colores (con el soldado 0,095 / 0,087) | ≤ 0,35 |
| partes (Jaccard) | 0,714 | ≤ 0,85 |
| una sola pieza | 1 componente | 1 |
| prendas con silueta propia (≥ 8 celdas fuera de A) | 11 (capa 1527, estandarte 284, hoja 236, asta 78, hombrera 66, pluma 76, punta 52, domo 49, tabardo 93, cofia 19, hombrera 14) | ≥ 5 |
| control «solo recoloreado» | **falla** (IoU 1,0) como tiene que fallar | falla |
| estilo: distancia A↔caballera contra A↔otro estilo | **0,236 contra 0,43** | menor |
| sello «repetido sin la imagen» | misma firma ×3 (`844eb4fc…`), 0 imágenes abiertas, árbol de sintaxis limpio, **2 controles negativos marcados** (un vestidor que abre un archivo y otro que lee la imagen al ejecutar) | ✓ |

Las tres paletas (`acero_y_carmesi` —la de la imagen—, `acero_y_azul`, `bronce_y_granate`) cumplen las ocho compuertas; `vaquera_armadura_paletas.png` las muestra juntas. **La de números de estilo más cercanos a A es la de bronce y granate (0,156; la de acero y azul da 0,177 y la de acero y carmesí 0,236)**: no la puse por defecto porque, a ojo, con tantos marrones se parece más a A y se lee menos como «otro personaje»; es una decisión de ojo, no de la medida (la hoja las muestra en ese orden: A, carmesí, azul, bronce).

**Lo que NO está bien (los números malos, sin esconderlos).**
- **El estilo es parecido, no idéntico.** Descriptor por descriptor (A → caballera): contorno oscuro 0,011 → 0,097 (el borde queda más oscuro que el 15 % más oscuro de B, porque B es más clara por dentro), armonía de matiz 12 → 74 (A es marrón y amarillo; B suma azul, carmesí y oro), largo de rampa 7,0 → 3,8, contraste 68 → 51, croma 2,5 → 3,6, colores 38 → 46, brillos de 1 px 0 → 0,03. Lo único que cumple es «más cerca de A que el control»; no se tocó el resto para que el número baje sin que el dibujo mejore.
- **A ojo (×8):** la cara es una máscara lisa con la barra del yelmo (sin ojos, como la de A); el contorno sale punteado porque se muestrea del de A (que también lo es); en lo alto del sabatón izquierdo hay una cuña oscura de unas 8×2 celdas; la manga izquierda es un tubo gris largo y el acero es bastante plano. **130 de 12402 celdas** (1 %) no las cubre ninguna prenda (bordes de las ventanas y retazos; se rellenan con el color de la celda pintada más cercana de la silueta) y 550 son la sombra del piso, que no es ropa y queda como A la dibujó. Antes de medirlo el informe decía 0 a mano; con solo el óvalo de la rodilla eran 372 (lo fija una prueba).
- **La receta es de ESTE cuerpo.** Si las anclas no calzan (otra escala, espejado, sin mano levantada, sin piel desnuda, otra pose) levanta `NoSeVeste`; lo midieron 6 controles (el soldado, la misma vaquera a la mitad de filas, espejada, sin la etiqueta de una mano, sin color de piel y con el puño corrido 9 celdas). Un cuerpo «parecido» (la misma vaquera redibujada ±2 celdas) **no se probó**; hasta ±3 celdas por ancla la receta se traslada, más allá se niega.
- **Silueta = la del cuerpo de A + equipo:** con proporciones idénticas el IoU con A no baja de ≈ 0,75 (0,759 medido) sin cambiar el volumen del cuerpo.
- **No hay versión 3D de la caballera todavía** (el 3D por capas de §3.b es del explorador): sigue en la lista.

**En la app.** El modo «personaje nuevo» (`resultado2.vestir_imagen`) ahora prueba **primero** la armadura (`resultado2_filas.vestir_con_armadura`): si el cuerpo calza con las anclas medidas y el vestido cumple las ocho compuertas y el sello, ese es el resultado (`armario: "armadura (caballera)"`, 2,7 s con el sello). Si no calza (otro cuerpo) o alguna compuerta no se cumple, sigue como antes (el armario de la vaquera del chat «Réplica» o el armario por filas del explorador) y el informe lleva `armadura: {probada, ok, motivo}`: un primer intento fallido queda dicho, no escondido. La interfaz lee lo mismo de siempre (`hecho`, `ok`, `motivo`, `nuevo_comparacion.png`). El sello corre en un subproceso como los otros: dentro del APK no se probó.

**Un error que apareció al auditar el camino de la app (y que no era mío):** `kernel replica-extra nuevo IMAGEN` terminaba en `KeyError` DESPUÉS de dejar los archivos, con cualquier armario, el de la vaquera del chat «Réplica» incluido: la línea final leía `proporciones.max_pct` y `novedad.iou_max`, claves que ningún armario escribe (el informe trae `proporciones.maxima` y `novedad.iou_con_cada_original`; los míos, `proporciones_en_celdas` y `novedad.iou_con_cada_uno`) y no había una prueba de esa orden. Ahora la línea sale de `resultado2_filas.resumen_de_lo_nuevo(r)` (que lee las dos formas) y una prueba corre la orden con los tres armarios; con la línea vieja esa prueba falla.

**28 pruebas** (`tests/test_armario_armadura.py`, ≈ 35 s): las ocho compuertas frente a la vaquera y al soldado, las tres paletas, determinismo y semilla, ida y vuelta del modelo, sin agujeros chicos, contorno neutro, sombra del piso, celdas sin prenda medidas, equivarianza (el mismo cuerpo corrido 7 filas y 2 columnas da la misma armadura corrida; sin correrla NO es igual), los 6 rechazos de `NoSeVeste`, 4 controles negativos de las compuertas, sello con sus dos controles, el AST de los archivos escaneados (y la misma revisión marca a uno que abre una imagen), `_separar_de_a` con uno o varios colores a conservar la línea de comandos con los tres armarios y la demostración completa. **13 mutantes del módulo, 13 muertos** (sin chequear alto/ancho, sin trasladar en x, el relleno que dejaba 82 agujeros, sin chequear hacia dónde mira, sin exigir piel, el cuerpo que pierde sus etiquetas, sin separar colores de A, sin tolerancia de anclas, sin quitar el sombrero de A, contorno con los colores de las botas de A, sin la sombra de A, rodillera solo en su óvalo, el cero a mano); **dos sobrevivían** al principio (el relleno y el contorno con colores de botas) y se escribieron las pruebas que los matan.

## 4. Lo que NO está bien (se dice, no se esconde)

- **Solo anda con el soldado.** Los hitos salen de las etiquetas de parte de `seer`. En la **vaquera** (brazo levantado hasta el sombrero, «cabeza» de 60 filas) el mentón cae en la fila 79, el resultado queda mal a ojo y las compuertas lo marcan (hombros: 7 celdas de diferencia; 56 celdas con otra parte): lo fija `test_limite_medido_la_vaquera_no_pasa_y_las_compuertas_lo_dicen`. Para la vaquera está la caballera (§3.k) y, como respaldo, el Resultado 2 del chat «Réplica». Mejora pendiente: hitos que no dependan de las etiquetas (silueta + color) y una cobertura de cabeza sin ala.
- **Estilo parecido, no idéntico:** B tiene más croma (3,6 contra 2,0), más contraste (35,7 contra 27,4), 24 colores contra 16, más brillos de 1 celda (0,92 % contra 0,53 %) y más «armonía» (51,8 contra 37,7). Es el ajuste que deja pasar la compuerta de paleta nueva; se puede afinar.
- **Volver a «ver» B con `seer`** da otras etiquetas (cabeza de 21 filas contra 18 por mi etiquetado, porque el pañuelo y el ala se parecen a la cabeza): la proporción vale por las celdas del cuerpo de A, que son las mismas, no por una etiqueta que reconstruya otro programa.
- A ojo (×8): se lee como un explorador y no como el soldado, pero la falda del abrigo tiene manchas claras grandes (textura), las botas son chicas, la funda de la mano de atrás casi no se distingue y el pelo de atrás es una mancha. El borde de la imagen limita la mochila (50 columnas de grilla).
- La silueta es la de A **más** accesorios: con las proporciones idénticas el IoU no puede bajar mucho más sin cambiar el volumen del cuerpo (capa, poncho, hombreras grandes); no se probó.
- **R2 de la realista (§3.e):** el primer intento (solo ropa) NO cumplió la guarda de silueta (IoU 0,87); la cumple el segundo, que agrega bolso y bandolera (equipo). La calibración del grano usa la misma medida que la puerta (por eso los controles), la cara y el pelo son los mismos, el volumen de la tela es una cúpula inflada y no un cuerpo 3D, y el cuerpo del resultado final por pinceladas no es píxel a píxel el de R1 (ΔE 0,5).
- **Verdad de cuerpo (§3.g):** los seis cuerpos salen de UNA malla de MakeHuman (el peso solo cambia cintura y cadera), no hay personas medidas (ANSUR II inaccesible: HTTP 403); los brazos (A-pose) quedan como el error grande a 45°/60° (IoU 0,76 con brazos contra 0,87 sin ellos); el perfil vale para el cuerpo desnudo y hay que aplicarlo dentro de `construir`, antes de la ropa; a 30° casi no mejora; un mutante es equivalente. Es una medida necesaria, no suficiente.

- **Perfil antropométrico del hijo y dibujos (§3.h):** a 90° queda en 0,738 (el mío 0,812; el inflado 0,697), el empeine sale 1,81 veces más grueso que el real, pelvis 0,74–0,83 y rodilla 0,65, y **la cabeza grande se aplana** (×2,4: IoU 0,699, peor que el inflado 0,702; casco del soldado de 0,299 a 0,139 de la estatura de profundidad). Mi perfil, aplicado tal cual a los dibujos del usuario, da una seta (7 y 9 violaciones de la guarda): con la franja humana queda el inflado en casi todas sus piezas. **No se conoce el costado real de ningún dibujo**: lo medido ahí es plausibilidad, no parecido, y la guarda solo ve excesos (no una pieza aplanada).
- **El sello «repetido sin la imagen» no podía correr dentro del APK (hallazgo posterior a §3.k; ARREGLADO en `c7eef50` y visto funcionar en el emulador de CI —Android 14 x86_64, 44 de 44 comprobaciones—; falta un teléfono real):** en Chaquopy `sys.executable` es `app_process64`, no un Python, y los tres sellos lanzaban otro Python (`verify.py`, `vestir.py`, `resultado2_filas.py`); lo mismo en el ejecutable congelado. Ahora, donde no se puede lanzar otro Python, corren **en este proceso** (`kernel_ai/aislado.py`, gancho de auditoría por hilo): misma firma que en otro proceso (medido en los tres), controles negativos en los dos modos, y el informe, la API y la interfaz lo dicen (`modo`, «dentro de la app»): es una garantía más débil, sin aislar la memoria. Detalle, pruebas, lo medido en el emulador y lo que NO se probó (teléfono real, ejecutable congelado de punta a punta, réplica pintada dentro de la app): `TRASPASO_PADRE.md` §3.1.

## 5. Cómo se usa

```
cd kernel
python -m kernel_ai.style.resultado2_filas tests/fixtures/refs_usuario ../demo/replica/resultado2/filas     # genera PNG ×8, mapa de prendas, JSON con todas las medidas
python -m kernel_ai.style.resultado2_filas tests/fixtures/refs_usuario ../demo/replica/resultado2/armadura armadura     # la caballera: ×8, 1×, mapa de prendas, las tres paletas, JSON con las compuertas y el sello (≈ 7 s)
```
```python
from kernel_ai.style import armario_filas as AF, resultado2_filas as RF
b, info = AF.vestir_filas(a)                     # a: Seen del original (solo se usa su modelo)
g = RF.compuertas(a, b, info, otros=[vaquera])   # g["ok"] + una entrada por compuerta
s = RF.sellar_filas(a, "ruta/a/la/imagen.jpg", carpeta_de_trabajo)   # ok = misma firma ×3 y 0 imágenes abiertas
```
```python
from kernel_ai.style import armario_armadura as AA
anc = AA.anclas(vaquera)                      # lo que la receta MIDE del modelo (o NoSeVeste con el motivo)
b, info = AA.vestir_armadura(vaquera, paleta="acero_y_azul")      # paletas: acero_y_carmesi (por defecto), acero_y_azul, bronce_y_granate
s = RF.sellar_filas(vaquera, "imagen.jpg", carpeta, **RF.SELLO_ARMADURA)   # el sello de la armadura (módulo, función y archivos a revisar)
```
```
python -m kernel_ai.style.ropa_pintada ../demo/replica/img2_realista.replica.json.gz /ruta/de/salida     # R2 de la realista: calibra, diseña, mide con controles, ajusta a pinceladas y sella (≈ 12 min)
```
```python
from kernel_ai.style import ropa_pintada as RP
r = RP.disenar(A, mk, grano=0.3, relieve=0.9, luz_k=0.6, forma=0.8)    # A: la réplica repintada; mk: RP.rasterizar(modelo)[0]; equipo_nuevo=False = el intento 1
med = RP.medir(A, r["img"], r["capas"], mk)                             # cuerpo, silueta (con y sin el equipo), paleta, estructura, retenidos, piezas, flotantes
```
```
python -m kernel_ai.character.solid.verdad ../demo/replica/solido/verdad_de_cuerpo     # cifras (JSON) + hojas de superposición, ≈ 1 min
python tools/perfiles_3d.py SALIDA [--solo inflado antropometrico …] [--rapido]    # los perfiles de §3.h (JSON + hoja de dibujos); imprime la tabla para pasarla por chat
```
```python
from kernel_ai.character.solid import verdad as VD, capas
r = VD.evaluar(cuerpo="hombre_robusto", yaws=(90, 60))                       # el 3D actual contra la silueta real a otros ángulos, con controles y grosor por estación
p = VD.perfil_relativo(); r2 = VD.evaluar(VD.con_perfil(p), cuerpo="mujer_robusta")   # el perfil medido (cuerpos que no usó)
r3 = VD.evaluar(lambda s: capas.construir(s, perfil=...), cuerpo="hombre")  # cualquier otra variante de `construir`
r4 = VD.medir_un_perfil(lambda s: capas.construir(s, perfil="antropometrico"), etiqueta="x", dibujos={"vaquera": seen})   # IoU 90/60/45/30°, grosor por estación y por altura, cabeza grande, guarda en los dibujos
VD.plausibilidad(modelo)["violaciones"]; VD.piezas_humanas(modelo)     # ¿alguna pieza con un grosor que ningún cuerpo medido tiene? ¿cuáles tienen proporciones humanas?
```

## 6. Cambios fuera de los módulos nuevos

1. `kernel_ai/character/solid/capas.py`: aditivo (ver §3.b; `cinturon` se agregó a `ROPA/CUELGA/SUELTA` para las prendas observadas de la vaquera).
2. `packaging/termux/install-termux.sh`: `pkg update` y `pkg install` se reintentan 4 veces con espera creciente. Motivo medido: en el CI de `427fba5` el trabajo «Android (Termux en un contenedor x86_64)» cayó a los 40 s con `429 Too Many Requests` de un espejo de Termux (`mirror.textcord.xyz`); Termux elige un espejo al azar en cada `pkg` y cada intento vuelve a elegir. Es un error externo y pasajero, no del código; el mismo reintento sirve a quien instala en un teléfono. Probado la lógica del reintento en local (falla dos veces y anda a la tercera; agota 4 y devuelve error); **el efecto real solo lo muestra el CI**.
3. `kernel_ai/character/replica/extras.py::solido`: para las imágenes originales llama a `observadas.observar` y le pasa las prendas a `capas.construir(prendas=)` (10 líneas; si falla lo dice en `prendas_observadas.error` y sigue con el cuerpo solo). El JSON suma `prendas_observadas` y la `nota_prendas` cambia. En la ronda 3 `solido(mask=, sketch=)` también arma imágenes pintadas (§3.d) y rechaza con las cifras un recorte que no es un cuerpo.
4. `capas.py` (ronda 3): `construir(rgb=, bloquear=)`, prenda `manga`, el caño que sobresale sale del cuerpo, `matrices` da a los huesos bloqueados la pose del torso y `barrido_de_poses(excluir=)` (el muestreo se acota a los huesos que quedan); sin esos parámetros todo es como antes.
5. `kernel_ai/server/characters.py`: la silueta del personaje pintado se factorizó en `_silueta_pintada` (la usa el trabajo `replica`, mismo código) y `replica_extra` «solido» le pasa a `extras.solido` la silueta si la réplica es «painted» (`_mascara_si_pintada`).
6. `kernel_ai/style/resultado2.py::vestir_imagen` (ronda 3, §3.i; ampliado en §3.k): **primero** llama a `resultado2_filas.vestir_con_armadura` (la caballera, si el cuerpo calza con sus anclas y cumple compuertas y sello); si no, y `compatible(a)` dice que el armario de la vaquera no calza, llama a `resultado2_filas.vestir_imagen_filas` en vez de rendirse; el informe del camino que siga lleva `armadura: {probada, ok, motivo}` (≈ 8 líneas en total); `tests/test_characters.py::test_personaje_nuevo_con_un_cuerpo_que_el_armario_de_la_vaquera_no_calza` reemplaza a la que esperaba el rechazo del soldado.
7. `tests/ui/ui_check.mjs` (archivo del chat «Réplica»; §3.j): un solo paso («la tarjeta «Réplica de una imagen» ofrece hacerla por cada imagen») demora a propósito la respuesta de `/api/styles/measured` y espera a que llegue antes de leer el texto; antes leía apenas existía el contenedor (carrera medida: 139 ms, 8 pasos en cascada).
8. `kernel_ai/style/armario_filas.py::_separar_de_a` (§3.k): `conservar` acepta un color (como antes) o varios (el contorno de dos anillos de la caballera); retrocompatible (prueba propia, con control: sin conservar se corren los dos colores cercanos).
9. `kernel_ai/cli.py::cmd_replica_extra` (solo el modo «nuevo», 2 líneas; §3.k): la línea final lee el informe con `resultado2_filas.resumen_de_lo_nuevo` en vez de claves que ningún armario escribe (era un `KeyError`).

## 7. Qué sigue (paquetes del padre)

**Primero: cerrar la rama** (CI de las dos corridas del commit final en verde, `verify_apk.sh`, cuerpo del PR #5 al día y el APK una sola vez; lista completa de pendientes y de cómo se cierra en `TRASPASO_PADRE.md`). El sello «sin la imagen» dentro de la app ya se vio funcionar en el emulador (§4). **Después (3D de la caballera, aplazado):** `para_3d` de la armadura (prendas con silueta propia sobre el cuerpo de la vaquera: casco, peto, tabardo, capa, grebas, guanteletes) y su medida de choques como la del explorador (§3.b); hoy la caballera es solo 2D. Probar la receta con un cuerpo «parecido» (la vaquera redibujada) y ofrecer en la app la elección de paleta.

~~C~~ hecho en esta ronda (§3.c, con lo que falta: ropa de la vaquera en poses, más personajes anotados, telas oscuras). D (GLB con PBR + capturas de Godot) lo tomó el chat «Réplica»; el 3D de la realista quedó hecho en §3.d (con sus límites: poses malas, espalda derivada, fragmentos sueltos). E: auditar cada empuje, reescribir el cuerpo del PR #5 con todas las métricas malas, higiene final y entrega. Ronda 4 (candidatos, medidos antes de prometer): otro peinado o color de pelo (hoy la cara y el pelo son los mismos), forma de codo en la manga que baja, y el cuerpo con profundidad en el 3D. Verdad de cuerpo (§3.g): ver con el hijo si adopta el perfil medido dentro de `construir` (antes de la ropa) y repetir la medida con su variante. Medida del perfil del hijo (§3.h): ver con el hijo si el techo de la cabeza pasa a ser relativo a la altura de la pieza y repetir con `medir_un_perfil`.
