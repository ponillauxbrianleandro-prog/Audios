# GUÍA COMPLETA PARA UN CHAT NUEVO
## Cómo se hizo la animación de la zarigüeya dibujada 100 % por código (y cómo hacerla mejor)

> **Para quién es este documento:** para un asistente/chat NUEVO que no sabe nada de la conversación anterior, no tiene
> el código ni las herramientas instaladas, y tiene que rehacer (y mejorar) el trabajo solo.
> Todo lo necesario está acá: instalación, arquitectura, cada diseño y fórmula, el **código fuente completo** al final
> y la lista de errores reales que ya se resolvieron. El usuario va a copiar y pegar este documento en el chat nuevo.

---

## 0. LO QUE EL USUARIO QUIERE (en sus palabras, ordenado)

1. Una **animación corta de demostración (~10 s)** de un animal (el ejemplo fue una **zarigüeya**) caminando, comiendo y haciendo cosas,
   mientras a su alrededor pasan muchas cosas: el viento mueve tierra, caen hojas, a veces cae una **piedrita** de una parte alta,
   corren otros animales al fondo, salen **insectos y lombrices del suelo** — todo coherente con el **hábitat real** del animal.
   Siempre hay que **investigar no solo al animal protagonista sino también a los animales y plantas que lo rodean**.
2. El estilo: **dibujo artístico, NO plano, que parezca 3D** (volumen, profundidad, dinamismo, sombras) tanto en animales como en objetos,
   estructuras, plantas y paisaje — **pero no un modelo 3D**. Se quiere ver bien la **pelusa/pelaje**, los **colores**, los
   **ojitos chicos pero bien lindos** y las **siluetas características** de cada cuerpo (ver sección 9, referencias).
3. El pelaje debe **reaccionar al viento, al movimiento y a todo**, con **físicas y dibujo realistas**.
4. **PROHIBIDO usar modelos de generación de imágenes** (Stable Diffusion, Local Dream, etc.): se ven demasiado "IA clásica" y feos.
   **Tampoco herramientas de generación 3D** (aunque sean de GitHub y confiables): tardan demasiado y los modelos son genéricos.
   Se trabaja con **diseño 2D hecho por código, con muchísima profundidad, muy buen diseño y apariencia 3D**.
5. **Se dibuja frame por frame por código.** La calidad tiene que estar **desde el dibujado inicial** (formas reconocibles, nada de óvalos
   genéricos pintados "así nomás"). Blender/render pesado son un **extra opcional** posterior que solo suma realismo. No pasarse horas
   renderizando: el boceto por código ya tiene que parecer un producto final.
6. Se puede (y se debe) **descargar herramientas de GitHub/PyPI** para dibujar mejor. Siempre buscar versiones actuales.
7. **Siempre hay que agregar algo que haga el diseño mejor**: más profundidad, más detalle, más vida.
8. **Evitar superposiciones no intencionales**: ningún objeto debe tapar al animal por accidente. Si un árbol o una rama pasa por delante,
   tiene que ser **a propósito** (p. ej. un tronco muy desenfocado en el borde del cuadro que "enmarca" sin tapar). Para eso conviene un mundo
   **más grande y profundo** (muchas capas).
9. **ENTREGA (muy importante): no se entrega "la animación" (frames/proyecto, que puede pesar 1 GB) sino el VIDEO GRABADO.**
   Codificar un **MP4** (H.264). Un video de 10 s pesa ~10–25 MB; incluso 30 minutos pesarían como mucho ~200 MB.
   Si el chat no deja enviar el archivo por tamaño, **dividirlo en partes** (sección 3.6). Los frames PNG se dejan en una carpeta temporal y se borran.

---

## 1. RESULTADO DE REFERENCIA (qué se logró)

Video de 10 s, 1920×1080, 30 fps (300 frames), 2D por código con aspecto 3D:

- **Zarigüeya** de perfil, ~20.000 hebras de pelaje por frame, que reaccionan al viento y a la inercia; ojito negro con brillo, hocico largo rosado
  con bigotes, orejas oscuras, cola prensil rosada con anillos, patas con dedos. Camina (ciclo de marcha con IK), olfatea, se sienta y come
  una manzana (se va mordiendo) y levanta la cabeza ante la ráfaga más fuerte.
- **Entorno de ~8 capas con parallax:** colinas brumosas → troncos lejanos → troncos delgados medios → bosque principal con búho, roca y rama →
  bandas de niebla → suelo con hojarasca, hongos, guijarros, ramitas, tronco caído → pasto y helechos animados por el viento →
  **primer plano muy desenfocado** (troncos de borde, follaje colgante, enredaderas) que enmarca la escena.
- **Fauna del hábitat:** búho barrado con pico y ojos (parpadea y mira), mapache que entra, olfatea y se va (nunca se superpone con la zarigüeya).
- **Eventos físicos:** polvo y tierra empujados por el viento (nubes bajas en cada ráfaga), hojas que caen girando, **piedrita que cae de la roca
  con 2 rebotes y levanta polvo**, escarabajo y lombriz que salen del suelo, luciérnagas.
- **Cámara:** seguimiento con parallax + empuje suave (dolly). **Post:** bloom, viñeta, gradación cálida, grano.

---

## 2. HERRAMIENTAS (lo que se usó y lo que se puede probar)

### 2.1 Usadas (todas gratuitas)
| Herramienta | Versión probada | Para qué |
|---|---|---|
| Python | 3.13 | todo el código |
| `skia-python` (github.com/kyamagu/skia-python) | 144.1 | motor 2D: paths, gradientes, blur (MaskFilter/ImageFilter), operaciones booleanas de paths, antialiasing |
| `numpy` | cualquiera reciente | vectorizar miles de hebras por frame, viento, partículas |
| `Pillow` | cualquiera reciente | guardar PNG, blur/resize para bloom |
| `ffmpeg` | cualquiera reciente | PNGs → MP4 H.264; dividir el video en partes |
| `multiprocessing` (stdlib) | — | render de frames en paralelo (4 procesos) |
| `opensimplex` | 0.4.5 | se instaló pero al final se usó ruido de valor propio vectorizado (`vnoise`) |

### 2.2 Herramientas nuevas que valdría la pena probar (todas 2D / de render; NINGUNA de generación 3D ni IA)
> Estas NO se probaron en este proyecto; hay que verificar versión y que funcionen antes de comprometerse.
- **Skia RuntimeEffect (SkSL)** dentro de `skia-python`: shaders por píxel para pelaje "de relleno", ruido, bruma y bloom sin pasar por numpy.
- **`moderngl` / `pyglet` (OpenGL)** o **`taichi`** para pelo por "shells" (capas translúcidas apiladas) o miles de hebras en GPU/CPU rápida.
  Solo sirve si hay GPU/EGL; en contenedores sin GPU, quedarse con skia en CPU.
- **`opencv-python`** (blur gaussiano/bilateral rápido, flujo óptico) para profundidad de campo falsa por capas y motion blur.
- **Motion blur por submuestreo:** renderizar 3–4 sub-frames por frame y promediarlos con numpy (o `ffmpeg -vf tmix`).
- **`ffmpeg` filtros:** `gblur`, `vignette`, `unsharp`, `tmix`, `curves`/`colorbalance` (gradación de color final sin tocar el código).
- **`pycairo`** como alternativa a skia (sin shaders, pero estable).
- **Blender (`bpy`) SOLO como postproceso opcional** (luz volumétrica, DoF real) sobre las capas 2D ya dibujadas; no para generar modelos 3D.
- **Pintura procedural de texturas:** `noise`/`opensimplex`/`scipy.ndimage` para texturas de corteza, tierra y musgo más ricas.
- **`numba`** para acelerar bucles Python (el bucle que construye los paths de las hebras es el cuello de botella: ~17k–25k paths por frame).

---

## 3. INSTALACIÓN PASO A PASO (entorno Linux, contenedor, sin GPU)

### 3.1 Python y paquetes
```bash
python3 --version                       # 3.10+ recomendado
pip install skia-python numpy pillow opensimplex
```
### 3.2 La trampa de `libEGL`
Al hacer `import skia` puede salir: `ImportError: libEGL.so.1: cannot open shared object file`.
Solución (Debian/Ubuntu):
```bash
apt-get update && apt-get install -y libegl1 libgl1 libfontconfig1
python3 -c "import skia; print(skia.__version__)"   # debe imprimir 144.x o similar
```
**Advertencia real:** `apt-get update` puede tardar **más de 2 minutos** (proxy lento) y la herramienta de shell suele cortar a los 120 s.
Lanzarlo en **segundo plano** (`run_in_background`/`nohup`) y esperar a que `pgrep apt-get` ya no devuelva nada; después reintentar `apt-get install libegl1`.
Si dice `Unable to locate package libegl1`, es porque el `update` todavía no terminó.

### 3.3 ffmpeg
```bash
which ffmpeg || apt-get install -y ffmpeg
```
### 3.4 Prueba de humo de skia (exportar a numpy)
```python
import skia, numpy as np
s = skia.Surface(64, 64); c = s.getCanvas(); c.clear(skia.ColorSetARGB(255, 10, 20, 30))
a = s.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType)   # (64,64,4) RGBA uint8
```
### 3.5 Estructura de carpetas que hay que crear
```
proyecto/
  render/        common.py fur.py opossum.py scene.py fauna.py fx.py main.py check_overlap.py
  referencias/   (fotos de referencia)
  frames/        (PNGs temporales; FUERA del repo / se borran al final)
  animacion.mp4  (entrega)
```
Copiar cada archivo del **Apéndice A** (código completo) con su nombre exacto dentro de `render/`.

### 3.6 Comandos de uso
```bash
cd render
python3 main.py --out /ruta/frames --only 165        # un solo frame (para iterar mirando la imagen)
python3 main.py --out /ruta/frames --only 30 110 165 250 --procs 4   # frames clave
nohup python3 main.py --out /ruta/frames > render.log 2>&1 &         # los 300 frames en segundo plano (~9 min en 4 núcleos)
python3 main.py --encode /ruta/frames ../animacion.mp4               # ENCODE: solo cuando existan los 300 frames
python3 check_overlap.py 0.5                                         # auditoría de superposiciones
```
**Entrega del video (regla del usuario):**
```bash
ffprobe -v error -show_entries stream=width,height,r_frame_rate,duration,nb_frames -of default=nw=1 animacion.mp4
ls -la animacion.mp4         # objetivo: < 200 MB
# si hay que partirlo (p. ej. el envío rechaza el archivo por tamaño):
ffmpeg -i animacion.mp4 -c copy -f segment -segment_time 60 -reset_timestamps 1 parte_%03d.mp4
```
Enviar el **MP4** (o las partes) al usuario con la herramienta de envío de archivos del chat. **No** enviar los frames ni el proyecto.
Codificación usada: `libx264 -preset slow -crf 23 -pix_fmt yuv420p -movflags +faststart` (≈ 8–25 MB para 10 s en 1080p).

---

## 4. LECCIONES Y ERRORES REALES (para no repetirlos)

1. **`ImportError libEGL`** → instalar `libegl1` (sección 3.2).
2. **No codificar el MP4 antes de que el render termine.** Pasó: se codificó con 82 de 300 frames y salió un video de 2,7 s. Antes de codificar:
   `ls frames | wc -l` debe dar 300 **y** `pgrep -f "main.py --out"` no debe devolver nada.
3. **Procesos en segundo plano:** lanzar con `nohup ... &` o con el modo background de la herramienta, y **esperar con un monitor/until-loop**,
   no con `sleep` largo. El render completo tarda ~9 min.
4. **Función de tinte por hebra:** `tint(base)` debe devolver `(mascara (n,), color (n,3) o (3,))`. Un bug inicial devolvía formas incompatibles
   y rompía `pack()`. La versión final hace `np.broadcast_to(c, rgb.shape)`.
5. **El primer boceto era "rata blanca lisa".** Se arregló con: más hebras (15.000 en el torso), hebras guardianes largas (24–46 px), **clumps
   (mechones) por ruido de valor**, puntas más claras dibujadas como segundo trazo, paleta más gris y brillo reducido. Ver sección 6.
6. **Superposiciones accidentales detectadas visualmente:** un hongo rojo "asomaba" detrás del pecho de la zarigüeya; un helecho tapaba el hocico;
   los anillos del extremo del tronco caído parecían parte del animal; la cola del mapache aparecía junto al hocico porque el mapache cruzaba
   **detrás** de la zarigüeya. Se resolvió reubicando props fuera del carril del animal y cambiando la ruta del mapache (entra, olfatea lejos y se va).
   Y se creó `check_overlap.py` (máscaras por actor) para auditar.
7. **Ojos del búho "raros" y sin pico:** los ojos eran grandes, sin disco facial definido y el pico era un triángulo de 4 px tapado por el pelaje.
   Arreglo: ojos chicos con aro oscuro dentro de un **disco facial de dos lóbulos** con borde (sin cejas: con cejas en V el búho se veía enojado), e **pico ganchudo de ~14 px con degradé y brillo
   dibujado encima de todo** (ver `fauna.owl`). Regla: **los rasgos faciales se dibujan DESPUÉS del pelaje, y el pico siempre visible**.
8. **Ojos de la zarigüeya:** pequeños (radio ~5 px de diseño), con halo oscuro (tinte de las hebras cercanas), iris con gradiente radial casi negro,
   **un brillo blanco grande arriba-izquierda y uno azulado pequeño abajo-derecha** → ojo "húmedo".
9. **Alinear coordenadas de capas:** todas las capas parallax usan `dx = -factor * cam` (sin offset base); los actores anclados a capas usan la misma fórmula
   (`x_pantalla = x_capa - factor*cam`). Si se añade un offset a unas y no a otras, la piedrita/búho se desalinean.
10. **Dibujo de la fruta mordida:** usar `skia.Op(path1, path2, skia.PathOp.kDifference_PathOp)` para restar círculos (mordiscos) y dibujar la carne
    crema debajo de la cáscara roja.
11. Los PNG de 1920×1080 pesan ~2,5 MB cada uno (300 → ~700 MB+). Dejarlos fuera del repo y **no enviarlos**.

---

## 5. ARQUITECTURA (cómo está pensado todo)

### 5.1 Coordenadas y escala
Se dibuja en un **lienzo de diseño de 1280×720** y se escala ×1.5 (`SC`) a 1920×1080. Todo número (tamaños, velocidades, posiciones) está en coordenadas de diseño.
El suelo donde pisa la zarigüeya está en `GROUND_Y = 585`; el horizonte del suelo en `HORIZON = 430`.

### 5.2 Todo es una función pura del tiempo `t`
No hay estado entre frames. Cualquier frame se puede renderizar solo y en paralelo. Cómo se logra:
- **Viento:** `gust(t)` = base + suma de gaussianas (ráfagas en t = 1.3, 3.1, 5.6, 8.3 s; la última es la más fuerte). `wind_x(x, t) = -gust(t + x/900)`:
  las ráfagas **viajan** de derecha a izquierda. Su integral acumulada `wint(t)` se precalcula en una tabla y permite posiciones **en forma cerrada**
  de partículas arrastradas: `x = x0 - k * wint(t)`.
- **Cinemática de la zarigüeya:** `speed(t)` suave → se integra una tabla (`_XW`, `_PH`) para distancia y fase de marcha; `travelled(t)`, `gait_phase(t)`.
- **Inercia del pelaje sin estado:** el "lag" es `pos(t) - pos(t - 0.07)` (se evalúa la posición del animal en dos instantes); las puntas de las hebras se retrasan con eso.
- **Piedrita:** balística analítica por tramos (caída libre, rebote 1 con 38 % de velocidad, rebote 2 con 45 % de ese, rodado).

### 5.3 Capas y orden de dibujado (de atrás hacia adelante)
1. `far` (parallax 0.15): cielo cálido + resplandor + **3 cordilleras brumosas** (`ridge` con ruido) + troncos lejanos + copas; blur σ=3.2.
2. `mid2` (0.30): troncos delgados medios + arbustos + bruma; blur σ=2.2.
3. `mid` (0.45): 4 troncos con sombreado cilíndrico, corteza, musgo, **rama del búho, roca con saliente**, matorral; blur σ=1.3.
4. **Búho** (dinámico, anclado a la capa `mid`).
5. **Bandas de niebla** animadas (óvalos grandes muy desenfocados que derivan).
6. `gnd` (1.0): suelo con degradé que **se desvanece hacia el horizonte** (alfa 0 → 235), manchas de luz/sombra, granulado, tronco caído, hojarasca (1100 hojas, más grandes al frente), guijarros, ramitas, hongos, arbustos bajos en el horizonte.
7. **Helechos** y **pasto trasero** animados por viento.
8. **Mapache** (dinámico).
9. **Piedrita** + polvareda; **polvo de suelo**.
10. **Zarigüeya** (la estrella).
11. **Insectos** (escarabajo, lombriz, montículos) — por delante porque están en el suelo cercano.
12. **Pasto delantero** muy desenfocado (borde inferior).
13. Hojas que caen (medio y primer plano).
14. `fg` (1.9): **primer plano** muy desenfocado (troncos de borde, follaje, enredaderas) — enmarca, no tapa a nadie.
15. Rayos de luz (`kScreen`), luciérnagas (`kPlus`), polvo en el aire.
16. **Dolly:** `scale(1→1.04)` alrededor de (W/2, 0.62H) durante los 10 s.
17. **Post:** bloom, viñeta, gradación, grano (`fx.post`).

