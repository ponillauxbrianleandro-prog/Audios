# KNOWN_ISSUES — límites reales y problemas conocidos

## Entorno
- **Sin GPU.** Todo el render es por software (Mesa llvmpipe; Vulkan con lavapipe). Las cifras de `PERFORMANCE_REPORT.md` son una línea base comparativa, **no** requisitos de hardware. El entrenamiento de Kernel será de escala chica.
- **Roblox Studio no corre en Linux.** Se verifica con Rojo (construcción), Lune (lectura del lugar + pruebas con simulación del runtime), StyLua y selene. La prueba final dentro de Studio la hace una persona.
- **Exportaciones:** Linux se ejecuta; Web se ejecuta en Chromium; Windows solo se valida la cabecera PE x86_64 (no se ejecuta); Android genera un APK de depuración firmado y `apksigner verify` lo acepta (no se ejecuta). macOS/iOS no se exportan. El SDK de Android es una **capa mínima** (apksigner/zipalign/adb de apt, `sdkmanager` simulado): el AAB para Play Store exige el SDK oficial y aceptar su licencia (decisión del usuario).
- **Godot:** el SHA-256 está fijado por primera descarga (TOFU); el archivo SHA512-SUMS oficial respondió AccessDenied. La descarga de bootstrap coincidió con el hash fijado.
- **Clonar repos ajenos** desde esta red exige que la sesión tenga el repo adjunto (`add_repo`); las descargas de releases/codeload de github.com devuelven 403.

## Herramientas
- **Material Maker** necesita Vulkan (shaders de cómputo): corre con lavapipe bajo Xvfb. Tenía una carrera upstream (el `RenderingDevice` se crea en un hilo mientras la exportación ya empezó → mapas de normales planos); se corrige con el parche local `engine/patches/material-maker/0001-wait-rendering-device.patch`. Su instalación es **opcional** en `bootstrap.sh`.
- **Ucupaint** solo puede hornear con Blender **con interfaz** (bajo Xvfb), no en `--background`.
- **selene:** `selene generate-roblox-std` falla desde aquí (su cliente TLS no usa la CA del proxy y no se desactiva la verificación). Se usa un estándar mínimo propio (`roblox_min.yml`).
- **Trimesh** `split()` repara agujeros y puede dar «estanco» falso: el motor usa su propio análisis de aristas dirigidas (`blender.shell_stats`).
- **edge-tts** usa un servicio en línea no oficial de Microsoft: puede cambiar o caer. `episodio-002-pinguinos/generar_audio.py` accede a `edge_tts.communicate._SSL_CTX`, que **no existe** en edge-tts 7.4.2 (ahora es `SSL_CTX`): ese script fallaría con la versión instalada en el motor. No se modificó (es del usuario); `kengine.voice` maneja ambos nombres.
- **ElevenLabs:** el cliente solo se probó contra un servidor local simulado; la prueba real queda «omitida» hasta tener `ELEVENLABS_API_KEY` y un `voice_id` (la clave se pide con `request_credential`).
- **ACE-Step 1.5** (música generativa) está diferido: necesita GPU y ≈10 GB de pesos. **Stable Audio Open Small** está bloqueado (acceso restringido en Hugging Face, hace falta token del usuario). La línea base de música/SFX es procedural.

## Calidad (qué NO se mide)
- AUDIO_QA es análisis numérico: **no hay escucha perceptiva**. El reconocimiento de voz (WER) valida inteligibilidad, no belleza.
- Las métricas visuales (IoU, SSIM, bordes, ΔE) no sustituyen mirar la imagen; por eso el flujo genera hojas de vistas.
- El personaje demo de `engine/blender/lib/kchar.py` es deliberadamente simple (prueba de tubería); la calidad artística de la prueba T1 se itera aparte.
- Los presupuestos de rendimiento son convenciones de diseño, no mediciones en dispositivos reales.
