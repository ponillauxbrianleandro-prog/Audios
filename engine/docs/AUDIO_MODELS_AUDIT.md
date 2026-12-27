# Auditoría de modelos de audio generativo (sin descargar pesos)

Fecha: 2026-12-21 · Fuente: API pública de Hugging Face (metadatos, sin descargar pesos) · Máquina de auditoría: 4 vCPU, 15 GiB RAM, **sin GPU**.

| Modelo | Licencia (tarjeta del modelo) | Acceso | Tamaño | ¿Corre aquí? | Estado en el motor |
|---|---|---|---|---|---|
| **ACE-Step 1.5** (`ACE-Music/Ace-Step1.5`, variantes `acestep-v15-*`, LM `acestep-5Hz-lm-0.6B/1.7B/4B`) | **MIT** (la copia de Comfy-Org indica Apache-2.0; manda la del autor: MIT) | Abierto, sin puerta (`gated: false`) | Paquete completo ≈ **10 GB** (DiT turbo 4,8 GB + LM 1,7B 3,7 GB + embedding 1,2 GB + VAE 0,34 GB). LM 0,6B: 1,4 GB | **No probado.** Documentan "<4 GB de VRAM" y ~10 s por canción en una RTX 3090; en 4 vCPU sin GPU y 15 GiB de RAM sería minutos por clip y con riesgo de quedarse sin memoria | `deferred` (clase D: necesita GPU). Se corre en la máquina del usuario / app Kernel con GPU. No hay adaptador verificado |
| **Stable Audio Open Small** (`stabilityai/stable-audio-open-small`) | **Stability AI Community License** (`other`): gratis para investigación y para uso comercial por debajo del umbral de ingresos que fija la licencia; exige registro | **Con puerta** (`gated: auto`): hace falta cuenta de Hugging Face, aceptar la licencia y un token | 6,4 GB entre tres formatos de checkpoint (el modelo en sí ≈ 1,2 GB) | **No probado:** no se puede descargar sin token del usuario | `blocked` (token + aceptación de licencia del usuario). Adaptador pendiente |

## Qué sí hay verificado para SFX, ambiente y música
- **SFX y ambientes procedurales** (`engine/core/kengine/sfx.py`): 13 sonidos deterministas, evaluados por AUDIO_QA (nivel, recortes, silencio inicial, espectro coherente, bucles sin salto). Ver `engine/docs/QA_REPORT.md`.
- **Música:** todavía no hay generador verificado. Línea base prevista: música procedural simple (acordes/escalas/percusión en NumPy) con el mismo QA; ACE-Step 1.5 queda como mejora cuando haya GPU.

## Qué necesito del usuario para cerrar esto
1. **ACE-Step 1.5:** una máquina con GPU (o autorizar una prueba de ~10 GB de descarga y varios minutos de CPU para medir la viabilidad real; no se hizo por considerarse clase D).
2. **Stable Audio Open Small:** un token de Hugging Face con la licencia aceptada (se pediría con `request_credential` para el host `huggingface.co`).
3. **ElevenLabs:** `ELEVENLABS_API_KEY` y el `voice_id` de la voz a usar (cliente listo y probado solo contra un servidor simulado).
