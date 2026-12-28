# Plan: Kernel 0.5 (mejora completa a partir de 0.4.0)

## Contexto
Pediste mejorar toda la app (búsqueda, creación, modelos y su entrenamiento) según tus dos especificaciones, partiendo de `claude/sweet-knuth-32qz5u` (`1744d3c`). No se crea una app paralela: se amplía Kernel (`kernel/`) y el motor (`engine/`).

Decisiones tuyas:
- Rama nueva: `claude/exciting-hamilton-ib6z2g`. La tuya no se toca.
- Imágenes de prueba: vaquera, realista y soldado (`kernel/tests/fixtures/refs_usuario/`).
- APK solo al final, completo, y solo con coincidencia del 100 %.
- Método: aprender mirando mucho la referencia, después cada vez menos, hasta no necesitarla.

## Lo que significa el 100 %, antes de aprobar
- **Vaquera y soldado (pixel art):** 0 píxeles de diferencia en la grilla nativa, rehechos sin abrir la imagen. Alcanzable.
- **Realista:** tenés razón en que el enfoque 3D actual está mal (infla la silueta; de costado da ≈ 0,70). Con un cuerpo anatómico, texturas y luz en Godot tiene que mejorar mucho. Pero **no te puedo prometer 0 píxeles de diferencia** contra un JPEG hecho con otro renderizador.
- Si la curva de la realista se frena antes del 100 %, por tu regla **no te mando el APK**: pusheo la rama, te muestro la curva y las comparaciones, y decidís vos.
- Lo que la imagen no muestra (espalda, costado) no tiene con qué compararse: queda marcado «inferido».

## Lo que ya existe y se reutiliza
- Réplica y sello «sin la imagen»: `character/replica/{seer,verify,pintado,silueta,pose}.py`, `aislado.py`.
- 3D: `character/solid/{capas,observadas,pintadas,verdad}.py` (ya usa una malla humana CC0 para medir), `character/{gltf,mesh3d,environment,animate}.py`, `pro3d/blender.py`.
- Estilo: `artistic/{capsule,painter,brush}.py`, `style/transferir.py`, `learning/{stylenet,synth,tracker}.py`, `evaluation/metrics.py`.
- Búsqueda: `research/{investigate,sources,http,health}.py`. App: `server/{ops,app,jobs}.py`, `ui/`.

## Etapas (cada una cierra con pruebas, control negativo y evidencia en `demo/`)
0. **Base:** traer `1744d3c` a la rama nueva, `engine ensure`, correr la suite y `engine verify`, y escribir el informe de brechas contra las dos especificaciones en `kernel/docs/PLAN_0.5.md`.
1. **Entrenamiento con referencia decreciente** (`learning/desvanecido.py`, nuevo): consulta la referencia en cada paso, después cada N, después nunca. Guarda capas editables, puntos de control y la curva error/consultas. El resultado final pasa por `aislado.py`.
2. **Realista en 3D de nuevo:** cuerpo anatómico CC0 ajustado a cámara, pose y silueta; vestido, cara, pelo y revólver como piezas separadas; UV, texturas PBR y luz; escenario (pared, azulejos, espejo, lavabo) en Godot Forward+ y Mobile. Los parámetros de textura y luz se entrenan con la etapa 1.
3. **Perfiles** `STYLE`, `CHARACTER` y `GARMENT`: esquemas validados, huellas de las referencias, observado/inferido y versiones. Migración sin perder datos (`kernel/CLAUDE_DEV.md`).
4. **Buscador:** primero en el idioma del pedido, otros idiomas como pasadas aparte, registro de cada consulta, orden por parecido visual, rechazo de resultados, licencia y procedencia. Prueba de que ninguna imagen web entra al entrenamiento. Hoy las consultas salen fijas en inglés.
5. **Generalización y animación:** mismo estilo con otro personaje; video con movimientos, cámara en órbita, otra luz y escenario; revisión cuadro por cuadro (pies, intersecciones, identidad). Para 2D: hojas de cuadros editables con capas y piel de cebolla.
6. **Deudas medidas de 0.4:** `pose_ok` a ±18°, 3D de la caballera, bordes y espectro del estilo pintado, perfil 3D por defecto.
7. **Godot:** perfiles de calidad por destino, con medición de tiempo de cuadro y memoria, sin topes artísticos.
8. **App y entrega:** todo disponible en la interfaz, versión 0.5.0, CI en la rama nueva, emulador Android.

## CI y publicación (se aprueba con este plan)
`.github/workflows/kernel.yml` solo publica desde `sweet-knuth` y `main`. Agrego la rama nueva y publico el APK en un **pre-release aparte** de tu repo (`kernel-0.5`), visible para quien pueda ver el repo. `kernel-latest` queda como está. Sin PR.

## Límites que no se resuelven acá
- Sin GPU: entrenamiento y render por CPU (4 núcleos, 15 GB). Los modelos grandes (SAM 2, DINOv2, etc.) solo se suman si una prueba muestra que hacen falta, y no van dentro del APK.
- El APK no trae Godot, Blender ni PyTorch: lo que dependa de ellos corre en PC y la app lo dice.
- No hay teléfono real: Android se prueba en emulador.
- En esta nube las fuentes de búsqueda están bloqueadas por red: se prueban con red simulada acá y con red real en el CI.

## Verificación
- `cd kernel && /opt/kernel-engine/venv/bin/python -m pytest -m "not slow" -n 3 -ra` y `-m slow`; `engine/bin/engine verify`.
- Sello en tres modos (imagen presente, borrada, basura) con la misma firma; tramposos que leen el archivo tienen que fallar.
- Comparaciones lado a lado y de diferencia de las tres imágenes; video revisado cuadro por cuadro.
- CI en verde, `kernel/tools/padre/verify_apk.sh SHA`, y recién ahí el APK con `SendUserFile`.