### 5.4 Cámara
`cam(t) = 0.70 * distancia_recorrida(t)`. La zarigüeya se mueve en pantalla con el 30 % restante (`sx_at`). Las capas lejanas se desplazan menos que las cercanas
(factor de parallax) → sensación de profundidad.

---

## 6. EL MOTOR DE PELAJE (`fur.py`) — el corazón del estilo

### 6.1 Idea
Cada parte del cuerpo es una **FurRegion** = un **eje A→B** con un **perfil de ancho** `w(t)` (t ∈ [0,1] a lo largo del eje). Sobre ella se siembran N hebras fijas
(semilla `default_rng(seed)`), cada una con:
- `t` (posición a lo largo), `s ∈ [-1,1]` (posición a lo ancho; `s` cerca de ±1 son hebras de **contorno**: el 28–32 % se concentra en 0.80–1.10 → silueta difusa),
- `len` (largo), `wid` (grosor), `jit` (jitter de dirección), `curl` (curvatura), `val` (valor aleatorio de brillo), `guard` (¿hebra guardiana larga y fina o subpelo corto y grueso?).
- Se ordenan para dibujar primero el subpelo y después los guardianes.

### 6.2 Por frame (`FurRegion.render`)
1. Base: `A + t·(B−A) + s·w(t)·n` (n = normal con signo fijado en reposo para que apunte "hacia abajo").
2. Dirección: `u + n·(gk·(0.35+0.5·s) + jit·0.5)`: el pelo corre a lo largo del eje y se **inclina hacia abajo en el vientre** (gravedad) — `gk` controla cuánto.
3. **Mechones (clumps):** `vnoise(base/13)` y `vnoise(base/38)` desvían la dirección y modulan el brillo → hebras vecinas se agrupan. Sin esto el pelo parece alambre peinado.
4. **Contorno:** hebras con |s|>0.78 se empujan hacia afuera.
5. **Viento + inercia:** `tip += (viento·(1+flutter) − lag·1.4) · (largo/18) · flex · 9`. Las hebras largas se mueven más. `flutter = sin(7t + fase por hebra)`.
   La longitud se limita para que la hebra se **doble** y no se estire.
6. **Iluminación falsa:** normal ≈ `n·s` + componente z; luz clave arriba-izquierda `LIGHT=(-0.42,-0.91)` → `lam`; **rim light** hacia la derecha-arriba suma un tinte cálido `(+34,+20,+2)`.
   Valor `v = lam·0.74 + (val−0.5)·0.34 + clump·0.34 + clump2·0.2 + rim·0.22 + 0.02`; subpelo: `v·0.72 − 0.06`; guardianes: `+0.07`. Se mapea con `ramp(v, paleta)`.
7. **Dibujo de cada hebra:** path cónico (2 curvas cuadráticas, base `wid`, punta fina). Si es guardián, se dibuja **un segundo trazo más claro sobre la mitad externa**
   (punta clara tipo pelo guardián de zarigüeya/manul).
8. **Tinte por hebra:** `tint(base) → (máscara, color)`: se usa para el antifaz oscuro del ojo, el rosado de la nariz y los anillos de la cola del mapache.
9. Antes de las hebras se rellena la **silueta** (`fill`) con degradé vertical oscuro (subpelo visible entre mechones), con `inflate<1` para que las hebras la sobrepasen.

### 6.3 Parámetros que se usaron (zarigüeya)
| Parte | N hebras | largo | grosor | gk | paleta |
|---|---|---|---|---|---|
| Torso | 15000 | 24–46 | 1.2–2.3 | 0.9 | gris oscuro → gris → crema → blanco |
| Cabeza | 5200 | 8–17 | 0.9–1.7 | 0.5 | cara crema/blanca con sombras grises |
| Patas (2 huesos × 4) | 1100 y 800 | 12–26 / 8–16 | 1.0–1.9 | 0.2 | marrón-gris oscuro |
Paletas: `C_BODY = [[22,20,20],[58,55,53],[112,108,101],[186,180,166],[238,232,218]]`, `C_FACE = [[52,47,43],[118,110,100],[190,182,168],[232,226,212],[252,248,238]]`,
`C_LEG = [[20,18,18],[52,48,46],[96,90,84],[160,150,138],[210,200,186]]`. Brillo global del torso 0.84 (si no, queda "blanco plástico").

### 6.4 IK de 2 huesos (`two_bone`)
Dada la cadera H, el pie F y los largos l1,l2: codo/rodilla por ley de cosenos; `bend=±1` elige el sentido (patas delanteras: codo hacia atrás; traseras: rodilla hacia adelante).

---

## 7. LA ZARIGÜEYA (`opossum.py`): anatomía, rig y guion

### 7.1 Anatomía (en espacio local del torso, mirando a la derecha, escala `S=1.12`)
- **Torso:** eje de (92,−2) a (−106,4); perfil `64·sqrt(1−(2t−1)²)^0.5·(1.04−0.1t)+3` (semi-elipse robusta, cuerpo gordito).
- **Cabeza:** de hocico a nuca, 118 px, perfil `3.6 + 29·t^0.85 − 6·t^4` (hocico muy fino, nuca ancha). Cuello en (82,−12).
- **Ojo:** a 60 % del largo desde el hocico y 8 px sobre el eje; radio 5.4 px; antifaz oscuro por tinte; brillo doble; parpadeo en t=2.35, 6.9, 9.2.
- **Nariz:** óvalo rosado con degradé radial + brillo + fosa oscura. **Boca:** curva oscura fina. **Bigotes:** 8 curvas cuadráticas que se barren con el viento.
- **Orejas:** óvalos oscuros (sin pelo) con interior rosado y borde claro; la lejana más oscura; giran (twitch) y se levantan al final.
- **Patas:** hombro (62,34) y cadera (−72,36); 2 huesos de 54+56 px; pata lejana más oscura (brillo 0.62). **Pies:** óvalo rosado con 4 dedos.
- **Cola prensil:** 16 segmentos de 15.5 px; ángulo inicial 2.55 rad (hacia atrás-abajo) + curvatura que crece con `f^1.5` + onda de balanceo + empuje del viento;
  ancho 14.5→3.2; degradé rosado, anillos de escamas (líneas finas), brillo especular, base oscura que se funde con el cuerpo; no atraviesa el suelo.
- **Sombra:** elipse desenfocada bajo el animal.

### 7.2 Guion (segundos)
| t | Qué pasa |
|---|---|
| 0–2.6 | camina a 98 px/s (ciclo: 1.05 ciclos por 98 px) con rebote del cuerpo y cabeceo |
| 1.2–1.9 | empieza a olfatear (cabeza baja, vibración 6.2 Hz) |
| 2.6–3.45 | frena (la fase se congela; los pies se mezclan con pose de pie según `m=min(v/60,1)`) |
| 3.45–4.25 | **se sienta**: el torso rota −0.5 rad con **pivote en la cadera trasera** (la cadera queda fija; la raíz se recalcula) y los pies traseros se plantan |
| 3.7–4.3 | recoge la fruta (interpolación con arco) |
| 4.75, 5.55, 6.35, 7.15 | mordiscos (la fruta pierde círculos) ; masticado: cabeza oscila 3.6 Hz |
| 8.05–8.85 | suelta el corazón de la fruta; vuelve a cuatro patas |
| 8.2–8.9 | levanta la cabeza (ángulo −0.68) ante la ráfaga fuerte; orejas se levantan |

**Look-at de la cabeza al comer:** el ángulo de la cabeza apunta desde el cuello a un punto local (136,56) (la fruta, bajo el hocico); fruta sostenida = `nose + u·14s + (6,22)s`.
Patas delanteras: objetivo del pie = posición de la fruta (IK las lleva hasta ahí).

---

## 8. ENTORNO, FAUNA Y EFECTOS (`scene.py`, `fauna.py`, `fx.py`)

- **Capas estáticas** se pre-renderizan una sola vez por proceso a una `skia.Image` de 1700×720 (×1.5) y se blitean con `drawImageRect`. Las lejanas se desenfocan con
  `skia.ImageFilters.Blur`. El **degradé del suelo** parte con alfa 0 para fundirse con el bosque (sin línea de horizonte dura).
- **Troncos** (`build_mid`): degradé horizontal (luz cálida a la izquierda, sombra a la derecha) + ~55 trazos de corteza + manchas de musgo desenfocadas.
- **Roca:** polígono con degradé diagonal + grietas + musgo; la saliente superior es el punto de origen de la piedrita.
- **Hojarasca:** 1100 hojas almendradas (`leaf_path`) con degradé de 2 tonos, nervadura, sombra, rotación y aplastado aleatorio; el tamaño crece con la distancia a cámara.
- **Hongos:** pie con degradé + sombrero con degradé radial rojo + lunares; sombras de contacto.
- **Pasto/helechos animados:** hojas tipo "blade" (path cónico con degradé base oscuro→punta clara), inclinadas por `wind_x`; frondas de helecho = curva de 18 puntos + folíolos a ambos lados.
- **Búho (`fauna.owl`):** cuerpo y cabeza = FurRegion con paleta marrón; barras de pecho; mechones de oreja; **disco facial de 2 lóbulos**; ojos chicos con aro; **pico ganchudo**;
  mira (variable `look`) hacia la zarigüeya, luego hacia la roca cuando cae la piedrita, luego de vuelta; parpadea.
- **Mapache (`fauna.raccoon`):** torso, cabeza con antifaz (tinte), 4 patas de 2 huesos con ciclo de marcha ponderado por `m`, cola con anillos (tinte por distancia a lo largo del eje);
  se dibuja mirando a la derecha y se **espeja** con `canvas.scale(-1,1)` cuando va a la izquierda. Ruta: entra de la derecha, olfatea lejos de la zarigüeya y se va.
- **Piedrita (`fx.pebble`):** polvillo suelto en la saliente → caída → 2 rebotes → rodado; sombra en el suelo, polvareda expansiva (círculos desenfocados) y terroncitos balísticos.
- **Insectos (`fx.insects`):** montículo de tierra que crece, escarabajo (óvalo con degradé verdoso metálico, élitros, 6 patas con onda), lombriz (curva de 22 puntos con ondulación, 3 trazos: sombra/cuerpo/brillo + anillos).
- **Partículas deterministas:** `dust_air` (polvo en el aire), `ground_dust` (granos de tierra que saltan más cuando la ráfaga es fuerte + nubes bajas), `falling_leaves`
  (posición = deriva del viento integrado + vaivén + giro + volteo 3D con `scale(1, cos)`), `fireflies` (`kPlus`).
- **Post (`fx.post`):** bloom (reducir ×4, blur 5, umbral 0.55, sumar tinte cálido), viñeta elíptica, ligera curva + calor en luces / frío en sombras, grano gaussiano σ=0.012.

---

## 9. REFERENCIAS VISUALES (fotos del usuario) Y QUÉ COPIAR

Las 8 fotos están en `referencias/` del repositorio (y el usuario puede volver a adjuntarlas). Si no se pueden ver, usar esta descripción:

| Archivo | Descripción | Qué copiar |
|---|---|---|
| `01_gato_esponjoso_blanco.jpg` | gato blanco/crema muy peludo, de espaldas, patitas arriba, suelo gris | masa de pelo mucho más ancha que el cuerpo; mechones largos y ondulados por gravedad; puntas que se separan y muestran subpelo crema; ojos azules chicos en cara redonda |
| `02_leopardo_nieves_cachorro.jpg` | cachorro de leopardo de las nieves de frente, fondo de montaña borroso | pelo corto y denso con manchas que se funden, pelo radial desde la nariz; **ojos con aro oscuro y reflejo**; luz fría con bordes suaves |
| `03_manul_patitas.jpg` | manul con las patas hacia la cámara | almohadillas oscuras con borde de pelo claro; **bigotes largos y finos**; "patillas" de mejillas; cuerpo = bola de fibras; ojos pequeños y separados |
| `04_guepardo_cachorro.jpg` | cachorro de guepardo mirando de frente | pelusa de cría: pelo largo, ralo y desordenado en todas direcciones; **líneas de lágrima** negras; ojos marrones con brillo |
| `05_caracal_cachorro.jpg` | caracal cachorro rascándose, ojos entrecerrados | pose dinámica; orejas con mechón negro; pelaje liso y brillante con luz que lo recorre; follaje borroso detrás |
| `06_ornitorrinco_escultura.jpg` | ornitorrinco peludo (escultura de la artista "yuliyaleonovich 1990"; solo referencia de estilo, con crédito) | felpa corta y suave; ojitos negros brillantes; membranas de patas con venas; vista cenital con profundidad |
| `07_manul_nieve.jpg` | manul gordo en la nieve | **el mejor ejemplo de volumen**: cuerpo casi esférico, pelo larguísimo gris plata con puntas claras, copos sobre el pelo, cola con barras negras, mirada seria |
| `08_marta_nieve.jpg` | marta caminando en la nieve | pelo corto brillante con degradé marrón→dorado, pecho claro, **pata levantada con nieve que se desprende** (partículas), cola de mechones |

**Reglas comunes:** (1) el pelo es el protagonista (fibras en el borde, masa volumétrica en el centro); (2) ojos pequeños, oscuros y húmedos con un reflejo marcado y pelo oscuro alrededor;
(3) luz suave direccional + contraluz en las puntas; (4) fondo desenfocado; (5) siluetas muy características; (6) interacción con el entorno (nieve, polvo, follaje).

Fotogramas de la animación para comparar: `frames_animacion/` (`anim_t1.0s_camina`, `anim_t3.7s_piedrita`, `anim_t5.5s_comiendo`, `anim_t8.3s_rafaga`, `detalle_pelaje`, `detalle_buho`).

---

## 10. QUÉ MEJORAR (el chat nuevo debe intentar superar esto)

Comparado con las fotos 1, 3, 7 (volumen) y 2, 4 (caras), la versión actual todavía queda por debajo en:
1. **Volumen del pelaje:** cuerpo más "liso" que una bola de pelo → 3 capas de longitud, guardianes que caen por gravedad, oclusión (sombra) entre mechones, más hebras en el contorno.
2. **Cara:** pelo radial desde la nariz, aro del ojo más definido, párpados, líneas faciales, patillas.
3. **Vista:** solo de perfil → vista 3/4 y de frente (mirada a cámara en el final), con rig 2.5D por partes.
4. **Manos/pies:** dedos individuales, uñas, almohadillas, pelo en el dorso.
5. **Piel desnuda:** translucidez rosada en orejas a contraluz, relieve de escamas en la cola.
6. **Interacción pelo–entorno:** partículas pegadas al pelo, pelo aplastado al sentarse, sombra proyectada de cada mechón en el suelo.
7. **Entorno:** corteza con relieve falso (normal map procedural), ramas con sombra proyectada sobre el suelo, rayos volumétricos reales, más especies de plantas.
8. **Fauna:** mapache y búho más grandes y con mejor anatomía, conejo, aves, más insectos (hormigas en fila, mariposas).
9. **Movimiento:** motion blur por submuestreo, anticipación/follow-through (squash & stretch sutil), respiración visible.
10. **Siempre agregar algo más** que haga el diseño mejor (principio del usuario).

Proceso recomendado: **prototipar un solo frame del animal sobre fondo liso, mirarlo, compararlo con las fotos y corregir**, antes de construir el mundo.

---

## 11. CÓMO HACER OTRO ANIMAL (plantilla)

1. Investigar: anatomía, proporciones, colores, qué come, dónde vive, **qué animales y plantas lo rodean**, qué insectos/pequeños animales hay en su suelo.
2. En `opossum.py`: cambiar perfiles (`prof_torso`, `prof_head`), paletas (`C_*`), N de hebras y largos, rasgos propios (orejas, cola, nariz), IK y alturas de patas.
3. Guion de 10 s por segundos (tabla como la 7.2) con pose A → pose B mezcladas por `smooth(t, a, b)`.
4. Hábitat: reemplazar capas (`scene.py`), props y fauna (`fauna.py`), eventos (`fx.py`).
5. Auditar superposiciones (`check_overlap.py`) y mirar 4–5 frames clave.
6. Renderizar 300 frames, codificar, comprobar con `ffprobe`, **enviar el MP4** (no los frames).

---

## 12. CHECKLIST FINAL
- [ ] ¿Se reconoce la especie en silueta? ¿ojos chicos, húmedos y con brillo? ¿rasgos faciales (pico, nariz) **visibles**?
- [ ] ¿Pelaje esponjoso con mechones, borde difuso y reacción a viento/inercia?
- [ ] ¿Volumen: luz clave, rim light, oclusión, sombras de contacto? ¿Profundidad: ≥6 capas parallax, bruma, desenfoque de fondo y primer plano?
- [ ] ¿`check_overlap.py` sin solapamientos entre animales? ¿Las oclusiones restantes son intencionales?
- [ ] ¿Fauna y plantas del hábitat real? ¿Efectos físicamente creíbles?
- [ ] ¿Cero modelos de imágenes/IA y cero generación 3D?
- [ ] ¿300 frames (`ls | wc -l`) antes de codificar? ¿`ffprobe` 10,0 s, 30 fps, 1920×1080?
- [ ] ¿MP4 < 200 MB (o dividido en partes) y **enviado como video**, no como frames?

