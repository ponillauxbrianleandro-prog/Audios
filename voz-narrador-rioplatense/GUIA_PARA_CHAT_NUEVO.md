# Guía para un chat nuevo: recrear y mejorar la voz de narrador rioplatense (V2-Y)

> Un solo documento con todo: qué se busca, dónde está la voz, cómo se hizo (comandos y parámetros), cómo mejorarla,
> las herramientas para "escucharla" (probadas y no probadas), las metas medidas y los errores que ya no hay que repetir.
> Redactado por el chat que hizo la V2-Y. Las rutas son de este repositorio, rama `claude/voz-narradora-rioplatense-0c24k8`.

---

## 0. Bloque para pegar al abrir el chat nuevo

```
Tengo una voz de narrador rioplatense ya terminada (la "V2-Y") y quiero recrearla o mejorarla. Leé primero
voz-narrador-rioplatense/GUIA_PARA_CHAT_NUEVO.md (repo ponillauxbrianleandro-prog/audios, rama
claude/voz-narradora-rioplatense-0c24k8) y seguí sus secciones 3 a 6.

Qué quiero: una voz humana y fluida de narrador adulto rioplatense (varón), distinta de la original (que es una voz
generada, no la mía), ligeramente más gruesa y clara, más carismática, con el RITMO EXACTO del guión: nada de pausas
agregadas, nada de alargar, nada lento ni "triste". Donde el guión es rápido, la voz es rápida.

Cómo trabajar: todo local; el timbre sale de voces de datasets abiertos (no se clona a personas identificables); no
hagas un pull request sin que lo pida. La V2-Y está en voz-narrador-rioplatense/voz-final/ (FLAC sin pérdida y MP3).
No tenés oídos de verdad: usá las herramientas de la sección 5 y decime qué comprobaste y qué NO pudiste comprobar.
Voy a volver a subir mi grabación original (GetubRecorder0008.mp3) porque no está en el repositorio (es público).
Si no tenés acceso al repositorio, avisame y lo agrego a la sesión.
```

---

## 1. Objetivo y gustos del usuario (lo que dijo, resumido)

- **Origen:** la grabación original (`GetubRecorder0008.mp3`, 73,9 s; 66,9 s de habla, intro de un canal de relatos
  paranormales de un camionero) **es una voz generada (TTS)**, no una grabación del usuario. Hay que conservar el guión y su ritmo.
- **Pedido:** que suene **humano y fluido**, como un **narrador adulto rioplatense varón** (no juvenil, no femenino), **otro narrador**
  (no demasiado parecido al original), **ligeramente más grueso** y **carismático/icónico**, y **más claro**.
- **Lo que odiaba (v1):** voz lenta, pausada, sin ritmo, "triste". Más grueso **no** es más profundo ni más lento. La voz tiene que poder ser
  enérgica y rápida cuando el guión lo pide ("como un estribillo"): **el guión le da ritmo a la voz, no al revés.**
- **Lo irregular está bien** (le gusta que no sea perfecta). A veces la salida sonaba **robótica** (apagada) y a veces **demasiado parecida
  al original**.
- **Cola del original (a confirmar con el usuario):** el MP3 original dura 73,87 s pero el habla termina en 66,56 s ("…disfruten."). Después hay silencio y, desde ~70,5 s, un sonido grave y tenue
  (≈ −31 dBFS, unos 14 dB por debajo del habla; casi toda su energía está bajo 730 Hz, con picos en 82, 152, 316 y 469 Hz; Whisper no transcribe nada ahí): parece una cola de música o ambiente, no habla.
  **V2-Y recorta esos ~7 s** (dura 66,86 s: el habla más 0,3 s). Si el usuario quiere esa cola, hay que agregarla aparte (no se convierte, no es voz).
- **Decisión tomada:** de las dos versiones de la ronda 2 (X y Y) eligió **Y**. No dijo si falta o sobra grosor.
- **Reglas de trabajo:** todo se procesa localmente; referencias de timbre solo de fuentes abiertas; no se clona a personas identificables;
  se informa con honestidad lo que no se cumple; sin pull request salvo pedido; commits solo en la rama indicada.
- **Honestidad sobre "escuchar":** ningún modelo de esta guía reemplaza el oído del usuario. La escucha final es suya.

---

## 2. Dónde está todo

```
voz-narrador-rioplatense/
  GUIA_PARA_CHAT_NUEVO.md        este documento
  voz-final/
    voz_V2_Y.flac                la voz elegida, 48 kHz / 24 bit sin pérdida (66,86 s)
    voz_V2_Y.mp3                 la misma en MP3
    metricas_V2_Y.json           mediciones de V2-Y (evaluar.py + oir.py) y su receta
    metas_narradores_resumen.json  estadísticas de 20 narradores reales (solo números)
    plan_segmentos.json          las 7 frases de la receta (tiempos sobre el original)
    referencias/mezcla2.wav      referencia de timbre de V2-Y (17,6 s), con ATRIBUCION.md (CC BY-SA 4.0)
    requisitos/*.txt             versiones exactas de cada entorno (venv, venv-oido, venv-mos, venv-gemma)
  borradores/                    borrador A y D (ronda 1) y X, Y (ronda 2), MP3
  datos/pausas.json              sitios de corte por frase (índice de palabra en la transcripción) que usa segmentar.py; la versión
                                 vieja además les insertaba silencio: eso ya NO se hace (sección 7)
  scripts/                       todo el código (ver tabla de la sección 3)
```

**Qué NO está en el repositorio (y por qué):**
- La **grabación original** (el repositorio es público; `.gitignore` la excluye). Pedírsela al usuario: `GetubRecorder0008.mp3`.
- Los **pesos de los modelos** (se bajan con `scripts/descargar_modelos.py`).
- El **audio de los narradores reales** de Educ.ar (CC BY-NC-SA): solo se midió; quedó el resumen estadístico.
- El **texto del guión** (se obtiene transcribiendo el original con Whisper, paso 3 de la receta).

---

## 3. Receta exacta para recrear V2-Y

V2-Y = voz original (TTS) → **conversión de timbre con Seed-VC** (motor de 44,1 kHz condicionado por el tono del original, referencia
`mezcla2`, −3 semitonos, `gamma` 1,25) frase por frase → unión sin tocar el ritmo → masterizado a −18 LUFS.
**No es determinista:** la difusión usa ruido aleatorio; otra corrida da números parecidos pero no idénticos. Validar por las métricas de la sección 6.

### 3.1 Entorno (probado en CPU de 4 núcleos, 15 GB de RAM, sin GPU)

