# Informe de rendimiento — 10 copias del personaje demo, 1280×720

> Medido con render por software (Mesa llvmpipe, sin GPU) en la máquina de desarrollo: sirve para **comparar perfiles y detectar regresiones**, no como requisito de hardware ni como predicción de FPS en una GPU real.

| Perfil | ms/cuadro (media) | p95 | p99 | FPS | draw calls | primitivas | RSS pico MB | Mem. de vídeo MB |
|---|---|---|---|---|---|---|---|---|
| LOW | 23.3 | 27.3 | 27.9 | 43.0 | 55 | 40538 | 342 | 18 |
| MEDIUM | 103.1 | 112.1 | 133.6 | 9.7 | 166 | 121616 | 398 | 29 |
| HIGH | 128.0 | 136.7 | 141.0 | 7.8 | 166 | 121616 | 428 | 44 |
| CINEMATIC | 152.2 | 162.8 | 166.1 | 6.6 | 166 | 121616 | 527 | 44 |

Renderizador: `gl_compatibility` / `opengl3` — dispositivo: llvmpipe (LLVM 20.1.2, 256 bits) — viewport 1280×720 — 4.8-stable (official)

## Respuesta a la carga (perfil HIGH)

| Copias | ms/cuadro | draw calls | primitivas |
|---|---|---|---|
| 1 | 60.1 | 15 | 9014 |
| 36 | 232.1 | 615 | 459414 |

Presupuestos de diseño orientativos (no medidos en hardware real): {"mobile": {"draw_calls": 150, "primitives": 150000, "rss_peak_mb": 700, "build_mb": 150}, "desktop": {"draw_calls": 1500, "primitives": 3000000, "rss_peak_mb": 3000, "build_mb": 1500}, "web": {"draw_calls": 400, "primitives": 500000, "rss_peak_mb": 1000, "build_mb": 60}}

Comprobación móvil: 1 copia → cumple; 36 copias → NO cumple.

