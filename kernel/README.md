# Kernel

IA local y autónoma para aprender estilos de arte a partir de referencias y recrearlos **con pinceladas, pinceles de píxel y 3D**.
No usa modelos generativos de imagen (difusión/GAN): cada píxel sale de trazos explícitos que se pueden inspeccionar, editar y exportar.

## Mis personajes

1. Creá un personaje (o un escenario) y elegí varias fotos de la galería; quedan guardadas y podés **agregar más** y **reentrenar** cuando quieras.
2. Cada entrenamiento rehace tu imagen **trazo por trazo** (con el % de parecido), la pone en **otra pose y con otra cara** y la **anima**. Tocando una imagen, «Procedimiento» muestra cómo se hizo.
3. Dibujo **2D**, **3D + 2D** (tu arte sobre un modelo 3D) o **3D**; automático, o lo elegís o lo pedís con palabras: «en 3D, brazo izquierdo de metal, mojado, corriendo».
4. En una computadora con Blender: render realista del modelo (botón en el resultado).
5. Si un personaje nuevo tiene un cuerpo parecido a otro que ya entrenaste, reusa lo que corregiste en aquel (puntos del esqueleto, grosor del 3D) y te lo dice. Si es otra altura o complexión, empieza de cero.

Límites: repinta mirando tu imagen; las poses mueven partes de ella y lo tapado se estima (mejor con cuerpo entero y fondo limpio); el 3D sale de la silueta (ayudan fotos de costado y espalda). No usa IA externa ni entiende páginas web.

En Android y PC, **Ajustes → Buscar actualización** (en Android la instala la app; siempre pide tu confirmación).

## Carpetas

* `kernel_ai/` — biblioteca (núcleo solo con NumPy + Pillow + SciPy)
* `ui/` — interfaz web (PC y Android)
* `tests/` — pruebas (`python -m pytest`)
* `docs/` — diseño, benchmark B0 y límites

Datos del usuario: `~/.kernel/` (se puede cambiar con `KERNEL_HOME`). Las actualizaciones nunca borran esa carpeta.
