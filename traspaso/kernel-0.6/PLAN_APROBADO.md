# Plan — Kernel 0.6: la Academia (rehacer sin calcar), ojos nuevos, 2D / 3D / 3D+2D de cuerpo completo, animación y tus dos documentos completos

## Contexto

Pediste que Kernel aprenda a rehacer una referencia **desde cero, sin usarla**, viéndola cada vez menos; que no entregue nada sin el 100 %; que haga 2D, 3D y 3D+2D siempre de cuerpo completo; que sume la prueba 2 (otra pose y cámara) y la 3 (animación); que tenga mejores "ojos"; y que cumpla **enteros** tus dos documentos.

Por qué la rama `claude/exciting-hamilton-ib6z2g` (5f48ff3) no cumplía:
- La réplica 2D **calca**: `character/replica/seer.py` + `build.py` leen la imagen y convierten cada mancha en polígonos; `replica/pintado.py` ajusta pinceladas directo contra ella.
- La escena 3D del baño usa **coordenadas marcadas a mano** (`pro3d/escenas/bano_realista.json`).
- `learning/desvanecido.py` ("ver cada vez menos") solo ajusta luces y colores: sin botón, sin examen ciego, sin volver atrás, sin cuerpo completo.
- Para ver usa solo U²-Netp (silueta) y MoveNet (17 puntos).

Se reutiliza: anatomía CC0 y Blender/Godot (`pro3d/`), perfiles con procedencia (`core/perfiles.py`), corridas reanudables (`learning/tracker.py`), aislamiento (`aislado.py`), verificación ciega (`replica/verify.py`), búsqueda en tu idioma (`research/`), cuadrícula, paleta, líneas y luz (`vision/`), métricas (`evaluation/metrics.py`).

## Una salvedad (no es técnica)

No voy a generar copias de los tres personajes de tus capturas: son de juegos de terceros. El motor queda capaz de hacerlo con cualquier imagen que le des, sin trabas agregadas.
- Con tus capturas hago la parte de **estilo** (lo que me dijiste que importa): aprender su estilo (las dos de píxel para 2D, la realista para 3D y 3D+2D) y crear en él personajes originales, sobre anatomía real (nada cilíndrico), con pose nueva y animación.
- La prueba "igual a la referencia" la corro con originales propios de dificultad parecida. Si me pasás una imagen de un personaje tuyo, la corro con esa.
- En este punto me aparto de tu documento 2 (§0 y §4: probar y validar solo con imágenes tuyas). Mis originales se arman por código, sin modelos generativos; solo prueban el programa y nunca entran al cerebro ni a tus perfiles.

## Qué es "100 %" (tu respuesta: todo en verde)

| Medida | Umbral |
|---|---|
| Pixel art | todos los píxeles iguales al arte limpio (sin ruido JPEG); también informo la diferencia cruda |
| Silueta | coincidencia ≥ 99 %, contorno a ≤ 2 px |
| Rasgos y posiciones | ≤ 2 px |
| Color por región | ΔE2000 medio ≤ 2 |
| Parecido visual | SSIM ≥ 0,95 y LPIPS ≤ 0,05 |
| Luz | brillo L* ≤ 3, dirección ≤ 10° |
| Fondo y piezas | objetos a ≤ 2 px; ninguna pieza de más o de menos |
| Proporciones | ≤ 1 % |

Si una sola falla, **no se entrega**.

## 1. La Academia — `kernel/kernel_ai/academia/`

En cada nivel el lienzo empieza en blanco; solo persisten el cuaderno (notas) y el cerebro. Para pasar hay que quedar en verde. La imagen de cada nivel se guarda para vos; el alumno no puede volver a verla.

| Nivel | Qué puede ver |
|---|---|
| 1 | la referencia siempre al lado |
| 2 | botón: cada apretada muestra una ventana (¼); sin tope |
| 3 / 4 / 5 | 40 / 16 / 6 miradas, cada vez más chicas |
| 6 | un solo vistazo entero en baja resolución |
| 7 | solo posiciones (ojos, frente, nariz, hombros…), sin imagen |
| Final | nada: cree que terminó, entrega, y recién ahí se compara |

- **Qué anota:** composición, silueta, proporciones, partes y rasgos, paletas, trazos y tramas, luz y cámara.
- **Reconocer lo que falta:** al final de cada nivel compara y lista sus errores. Si el juez ve que faltan, se lo dice sin señalar dónde. Vuelve al nivel donde cree que falló, corrige **todos** y vuelve a rendir. Sin tope de vueltas; reanudable.
- **Sin calcar:** un proceso aparte (`visor.py`) es el único que abre tu imagen; el lienzo solo acepta instrucciones de dibujo, nunca píxeles; la final se repite con la referencia presente, borrada y cambiada por basura y debe dar los mismos bytes; un alumno tramposo de prueba tiene que fallar.
- **Cerebro:** patrones (contornos, rampas, sombras, ojos, manos, tela…) con origen, versión y confianza. Son reglas y estadísticas aprendidas, no una red generativa.
- **Más rápido y mejor:** en una imagen nueva, con cerebro entrenado debe necesitar menos miradas, tiempo y notas que con uno vacío (hay prueba). Primero repasa sus errores y cada tanto casos viejos, para no olvidar.

