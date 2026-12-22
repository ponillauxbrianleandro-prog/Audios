# Audios

Repositorio para audios rioplatenses masculinos (`episodio-002-pinguinos/`, sin cambios).

En la rama `claude/sweet-knuth-32qz5u` se agregaron dos cosas independientes entre sí:

| Carpeta | Qué es |
|---|---|
| `engine/` | **Motor de producción creativa** para que Claude haga juegos, video y animación: Godot 4.8, Blender 4.5 LTS sin pantalla, materiales, QA de audio, rendimiento, inspección visual y Rojo/Lune para Roblox. Un solo comando: `engine/bin/engine`. |
| `kernel/` | **Kernel**: una IA local y propia (no depende de Anthropic ni de Claude) que aprende estilos de arte de imágenes de referencia y los recrea **con pinceladas, pinceles de píxel y 3D**. Sin difusión ni GAN. Aplicación para PC y Android, más línea de comandos y MCP. |
| `demo/` | Resultados de las pruebas finales (abajo). |

## Estado (22/12/2026), sin maquillaje

* **Motor:** `engine/bin/engine verify` midió 45 comprobaciones: 0 fallidas y 1 omitida (la API real de ElevenLabs, porque falta una clave tuya). El detalle por herramienta, con evidencia, está en `engine/docs/QA_REPORT.md`. «Verificado» solo lo promueve ese comando.
* **Kernel:** 434 pruebas rápidas pasan (1 se omite), las 29 lentas también, y las pruebas de mutación detectaron 78 de 79 daños deliberados (el restante es equivalente y está declarado en `kernel/docs/MUTATIONS.md`).
* **Lo que NO se pudo verificar acá:** Windows, macOS y el teléfono Android (el ejecutable de Linux y la rueda de Python sí están verificados; el resto está preparado en `kernel/packaging/`), el flujo de GitHub Actions, Roblox Studio (en Linux no corre: el juego se verifica con `rojo build`, Lune, StyLua y Selene, y la interfaz con una simulación), cualquier medición con GPU (no hay: los tiempos son una línea base por software) y la red neuronal de estilo con datos reales (se entrenó con datos sintéticos). Límites completos: `engine/docs/KNOWN_ISSUES.md`.

## Las tres pruebas finales

| Prueba | Dónde ver el resultado |
|---|---|
| **T1** — solo el motor: escena de «tiempo detenido» (Blender → Godot → ffmpeg) | `demo/timestop/` (imagen 1080p y clip de 8,6 s con sonido procedural); medidas en `engine/QA/evidence/engine-t1/` |
| **T2** — Kernel aprende un estilo al azar y lo aplica a un sujeto nuevo | `engine/QA/evidence/kernel-t2/T2_INFORME.md` (con las métricas buenas y las malas) |
| **T3** — Kernel investiga juegos de Roblox y arma uno original como proyecto Rojo | `demo/roblox-jardin-de-luz/` (`README.md` dice cómo abrirlo en Studio) |

Además: proyectos de Godot 2D/3D/híbrido generados por Kernel y probados con el motor en `demo/kernel-godot/` y `demo/kernel-godot-2d/`.

## Usar Kernel

```bash
pip install "./kernel[server]"      # núcleo + servidor (PyTorch solo hace falta para ENTRENAR la red de estilo)
kernel serve --open                 # http://127.0.0.1:8765, solo esta máquina; «Producción» y «Entrenamiento» en la interfaz
kernel doctor                       # qué puede hacer esta máquina
```

* Android: Kernel corre en Termux con la interfaz en el navegador (`kernel/packaging/termux/install.sh`, **sin verificar en un teléfono**). No hay un APK propio.
* Tus datos viven en `~/.kernel/` (o `KERNEL_HOME`), fuera del código: actualizar Kernel no los toca (`kernel backup`, `kernel update`, `kernel migrate`).
* Los estilos aprendidos se comparten como archivos `*.kernel-style.txt` (botón «Exportar»); `kernel capsule import` los trae desde un archivo, una carpeta o una rama de git.
* Más: `kernel/README.md`, `kernel/packaging/README.md` (qué está verificado y qué no al empaquetar) y `kernel/CLAUDE_DEV.md` (cómo actualizarlo sin perder datos).

## Chats nuevos de Claude Code en la nube

El motor vive fuera del repo (`/opt/kernel-engine`) y se reconstruye con `engine/bootstrap.sh`; no hay binarios en git. Para que un chat nuevo arranque con todo puesto:

1. Elegir el entorno personal **`audios-motor-kernel`** y la rama `claude/sweet-knuth-32qz5u` (los chats que parten de `main` no tienen el motor: vive solo en esta rama hasta que se fusione; no creo un PR si no me lo pedís).
2. El chat abre en unos 8 segundos con Godot, Blender, Python y PyTorch listos (medido: el script de instalación entra en el caché del entorno). Las herramientas de Roblox (se compilan, entre 8 y 17 minutos según la máquina) y el modelo de voz se completan solos en segundo plano; lo que las necesita las espera. `engine/bin/engine status` muestra el avance.
3. Si abrís un chat con ese entorno **sin elegir la rama**, parte de `main`, que no tiene `engine/`, `kernel/` ni `CLAUDE.md`: con el caché vigente las herramientas están instaladas en `/opt/kernel-engine`, pero el chat no trae el comando que las maneja; con el caché vencido (≈ 2 días sin usarlo) el script del entorno falla (en `main` no existe `engine/bootstrap.sh`) y, según la documentación de Claude Code, la sesión puede no arrancar o arrancar sin lo instalado. Se arregla eligiendo la rama o fusionándola a `main` (pedime el PR y lo hago; no lo hago por mi cuenta).
4. El motivo del diseño en dos fases y las mediciones: `engine/docs/SYSTEM_ARCHITECTURE.md` (Persistencia) y `engine/docs/KNOWN_ISSUES.md`.

Dos mejoras opcionales que dependen de vos (no las hice porque cambian la red del entorno): permitir el host exacto `us.gcp.cdn.hf.co` para que el modelo de voz entre también en el caché, y aportar una clave de ElevenLabs para verificar la voz real.
