# ENTRADA — leé solo esto para arrancar (≈ 4,5 mil tokens, medido)

> **Hay trabajo más nuevo (0.6), en la rama `claude/exciting-hamilton-ib6z2g`: leé primero `traspaso/KERNEL_0.6_SIGUE.md`** (y después, si hace falta, `traspaso/KERNEL_0.6.md`) (0.5 quedó en `traspaso/KERNEL_0.5.md`). Lo de abajo describe 0.4.

Rama `claude/sweet-knuth-32qz5u` = todo el trabajo de **los dos chats** de Kernel 0.4 «Réplica» (el ejecutor y el padre) más el motor. **No leas enteros** `ESTADO_0.4.md`, `RONDA2_PADRE.md`, `PLAN_0.4_REPLICA.md` ni los `TRASPASO*.md` de `kernel/docs/`: suman ≈ 92 mil tokens (≈ 37 mil cada diario grande, medido) y un chat nuevo ya nace con ≈ 80 mil. Si necesitás un dato de ellos: `traspaso/INDICE_DOCS.md` da el rango de líneas de cada sección y se lee con `Read` (`offset`/`limit`). Las reglas del usuario están en `CLAUDE.md` (se carga solo). Abrí los chats en el entorno **`audios-motor-kernel`**. **Lo primero que se hace:** `engine/bin/engine status` (→ `core_ready: true`) y `bash traspaso/herramientas/verificar_rama.sh` (lo esperable: `adelante=0 atras=0`; en un chat nuevo `nombre=HEAD` es normal —HEAD suelto— y compara con `claude/sweet-knuth-32qz5u`; si dice `limpio=NO`, mirá qué archivos sueltos hay con `git status --short` antes de empujar).

## Qué es
- `engine/`: motor creativo (Godot 4.8, Blender 4.5, audio, QA, Roblox) en `/opt/kernel-engine`. `kernel/`: **Kernel**, IA propia que aprende estilos en cápsulas y pinta con trazos, píxeles y 3D (**nunca** IA generativa de imágenes), con app local (servidor + interfaz web, PC y APK de Android). Versión **0.4.0 «Réplica»**, que pidió el usuario porque 0.3 «no se parecía en nada».
- **El pedido del usuario** (resumen; el texto completo está en `CLAUDE.md`): crear cualquier personaje o mundo tal como se describe o se muestra, **sin techos**; silueta primero, estilo ≠ personaje ≠ escenario, entrenar hasta igualar «sin ver la imagen», observar y no suponer, buscar y aprender siempre. Resultado 1 = el mismo personaje desde cero; Resultado 2 = solo el estilo, con otro personaje y proporciones idénticas.
- Preferencia permanente del usuario: **«Siempre mantener activo el modo plan»** (ante un alcance nuevo y grande: modo plan y pedir aprobación). Español rioplatense, perfeccionista: resultado final, con imágenes y con las cifras malas.