```bash
python3.12 -m venv venv && source venv/bin/activate
# versiones exactas en voz-final/requisitos/venv.txt (torch 2.15.0, torchaudio 2.11.1, transformers 4.46.3, librosa 0.10.2,
# faster-whisper 1.2.1, praat-parselmouth 0.4.7, speechmos 0.0.1.1, speechbrain 1.1.2, numpy 1.26.4, scipy 1.13.1, ...)
pip install -r voz-narrador-rioplatense/voz-final/requisitos/venv.txt      # o instalar a mano los paquetes clave
sudo apt-get install -y ffmpeg                                              # decodificación, LUFS y MP3

export VOZ_TRABAJO=$PWD/trabajo                       # modelos, referencias e intermedios (no se versiona)
export VOZ_MODELO_WHISPER=$VOZ_TRABAJO/modelos/whisper-large-v3
export VOZ_SEEDVC=$PWD/seed-vc
R=voz-narrador-rioplatense/scripts
```

### 3.2 Seed-VC y los modelos

```bash
git clone --depth 1 https://github.com/Plachtaa/seed-vc seed-vc-origen          # GPL-3.0 (pesos también)
pip download descript-audio-codec==1.0.0 --no-deps -d ruedas
python $R/preparar_seedvc.py seed-vc-origen $VOZ_SEEDVC ruedas   # float32 para Whisper en CPU + copia mínima de `dac` (MIT)
python $R/descargar_modelos.py --seedvc $VOZ_SEEDVC [--voxtral]  # ver --listar; Seed-VC también baja lo que falte en la primera corrida
```

Motor de V2-Y: `DiT_seed_v2_uvit_whisper_base_f0_44k_bigvgan_pruned_ft_ema_v2.pth` + `config_dit_mel_seed_uvit_whisper_base_f0_44k.yml`
(HF `Plachta/Seed-VC`), extractor de tono **RMVPE** (`lj1995/VoiceConversionWebUI/rmvpe.pt`), vocoder `nvidia/bigvgan_v2_44khz_128band_512x`,
contenido con Whisper-small y estilo con CAMPPlus. El modelo "small" de 22,05 kHz (v1) **no sirve** para este objetivo (ver sección 7).

### 3.3 Pasos (cada uno con su script)

```bash
mkdir -p $VOZ_TRABAJO/{fuente,segmentos,conv,ens,mast,eval}
# 1) Fuente: el original a WAV mono 48 kHz float (pedírselo al usuario)
ffmpeg -i GetubRecorder0008.mp3 -ac 1 -ar 48000 -c:a pcm_f32le $VOZ_TRABAJO/fuente/original.wav
# 2) Transcripción con tiempos por palabra (Whisper large-v3, local)
python $R/transcribir.py $VOZ_TRABAJO/fuente/original.wav $VOZ_TRABAJO/fuente/original.palabras.json
# 3) Cortar en 7 frases (< 12 s, con 0,2 s de contexto a cada lado) en los sitios de datos/pausas.json. Los `idx` de ese archivo cuentan
#    palabras de la transcripción: comprobar que salgan 7 frases y que los tiempos coincidan con voz-final/plan_segmentos.json
python $R/segmentar.py $VOZ_TRABAJO/fuente/original.wav $VOZ_TRABAJO/fuente/original.palabras.json \
       voz-narrador-rioplatense/datos/pausas.json $VOZ_TRABAJO/segmentos
# 4) Convertir el timbre frase por frase (≈ 24 min en CPU de 4 núcleos; ~20 s/s de audio; mucho menos con GPU)
python $R/convertir.py --f0 --ref voz-narrador-rioplatense/voz-final/referencias/mezcla2.wav \
       --entrada $VOZ_TRABAJO/segmentos --salida $VOZ_TRABAJO/conv/Y \
       --pasos 25 --cfg 0.7 --semitonos -3 --gamma 1.25            # --ajuste queda en 1.0: NO se alarga ni se acorta
# 5) Alinear (CTC español, 20 ms) para saber dónde están los huecos entre palabras en lo convertido
python $R/alinear.py $VOZ_TRABAJO/segmentos/plan.json $VOZ_TRABAJO/fuente/original.palabras.json \
       $VOZ_TRABAJO/conv/Y $VOZ_TRABAJO/ens/Y.alineado.json
# 6) Unir en la línea de tiempo ORIGINAL (cada palabra donde estaba; cruce corto en la zona silenciosa común). Dura lo que el habla
#    del original (66,86 s): la cola de ~7 s del original queda fuera (ver sección 1)
python $R/unir_exacto.py $VOZ_TRABAJO/segmentos/plan.json $VOZ_TRABAJO/conv/Y $VOZ_TRABAJO/ens/Y.wav \
       --alineado $VOZ_TRABAJO/ens/Y.alineado.json            # debe decir "clics ... 0 de 6" y 66,86 s
# 7) Masterizar: ganancia fija a −18 LUFS + limitador de pico suave (techo −1,5 dBTP); escribe WAV 24 bit/48 kHz y MP3
python $R/masterizar.py $VOZ_TRABAJO/ens/Y.wav $VOZ_TRABAJO/mast/Y --lufs -18
# 8) Medir y comparar (secciones 5 y 6)
python -I $R/evaluar.py $VOZ_TRABAJO/mast/Y.wav --texto-ref $VOZ_TRABAJO/fuente/original.palabras.json \
       --original $VOZ_TRABAJO/fuente/original.wav --ref voz-narrador-rioplatense/voz-final/referencias/mezcla2.wav \
       --json $VOZ_TRABAJO/eval/Y.json
python -I $R/oir.py $VOZ_TRABAJO/mast/Y.wav --json $VOZ_TRABAJO/eval/Y.oir.json
```

### 3.4 Scripts (qué hace cada uno)

