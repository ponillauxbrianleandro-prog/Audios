# PROMPT MAESTRO — Animación de un animal dibujada 100 % por código

> Copiá todo lo que está debajo de la línea y pegalo en cualquier chat/agente de código.
> Cambiá solo la sección **[ANIMAL Y ESCENA]** para hacer otro animal (zarigüeya, zorro, manul, etc.).
> Adjuntá también `REFERENCIAS.md` + la carpeta `referencias/` para que el agente vea el estilo objetivo.

---

## ROL
Sos un artista técnico + programador. Vas a crear una **animación corta de demostración (10 segundos)** de un animal en su hábitat, **dibujada frame por frame con código**. El resultado tiene que parecer un **dibujo artístico con volumen 3D** (profundidad, sombras, luz, dinamismo), **no** un render 3D genérico ni un dibujo plano.

## [ANIMAL Y ESCENA]  ← lo único que cambia entre proyectos
- **Animal protagonista:** zarigüeya (Virginia opossum, *Didelphis virginiana*).
- **Acciones (10 s):** camina → se detiene a olfatear → se sienta y come fruta con las manos → levanta la cabeza ante una ráfaga de viento.
- **Hábitat:** bosque templado de Norteamérica al atardecer (troncos, helechos, hongos, hojarasca, tronco caído, rocas).
- **Fauna del entorno (investigar siempre qué animales conviven con el protagonista):** mapache cruzando al fondo, búho en una rama, conejo; insectos y lombrices que salen del suelo; luciérnagas.
- **Eventos ambientales:** tierra y polvo movidos por el viento, hojas que caen y giran, una piedrita que cae de una saliente alta (rebota y levanta polvo), hierba y helechos que se mecen, insectos que emergen del suelo.

## REGLAS DURAS (no negociables)
1. **PROHIBIDO usar modelos de generación de imágenes** (Stable Diffusion, Local Dream, Midjourney, DALL·E, etc.). Se ven genéricos y feos. Todo se dibuja **por código, frame por frame**.
2. **La calidad tiene que estar en el dibujado desde el inicio.** El boceto por código ya debe parecer un producto final: forma reconocible, anatomía propia del animal, nada de óvalos genéricos pintados "así nomás".
3. **Blender / render pesado son un EXTRA opcional**, no un requisito. Primero se perfecciona el dibujo por código; después, si se quiere, se mejora con Blender/post-proceso. Nada de proyectos que tarden horas en renderizar: el boceto debe verse hermoso por sí solo.
4. Se pueden y se **deben usar herramientas/librerías de GitHub/PyPI** (ver abajo) para dibujar mejor. Verificá siempre la versión vigente antes de instalar.
5. Un solo resultado, lo más cercano posible al realismo de las referencias. **No** entregar "variantes" ni "versión 1/2/3".

## ESTILO VISUAL (objetivo)
- **Pelaje esponjoso y legible**: miles de hebras individuales (no una textura), con capas: subpelo corto y oscuro → pelo medio → pelos guardianes largos con puntas claras. Mechones agrupados (ruido de "clumps") para que no se vea alambre peinado.
- **Silueta difusa**: las hebras de contorno sobresalen y salen hacia afuera, el borde nunca es una línea dura.
- **El pelaje reacciona**: al viento (ráfagas que viajan por la escena), a la inercia del movimiento (las puntas se retrasan respecto del cuerpo) y a la respiración. Los bigotes y la cola también.
- **Ojitos chicos, negros, húmedos**, con brillo especular y aro oscuro alrededor; nariz brillante, hocico expresivo.
- **Rasgos propios del animal siempre reconocibles** (zarigüeya: hocico largo y puntiagudo, cara blanca, orejas oscuras sin pelo, cola prensil rosada escamosa, patas rosadas con dedos, cuerpo robusto gris con pelos blancos).
- **Volumen en todo** (animales, objetos, estructuras, plantas): luz clave cálida arriba-izquierda, luz de contorno (rim light), oclusión ambiental en las zonas bajas, sombras proyectadas/de contacto, bruma atmosférica por capas, profundidad de campo (fondo desenfocado, primer plano desenfocado).
- Color: paleta natural cálida (dorados, verdes oliva, tierra), contraste suave, bloom leve, viñeta, grano fino de película.