## Estado final de 0.4.0 (cifras buenas / malas; evidencia en `demo/replica/**` y `engine/QA/evidence/`)
| Puerta | Estado | Lo medido |
|---|---|---|
| G0 base, G1 sin techos + «Investigar» | hechas | Godot por destino (Forward+ en PC, Mobile en celulares); «Investigar» en cada réplica |
| G2 réplica pixel (vaquera, soldado) | hecha | ΔE < 5 en 97,19 % / 97,65 %, silueta IoU 1,0; verificada «sin la imagen» (3 modos, misma firma) |
| G3 réplica pintada (realista) | hecha con observaciones | SSIM entero 0,9804, ≈ 199 mil pinceladas. **Mal:** silueta independiente pura IoU 0,925; el recorte automático tomó el lavabo por personaje |
| G4 Resultado 2 | hecha con observaciones | vaquera re-vestida IoU 0,808; explorador IoU 0,773 (0 de 1064 celdas con su color); caballera 8/8 compuertas, IoU 0,759; **realista con otra ropa** IoU 0,8385 (guarda ≤ 0,85; el 1.º intento dio 0,8707 y no cumplía), SSIM 0,9828. **Mal:** paleta 0,311 (puerta 0,35); el swap por trazos no iguala la coherencia de la realista (0,78): vaquera 0,64, soldado 0,57 |
| G5 poses y animación | hecha con observaciones | pose cero 0 px (también pintada). **Mal:** `pose_ok` false a ±18° (fantasmas 565 px, residuo 28 %) |
| G6 3D y 3D+2D | hecha con observaciones | cuerpo → ropa → pincel con colisiones y cobertura; GLB PBR con normales; prendas observadas (soldado IoU 0,912 / 1,0 / 0,941 / 1,0). **Mal:** costado del 3D ≈ 0,70 de IoU; 12 de 30 poses limpias con la ropa de la vaquera; el 3D de la caballera no está hecho |
| G7 app 0.4.0 | hecha | datos v3 con migración; CI del commit `7d01c67`: push 12/12 y PR 9 verdes + 2 omitidos por diseño; emulador Android 14: humo por API **49/49 en 229 s**, interfaz 17/17, instrumentadas 18/18; APK de 85,7 MiB entregado al usuario (los commits siguientes solo tocan documentos: su CI se mira con `bash kernel/tools/padre/ci.sh SHA`). **Falta** el informe final en `ESTADO_0.4.md` (sigue «parcial, ronda 1») |
Nunca se probó en un teléfono real ni en la PC de una persona. Todo render de Godot salió de lavapipe (sin GPU).

## Mapa del código (`kernel/kernel_ai/`)
- `character/replica/{seer,pose,extras,pintado,silueta,verify}.py`: ver al personaje, réplica pixel y pintada, poses, trabajos «extra» de la app, sello.
- `character/solid/{capas,observadas,pintadas,verdad}.py`: 3D cuerpo → ropa → pincel; `capas.construir(seen, perfil="inflado"|"antropometrico")`; `verdad.py` mide contra una malla humana CC0.
- `character/{mesh3d,gltf}.py`: malla, render y GLB. `aislado.py`: **sello «sin la imagen»** en otro proceso o, donde no se puede (Android, ejecutable congelado), en este proceso.
- `style/{descriptores,transferir,trazos}.py`: estilo medido y swap por trazos (comparar siempre a igual altura: `transferir.escala_para`); `style/{resultado2,vestir}.py` R2 «en su lugar»; `style/{cuerpo_filas,armario_filas,armario_armadura,resultado2_filas}.py` R2 «por filas» (el de la app); `style/ropa_pintada.py` R2 de la realista.
- `server/` (API REST, cola de trabajos, `ops.py`) y `ui/` (interfaz web): la app. Android: `kernel/android/` (Gradle + Chaquopy, Python 3.10). Datos del usuario en `~/.kernel/`: **no se rompen** (migraciones con copia previa: `kernel/CLAUDE_DEV.md` §1).

## Cómo se usa y se prueba
```bash
cd kernel   # siempre con el Python del motor (el del sistema no trae scipy)
/opt/kernel-engine/venv/bin/python -m kernel_ai.cli serve --port 8765      # app en http://127.0.0.1:8765 (probado: HTTP 200, «Kernel 0.4.0 listo»)
/opt/kernel-engine/venv/bin/python -m pytest -m "not slow" -n 3 -ra   # suite rápida ≈ 11–14 min: en segundo plano. Sin -q (pyproject ya lo trae; un segundo -q esconde la línea final). 1156 rápidas + 42 lentas: `pytest --collect-only -m "not slow"` y `-m slow`
/opt/kernel-engine/venv/bin/python -m pytest tests/test_smoke_api.py     # humo por API (el de Android corre 49 comprobaciones en el emulador)
```
Imágenes del usuario: `kernel/tests/fixtures/refs_usuario/` (vaquera, realista, soldado). Salidas de las demostraciones: `demo/replica/`. El APK **no está en git** (85,7 MiB): es el pre-release `kernel-latest`, que **renueva cada empuje que toca `kernel/**`** (`versionName 0.4.0+SHA`, otra huella en cada uno). El que se le entregó al usuario fue el de `7d01c67` (SHA-256 `e15e2fc103ffbd99e1093b9187291d21dc5ee6051aa9b96a1bad1d61003d86ea`, 89 821 285 B). Los commits de después solo cambian documentos: `git diff 7d01c67..HEAD -- kernel ':!kernel/docs' .github engine demo` sale vacío, así que el APK de `kernel-latest` es el mismo programa con otra huella. Se baja con `kernel/packaging/ship.py --sha SHA` y se verifica con `bash kernel/tools/padre/verify_apk.sh SHA`.

