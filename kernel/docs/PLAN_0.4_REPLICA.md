<!-- Plan «Kernel 0.4 Réplica», aprobado por el usuario el 26/12/2026 (modo plan). Documento de traspaso: el estado por puerta vive en ESTADO_0.4.md. -->

> **Diario largo (≈ 11 mil tokens): no se lee entero.** Cada sección con su rango de líneas está en `traspaso/INDICE_DOCS.md` y el estado final resumido, en `traspaso/ENTRADA.md`.

> **Para quien lo ejecute (chat nuevo):** lo escribió el chat que armó el plan; «yo» es ese chat y «vos / tu» es el usuario. La puerta **G0** (base 0.3 verificada, propósito en `CLAUDE.md`, referencias en `kernel/tests/fixtures/refs_usuario/`, plan y estado en la rama, rama empujada con CI verde) ya está hecha: ver `ESTADO_0.4.md`. Empezá por **G1**. El plan está aprobado: no lo rehagas; si una puerta cambia el enfoque, planificá en modo plan y pedí aprobación antes de implementar.

# Plan: Kernel 0.4 «Réplica» — que salga idéntico, sin techos, y seguir en un chat nuevo

## 1. Contexto

**Qué pasó.** Lo que viste (personajes que «no se parecen en nada», máscara de gas, sombrero y cinturón genéricos, ojos donde no van, mujer «de PlayStation 2», la búsqueda sin usar) es **Kernel 0.3 «Obra nueva»**, que armé yo en esta rama. La causa es de diseño y es mía:

1. **La identidad era una ficha ≤ 8 KB + un maniquí de formas simples** (`character/fit.py`, `character/mannequin/*`). Una ficha pierde justo lo que define al personaje (la máscara, el casco, la hebilla, los ojos, los pliegues) y lo que sobra lo inventa el generador: «genera cualquier cosa». La regla «nunca mira tu imagen» servía contra los recortes, pero como *representación* del personaje fue un error.
2. **El modo «Estudio»** (`character/reconstruct.py`) copia al 95–97 %, pero a lo bruto: sin silueta primero, sin partes, sin demostrar que se repite sin la imagen, y en pixel art no usa la cuadrícula.
3. **Techos que puse yo:** `game/godot_project.py` fija `gl_compatibility` (el renderizador más modesto de Godot) en todo juego; `agent/capabilities.py` tiene un campo `limit` y el estado «anda con límites»; `agent/planner.py` decide «el realismo se simplifica donde no llego»; la interfaz (`ui/js/lang/es.js`) muestra «Límites…». Eso empuja al sistema a simplificar.
4. **Buscar no es un paso obligatorio ni visible** en cada corrida.
5. **Reglas por defecto en vez de observación:** la vaquera **no tiene ojos** (una sombra del ala los tapa) y le puse; la protagonista de Rule of Rose tiene ojos, piel y ropa muy detallados y la planché.

**Medido hoy con tus imágenes** (las que reenviaste son idénticas byte a byte a las que ya tenía):
- **Vaquera 109×283:** arte **1:1, sin cuadrícula**; es JPEG con 7.498 colores; con 64 colores el 95,5 % de los píxeles queda a ΔE < 3 (97,7 % a ΔE < 5): el arte intencionado tiene paleta chica y el resto es ruido del JPEG. Hoy `vision/pixelgrid.detect` dice «no es pixel art» (lo confunde el JPEG): hay que arreglarlo.
- **Soldado 293×469:** celdas de **6 px** (≈ 49×78 celdas), 94,6 % con 48 colores. El «29», la botella y el hexágono «TMF» están **fuera de la cuadrícula**: son capas de interfaz, no del personaje.
- **Realista 734×408:** render 3D (Rule of Rose) con escenario.

**Estado del código.** Local: 4 commits de 0.3 sin subir + cambios sin commitear; la última corrida de pruebas terminó verde (`PYTEST_EXIT=0`). Remoto: `73b5eaa` con CI en verde y sin novedades de otros chats.