| Script | Para qué |
|---|---|
| `preparar_seedvc.py` | copia de trabajo de Seed-VC para CPU (Whisper en float32; `dac` mínimo) |
| `descargar_modelos.py` | baja los modelos de análisis y los de Seed-VC a donde los espera el código |
| `transcribir.py` | Whisper large-v3 (faster-whisper) con tiempos por palabra |
| `segmentar.py` | corta el original en frases de < 12 s con 0,2 s de contexto (`plan.json`) |
| `armar_referencias.py`, `armar_mezcla.py` | arma la referencia de timbre (por hablante, y mezcla de trozos; receta de `mezcla2` en su docstring). `armar_referencias.py` no tiene `--help`: sus argumentos son prefijos de `client_id` de Common Voice o `google:<id>` y necesita los clips medidos por `preparar_referencias.py` (para V2-Y alcanza con usar `referencias/mezcla2.wav`) |
| `convertir.py` | Seed-VC. `--f0` motor de 44,1 kHz con tono, `--semitonos` baja/sube el registro, `--gamma` escala las excursiones de tono |
| `alinear.py` | alineación forzada CTC (wav2vec2 XLSR-53 español) sobre lo convertido |
| `unir_exacto.py` | une las frases sin cambiar el ritmo; corte en la zona silenciosa común; control de clics |
| `masterizar.py` | ganancia fija + limitador; MP3/WAV |
| `cuerpo.py` | realce opcional de graves (estante bajo, +3 dB a 180 Hz); **no se usa en V2-Y** |
| `probar_fragmento.sh`, `resumen_candidatos.py` | prueba de una configuración sobre los primeros 11 s (≈ 3,5 min) y tabla comparativa |
| `evaluar.py` | WER (Whisper), UTMOS22, DNSMOS, ECAPA (parecido), edad/género, F0, brillo, LUFS |
| `oir.py` | ficha de "oído" local: entonación, espectro por bandas, activación/dominancia/valencia, detector de voz generada |
| `oir_voxtral.py`, `oir_gemma.py` | oyentes en palabras (audio→texto) con Voxtral-Mini-3B y Gemma 4 E2B; modo A/B (`--pares`) |
| `oir_calidad.py` | Audiobox Aesthetics, UTMOSv2 y SQUIM |
| `perfil_narradores.py`, `metas_narradores.py` | miden narradores reales (Educ.ar) y arman la tabla de metas |
| `medir.py`, `voz_comun.py`, `costuras.py`, `ensamblar.py`, `verificar_pausas.py` | medición (Praat), piezas comunes, y herramientas de la versión vieja con pausas |

---

## 4. Cómo mejorarla (en orden de prioridad)

**Lo que falta, con números (V2-Y contra narradores reales y contra el original; tabla completa en la sección 6):**
1. **Limpieza de la señal y "calidad de producción":** contra 20 narradores reales (sección 5.3), V2-Y queda **por debajo de todos** en Audiobox CE (disfrute) 5,58
   contra 6,17 de mediana (mínimo 5,97), CU 6,29 contra 6,68 (mínimo 6,47) y PQ 7,41 contra 7,79 (mínimo 7,63), y muy por debajo en SQUIM: SI-SDR 10,8 dB contra 25 dB, STOI 0,946
   contra 0,996, PESQ 2,11 contra 3,69. El original TTS también queda abajo en CU, PQ y PESQ (2,22) y en el borde inferior en SI-SDR (16,4 dB) pero V2-Y está peor: **es la brecha medida más grande y la que más se parece
   a "artefactos del vocoder / voz algo sucia"**. La "complejidad" (PC 1,63) **no es una brecha**: los narradores tienen 1,55 (1,52-1,63); el original TTS (3,68) es el que se sale.
   Objetivo: subir SQUIM SI-SDR/STOI/PESQ y Audiobox CE/CU/PQ hacia los narradores **sin** perder palabras (WER ≤ 0,05) ni cambiar el ritmo. Palancas probables: más pasos de difusión (40-50),
   otra referencia más limpia, y una mejora de audio con comparación A/B (Resemble Enhance, ClearerVoice-Studio).
2. **Parecido con el original:** `sim_orig` = 0,44. El usuario pidió "otro narrador" y se quejó de que a veces era demasiado parecida. `mezcla3` bajó a 0,31
   pero el detector la marcó como sintética en 3 de 13 tramos. Buscar una referencia con `sim_orig` ≤ 0,35 **y** detector ≈ 0.
3. **Calidez 300-800 Hz:** 43 % de la energía contra 28 % (21,7-35,4) de los narradores: es la brecha espectral más grande que queda. Probar referencias
   con menos "cuerpo de habitación" (más voluntarios de Common Voice, estudio con menos reverberación) y medir con `oir.py`; un estante o corte de medios (variante de `cuerpo.py`)
   solo si la medición lo pide y el usuario lo aprueba al escuchar (el pedido original fue no editar "a ciegas").
4. **Registro:** tono mediano 102 Hz contra ~93 Hz de los narradores (`--semitonos -4` o `-5` daría ~96 o ~91 Hz). El usuario pidió "ligeramente", no "profundo":
   probar de a un semitono y mirar Audiobox CE, SQUIM y que no suene "tubo".
5. **Limitador:** a −18 LUFS el limitador baja hasta 3,09 dB en el 1,74 % de las muestras (1,16 s en total; más de 1 dB solo en 0,34 s; medido al re-masterizar). Probar −19 o −20 LUFS o un limitador más lento.

**Palancas, de menos a más costosas (todas se prueban primero en el fragmento de 11 s con `probar_fragmento.sh`):**
- `--pasos 25 → 40-50` (más calidad, más tiempo) y `--cfg` 0,5 / 0,7 / 1,0.
- `--gamma`: 1,25 devolvió el rango de entonación a 14,6 semitonos (narradores 13,9; original 16,3). **No pasar de ~1,4** (se pasa del rango humano).
- **La referencia manda en el timbre y en el brillo** de la salida: cada hablante transfiere su carácter de grabación (las voces de estudio de Google salen opacas, las de
  Common Voice brillantes; una mezcla de las dos dio el brillo y el cuerpo de narrador). Probar mezclas nuevas con `armar_mezcla.py` (otros voluntarios de Common Voice
  es-AR/es-UY masculinos, CC0) y medir.
- **Seed-VC v2** (`inference_v2.py`, modelo AR + CFM; conversión de voz **y acento**, "el que más suprime los rasgos del hablante original"): puede dar un narrador más
  distinto. No se probó aquí; el flag `--length-adjust` debe quedar en 1,0 y hay que volver a medir el ritmo con las mismas herramientas.
- **Mejora de audio** sobre lo ya convertido: Resemble Enhance (MIT; denoise + enhancer con extensión de ancho de banda) o ClearerVoice-Studio (super-resolución 16→48 kHz).
  Probar A/B con SQUIM (SI-SDR/STOI/PESQ), Audiobox CE/CU/PQ y WER; descartar si agrega "aire" artificial o cambia las palabras. No se probaron aquí.
- **Realce de graves** (`cuerpo.py --db 3 --hz 180`): sirvió para X (cuerpo 34,9 → 39,8 %), **no hace falta para Y** (43,6 % contra 44,2 % de los narradores).
- **Rehacer la fuente** con un TTS mejor (Qwen3-TTS: Apache-2.0, español, `VoiceDesign` por descripción y clonado de 3 s; Fish Audio S2: revisar licencia; Parler-TTS:
  descripciones de voz): **cambia el ritmo**, que el usuario quiere el del original. Solo sirve si se re-sincroniza a las palabras del original o si el usuario acepta otro ritmo.
  Ver también "TTS para generar desde cero" en la sección 5.4.

