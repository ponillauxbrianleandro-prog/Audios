# tools_report.md — Fase 1 (herramientas instaladas y validadas)

Entorno: Linux, Python 3.13, **4 CPU, 15 GB RAM, sin GPU**. venv: `/tmp/claude-0/venv`.

| Herramienta | Estado | Uso |
|---|---|---|
| **bpy 5.3.0 (Blender como módulo)** | OK | modelado procedural, materiales, luces, cámara, render |
| Cycles CPU + OpenImageDenoise | OK | 720p: ~9 s @16 spp, ~16 s @32 spp (escena trivial) |
| EEVEE (software GL) | funciona pero 85 s/frame → descartado | — |
| Workbench | OK, 0.8 s/frame | pasadas rápidas (ID/profundidad/matcap) |
| Freestyle (tinta) | OK | contornos de tinta en 3D |
| Pasadas Z/Normal/AO/Diffuse/IndexOB/Emit (EXR) | OK | alimentan el compositor 2D |
| skia-python, numpy, scipy, numba, opencv, opensimplex | OK | compositor pictórico, carteles/texturas 2D |
| trimesh, manifold3d, pymeshlab (+libopengl0), pybullet | OK | mallas/booleanas/telas (disponibles) |
| moderngl 5.13 (EGL), taichi 1.7.4 | instalados | siguientes mejoras (luz/partículas) |
| ffmpeg | OK | codificación |

Presupuesto: Cycles ≈ 10–25 s/frame a 960×540–1280×720 con 24–32 spp + OIDN → 300 frames en segundo plano.
Nota: GitHub de la sesión está limitado a este repo; las herramientas se obtienen vía PyPI (wheels).