---

# APÉNDICE A — CÓDIGO FUENTE COMPLETO (copiar cada archivo con su nombre exacto dentro de `render/`)

### `render/common.py`

```python
"""Utilidades comunes: colores, viento determinista, ruido, helpers de skia."""
import math
import numpy as np
import skia

W, H = 1280, 720          # coordenadas de diseño
SC = 1.5                  # escala -> 1920x1080
FPS = 30
DUR = 10.0
GROUND_Y = 585            # y de los pies de la zarigüeya (coord. de diseño)


def col(r, g, b, a=255):
    return skia.ColorSetARGB(int(a), int(r), int(g), int(b))


def hexcol(h, a=255):
    h = h.lstrip('#')
    return col(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


def hexrgb(h):
    h = h.lstrip('#')
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], dtype=float)


def smooth(x, a=0.0, b=1.0):
    x = np.clip((np.asarray(x, dtype=float) - a) / (b - a), 0, 1)
    return x * x * (3 - 2 * x)


def lerp(a, b, f):
    return a + (b - a) * f


def ramp(v, stops):
    """v en [0,1] (n,) -> colores (n,3) interpolando 'stops' (k,3)."""
    k = len(stops) - 1
    x = np.clip(v, 0, 1) * k
    i = np.minimum(x.astype(int), k - 1)
    f = (x - i)[:, None]
    return stops[i] * (1 - f) + stops[i + 1] * f


def pack(rgb, a):
    """rgb (n,3) 0-255 float, a (n,) 0-255 -> lista de ints ARGB."""
    r = np.clip(rgb[:, 0], 0, 255).astype(np.uint32)
    g = np.clip(rgb[:, 1], 0, 255).astype(np.uint32)
    b = np.clip(rgb[:, 2], 0, 255).astype(np.uint32)
    aa = np.clip(a, 0, 255).astype(np.uint32)
    return ((aa << 24) | (r << 16) | (g << 8) | b).tolist()


def blur_paint(sigma, **kw):
    p = skia.Paint(AntiAlias=True, **kw)
    if sigma > 0:
        p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, sigma))
    return p


# ---------------------------------------------------------------- viento
_GUSTS = [(1.3, 0.55, 0.35), (3.1, 0.30, 0.30), (5.6, 0.55, 0.40), (8.3, 1.25, 0.55)]


def gust(t):
    t = np.asarray(t, dtype=float)
    g = 0.32 + 0.13 * np.sin(1.7 * t) + 0.10 * np.sin(4.3 * t + 1.0)
    for tc, a, w in _GUSTS:
        g = g + a * np.exp(-((t - tc) / w) ** 2)
    return g


def wind_x(x, t):
    """Viento horizontal (negativo = sopla de derecha a izquierda). Las ráfagas viajan hacia -x."""
    return -gust(np.asarray(t) + np.asarray(x) / 900.0)


_TT = np.linspace(-6, 16, 22 * 600 + 1)
_W1 = np.concatenate([[0], np.cumsum(gust(_TT[1:]) * (_TT[1] - _TT[0]))])
_W2 = np.concatenate([[0], np.cumsum(gust(_TT[1:]) ** 2 * (_TT[1] - _TT[0]))])


def wint(t):
    return np.interp(t, _TT, _W1)


def wint2(t):
    return np.interp(t, _TT, _W2)


# ---------------------------------------------------------------- ruido
def vnoise(x, y=0.0, seed=0):
    """Ruido de valor suave 2D vectorizado (barato)."""
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float) + 0 * x
    xi, yi = np.floor(x).astype(int), np.floor(y).astype(int)
    xf, yf = x - xi, y - yi
    def h(a, b):
        n = (a * 374761393 + b * 668265263 + seed * 144665) & 0xFFFFFFFF
        n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
        return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0
    u, v = xf * xf * (3 - 2 * xf), yf * yf * (3 - 2 * yf)
    return (h(xi, yi) * (1 - u) * (1 - v) + h(xi + 1, yi) * u * (1 - v)
            + h(xi, yi + 1) * (1 - u) * v + h(xi + 1, yi + 1) * u * v)


def rot(v, ang):
    c, s = math.cos(ang), math.sin(ang)
    return np.array([v[0] * c - v[1] * s, v[0] * s + v[1] * c])


def soft_ellipse(canvas, cx, cy, rx, ry, color, sigma, angle=0.0):
    canvas.save()
    canvas.translate(cx, cy)
    canvas.rotate(math.degrees(angle))
    p = blur_paint(sigma, Color=color)
    canvas.drawOval(skia.Rect(-rx, -ry, rx, ry), p)
    canvas.restore()
```

### `render/fur.py`

```python
"""Motor de pelaje: miles de hebras cónicas sembradas en un 'miembro' (eje A->B + perfil de ancho).

Cada hebra tiene: posición (t a lo largo del eje, s a lo ancho), largo, grosor, valor de luz.
Por frame se reaccionan al viento, a la inercia (lag) y a la luz clave -> volumen y esponjosidad.
"""
import numpy as np
import skia
from common import ramp, pack, vnoise

LIGHT = np.array([-0.42, -0.91])
LIGHT /= np.linalg.norm(LIGHT)


class FurRegion:
    def __init__(self, seed, n, profile, length, width=(1.0, 1.8), stops=None, gk=0.4,
                 curl=0.35, edge=0.28, under=0.40, outward=0.7, rest_down=(0.0, 1.0),
                 rest_axis=None, flex=1.0, ttrange=(0, 1)):
        rng = np.random.default_rng(seed)
        self.n = n
        self.profile = profile
        self.stops = np.array(stops, dtype=float)
        self.gk, self.outward, self.flex = gk, outward, flex
        self.t = rng.uniform(ttrange[0], ttrange[1], n)
        s = rng.uniform(-1, 1, n)
        e = rng.random(n) < edge
        s[e] = rng.choice([-1.0, 1.0], e.sum()) * rng.uniform(0.80, 1.10, e.sum())
        self.s = s
        self.len = rng.uniform(length[0], length[1], n) * (0.75 + 0.5 * rng.random(n))
        self.wid = rng.uniform(width[0], width[1], n)
        self.jit = rng.normal(0, 0.28, n)
        self.curl = rng.normal(curl, 0.25, n)
        self.val = rng.random(n)
        self.guard = rng.random(n) > under          # hebras largas/finas vs subpelo corto/grueso
        self.len = np.where(self.guard, self.len, self.len * 0.55)
        self.wid = np.where(self.guard, self.wid * 0.85, self.wid * 1.5)
        order = np.argsort(self.guard.astype(int) + rng.random(n) * 0.5)
        for k in ('t', 's', 'len', 'wid', 'jit', 'curl', 'val', 'guard'):
            setattr(self, k, getattr(self, k)[order])
        self.rest_down = np.array(rest_down, dtype=float)
        self.sgn = 1.0
        self._rest_axis = rest_axis

    def set_rest(self, A, B):
        ax = np.array(B, float) - np.array(A, float)
        u = ax / np.linalg.norm(ax)
        n = np.array([-u[1], u[0]])
        self.sgn = 1.0 if n @ self.rest_down >= 0 else -1.0

    def geometry(self, A, B, scale):
        A, B = np.array(A, float), np.array(B, float)
        ax = B - A
        L = np.linalg.norm(ax)
        u = ax / L
        nv = np.array([-u[1], u[0]]) * self.sgn
        return A, ax, L, u, nv

    def outline(self, A, B, scale, inflate=0.9, k=26):
        A, ax, L, u, nv = self.geometry(A, B, scale)
        ts = np.linspace(0, 1, k)
        w = self.profile(ts) * scale * inflate
        top = A + np.outer(ts, ax) + np.outer(w, nv)
        bot = A + np.outer(ts, ax) - np.outer(w, nv)
        return np.vstack([top, bot[::-1]]), nv

    def fill(self, canvas, A, B, scale, c_top, c_bot, inflate=0.9):
        pts, nv = self.outline(A, B, scale, inflate)
        path = skia.Path()
        path.moveTo(*pts[0])
        for p in pts[1:]:
            path.lineTo(*p)
        path.close()
        y0, y1 = pts[:, 1].min(), pts[:, 1].max()
        paint = skia.Paint(AntiAlias=True)
        paint.setShader(skia.GradientShader.MakeLinear([(0, y0), (0, y1)], [c_top, c_bot]))
        canvas.drawPath(path, paint)

    def render(self, canvas, A, B, scale, wind=(0, 0), lag=(0, 0), time_phase=0.0,
               tint=None, brightness=1.0, light_boost=0.0):
        A, ax, L, u, nv = self.geometry(A, B, scale)
        t, s = self.t, self.s
        w = self.profile(t) * scale
        base = A + np.outer(t, ax) + np.outer(s * w, nv)
        d = u[None, :] + nv[None, :] * ((0.0 + self.gk * (0.35 + 0.5 * s)) + self.jit * 0.5)[:, None]
        clump = vnoise(base[:, 0] / 13.0, base[:, 1] / 13.0, 3) - 0.5
        clump2 = vnoise(base[:, 0] / 38.0 + 7, base[:, 1] / 38.0, 5) - 0.5
        d = d + nv[None, :] * (clump * 0.9 + clump2 * 0.6)[:, None]
        edge = np.abs(s) > 0.78
        d = d + nv[None, :] * (np.sign(s) * self.outward * edge * (np.abs(s) - 0.7))[:, None]
        d = d / np.linalg.norm(d, axis=1)[:, None]
        ln = self.len * scale
        # viento + inercia: las puntas se mueven más cuanto más largas
        fl = (ln / 18.0)[:, None] * self.flex
        flutter = np.sin(time_phase * 7.0 + t * 25.0 + s * 9.0 + self.val * 6.28)[:, None] * 0.35
        wv = np.array(wind, float)[None, :] * (1 + flutter) + np.array(lag, float)[None, :] * -1.4
        tip = base + d * ln[:, None] + wv * fl * 9.0
        # re-normalizar longitud (la hebra se dobla, no se estira)
        dv = tip - base
        dl = np.linalg.norm(dv, axis=1)
        tip = base + dv / np.maximum(dl, 1e-6)[:, None] * np.minimum(dl, ln * 1.12)[:, None]
        nrm = np.stack([-(tip - base)[:, 1], (tip - base)[:, 0]], 1)
        nrm /= np.maximum(np.linalg.norm(nrm, axis=1), 1e-6)[:, None]
        ctrl = base + (tip - base) * 0.5 + nrm * (self.curl * ln * 0.18)[:, None]

        # --- iluminación: normal aproximada a partir de s, luz clave arriba-izquierda
        nxy = nv[None, :] * (s * 0.9)[:, None]
        nz = np.sqrt(np.clip(1 - np.sum(nxy ** 2, 1), 0, 1))
        lam = nxy @ LIGHT * 0.85 + nz * 0.42
        lam = np.clip(0.52 + lam * 0.55 + light_boost, 0, 1.2)
        rim = np.clip((nxy @ np.array([0.85, -0.5])) - 0.55, 0, 1) * 1.6
        v = lam * 0.74 + (self.val - 0.5) * 0.34 + clump * 0.34 + clump2 * 0.2 + rim * 0.22 + 0.02
        v = np.where(self.guard, v + 0.07, v * 0.72 - 0.06) * brightness
        rgb = ramp(v, self.stops)
        # tintes cálidos de contraluz
        rgb = rgb + rim[:, None] * np.array([34, 20, 2.0])[None, :]
        if tint is not None:
            m, c = tint(base)
            c = np.broadcast_to(np.asarray(c, float), rgb.shape)
            rgb = rgb * (1 - m[:, None]) + c * m[:, None] * (0.75 + 0.5 * self.val[:, None])
        alpha = np.where(self.guard, 235, 255)
        cols = pack(rgb, alpha)
        tcols = pack(np.minimum(rgb * 1.0 + 38 + 22 * (1 - self.val[:, None]) , 255) * np.array([1.0, 0.99, 0.95]), alpha)
        gd = self.guard.tolist()

        wb = self.wid * scale
        paint = skia.Paint(AntiAlias=True)
        b, c, tp, nn = base.tolist(), ctrl.tolist(), tip.tolist(), nrm.tolist()
        for i in range(self.n):
            bx, by = b[i]
            cx, cy = c[i]
            tx, ty = tp[i]
            nx, ny = nn[i]
            hw = wb[i] * 0.5
            hc = hw * 0.55
            p = skia.Path()
            p.moveTo(bx + nx * hw, by + ny * hw)
            p.quadTo(cx + nx * hc, cy + ny * hc, tx, ty)
            p.quadTo(cx - nx * hc, cy - ny * hc, bx - nx * hw, by - ny * hw)
            p.close()
            paint.setColor(cols[i])
            canvas.drawPath(p, paint)
            if gd[i]:
                qx, qy = 0.25 * bx + 0.5 * cx + 0.25 * tx, 0.25 * by + 0.5 * cy + 0.25 * ty
                kx, ky = 0.5 * (cx + tx), 0.5 * (cy + ty)
                h2 = hw * 0.42
                p2 = skia.Path()
                p2.moveTo(qx + nx * h2, qy + ny * h2)
                p2.quadTo(kx + nx * h2 * .5, ky + ny * h2 * .5, tx, ty)
                p2.quadTo(kx - nx * h2 * .5, ky - ny * h2 * .5, qx - nx * h2, qy - ny * h2)
                p2.close()
                paint.setColor(tcols[i])
                canvas.drawPath(p2, paint)
        return base


# ------------------------------------------------------------------ IK
def two_bone(H, F, l1, l2, bend):
    """Rodilla/codo para pata de 2 huesos. bend=+1/-1 elige hacia dónde se dobla (perp. a H->F)."""
    H, F = np.array(H, float), np.array(F, float)
    d = F - H
    dist = np.linalg.norm(d)
    dist = min(max(dist, abs(l1 - l2) + 1e-3), l1 + l2 - 1e-3)
    u = d / max(np.linalg.norm(d), 1e-6)
    a = (l1 * l1 - l2 * l2 + dist * dist) / (2 * dist)
    h = np.sqrt(max(l1 * l1 - a * a, 0))
    perp = np.array([-u[1], u[0]]) * bend
    knee = H + u * a + perp * h
    foot = H + u * dist
    return knee, foot
```

### `render/opossum.py`

