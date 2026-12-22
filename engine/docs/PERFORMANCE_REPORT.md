# Informe de rendimiento — 10 copias del personaje demo, 1280×720

> Medido con render por software (Mesa llvmpipe, sin GPU) en la máquina de desarrollo: sirve para **comparar perfiles y detectar regresiones**, no como requisito de hardware ni como predicción de FPS en una GPU real.

| Perfil | ms/cuadro (media) | p95 | p99 | FPS | draw calls | primitivas | RSS pico MB | Mem. de vídeo MB |
|---|---|---|---|---|---|---|---|---|
| LOW | 29.5 | 37.3 | 39.1 | 33.9 | 55 | 40538 | 332 | 18 |
| MEDIUM | 121.0 | 138.2 | 140.1 | 8.3 | 166 | 121616 | 388 | 29 |
| HIGH | 166.7 | 196.6 | 206.8 | 6.0 | 166 | 121616 | 418 | 44 |
| CINEMATIC | 180.2 | 199.2 | 211.6 | 5.5 | 166 | 121616 | 517 | 44 |

Renderizador: `gl_compatibility` / `opengl3` — dispositivo: llvmpipe (LLVM 20.1.2, 256 bits) — viewport 1280×720 — 4.8-stable (official)

## Respuesta a la carga (perfil HIGH)

| Copias | ms/cuadro | draw calls | primitivas |
|---|---|---|---|
| 1 | 73.8 | 15 | 9014 |
| 36 | 292.0 | 615 | 459414 |

Presupuestos de diseño orientativos (no medidos en hardware real): {"mobile": {"draw_calls": 150, "primitives": 150000, "rss_peak_mb": 700, "build_mb": 150}, "desktop": {"draw_calls": 1500, "primitives": 3000000, "rss_peak_mb": 3000, "build_mb": 1500}, "web": {"draw_calls": 400, "primitives": 500000, "rss_peak_mb": 1000, "build_mb": 60}}

Comprobación móvil: 1 copia → cumple; 36 copias → NO cumple.