## Cómo se trabaja (detalle en `traspaso/PROCEDIMIENTOS.md`)
- **Un empuje por ventana de CI** (≈ 70 min; cada empuje cancela la corrida en curso y, si toca `kernel/**`, renueva `kernel-latest`). `git fetch` + merge antes; **nunca force-push**; no crear PR (el PR #5 lo decide el usuario). `bash kernel/tools/padre/ci.sh SHA` mira el CI.
- **APK solo una vez, al final del último mensaje**, tras CI verde y `verify_apk.sh`. Nada de IA generativa de imágenes. Claves solo con `request_credential`.
- Cada prueba nueva con **control negativo**; informar las métricas malas; nada «idéntico» sin cifra; comparar a igual escala. Nada largo en primer plano: `nohup setsid … &`. Pruebas locales **en serie**.

## Lo que sigue (para «darle muchas mejoras»), por prioridad
1. **Poses de la imagen pintada** (`character/replica/pose.py`): `pose_ok` verdadero a ±18° sin subir los planos; el control negativo del residuo no separa (rehacerlo primero). Siguiente paso: completar lo tapado con textura que continúe las pinceladas.
2. **3D de la caballera** (`armario_filas.para_3d` tiene su análogo por escribir; primero reetiquetar el brazo levantado de la vaquera: `seer` lo marca «cabeza»; hace falta una prenda «afuera» para el estandarte).
3. **Perfil 3D por defecto** (hoy «inflado»): decidir con `cd kernel && /opt/kernel-engine/venv/bin/python tools/perfiles_3d.py SALIDA`; no hay costado real de los dibujos del usuario (ver `DECISIONES.md` §6).
4. **Swap de estilo pintado:** faltan bordes duros (grad_p90 0,129 contra 0,200: hacen falta pinceladas con borde propio que se tapen entre sí) y el espectro (pendiente −3,0 contra −1,89).
5. **Informe final de G7** en `ESTADO_0.4.md` (sin repetir cifras viejas); probar en un **teléfono real**; el **ejecutable congelado** de punta a punta; «Mobile oscuro» en GPU real (sin confirmar).
6. Limpieza: borrar `kernel/tools/medicion_ronda2/capas_bak.py` y los scripts «descartables» (`traspaso/hijo/SCRIPTS_MEDICION.md`) en un empuje de código; `kernel/tools/medicion_ronda2/` tiene rutas absolutas de otra sesión.

## Dónde está cada cosa de `traspaso/`
`DECISIONES.md` (qué hizo distinto cada chat y con cuál nos quedamos, con cifras) · `PROCEDIMIENTOS.md` (CI, pruebas, auditar, Android, PR, trabajar de a dos) · `INDICE_DOCS.md` (rangos de línea de los diarios) · `hijo/CONOCIMIENTO_HIJO.md` y `hijo/SCRIPTS_MEDICION.md` (lo del ejecutor) · `herramientas/` (`verificar_rama.sh`, `higiene.sh`, `correr_locales.sh`, `pr_cuerpo.py`, `indice_docs.py`, `test_herramientas.py` (22 pruebas) y `mutantes.py` (31 mutantes, todos muertos), `auditorias/`) · `historial/PLAN_RONDA2_PADRE.md`.
