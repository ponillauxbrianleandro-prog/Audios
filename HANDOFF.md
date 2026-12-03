# HANDOFF · Documental Vetusodon v2 (para el chat nuevo)

Rama de trabajo: `ccr-f39b9549-g46tbu`. Aquí está todo lo necesario para continuar sin repetir lo hecho. Leer primero este archivo, después `episodio-005-vetusodon/guion_v3.md`.

## Preferencias del autor (respetar)
- Mantener siempre el modo plan activo antes de implementar.
- Voz: **grave y profunda**, sin agudos altos; entonación irregular y humana, rioplatense, de narrador. No usar Qwen3-TTS ni F5-TTS ni el «humanizador» viejo: el autor los rechazó («el resultado fue horrible»).
- Entrega de video: grabación final en 4–5 partes < 95 MB (≈ 300 MB en total) + `unir.sh`. Nunca objetos sueltos.
- El autor no lee código ni escucha archivos del repo: los audios/videos se le envían al chat (SendUserFile).

## Qué ya está hecho
| Qué | Dónde |
|---|---|
| Documental VIEJO (4 partes × 5 min, 1080p, sin voz) + gag de la mascota (inicio y final) | `episodio-005-vetusodon/video_entregas/` |
| Motor 2.5D viejo + bibliotecas de arte (plantas 21 especies, terreno, Vetusodon, Owen, mascota, paletas) | `episodio-005-vetusodon/render/`, `biblioteca/` |
| Guion v3 (50 escenas, ≈ 3.400 palabras ≈ 21–22 min de voz, estilo Golombek) | `episodio-005-vetusodon/guion_v3.md`, `estilo_narrador.md` |
| Fuentes y estado de cada dato ([C]/[I]/[H]/[E]) + adenda CONICET 2019 | `episodio-005-vetusodon/fuentes.md` |
| **Voz final (aprobada)** | ver abajo |
| Imágenes de referencia (portada, contraportada, libro con hojas, boceto mascota, Vetusodon) | `assets/ref/` |
| Tango de referencia que pidió el autor (tranquilo, bajo, de fondo) | `episodio-005-vetusodon/musica/ref/tango_referencia.mp3` |
| Plan aprobado de todo el trabajo | sección «Plan» al final |

## VOZ FINAL (aprobada por el autor: «el segundo es perfecto»)
Muestra aprobada: `voice_ai/muestras_nueva/v4_grave_m35.mp3` (tono medio ≈ 99 Hz, agudos ≤ 137 Hz, parecido con la voz objetivo 0,90).
Cadena:
1. **Kokoro-82M** (Apache-2.0, voz `em_alex`) con fonemas espeak `es-419` + sheísmo rioplatense (ll/y → ʃ) → `voice_ai/tts_base.py`. Velocidad por línea irregular (normal 0,97 ± 0,04).
2. **Seed-VC** (Plachta, GPL-3.0; código bajado del Space de Hugging Face a `voice_ai/tools/seed-vc`, ignorado por git) en **modo F0**: tono ajustado a la mediana de la voz objetivo y **−3,5 semitonos**, 20 pasos → `voice_ai/vc_convert.py`.
3. Voz objetivo (timbre): `voice_ai/voces/voz_final_referencia_t22.mp3` (22 s de `voice_ai/ref_nueva/voz_nueva2.mp3`, la grabación que mandó el autor).
Generar toda la narración (reanudable, ≈ 24× tiempo real en CPU medido: unas 8 h para ≈ 21 min; con `--pasos 15` baja a ≈ 6 h):
```
cd voice_ai
python3.11 -m venv .venv_vc && .venv_vc/bin/pip install torch torchaudio --index-url https://download.pytorch.org/whl/cpu
.venv_vc/bin/pip install "numpy<2" scipy librosa einops munch pydub "transformers==4.46.3" soundfile hydra-core pyyaml huggingface-hub \
    praat-parselmouth resemblyzer pyloudnorm "kokoro>=0.9.4" misaki espeakng-loader matplotlib python-dotenv faster-whisper
# código de Seed-VC: snapshot_download("Plachta/Seed-VC", repo_type="space", local_dir="tools/seed-vc"); luego dejar dac/__init__.py solo con __version__ y dac/nn/__init__.py vacío (sin audiotools)
VC_F0=1 .venv_vc/bin/python generar_narracion.py          # escribe voice_ai/narracion/<escena>_<n>.wav y durs.json
.venv_vc/bin/python medir_voz.py narracion/1_0.wav        # parecido y tono de una toma
```
Notas: los pesos de Seed-VC, Kokoro, rmvpe y bigvgan se bajan solos de Hugging Face. `github.com` por git clone no anda en el entorno; usar Hugging Face o `gh api` del repo propio.

