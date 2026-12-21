# QA_REPORT (acumulado por `engine verify`; una corrida parcial solo actualiza sus filas)

Última corrida: 2026-12-21 11:18:01Z · Godot: 4.8.stable.official.6b1d9928d

Filas: 28 · OK: 27 · fallan: 0 · omitidas: 1

| Herramienta | Comprobación | Resultado | Nota | s | Fecha |
|---|---|---|---|---|---|
| audio-qa | controles negativos: recorte, silencio inicial, fase invertida, bucle con salto y ancho de banda bajo se detectan | ✅ | recorte=detectado; silencio_inicial=detectado; fase_invertida=detectado; bucle_con_salto=detectado; bucle_sin_fundido=detectado; ancho_de_ba | 0.2 | 2026-12-21 |
| audio-qa | espectrograma PNG: un tono de 1 kHz aparece en la fila de 1 kHz (eje de frecuencia correcto) | ✅ | fila más brillante = 967 Hz (esperado 1000) | 0.0 | 2026-12-21 |
| audio-qa | métricas exactas con señales analíticas (pico, RMS, LUFS, true-peak, duración) | ✅ | pico=-20.0 (esp. -20) rms=-23.01 (esp. -23.01) LUFS=-23.05 (esp. ~-23) dBTP=-19.99 | 0.0 | 2026-12-21 |
| blender | GLB validado con Trimesh (estanco, normales, UV, escala, presupuesto) + control negativo | ✅ | tris=4504 cuerpos=36 estancos=1.00 uv=True huesos=18 walk=1.0417s; controles negativos (caja abierta, caja invertida) detectados=True | 0.1 | 2026-12-21 |
| blender | Godot importa el GLB (18 huesos, animación, medidas iguales) y la animación deforma la malla | ✅ | huesos=18 walk=1.04166662693024 medidas_iguales=True píxeles que cambian con la animación=0.1251 (misma pose=0.00000) cobertura del personaj | 3.0 | 2026-12-21 |
| blender | script headless: personaje modular + clip 'walk' + GLB; un script con error se detecta | ✅ | construido=True (1.2 s); control negativo detectado=True | 1.6 | 2026-12-21 |
| blender | versión 4.5 LTS | ✅ | Blender 4.5.18 LTS | 0.1 | 2026-12-21 |
| cad | build123d: pieza paramétrica con volumen analítico exacto + STL estanco + STEP | ✅ | volumen CAD=7664.071 analítico=7664.071 (err 1.2e-16); STL err 9.7e-06, estanco=True | 0.9 | 2026-12-21 |
| edge-tts | síntesis real (red) con el perfil del narrador: QA de voz OK, LUFS -16 y ida y vuelta ASR (WER <= 0.2; texto ajeno >= 0.6) | ✅ | proveedor=edge-tts dur=6.81 s LUFS=-16.11 (obj. -16) dBTP=-1.58 QA=True WER=0.0 ('Los pingüinos emperador viven en la Antártida. Cuando lleg | 3.9 | 2026-12-21 |
| elevenlabs | API real de ElevenLabs (requiere ELEVENLABS_API_KEY y voice_id) | ⏭️ | OMITIDA: no hay ELEVENLABS_API_KEY en el entorno (la clave se pide con request_credential) | 0.0 | 2026-12-21 |
| elevenlabs | cliente contra un servidor local simulado: forma de la petición, reintento 429, error 401 sin filtrar la clave | ✅ | petición correcta tras reintento 429=True; 401 lanza VoiceError=True sin filtrar la clave=True; proveedor con clave=elevenlabs, sin clave=ed | 0.5 | 2026-12-21 |
| gdunit4 | suite con render 3/3 + control negativo (un fallo provocado se detecta) | ✅ | suite ok=True (3 tests); control negativo detectado=True (failures=1) | 10.2 | 2026-12-21 |
| godot | Movie Maker: 1 s a 30 fps, 30 fotogramas, con movimiento | ✅ | mp4 fotogramas=30, píxeles que cambian entre primer y último=0.0142 | 0.8 | 2026-12-21 |
| godot | render por software: captura con luz y color | ✅ | {'size': [640, 360], 'unique_colors': 17, 'mean': [27.5, 31.7, 46.0], 'std': 14.44} / fracción de píxeles del cubo=0.0154 | 0.6 | 2026-12-21 |
| godot | versión 4.8 estable | ✅ | 4.8.stable.official.6b1d9928d | 0.0 | 2026-12-21 |
| godot-audio | plantilla de audio: 5 pruebas GdUnit4 (buses, envíos, limitador, sidechain, API) + ducking medido grabando con Movie Maker | ✅ | GdUnit4 5 pruebas ok=True; nivel de la música al hablar la voz: con sidechain -31.4 dB, sin sidechain -0.0 dB; moneda a los 5.977 s (esperad | 6.9 | 2026-12-21 |
| godot-export-templates | exporta Linux (el binario corre y dibuja), Windows (PE x86_64 válido), Web (corre en Chromium) y Android (APK firmado verificado) | ✅ | Linux 75 MB, ejecutado=True, cubo=0.0137 / Windows 104 MB, PE x86_64=True (NO ejecutado) / Web index.wasm válido y corrido en Chromium=True, | 32.5 | 2026-12-21 |
| godot-mcp-fulviuus | MCP real: 11 pasos contra Godot 4.8 (info, validar, build, run, árbol, eval, captura, stop) | ✅ | 12 pasos; fallidos=[] | 10.7 | 2026-12-21 |
| material-maker | CLI headless (Vulkan por software): rock.ptex -> albedo/normal/ORM con contenido real; archivo inexistente falla | ✅ | 3.41 s, intentos=1, parche=already; stats(size,std por canal,media)={'albedo': ((256, 256), [12.9, 11.8, 7.2], [102.5, 91.4, 74.1]), 'normal | 14.9 | 2026-12-21 |
| music-procedural | música procedural: 5 estilos cumplen el perfil music; determinista; en escala y en tempo (con controles negativos); bucle sin costura | ✅ | 5 estilos; fallan=[]; determinista=True; control tonal: en-escala 0.25 (< 0.65) y ritmo -0.88 (< 1.0, tempo declarado x1.2) detectados=True; | 65.3 | 2026-12-21 |
| performance-engine | mide cuadros reales por perfil (LOW..CINEMATIC), responde a la carga, presupuestos con control negativo y genera PERFORMANCE_REPORT.md | ✅ | perfiles ms/cuadro={'LOW': 23.8, 'MEDIUM': 106.5, 'HIGH': 136.6, 'CINEMATIC': 156.8}; CINEMATIC/LOW=6.6x (>=1.5); carga 1->36 copias: primit | 69.2 | 2026-12-21 |
| retopo | Quadriflow (Blender): elipsoide de 3072 caras -> ~400 cuadriláteros estancos con el volumen conservado | ✅ | caras 3072 -> 322 (cuadriláteros 322, tris 0), no-manifold=0, Δvolumen=0.023 | 0.7 | 2026-12-21 |
| rojo-lune | Rojo construye .rbxl/.rbxlx; Lune lee el árbol y los scripts; pruebas Luau con simulación; StyLua y selene; con controles negativos | ✅ | rbxl 4014 B (rbxl(binario)), rbxlx 6901 B; árbol esperado=True; fuentes idénticas a los archivos=True; propiedades=True; clases del XML == c | 0.2 | 2026-12-21 |
| sfx-procedural | catálogo de 13 SFX/ambientes: determinista, cumple su perfil, espectros coherentes y bucles continuos | ✅ | 13 efectos; fallan=[]; determinista=True; espectros coherentes=True (explosión 212.3 Hz < moneda 2334.4 Hz) | 0.4 | 2026-12-21 |
| trimesh | malla analítica: volumen, estanqueidad, escala y exportación GLB/STL ida y vuelta | ✅ | trimesh 5.2.5: volumen esfera error relativo 0.0022 (<1 %), estanca=True, STL ida y vuelta | 0.0 | 2026-12-21 |
| ucupaint | instalado (versión fijada), capas + máscara + horneado headless con UI virtual; control negativo sin máscara | ✅ | instalada 3.0.2=True; rojo/verde con máscara=(0.2344, 0.7635) (círculo esperado 0.235); sin máscara=(0.0, 1.0) | 5.8 | 2026-12-21 |
| visual-inspect | vistas múltiples (siluetas ortogonales, arcilla, normales): espejo izquierda/derecha, IoU/SSIM/bordes con controles negativos | ✅ | áreas=[0.205, 0.135, 0.204, 0.136, 0.09]; espejo izq/der IoU=0.989 (>=0.97); control frente vs lado=0.500 (<0.85), frente vs arriba=0.337 (< | 8.5 | 2026-12-21 |
| voice-profiles | perfiles de voz persistentes: todos validan contra el esquema; uno inválido se rechaza | ✅ | 3 perfiles válidos (hero_en, narrador_es_ar, narrador_es_py); perfiles inválidos rechazados=2/2 | 0.1 | 2026-12-21 |
