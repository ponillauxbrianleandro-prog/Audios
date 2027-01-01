# Kernel 0.6, continuación 2 (01/01/2027) — leé esto primero

Rama `claude/exciting-hamilton-ib6z2g`. Sin PR. Commits intermedios `[skip ci]`; el push sin eso publica `kernel-latest`. El APK una sola vez, al final, con CI verde y huella comprobada. Español rioplatense. **Modo plan siempre** (pedido del usuario): empezá en modo plan.

## Qué leer
1. Este archivo.
2. El pedido vigente, textual: `kernel/docs/especificaciones/15_PEDIDO_2027-01-01b.md`.
3. La referencia que manda como verificador de calidad: `kernel/docs/referencias/1_modelo_3d.jpg` y `ESTILO.md`.
4. Por tramos, cuando haga falta: `especificaciones/10`, `11`, `13_GODOT_FIRST.md`, `14_PEDIDO_2027-01-01.md`; `traspaso/KERNEL_0.6_SIGUE.md` (reglas y rechazos anteriores).
5. Imágenes del estado actual: `demo/kernel-0.6/` (míralas y comparalas con la referencia).

## Lo que ya está hecho y subido (hasta `88ee419`)
| Qué | Dónde | Cómo se prueba |
|---|---|---|
| Dibujante: cuerpo, ropa, pelo, cara, detalles de costura; hoja 2D / cel / 3D / híbrido | `kernel_ai/dibujo/` | `kernel dibujar "…" --acabado 2d\|cel\|3d\|hibrido --out DIR` |
| Recetario técnico (800+ términos, 150+ con efecto), consulta en CLI y app | `kernel_ai/lengua/` | `kernel tecnicas [buscar] --con-efecto`; `tests/test_recetario.py` |
| Luz, cámara, etalonaje, poses por palabras | `dibujo/luz.py`, `dibujo/cuerpo.py` | pedido con «atardecer, 85mm, contrapicado, caminando» |
| Medios óleo, acuarela, carbonilla, lápiz, tinta con pinceles CC0 de MyPaint | `dibujo/medios.py`, `artistic/myb.py` | «… al óleo»; `tests/test_medios.py` |
| Personaje con esqueleto (17 huesos, 4 animaciones) en GLB | `dibujo/modelo.py` | `tests/test_modelo_3d.py` |
| Juego 3D en tercera persona con ese personaje | `juegos/crear.py` (`crear_3d`), `game/templates/godot_game_3d/` | proyecto con «3D en tercera persona»; autoprueba del robot en verde |
| Buscador con sitios confiables, «aprender una técnica», visor de video Android | `research/`, `android/…/VisorActivity.java` | `kernel sitios`, `kernel aprender-tecnica` |
| Herramientas externas | `kernel/docs/HERRAMIENTAS_0.6.md` | |

Últimas corridas: juego 17/17, dibujo/recetario/medios/GLB 27/27. La **suite completa no se corrió** entera; tampoco `engine verify`, CI ni el APK.

## Lo que está mal (a la vista)
- **Escenario del juego:** árboles, rocas y flores son formas simples. El usuario las prohíbe como aspecto final. Es lo más flojo.
- En el juego Vera va con color plano por vértice: sin las texturas, piel ni pelo de la hoja 3D. Ropa y pelo sin física.
- Hoja: piel algo rugosa, raya del pelo marcada, el abrigo largo parece falda abajo (no cambiar su largo: la silueta de la primera hoja le gustó).
- Faltan las compuertas de contorno y de detalle; facciones, grupos de referencias y dos modos (Directiva II).
- El visor Android no se compiló (el SDK de este contenedor está vacío: se prueba en CI).
- Falta 0.6.0, `engine verify --only kernel`, CI y APK.

## Pedidos nuevos (ordenados; manda el texto de `15_…`)
1. **Calidad:** mejorar todo hasta que el estilo sea como la referencia; belleza y realismo; mundo vivo y realista. Investigar técnicas avanzadas de videojuegos y de arte técnico, y referencias.
2. **Entrenamiento de modelos con divisiones**, a elegir: (a) aprender a hacer personajes con todo lo que tiene el personaje puesto; (b) aprender completamente el estilo buscando 100 % de parecido, en **cinco pasos** que cada vez dejan ver menos; en el último solo ve la referencia al terminar; si no se parece, vuelve a los pasos donde cree que estuvo el error, corrige y vuelve al 5 hasta que salga. Recordar cada detalle y cada cosa técnica. Después: el mismo personaje en poses completamente distintas y otra iluminación; después una animación corta de calidad. Buscar solo, constantemente, cómo mejorar su propio sistema, con procedimientos sin render o con poco; renderizar recién cuando el resultado ya es perfecto.
3. **Cuestionario:** cada bloque de texto con una palabra clave a elegir («mecánica», «vestimenta», «personaje», «objetos» y todo lo que un juego necesite), cantidad de imágenes por bloque, miles de palabras por bloque; que reconozca qué se quiere recuperar de cada cosa.
4. **Apartado «Sistema»:** buscar y entender mecánicas de distintos juegos; decirle qué recuperar y qué agregar; poder pegar prompts o código técnico y que con todo arme un sistema avanzado. (Código pegado o hallado se lee como texto: no se ejecuta sin revisarlo y avisar.)
5. **Modo «todo en uno»:** un solo bloque de texto, prácticamente sin límite.
6. **Pocos permisos:** una sola tanda de preguntas y un solo plan a aprobar; después trabajar sin interrumpir (pedidos de red, juntos en una tarjeta).

## Sobre los «cinco pasos»
No quedaron escritos con ese número; el código (`academia/niveles.py`) tiene 8 niveles y el pedido original (`00_PEDIDO.md`, P-07 a P-12) describe la idea. Propuesta a confirmar en tu plan: 1 referencia al lado; 2 solo mientras aprieta el botón; 3 pocas miradas chicas; 4 un vistazo o solo posiciones; 5 a ciegas, se compara al entregar. Reutilizar `academia/` (escalera, visor aislado, juez, cerebro, sello).

## Reglas vigentes
- Sin IA generativa de imágenes (difusión/GAN); modelo de lenguaje local solo de texto en PC: permitido.
- Sin formas geométricas como arte final: siluetas por capas.
- Personajes originales y adultos; el estilo se aprende, no se copian personajes de terceros. De las tres referencias solo la primera está en el repo; las otras no se guardan, no se piden ni se reconstruyen (queda su técnica en `ESTILO.md`).
- Licencias de código y pesos por separado; informar también lo que sale mal; todo se usa desde la app.