```python
"""Zarigüeya (Didelphis virginiana): rig 2.5D + pelaje de hebras + cola prensil + guion de 10 s."""
import math
import numpy as np
import skia
from common import *
from fur import FurRegion, two_bone

S = 1.12                      # escala del animal
X_START = 470.0               # x en pantalla al inicio
CAM_K = 0.70                  # la cámara sigue al animal con este factor (parallax)

# ---------------------------------------------------------------- cinemática precalculada
_dt = 1 / 600
_T = np.arange(-1, 11, _dt)


def _speed(t):
    v = 98 * smooth(t, -0.5, 0.4) * (1 - smooth(t, 2.6, 3.45))
    return v


_V = _speed(_T)
_XW = np.cumsum(_V) * _dt            # distancia recorrida
_PH = np.cumsum(_V / 98.0 * 1.05) * _dt   # fase de marcha (ciclos)


def travelled(t): return float(np.interp(t, _T, _XW))
def gait_phase(t): return float(np.interp(t, _T, _PH))
def speed(t): return float(np.interp(t, _T, _V))


def sx_at(t):                 # x en pantalla del animal
    return X_START + (1 - CAM_K) * travelled(t)


def cam_at(t):                # desplazamiento de cámara
    return CAM_K * travelled(t)


FRUIT_REACH = 200.0
_final_sx = X_START + (1 - CAM_K) * travelled(10.0)
FRUIT_SCREEN_X = _final_sx + FRUIT_REACH * S + 4        # donde termina la fruta (pantalla, cámara final)
FRUIT_WORLD_X = FRUIT_SCREEN_X + cam_at(10.0)


# ---------------------------------------------------------------- perfiles
def prof_torso(t):
    t = np.asarray(t, float)
    x = np.clip(1 - (2 * t - 1) ** 2, 0.015, 1)
    return 64 * x ** 0.5 * (1.04 - 0.10 * t) + 3


def prof_head(t):                 # t=0 hocico, t=1 nuca
    t = np.asarray(t, float)
    return 3.6 + 29 * t ** 0.85 - 6 * t ** 4


def prof_up(t): return 17.5 - 5.5 * np.asarray(t, float)
def prof_lo(t): return 11.5 - 3.5 * np.asarray(t, float)


C_BODY = np.array([[22, 20, 20], [58, 55, 53], [112, 108, 101], [186, 180, 166], [238, 232, 218]], float)
C_FACE = np.array([[52, 47, 43], [118, 110, 100], [190, 182, 168], [232, 226, 212], [252, 248, 238]], float)
C_LEG = np.array([[20, 18, 18], [52, 48, 46], [96, 90, 84], [160, 150, 138], [210, 200, 186]], float)

TORSO = FurRegion(11, 15000, prof_torso, (24, 46), (1.2, 2.3), C_BODY, gk=0.9, curl=0.5, edge=0.32,
                  rest_down=(0, 1), outward=0.8)
HEAD = FurRegion(12, 5200, prof_head, (8, 17), (0.9, 1.7), C_FACE, gk=0.5, curl=0.25, edge=0.3,
                 rest_down=(0, 1), outward=0.6, flex=0.6)
LEGS = {k: (FurRegion(20 + i, 1100, prof_up, (12, 26), (1.0, 1.9), C_LEG, gk=0.2, edge=0.3, rest_down=(1, 0)),
            FurRegion(30 + i, 800, prof_lo, (8, 16), (0.9, 1.7), C_LEG, gk=0.2, edge=0.3, rest_down=(1, 0)))
        for i, k in enumerate(('far_f', 'far_h', 'near_f', 'near_h'))}
TORSO.set_rest((90, 0), (-104, 0))
HEAD.set_rest((200, 0), (80, 0))
for u_, l_ in LEGS.values():
    u_.set_rest((0, 0), (0, 40))
    l_.set_rest((0, 0), (0, 40))

PINK = (222, 156, 150)


# ---------------------------------------------------------------- guion
def pose(t):
    P = {}
    eat = smooth(t, 3.45, 4.25) * (1 - smooth(t, 8.05, 8.85))
    up = smooth(t, 8.2, 8.9)
    P['eat'], P['up'] = eat, up
    P['pick'] = smooth(t, 3.7, 4.3)
    ph = gait_phase(t)
    P['phase'] = ph
    P['m'] = float(np.clip(speed(t) / 60.0, 0, 1))
    P['sniff'] = smooth(t, 1.2, 1.9) * (1 - smooth(t, 3.7, 4.1))
    return P


def bites(t):
    """(angulo, tiempo) de mordiscos -> cuántos aplicados."""
    return [i for i, tb in enumerate((4.75, 5.55, 6.35, 7.15)) if t >= tb]


def draw_leg(canvas, hipP, footP, bend, scale, parts, wind, lag, tphase, bright):
    knee, foot = two_bone(hipP, footP, 54 * scale, 56 * scale, bend)
    up_, lo_ = parts
    up_.fill(canvas, hipP, knee, scale, col(56, 52, 50), col(36, 33, 32), 0.55)
    lo_.fill(canvas, knee, foot, scale, col(56, 52, 50), col(36, 33, 32), 0.55)
    up_.render(canvas, hipP, knee, scale, wind, lag, tphase, brightness=bright)
    lo_.render(canvas, knee, foot, scale, wind, lag, tphase, brightness=bright)
    return foot


def draw_paw(canvas, foot, scale, tilt=0.0, bright=1.0):
    canvas.save()
    canvas.translate(foot[0] + 8 * scale, foot[1] - 3 * scale)
    canvas.rotate(math.degrees(tilt))
    k = bright
    p = skia.Paint(AntiAlias=True)
    p.setShader(skia.GradientShader.MakeLinear([(0, -8 * scale), (0, 8 * scale)],
                [col(*(np.array(PINK) * k + 20 * (k > .9))), col(*(np.array((170, 110, 108)) * k))]))
    canvas.drawOval(skia.Rect(-15 * scale, -6.5 * scale, 15 * scale, 6.5 * scale), p)
    for i in range(4):                      # dedos
        x = (4 + i * 4.2) * scale
        y = (-4.2 + i * 2.8) * scale
        canvas.drawOval(skia.Rect(x - 2.6 * scale, y - 2.4 * scale + 1, x + 2.6 * scale, y + 2.4 * scale + 4 * scale),
                        skia.Paint(AntiAlias=True, Color=col(*(np.array((236, 176, 170)) * k))))
    canvas.restore()


def draw_tail(canvas, root, t, ph, scale, e, up, wind):
    n = 16
    seg = 15.5 * scale
    base_ang = 2.55 + 0.35 * e - 0.25 * up
    pts = [np.array(root, float)]
    ang = base_ang
    gw = abs(wind) * 0.35
    for i in range(1, n + 1):
        f = i / n
        sway = (0.16 + 0.18 * gw) * math.sin(2 * math.pi * 0.8 * t - f * 3.2 + ph * 0.5) * f
        ang_i = base_ang + (1.25 + 0.6 * e) * f ** 1.5 + sway + 0.5 * gw * f * f
        d = np.array([math.cos(ang_i), math.sin(ang_i)])
        nxt = pts[-1] + d * seg
        nxt[1] = min(nxt[1], GROUND_Y + 6)
        pts.append(nxt)
    pts = np.array(pts)
    # grosor
    w = np.linspace(14.5, 3.2, n + 1) * scale
    tang = np.gradient(pts, axis=0)
    tang /= np.linalg.norm(tang, axis=1)[:, None] + 1e-9
    nv = np.stack([-tang[:, 1], tang[:, 0]], 1)
    top = pts + nv * w[:, None]
    bot = pts - nv * w[:, None]
    path = skia.Path()
    path.moveTo(*top[0])
    for p in top[1:]:
        path.lineTo(*p)
    for p in bot[::-1]:
        path.lineTo(*p)
    path.close()
    y0, y1 = pts[:, 1].min() - 12, pts[:, 1].max() + 12
    paint = skia.Paint(AntiAlias=True)
    paint.setShader(skia.GradientShader.MakeLinear([(0, y0), (0, y1)], [col(232, 176, 170), col(122, 78, 78)]))
    canvas.drawPath(path, paint)
    # base peluda oscura y anillos de escamas
    for i in range(1, n):
        a, b = pts[i] + nv[i] * w[i], pts[i] - nv[i] * w[i]
        shade = 70 if i < 5 else 95
        canvas.drawLine(a[0], a[1], b[0], b[1], skia.Paint(AntiAlias=True, StrokeWidth=1.0,
                        Color=col(110, 66, 66, shade + 40)))
    # brillo especular a lo largo
    hl = skia.Path()
    for i in range(2, n):
        q = pts[i] + nv[i] * w[i] * -0.45
        (hl.moveTo if i == 2 else hl.lineTo)(*q)
    canvas.drawPath(hl, skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=1.6,
                                   Color=col(255, 226, 216, 150)))
    # base oscura y peluda que se funde con el cuerpo
    gp = skia.Paint(AntiAlias=True)
    gp.setShader(skia.GradientShader.MakeLinear([tuple(pts[0]), tuple(pts[5])], [col(46, 42, 40, 255), col(46, 42, 40, 0)]))
    canvas.drawPath(path, gp)
    return pts


def draw_ear(canvas, c, ang, scale, far=False, twitch=0.0):
    canvas.save()
    canvas.translate(*c)
    canvas.rotate(math.degrees(ang + twitch))
    k = 0.72 if far else 1.0
    rx, ry = 13.5 * scale, 17 * scale
    p = skia.Paint(AntiAlias=True)
    p.setShader(skia.GradientShader.MakeRadial((-3 * scale, -5 * scale), 26 * scale,
                [col(*(np.array((78, 72, 72)) * k)), col(*(np.array((26, 22, 24)) * k))]))
    canvas.drawOval(skia.Rect(-rx, -ry, rx, ry), p)
    canvas.drawOval(skia.Rect(-rx * .62, -ry * .6, rx * .62, ry * .7),
                    skia.Paint(AntiAlias=True, Color=col(*(np.array((140, 96, 100)) * k), 170)))
    canvas.drawOval(skia.Rect(-rx, -ry, rx, ry), skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style,
                    StrokeWidth=1.3, Color=col(*(np.array((200, 160, 150)) * k), 120)))
    canvas.restore()


def draw_whiskers(canvas, nose, u, up, scale, wind, lag, t):
    paint = skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=1.0, Color=col(246, 242, 232, 200))
    root = nose - u * 16 * scale + up * 2 * scale
    for i in range(8):
        a = (i - 3.5) * 0.17
        d = rot(u, a)
        sw = 0.25 * math.sin(t * 3 + i)
        tip = root + d * (74 - abs(i - 3.5) * 5) * scale + np.array([wind * 24, 0]) - np.array(lag) * 3
        mid = root + d * 38 * scale + np.array([wind * 8, 8 * (i - 3.5) * 0.4])
        p = skia.Path()
        p.moveTo(*root)
        p.quadTo(*(mid + np.array([0, 5 * scale])), *(tip + np.array([0, 9 * scale + 3 * sw])))
        canvas.drawPath(p, paint)


def draw_fruit(canvas, c, scale, nbites, t):
    r = 26 * scale
    circle = skia.Path.Circle(c[0], c[1], r)
    big, small = skia.Path(), skia.Path()
    for i in range(nbites):
        a = -0.4 + i * 1.55
        rb = r * (0.40 + 0.03 * i)
        px, py = c[0] + math.cos(a) * r * 0.98, c[1] + math.sin(a) * r * 0.98
        big.addCircle(px, py, rb)
        small.addCircle(px, py, rb * 0.78)
    silhouette = skia.Op(circle, small, skia.PathOp.kDifference_PathOp) if nbites else circle
    skin = skia.Op(circle, big, skia.PathOp.kDifference_PathOp) if nbites else circle
    if silhouette.isEmpty():
        return
    canvas.drawPath(silhouette, blur_paint(0, Color=col(255, 242, 200)))
    if nbites:
        flesh = skia.Paint(AntiAlias=True)
        flesh.setShader(skia.GradientShader.MakeRadial((c[0] - 6 * scale, c[1] - 7 * scale), r * 1.4,
                        [col(255, 246, 214), col(214, 180, 108)]))
        canvas.drawPath(silhouette, flesh)
    q = skia.Paint(AntiAlias=True)
    q.setShader(skia.GradientShader.MakeRadial((c[0] - 8 * scale, c[1] - 9 * scale), r * 1.5,
                [col(244, 104, 66), col(190, 42, 36), col(110, 16, 26)], [0, .55, 1]))
    canvas.drawPath(skin, q)
    canvas.save(); canvas.clipPath(skin, doAntiAlias=True)
    canvas.drawOval(skia.Rect(c[0] - 15 * scale, c[1] - 17 * scale, c[0] - 3 * scale, c[1] - 8 * scale),
                    skia.Paint(AntiAlias=True, Color=col(255, 255, 255, 120)))
    for k in range(7):                       # vetas de la cáscara
        xk = c[0] + (k - 3) * 6 * scale
        canvas.drawLine(xk, c[1] - r, xk + (k - 3) * 2, c[1] + r, skia.Paint(AntiAlias=True, StrokeWidth=1.0, Color=col(255, 190, 120, 40)))
    canvas.restore()
    canvas.drawLine(c[0], c[1] - r * .92, c[0] + 3, c[1] - r - 8 * scale,
                    skia.Paint(AntiAlias=True, StrokeWidth=2.4, Color=col(70, 48, 30)))


def fruit_ground(t):
    sxf = FRUIT_WORLD_X - cam_at(t)
    return np.array([sxf, GROUND_Y + 5 - 4])


def render(canvas, t):
    """Dibuja la zarigüeya completa en el instante t (coordenadas de diseño)."""
    P = pose(t)
    e, up, m, ph = P['eat'], P['up'], P['m'], P['phase']
    s = S
    sx = sx_at(t)
    wx = float(wind_x(sx, t))
    wind = (wx * 1.0, -0.12 * abs(wx))
    dtl = 0.07
    lag = np.array([(sx_at(t) - sx_at(t - dtl)), 0.0]) * 0.55
    tphase = t

    # sombra
    soft_ellipse(canvas, sx + 12, GROUND_Y + 7, 165 * s, 17 * s, col(10, 14, 8, 140), 9)

    # --- pose del torso (pivote en la cadera trasera)
    pitch = -0.50 * e + 0.035 * math.sin(2 * math.pi * 2 * ph) * m - 0.07 * up
    bob = 3.2 * math.sin(2 * math.pi * 2 * ph + 0.6) * m * s + 1.5 * math.sin(t * 2.1) * (1 - m)
    breathe = 1.0 + 0.012 * math.sin(2 * math.pi * 0.9 * t * (1 + 2 * e))
    hip_local = np.array([-72.0, 36.0])
    hipfix = np.array([sx - 72 * s, GROUND_Y - (82 - 26 * e) * s + bob])
    root = hipfix - rot(hip_local * s, pitch)
    T = lambda p: root + rot(np.array(p, float) * s, pitch)

    shoulder, hip = T((62, 34)), T(hip_local)
    shoulder_far, hip_far = T((54, 33)), T((-82, 35))

    # --- cabeza (aim hacia la fruta mientras come)
    neck = T((82, -12))
    walk_ang = 0.22 + 0.10 * P['sniff'] + 0.06 * math.sin(2 * math.pi * 6.2 * t) * P['sniff'] \
        + 0.05 * math.sin(2 * math.pi * 2 * ph + 1) * m
    tgt = T((136, 56))
    aim = math.atan2(*(tgt - neck)[::-1])
    eat_ang = aim + 0.05 * math.sin(2 * math.pi * 3.6 * t) * (e > 0.5)
    ang = lerp(walk_ang, eat_ang, e)
    ang = lerp(ang, -0.68 + 0.06 * math.sin(2 * math.pi * 2.4 * t) + 0.05 * math.sin(2 * math.pi * 7 * t), up)
    L_head = 118 * s
    u = np.array([math.cos(ang), math.sin(ang)])
    upv = np.array([u[1], -u[0]])
    nose = neck + u * (L_head - 12 * s)
    headB = neck - u * 12 * s

    # --- fruta
    held = nose + u * 14 * s + np.array([6 * s, 22 * s])
    fg = fruit_ground(t)
    pk = P['pick']
    fpos = fg * (1 - pk) + held * pk
    fpos = fpos - np.array([0, 34 * math.sin(math.pi * pk)])
    fallen = t > 8.1
    if fallen:                                    # el corazón cae al suelo
        k = smooth(t, 8.1, 8.55)
        fpos = held * (1 - k) + (np.array([held[0] + 22, GROUND_Y - 6])) * k
    fruit_visible = t < 8.1 + 0.001 or True
    nb = len(bites(t))

    # ---- patas (objetivos de los pies)
    stride = 62.0
    def walk_foot(hip_x_unrot, off_ph, k):
        p = (ph + off_ph) % 1.0
        if p < 0.6:
            off = stride * (0.5 - p / 0.6); lift = 0.0
        else:
            q = (p - 0.6) / 0.4
            qs = q * q * (3 - 2 * q)
            off = -stride / 2 + stride * qs
            lift = 23 * math.sin(math.pi * q)
        return np.array([hip_x_unrot + off * m * s * 0.5 + 8 * s, GROUND_Y - lift * m * s])
    walk_root_x = sx
    fnear = walk_foot(walk_root_x + 62 * s, 0.0, 0)
    ffar = walk_foot(walk_root_x + 54 * s, 0.5, 0)
    hnear = walk_foot(walk_root_x - 72 * s, 0.5, 0)
    hfar = walk_foot(walk_root_x - 82 * s, 0.0, 0)
    # comiendo: patas traseras planas, delanteras sujetan la fruta
    hnear = hnear * (1 - e) + np.array([hipfix[0] + 22 * s, GROUND_Y]) * e
    hfar = hfar * (1 - e) + np.array([hipfix[0] + 4 * s, GROUND_Y]) * e
    fnear = fnear * (1 - e) + (held + np.array([-6, 9]) * s) * e
    ffar = ffar * (1 - e) + (held + np.array([-12, 2]) * s) * e

    # ---- dibujo en orden de profundidad
    tail_root = T((-100, 2))
    tail_pts = draw_tail(canvas, tail_root, t, ph, s, e, up, wx)

    draw_leg(canvas, shoulder_far, ffar, -1, s, LEGS['far_f'], wind, lag, tphase, 0.62)
    f_h_far = draw_leg(canvas, hip_far, hfar, +1, s, LEGS['far_h'], wind, lag, tphase, 0.62)
    draw_paw(canvas, hfar, s, bright=0.62)

    # torso
    A_t, B_t = T((92, -2)), T((-106, 4))
    TORSO.fill(canvas, A_t, B_t, s * breathe, col(122, 116, 108), col(52, 48, 46), 0.9)
    TORSO.render(canvas, A_t, B_t, s * breathe, wind, lag, tphase, brightness=0.84)

    draw_leg(canvas, hip, hnear, +1, s, LEGS['near_h'], wind, lag, tphase, 0.95)
    draw_paw(canvas, hnear, s)

    # orejas lejana + cabeza
    ear_c = neck + upv * 25 * s - u * 4 * s
    draw_ear(canvas, ear_c + np.array([-9, 2]) * s, ang - 0.2, s, far=True,
             twitch=0.12 * math.sin(t * 5.3) * 0.5 + 0.35 * up)
    eye = nose - u * (0.60 * L_head) + upv * 8 * s
    def tint2(base):
        d = np.linalg.norm(base - eye, axis=1)
        mask = np.clip(1 - (d - 5 * s) / (14 * s), 0, 1) ** 1.2 * 0.95
        dn = np.linalg.norm(base - nose, axis=1)
        pm = np.clip(1 - dn / (13 * s), 0, 1)
        m_ = np.maximum(mask, pm)
        cols = np.where((pm > mask)[:, None], np.array([214.0, 140, 138])[None, :], np.array([40.0, 36, 36])[None, :])
        return m_, cols
    # tint con color por hebra
    def tint_wrap(base):
        m_, cols = tint2(base)
        return m_, cols
    HEAD.fill(canvas, nose, headB, s, col(214, 208, 192), col(128, 120, 108), 0.88)
    _render_head(canvas, nose, headB, s, wind, lag, tphase, tint_wrap)
    # boca
    mouth = skia.Path()
    mouth.moveTo(*(nose - u * 3 * s + upv * -4 * s))
    mouth.quadTo(*(nose - u * 26 * s + upv * -9 * s), *(nose - u * 48 * s + upv * -7 * s + np.array([0, 2 * math.sin(t * 22 * (e > .5))])))
    canvas.drawPath(mouth, skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=1.4, Color=col(70, 54, 50, 190)))
    # nariz brillante
    nr = skia.Rect(nose[0] - 6.5 * s, nose[1] - 5.5 * s, nose[0] + 5.5 * s, nose[1] + 5.5 * s)
    npaint = skia.Paint(AntiAlias=True)
    npaint.setShader(skia.GradientShader.MakeRadial((nose[0] - 2 * s, nose[1] - 3 * s), 10 * s,
                     [col(255, 190, 186), col(190, 104, 108)]))
    canvas.drawOval(nr, npaint)
    canvas.drawCircle(nose[0] - 2.2 * s, nose[1] - 2.6 * s, 1.6 * s, skia.Paint(AntiAlias=True, Color=col(255, 255, 255, 220)))
    canvas.drawCircle(nose[0] + 1.5 * s, nose[1] + 0.5 * s, 1.2 * s, skia.Paint(AntiAlias=True, Color=col(70, 30, 36)))
    # ojito: pequeño, negro, húmedo
    blink = 1.0 - 0.9 * float(np.exp(-((t - 2.35) / 0.05) ** 2) + np.exp(-((t - 6.9) / 0.05) ** 2) + np.exp(-((t - 9.2) / 0.05) ** 2))
    ew, eh = 5.4 * s, 5.4 * s * blink
    canvas.drawOval(skia.Rect(eye[0] - ew - 1.6, eye[1] - eh - 1.6, eye[0] + ew + 1.6, eye[1] + eh + 1.6),
                    skia.Paint(AntiAlias=True, Color=col(24, 20, 20, 150)))
    ep = skia.Paint(AntiAlias=True)
    ep.setShader(skia.GradientShader.MakeRadial((eye[0] - 1.5 * s, eye[1] - 2 * s), 8 * s,
                 [col(66, 52, 48), col(6, 4, 6)]))
    canvas.drawOval(skia.Rect(eye[0] - ew, eye[1] - eh, eye[0] + ew, eye[1] + eh), ep)
    if blink > 0.5:
        canvas.drawCircle(eye[0] - 1.8 * s, eye[1] - 2.0 * s, 1.7 * s, skia.Paint(AntiAlias=True, Color=col(255, 255, 255, 235)))
        canvas.drawCircle(eye[0] + 1.6 * s, eye[1] + 1.7 * s, 0.8 * s, skia.Paint(AntiAlias=True, Color=col(200, 220, 255, 150)))
    # oreja cercana
    draw_ear(canvas, ear_c + np.array([4, 0]) * s, ang - 0.12, s, twitch=0.14 * math.sin(t * 6.1 + 1) * 0.5 + 0.3 * up)

    # fruta + patas delanteras
    if nb < 5:
        draw_fruit(canvas, fpos, s, nb if t < 8.1 else 4, t)
    draw_leg(canvas, shoulder, fnear, -1, s, LEGS['near_f'], wind, lag, tphase, 1.0)
    draw_paw(canvas, fnear, s * (1 - 0.35 * e), tilt=-0.5 * e)
    draw_paw(canvas, ffar, s * (1 - 0.35 * e), tilt=-0.4 * e, bright=0.8)
    draw_whiskers(canvas, nose, u, upv, s, wx, lag, t)

    return dict(nose=nose, eye=eye, root=root, tail=tail_pts, sx=sx, held=held, fpos=fpos)


def _render_head(canvas, nose, headB, s, wind, lag, tphase, tint):
    base = HEAD.render(canvas, nose, headB, s, wind, lag, tphase, tint=tint)
    return base
```

