<!-- Plan de la «Ronda 2» (el chat padre también escribe código), aprobado por el usuario el 26/12/2026 ≈ 17:45 UTC. Archivo original fuera de la rama (carpeta de planes del chat padre): reconstruido de su transcripción (una escritura y cuatro ediciones). Es historia: lo que se hizo de cada paquete (A–E) está en `kernel/docs/RONDA2_PADRE.md`. -->

# Plan: Kernel 0.4 «Réplica» — Ronda 2: el chat padre también escribe código y ayuda al chat «Réplica»

> El plan maestro de 0.4 (propósito, procedimiento, puertas G0–G7) sigue vigente y vive en la rama: `kernel/docs/PLAN_0.4_REPLICA.md`; el estado por puerta, en `kernel/docs/ESTADO_0.4.md`. Este archivo solo agrega **cómo se reparte el trabajo ahora** y **qué toma el padre**.

## 1. Contexto

**Qué pidió el usuario (mensaje real, 26/12 ≈ 17:30 UTC):** «Seguí con todo, ayudá al chat con trabajo y todo lo que necesita, siempre se puede mejorar, tenés permiso». Hasta ahora yo (padre) solo auditaba y vigilaba el CI; el hijo («Kernel 0.4 Réplica», `session_01RnS8Jxm2A2j3xhLjAaRDAL`) escribía todo y era el único que empujaba. Cambia: el padre también escribe código, y el tope de «las 19:15» deja de ser un cierre (se mejora por **rondas**, una ronda = un empuje + su CI ≈ 1 h).

**Estado medido hoy (bueno y malo; el hijo empujó `427fba5` a las ≈ 17:38 con 8 commits, suite completa 0 fallas; el CI de `832b458` cerró con 20 trabajos en verde, 2 «skipped» de la corrida de PR por diseño y macOS cancelado por falta de runner):**
- R1 ×3 (vaquera, soldado, realista): hecho, con sello «sin la imagen» (la realista: SSIM 0,9804).
- R2 vaquera (pixel, estilo propio, cuerpo intacto): hecho dos veces; aceptable, con defectos a ojo (pelo que parece barba, fusil como palo, restos de contorno).
- R2 soldado (`427fba5`, «en su lugar»): proporciones 0 celdas, IoU 0,808, paleta 0,040 por celdas / 0,241 por colores, sello sin imagen ✓ con control AST, arma cambiada a escopeta de corredera. Sigue siendo **casi el mismo soldado**: el casco solo cambia de color, el armario es el de la vaquera reescalado, la silueta casi no cambia. Medí: el soldado es 57×38 celdas, **una celda ≈ 5 % de cabeza/torso/hombros**: con ±4 % «idéntico» = 0 celdas. Falta verlo a ojo (lo audito yo).
- R2 realista: no hecho. Swap de estilo en pintadas, a nivel de imagen, ahora con **descriptores retenidos** (los escribió el hijo): distancia retenida soldado 0,540→0,198 y vaquera 0,495→0,169, con control de grano blanco en 0,525/0,515 (separa); pero la **coherencia de orientación empeora** (0,66→0,37; la realista 0,78) y el borde sigue blando: no hay pincelada. Siguiente paso del hijo: `pintado.fit` sobre X→Y.
- Poses pintadas: pose cero 0 px; poses reales con fantasmas (±18°: ≈ 565 px fuera de las partes que se mueven; el residuo no distingue completar de no completar y por eso no da ✓).
- 3D: cuerpo «globo» inflado de la silueta; ropa sin atravesar (0/90 poses), 83 % de poses sin ningún choque; `prendas: []` para las imágenes originales (las partes de las réplicas pixel son genéricas: head, torso, arm_*, hand_*, leg_*, foot_*); GLB solo con albedo; sin captura en Godot.
- PR #5: cuerpo de texto de 0.2. macOS sin runner de GitHub (se reintenta UNA vez, sobre el commit final).
- El hijo planea ≈ 18:30 `pintado.fit`, luego G7, y un último empuje ≤ 19:15: le avisé que ese tope ya no es un cierre.

## 2. Enfoque