**Tus decisiones de hoy:** subir las 3 imágenes a la rama (carpeta de pruebas) y **un solo chat nuevo**, por puertas.

## 2. Propósito y reglas (van a `CLAUDE.md`; rigen para `engine/`, `kernel/` y `demo/`)

> El propósito de Kernel es poder crear **cualquier mundo, cualquier personaje y cualquier cosa tal y como se le describe, tal y como se le pide, tal y como se le muestra**, siendo capaz de **buscar, aprender, entender y perfeccionar**, sin ninguna limitación en nada.

1. **Silueta primero** (2D, 3D y 3D+2D): la silueta (pelo, cuerpo, ropa) sale idéntica a la del original; las formas geométricas se usan solo para ese boceto; después la silueta se pinta completa. Nunca formas básicas como aspecto final.
2. **Estilo ≠ personaje ≠ escenario:** se aprenden por separado y se combinan. El personaje conserva proporciones y rasgos; el estilo pone el realismo, el detalle y la textura.
3. **Se entrena hasta igualar**, y la prueba es repetirlo **sin la imagen**, sin recortes ni bitmaps.
4. **Se observa, no se supone:** si el original no tiene ojos, no se dibujan; si tiene cinturón con funda, se dibuja ese.
5. **Buscar y aprender siempre:** cada corrida investiga y lo muestra; más búsqueda nunca está de más.
6. **Sin techos** en la IA, en el aprendizaje ni en Godot/Blender: lo que falta se mide, se dice qué difiere y se sigue mejorando (no se escribe «no se puede»).
7. **Se mantiene:** nada de IA generativa de imágenes (difusión/GAN; lo pediste vos), claves solo con `request_credential`, información privada, y el APK **una sola vez al final del último mensaje**.

## 3. Diseño

### 3.1 Réplica: silueta → partes → volumen → detalle, y entrenar hasta igualar
Reemplaza a «ficha + maniquí» como representación del personaje. Se guarda un **modelo de réplica** (nuevo `character/replica/`), JSON + datos chicos, **sin ningún píxel de la imagen**:
- capas (personaje / escenario / interfaz; cada una detecta su propia cuadrícula);
- silueta vectorial exacta (escalones de la cuadrícula en pixel art; contorno subpíxel en pintado);
- partes en orden de pintor (pelo, sombrero/casco, cara, torso, brazos, manos, piernas, calzado, cinturón/funda, arma, accesorios…), cada una con región, color base, rampa de tonos, campo de volumen (qué zonas son más profundas) y su lista de trazos (`polígono`, `línea`, `curva`, `toque`, con pincel y etapa);
- esqueleto y pesos por parte (para otras poses) y registro de entrenamiento (rondas, métricas, mapas de diferencia).

Procedimiento (cada etapa se guarda como imagen para la tira de «Procedimiento»):
1. **Ver** (la única etapa que mira la imagen): cuadrícula y paleta robustas al JPEG (arreglo de `vision/pixelgrid.py`: 1:1 vs celdas), silueta exacta (`character/seeing.py` + correcciones tuyas con un toque), partes (`character/parsing.py` mejorado), luz.
2. **Silueta:** boceto con cápsulas/elipses (único uso de formas geométricas) → relleno de la silueta exacta. Puerta: IoU ≥ 0,999 (pixel) / ≥ 0,995 (pintado).
3. **Partes en bloques,** de atrás hacia adelante, cada una con su color base. Puerta: IoU por parte ≥ 0,98.
4. **Volumen:** inflado por parte (distancia al borde + zonas hundidas marcadas) → normales → niveles de rampa calibrados contra el original («lo profundo, más profundo»).
5. **Detalle:** contornos, brillos, patrones, marcas (insignia, hebilla, costuras) y ojos **solo si la referencia los tiene**.
6. **Entrenar hasta igualar:** cada ronda = (a) repintar desde el modelo **sin la imagen**, (b) mapa de diferencia por parte, (c) corregir/agregar trazos donde más difiere (error × área; más finos en cara, manos y objeto), (d) medir. Sigue hasta cumplir las puertas o agotar el presupuesto y se **reanuda** (trabajo en segundo plano con punto de control en `~/.kernel/`). La curva de aprendizaje queda guardada.
7. **Verificar sin la imagen** (siempre): repintar con la imagen **borrada** y con una basura en su lugar → idéntico al byte; guarda AST (adapto `character/mannequin/guard.py`: el repintado no importa lectores de imágenes ni la biblioteca); solo tipos de trazo permitidos y **sin bitmaps**; informe del % de trazos de 1 píxel (en pixel art ≤ 8 %, si no, falla). **Control negativo:** un repintador tramposo que lee la imagen tiene que fallar las tres.

