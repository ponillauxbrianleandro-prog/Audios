# REFERENCIAS VISUALES — estilo, pelaje y qué hay que mejorar

Este documento junta (A) las **fotos de referencia** que pasó el usuario —que son el estándar a alcanzar—,
(B) **fotogramas reales de la animación** hecha por código, y (C) la **lista de mejoras** comparando una cosa con la otra.
Usalo junto con `PROMPT_ESTILO.md`.

---

## A. Referencias del usuario (el objetivo de calidad)

| # | Imagen | Qué copiar |
|---|---|---|
| 1 | ![](referencias/01_gato_esponjoso_blanco.jpg) **Gato esponjoso crema/blanco** (de espaldas, patitas arriba) | **Volumen del pelaje**: la masa de pelo es mucho más ancha que el cuerpo, mechones largos y ondulados que caen por gravedad, puntas que se separan y dejan ver subpelo más oscuro/crema; sombra suave bajo el cuerpo. Los ojitos azules son pequeños dentro de una cara redonda. |
| 2 | ![](referencias/02_leopardo_nieves_cachorro.jpg) **Cachorro de leopardo de las nieves** | **Pelo corto y denso en la cara**: manchas que se funden, pelo que sale radial desde la nariz hacia las mejillas; **ojos con aro oscuro** y reflejo; bigotes cortos; luz fría ambiente con bordes suaves. Perfecto para la cara blanca de la zarigüeya. |
| 3 | ![](referencias/03_manul_patitas.jpg) **Manul con patitas hacia la cámara** | **Almohadillas oscuras con borde de pelo claro**, bigotes largos y finos blancos, pelo de las mejillas en "patillas", cuerpo redondeado por pelo (el cuerpo es una bola de fibras). Ojos pequeños y muy separados. |
| 4 | ![](referencias/04_guepardo_cachorro.jpg) **Cachorro de guepardo** | **Pelusa de cría ("fuzz")**: pelo largo, ralo y desordenado alrededor de la cabeza, **líneas de lágrima** que dan expresión, ojos grandes-marrones con brillo, patas finas con manchas. Muestra cómo el pelo sale en todas direcciones en un cachorro. |
| 5 | ![](referencias/05_caracal_cachorro.jpg) **Caracal cachorro rascándose** | **Pose dinámica** (cabeza ladeada, ojos entrecerrados), orejas con mechón negro, **pelaje liso y brillante** de color uniforme con luz que lo recorre; follaje borroso detrás (profundidad de campo). Referencia de acciones cotidianas animadas. |
| 6 | ![](referencias/06_ornitorrinco_escultura.jpg) **Ornitorrinco peludo** (escultura/obra de arte con firma "yuliyaleonovich 1990" — usar solo como referencia de estilo, con crédito a la artista) | **Textura de pelo corto de felpa** muy suave, ojitos negros brillantes y pequeños, **membranas de las patas** con venas, composición desde arriba con mucha profundidad. Ideal para "lo bien que se ve un animal raro y tierno". |
| 7 | ![](referencias/07_manul_nieve.jpg) **Manul en la nieve** | **El mejor ejemplo de volumen de pelaje**: cuerpo casi esférico, pelo larguísimo gris plata con puntas claras, **copos de nieve sobre el pelo** (interacción con el entorno), cola mullida de barras negras, mirada seria con ojos pequeños. Referencia principal para "pelaje que reacciona al clima". |
| 8 | ![](referencias/08_marta_nieve.jpg) **Marta en la nieve** | **Pelo corto brillante de mamífero pequeño**: gradiente de marrón oscuro a dorado, pecho claro, **pata levantada en movimiento con nieve que se desprende** (partículas de polvo/nieve), cola de mechones. Referencia para caminar + partículas del suelo. |

### Lo que comparten todas las referencias (reglas de estilo)
1. **El pelo es el protagonista**: se ven fibras individuales en los bordes y masa volumétrica en el centro.
2. **Ojos pequeños, oscuros y húmedos** con un solo reflejo marcado, rodeados de pelo más oscuro.
3. **Luz suave direccional** + **contraluz** que ilumina las puntas del pelo (halo).
4. **Fondo desenfocado** que separa al animal.
5. **Siluetas muy características** (cabeza ancha del manul, hocico largo de la zarigüeya, orejas del caracal).
6. **Interacción con el entorno**: nieve, polvo, follaje, patas levantando partículas.