**Reparto.** *Hijo:* estilo por trazos (`pintado.fit` sobre X→Y, medido con sus descriptores retenidos), G7 (pantallas, docs, migración `schema_version`, 0.4.0); ya empujó `427fba5` y su CI está corriendo. *Padre (yo):* paquetes A–E de abajo, en mi contenedor, en **módulos nuevos** (no toco los archivos que el hijo edita: `vestir.py`, `transferir.py`, `pose.py`, UI), salvo un cambio chico y avisado en `capas.py` (constantes de prendas).

**Protocolo de empuje (el CI cancela la corrida anterior de la misma rama):** el hijo empuja primero sus commits; cuando termina ese CI (o pasan > 70 min) empujo mis módulos nuevos y le aviso el SHA; él hace fetch+merge antes de su próximo empuje. Nunca dos empujes dentro de la misma ventana de CI. Solo a `claude/sweet-knuth-32qz5u`, sin force-push, sin PR nuevo, commits con los trailers del sistema.

**Cierre:** cada demostración (R1 ×3, R2 ×3, swap pintado, 3D + ropa, poses) cumple su puerta, o tiene **dos intentos medidos y documentados** con qué falta y por qué. Nada de «no se puede»: se mide, se dice qué difiere y se sigue.

## 3. Paquetes del padre (cada uno con puerta medible y control negativo)

**A. Auditar `427fba5` y los retenidos del hijo** (≈ 45 min; primero, apenas se apruebe este plan; el hijo ya escribió los descriptores retenidos, así que **no los duplico**).
- Traer el commit (`git fetch` + `merge --ff-only`), correr la suite rápida, mirar **a ojo** (×8) el R2 del soldado y la hoja del swap, y medir por mi cuenta con scripts propios: celdas del cuerpo movidas (0), IoU contra el soldado y contra el R2 de la vaquera, paleta por colores, proporciones en celdas (`audit_prop_cells.py`), piezas flotantes, y si «arma cambiada» y «casco recoloreado» alcanzan para «otro personaje».
- Revisar los retenidos con control negativo propio: la misma imagen X→Y con grano blanco de iguales cuantiles (debe dar retenida alta) y X→X (debe dar ≈ 0); si el hijo reporta ✓, que haya una medida que pueda fallar detrás.
- Informar al usuario (imágenes + cifras buenas y malas, sin APK).

**B. Armario por filas + R2 del soldado v2** — `style/cuerpo_filas.py` (hitos del cuerpo por fila: coronilla, mentón, hombros, cintura, entrepierna, rodillas, pies; extremos izq./der. por parte) y `style/armario_filas.py` (≈ 2–3 h).
- Cada prenda se calcula **desde las filas del cuerpo destino** (no con coordenadas fijas de la vaquera): cobertura de cabeza (gorra/sombrero/capucha, de forma distinta al casco), chaleco/chaqueta fila por fila + margen, cinturón + funda en la fila de la cintura, botas/polainas, guantes, arma en la mano (pistola/escopeta), bandolera/mochila. Se pintan con lo que ya existe (`vestir.pintar_pieza`, `rampa`, `rematerial`, `textura_de_tela`, `reglas` = reglas **medidas** del estilo de A).
- `vestir_filas(a, atuendo, semilla)`: primero **saca** lo propio de A que no es cuerpo (casco, fusil), completando lo tapado (cabeza bajo el casco, manos del fusil) con el vecino del cuerpo y marcándolo «inferido»; después viste. Cuerpo intacto (0 celdas movidas).
- Puertas del R2: proporciones 0 celdas en las 5 magnitudes; IoU ≤ 0,85 con A y con el R2 anterior; paleta compartida ≤ 0,35 por colores; ≥ 5 prendas con silueta propia; sin piezas flotantes (componentes conexas); `solo_recoloreado` falla; sello sin imagen (misma firma ×3, 0 imágenes abiertas); revisión a ojo a ×8 (la miro yo). Evidencia en `demo/replica/resultado2/`.

