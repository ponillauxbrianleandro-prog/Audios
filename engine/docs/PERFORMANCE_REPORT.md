# Informe de rendimiento — 10 copias del personaje demo, 1280×720

> Medido con render por software (Mesa llvmpipe, sin GPU) en la máquina de desarrollo: sirve para **comparar perfiles y detectar regresiones**, no como requisito de hardware ni como predicción de FPS en una GPU real.

| Perfil | ms/cuadro (media) | p95 | p99 | FPS | draw calls | primitivas | RSS pico MB | Mem. de vídeo MB |
|---|---|---|---|---|---|---|---|---|
| LOW | 23.8 | 26.9 | 30.8 | 42.0 | 55 | 40538 | 329 | 18 |
| MEDIUM | 106.5 | 126.8 | 128.0 | 9.4 | 166 | 121616 | 385 | 29 |
| HIGH | 136.6 | 156.6 | 159.4 | 7.3 | 166 | 121616 | 416 | 44 |
| CINEMATIC | 156.8 | 177.4 | 178.2 | 6.4 | 166 | 121616 | 514 | 44 |

Renderizador: `gl_compatibility` / `opengl3` — dispositivo: llvmpipe (LLVM 20.1.2, 256 bits) — viewport 1280×720 — 4.8-stable (official)

## Respuesta a la carga (perfil HIGH)

| Copias | ms/cuadro | draw calls | primitivas |
|---|---|---|---|
| 1 | 62.7 | 15 | 9014 |
| 36 | 232.4 | 615 | 459414 |

Presupuestos de diseño orientativos (no medidos en hardware real): {"mobile": {"draw_calls": 150, "primitives": 150000, "rss_peak_mb": 700, "build_mb": 150}, "desktop": {"draw_calls": 1500, "primitives": 3000000, "rss_peak_mb": 3000, "build_mb": 1500}, "web": {"draw_calls": 400, "primitives": 500000, "rss_peak_mb": 1000, "build_mb": 60}}

Comprobación móvil: 1 copia → cumple; 36 copias → NO cumple.