## ARQUITECTURA TÉCNICA RECOMENDADA
- **Lenguaje:** Python 3.
- **Motor de dibujo 2D vectorial/rasterizado:** `skia-python` (Skia: gradientes, blur, sombras, antialiasing, path ops). Alternativa: `pycairo`. En Linux headless puede faltar `libegl1` (`apt-get install libegl1`).
- **Simulación/vectorización:** `numpy` (todas las hebras se calculan vectorizadas por frame). `opensimplex` o ruido propio para viento y mechones.
- **Pelaje:** "regiones de pelaje" definidas por un eje A→B + perfil de ancho (torso, cabeza, patas, cola). Cada hebra = trazo cónico (path con 2 curvas cuadráticas) con color por iluminación, punta más clara, curvatura y reacción a viento/inercia. Se dibuja primero un relleno de silueta oscuro (subpelo) y encima las hebras.
- **Rig 2.5D:** esqueleto simple con IK de 2 huesos para las patas, ciclo de marcha por fase, pivote en la cadera para posturas (caminar / sentarse), "look-at" de la cabeza hacia la comida.
- **Todo es función pura del tiempo `t`** (sin estado entre frames): partículas, hojas, piedrita (balística con rebotes), viento integrado en forma cerrada. Así se puede renderizar cualquier frame suelto y en paralelo (`multiprocessing`).
- **Capas con parallax** pre-renderizadas (fondo lejano, medio, suelo) + elementos dinámicos por frame (pasto, helechos, fauna, efectos).
- **Post-proceso en numpy/Pillow:** bloom, viñeta, gradación de color, grano.
- **Salida:** 1920×1080, 30 fps, 300 frames → `ffmpeg -c:v libx264 -crf 16 -pix_fmt yuv420p`.
- **Opcional (después):** Blender (`bpy` como módulo o modo headless) para una pasada de mejora (iluminación, profundidad de campo real, pelo con partículas) — solo si todo lo anterior ya se ve excelente.

### Herramientas que sirven (verificar versión actual antes de usar)
| Herramienta | Para qué | Estado en el proyecto de ejemplo |
|---|---|---|
| `skia-python` (kyamagu/skia-python) | motor de dibujo principal | usado (v144) |
| `numpy`, `Pillow` | simulación, post-proceso | usados |
| `opensimplex` | ruido de viento/mechones | instalado; se usó ruido propio vectorizado |
| `ffmpeg` | codificar video | usado |
| `pycairo` / `cairocffi` | alternativa a Skia | no usado |
| `taichi` (taichi-dev/taichi) | simulación de partículas/pelo en GPU/CPU si se necesita más densidad | no usado, candidato |
| Blender + `bpy` | mejora final opcional (luz, DoF, hair particles) | no usado (no instalado) |

## FLUJO DE TRABAJO
1. **Investigar** el animal y su hábitat (anatomía, proporciones, colores, qué animales y plantas lo rodean, qué come). Mirar las imágenes de referencia.
2. **Plan corto** (guion de 10 s por segundos, lista de capas, lista de eventos).
3. **Prototipar un solo frame** del animal sobre fondo liso hasta que sea inconfundible. Iterar viendo la imagen (no avanzar con un animal genérico).
4. Construir el entorno por capas y la fauna del fondo.
5. Añadir efectos físicos (viento, polvo, hojas, piedrita, insectos).
6. Renderizar 4–5 frames clave (0 s, 3 s, 5 s, 8 s) y compararlos con las referencias; corregir.
7. Renderizar los 300 frames en paralelo, codificar el MP4 y verificar con `ffprobe` (10,0 s, 30 fps, 1920×1080).
8. Entregar: video + código + documento de referencias con frames de ejemplo y lista de mejoras pendientes.

## CHECKLIST DE CALIDAD
- [ ] ¿Se reconoce la especie en silueta, sin leer ningún texto?
- [ ] ¿El pelaje se ve esponjoso, con mechones y borde difuso, y se mueve con el viento?
- [ ] ¿Los ojos son chicos, brillantes y expresivos?
- [ ] ¿Hay volumen (luz clave, rim light, oclusión, sombras de contacto)?
- [ ] ¿Hay profundidad (parallax, bruma, desenfoque de fondo y primer plano)?
- [ ] ¿La fauna del fondo corresponde al hábitat real?
- [ ] ¿Los efectos (polvo, hojas, piedrita, insectos) son físicamente creíbles?
- [ ] ¿Se evitó por completo cualquier modelo de generación de imágenes?
- [ ] ¿El código regenera todo con un comando?

## ENTREGABLES
1. `animacion.mp4` (10 s, 1080p, 30 fps).
2. Código fuente (`render/`) con un comando para regenerar todo.
3. `REFERENCIAS.md` con fotos de referencia + fotogramas de la animación + qué mejorar.

## NOTA IMPORTANTE SOBRE LÍMITES REALES
Con dibujo 2D por código se obtiene un look "ilustración con volumen" muy buena, pero no el fotorrealismo de una foto. Si se quiere acercarse más: más hebras y capas de pelo, vista 3/4 en vez de solo perfil, pelaje con mapa de normales, sombras suaves proyectadas por hebra, y una pasada de Blender al final. Decí siempre honestamente qué quedó por debajo de la referencia.