**C. Prendas observadas (G6(a))** — `character/solid/observadas.py` + cambio chico en `capas.py` (`ROPA`/`CUELGA`/`SUELTA` aceptan los nombres nuevos) (≈ 1–1.5 h).
- Dentro de head/torso/leg/foot de un `Seen` pixel: regiones conexas de paleta que no son piel ni pelo → sombrero, camisa/chaleco, cinturón+funda (banda en la cintura), pantalón, botas; nuevas partes con nombre y marca «observada». Las imágenes originales dejan de dar `prendas: []` **si** la segmentación pasa la puerta.
- Puerta: IoU ≥ 0,90 por prenda contra una máscara anotada a mano **independiente** (la hago yo mirando el ×8, antes de correr el código); control negativo: máscara corrompida baja el IoU bajo la puerta; imagen sin ropa distinguible → `[]` con nota.

**D. GLB PBR + Godot + hoja 3D (G6 d–f)** — `character/gltf.py`, `engine/project-templates/glbview/` (proyecto mínimo de Godot que carga el GLB), `extras.solido` (≈ 2–3 h; ronda 3).
- glTF con `normalTexture` (de la altura de pincelada/rampa), `metallicRoughnessTexture` (rugosidad por material: tela, metal, piel) y `occlusionTexture`; se valida importándolo en Blender y en Godot.
- Capturas con `engine godot shot` en **Forward+ y Mobile** (luz clave + relleno + borde, sombras, glow), evidencia en `engine/QA/evidence/` y `demo/replica/solido/`; hoja lado a lado: original | réplica 2D | Blender | Godot F+ | Godot Mobile, con IoU de silueta por vista, color por parte y energía de textura.
- 3D de la realista: sus partes pintadas (vestido, mangas, cuello, broche) como prendas observadas sobre un cuerpo inferido (profundidad antropométrica por segmento con control negativo); si no llega a IoU ≥ 0,99, queda medido y se itera.

**E. QA independiente, PR #5 y entrega** (continuo)
- Auditar cada empuje del hijo con mis scripts (`audit_g5_*`, `audit_g6_barrido.py`, `audit_r2*`, `audit_prop_cells.py`) y mirar las imágenes; informar al usuario con cifras buenas y malas, sin APK.
- Reescribir la descripción del PR #5 (REST PATCH `repos/ponillauxbrianleandro-prog/Audios/pulls/5`; hoy es de 0.2) para 0.4, con TODAS las métricas malas; higiene final (sin archivos > 20 MB, `.ps1` ASCII, sin claves en el diff contra main).
- CI de las dos corridas del commit final en verde (macOS aparte; **un solo** re-run y solo sobre el commit final); `verify_apk.sh <commit final>`; **APK una sola vez, al final del último mensaje**, con `SendUserFile`.

## 4. Orden aproximado (estimaciones, no promesas)
Ronda 1 (ahora → ≈ 19:00): A (auditoría de `427fba5`) y B en mi contenedor (`cuerpo_filas` + cobertura de cabeza nueva + prendas por filas); el CI de `427fba5` corre ≈ 1 h; empujo mis módulos nuevos cuando cierre (o pasada 1 h 10 min) y aviso el SHA. Ronda 2: B terminado (+ C). Ronda 3: D. Después, rondas de mejora según lo que muestren las auditorías, hasta el cierre de §2.

## 5. Verificación
- Siempre antes de empujar: `cd /home/user/Audios/kernel && /opt/kernel-engine/venv/bin/python -m pytest -q -m "not slow"` (más las pruebas nuevas) y las pruebas nuevas con NumPy 1.23 (lo corre el CI `compat-apk`; código de la app = NumPy/SciPy/Pillow).
- Cada paquete: controles negativos (el que no puede fallar no prueba nada) y revisión visual propia de las imágenes (×8 en pixel).
- CI: `bash $SP/ci.sh SHA` en las dos corridas; `kernel-latest` = commit esperado; `verify_apk.sh` (ensayo, sin entregar).

## 6. Lo que sigo sin hacer
IA generativa de imágenes (difusión/GAN); claves fuera de `request_credential`; abrir la app a internet; hacerse pasar por teléfono o navegador; declarar «idéntico» sin medirlo; mergear o aprobar el PR; APK a mitad del trabajo.