Archivos: `visor.py`, `cuaderno.py`, `alumno.py`, `lienzo.py`, `niveles.py`, `juez.py`, `diagnostico.py`, `cerebro.py`, `sello.py`, `informe.py`.

## 2. Ojos — `kernel/kernel_ai/ojos/`

Cada uno con huella verificada (`tools/fetch_models.py`), paso nuevo `ojos` en `engine/bootstrap.sh` y una prueba que demuestre que funciona. Equipo auditado: 4 CPU, 15 GB RAM, ~60 GB libres, sin GPU; los modelos suman ≈1,3 GB. Todo local: tus imágenes no salen.

| Herramienta | Para qué | Licencia |
|---|---|---|
| DWPose + YOLOX | 133 puntos: cuerpo, cara, manos, pies | Apache-2.0 |
| SAM 2.1 tiny | recortar cada parte | Apache-2.0 |
| Grounding DINO tiny | encontrar "boina", "cinturón" por nombre | Apache-2.0 |
| Depth Anything V2 Small | qué está adelante | Apache-2.0 |
| BiRefNet lite / anime-seg | silueta fina (foto / dibujo) | MIT / Apache-2.0 |
| DINOv2 small | parecido entre imágenes | Apache-2.0 |
| RapidOCR | texto e interfaz | Apache-2.0 |
| LPIPS | diferencia perceptual (juez) | BSD |
| Florence-2 (opcional) | describir partes | MIT |

Descartados por licencia: MoGe-2, SAM 3, SAM 3D Body, DINOv3. En Android: visión clásica y los modelos chicos actuales. En tu PC no descarga nada sin preguntar.

## 3. 2D, 3D y 3D+2D

- **2D:** píxel (cuadrícula, paleta, grupos, contorno) y pintado (trazos: grosor, borde, textura). Animación cuadro por cuadro, sin marionetas salvo que el estilo lo pida.
- **3D:** cuerpo de anatomía CC0 ajustado **solo con los ojos** (nada a mano); ropa y equipo como piezas separadas; escenario, luces, materiales, UV y texturas pintadas. Blender (CPU) → Godot (gltfpack).
- **3D+2D:** el mismo 3D con la silueta exacta y pincelado encima (trazos en la textura que siguen al cuerpo, más capa para la cámara).
- **Riesgo real:** el 3D realista en verde a partir de una sola vista y sin GPU es lo más difícil; no puedo prometer que llegue. La compuerta no entrega hasta que llegue y te muestro las cifras reales. El 3D+2D está mucho más cerca que el 3D puro.

## 4. Cuerpo completo (resultados 1, 2 y 3)

- Detecta dónde se corta la figura e investiga en tu idioma la prenda: corte, época, con qué se usa, cómo se lleva, calzado, tipo de cuerpo, piel visible.
- Marca lo **inferido** aparte de lo observado, con alternativas; podés corregirlo antes de la final.
- Controla: piel igual bajo la misma luz, dirección de luz, continuidad de piso y pared, costura en el corte, pies apoyados, proporciones del estilo.
- El modelo es siempre de cuerpo completo, aunque alguna escena use la cámara de cerca.
- Se verifica recortando un render propio de cuerpo completo y comparando. Lo que nunca se vio no se puede comparar: se controla coherencia.

## 5. Prueba 2 y prueba 3

- **Prueba 2:** mismo personaje con pose, tamaño y cámara completamente distintos, partiendo de (a) mirar la imagen o (b) solo posiciones. Nada de ponerle un esqueleto a la imagen. No ve su resultado anterior. Controla proporciones, cara, colores y piezas; si falla, vuelve al paso del error.
- **Cambios:** ponerle la ropa o rasgos de otro personaje (perfiles separados).
- **Prueba 3:** regenera el modelo desde cero y debe lograrlo 3 veces seguidas (si no, vuelve al entrenamiento 1). Después anima: varios movimientos, cámara que gira, otra luz, entorno coherente.
  - Cada cuadro se controla: proporciones, pies que patinan, intersecciones, parpadeo.
  - Reconoce y aplica estilos de animación en 2D, 3D y 3D+2D: natural, anime (un dibujo cada 2 o 3 cuadros), píxel pose a pose; cartoon (aplastar, estirar, brillos) solo si lo pedís.
  - Un video tuyo sirve solo como referencia de movimiento.

