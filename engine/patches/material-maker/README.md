# Parches locales a Material Maker (MIT)

La copia de Material Maker vive fuera del repo (`/opt/kernel-engine/material-maker`, commit `8ab66fa760e241a125cfcacf54a204778d349f51`).
`kengine.matmaker.ensure_patched()` aplica estos parches de forma idempotente (y el check `material-maker` lo ejercita).

| Parche | Qué corrige | Evidencia |
|---|---|---|
| `0001-wait-rendering-device.patch` | En modo CLI (`--export-material`) el `RenderingDevice` local se crea en un hilo (`multi_renderer.gd`) mientras `parse_args.gd` ya empezó a exportar. Con una GPU de software (lavapipe) el hilo tarda, y los primeros shaders de cómputo se compilaban contra `null` (`SCRIPT ERROR: Cannot call method 'shader_compile_spirv_from_source' on a null value`), dejando un mapa de normales plano. | Sin parche: 5/6 corridas con normales planas (std por canal [0,0,0]). Con parche: 8/8 corridas con normales válidas (std [28.9, 28.5, 6.2]) e idénticas. |

Es un parche de robustez del lado del consumidor; si upstream lo corrige en un commit posterior, se puede quitar al actualizar el commit fijado.
