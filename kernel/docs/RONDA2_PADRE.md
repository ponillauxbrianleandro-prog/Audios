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

1. `kernel_ai/character/solid/capas.py`: aditivo (ver §3.b).
2. `packaging/termux/install-termux.sh`: `pkg update` y `pkg install` se reintentan 4 veces con espera creciente. Motivo medido: en el CI de `427fba5` el trabajo «Android (Termux en un contenedor x86_64)» cayó a los 40 s con `429 Too Many Requests` de un espejo de Termux (`mirror.textcord.xyz`); Termux elige un espejo al azar en cada `pkg` y cada intento vuelve a elegir. Es un error externo y pasajero, no del código; el mismo reintento sirve a quien instala en un teléfono. Probado la lógica del reintento en local (falla dos veces y anda a la tercera; agota 4 y devuelve error); **el efecto real solo lo muestra el CI**.

## 7. Qué sigue (paquetes del padre)

C: prendas observadas (G6(a)) de los ORIGINALES (hoy `solido()` dice «no deja separar prendas» para el soldado y la vaquera) por regiones de paleta y filas del cuerpo; D: GLB con PBR + capturas de Godot (Forward+ y Mobile) + hoja 3D; E: auditar cada empuje del hijo, reescribir el cuerpo del PR #5 con TODAS las métricas malas, higiene final y APK una sola vez al final.