## 6. Tus dos documentos, enteros

- Copiados tal cual a `kernel/docs/especificaciones/` (extraídos del chat, sin reescribir), más tu pedido como lista de requisitos. El repo es público.
- `MATRIZ.md`: cada sección y punto → módulo → estado (hecho / parcial / no se puede acá y por qué) → prueba. "Hecho" exige una prueba que pase.

| Secciones (M = motor creativo, P = producción visual) | Qué se construye |
|---|---|
| M0, M12, M13 · P1, P12 | perfiles de calidad y salida sin topes, medir antes de optimizar, auditoría de equipo |
| M1, M12 · P10 | ficha de producción (14 campos), 3 flujos, estructura de recursos, los 17 módulos con esquemas |
| M2, M3, M9 · P3, P5 | silueta primero, ficha de identidad, rasgos fijos y variables, perfiles de estilo, personaje y prenda, control de cambios |
| M4–M6 · P2 | 3D, híbrido y 2D a mano con sus controles de calidad; Krita, Pixelorama y Synfig por archivos; Terrain3D tras verificar versión |
| M7 | estados, puntos de agarre, colisiones, contacto, pruebas de física |
| M8, M9 · P7, P8 | cada palabra clave ligada a la operación que dispara |
| M10, M15 · P6 | registro de técnicas, búsqueda multilingüe trazable, memorias con fuente y confianza |
| M11, M16, M19 · P9, P13 | manifiesto de herramientas, licencias, procedencia, privacidad |
| M14, M17, M18 · P0, P11, P14, P15 | GdUnit4, matriz visual, métricas, informe de brechas, criterios de aceptación |
| P4 | las tres imágenes (ver la salvedad) |

Bloqueos reales acá: sin GPU (quedan pendientes las medidas de GPU) y las fuentes web en vivo están bloqueadas en este contenedor (se prueban en el CI).

## 7. La app

Vista **Academia** (`ui/js/views/academia.js`) y comando `kernel academia`: subís la imagen y ves por nivel qué miró, qué dibujó, la diferencia y sus errores; compuerta, aprobación del cuerpo completo, pruebas 2 y 3, descarga de fuentes. Android: escalera 2D; el 3D en PC.

## 8. Orden (todo de corrido, con puntos de guardado)

1. Rama, motor y modelos.
2. Documentos y matriz.
3. Ojos y Academia 2D (lo que más fallaba).
4. 3D, 3D+2D y cuerpo completo.
5. Pruebas 2 y 3.
6. Resto de los documentos.
7. App, comando y Android.
8. Pruebas completas, CI y entrega.

Estimación: 6 a 10 horas; pesan los renders en CPU, las pruebas (≈15 min por corrida) y el CI (≈40–60 min).

## Archivos

- **Nuevos:** `kernel/kernel_ai/{academia,ojos,produccion}/`, `ui/js/views/academia.js`, `tests/test_academia*.py`, `tests/test_ojos.py`, `tests/test_produccion.py`, `docs/especificaciones/`.
- **Cambian:** `cli.py`, `server/{app,ops}.py`, `ui/js/app.js`, `core/{paths,perfiles}.py`, `__init__.py` (0.6.0; datos versión 5 con migración), `research/investigate.py`, `pro3d/{anatomia,motor}.py`, `tools/fetch_models.py`, `pyproject.toml`, `engine/{bootstrap.sh,versions.lock.json,requirements*}`, `.github/workflows/kernel.yml`, `CLAUDE.md`.

## Verificación

1. Pruebas nuevas con controles negativos: alumno tramposo, un píxel distinto, cuadro deformado, referencia borrada.
2. Escalera completa sobre originales (píxel, pintado, 3D, 3D+2D): te mando las hojas con la imagen de cada nivel.
3. Prueba 2 contra el render real de la nueva pose; prueba 3 con defectos metidos a propósito que debe detectar.
4. Estilo aprendido de tus tres capturas y personajes originales en ese estilo.
5. `pytest`, `engine/bin/engine verify --only kernel`, CI en verde y captura de la app.

## Entrega

- Todo en `claude/exciting-hamilton-ib6z2g`; guardados intermedios con `[skip ci]`. Sin PR.
- El push final corre el CI, que **publica las descargas** como `kernel-0.6` (sin pisar 0.5). Aprobar este plan lo autoriza.
- APK una sola vez, al final, solo si mis compuertas pasan, el CI está verde y la huella coincide.
- Tus capturas ya están en el repo público (se decidió antes) y tu documento 2 pide no subir referencias: si me decís, las saco (quedan en el historial).
- Al terminar vuelvo al modo plan para lo que siga.