---

## B. Fotogramas de la animación (zarigüeya, 100 % dibujo por código)

| Imagen | Qué muestra |
|---|---|
| ![](frames_animacion/anim_t1.0s_camina.jpg) **t = 1,0 s** | Camina de izquierda a derecha. Parallax: troncos, pasto trasero, helechos, hongos, hojarasca. Pelaje con ráfaga suave. Se ve la manzana en el suelo. |
| ![](frames_animacion/anim_t3.7s_piedrita.jpg) **t = 3,7 s** | Se detiene a olfatear. La **piedrita** se desprende de la saliente de la roca (arriba a la derecha). Búho (con pico y ojos corregidos) observando; el mapache entra por la derecha y olfatea lejos de la zarigüeya (sin superponerse). |
| ![](frames_animacion/anim_t5.5s_comiendo.jpg) **t = 5,5 s** | Sentada comiendo (pose erguida con pivote en la cadera trasera, manzana mordida, bocados que van consumiendo la fruta). Aparece un **escarabajo** que sale del suelo. |
| ![](frames_animacion/anim_t8.3s_rafaga.jpg) **t = 8,3 s** | **Ráfaga fuerte** (la mayor del clip): el pelaje y la cola se curvan con el viento, la zarigüeya levanta la cabeza, la **lombriz** asoma del montículo. |
| ![](frames_animacion/detalle_pelaje.jpg) **Detalle de pelaje** (recorte 1:1) | Mechones agrupados, pelos guardianes con punta clara, borde difuso, ojito negro con brillo, bigotes. |
| ![](frames_animacion/detalle_buho.jpg) **Detalle del búho** | Mismo motor de hebras aplicado a plumaje: disco facial de dos lóbulos, ojos chicos con aro, pico ganchudo visible. |

---

## C. Comparación honesta y mejoras pendientes

**Lo que ya funciona:** especie reconocible en silueta; pelaje por miles de hebras con luz, clumps y borde difuso; reacción a viento/inercia; ojito con brillo; cola prensil; entorno con parallax, bruma, bloom y viñeta; fauna (búho, mapache) y eventos físicos (piedrita con rebotes, polvo, hojas, insectos).

**Lo que todavía está por debajo de las referencias (a mejorar):**
1. **Volumen del pelaje**: comparado con el **manul (7)** y el **gato (1)**, el cuerpo todavía se lee más "liso/rata" que "bola de pelo". → más hebras largas, 2–3 capas de longitud, pelos guardianes que caen por gravedad, sombra entre mechones (oclusión por capas).
2. **Cara**: falta la riqueza del **leopardo de las nieves (2)** y del **guepardo (4)**: pelo radial desde la nariz, aro oscuro del ojo más definido, líneas faciales, párpados, mejillas con "patillas" como el **manul (3)**.
3. **Vista**: solo perfil. Las referencias son frontales o de 3/4 → agregar vista 3/4 (la zarigüeya mirando a cámara en los últimos segundos).
4. **Patas y manos**: los dedos y almohadillas son simples (referencias 3 y 8). → dedos individuales, uñas, pelo en el dorso de la mano.
5. **Piel desnuda** (cola, orejas, patas): falta subsurface (translucidez rosada en orejas a contraluz) y escamas con relieve.
6. **Interacción pelo–entorno** (referencias 7 y 8): faltan partículas pegadas al pelo (polvo, hojitas), pelo que se aplasta al sentarse, sombras proyectadas del pelo sobre el suelo.
7. **Entorno**: el borde del horizonte es algo plano; faltan troncos con mejor corteza 3D, hojas con transparencia, rayos de luz más volumétricos y sombras proyectadas de ramas sobre el suelo.
8. **Fauna**: (ya corregido: búho con pico y ojos, sin solapamientos; mundo con ~8 capas de profundidad y primer plano desenfocado). El búho y el mapache usan el mismo motor de pelo pero están muy pequeños; mejorar anatomía del mapache (cabeza), y agregar el conejo y más aves.
9. **Opcional (post)**: pasada en **Blender** (luz volumétrica, profundidad de campo real, pelo con partículas) **solo después** de mejorar todo lo anterior por código.

**Prioridad sugerida de trabajo:** 1 → 2 → 3 → 6 → 4 → 5 → 7 → 8 → 9.