Cómputo (sin GPU, 4 núcleos): el pintado realista usa partes en paralelo y trazos de 1–2 px hasta igualar; corre en segundo plano, sin tope de tiempo ni de espacio (se informa cuánto tardó).

### 3.2 «Idéntico», medido (Resultado 1: mismo personaje, misma pose, mismo todo, desde cero y con todo el procedimiento)
| Imagen | Qué es | «Idéntico» = |
|---|---|---|
| Vaquera | arte 1:1 (109×283) | silueta 100 % igual; ≥ 99,5 % de los píxeles con el mismo color de paleta que el original limpio; nada pintado fuera de la silueta; ≥ 97 % a ΔE < 5 contra el JPEG crudo |
| Soldado | celdas de 6 px | 100 % de las celdas del personaje iguales; la interfaz «29 / TMF» como capa aparte, también exacta |
| Realista | render 3D (734×408) | silueta IoU ≥ 0,995; en el personaje SSIM ≥ 0,98 y ΔE ≤ 1,5 (0.2 llegó a 0,954 con 20 mil pinceladas); ojos, labios, manos y revólver ≥ 0,95; **energía de textura ≥ 80 % de la del original** (el «plástico» es textura que falta) |

En las tres además: descriptores de estilo del resultado ≈ los del original (±10 %: contorno, niveles de rampa, brillos, densidad de detalle); tira de etapas; original | réplica | diferencia ampliada; curva de aprendizaje; sello «repetido sin ver la imagen ✓»; tiempo y pinceladas. Se informan también las métricas malas.

### 3.3 Estilo ≠ personaje ≠ escenario, y Resultado 2
- **Modelo de estilo** (nuevo `style/`): descriptores medidos de las réplicas y de la galería. Pixel: niveles de rampa y su ΔL, desvío de tono por rampa, regla de contorno (color, grosor, selectivo), dithering/suavizado, brillos de 1 px, sombra de suelo, sellos de textura, densidad de detalle, armonía/saturación. Pintado: ADN de pincelada por región, dureza de borde, luz (clave/relleno/borde), materiales (piel, tela, metal), grading. Se aprende de **muchas imágenes** (galería de estilo, por compañía/juego) con agrupación robusta y un bucle de consistencia (re-renderizar una imagen de la galería con el estilo y medir la distancia de descriptores). «Qué hace icónico a este estilo» = los descriptores que más separan a una galería de otra.
- **Personaje** = silueta normalizada + partes + vector de proporciones (cabeza/alto, hombros, torso, brazo, pierna, mano, pie…) + equipo + colores base. **Escenario** = otra capa con el mismo esquema.
- **Prueba de separación** (con controles): pasar el personaje A al estilo de B conserva las proporciones de A (±4 %) y acerca los descriptores a B (distancia a B < distancia a A); control negativo: A sin cambiar queda más cerca de A.
- **Resultado 2** (otro personaje, equipo y ropa distintos, **proporciones idénticas** al primero): modo «personaje nuevo» con el mismo procedimiento (silueta nueva respetando el vector de proporciones → partes → volumen → detalle, en el estilo aprendido). Las partes salen de un **armario** (`character/closet/`: sombreros, cascos, máscaras, anteojos, cinturones+fundas+hebillas, chaquetas, chalecos, vestidos, pantalones, botas, guantes, armas, mochilas, insignias…) dibujadas como programas vectoriales con detalle (no cápsulas ni elipses), más partes **aprendidas** de las réplicas; siempre repintadas con el estilo, nunca recortes. Guardas de novedad: silueta ≤ 0,85 de IoU con cada original, otro conjunto de partes, otra paleta. Puerta: proporciones del nuevo = las del primero ±4 %.