### `render/scene.py`

```python
"""Entorno: capas estáticas pre-renderizadas (parallax) + vegetación animada por el viento."""
import math
import numpy as np
import skia
from common import *
import opossum

HORIZON = 430
LW = 1700                      # ancho de las capas (coord. de diseño)
F_FAR, F_MID, F_GND = 0.15, 0.45, 1.0

_cache = {}


def new_layer():
    s = skia.Surface(int(LW * SC), int(H * SC))
    c = s.getCanvas()
    c.scale(SC, SC)
    return s, c


def blurred(img, sigma):
    s = skia.Surface(img.width(), img.height())
    c = s.getCanvas()
    p = skia.Paint()
    p.setImageFilter(skia.ImageFilters.Blur(sigma * SC, sigma * SC))
    c.drawImage(img, 0, 0, skia.SamplingOptions(skia.FilterMode.kLinear), p)
    return s.makeImageSnapshot()


def blit(canvas, img, dx, alpha=255):
    p = skia.Paint(AntiAlias=True, Alpha=alpha)
    canvas.drawImageRect(img, skia.Rect(dx, 0, dx + LW, H), skia.SamplingOptions(skia.FilterMode.kLinear), p)


def lin(x0, y0, x1, y1, cols, pos=None):
    return skia.GradientShader.MakeLinear([(x0, y0), (x1, y1)], cols, pos)


def rad(cx, cy, r, cols, pos=None):
    return skia.GradientShader.MakeRadial((cx, cy), r, cols, pos)


def leaf_path(r, w=0.5):
    p = skia.Path()
    p.moveTo(-r, 0)
    p.quadTo(0, -r * w, r, 0)
    p.quadTo(0, r * w, -r, 0)
    return p


LEAF_COLS = [((196, 128, 40), (120, 62, 22)), ((170, 74, 34), (96, 38, 24)), ((206, 170, 62), (130, 96, 34)),
             ((132, 120, 48), (74, 70, 30)), ((150, 90, 42), (88, 50, 28)), ((104, 112, 52), (58, 70, 34))]


def draw_leaf(canvas, x, y, r, ang, kind, flip=1.0, alpha=255, shadow=True, sigma=0):
    ca, cb = LEAF_COLS[kind % len(LEAF_COLS)]
    canvas.save()
    canvas.translate(x, y)
    canvas.rotate(math.degrees(ang))
    canvas.scale(1, flip)
    path = leaf_path(r)
    if shadow:
        canvas.save(); canvas.translate(1.5, 2.5)
        canvas.drawPath(path, blur_paint(1.2, Color=col(10, 8, 4, 110))); canvas.restore()
    p = skia.Paint(AntiAlias=True)
    p.setShader(lin(0, -r * .5, 0, r * .5, [col(*ca, alpha), col(*cb, alpha)]))
    if sigma:
        p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, sigma))
    canvas.drawPath(path, p)
    if r > 5 and not sigma:
        canvas.drawLine(-r * .9, 0, r * .85, 0, skia.Paint(AntiAlias=True, StrokeWidth=max(0.6, r * 0.05),
                        Color=col(70, 40, 16, int(alpha * .55))))
    canvas.restore()


# ===================================================================== CAPA LEJANA
def build_far():
    s, c = new_layer()
    p = skia.Paint()
    p.setShader(lin(0, 0, 0, H, [col(138, 176, 166), col(214, 206, 156), col(240, 214, 150), col(130, 150, 100), col(70, 90, 62)],
                    [0, 0.42, 0.58, 0.72, 1]))
    c.drawRect(skia.Rect(0, 0, LW, H), p)
    q = skia.Paint(AntiAlias=True)
    q.setShader(rad(820, 250, 460, [col(255, 244, 200, 235), col(255, 230, 170, 90), col(255, 220, 150, 0)], [0, 0.4, 1]))
    c.drawRect(skia.Rect(0, 0, LW, H), q)
    for k, (y0, amp, colr) in enumerate([(300, 80, (170, 190, 166, 190)), (345, 60, (132, 160, 134, 215)), (388, 44, (100, 130, 104, 235))]):
        rp_ = skia.Path(); rp_.moveTo(0, H)
        for xx in range(0, LW + 24, 24):
            rp_.lineTo(xx, y0 - amp * float(vnoise(xx * 0.004 + k * 9, k * 3.7, k + 2)))
        rp_.lineTo(LW, H); rp_.close()
        c.drawPath(rp_, skia.Paint(AntiAlias=True, Color=col(*colr)))
    rng = np.random.default_rng(5)
    for i in range(11):                    # troncos lejanos
        x = rng.uniform(0, LW); w = rng.uniform(26, 62)
        a = rng.uniform(150, 215)
        tp = skia.Paint(AntiAlias=True)
        tp.setShader(lin(x - w / 2, 0, x + w / 2, 0, [col(96, 124, 112, int(a)), col(52, 76, 70, int(a))]))
        c.drawRect(skia.Rect(x - w / 2, 0, x + w / 2, HORIZON + 40), tp)
    for i in range(40):                    # copas lejanas
        x = rng.uniform(0, LW); y = rng.uniform(-20, 130); r = rng.uniform(40, 110)
        c.drawOval(skia.Rect(x - r, y - r * .5, x + r, y + r * .5), blur_paint(18, Color=col(70, 100, 70, 150)))
    c.drawRect(skia.Rect(0, HORIZON - 40, LW, H), skia.Paint(Shader=lin(0, HORIZON - 40, 0, HORIZON + 80,
                [col(230, 214, 160, 0), col(190, 190, 140, 190)])))
    return blurred(s.makeImageSnapshot(), 3.2)


# ===================================================================== CAPA MEDIA
OWL_LAYER = (936, 238)
ROCK_LAYER = (1150, 300)     # esquina superior de la saliente
TRUNK_XS = [210, 560, 1000, 1420]


def build_mid():
    s, c = new_layer()
    rng = np.random.default_rng(9)
    for x in TRUNK_XS:
        w = rng.uniform(78, 118)
        tp = skia.Paint(AntiAlias=True)
        tp.setShader(lin(x - w / 2, 0, x + w / 2, 0, [col(132, 112, 78), col(92, 82, 58), col(46, 46, 36), col(30, 34, 28)],
                         [0, 0.28, 0.75, 1]))
        path = skia.Path()
        path.moveTo(x - w / 2 - 20, HORIZON + 50)
        path.quadTo(x - w / 2 + 4, HORIZON - 40, x - w / 2, HORIZON - 120)
        path.lineTo(x - w / 2 + 3, -10); path.lineTo(x + w / 2 - 3, -10)
        path.lineTo(x + w / 2, HORIZON - 120)
        path.quadTo(x + w / 2 - 4, HORIZON - 40, x + w / 2 + 24, HORIZON + 50)
        path.close()
        c.drawPath(path, tp)
        for k in range(55):                 # corteza
            bx = x + rng.uniform(-.48, .48) * w
            y0 = rng.uniform(-10, HORIZON); ln = rng.uniform(30, 120)
            tone = 22 + 40 * ((bx - x) / w < -0.1)
            c.drawLine(bx, y0, bx + rng.normal(0, 3), y0 + ln, skia.Paint(AntiAlias=True, StrokeWidth=rng.uniform(1, 2.6),
                       Color=col(20, 18, 12, int(60 + tone))))
        for k in range(10):                 # musgo
            mx = x + rng.uniform(-.5, .5) * w; my = rng.uniform(120, HORIZON + 20)
            c.drawOval(skia.Rect(mx - 14, my - 22, mx + 14, my + 22), blur_paint(6, Color=col(86, 120, 44, 150)))
    # rama del búho (sale del tronco x=1000)
    br = skia.Path()
    ox, oy = OWL_LAYER
    br.moveTo(1000, oy + 44); br.quadTo(950, oy + 36, 860, oy + 52); br.lineTo(858, oy + 64)
    br.quadTo(950, oy + 54, 1000, oy + 76); br.close()
    bp = skia.Paint(AntiAlias=True)
    bp.setShader(lin(0, oy + 30, 0, oy + 80, [col(122, 100, 70), col(48, 40, 30)]))
    c.drawPath(br, bp)
    # roca / saliente
    rx, ry = ROCK_LAYER
    rock = skia.Path()
    rock.moveTo(rx - 150, HORIZON + 50); rock.lineTo(rx - 130, ry + 90); rock.quadTo(rx - 100, ry + 20, rx - 40, ry + 6)
    rock.lineTo(rx + 20, ry); rock.quadTo(rx + 70, ry + 12, rx + 110, ry + 60); rock.lineTo(rx + 150, HORIZON + 50); rock.close()
    rp = skia.Paint(AntiAlias=True)
    rp.setShader(lin(rx - 140, ry, rx + 140, ry + 120, [col(176, 160, 130), col(112, 104, 88), col(60, 58, 50)], [0, .5, 1]))
    c.drawPath(rock, rp)
    for k in range(26):                    # grietas y manchas
        x0 = rng.uniform(rx - 120, rx + 120); y0 = rng.uniform(ry + 10, HORIZON)
        c.drawLine(x0, y0, x0 + rng.normal(0, 18), y0 + rng.uniform(10, 40), skia.Paint(AntiAlias=True, StrokeWidth=1.3, Color=col(30, 28, 22, 150)))
    c.drawOval(skia.Rect(rx - 150, ry + 60, rx + 120, ry + 130), blur_paint(14, Color=col(70, 100, 44, 120)))
    # ferns lejanos / matorral
    for i in range(34):
        x = rng.uniform(0, LW); y = rng.uniform(HORIZON - 10, HORIZON + 40); r = rng.uniform(26, 60)
        c.drawOval(skia.Rect(x - r, y - r * .6, x + r, y + r * .4), blur_paint(8, Color=col(56, 90, 40, 190)))
    c.drawRect(skia.Rect(0, HORIZON - 30, LW, H), skia.Paint(Shader=lin(0, HORIZON - 30, 0, HORIZON + 60,
                [col(220, 210, 160, 0), col(176, 180, 130, 120)])))
    return blurred(s.makeImageSnapshot(), 1.3)


# ===================================================================== SUELO
LOG_LAYER = (-190, 462)            # x inicial, y de la línea de contacto


def build_ground():
    s, c = new_layer()
    rng = np.random.default_rng(21)
    p = skia.Paint()
    p.setShader(lin(0, HORIZON - 36, 0, H, [col(104, 96, 58, 0), col(108, 94, 58, 235), col(92, 74, 46), col(60, 46, 30), col(40, 32, 22)], [0, .12, .3, .7, 1]))
    c.drawRect(skia.Rect(0, HORIZON - 36, LW, H), p)
    for i in range(46):                    # arbustos bajos que rompen la línea del horizonte
        x = rng.uniform(0, LW); r = rng.uniform(30, 80)
        c.drawOval(skia.Rect(x - r, HORIZON - 4 - r * .22, x + r, HORIZON + 26), blur_paint(10, Color=col(40, 66, 30, 200)))
        c.drawOval(skia.Rect(x - r * .7, HORIZON - 12 - r * .2, x + r * .7, HORIZON + 14), blur_paint(9, Color=col(70, 102, 40, 140)))
    for i in range(70):                    # manchas de luz y de sombra en el suelo
        x = rng.uniform(0, LW); y = rng.uniform(HORIZON + 10, H - 10)
        k = (y - HORIZON) / (H - HORIZON)
        rx, ry = rng.uniform(40, 150) * (0.5 + k), rng.uniform(10, 36) * (0.5 + k)
        warm = rng.random() < 0.45
        c.drawOval(skia.Rect(x - rx, y - ry, x + rx, y + ry), blur_paint(18, Color=col(255, 214, 120, 70) if warm else col(10, 12, 6, 90)))
    for i in range(2600):                  # granulado de tierra
        x = rng.uniform(0, LW); y = rng.uniform(HORIZON, H)
        k = (y - HORIZON) / (H - HORIZON)
        r = rng.uniform(0.6, 2.4) * (0.5 + k * 1.2)
        v = rng.uniform(0.5, 1.4)
        c.drawCircle(x, y, r, skia.Paint(AntiAlias=True, Color=col(110 * v, 88 * v, 56 * v, 150)))
    # tronco caído
    lx, ly = LOG_LAYER
    L = 470
    for pass_ in range(2):
        lg = skia.Path()
        lg.moveTo(lx, ly - 74); lg.quadTo(lx + L / 2, ly - 88, lx + L, ly - 66)
        lg.lineTo(lx + L, ly + 4); lg.quadTo(lx + L / 2, ly + 16, lx, ly - 4); lg.close()
        if pass_ == 0:
            c.drawPath(lg, blur_paint(10, Color=col(6, 8, 4, 150)))
        else:
            g = skia.Paint(AntiAlias=True)
            g.setShader(lin(0, ly - 90, 0, ly + 14, [col(166, 138, 96), col(110, 86, 56), col(54, 42, 30), col(30, 26, 20)], [0, .35, .8, 1]))
            c.drawPath(lg, g)
    for k in range(90):
        x0 = lx + rng.uniform(4, L - 4); y0 = ly + rng.uniform(-80, 6)
        c.drawLine(x0, y0, x0 + rng.uniform(14, 60), y0 + rng.normal(0, 1.2),
                   skia.Paint(AntiAlias=True, StrokeWidth=rng.uniform(.8, 2.2), Color=col(34, 26, 16, int(rng.uniform(60, 150)))))
    for k in range(18):                   # musgo sobre el tronco
        x0 = lx + rng.uniform(10, L - 10)
        c.drawOval(skia.Rect(x0 - 28, ly - 98, x0 + 28, ly - 62), blur_paint(5, Color=col(96, 140, 48, 200)))
    for cx, cy, sz in [(lx + 120, ly - 40, 1.0), (lx + 330, ly - 28, 0.8)]:   # hongos en repisa
        for j in range(3):
            xx = cx + j * 20 * sz; yy = cy - j * 9 * sz
            sh = skia.Path(); sh.moveTo(xx - 22 * sz, yy); sh.quadTo(xx, yy - 18 * sz, xx + 24 * sz, yy)
            sh.quadTo(xx, yy + 5 * sz, xx - 22 * sz, yy)
            g = skia.Paint(AntiAlias=True); g.setShader(lin(0, yy - 14, 0, yy + 4, [col(242, 214, 160), col(160, 112, 66)]))
            c.drawPath(sh, g)
    ex = lx                              # extremo cortado con anillos (fuera de cuadro)
    c.drawOval(skia.Rect(ex - 20, ly - 70, ex + 20, ly + 6), skia.Paint(AntiAlias=True, Color=col(196, 164, 110)))
    for k in range(1, 6):
        c.drawOval(skia.Rect(ex - 20 + k * 3.4, ly - 70 + k * 6.2, ex + 20 - k * 3.4, ly + 6 - k * 6.2),
                   skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=1, Color=col(110, 80, 46, 160)))
    # hojarasca: más grande hacia el frente
    for i in range(1100):
        y = HORIZON + 30 + (H - HORIZON - 30) * rng.random() ** 0.8
        k = (y - HORIZON) / (H - HORIZON)
        x = rng.uniform(0, LW)
        r = rng.uniform(4, 9) * (0.55 + k * 1.6)
        draw_leaf(c, x, y, r, rng.uniform(0, 6.28), int(rng.integers(0, 6)), flip=rng.uniform(.5, 1), alpha=int(rng.uniform(200, 255)))
    # guijarros
    for i in range(70):
        y = HORIZON + 20 + (H - HORIZON - 30) * rng.random() ** 0.8
        k = (y - HORIZON) / (H - HORIZON); x = rng.uniform(0, LW)
        rr = rng.uniform(4, 13) * (0.5 + k * 1.4)
        c.drawOval(skia.Rect(x - rr * .9, y + rr * .2, x + rr * 1.3, y + rr * .75), blur_paint(2, Color=col(8, 8, 4, 150)))
        sp = skia.Paint(AntiAlias=True); sp.setShader(rad(x - rr * .35, y - rr * .4, rr * 1.6, [col(188, 178, 156), col(88, 82, 70), col(46, 42, 36)], [0, .55, 1]))
        c.drawOval(skia.Rect(x - rr, y - rr * .72, x + rr, y + rr * .72), sp)
    for i in range(40):                   # ramitas
        y = HORIZON + 20 + (H - HORIZON - 30) * rng.random(); x = rng.uniform(0, LW)
        ln = rng.uniform(16, 46) * (0.5 + (y - HORIZON) / (H - HORIZON)); a = rng.uniform(-.5, .5)
        c.drawLine(x, y, x + math.cos(a) * ln, y + math.sin(a) * ln, skia.Paint(AntiAlias=True, StrokeWidth=rng.uniform(1.4, 3.2), Color=col(56, 40, 26)))
        c.drawLine(x, y - 1, x + math.cos(a) * ln, y + math.sin(a) * ln - 1, skia.Paint(AntiAlias=True, StrokeWidth=.9, Color=col(140, 108, 70, 160)))
    # hongos de piso
    for mx, my, sz in [(90, 640, 1.3), (1260, 636, 1.5), (1560, 560, 1.0)]:
        for j, (dx, dy, k) in enumerate([(0, 0, 1.0), (28, 6, .7), (-22, 8, .55)]):
            xx, yy, z = mx + dx * sz, my + dy * sz, sz * k
            c.drawOval(skia.Rect(xx - 20 * z, yy - 3 * z, xx + 28 * z, yy + 9 * z), blur_paint(4, Color=col(6, 6, 2, 150)))
            st = skia.Path(); st.moveTo(xx - 6 * z, yy); st.quadTo(xx - 8 * z, yy - 26 * z, xx - 5 * z, yy - 40 * z)
            st.lineTo(xx + 6 * z, yy - 40 * z); st.quadTo(xx + 9 * z, yy - 26 * z, xx + 7 * z, yy); st.close()
            g = skia.Paint(AntiAlias=True); g.setShader(lin(xx - 8 * z, 0, xx + 8 * z, 0, [col(250, 240, 214), col(176, 160, 128)]))
            c.drawPath(st, g)
            cap = skia.Path(); cap.moveTo(xx - 26 * z, yy - 38 * z); cap.quadTo(xx, yy - 82 * z, xx + 28 * z, yy - 38 * z)
            cap.quadTo(xx, yy - 30 * z, xx - 26 * z, yy - 38 * z)
            g2 = skia.Paint(AntiAlias=True); g2.setShader(rad(xx - 8 * z, yy - 62 * z, 44 * z, [col(236, 90, 60), col(170, 40, 34), col(96, 18, 24)], [0, .55, 1]))
            c.drawPath(cap, g2)
            for q in range(6):
                c.drawCircle(xx + rng.uniform(-16, 16) * z, yy - rng.uniform(46, 62) * z, rng.uniform(1.8, 3.6) * z, skia.Paint(AntiAlias=True, Color=col(255, 244, 220, 235)))
    return s.makeImageSnapshot()


def layers():
    if not _cache:
        _cache['far'], _cache['mid'], _cache['gnd'] = build_far(), build_mid(), build_ground()
        _cache['mid2'], _cache['fg'] = build_mid2(), build_fg()
    return _cache


# ===================================================================== VEGETACIÓN ANIMADA
def blade(canvas, x, y, h, w, lean, c0, c1, sigma=0):
    tx, ty = x + lean, y - h
    cx, cy = x + lean * 0.25, y - h * 0.6
    p = skia.Path()
    p.moveTo(x - w, y); p.quadTo(cx - w * .5, cy, tx, ty); p.quadTo(cx + w * .5, cy, x + w, y); p.close()
    pt = skia.Paint(AntiAlias=True)
    pt.setShader(lin(x, y, tx, ty, [c0, c1]))
    if sigma:
        pt.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, sigma))
    canvas.drawPath(p, pt)


_grass_back = None
_grass_front = None


def _grass_data():
    global _grass_back, _grass_front
    if _grass_back is None:
        r = np.random.default_rng(3)
        n = 420
        _grass_back = dict(x=r.uniform(-40, LW, n), y=r.uniform(HORIZON + 20, 560, n), h=r.uniform(20, 56, n),
                           w=r.uniform(1.4, 2.8, n), ph=r.uniform(0, 6.28, n), tone=r.random(n))
        m = 70
        _grass_front = dict(x=r.uniform(-40, LW, m), y=r.uniform(690, 760, m), h=r.uniform(90, 200, m),
                            w=r.uniform(4, 8, m), ph=r.uniform(0, 6.28, m), tone=r.random(m))
    return _grass_back, _grass_front


def draw_grass(canvas, t, cam, front=False):
    gb, gf = _grass_data()
    g = gf if front else gb
    sig = 3.5 if front else 0
    for i in range(len(g['x'])):
        x = g['x'][i] - cam * (1.35 if front else 1.0)
        x = (x + 80) % (LW + 80) - 80 if not front else (x + 120) % (LW + 160) - 120
        if x < -20 or x > W + 20:
            continue
        wx = float(wind_x(x, t))
        lean = wx * g['h'][i] * 0.55 + 4 * math.sin(t * 2.2 + g['ph'][i]) * g['h'][i] * 0.05
        tn = g['tone'][i]
        if front:
            c0, c1 = col(26, 38, 16), col(int(110 + 50 * tn), int(130 + 40 * tn), 40)
        else:
            c0, c1 = col(34, 52, 22), col(int(120 + 70 * tn), int(150 + 50 * tn), int(54 + 20 * tn))
        blade(canvas, x, g['y'][i], g['h'][i], g['w'][i], lean, c0, c1, sig)


FERNS = [(60, 575, 1.15), (1110, 515, 0.85), (1500, 600, 1.3), (1290, 505, 0.7)]


def draw_ferns(canvas, t, cam):
    for fi, (fx, fy, sz) in enumerate(FERNS):
        x0 = fx - cam
        if x0 < -200 or x0 > W + 200:
            continue
        r = np.random.default_rng(100 + fi)
        for k in range(8):
            base_ang = -math.pi / 2 + (k - 3.5) * 0.34 + r.normal(0, .05)
            L = (95 + r.uniform(-20, 30)) * sz
            wx = float(wind_x(x0, t))
            bend = wx * 0.35 + 0.06 * math.sin(t * 1.9 + k + fi)
            pts = []
            n = 18
            ang = base_ang
            px, py = x0, fy
            for j in range(n):
                f = j / n
                ang = base_ang + bend * f * f * 1.6 + 0.9 * f * f * (1 if (k - 3.5) > 0 else -1) * 0.9
                px += math.cos(ang) * L / n
                py += math.sin(ang) * L / n
                pts.append((px, py, ang, f))
            sp = skia.Path()
            sp.moveTo(x0, fy)
            for (px, py, a, f) in pts:
                sp.lineTo(px, py)
            canvas.drawPath(sp, skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=2.2 * sz,
                                           Color=col(52, 84, 30)))
            for (px, py, a, f) in pts[2:]:
                ll = (1 - f) * 26 * sz + 5
                for side in (-1, 1):
                    la = a + side * (1.15 - 0.3 * f) + 0.08 * math.sin(t * 3 + px * 0.1)
                    ex, ey = px + math.cos(la) * ll, py + math.sin(la) * ll
                    lp = skia.Path()
                    lp.moveTo(px, py)
                    lp.quadTo((px + ex) / 2 + math.cos(a) * 3, (py + ey) / 2 + math.sin(a) * 3 - 2, ex, ey)
                    lp.quadTo((px + ex) / 2 - math.cos(a) * 2, (py + ey) / 2 - math.sin(a) * 2 + 3, px, py)
                    shade = 0.55 + 0.6 * f + (0.25 if side < 0 else 0)
                    canvas.drawPath(lp, skia.Paint(AntiAlias=True, Color=col(min(255, 54 * shade + 20), min(255, 108 * shade + 24), min(255, 38 * shade))))


# ===================================================================== MÁS CAPAS DE PROFUNDIDAD
F_MID2, F_FG = 0.30, 1.9


def build_mid2():
    """Troncos delgados a media distancia (entre el fondo y el bosque principal)."""
    s, c = new_layer()
    rng = np.random.default_rng(14)
    for x in np.sort(rng.uniform(40, LW - 40, 9)):
        w = rng.uniform(34, 62)
        tp = skia.Paint(AntiAlias=True)
        tp.setShader(lin(x - w / 2, 0, x + w / 2, 0, [col(112, 128, 98, 235), col(64, 84, 66, 235), col(40, 58, 48, 235)], [0, .5, 1]))
        c.drawRect(skia.Rect(x - w / 2, -10, x + w / 2, HORIZON + 30), tp)
        for k in range(22):
            bx = x + rng.uniform(-.45, .45) * w; y0 = rng.uniform(0, HORIZON)
            c.drawLine(bx, y0, bx, y0 + rng.uniform(20, 80), skia.Paint(AntiAlias=True, StrokeWidth=1.2, Color=col(26, 36, 28, 90)))
    for i in range(30):
        x = rng.uniform(0, LW); y = rng.uniform(HORIZON - 20, HORIZON + 20); r = rng.uniform(30, 70)
        c.drawOval(skia.Rect(x - r, y - r * .5, x + r, y + r * .35), blur_paint(9, Color=col(64, 96, 54, 200)))
    c.drawRect(skia.Rect(0, HORIZON - 80, LW, H), skia.Paint(Shader=lin(0, HORIZON - 80, 0, HORIZON + 50, [col(214, 210, 160, 0), col(190, 196, 148, 150)])))
    return blurred(s.makeImageSnapshot(), 2.2)


def build_fg():
    """Primer plano muy desenfocado: troncos de borde, follaje colgante y enredaderas (enmarcan, no tapan a los animales)."""
    s, c = new_layer()
    rng = np.random.default_rng(31)
    for x, w in ((10, 190), (1585, 200)):
        tp = skia.Paint(AntiAlias=True)
        tp.setShader(lin(x - w / 2, 0, x + w / 2, 0, [col(92, 74, 48), col(40, 34, 24), col(14, 14, 10)], [0, .45, 1]) if x < 800 else
                     lin(x - w / 2, 0, x + w / 2, 0, [col(16, 16, 12), col(46, 40, 28), col(110, 88, 56)], [0, .55, 1]))
        c.drawRect(skia.Rect(x - w / 2, -20, x + w / 2, H + 20), tp)
        for k in range(40):
            bx = x + rng.uniform(-.45, .45) * w; y0 = rng.uniform(0, H)
            c.drawLine(bx, y0, bx + rng.normal(0, 4), y0 + rng.uniform(40, 160), skia.Paint(AntiAlias=True, StrokeWidth=rng.uniform(2, 5), Color=col(10, 8, 6, 110)))
    for cx0, sgn in ((200, 1), (1380, -1)):        # follaje y ramas colgando desde arriba
        for i in range(70):
            x = cx0 + sgn * rng.uniform(-60, 260); y = rng.uniform(-30, 120)
            ll = rng.uniform(26, 58); a = rng.uniform(0.9, 2.2)
            c.save(); c.translate(x, y); c.rotate(math.degrees(a))
            p = leaf_path(ll, 0.34)
            pt = skia.Paint(AntiAlias=True); pt.setShader(lin(-ll, 0, ll, 0, [col(22, 46, 20), col(86, 122, 40)]))
            c.drawPath(p, pt); c.restore()
    for x in (330, 1500, 1160):                      # enredaderas
        vp = skia.Path(); vp.moveTo(x, -10)
        for k in range(1, 9):
            vp.lineTo(x + 14 * math.sin(k * 1.3 + x), k * 34)
        c.drawPath(vp, skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=4, Color=col(26, 40, 20)))
    return blurred(s.makeImageSnapshot(), 7.5)


def fog_bands(canvas, t, cam):
    for i in range(6):
        x = (i * 330 + 22 * t - cam * 0.6) % 1900 - 300
        y = HORIZON - 10 + 30 * math.sin(i * 1.9)
        canvas.drawOval(skia.Rect(x - 260, y - 26, x + 260, y + 26), blur_paint(24, Color=col(236, 226, 176, 52)))
```

