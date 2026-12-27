# T1 — «Tiempo detenido» (prueba del motor, sin Kernel)

**Pedido:** una imagen detenida en el tiempo con personaje principal, algunos secundarios y un entorno chico, modelados, animados y grabados **solo con el motor** (Blender headless → GLB → Godot → Movie Maker → ffmpeg), sin IA generativa de imágenes.
**Resultado:** una espadachina corta a un robot corpulento mientras otro salta desde atrás y un dron dispara, en una calle mojada de noche; en el contacto el tiempo se detiene (lluvia, chispas, esquirlas y estela quedan congeladas) y la cámara orbita hasta el rostro de la protagonista.

| Entregable | Archivo | Detalle |
|---|---|---|
| Imagen detenida | `demo/timestop/timestop_still_1080p.png` | render 3840×2160 reducido a 1920×1080 con Lanczos (supermuestreo), instante 3,55 s |
| Clip con sonido | `demo/timestop/timestop_clip.mp4` | 1920×1080, 30 fps, 259 cuadros (8,63 s), H.264 High@4.1, CRF 18, BT.709, AAC 192 kb/s, 11,2 MB |
| Línea de tiempo del clip | `timeline_contact_sheet.jpg` | 12 cuadros **decodificados del MP4 entregado** (t = 0 … 8,6 s) |
| Reparto (4 vistas × 4 personajes) | `cast_turnaround.jpg` | frente / ¾ / lado / espalda en la pose congelada (laboratorio del motor) |
| Historia de iteraciones | `iteration_history.jpg` | de la primera escena completa (v1) a la final: qué estaba mal y qué cambió |
| Metadatos del clip y fidelidad | `clip_capture.json`, `encode_fidelity.json`, `still_report.json` | parámetros reales de captura/codificación, PSNR/SSIM contra los cuadros sin pérdida, posición en pantalla de cada personaje |
| Pruebas automáticas | `../timestop-cinematic/` | evidencia de `engine verify --only timestop-cinematic` (7 comprobaciones, todas OK: estado `verified`) |

## Cómo se hizo (reproducible)
`engine/project-templates/timestop/README.md` explica el flujo: `t1_hero.py`, `t1_robots.py`, `t1_world.py` (Blender) → `assets/*.glb` → `render.py` (imagen), `record_clip.py` (clip), `make_soundtrack.py` (sonido). Todo es determinista (misma entrada = mismos cuadros y mismos bytes de audio).

## Qué se midió (y qué no)
- **Línea de tiempo** (sin pantalla): las raíces de los cuatro personajes se mueven entre 1 y 2 s (0,17–0,69 m) y la mano de la heroína 1,07 m; tras T_STOP = 3,2 s la desviación máxima de todos es **exactamente 0** hasta el final; la cámara se mueve 1,76 m antes del golpe y 3,03 m en la órbita; el reloj de la lluvia se congela en 3,2 s; chispas y esquirlas están ocultas a 2,6 s y visibles a 3,0 s; fundido 0 a 7,5 s → 1 a 8,6 s. Controles negativos: el mismo instante dos veces da diferencia 0; un script roto de GDScript se detecta.
- **Imagen**: no está en blanco, es determinista (dos renders idénticos) y **depende de los personajes** (ocultarlos cambia 18,8 % de los píxeles).
- **Desfase de Movie Maker**: el cuadro *k* del clip equivale a la toma fija en *t* = *k*/30 (diferencias 0,0 / 0,5 / 0,66 sobre 255; el control —cuadro 6 contra t = 0— da 9,2).
- **Defecto encontrado y corregido en el camino (tirones):** la primera codificación usaba el demuxer `concat` de ffmpeg; la base de tiempo de las imágenes (1/25) redondeaba las duraciones y **cada 6 cuadros uno se perdía y el siguiente se duplicaba** (43 cuadros repetidos en 259). Lo detectó una comparación cuadro a cuadro contra los PNG; se cambió a entrada `image2` con `-framerate 30` (0 repetidos, alineación 259/259) y se dejó una comprobación permanente (con control: el método viejo SÍ falla).
- **Color**: la primera codificación quedó sin matriz de color etiquetada (BT.601 implícita); ahora la conversión y las etiquetas son BT.709. Desplazamiento medio de color contra los PNG ≤ 1,5/255.
- **Fidelidad de la compresión** (CRF 18 contra los PNG sin pérdida, 7 cuadros con imagen): PSNR 35–43 dB, SSIM de luma 0,95–0,99 (el grano de película se pierde en parte: es ruido nuevo en cada cuadro).
- **Sonido** (análisis numérico, **nadie lo escuchó**): 8,6 s estéreo 44,1 kHz, −17,6 LUFS, pico real −1,47 dBTP, 0 muestras recortadas, correlación de fase 0,87; la mayor subida de energía (+12,9 dB en 20 ms) cae en 3,21 s (impacto = 3,20 s) y la siguiente es +8,0 dB; la misma pista desplazada 0,5 s incumple la comprobación. El audio incrustado en el MP4 está alineado con la pista (desfase 0 muestras).
  Hallazgos de diseño sonoro corregidos: el limitador aplastaba el golpe (el pico previo superaba el techo en 8,4 dB por ráfagas de ruido demasiado fuertes), el latido «de respuesta» sonaba después de detenerse el tiempo y el pico real superaba −1 dBTP.

## Límites (honestos)
- **Render por software** (lavapipe, Forward+): 1,4 s por cuadro; el clip tardó 362 s. Es una línea base de esta VM; no se midió en GPU ni en hardware de usuario.
- **Arte procedural de pocos polígonos**, estilizado (dibujo animado con contorno): no es modelado ni escultura a mano, y las caras/manos son simples. Es una prueba del motor, no un personaje de producción.
- **Contorno** por casco invertido: en telas finas generaba bloques oscuros; esos materiales van sin contorno (bufanda, faldón). Con `--height` el argumento `--outline` se ignora.
- **Chispas, lluvia y anillos** son geometría y sombreadores propios (no hay partículas de GPU); la órbita pasa cerca de algunas chispas del primer plano.
- **Banda sonora procedural**: espectro cargado hacia graves (sub −4,1 dB, bajo −5,6 dB, agudos −14,6 dB relativos) por diseño del golpe; sin muestras ni voces. La calidad perceptiva (equilibrio, gusto) está sin evaluar.
- El maestro sin pérdida (262 PNG, ≈ 1 GB) y el render 4K (15 MB) no se versionan: viven solo en el espacio temporal de la sesión; para regenerarlos hay que volver a correr los scripts (clip ≈ 7 min, imagen 4K ≈ 30 s).
- `engine verify` prueba estructura, tiempo, determinismo y formato; **lo estético se juzga mirando estas imágenes**, no con una métrica.