### 3.4 Otras poses y ángulos
- Cada parte guarda sus trazos en coordenadas locales: para posar se **deforman los trazos con el esqueleto** y se repintan con el pincel (no se mueven píxeles); el sombreado se recalcula con el volumen de la parte y las rampas calibradas, y los detalles viajan con la parte. **«Pose cero»:** la pose original reproduce el Resultado 1 exacto (prueba).
- Animaciones: reuso `character/mannequin/{skeleton,poses,secondary}.py` (IK, pie apoyado, arma en la mano); cada cuadro se pinta con el mismo procedimiento.
- **Más vistas:** la sección de personaje acepta **todas las imágenes que quieras** (otros ángulos y poses); cada vista es un modelo de partes y entre vistas se interpola por rotación. Kernel **busca por su cuenta** más vistas (hoja de modelo, «turnaround», sprites) y predice las que faltan por reglas (simetría, continuidad de prendas), marcadas «inferido».
- Puertas para poses nuevas: partes y paleta conservadas (≥ 0,95 por parte), largos de miembro ±3 %, sin costuras ni huecos, revisión visual.

### 3.5 3D y 3D+2D: Cuerpo → Ropa → Pincel
- **Cuerpo:** base humana abierta (malla y targets de MakeHuman: CC0 desde 2020; el código de MPFB2 es GPLv3, solo como herramienta de desarrollo, no se empaqueta), con la licencia verificada sobre el texto original antes de adoptarla. Se ajusta a la **silueta exacta** (pelo incluido) en la vista de referencia: forma y pose por optimización con un rasterizador de siluetas propio (NumPy); proporciones estilizadas con deslizadores por parte. Puerta: IoU ≥ 0,99. Las partes no humanas (máscara de gas, casco, arma) son mallas por extrusión multicapa de su propia silueta con el volumen del paso 4 (no esferas).
- **Ropa:** cada prenda tiene su silueta y su cáscara; se simula (Blender Cloth en PC; PBD en NumPy en el teléfono) con colisión contra el cuerpo: **el cuerpo no atraviesa la ropa** (campo de distancia: 0 penetraciones) y la ropa reacciona a la pose.
- **Pincel:** el procedimiento de réplica corre **sobre cuerpo y ropa en el espacio UV**: se pintan **todas** las partes, también las que no se ven (completadas por simetría/continuidad, marcadas «inferido»); mapas de normales/rugosidad/AO generados de los trazos; materiales CC0 (Poly Haven, ambientCG) cuando aportan. Puerta: «píxeles con textura genérica o blanca» = 0 en cualquier pose (rodilla incluida).
- **Render:** Blender (Cycles/EEVEE: piel con SSS, pelo en hebras o tiras, ojos con córnea) es el protagonista en 3D; en 3D+2D el render es la base (`reconstruct(layer=...)`) y manda el pincelado; en juegos, Godot con el renderizador que corresponde; en el teléfono, previsualización con rasterizador propio.
- Puertas 3D: silueta IoU ≥ 0,99 en la vista de referencia, 0 penetraciones, texturas 100 % completas, energía de textura ≥ 80 % del original, color por parte y revisión visual lado a lado. Si no llega, otra ronda: no se baja la meta.