### `render/fauna.py`

```python
"""Fauna del hábitat: búho barrado en la rama y mapache que cruza al fondo (ambos con pelaje/plumaje por hebras)."""
import math
import numpy as np
import skia
from common import *
from fur import FurRegion, two_bone
from scene import OWL_LAYER, F_MID, lin, rad
import opossum

# ------------------------------------------------------------------ búho (de frente)
C_OWL = np.array([[30, 22, 18], [78, 58, 42], [140, 108, 76], [204, 178, 136], [238, 224, 194]], float)


def _p_owl(t):
    t = np.asarray(t, float)
    return 36 * np.sqrt(np.clip(1 - (2 * t - 0.85) ** 2, 0.02, 1)) + 4


def _p_head(t):
    t = np.asarray(t, float)
    return 33 * np.sqrt(np.clip(1 - (2 * t - 1) ** 2, 0.03, 1)) + 2


OWL_BODY = FurRegion(41, 2600, _p_owl, (9, 17), (1.0, 1.8), C_OWL, gk=0.15, curl=0.2, edge=0.3, rest_down=(1, 0), flex=0.6)
OWL_HEAD = FurRegion(42, 1700, _p_head, (6, 12), (0.9, 1.5), C_OWL, gk=0.1, curl=0.2, edge=0.3, rest_down=(1, 0), flex=0.5)
OWL_BODY.set_rest((0, -40), (0, 60))
OWL_HEAD.set_rest((0, -84), (0, -22))


def owl(canvas, t, cam):
    x = OWL_LAYER[0] - F_MID * cam
    y = OWL_LAYER[1] + 4
    wx = float(wind_x(x, t))
    wind = (wx * 0.6, 0)
    sway = 1.0 * math.sin(t * 0.8)
    soft_ellipse(canvas, x, y + 40, 30, 6, col(10, 10, 6, 120), 5)
    A, B = (x + sway * .3, y - 44), (x, y + 38)
    OWL_BODY.fill(canvas, A, B, 1.0, col(120, 92, 66), col(56, 42, 30), 0.85)
    OWL_BODY.render(canvas, A, B, 1.0, wind, (0, 0), t, brightness=0.95)
    r = np.random.default_rng(4)
    for i in range(26):                      # barras del pecho
        xx = x + r.uniform(-22, 22); yy = y - 10 + r.uniform(-14, 40)
        canvas.drawLine(xx, yy, xx + r.normal(0, 1), yy + r.uniform(5, 11), skia.Paint(AntiAlias=True, StrokeWidth=1.8, Color=col(60, 42, 30, 170)))
    # mirada: hacia la zarigüeya, luego hacia la roca cuando cae la piedrita, luego otra vez
    look = -0.6 + 1.5 * smooth(t, 3.35, 3.7) - 1.5 * smooth(t, 5.4, 5.9) + 0.5 * smooth(t, 8.2, 8.5)
    hx, hy = x + sway * .5 + look * 2.0, y - 52
    HA, HB = (hx, hy - 36), (hx, hy + 24)
    OWL_HEAD.fill(canvas, HA, HB, 1.0, col(150, 120, 90), col(80, 60, 44), 0.85)
    OWL_HEAD.render(canvas, HA, HB, 1.0, wind, (0, 0), t, brightness=1.0)
    # mechones de las orejas
    for side in (-1, 1):
        tp = skia.Path()
        tp.moveTo(hx + side * 16, hy - 24); tp.quadTo(hx + side * 22, hy - 36, hx + side * 21 + wx * 2, hy - 42)
        tp.quadTo(hx + side * 14, hy - 32, hx + side * 8, hy - 26); tp.close()
        canvas.drawPath(tp, skia.Paint(AntiAlias=True, Color=col(96, 72, 52)))
    # disco facial: dos lóbulos claros con borde oscuro
    cxs = hx + look * 2.5
    for side in (-1, 1):
        dp = skia.Paint(AntiAlias=True)
        dp.setShader(rad(cxs + side * 11, hy - 2, 20, [col(222, 204, 172), col(184, 156, 118), col(130, 102, 74)], [0, .65, 1]))
        canvas.drawOval(skia.Rect(cxs + side * 11 - 15, hy - 17, cxs + side * 11 + 15, hy + 16), dp)
        canvas.drawOval(skia.Rect(cxs + side * 11 - 15, hy - 17, cxs + side * 11 + 15, hy + 16), skia.Paint(
            AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=1.6, Color=col(86, 62, 44, 190)))
    # ojos pequeños: aro oscuro + iris + brillo (parpadea)
    blink = 1 - 0.95 * (math.exp(-((t - 2.4) / 0.06) ** 2) + math.exp(-((t - 7.1) / 0.06) ** 2) + math.exp(-((t - 5.7) / 0.06) ** 2))
    for side in (-1, 1):
        ex, ey = cxs + side * 11 + look * 1.5, hy - 2
        canvas.drawOval(skia.Rect(ex - 6.0, ey - 6.0 * blink - .5, ex + 6.0, ey + 6.0 * blink + .5), skia.Paint(AntiAlias=True, Color=col(38, 26, 20, 235)))
        ep = skia.Paint(AntiAlias=True)
        ep.setShader(rad(ex - 1.2, ey - 1.8, 7, [col(86, 62, 44), col(10, 6, 6)], [0, 1]))
        canvas.drawOval(skia.Rect(ex - 4.8, ey - 4.8 * blink, ex + 4.8, ey + 4.8 * blink), ep)
        if blink > .4:
            canvas.drawCircle(ex - 1.8, ey - 1.8, 1.5, skia.Paint(AntiAlias=True, Color=col(255, 255, 255, 240)))
    # pico ganchudo, bien visible
    bx, by = cxs + look * 1.2, hy + 1
    bk = skia.Path()
    bk.moveTo(bx - 6.5, by - 3); bk.quadTo(bx - 7, by + 8, bx, by + 17); bk.quadTo(bx + 7, by + 8, bx + 6.5, by - 3)
    bk.quadTo(bx, by - 7, bx - 6.5, by - 3); bk.close()
    bp = skia.Paint(AntiAlias=True)
    bp.setShader(lin(bx - 7, by - 6, bx + 7, by + 16, [col(248, 214, 110), col(214, 160, 56), col(138, 98, 36)], [0, .55, 1]))
    canvas.drawPath(bk, bp)
    canvas.drawPath(bk, skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=1.0, Color=col(90, 60, 24, 200)))
    canvas.drawLine(bx, by - 3, bx, by + 13, skia.Paint(AntiAlias=True, StrokeWidth=0.8, Color=col(80, 52, 20, 190)))
    canvas.drawCircle(bx - 2.4, by - 1.6, 1.2, skia.Paint(AntiAlias=True, Color=col(255, 250, 220, 220)))
    for side in (-1, 1):                     # garras sobre la rama
        for k in range(3):
            canvas.drawLine(x + side * 12 + k * 3 * side, y + 38, x + side * 14 + k * 4 * side, y + 47, skia.Paint(AntiAlias=True, StrokeWidth=2.4, Color=col(46, 36, 28)))


# ------------------------------------------------------------------ mapache
C_RAC = np.array([[18, 16, 16], [54, 50, 48], [104, 98, 90], [168, 158, 142], [216, 208, 192]], float)


def _p_t(t):
    t = np.asarray(t, float)
    return 36 * np.sqrt(np.clip(1 - (2 * t - 1) ** 2, 0.02, 1)) ** 0.9 + 4


def _p_h(t):
    t = np.asarray(t, float)
    return 4 + 24 * t ** 0.85


def _p_l(t): return 12 - 3 * np.asarray(t, float)
def _p_tail(t): return 15 - 4 * np.asarray(t, float)


RC_T = FurRegion(51, 3400, _p_t, (14, 26), (1.2, 2.2), C_RAC, gk=0.8, edge=0.3, rest_down=(0, 1))
RC_H = FurRegion(52, 1500, _p_h, (6, 12), (1.0, 1.7), C_RAC, gk=0.4, edge=0.3, rest_down=(0, 1), flex=0.6)
RC_TAIL = FurRegion(53, 2400, _p_tail, (14, 24), (1.2, 2.2), C_RAC, gk=0.3, edge=0.3, rest_down=(0, 1))
RC_L = {k: (FurRegion(60 + i, 380, _p_l, (8, 15), (1.1, 1.9), C_RAC, gk=0.1, rest_down=(1, 0)),
            FurRegion(70 + i, 260, _p_l, (6, 11), (1.0, 1.6), C_RAC, gk=0.1, rest_down=(1, 0))) for i, k in enumerate('abcd')}
RC_T.set_rest((76, 0), (-76, 0)); RC_H.set_rest((66, 0), (0, 0)); RC_TAIL.set_rest((0, 0), (-80, 20))
for a_, b_ in RC_L.values():
    a_.set_rest((0, 0), (0, 30)); b_.set_rest((0, 0), (0, 30))

RAC_T0, RAC_X0, RAC_XS = 2.9, 1400.0, 990.0
RAC_Y = 506.0


def rac_state(t):
    """(x, facing(-1 izq / +1 der), distancia recorrida, caminando 0..1)."""
    D = RAC_X0 - RAC_XS
    a = smooth((t - RAC_T0) / 1.7)
    b = smooth((t - 6.6) / 1.8)
    x = RAC_X0 - D * a + D * b
    dist = D * a + D * b
    v = abs(D * (smooth((t + .02 - RAC_T0) / 1.7) - smooth((t - .02 - RAC_T0) / 1.7)) / .04
            + D * (smooth((t + .02 - 6.6) / 1.8) - smooth((t - .02 - 6.6) / 1.8)) / .04)
    return x, (-1 if t < 6.6 else 1), dist, float(np.clip(v / 60, 0, 1))


def raccoon(canvas, t, cam):
    if t < RAC_T0 - 0.3 or t > 8.6:
        return
    sc = 0.62
    x, face, dist, m = rac_state(t)
    x -= (cam - opossum.cam_at(10.0)) * 0.8
    ph = dist / 62.0
    wx = float(wind_x(x, t)) * 0.9 * (-face)
    wind = (wx, 0)
    canvas.save()
    if face < 0:
        canvas.translate(x, 0); canvas.scale(-1, 1); canvas.translate(-x, 0)
    soft_ellipse(canvas, x, RAC_Y + 4, 85 * sc, 8, col(8, 10, 6, 110), 6)
    bob = 2.0 * math.sin(2 * math.pi * 2 * ph)
    root = np.array([x, RAC_Y - 62 * sc + bob])
    T = lambda p: root + np.array(p, float) * sc

    def foot(hx, off):
        p = (ph + off) % 1.0
        if p < 0.6:
            o = 40 * (0.5 - p / 0.6) * m; lift = 0
        else:
            q = (p - 0.6) / 0.4; o = (-20 + 40 * q * q * (3 - 2 * q)) * m; lift = 14 * m * math.sin(math.pi * q)
        return np.array([hx + o * sc * 0.5 + 6 * sc, RAC_Y - lift * sc])

    # cola anillada
    ta, tb = T((-70, -8)), T((-70 - 82, 16 + 6 * math.sin(t * 2.2)))
    ringu = (tb - ta) / np.linalg.norm(tb - ta)
    def ring_tint(base):
        d = (base - ta) @ ringu / sc
        m = ((np.floor(d / 13.0) % 2) == 0) * 0.85
        m = np.where(d > 74, 0.95, m)
        return m, np.array([22, 20, 20.0])
    RC_TAIL.fill(canvas, ta, tb, sc, col(150, 140, 124), col(70, 64, 58), 0.85)
    RC_TAIL.render(canvas, ta, tb, sc, wind, (0, 0), t, tint=ring_tint, brightness=0.9)
    sh_a, sh_b = T((60, 24)), T((-58, 26))
    bends = {'a': -1, 'b': +1, 'c': -1, 'd': +1}
    legs = {'a': (sh_a + np.array([-6, 0]), foot(x + 60 * sc, 0.5), 'far'), 'b': (sh_b + np.array([-8, 0]), foot(x - 58 * sc, 0.0), 'far')}
    for k in 'ab':
        h_, f_, _ = legs[k]
        kn, ft = two_bone(h_, f_, 30 * sc, 32 * sc, bends[k])
        RC_L[k][0].render(canvas, h_, kn, sc, wind, (0, 0), t, brightness=0.62)
        RC_L[k][1].render(canvas, kn, ft, sc, wind, (0, 0), t, brightness=0.62)
    A, B = T((78, -2)), T((-78, 4))
    RC_T.fill(canvas, A, B, sc, col(130, 122, 110), col(52, 48, 44), 0.9)
    RC_T.render(canvas, A, B, sc, wind, (0, 0), t, brightness=0.88)
    for k, hx, off in (('c', sh_a, 0.0), ('d', sh_b, 0.5)):
        fx = foot(hx[0] + 2, off)
        kn, ft = two_bone(hx, fx, 30 * sc, 32 * sc, bends[k])
        RC_L[k][0].render(canvas, hx, kn, sc, wind, (0, 0), t, brightness=0.92)
        RC_L[k][1].render(canvas, kn, ft, sc, wind, (0, 0), t, brightness=0.92)
    # cabeza con antifaz
    sniff = (0.30 + 0.08 * math.sin(t * 9)) * smooth(t, 4.5, 4.9) * (1 - smooth(t, 6.2, 6.6))
    neck = T((72, -12))
    hang = 0.28 + 0.1 * math.sin(2 * math.pi * 2 * ph) + sniff
    u = np.array([math.cos(hang), math.sin(hang)])
    upv = np.array([u[1], -u[0]])
    nose = neck + u * 66 * sc
    eye = nose - u * 36 * sc + upv * 6 * sc
    def mask_tint(base):
        d = base - eye
        band = np.exp(-((d @ upv) / (7 * sc)) ** 2) * (np.abs(d @ u) < 32 * sc)
        dn = np.linalg.norm(base - nose, axis=1)
        m = np.maximum(band * 0.95, np.clip(1 - dn / (9 * sc), 0, 1))
        return m, np.array([22, 20, 20.0])
    RC_H.fill(canvas, nose, neck - u * 8 * sc, sc, col(170, 160, 146), col(82, 76, 68), 0.88)
    RC_H.render(canvas, nose, neck - u * 8 * sc, sc, wind, (0, 0), t, tint=mask_tint, brightness=0.95)
    for dx in (-12, 2):                       # orejas
        ec = neck + upv * 22 * sc + u * dx * sc
        canvas.drawOval(skia.Rect(ec[0] - 7 * sc, ec[1] - 9 * sc, ec[0] + 7 * sc, ec[1] + 9 * sc), skia.Paint(AntiAlias=True, Color=col(52, 48, 46)))
        canvas.drawOval(skia.Rect(ec[0] - 4 * sc, ec[1] - 5 * sc, ec[0] + 4 * sc, ec[1] + 6 * sc), skia.Paint(AntiAlias=True, Color=col(196, 170, 160)))
    canvas.drawCircle(nose[0], nose[1], 3.4 * sc, skia.Paint(AntiAlias=True, Color=col(14, 12, 12)))
    canvas.drawCircle(eye[0], eye[1], 2.6, skia.Paint(AntiAlias=True, Color=col(6, 4, 4)))
    canvas.drawCircle(eye[0] - 0.8, eye[1] - 0.9, 0.9, skia.Paint(AntiAlias=True, Color=col(255, 255, 255, 230)))
    canvas.restore()
```

