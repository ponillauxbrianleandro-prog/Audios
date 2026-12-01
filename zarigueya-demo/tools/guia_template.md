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

<<<CODE common.py>>>
<<<CODE fur.py>>>
<<<CODE opossum.py>>>
<<<CODE scene.py>>>
<<<CODE fauna.py>>>
<<<CODE fx.py>>>
<<<CODE main.py>>>
<<<CODE check_overlap.py>>>

# APÉNDICE B — QUÉ SIGUE
Después de reproducir el resultado y verificarlo, aplicar la sección 10 empezando por (1) volumen del pelaje y (2) cara, y volver a grabar el video.
