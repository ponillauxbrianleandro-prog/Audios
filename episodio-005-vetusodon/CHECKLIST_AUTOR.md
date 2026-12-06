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
| Voz algo enérgica, irregular, viva, a veces irónica, académica, no obviamente IA (≈ V2-Y) | Kokoro `em_alex` + Praat PSOLA + Seed-VC F0 44,1 kHz (ref `mezcla2`) + postproceso | `medir_lineas.py` sobre 17 líneas de muestra (1 de cada 8; `voice_ai/narracion_v5/metricas_muestra.json`): UTMOS 2,74 (meta ≥ 2,46 ✅) · rango de tono 13,2 st (meta 12–16 ✅) · ECAPA 0,79 (meta ≥ 0,80, 9/17 líneas la cumplen) · F0 mediano 107 Hz (meta 93–102, 3/17) · WER 0,095 (meta ≤ 0,05, 7/17). Narración completa de 176 líneas generada; **no se alcanzaron del todo las metas de timbre, tono y WER** (regenerar costaba 8–10 h) | 🟡 |
| Científicos humanos, reconocibles, expresivos | 5 bustos 3D con 6–8 expresiones, 3 niveles de boca, parpadeo, respiración | globos de prueba con los 5 bustos (Abdala, Gaetano, Smith, Rubidge, Owen) y escena del hotel; atlas de 129 sprites | ✅ |
| Colores y composición según las referencias | `color_script.py` (3 roles por escena, OKLab, K-means de las referencias) | `validar_color.py` sobre los **planos renderizados** (1.604 cuadros, 1 por segundo de todo el documental): gris medio 0,0005 · blanco medio 8e-6 · negro medio 8e-6 · dominante medio 0,87 · 0 cuadros fuera de límite; comparación con referencias en §4 (ΔE 4,3–6,6). Se repite sobre las partes finales al ensamblar | ✅ (planos) |
| Mascota 3D: libro abombado, esquineros, 4 patas negras, ojos negros, tamaño de perro, varias poses, animación de calidad | `personajes/mascota_3d.py` + `mascota_secuencias.py` | hojas de contacto de gag, 5 cameos y «hotel_dormir» (1.200 cuadros 640 px); gag y hotel componen los sprites 3D | ✅ |
| Nunca pesado ni lento: siempre pasa algo (bichos del suelo, plantas que se mueven, atmósfera y río) | catálogo de eventos por bioma en `tomas.py` (un evento nuevo ≤ 2 s) | `validar_reglas.py` | ⏳ |
| Majestuoso e inspirador | planos amplios + música por actos + clímax de la escena 34 | revisión de fotogramas | ⏳ |

## 3 · Reglas duras
| Regla | Verificación | Estado |
|---|---|---|
| Ningún plano > 4 s | `validar_reglas.py`: 614 planos, máximo 3,76 s | ✅ (planificación; se re-comprueba con los .mkv al ensamblar) |
| Evento visible nuevo ≤ ~2 s | `validar_reglas.py`: «todas las reglas de planificación se cumplen» | ✅ (planificación) |
| Ningún animal «solo camina» > 5 s | `validar_reglas.py` | ✅ (planificación) |
| Campana y ladrido ≥ 1,2 s de separación | `mezcla_v12.py` (`chequeo_campana_ladrido`) sobre la mezcla completa: separación mínima campana↔ladrido 3,1 s | ✅ |
| Duración ≥ 21:00 | línea de tiempo = 27,42 min (614 planos) y mezcla de audio de 27,42 min | ✅ |
| Partes < 95 MB | `ensamblar_v5.py` (tope 92 MB) | ⏳ |
| Sonoridad −16 LUFS | `mezcla_v12.py` sobre la mezcla completa: −16,0 LUFS, pico −1,5 dBFS, música 8,8 dB bajo la voz mientras habla | ✅ |
| Sin gris, blanco ni negro | `validar_color.py` | ⏳ |
| Solo fauna y flora del Pérmico visibles | catálogo de eventos (sin flores, pasto, aves ni dinosaurios) | ✅ |
| Marco de diario solo en animaciones de la mascota | `pipeline.py` | ✅ |
| Rama de trabajo única, sin PR | `claude/vetusodont-documentary-redesign-4iv0bj` | ✅ |

## 4 · Comparación con referencias
Medido con `render/comparar_referencias.py` sobre los planos ya renderizados (1 cuadro del medio de hasta 30 planos por tipo de escena; K-means de 6 colores en OKLab, ΔE en ambos sentidos; hoja `video/cache/v5/comparacion_referencias.jpg`, datos en `comparacion_referencias.json`, ambos en el cache no versionado).

| Escena | Referencia | ΔE medio | Dif. de matiz dominante / 2.º | Amarillo ref → video | Lectura |
|---|---|---|---|---|---|
| verde | bosque con arco | 4,3 | 10° / 10° | 0,002 → 0,061 | ✅ mismo verde y mismo verde-luz; el video suma amarillo (pelaje, destellos) como pide el 3.er rol |
| ámbar | bosque otoñal con bote | 6,6 | 0° / 80° | 0,29 → 0,11 | 🟡 el naranja dominante coincide; el 2.º color (luz) es más oscuro que el de la referencia y hay menos amarillo |
| violeta | cerezos junto al agua | 6,6 | 0° / 0° | 0,002 → 0,036 | 🟡 mismo rosa, pero **más oscuro** (ciruela con verde-azulado) que el rosa claro de la referencia; es la escena que más se aleja |
| rojo | bosque rojo | 5,8 | 20° / 20° | 0 → 0,032 | ✅ rojo/terracota coherente; el video es algo más oscuro |
| azul | noche con meteoros | 4,3 | 20° / 20° | 0 → 0,009 | ✅ |
| ocre | bosque otoñal (y verde) | 6,3 | 0° / 0° | 0,29 → 0,20 | 🟡 |
| ceniza (se trató como rojo) | bosque rojo | 4,7 | 20° / 20° | 0 → 0,039 | 🟡 cielo coral-rosado en lugar de ceniza: no hay gris, a propósito |
| **Opening y final** | libro (tapa burdeos, mano oliva-dorada, hojas crema) | ΔE 4,6 a las rampas del libro | — | cuota de rampas: dominante 59 % · hojas/luz 28 % · amarillo 13 % | ✅ los 6 colores agrupados caen en burdeos (h≈23°), oliva/dorado (h≈86–107°), terracota (h≈45°), pardo-oliva oscuro y crema (L 0,87); el cielo del opening es crema, sin gris ni blanco |

Diferencias a propósito o no logradas (declaradas, no escondidas):
- **Voz y música**: no se comparan contra la referencia más que por las métricas del kit V2-Y (ver §2); la música es un tango original, no hay archivo de música de referencia.
- **Luminancia**: el video es en general más oscuro que las referencias (el mapeo conserva la luminancia de cada plano y la regla «sin negro» fuerza sombras burdeos/ciruela/verde-noche, no negro).
- **Violeta/rosa** es la escena más lejana de su referencia (rosa claro y luminoso).
- ΔE de 4–7 en OKLab×100 significa «misma familia de color y mismo reparto de roles», no copia exacta de la foto.