### `render/fx.py`

```python
"""Efectos físicos deterministas (función pura del tiempo): polvo, tierra, hojas, piedrita, insectos, luciérnagas."""
import math
import numpy as np
import skia
from common import *
from scene import draw_leaf, lin, rad
import opossum

CAM_FINAL = opossum.cam_at(10.0)


def light_shafts(canvas, t):
    for i in range(6):
        x = 120 + i * 230 + 30 * math.sin(t * 0.3 + i)
        w = 55 + 25 * math.sin(i * 1.7)
        a = 26 + 12 * math.sin(t * 0.7 + i * 2.1)
        p = skia.Path()
        p.moveTo(x, -20); p.lineTo(x + w, -20); p.lineTo(x + w * 2.4 - 330, H); p.lineTo(x - 330, H); p.close()
        pt = blur_paint(14, Color=col(255, 232, 160, int(a)))
        pt.setBlendMode(skia.BlendMode.kScreen)
        canvas.drawPath(p, pt)


def dust_air(canvas, t):
    """Motas y polvo flotando, arrastrados por el viento (posición cerrada = x0 - k*∫viento)."""
    r = np.random.default_rng(77)
    n = 110
    x0, y0 = r.uniform(0, 1500, n), r.uniform(200, 700, n)
    sz, ph, al = r.uniform(1.5, 5.5, n), r.uniform(0, 6.28, n), r.uniform(40, 150, n)
    for i in range(n):
        x = (x0[i] - 180 * float(wint(t)) * (0.5 + sz[i] / 8)) % 1500 - 100
        y = y0[i] + 9 * math.sin(t * 1.3 + ph[i]) - 20 * float(gust(t - x / 900)) * sz[i] / 5
        a = al[i] * (0.6 + 0.4 * math.sin(t * 2 + ph[i]))
        pt = blur_paint(sz[i] * 0.55, Color=col(255, 236, 190, int(a)))
        canvas.drawCircle(x, y, sz[i], pt)


def ground_dust(canvas, t):
    """Tierra y granos que el viento arrastra a ras de suelo; con las ráfagas forma nubes bajas."""
    r = np.random.default_rng(31)
    n = 90
    x0, y0 = r.uniform(0, 1500, n), r.uniform(470, 700, n)
    sz, ph = r.uniform(1.2, 3.4, n), r.uniform(0, 6.28, n)
    w2 = float(wint2(t))
    for i in range(n):
        x = (x0[i] - 120 * w2 * (0.7 + sz[i] / 6)) % 1500 - 100
        g = float(gust(t - x / 900))
        hop = abs(math.sin(t * 9 + ph[i] * 3)) * (4 + 16 * max(g - 0.6, 0)) * (sz[i] / 2)
        k = 0.4 + 0.6 * (y0[i] - 470) / 230
        canvas.drawCircle(x, y0[i] - hop, sz[i] * k * 1.1, skia.Paint(AntiAlias=True, Color=col(118, 92, 58, 210)))
    for tc, a in [(1.35, 70), (3.15, 40), (5.65, 70), (8.3, 130)]:     # nubes bajas de polvo
        e = math.exp(-((t - tc) / 0.9) ** 2)
        if e < 0.02:
            continue
        for k in range(7):
            x = (900 - 240 * (t - tc + 1.2) * 1.0 + k * 150) % 1500 - 100
            y = 640 - 40 * k % 120 + 10 * math.sin(t + k)
            pt = blur_paint(26, Color=col(204, 170, 112, int(a * e)))
            canvas.drawOval(skia.Rect(x - 120, y - 22, x + 120, y + 22), pt)


def falling_leaves(canvas, t, front=False):
    r = np.random.default_rng(55 if not front else 56)
    n = 6 if front else 11
    for i in range(n):
        tb = -3 + i * (13.5 / n) + r.uniform(-.4, .4)
        dur = r.uniform(4.5, 7.5)
        if not (tb <= t <= tb + dur):
            continue
        f = (t - tb) / dur
        x0 = r.uniform(300, 1400)
        k = 2.4 if front else r.uniform(0.7, 1.2)
        x = x0 - 150 * (float(wint(t)) - float(wint(tb))) * 1.1 + 40 * math.sin(f * 9 + i)
        y = -30 + f * 790
        ang = f * r.uniform(6, 14) * (1 if i % 2 else -1) + i
        flip = math.cos(f * r.uniform(12, 20) + i)
        draw_leaf(canvas, x, y, (7 if not front else 13) * k, ang, i, flip=flip if abs(flip) > .15 else .15,
                  shadow=False, sigma=5 if front else 0.0)


# ------------------------------------------------------------------ piedrita que cae de la saliente
def _pebble_state(t, x0, y0, tb, gy, g=880.0):
    """(x,y,rot,evento) de una piedrita en caída libre con 2 rebotes."""
    if t < tb:
        return None
    tt = t - tb
    vx = -22.0
    h = gy - y0
    t1 = math.sqrt(2 * h / g)
    if tt <= t1:
        return x0 + vx * tt, y0 + 0.5 * g * tt * tt, tt * 5, 'fall'
    v1 = g * t1 * 0.38
    t2 = 2 * v1 / g
    xb = x0 + vx * t1
    if tt <= t1 + t2:
        s = tt - t1
        return xb + 40 * s, gy - (v1 * s - 0.5 * g * s * s), tt * 5, 'b1'
    v2 = v1 * 0.45
    t3 = 2 * v2 / g
    xb2 = xb + 40 * t2
    if tt <= t1 + t2 + t3:
        s = tt - t1 - t2
        return xb2 + 30 * s, gy - (v2 * s - 0.5 * g * s * s), tt * 5, 'b2'
    xb3 = xb2 + 30 * t3
    roll = min(tt - t1 - t2 - t3, 0.5)
    return xb3 + 22 * roll - 22 * roll * roll, gy, tt * 5, 'roll'


PEBBLE_TB, PEBBLE_GY = 3.55, 524


def pebble(canvas, t, cam):
    rx = 1150 - 0.45 * cam - 25
    ry = 300 + 4
    # polvillo suelto en la saliente antes de caer
    if PEBBLE_TB - 0.45 < t < PEBBLE_TB + 0.5:
        r = np.random.default_rng(8)
        for i in range(10):
            k = (t - (PEBBLE_TB - 0.45)) * 0.9
            a = max(0, 190 * (1 - k))
            canvas.drawCircle(rx + r.normal(0, 8) - 10 * k, ry + 6 + 70 * k * r.uniform(.4, 1) * k, r.uniform(1, 2.6),
                              skia.Paint(AntiAlias=True, Color=col(150, 130, 100, int(a))))
    st = _pebble_state(t, rx, ry, PEBBLE_TB, PEBBLE_GY)
    if st is None:
        return
    x, y, rt, ev = st
    r_ = 8.5
    soft_ellipse(canvas, x + 5, PEBBLE_GY + 7, 11, 3.4, col(8, 8, 4, 130), 2.5)
    canvas.save()
    canvas.translate(x, y); canvas.rotate(math.degrees(rt))
    path = skia.Path()
    for k in range(9):
        a = k / 9 * 6.28
        rr = r_ * (0.85 + 0.25 * math.sin(k * 2.3))
        (path.moveTo if k == 0 else path.lineTo)(math.cos(a) * rr * 1.1, math.sin(a) * rr * .85)
    path.close()
    pt = skia.Paint(AntiAlias=True)
    pt.setShader(rad(-3, -4, 14, [col(206, 196, 172), col(114, 106, 92), col(50, 46, 40)], [0, .55, 1]))
    canvas.drawPath(path, pt)
    canvas.restore()
    # polvareda de cada impacto
    for tcol, nm in ((PEBBLE_TB + math.sqrt(2 * (PEBBLE_GY - ry) / 880.0), 1.0),):
        for kk, mult in enumerate((1.0, 0.55, 0.3)):
            td = tcol + [0, 0.5, 0.82][kk] * 0
        pass
    t_hit = PEBBLE_TB + math.sqrt(2 * (PEBBLE_GY - ry) / 880.0)
    if 0 <= t - t_hit < 1.4:
        f = (t - t_hit) / 1.4
        xh = rx - 22 * (t_hit - PEBBLE_TB)
        for k in range(9):
            sp = (k - 4) * 12
            soft = blur_paint(6 + 10 * f, Color=col(176, 146, 100, int(150 * (1 - f))))
            canvas.drawCircle(xh + sp * (0.4 + f * 1.6), PEBBLE_GY - 6 - 22 * f * (1 - abs(k - 4) / 5), 6 + 16 * f, soft)
        for k in range(8):               # terroncitos
            a = -0.5 - k * 0.3
            v = 60 + 22 * k
            tt = t - t_hit
            canvas.drawCircle(xh + math.cos(a) * v * tt * (1 if k % 2 else -1), PEBBLE_GY - 4 - (math.sin(-a) * 200 * tt - 440 * tt * tt),
                              1.6, skia.Paint(AntiAlias=True, Color=col(96, 72, 44, int(255 * (1 - f)))))


# ------------------------------------------------------------------ insectos que salen del suelo
def mound(canvas, x, y, k, sz=1.0):
    if k <= 0:
        return
    k = min(k, 1)
    canvas.drawOval(skia.Rect(x - 30 * sz, y - 4, x + 34 * sz, y + 9), blur_paint(4, Color=col(6, 6, 2, 150)))
    p = skia.Path()
    p.moveTo(x - 28 * sz, y); p.quadTo(x, y - 24 * sz * k, x + 30 * sz, y); p.close()
    g = skia.Paint(AntiAlias=True); g.setShader(lin(0, y - 24, 0, y, [col(122, 92, 56), col(70, 50, 30)]))
    canvas.drawPath(p, g)
    r = np.random.default_rng(int(x))
    for i in range(14):
        canvas.drawCircle(x + r.uniform(-24, 24) * sz, y - r.uniform(0, 16) * k, r.uniform(1, 2.4), skia.Paint(AntiAlias=True, Color=col(148, 116, 74)))


def beetle(canvas, x, y, ang, t, sz=1.0, bright=1.0):
    canvas.save(); canvas.translate(x, y); canvas.rotate(math.degrees(ang)); canvas.scale(sz, sz)
    canvas.drawOval(skia.Rect(-14, 6, 16, 12), blur_paint(2.5, Color=col(6, 6, 2, 160)))
    for i in range(3):                           # patas
        for side in (-1, 1):
            w = math.sin(t * 22 + i * 2.1 + (1 if side > 0 else 0) * math.pi)
            p = skia.Path(); p.moveTo(-4 + i * 5, side * 3); p.lineTo(-6 + i * 6 + 5 * w, side * 9 + 2 * w); p.lineTo(-8 + i * 6 + 9 * w, side * 11)
            canvas.drawPath(p, skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=1.1, Color=col(20, 18, 14)))
    body = skia.Paint(AntiAlias=True)
    body.setShader(rad(-3, -5, 20, [col(110, 150, 120), col(24, 44, 40), col(8, 12, 12)], [0, .5, 1]))
    canvas.drawOval(skia.Rect(-13, -8, 13, 8), body)
    canvas.drawLine(-12, 0, 12, 0, skia.Paint(AntiAlias=True, StrokeWidth=0.8, Color=col(0, 0, 0, 170)))
    canvas.drawOval(skia.Rect(-8, -6, 4, -2), skia.Paint(AntiAlias=True, Color=col(230, 255, 240, 140)))
    canvas.drawOval(skia.Rect(11, -4.5, 19, 4.5), skia.Paint(AntiAlias=True, Color=col(16, 22, 20)))
    for side in (-1, 1):
        canvas.drawLine(17, side * 2, 24, side * 6 + 2 * math.sin(t * 9), skia.Paint(AntiAlias=True, StrokeWidth=0.9, Color=col(20, 20, 16)))
    canvas.restore()


def worm(canvas, x, y, k, t):
    """Lombriz que sale de un montículo, ondulando."""
    if k <= 0.01:
        return
    n = 22
    pts = []
    L = 62 * min(k, 1)
    for i in range(n + 1):
        f = i / n
        yy = y - f * L * 0.9 + 5 * math.sin(t * 5 + f * 7) * f
        xx = x + 20 * math.sin(f * 3.2 + t * 2.8) * f * min(k, 1) + 16 * f * f
        pts.append((xx, yy))
    path = skia.Path()
    path.moveTo(*pts[0])
    for p in pts[1:]:
        path.lineTo(*p)
    canvas.drawPath(path, skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=8.2, StrokeCap=skia.Paint.kRound_Cap,
                                     Color=col(150, 82, 78)))
    canvas.drawPath(path, skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=5.4, StrokeCap=skia.Paint.kRound_Cap,
                                     Color=col(218, 138, 128)))
    hl = skia.Path(); hl.moveTo(pts[0][0] - 1.4, pts[0][1])
    for p in pts[1:]:
        hl.lineTo(p[0] - 1.6, p[1])
    canvas.drawPath(hl, skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=1.4, Color=col(255, 214, 200, 170)))
    for i in range(2, n, 2):
        canvas.drawCircle(pts[i][0], pts[i][1], 3.6, skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=0.8, Color=col(150, 80, 76, 160)))


def insects(canvas, t, cam):
    ds = cam - CAM_FINAL                        # cámara casi fija tras 3.5 s
    bx, by = 960 - ds, 650
    k = smooth(t, 4.9, 5.4) * (1 - smooth(t, 9.2, 9.7))
    mound(canvas, bx, by, k, 1.0)
    if t > 5.2:
        f = (t - 5.2)
        px = bx - 8 - 38 * f if f < 3.8 else bx - 8 - 38 * 3.8
        py = by - 8 + 8 * smooth(f, 0, 0.6) + 3 * math.sin(f * 3)
        beetle(canvas, px, py, math.pi + 0.08 * math.sin(f * 4), t, 1.25)
    wx, wy = 300 - ds, 662
    k2 = smooth(t, 6.0, 6.8) * (1 - smooth(t, 8.6, 9.3))
    mound(canvas, wx, wy, smooth(t, 5.9, 6.3) * (1 - smooth(t, 9.0, 9.6)), 1.0)
    worm(canvas, wx, wy - 6, k2, t)


def fireflies(canvas, t):
    r = np.random.default_rng(12)
    for i in range(26):
        x0, y0 = r.uniform(60, 1250), r.uniform(150, 560)
        ph = r.uniform(0, 6.28)
        x = x0 + 40 * math.sin(t * 0.6 + ph) + 30 * float(wint(t)) * -0.4
        y = y0 + 26 * math.sin(t * 0.9 + ph * 2)
        a = max(0.0, math.sin(t * 2.6 + ph)) ** 2
        if a < 0.03:
            continue
        for rr, aa in ((16, 40), (7, 90), (2.4, 255)):
            pt = blur_paint(rr * .5, Color=col(255, 242, 150, int(aa * a)))
            pt.setBlendMode(skia.BlendMode.kPlus)
            canvas.drawCircle(x, y, rr, pt)


# ------------------------------------------------------------------ postproceso
def post(arr, t, seed=0):
    """Bloom suave + viñeta + corrección de color cálida + grano (numpy/PIL)."""
    from PIL import Image, ImageFilter
    img = arr[:, :, :3].astype(np.float32) / 255.0
    pil = Image.fromarray(arr[:, :, :3]).resize((img.shape[1] // 4, img.shape[0] // 4), Image.BILINEAR)
    pil = pil.filter(ImageFilter.GaussianBlur(5))
    bl = np.asarray(pil.resize((img.shape[1], img.shape[0]), Image.BILINEAR), dtype=np.float32) / 255.0
    bright = np.clip(bl - 0.55, 0, 1)
    img = img + bright * np.array([1.0, 0.85, 0.55]) * 0.55
    h, w = img.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    d = np.sqrt(((xx - w / 2) / (w / 2)) ** 2 + ((yy - h * 0.52) / (h / 2)) ** 2)
    vig = 1 - 0.38 * np.clip(d - 0.55, 0, 1.2) ** 1.6
    img = img * vig[:, :, None]
    # curva suave + tono cálido en luces y azulado en sombras
    img = np.clip(img, 0, 1.2)
    lum = img.mean(2, keepdims=True)
    img = img * (1 + 0.06 * (lum - 0.5)) + (np.array([0.02, 0.0, -0.02]) * lum) + np.array([-0.012, 0.0, 0.02]) * (1 - lum)
    img = img * 0.98
    rng = np.random.default_rng(seed)
    img = img + rng.normal(0, 0.012, img.shape[:2])[:, :, None]
    return (np.clip(img, 0, 1) * 255).astype(np.uint8)
```