**Protocolo recomendado:** (1) fijar la tabla de metas (sección 6); (2) probar 3-6 configuraciones en 11 s; (3) elegir por la tabla, no por una sola métrica; (4) render completo
del mejor; (5) `unir_exacto.py` debe dar 0 clics y 66,86 s; (6) medir con **todas** las herramientas de la sección 5; (7) pasarle al usuario **dos** candidatos con la tabla y
decir qué no se pudo comprobar.

**Barandas (si algo de esto falla, no entregar):** cada palabra en el mismo instante que en el original (±10 ms, verificada por correlación de envolventes a una frecuencia común) y duración 66,86 s (el habla; sin la cola de ~7 s);
WER ≤ 0,05 contra el texto original; 0 clics en las uniones; pico real ≤ −1,5 dBTP; activación ≥ 0,45; rango de tono entre 11 y 16 semitonos;
detector de voz generada < 0,1; edad estimada de adulto; p(hombre) > 0,99; y **no empeorar** respecto de V2-Y en SQUIM (STOI 0,946 / PESQ 2,11 / SI-SDR 10,8 dB) ni en Audiobox (CE 5,58 / CU 6,29 / PQ 7,41).

---

## 5. Herramientas para "escuchar" la voz

Las herramientas están en tres familias: **(a) medidores objetivos** (los más confiables acá), **(b) oyentes en palabras** (audio→texto; probados: sirven como
chequeo grueso, **no discriminan real de generado**) y **(c) detectores/estilo**. Todas corren en CPU salvo que se indique. Instalación en entornos aparte
que comparten PyTorch con el principal:

```bash
# venv-oido: Voxtral (transformers 4.57.6 + mistral-common 1.13.1)
python3.12 -m venv venv-oido && echo "$PWD/venv/lib/python3.12/site-packages" > venv-oido/lib/python3.12/site-packages/zz_main_venv.pth
venv-oido/bin/pip install "transformers==4.57.6" "mistral-common==1.13.1" accelerate
# venv-mos: Audiobox Aesthetics + UTMOSv2 (+ SQUIM, que ya viene en torchaudio)
python3.12 -m venv venv-mos && cp venv-oido/lib/python3.12/site-packages/zz_main_venv.pth venv-mos/lib/python3.12/site-packages/
venv-mos/bin/pip install audiobox_aesthetics==0.0.4 "git+https://github.com/sarulab-speech/UTMOSv2.git@cc2700db57bb83ee13dc31ebe1b868c254e15d09"
# venv-gemma: Gemma 4 (transformers >= 5.10.1; se probó 5.26.0) + torchvision
python3.12 -m venv venv-gemma && cp venv-oido/lib/python3.12/site-packages/zz_main_venv.pth venv-gemma/lib/python3.12/site-packages/
venv-gemma/bin/pip install "transformers>=5.10.1" accelerate torchvision
```

### 5.1 Qué se PROBÓ aquí y qué dio (clips de 20 s del original TTS, del borrador A y de V2-Y; la columna de narradores es la distribución de 20 clips reales de Educ.ar, ver 5.3)

> **Corrección de una conclusión anterior:** al principio calibré contra **un solo** clip de narrador (`el_club_00000_0616`) y concluí que Audiobox CE/PC "separaban al real". Al medir los 20 clips
> resultó que ese clip es el valor extremo del grupo (SI-SDR 3,7 dB: tiene fondo; PC 4,65 contra 1,55 de mediana). **No calibrar nunca con un solo clip.** Lo que sigue usa los 20.

| Herramienta (licencia) | Qué mide | Original TTS | Borrador A | **V2-Y** | 20 narradores reales: mediana (p25-p75) | ¿Discrimina? |
|---|---|---|---|---|---|---|
| **UTMOS22** (MIT), por ventanas de 10 s | naturalidad 1-5 | 2,38 | 2,59 | **2,46** | no medido | **no:** ordena A por encima de V2-Y; sirve para ver caídas locales por ventana. (Sobre el audio entero da 1,84 para el original: engañoso) |
| **UTMOSv2** (MIT), media de 8 pasadas ± desvío entre pasadas | naturalidad 1-5 | 3,05 ± 0,15 | 3,25 ± 0,26 | **3,33 ± 0,14** (en una segunda corrida: 3,07) | 3,19 (3,01-3,34) | **no:** es estocástico (el mismo archivo da 3,08 y 2,94, o 3,11 y 3,54), el desvío entre pasadas es de 0,14-0,62 según el clip y V2-Y cae dentro de los narradores. Siempre promediar varias pasadas |
| **Audiobox Aesthetics** (CC-BY-4.0) CE / CU / PC / PQ (determinista) | disfrute, utilidad, complejidad, calidad (0-10) | 6,06 / 6,27 / 3,68 / 7,56 | 5,52 / 6,32 / 1,47 / 7,71 | **5,58 / 6,29 / 1,63 / 7,41** | 6,17 (6,11-6,25) / 6,68 (6,62-6,79) / 1,55 (1,52-1,63) / 7,79 (7,70-7,93) | **sí, en CE, CU y PQ:** V2-Y y el original TTS quedan por debajo de los narradores; PC no separa (V2-Y 1,63 está en rango; el TTS original, 3,68, se sale por arriba) |
| **SQUIM** (torchaudio) STOI / PESQ / SI-SDR sin referencia | inteligibilidad y calidad estimadas | 0,98 / 2,22 / 16,4 dB | 0,976 / 2,65 / 13,3 | **0,946 / 2,11 / 10,8** | 0,996 (0,991-0,998) / 3,69 (3,51-3,76) / 25,1 dB (22,8-25,8) | **sí, el que más:** V2-Y es la más degradada de las tres y está lejos de los narradores; ver la sección 4. El MOS subjetivo de SQUIM depende de la referencia (dio 2,2 al TTS original y 4,5 a las demás): **no usarlo** |
| **DNSMOS P.835** (paquete `speechmos`) | calidad de señal/fondo/global 1-5 | — | 3,33 | **3,34** | — | poco; sirve para detectar ruido/artefactos fuertes |
| **audEERING wav2vec2** (CC-BY-NC-SA, solo análisis) | activación / dominancia / valencia (0-1; orden de salida: arousal, dominance, valence) | 0,60 / 0,61 / 0,60 | 0,54 / 0,57 / 0,58 | **0,64 / 0,65 / 0,65** | 0,45 / 0,54 / 0,48 (mediana de 20) | sí para "triste vs. enérgico"; el original ya era enérgico |
| **MelodyMachine/Deepfake-audio-detection-V2** (Apache-2.0) | prob. de voz generada | 0,07 | 0,12 | **0,003** | 0,0 | **débil:** marca voces opacas tipo vocoder, no el TTS original |
| **ECAPA (SpeechBrain)** (Apache-2.0) | parecido de voz (coseno) | — | 0,35 con el original | **0,44 con el original; 0,80 con su referencia** | — | sí; sirve para "demasiado parecida" |
| **audEERING edad/género** (CC-BY-NC-SA, solo análisis) | edad estimada, p(hombre) | — | 26 años | **54 años, p(hombre)=0,999** | — | grueso |
| **faster-whisper large-v3** (MIT) | WER/CER contra el texto original | — | 0,039 | **0,034 / 0,014** (solo diferencias de ortografía) | — | sí; detecta palabras comidas o cambiadas |
| **Voxtral-Mini-3B-2507** (Apache-2.0) | descripción en palabras | "persona real" | "persona real" | "persona real; ligero acento no nativo" | "persona real" | **no discrimina** (ver 5.2) |
| **Gemma 4 E2B-it** (Apache-2.0) | descripción en palabras | "persona real" | "persona real" | "persona real" | "persona real" | **no discrimina** (ver 5.2) |