## Lo que FALTA (en este orden)
1. Generar la narración completa con `generar_narracion.py` y revisar 3–4 tomas con el autor.
2. Mezcla: tango de fondo (ducking bajo la voz), SFX naturales (fuego, masticar carne, frutos, plantas y ramas pisadas, viento, insectos, campana, ladrido SIN solaparse con la campana), −16 LUFS (`render/sonido_v10.py`, `render/validar_audio.py` del motor viejo).
3. Motor visual nuevo (plan abajo) con las reglas duras: ningún plano > 4 s sin cambio, evento nuevo cada ≤ 2 s, ningún animal «solo caminando» > 5 s, un color dominante por escena, paleta del libro (crema, púrpura-marrón, amarillo/ocre, blanco).
4. Gag de suscripción (descripción exacta en «Plan») y animación inicial de posicionamiento (paleta del libro: blanco, gris, negro, amarillo).
5. Escena final del hotel con los científicos (Owen, Abdala, Gaetano, Smith, Rubidge), mascota durmiendo en casita, fogata sonora, frase genérica de otros videos (sin nombrarlos).
6. Render y ensamblado 1080p/24 fps en 4–5 partes < 95 MB + `unir.sh` + subtítulos `.srt`. Duración total ≥ 21:00.

## Pendientes de verificación antes de publicar
`fuentes.md` (sección «A verificar»): ≈ 700.000 km² del Karoo; «> 90 % Lystrosaurus en algunos yacimientos del Triásico inicial»; duración del evento marino. Las frases de científicos en globos son ficción [E]; la única cita real es la de Abdala (CONICET 2019) atribuida en pantalla.

## Equipo/entorno que se usó
CPU 4 núcleos, 15 GB RAM, sin GPU; ffmpeg disponible; Python 3.11 para la voz (venv `.venv_vc`), Python 3.13 del sistema para lo demás. Outputs pesados (`narracion/`, caches, wav) están en `.gitignore`.

## Plan (resumen del aprobado)
Capas de profundidad con parallax y desenfoque atmosférico; cámara cinematográfica (empuje, paneo, grúa, travelling, rack focus); eventos ambientales con semilla (viento, insectos que salen de la tierra, fauna pérmica de fondo, polvo/ceniza/lluvia); colorgrading por escena según bioma/clima/luz; personajes (Vetusodon con pelaje, fauna, científicos caricatura realista con animaciones de reposo); mascota = libro gordo con 4 patitas y pata de oso en lugar de la mano (mismas formas/colores del libro real, ver `assets/ref/`); narrador humano del canal (personaje nuevo, aparecerá en otros videos).
**Gag de suscripción** (`render/gag_suscripcion.py` como base): la mascota entra por la esquina inferior derecha caminando con saltitos estilo años 30–90 (Mickey/Cuphead), tropieza con una piedra y cae sobre el botón (contacto real: el botón se comprime y rebota), cae boca abajo a la izquierda del botón; el botón pasa de rojo a gris; una hoja del libro (misma forma/tamaño que las páginas) cae sobre la campanita y la activa; la campana y el ladrido NO suenan a la vez; la mascota se levanta, le ladra al botón (abre tapa superior e inferior como hocico) y se va ofendida con la misma animación clásica; cierra con una transición de deslizado que saca el gag de pantalla (sin fundido). Aparece sobre el documental.