### 3.6 Buscar y aprender sin parar
- Cada corrida abre con **«Investigar»** (visible en «Procedimiento»): consultas por personaje, estilo y compañía («hoja de modelo», «sprite sheet», «vista lateral/trasera», nombres de equipo). Cada resultado muestra **fuente, licencia, autoría y qué cambió** (una vista extra, la paleta, una pose, un material). Si una fuente falla (429, robots, sin red) se dice y se prueba otra.
- **Fuentes ampliadas:** Wikimedia Commons, Openverse, Internet Archive, Library of Congress, museos (ya están Cleveland y ARTIC), **Poly Haven y ambientCG** (CC0: materiales, HDRI, modelos), Quaternius y Kenney (CC0), OpenGameArt, GitHub (proyectos abiertos de Godot y Blender con licencia verificada, para aprender recetas de render), y con tu clave en Ajustes: Europeana, Smithsonian, Flickr, Pexels, Unsplash, Sketchfab. Las APIs se usan con su etiqueta (identificación honesta y genérica, espaciado, reintentos); las páginas web siguen respetando `robots.txt`.
- **Herramientas avanzadas (permiso tuyo),** de a una, con licencia de código y de pesos verificadas, `add_repo` y clonado superficial: analizadores que solo miden — segmentación (MobileSAM, EfficientSAM, SAM 2 tiny: Apache-2.0), pose (MoveNet, RTMPose), profundidad (versiones chicas con licencia abierta). Corren en PC y CI con torch/onnxruntime (ya están en el entorno); la app del teléfono sigue con NumPy/SciPy/Pillow y su respaldo clásico. Evaluado y por ahora no adoptado: SAM 3D Body (su licencia restringe usos ligados a armas —hay personajes armados— y es pesado sin GPU; se revisa el texto original antes de descartarlo del todo).

### 3.7 Sin techos: qué se cambia
- **Godot** (`game/godot_project.py` y plantillas): renderizador por destino — `forward_plus` (PC), `mobile` (Vulkan, pensado para celulares), `gl_compatibility` solo si se pide (equipos viejos o web) — y **todo lo que cada renderizador ofrece** según la tabla oficial de Godot (MSAA/TAA, SSAO/SSIL/SSR, glow, niebla volumétrica y SDFGI donde existan, sombras 4096 con cascadas, tonemap filmic/ACES, materiales PBR con normal/ORM, SSS/rim/backlight, LOD, Jolt). Se verifica con `engine verify` en Forward+ y Mobile (Forward+ ya se verificó en `timestop`).
- **Capacidades y planificador:** `limit` → `next` («qué mide / próxima mejora»); estados «anda» / «en mejora» / «no disponible acá» (red o hardware) / «sin probar» / «aprendiendo» (en vez de «anda con límites» y «todavía no sé»); decisión del planificador: «pinto en más pasadas hasta igualar».
- **Interfaz y docs:** «Límites…» (`know.limit_k`, `plan.limits`, `train.d_limits`, `research.limits`) pasa a «Qué falta / próxima mejora»; se reescriben las secciones de límites de `kernel/CLAUDE_DEV.md`, `kernel/docs/AUDITORIA_0.3.md` y `engine/docs/KNOWN_ISSUES.md` como «próximas mejoras medidas». La honestidad se mantiene: cada informe dice con números qué difiere todavía.

### 3.8 Lo que sigo sin hacer (con motivo)
1. **IA generativa de imágenes** (difusión/GAN, Local Dream…): contradice «a puro pincelado» y la regla de `CLAUDE.md` que pediste vos. Todo lo demás sí (analizadores, motores de render, bibliotecas CC0).
2. **Hacer que Kernel se haga pasar por un teléfono o navegador para esquivar bloqueos, ni meterle yt-dlp/Snaptube:** viola los términos de esos servicios. En su lugar: APIs abiertas, compartir desde tu teléfono y navegador integrado con tu propia sesión.
3. **Abrir la app a internet:** escucha solo en `127.0.0.1`; «Enviar informe» reemplaza la conexión remota.
4. **Declarar «idéntico» sin medirlo:** cada puerta tiene su número y su evidencia.