Tiempos en CPU de 4 núcleos (`oir_calidad.py`, 4 clips de 20 s, UTMOSv2 con 8 pasadas): Audiobox ≈ 7 s tras cargar el modelo; UTMOSv2 ≈ 80 s; SQUIM ≈ 1 min (baja ~400 MB la primera vez);
los 20 clips de narradores completos tardaron 6 min. Whisper large-v3 sobre 66 s ≈ 1-2 min.

### 5.2 Los dos "oyentes en palabras" probados, con sus respuestas reales

Mismas tres preguntas en español sobre 20 s de cada audio (`oir_voxtral.py` / `oir_gemma.py`):

| Audio | Voxtral-Mini-3B (carga 73 s; 7-200 s por pregunta) | Gemma 4 E2B-it (carga 3 s; 3-10 s por pregunta) |
|---|---|---|
| Original TTS | "persona real… natural"; "enérgico y expresivo"; "claro, **adulta y grave**" | "persona real… no presenta los patrones monótonos de las voces generadas"; "enérgico"; "**gruesa y grave**" |
| V2-Y | "persona real… **ligero acento que sugiere que no es de habla hispana nativa**"; "animada y expresiva"; "**fina y aguda**, adulta y tranquila" | "persona real"; "enérgico y expresivo"; "**gruesa y grave** que suena adulta" |
| Borrador A | "persona real"; "animada, rápido, entusiasmado"; "adulta y aguda" | "persona real"; "enérgico"; "grave y adulta" |
| Narrador real (el clip extremo `el_club_00000_0616`; F0 ≈ 90 Hz) | "persona real"; "enérgico y optimista"; "**fina y aguda, suena joven**" (equivocado) | "persona real"; "expresivo y enérgico"; "**tono medio** y adulto" (equivocado) |

**Conclusión honesta:** a este tamaño (3-5 mil millones de parámetros) los oyentes en palabras **dicen "persona real" de todo, incluido el TTS original, y se equivocan con el
grosor del narrador real**. Sirven como **chequeo grueso** (¿es español inteligible?, ¿adulto?, ¿hay un defecto evidente?) y la **única señal distinta** fue el "acento no nativo"
de Voxtral sobre V2-Y: puede ser una alucinación, pero **conviene que el usuario preste atención a eso al escuchar**. No usarlos como metas ni para decidir entre candidatos.
La literatura apunta en el mismo sentido: el mejor juez de naturalidad (Gemini-2.5-Flash) coincide con humanos < 70 % (SpeechJudge).

**Prueba A/B con Voxtral (dos audios de 15 s en la misma consulta, los tres cruces en los dos órdenes; `oir_voxtral.py --pares`):**

| Audio 1 | Audio 2 | Respuesta de Voxtral a "¿cuál suena más humana y natural?" |
|---|---|---|
| original TTS | narrador real | Audio 1 |
| narrador real | original TTS | Audio 1 |
| V2-Y | narrador real | Audio 1 |
| narrador real | V2-Y | Audio 1 |
| V2-Y | original TTS | Audio 1 (con una respuesta mal formada: "[Inicia la grabación]") |
| original TTS | V2-Y | Audio 1 |

**Seis de seis veces eligió el primero, sin importar cuál era: es sesgo de posición, no un juicio sobre la voz.** Tampoco fue
consistente con "la más gruesa" (eligió el 1 en cinco cruces y el 2 en uno). **Voxtral-Mini no sirve para comparar A/B.** Si un
chat nuevo quiere usar un oyente en palabras para comparar, tiene que (a) probar siempre los dos órdenes y aceptar solo respuestas
que no cambien con el orden, y (b) probarlo antes con un par cuya respuesta se conozca (TTS contra grabación real) y descartarlo si falla como acá.


### 5.3 Metas medidas sobre 20 narradores reales con las herramientas nuevas

20 clips de narradores masculinos de Educ.ar (8-18 s cada uno; solo se midieron, el audio no se guarda), `oir_calidad.py` con 8 pasadas de UTMOSv2:

| Medida (sin referencia) | Narradores reales: mediana (p25-p75) | mínimo-máximo | **V2-Y** | Original TTS |
|---|---|---|---|---|
| Audiobox CE (disfrute) | 6,17 (6,11-6,25) | 5,97-6,77 | **5,58 (debajo del mínimo)** | 6,06 |
| Audiobox CU (utilidad) | 6,68 (6,62-6,79) | 6,47-7,76 | **6,29 (debajo del mínimo)** | 6,27 (debajo) |
| Audiobox PC (complejidad) | 1,55 (1,52-1,63) | 1,43-4,65 | **1,63 (en rango)** | 3,68 (arriba) |
| Audiobox PQ (calidad) | 7,79 (7,70-7,93) | 7,63-8,14 | **7,41 (debajo del mínimo)** | 7,56 (debajo) |
| UTMOSv2 (media de 8 pasadas) | 3,19 (3,01-3,34) | 2,39-3,47 | **3,33 / 3,07 (en rango)** | 3,05 / 2,95 |
| SQUIM STOI | 0,996 (0,991-0,998) | 0,951-0,999 | **0,946 (debajo del mínimo)** | 0,980 (en rango) |
| SQUIM PESQ | 3,69 (3,51-3,76) | 1,77-4,05 | **2,11 (debajo; solo el clip extremo tiene menos)** | 2,22 |
| SQUIM SI-SDR (dB) | 25,1 (22,8-25,8) | 3,7-26,8 | **10,8 (debajo de los 20)** | 16,4 (borde inferior; hay un narrador con 15,4) |

