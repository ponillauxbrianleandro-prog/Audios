# Checklist del autor · una línea por exigencia

Estado: **EN CONSTRUCCIÓN** (se completa con resultados medidos al terminar el render; lo que no se logre se declara en la entrega).
Leyenda: ✅ verificado con medición · 🟡 hecho, verificado solo a ojo de fotogramas · ⏳ pendiente · ❌ no logrado (explicación).

## 1 · Herramientas (paso 1 del pedido)
| Exigencia | Cómo se cumple | Verificación | Estado |
|---|---|---|---|
| Descargar todas las herramientas necesarias, incluso de GitHub | `HERRAMIENTAS.md` (voz, imagen por código, render, sonido; licencias y estado «probada/instalada») | cada una importada/ejecutada | ✅ |
| Voz: reconocer, escuchar, analizar, humanizar | Whisper, SpeechBrain/ECAPA, Parselmouth/Praat, WORLD, openSMILE, Audiobox, UTMOS, SQUIM + Seed-VC | métricas del kit V2-Y | ✅ |
| Imágenes por código, sin IA de imágenes | `bpy` (Cycles), skia, numba, trimesh, taichi, OpenCV | no se usó ningún generador de imágenes | ✅ |
| Pelo en hebras individuales, ojos negros legibles, músculo/piel/hueso en movimiento | `render/criatura_3d.py`: esqueleto de esferas → malla SDF → piel con *skinning* → hebras como Hair Curves + Principled Hair; ojos esféricos negros brillantes | contactos de poses + comparación 2.5D/3D (`scratchpad/vs2.png`) | 🟡 |
| Herramientas de rostro para científicos | `render/personajes/cientificos_3d.py` (cabeza SDF, párpados, cejas/barba/cabello en hebras, anteojos) + atlas de 160 sprites | hoja de contactos de expresiones | 🟡 |
| 1–3 herramientas de render realista, solo al final | Cycles+OIDN (en `bpy`) para criatura, mascota y científicos | — | ✅ |
| Varias herramientas de sonido (música, instrumentos, ambiente, animales, plantas, pasos, efectos) | `tango_v10.py` (3 SoundFonts), `sfx/biblioteca.py` (34 paquetes CC0), foley sintético, `mezcla_v12.py` | `creditos.md`; diagnóstico de audibilidad | ✅ |

## 2 · Video
| Exigencia | Cómo se cumple | Verificación | Estado |
|---|---|---|---|
| Guion mejorado: conducta del animal ↔ gato/perro cotidianos | `guion_v5.md` (amasar, girar antes de echarse, cavar, juego, apego, pelo/leche…) con fuentes en `fuentes.md` | lectura + etiquetas [C]/[I]/[H]/[E] | ✅ |
| El espectador es parte del video; 1.ª/2.ª/3.ª persona naturales | voseo, «mirá», «imaginá», «tu gato» en el guion | lectura | ✅ |
| Dato académico con cifras + bajada afectiva («gordo pelusón») | fórmula de cada dato en el encabezado del guion | lectura | ✅ |
| Sociabilidad, vida y amor | escenas 11b (manada), 13b (juego), 20b (cocina/cría) | lectura | ✅ |
| Final del guion sin cambios; frase genérica «mirá otros videos»; Vetusodon no es el ancestro | escenas 33 y 36 | lectura | ✅ |
| Voz algo enérgica, irregular, viva, a veces irónica, académica, no obviamente IA (≈ V2-Y) | Kokoro `em_alex` + Praat PSOLA + Seed-VC F0 44,1 kHz (ref `mezcla2`) + postproceso | `medir_lineas.py` (ECAPA, tono, WER, MOS) | ⏳ |
| Científicos humanos, reconocibles, expresivos | 5 bustos 3D con 6–8 expresiones, 3 niveles de boca, parpadeo, respiración | globos de prueba | 🟡 |
| Colores y composición según las referencias | `color_script.py` (3 roles por escena, OKLab, K-means de las referencias) | `validar_color.py` | ⏳ |
| Mascota 3D: libro abombado, esquineros, 4 patas negras, ojos negros, tamaño de perro, varias poses, animación de calidad | `personajes/mascota_3d.py` + `mascota_secuencias.py` | hoja de contactos de secuencias | ⏳ |
| Nunca pesado ni lento: siempre pasa algo (bichos del suelo, plantas que se mueven, atmósfera y río) | catálogo de eventos por bioma en `tomas.py` (un evento nuevo ≤ 2 s) | `validar_reglas.py` | ⏳ |
| Majestuoso e inspirador | planos amplios + música por actos + clímax de la escena 34 | revisión de fotogramas | ⏳ |

## 3 · Reglas duras
| Regla | Verificación | Estado |
|---|---|---|
| Ningún plano > 4 s | `validar_reglas.py` | ⏳ |
| Evento visible nuevo ≤ ~2 s | `validar_reglas.py` | ⏳ |
| Ningún animal «solo camina» > 5 s | `validar_reglas.py` | ⏳ |
| Campana y ladrido ≥ 1,2 s de separación | `mezcla_v12.py` (`chequeo_campana_ladrido`) | ✅ (en la prueba de mezcla) |
| Duración ≥ 21:00 | línea de tiempo = 27,4 min | ✅ |
| Partes < 95 MB | `ensamblar_v5.py` (tope 92 MB) | ⏳ |
| Sonoridad −16 LUFS | `mezcla_v12.py` | ✅ (prueba de mezcla) |
| Sin gris, blanco ni negro | `validar_color.py` | ⏳ |
| Solo fauna y flora del Pérmico visibles | catálogo de eventos (sin flores, pasto, aves ni dinosaurios) | ✅ |
| Marco de diario solo en animaciones de la mascota | `pipeline.py` | ✅ |
| Rama de trabajo única, sin PR | `claude/vetusodont-documentary-redesign-4iv0bj` | ✅ |

## 4 · Comparación con referencias
Se completa al final: ΔE de paletas escena ↔ referencia, opening/final ↔ colores del libro, y declaración de qué difiere a propósito (voz y música pueden diferir de las referencias si resultan mejores).