## 4. Orden de trabajo y puertas (aviso en cada una con imágenes, **sin APK**)

**G0 — este chat, apenas apruebes:**
1. Cierro 0.3: suite rápida completa + suite con Python 3.10 / NumPy 1.23.3 / SciPy 1.8.1 / Pillow 11.0.0 + UI; commit local de lo pendiente (`tools/acceptance.py`, `docs/AUDITORIA_0.3.md`, color del sombrero, análisis por `seeing`).
2. `CLAUDE.md`: propósito y reglas (§2).
3. Tus 3 imágenes → `kernel/tests/fixtures/refs_usuario/` + `README` (procedencia, huellas y aviso de que son capturas de juegos de terceros usadas solo como referencia de prueba; se retiran si lo pedís). **Fuera de la rueda, el ejecutable y el APK**, con prueba automática; las pruebas se saltean si faltan.
4. Plan operativo → `kernel/docs/PLAN_0.4_REPLICA.md` y `kernel/docs/ESTADO_0.4.md` (estado por puerta, para que ningún cambio de contexto lo pierda).
5. Traer `origin`, empujar a `claude/sweet-knuth-32qz5u` y esperar **CI en verde** (se republica `kernel-latest` con la base 0.3: sin `REQUEST_INSTALL_PACKAGES`, aislamiento de logos, movimiento, buscador con salud).
6. `create_session`: mismo repositorio y rama (`outcome_branch=claude/sweet-knuth-32qz5u`), mismo entorno que este chat (red abierta para buscar y bajar herramientas), título «Kernel 0.4 Réplica», con el traspaso: lee `CLAUDE.md`, `kernel/docs/PLAN_0.4_REPLICA.md`, `ESTADO_0.4.md` y `kernel/CLAUDE_DEV.md`; el plan **ya está aprobado**, ejecuta por puertas y vuelve a planificar solo si una puerta cambia el enfoque. Desde ahí **este chat no empuja a la rama** mientras el otro trabaja; reviso cada puerta y te aviso.

**Chat nuevo (G1–G7):**
- **G1 Sin techos y buscar siempre:** §3.7 completo + paso «Investigar» obligatorio y visible en cada corrida + arreglo de `pixelgrid` (1:1 vs celdas con JPEG).
- **G2 Réplica pixel:** vaquera y soldado, Resultado 1 con tira de etapas, curva de aprendizaje, verificación sin imagen y control negativo.
- **G3 Réplica pintada:** realista (cara, manos, revólver; escenario como capa aparte), con métricas buenas y malas.
- **G4 Estilo ≠ personaje + Resultado 2** para las 3 imágenes, con pruebas de separación y de novedad; galerías de estilo con muchas imágenes.
- **G5 Poses, ángulos y animación** de la réplica + vistas extra desde la búsqueda.
- **G6 3D y 3D+2D:** cuerpo → ropa → pincel → render Blender/Godot, frente al original.
- **G7 App y entrega:** pantallas (Personajes con varias imágenes y «buscar más vistas»; Estilos con galería y «qué lo hace icónico»; Réplica con curva, comparación y sello; Investigación visible), migración de datos con copia previa (`schema_version`), versión 0.4.0, docs, CI de 12 trabajos en verde, informe final y **el APK una sola vez, al final del último mensaje** (con su huella y la misma firma, para que se instale encima).

Cada puerta: pruebas verdes → traer y fusionar → empujar → CI verde → mensaje con imágenes → actualizar `ESTADO_0.4.md`.