El desvío entre pasadas de UTMOSv2 fue de 0,24 en promedio (máximo 0,39) por clip. El único clip de narrador con valores extremos (`el_club_00000_0616`: CE 6,77, PC 4,65, SI-SDR 3,7 dB, UTMOSv2 2,39)
tiene fondo o música; sin él los otros 19 son muy parecidos entre sí (CE 5,97-6,42, PC 1,43-1,74, SI-SDR 15,4-26,8 dB, PESQ ≥ 3,30).

**Lectura honesta:** con ojos de máquina, V2-Y **no está** al nivel de una grabación de narrador de estudio en limpieza y calidad de producción (SQUIM y Audiobox CE/CU/PQ), y es más "sucia" que el propio original TTS
(SI-SDR 10,8 contra 16,4 dB). Es lo que hay que mejorar. En naturalidad de entonación y ritmo (sección 6) sí está dentro del rango de narradores. **Estas métricas no miden "carisma" ni "humano"**:
la última palabra la tiene el usuario escuchando.

### 5.4 Herramientas encontradas y NO probadas aquí (solo documentación; verificar licencia y versión antes de usar)

**Oyentes en palabras más grandes (probablemente requieren GPU o > 15 GB de RAM; no entraban aquí):**
| Modelo | Licencia | Nota |
|---|---|---|
| [Qwen2.5-Omni-7B / 3B](https://huggingface.co/Qwen/Qwen2.5-Omni-7B) | Apache-2.0 | `Qwen2_5OmniThinkerForConditionalGeneration` + `Qwen2_5OmniProcessor` (solo salida de texto). Superó a Qwen2-Audio en audio. |
| [Qwen2-Audio-7B-Instruct](https://huggingface.co/Qwen/Qwen2-Audio-7B-Instruct) | Apache-2.0 | `Qwen2AudioForConditionalGeneration`; modo "análisis de audio" (audio + instrucción de texto). |
| [Qwen3-Omni-30B-A3B-Captioner](https://huggingface.co/Qwen/Qwen3-Omni-30B-A3B-Captioner) | Apache-2.0 | describe audio con detalle y poca alucinación; un audio por inferencia, **sin texto de entrada**; 30B (GPU). |
| [Phi-4-multimodal-instruct](https://huggingface.co/microsoft/Phi-4-multimodal-instruct) | MIT | audio ≤ 40 s; incluye español; fuerte en ASR/traducción. |
| [Audio Flamingo 3](https://huggingface.co/nvidia/audio-flamingo-3-hf) | NVIDIA no comercial (checkpoints) | hasta 10 min de audio; revisar la licencia. |
| [Kimi-Audio-7B-Instruct](https://huggingface.co/moonshotai/Kimi-Audio-7B), MiDashengLM (Xiaomi), Step-Audio 2 | sin verificar | modelos abiertos de comprensión de audio. |
| [Voxtral-Small-24B-2507](https://huggingface.co/mistralai/Voxtral-Small-24B-2507) | Apache-2.0 | ~55 GB en bf16; no entra en 15 GB. |

**Estilo y evaluación:** [ParaSpeechCLAP](https://arxiv.org/abs/2603.28737) (GitHub `ajd12342/paraspeechclap`; etiquetas de tono, textura, claridad, emoción: la mejor candidata para
medir "grueso/claro/carismático"), ParaSpeechCaps y SpeechCraft (datasets de descripciones de estilo), emotion2vec_plus_large (licencia FunASR ambigua), W2V2-AASIST
(`SpeechAntiSpoofingBenchmarks/W2V2-AASIST`; EER 11-46 % fuera de dominio, también débil), colección DeepFense, NISQA (código MIT, **pesos CC-BY-NC-SA**), **VERSA** (CMU: junta
DNSMOS, NISQA, UTMOSv2, SQUIM y Audiobox en un solo comando), benchmark TTSDS2, WavLM-base-plus-sv (`microsoft/wavlm-base-plus-sv`, umbral 0,86) para parecido de voz.
**Alineación:** Montreal Forced Aligner `spanish_mfa` y WhisperX (los CTC arrancan tarde en cada palabra; MFA fue más preciso en inglés). **Tono:** Parselmouth, torchcrepe,
RMVPE (validado en música; en habla es menos seguro). **Rasgos de voz:** openSMILE eGeMAPS (jitter, shimmer, HNR, pendientes).
**Mejora de audio:** Resemble Enhance (MIT), ClearerVoice-Studio, DeepFilterNet, AudioSR. **Datos abiertos de acento argentino:** Google Argentinian Spanish (OpenSLR 61, CC BY-SA 4.0),
Common Voice (CC0), CIEMPIESS LibriVox ES (CC BY-SA 4.0), LibriVox (dominio público). No se encontró un corpus abierto de **narradores rioplatenses**.
**TTS para generar desde cero:** Qwen3-TTS (Apache-2.0; español; `VoiceDesign` + clonado de 3 s), Fish Audio S2 (licencia a revisar), F5-TTS (pesos CC-BY-NC), XTTS-v2 argentino
(`UNRN/XTTS-v2-argentinian-spanish`, licencia Coqui), Parler-TTS (voz por descripción de texto).

**Cómo probar uno nuevo (receta):** crear un entorno aparte con el truco `zz_main_venv.pth`; correrlo sobre el original, el borrador A y V2-Y **y sobre los 20 narradores** (nunca contra un solo clip);
anotar si **separa** a los narradores del TTS original y de V2-Y y si **repite** su resultado en dos corridas del mismo archivo; si no separa, descartarlo como medidor y dejarlo solo como chequeo grueso. Guardar la tabla en este documento.

---

## 6. Metas y criterios de aceptación (medidos)

Estadísticas de 20 narradores masculinos reales de Educ.ar (solo medición; mediana, p25-p75) contra el original y las versiones hechas:

| Medida | Narradores reales (mediana, p25-p75) | Original TTS | Borrador A | Borrador X | **V2-Y** |
|---|---|---|---|---|---|
| tono mediano (Hz) | 92,7 (91,6-95,4) | 115,1 | 98,0 | 101,5 | **102,1** |
| rango de tono p5-p95 (semitonos) | 13,9 (11,4-15,3) | 16,3 | 10,3 | 14,4 | **14,6** |
| ritmo de articulación (sílabas/s) | 3,92 (3,60-4,15) | 3,65 | 4,69 (con pausas, 85,7 s) | 4,02 | **4,06** |
| cuerpo 100-300 Hz (% de la energía) | 44,2 (41,4-49,3) | 37,8 | 33,1 | 34,9 | **43,6** |
| calidez 300-800 Hz (%) | 28,4 (21,7-35,4) | 46,4 | 50,6 | 53,2 | **43,1 (por encima del rango)** |
| 800-2000 Hz (%) | 3,5 (2,8-5,5) | 4,3 | 11,4 | 5,2 | **5,8 (apenas por encima)** |
| presencia 2-4 kHz (%) | 2,0 (1,7-3,0) | 4,5 | 2,6 | 2,2 | **2,95** |
| brillo 4-8 kHz (%) | 2,5 (1,6-2,7) | 4,6 | 0,4 | 2,0 | **2,1** |
| pendiente espectral (dB/octava) | -5,5 (-5,6 a -4,8) | -4,95 | -8,3 | -5,85 | **-5,77** |
| activación (0-1) | 0,45 (0,38-0,51) | 0,60 | 0,54 | 0,64 | **0,64** |
| dominancia (0-1) | 0,54 (0,49-0,59) | 0,61 | 0,57 | 0,64 | **0,65** |
| valencia (0-1) | 0,48 (0,37-0,54) | 0,60 | 0,58 | 0,68 | **0,65** |
| prob. de "voz generada" (detector débil) | 0,0 (0,0-0,0) | 0,07 | 0,12 | 0,23 | **0,003** |
| parecido de voz con el original (ECAPA, coseno) | — | 1,0 | 0,35 | 0,31 | **0,44** |
| WER contra el texto original | — | — | 0,039 | 0,034 | **0,034** |
| edad estimada / p(hombre) | — | — | 26 / 0,996 | 54 / 0,999 | **54 / 0,999** |
| duración | — | 73,9 s (el habla termina en 66,56 s) | 85,7 s | 66,86 s | **66,86 s** (sin la cola de ~7 s) |

Fuentes de la tabla: `voz-final/metas_narradores_resumen.json` (narradores) y `voz-final/metricas_V2_Y.json` (V2-Y); el resto salió de `oir.py` y `evaluar.py` sobre cada versión.


Otros números de V2-Y: UTMOS22 2,46 (ventanas 2,25-2,56; el original 2,38; el borrador A 2,59), DNSMOS global 3,34, WER 0,034 (CER 0,014), HNR 7,8 dB, ritmo de articulación 4,06 sílabas/s (narradores 3,92 en mediana), 22 pausas
naturales en 66,9 s (las del propio original; no se agregó ninguna), LUFS −18,1, pico real −1,5 dBTP, duración 66,86 s = el habla del original (sin su cola de ~7 s). Edad estimada 54 años, p(hombre) 0,999.

**Cómo leer la tabla (con honestidad):** V2-Y está **dentro** del rango de los narradores en rango de tono, cuerpo (100-300 Hz), presencia, brillo y pendiente (la pendiente se pasa 0,16 dB/octava, nada). Está
**fuera** del rango en: tono mediano (102 Hz contra 93; es más grave que el original, que tiene 115 Hz, pero no tanto como un narrador profundo), **calidez 300-800 Hz (43 % contra 28 %: la voz tiene más
energía de graves-medios que un narrador real)** y activación/dominancia/valencia (más enérgica que la mediana de los narradores, que es lo pedido, pero también más que el original en dominancia y valencia).
La calidez alta es la brecha espectral más grande que queda; se corrige eligiendo la referencia (no con un filtro a ciegas): ver la sección 4. Las medidas del original (tono 115 Hz, brillo 4,6 %) son de una voz generada,
no son una meta.

---

## 7. Errores ya cometidos (no repetirlos)

1. **Insertar pausas y alargar (×1,08).** En la ronda 1 se agregaron 16,8 s de silencio y se alargó el habla: la voz salió lenta, pausada y "triste". El usuario quiere el ritmo del guión. Hoy: `--ajuste 1.0` y `unir_exacto.py`, que no agrega ni quita silencio.
2. **El modelo "small" de Seed-VC (22,05 kHz, sin condición de tono) aplana la entonación** (rango 16 → 10 semitonos) **y corta los agudos** (energía sobre 4 kHz 5,97 % → 0,6 %): voz opaca y "triste". El motor f0 de 44,1 kHz conserva la melodía del guión.
3. **`--semi-tone-shift` de Seed-VC (`--semitonos` en `convertir.py`) es una condición del modelo, no un efecto de audio.** No es un pitch-shifter externo.
4. **El brillo y el timbre salen de la referencia.** Con referencias de estudio opacas la voz sale opaca; el detector de voz generada la marca. Mezclar con una voz de Common Voice dio brillo normal de narrador.
5. **Los tiempos de palabra de Whisper no sirven para cortar** (se corren hasta 0,3 s en habla corrida): se cortaba dentro de palabras. Usar alineación CTC (`alinear.py`) y verificar.
6. **Error de escala de tiempo de 0,23 % en la energía** (`int(0,001 × 44100) = 44` muestras en vez de 44,1): corría el mínimo de energía 25 ms en frases de 11 s y dejaba un clic en una unión. `unir_exacto.py` ya calcula los inicios de ventana con redondeo sin acumular error. **Verificar siempre con una correlación de envolventes a la misma frecuencia** (a distintas frecuencias da una "deriva" falsa).
7. **`loudnorm` en modo dinámico** subió la ganancia hasta 4,6 dB en tramos: usar ganancia fija + limitador (`masterizar.py`).
8. **UTMOS22 sobre un audio largo da puntajes engañosos** (el original: 1,84 entero contra 2,38 por ventanas; el borrador A figuraba con 2,0 por esa razón y en realidad da 2,59): medir en ventanas de 10 s.
   **UTMOSv2 es estocástico** (el mismo archivo da resultados distintos): promediar ≥ 8 pasadas y mirar el desvío. Ni UTMOS22 ni UTMOSv2 distinguieron a los narradores reales de las voces generadas.
   **Calibrar siempre con la distribución de varios clips reales, no con uno** (el clip que usé al principio era el valor extremo).
9. **El cruce entre frases:** dos versiones de la misma palabra salen con hasta ~20 ms de diferencia; cruzar en un punto de silencio de las dos, con ancho limitado a esa zona común (4-25 ms), y comprobar saltos de muestra (`unir_exacto.py` lo informa).
10. **Los oyentes en palabras dicen "persona real" de todo** (sección 5.2): no usarlos como prueba de naturalidad ni para elegir.
11. **La grabación original es TTS**: "parecerse al original" no es parecerse a una persona. El objetivo de timbre son narradores reales, medidos (no clonados).
12. **El repositorio es público:** no subir el original, ni audio de narradores, ni pesos.

---

## 8. Licencias y atribuciones

- **Seed-VC:** código y pesos GPL-3.0 (Plachtaa/seed-vc). Cualquier derivado distribuido debe respetarlo.
- **Voz V2-Y:** salida de un modelo; su referencia (`mezcla2.wav`) es una compilación de CC BY-SA 4.0 (Google Argentinian Spanish, OpenSLR 61: Guevara-Rukoz et al., LREC 2020) y CC0 (Common Voice 17.0): ver `voz-final/referencias/ATRIBUCION.md`.
- **Medición de narradores:** Educ.ar (`frizynn/asr-tts-rioplatense-audiobooks-argentina`), CC BY-NC-SA: solo estadísticas; el audio no se redistribuye.
- **Herramientas:** Whisper/faster-whisper (MIT), UTMOS22/UTMOSv2 (MIT), Audiobox Aesthetics (CC-BY-4.0), Voxtral y Qwen2/2.5/3-Omni y Gemma 4 (Apache-2.0), Phi-4-multimodal (MIT), audEERING (CC-BY-NC-SA: solo análisis, no comercial), NISQA (código MIT, pesos CC-BY-NC-SA), Audio Flamingo 3 (no comercial), F5-TTS (pesos CC-BY-NC), XTTS-v2 (licencia Coqui).

## 9. Fuentes consultadas

- Seed-VC: <https://github.com/Plachtaa/seed-vc> · pesos: <https://huggingface.co/Plachta/Seed-VC> · evaluación del autor: `EVAL.md` del repositorio.
- Oyentes: [Voxtral-Mini-3B-2507](https://huggingface.co/mistralai/voxtral-mini-3b-2507), [Voxtral en transformers](https://huggingface.co/docs/transformers/model_doc/voxtral), [Gemma 4 E2B-it](https://huggingface.co/google/gemma-4-E2B-it) y su [guía de audio](https://ai.google.dev/gemma/docs/capabilities/audio), [Qwen2.5-Omni](https://huggingface.co/Qwen/Qwen2.5-Omni-7B), [Qwen3-Omni Captioner](https://huggingface.co/Qwen/Qwen3-Omni-30B-A3B-Captioner), [Qwen2-Audio](https://huggingface.co/Qwen/Qwen2-Audio-7B-Instruct), [Phi-4-multimodal](https://huggingface.co/microsoft/Phi-4-multimodal-instruct), [Audio Flamingo 3](https://huggingface.co/nvidia/audio-flamingo-3-hf), [Kimi-Audio](https://huggingface.co/moonshotai/Kimi-Audio-7B), [MiDashengLM](https://arxiv.org/abs/2508.03983).
- Calidad y naturalidad: [UTMOSv2](https://huggingface.co/sarulab-speech/UTMOSv2), [Audiobox Aesthetics](https://huggingface.co/facebook/audiobox-aesthetics) ([paper](https://arxiv.org/abs/2502.05139)), [SQUIM](https://docs.pytorch.org/audio/2.8.0/tutorials/squim_tutorial.html), [VERSA](https://www.researchgate.net/publication/392505523_VERSA_A_Versatile_Evaluation_Toolkit_for_Speech_Audio_and_Music), [TTSDS2](https://arxiv.org/abs/2506.19441), [SpeechJudge](https://arxiv.org/abs/2511.07931), [AudioJudge](https://arxiv.org/abs/2507.12705).
- Detección y estilo: [W2V2-AASIST](https://huggingface.co/SpeechAntiSpoofingBenchmarks/W2V2-AASIST), [DeepFense](https://huggingface.co/DeepFense/models), [ParaSpeechCLAP](https://arxiv.org/abs/2603.28737), [ParaSpeechCaps](https://arxiv.org/abs/2503.04713), [SpeechCraft](https://arxiv.org/abs/2408.13608), [audEERING ADV](https://huggingface.co/audeering/wav2vec2-large-robust-12-ft-emotion-msp-dim), [emotion2vec](https://huggingface.co/emotion2vec/emotion2vec_plus_large).
- Voz y alineación: [ECAPA](https://huggingface.co/speechbrain/spkrec-ecapa-voxceleb), [WavLM-SV](https://huggingface.co/microsoft/wavlm-base-plus-sv), [spanish_mfa](https://huggingface.co/MontrealCorpusTools/spanish_mfa), [comparación de alineadores](https://arxiv.org/abs/2406.19363), [RMVPE](https://arxiv.org/abs/2306.15412).
- Mejora y generación: [Resemble Enhance](https://github.com/resemble-ai/resemble-enhance), [ClearerVoice-Studio](https://github.com/modelscope/ClearerVoice-Studio), [Qwen3-TTS](https://github.com/QwenLM/Qwen3-TTS), [Parler-TTS](https://github.com/huggingface/parler-tts), [XTTS-v2 argentino](https://huggingface.co/UNRN/XTTS-v2-argentinian-spanish).
- Datos: [Google Argentinian Spanish (OpenSLR 61)](https://www.openslr.org/61/), [Common Voice](https://commonvoice.mozilla.org/), [CIEMPIESS LibriVox ES](https://huggingface.co/datasets/ciempiess/librivox_spanish).

*Estado de verificación de este documento (hecho al cerrarlo):*
- **Reproducido bit a bit** con los intermedios guardados: los pasos 6 (`unir_exacto.py`) y 7 (`masterizar.py`) de la sección 3.3 dan exactamente las mismas muestras que `voz-final/voz_V2_Y.flac` (diferencia máxima 0,0).
- **Revisados con `--help`:** los argumentos de `transcribir`, `segmentar`, `convertir`, `alinear`, `unir_exacto`, `masterizar`, `evaluar`, `oir`, `preparar_seedvc`.
- **Probado:** `resumen_candidatos.py` (corrió sobre las evaluaciones guardadas) y `oir_calidad.py` (corrió sobre 4 + 20 clips). **Solo se revisó la sintaxis** (no se ejecutó) de `probar_fragmento.sh`: probarlo en seco antes de confiar en él.
- **No re-corridos de punta a punta:** los pasos 1-5 (transcripción, conversión de 24 min en CPU, alineación) y la descarga de modelos; la conversión no es determinista.
- **Medidos aquí:** todo lo de las secciones 5.1-5.3 y 6 (herramientas y números reales, con las correcciones que se explican en 5.1 y en la sección 7).
- **Solo documentación:** todo lo de 5.4 y las palancas de la sección 4 que dicen "no se probó".
