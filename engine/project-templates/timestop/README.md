# timestop — plantilla de cinemática estilizada («tiempo detenido»)

Prueba **T1** del motor (sin Kernel, sin IA de imágenes): una espadachina corta a un robot corpulento mientras otro salta desde atrás y un dron dispara,
en una calle mojada de noche; en el instante del contacto **el tiempo se detiene** (lluvia, chispas, esquirlas y estela quedan congeladas) y la cámara
orbita hasta la cara de la protagonista. Todo es código propio: personajes y escenario se modelan y animan en Blender (`engine/blender/`), se exportan a GLB
y Godot los carga **en tiempo de ejecución**, les pone sombreado de dibujo animado con contorno y arma luz, niebla, reflejos y posproceso.

## Flujo completo (reproducible, determinista)

```bash
E=engine/bin/engine ; P=engine/project-templates/timestop ; V=/opt/kernel-engine/venv/bin/python
# 1) Modelar y animar en Blender (cada script recibe la carpeta de salida y escribe .glb/.blend/.json ahí; `lab` añade vistas de inspección)
$E blender run engine/blender/scripts/t1_hero.py   /tmp/t1/hero      # héroe: figura modular + esqueleto + clip «act» (+ hero_keys.json)
$E blender run engine/blender/scripts/t1_robots.py /tmp/t1/robots    # bruto, veloz y dron
$E blender run engine/blender/scripts/t1_world.py  /tmp/t1/world     # calle, fachadas, tienda de ramen, FX, horizonte (+ world.json)
cp /tmp/t1/hero/{hero.glb,hero_keys.json} /tmp/t1/robots/*.glb /tmp/t1/world/*.glb /tmp/t1/world/world.json $P/assets/
# 2) Imagen fija (instante T_STILL = 3,55 s) — 1080p; --height controla el grosor del contorno
$V $P/render.py OUT/ --size 1920x1080 --driver vulkan --warm 4 --mode=scene --height=1080 --t=stop
# 3) Clip 1080p30 de 8,6 s (≈ 7 min por software) y pista sonora procedural (determinista), mezcla con ffmpeg
$V $P/make_soundtrack.py OUT/audio.wav
$V $P/record_clip.py OUT/clip.mp4 --size 1920x1080 --fps 30 --seconds 8.6 --warm 4 --audio OUT/audio.wav
# 4) Verificación (guion de línea de tiempo, imagen, desfase del clip, pista sonora, vídeo entregado)
$E verify --only timestop-cinematic
```

Vista de laboratorio (turnaround / revisión de un personaje): `render.py OUT/ --mode=lab --assets=hero --pose=final --views="frente=0,1.1,3.2>0,1.0,0@38;..."`.

## Qué hay aquí

| Archivo | Para qué |
|---|---|
| `timestop.gd` | Anfitrión: argumentos, carga de GLB, sombreado por **rol de material** (`Hero_skin` → rol `skin`), contorno por casco invertido, animación `act`, laboratorio |
| `t1_scene.gd` | La escena completa y su línea de tiempo: `build()` arma, `update(estado, t)` pone todo en el instante *t* (lluvia, chispas, esquirlas, anillos, cámara, luces, fundido) |
| `shaders/toon*.gdshader(inc)` | Sombreado de dibujo animado (rampa, brillo, luz de contorno, *wrap*, levantamiento de sombra); `toon_cloth` para telas finas |
| `shaders/outline`, `post`, `trail`, `ring`, `tower` | Contorno, posproceso (aberración, viñeta, grano, destello, desaturación, fundido), estela del tajo, onda de choque, rascacielos del fondo |
| `render.py`, `record_clip.py`, `make_soundtrack.py` | Imagen fija / varias tomas · clip por Movie Maker + ffmpeg · banda sonora procedural |
| `check_timeline.gd` | Comprobación sin pantalla de la línea de tiempo (la usa `engine verify`) |
| `assets/` | GLB y JSON generados por Blender (2,8 MB); se regeneran con los scripts `t1_*.py` |

## Línea de tiempo

`0 → 3,2 s` el tajo avanza y la cámara se acerca · **`3,2 s` contacto: fogonazo, desaturación y tiempo detenido** · `3,2 → 7,8 s` órbita de «bullet time»
hacia el rostro de la protagonista (la luz de relleno viaja con la cámara) · `7,8 → 8,6 s` fundido a negro. La imagen fija se toma en 3,55 s.
Detalle de Movie Maker que importa: el PNG *k* corresponde a la llamada `_process` *k+1*; `record_clip.py` graba `--warm` fotogramas extra a *t* = 0 (SSAO,
niebla volumétrica y sombras se asientan) y descarta los primeros, así el vídeo arranca asentado.

## Decisiones de arte y límites (honestos)

- **Render por software** (lavapipe, Forward+ con SSAO/SSIL/niebla volumétrica/reflejos): ≈ 1,4 s por fotograma a 1080p en esta VM. Es una línea base, no un requisito.
- **Activos procedurales de pocos polígonos** (figura modular propia, no escultura a mano) con estética de dibujo animado: es una estilización deliberada, no fotorrealismo.
- **Contorno por casco invertido**: en cintas finas y planas (bufanda, faldón del abrigo) generaba bloques oscuros enormes; esos roles (`scarf`, `scarf2`, `cloth`) usan `toon_cloth` sin contorno.
- **Chispas, esquirlas, lluvia y anillos** son geometría/sombreadores propios (no hay sistema de partículas de GPU), pensados para verse bien en imagen fija y en la órbita.
- **No se grabó con GPU ni se midió en hardware real**; el sonido es procedural y se comprobó numéricamente (AUDIO_QA), **no se escuchó**.
- Lo estético se juzga mirando la evidencia (`engine/QA/evidence/engine-t1/`); `engine verify` solo prueba estructura, tiempo y determinismo.