## 5. Archivos críticos y reutilización
- **Reuso:** `artistic/{brush,painter,pixelart,capsule}.py`, `vision/{pixelgrid,palette,color}.py`, `character/{seeing,parsing,rig,reconstruct,mesh3d,body3d,gltf}.py`, `character/mannequin/{guard,style,skeleton,poses,secondary}.py`, `agent/{capabilities,planner}.py`, `research/*`, `server/{characters,jobs,ops}.py`, `ui/js/views/characters.js`, `ui/js/procedure.js`, `pro3d/{blender.py,blender_scene.bpy}`, `engine/blender/lib/{kb,kchar,kfig}.py`, `engine/project-templates/timestop` (Forward+), `game/godot_project.py`.
- **Nuevo:** `character/replica/` (modelo, ver, silueta, partes, volumen, repintado, entrenar, verificar, pixel, pintado), `style/` (modelo, descriptores, intercambio), `character/closet/` (armario), `character/solid/` (cuerpo, ropa, UV, render), `research/{gallery,materials,views}.py`, `docs/{PLAN_0.4_REPLICA,ESTADO_0.4}.md`, `tests/fixtures/refs_usuario/` y las pruebas de cada uno.
- **Se degradan** (siguen como apoyo, no como identidad): la ficha de diseño y el maniquí; el modo «Estudio» queda como atajo de copia.

## 6. Verificación
- Por puerta: pruebas nuevas con **controles negativos** (el repintador tramposo falla; pose cero reproduce el original; pasar a otro estilo acerca a B y no a A; una máscara corrompida baja la puerta de silueta; una referencia con ojos sí dibuja ojos y la vaquera no).
- `cd kernel && /opt/kernel-engine/venv/bin/python -m pytest -q -m "not slow"` + la misma suite con Python 3.10 / NumPy 1.23.3 / SciPy 1.8.1 / Pillow 11.0.0 (el código de la app es NumPy/SciPy/Pillow; torch y onnxruntime solo en PC, con respaldo).
- `kernel/tools/acceptance.py` (actualizado): por imagen, Resultado 1 y 2, evidencia chica en `demo/replica/` y `engine/QA/evidence/`, tabla de métricas con las malas y antes/después contra 0.2 y 0.3.
- `engine verify --only kernel|pytorch` y un chequeo nuevo de Godot (Forward+ y Mobile con PBR, glow y lo que ofrezca cada uno).
- UI con Playwright; emulador Android 14 en CI; `apk_check` (sin `REQUEST_INSTALL_PACKAGES` y sin fixtures de terceros); migración con copia previa.
- Final: CI de 12 trabajos en verde, huella del APK verificada, APK una sola vez.

## 7. Riesgos honestos (lo que se mide y se sigue mejorando)
- **JPEG:** el «idéntico» del pixel art es al arte intencionado (paleta limpia); se informa también contra el JPEG crudo. El ruido de compresión no se puede recuperar.
- **Realista:** la réplica codifica la imagen en pinceladas (es la prueba de fidelidad del método); lo que generaliza (otras poses, 3D) se mide con silueta, paleta, partes, textura y revisión visual, y se itera hasta pasar.
- **Cómputo sin GPU:** de minutos a decenas de minutos por imagen en la etapa de réplica; corre en segundo plano y se reanuda.
- **Teléfono:** la app usa NumPy/SciPy/Pillow; Blender y Godot completos son de PC; en el teléfono la previsualización es del rasterizador propio.
- **Un chat empuja a la vez** (cada empuje republica `kernel-latest` y corre el CI): este chat se frena cuando arranca el otro.
- **Continuidad:** es trabajo largo en varios contextos; `PLAN_0.4_REPLICA.md` y `ESTADO_0.4.md` en la rama lo sostienen.
- **Imágenes de terceros en un repo público** (decisión tuya): quedan con aviso y fuera de los paquetes; las retiro si me lo pedís.
