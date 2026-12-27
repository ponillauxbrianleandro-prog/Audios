# optimization — rendimiento
`engine perf PROYECTO --quality ALL --frames 120 --budget mobile|desktop|web --md INFORME.md` (`core/kengine/perf.py`, monitor `project-templates/_shared/perf_monitor.gd`).
Mide ms/cuadro (media, p50, p95, p99), FPS, draw calls, objetos, primitivas, memoria y tamaño de build para LOW/MEDIUM/HIGH/CINEMATIC. Las cifras de esta VM son línea base por software, **no** requisitos de hardware; los presupuestos son convenciones de diseño. Informe vigente: `docs/PERFORMANCE_REPORT.md`.
