# Traspaso del trabajo de Kernel 0.4 (rama `claude/sweet-knuth-32qz5u`)

Escrito al cerrar el chat ejecutor (el contexto se llenó). Todo lo hecho está en esta rama; este archivo es solo el mapa. **Leer primero:** `CLAUDE.md` (reglas), `kernel/docs/PLAN_0.4_REPLICA.md` (plan aprobado), `kernel/docs/ESTADO_0.4.md` (estado por puerta, con las cifras malas), `kernel/docs/RONDA2_PADRE.md` (lo que escribió el chat padre).

## Qué hay (módulos principales, todo bajo `kernel/kernel_ai/`)
- `character/replica/{seer,pose,extras,pintado,silueta}.py`: ver al personaje, réplica (pixel y pintada), poses, trabajos «extra» de la app.
- `character/solid/{capas,observadas,pintadas,verdad}.py`: 3D cuerpo → ropa → pincel; `capas.construir(seen, perfil="inflado"|"antropometrico")` (el antropométrico se midió contra la malla humana CC0 de `tests/fixtures/cuerpo_cc0/`; el predeterminado sigue «inflado»: decide el padre con `tools/perfiles_3d.py`).
- `character/{mesh3d,gltf}.py`: malla, render y GLB (`solido_pbr.glb` con mapa de normales).
- `style/{descriptores,transferir,trazos,resultado2,vestir,armario_filas,armario_armadura,resultado2_filas,ropa_pintada}.py`: estilo, Resultado 2 (vaquera, soldado, realista), swap por trazos (`trazos.pintar_por_trazos`, `transferir.escala_para`: comparar SIEMPRE a igual altura de personaje).
- Evidencia en `demo/replica/**` (imágenes y JSON), mediciones sueltas en `kernel/tools/medicion_ronda2/`.

## Estado (resumen honesto; el detalle en ESTADO_0.4.md)
Hecho y medido: G1–G3 réplicas, R2 de vaquera/soldado/realista (con límites), swap pintado por trazos (vaquera mejora; soldado no sube la coherencia; ninguno llega a la realista en coherencia 0,78 ni espectro), poses pintadas (`pose_ok` false a ±18°/25°: fantasmas y residuo sobre la puerta), 3D por capas con prendas observadas, perfil 3D antropométrico (IoU de vista no usada a 90°/60°/45°/30°: 0,746/0,775/0,779/0,822 contra inflado 0,697/0,690/0,716/0,792).
Abierto: bordes duros del swap (pinceladas con oclusión), pose pintada real, Mobile oscuro (NO reproducido por el padre; arnés en `demo/replica/godot/repro_mobile/`), 3D de dibujos chibi sin verdad de referencia, G7 (cierre) sin escribir: el informe de ESTADO es «parcial, ronda 1».

## Reglas de trabajo que NO están en CLAUDE.md
- Un empuje por ventana de CI (cada empuje cancela el CI en curso y republica `kernel-latest`); antes de empujar: `git fetch origin claude/sweet-knuth-32qz5u && git merge --no-edit FETCH_HEAD`; nunca force-push; no crear PR (el PR #5 lo mergea el usuario).
- El APK lo manda el chat padre tras `verify_apk.sh` sobre el commit final (huella de la llave de depuración `d37036aed9af612ed59db75c1358e1049a8d80371f0314429d172fba545bfa70`, `versionName` 0.4.0); el chat ejecutor no lo manda.
- Informar siempre las métricas malas; nada «idéntico» sin medir; controles negativos en cada prueba nueva.
- Pruebas: `cd kernel && /opt/kernel-engine/venv/bin/python -m pytest -q -m "not slow" -n 4`; código compatible con Python 3.10 / NumPy 1.23 / SciPy 1.8.
- Referencias del usuario: `kernel/tests/fixtures/refs_usuario/` (`img1_pixel_vaquera.jpg`, `img2_realista_revolver.jpg`, `img3_pixel_soldado_logo.jpg`).
