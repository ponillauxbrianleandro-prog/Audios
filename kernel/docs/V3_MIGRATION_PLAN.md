# Plan de paso a V3 (07 §2 B)

Se extiende la app que hay; no se hace una paralela. El plan por fases es el aprobado el 2026-12-30:

| Fase | Contenido | Riesgo principal | Punto de vuelta |
|---|---|---|---|
| 0 | motor, verificación, auditoría, matriz | evidencia vieja | commit de evidencia |
| 1 | diccionario y búsqueda (`lengua/`) | tamaño (130 MB), fuentes que cambian cada semana | la base es un archivo aparte: sin ella la app sigue |
| 2 | modelo de lenguaje local (llama.cpp) | lento en CPU | opcional en ejecución: reglas y diccionario quedan |
| 3 | proyecto persistente y dos modos | migrar datos de 0.5 | `SCHEMA_VERSION` 5 con copia previa |
| 4 | mecánicas y juego original | calidad de juego | cada mecánica es un módulo con su prueba |
| 5 | Godot y lo más potente siempre | tamaño del APK | rama por biblioteca de Android |
| 6 | producción visual | 3D realista desde una imagen | compuertas; no se entrega si fallan |
| 7 | tres dominios y biblioteca global | degradar perfiles | versiones y vuelta atrás (`core/perfiles.py`) |
| 8 | pendientes de 0.6, versión, CI, APK | CI | no pisar la publicación 0.5 |

**Datos del usuario:** todo en `~/.kernel/`; migraciones en `core/schema.py` con copia previa (`kernel/CLAUDE_DEV.md`). Lo nuevo de `lengua/` es un archivo aparte (`~/.kernel/lengua.sqlite`) y no cambia nada existente.