### `render/main.py`

```python
"""Renderiza la animación de 10 s (300 fotogramas @30fps, 1920x1080) frame por frame por código.

Uso:
    python main.py --out /ruta/frames                 # todos los frames
    python main.py --out /ruta/frames --only 30 90    # solo algunos
    python main.py --encode /ruta/frames salida.mp4   # frames -> mp4 (ffmpeg)
"""
import argparse
import os
import subprocess
import sys
from multiprocessing import Pool

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import skia
from PIL import Image

from common import *
import scene, opossum, fx, fauna


def render_frame(i):
    t = i / FPS
    cam = opossum.cam_at(t)
    L = scene.layers()
    surf = skia.Surface(int(W * SC), int(H * SC))
    c = surf.getCanvas()
    c.scale(SC, SC)
    z = 1.0 + 0.04 * t / DUR                     # empuje suave de cámara (dolly)
    c.translate(W * 0.5, H * 0.62); c.scale(z, z); c.translate(-W * 0.5, -H * 0.62)
    scene.blit(c, L['far'], -scene.F_FAR * cam)
    scene.blit(c, L['mid2'], -scene.F_MID2 * cam)
    scene.blit(c, L['mid'], -scene.F_MID * cam)
    fauna.owl(c, t, cam)
    scene.fog_bands(c, t, cam)
    scene.blit(c, L['gnd'], -scene.F_GND * cam)
    scene.draw_ferns(c, t, cam)
    scene.draw_grass(c, t, cam, front=False)
    fauna.raccoon(c, t, cam)
    fx.pebble(c, t, cam)
    fx.ground_dust(c, t)
    opossum.render(c, t)
    fx.insects(c, t, cam)
    scene.draw_grass(c, t, cam, front=True)
    fx.falling_leaves(c, t)
    scene.blit(c, L['fg'], -scene.F_FG * cam)
    fx.falling_leaves(c, t, front=True)
    fx.light_shafts(c, t)
    fx.fireflies(c, t)
    fx.dust_air(c, t)
    arr = surf.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType)
    out = fx.post(arr, t, seed=i)
    return i, out


def _work(args):
    i, outdir = args
    i, out = render_frame(i)
    Image.fromarray(out).save(os.path.join(outdir, f'f_{i:04d}.png'), compress_level=1)
    return i


def encode(frames_dir, mp4):
    cmd = ['ffmpeg', '-y', '-framerate', str(FPS), '-i', os.path.join(frames_dir, 'f_%04d.png'),
           '-c:v', 'libx264', '-preset', 'slow', '-crf', '16', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', mp4]
    subprocess.run(cmd, check=True)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--out')
    ap.add_argument('--only', nargs='*', type=int)
    ap.add_argument('--encode', nargs=2, metavar=('FRAMES_DIR', 'MP4'))
    ap.add_argument('--procs', type=int, default=4)
    a = ap.parse_args()
    if a.encode:
        encode(*a.encode)
        sys.exit()
    os.makedirs(a.out, exist_ok=True)
    idx = a.only if a.only else list(range(int(DUR * FPS)))
    with Pool(a.procs) as pool:
        for n, i in enumerate(pool.imap_unordered(_work, [(i, a.out) for i in idx])):
            if n % 10 == 0:
                print(f'{n + 1}/{len(idx)}', flush=True)
```

### `render/check_overlap.py`

```python
"""Auditoría de superposiciones: dibuja cada actor solo, en una máscara, y reporta cuántos píxeles se solapan.
Uso: python3 check_overlap.py [paso_en_segundos]   (por defecto 0.5)
Superposiciones esperadas/intencionales: ninguna entre actores. Los objetos de escenario pueden pasar delante
solo si es a propósito (troncos de primer plano en los bordes)."""
import sys, os, itertools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, skia
from common import *
import opossum, fauna, fx, scene


def mask(fn, t):
    s = skia.Surface(int(W * SC), int(H * SC))
    c = s.getCanvas(); c.scale(SC, SC)
    fn(c, t)
    a = s.makeImageSnapshot().toarray(colorType=skia.kRGBA_8888_ColorType)[:, :, 3]
    return a > 40


def main(step=0.5):
    bad = 0
    for k in range(int(10 / step) + 1):
        t = min(k * step, 9.99)
        cam = opossum.cam_at(t)
        ms = {'zarigueya': mask(lambda c, t: opossum.render(c, t), t),
              'buho': mask(lambda c, t: fauna.owl(c, t, cam), t),
              'mapache': mask(lambda c, t: fauna.raccoon(c, t, cam), t),
              'insectos': mask(lambda c, t: fx.insects(c, t, cam), t)}
        for (a, ma), (b, mb) in itertools.combinations(ms.items(), 2):
            n = int((ma & mb).sum())
            if n > 200:
                bad += 1
                print(f't={t:4.1f}s  {a} x {b}: {n} px solapados')
    print('SIN SOLAPAMIENTOS' if not bad else f'{bad} solapamientos')


if __name__ == '__main__':
    main(float(sys.argv[1]) if len(sys.argv) > 1 else 0.5)
```


# APÉNDICE B — QUÉ SIGUE
Después de reproducir el resultado y verificarlo, aplicar la sección 10 empezando por (1) volumen del pelaje y (2) cara, y volver a grabar el video.
