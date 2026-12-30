# Informe de rendimiento — 10 copias del personaje demo, 1280×720

> Medido con render por software (Mesa llvmpipe, sin GPU) en la máquina de desarrollo: sirve para **comparar perfiles y detectar regresiones**, no como requisito de hardware ni como predicción de FPS en una GPU real.

| Perfil | ms/cuadro (media) | p95 | p99 | FPS | draw calls | primitivas | RSS pico MB | Mem. de vídeo MB |
|---|---|---|---|---|---|---|---|---|
| LOW | 22.0 | 25.8 | 30.5 | 45.5 | 55 | 40538 | 353 | 18 |
| MEDIUM | 107.4 | 129.6 | 133.0 | 9.3 | 166 | 121616 | 414 | 29 |
| HIGH | 128.6 | 150.0 | 163.0 | 7.8 | 166 | 121616 | 425 | 44 |
| CINEMATIC | 165.1 | 194.0 | 196.7 | 6.1 | 166 | 121616 | 520 | 44 |

Renderizador: `gl_compatibility` / `opengl3` — dispositivo: llvmpipe (LLVM 20.1.2, 256 bits) — viewport 1280×720 — 4.8-stable (official)

## Respuesta a la carga (perfil HIGH)

| Copias | ms/cuadro | draw calls | primitivas |
|---|---|---|---|
| 1 | 68.5 | 15 | 9014 |
| 36 | 246.9 | 615 | 459414 |

Presupuestos de diseño orientativos (no medidos en hardware real): {"mobile": {"draw_calls": 150, "primitives": 150000, "rss_peak_mb": 700, "build_mb": 150}, "desktop": {"draw_calls": 1500, "primitives": 3000000, "rss_peak_mb": 3000, "build_mb": 1500}, "web": {"draw_calls": 400, "primitives": 500000, "rss_peak_mb": 1000, "build_mb": 60}}

Comprobación móvil: 1 copia → cumple; 36 copias → NO cumple.

